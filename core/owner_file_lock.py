"""Cross-process and thread coordination for one owner's learning files.

The character-learning JSON record and the append-only JSONL store are shared by
more than one application process (the chat window, a character window, the CLI,
and the corpus bridge).  A Python ``threading.Lock`` coordinates threads only, so
this module adds a small sidecar-file lock for the same owner file.

The lock file is a **stable sidecar** beside the data file.  It is never the data
file itself: the JSON record is atomically replaced, and a lock on the replaced
inode would no longer exclude a later writer.  The sidecar is never deleted, so
its identity survives every data replacement.

Only the standard library is used.  POSIX uses ``fcntl.flock``; Windows uses
``msvcrt.locking``.  A module-level ``threading.RLock`` makes the lock reentrant
inside one process, so a read-modify-write method can hold the lock while calling
a lower-level helper that also enters it.

Callers are responsible for deriving the lock path from a managed owner path
(and for validating that path through :class:`core.storage_registry.StorageRegistry`).
This module contains no storage policy of its own.
"""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path
from types import TracebackType
from typing import Any, Literal, cast

try:  # POSIX
    import fcntl
except ImportError:  # pragma: no cover - Windows
    fcntl = None  # type: ignore[assignment]

try:  # Windows
    import msvcrt
except ImportError:  # pragma: no cover - POSIX
    msvcrt = None  # type: ignore[assignment]


#: Default maximum wait for another process or thread.
DEFAULT_LOCK_TIMEOUT = 30.0

#: Poll interval while waiting for a non-blocking lock.
_POLL_SECONDS = 0.05

#: The lock file names used by the two character-learning stores.
CHARACTER_LEARNING_LOCK_SUFFIX = ".lock"
LEARNING_STORE_LOCK_FILENAME = ".learning-store.lock"

_THREAD_LOCKS: dict[str, threading.RLock] = {}
_THREAD_LOCKS_GUARD = threading.Lock()
_THREAD_STATE = threading.local()


class LockTimeoutError(TimeoutError):
    """The owner file remained locked longer than the caller's timeout."""


def character_learning_lock_path(root: str | Path, owner: str) -> Path:
    """The stable sidecar for one owner's character-learning JSON record."""
    from storage.json_store import JsonStore

    data_path = JsonStore(root)._path("character_learning", owner)
    return data_path.with_name(f".{data_path.name}{CHARACTER_LEARNING_LOCK_SUFFIX}")


def learning_store_lock_path(root: str | Path) -> Path:
    """The stable sidecar for one owner's append-only learning store."""
    return Path(root) / LEARNING_STORE_LOCK_FILENAME


def _thread_lock_for(key: str) -> threading.RLock:
    with _THREAD_LOCKS_GUARD:
        lock = _THREAD_LOCKS.get(key)
        if lock is None:
            lock = threading.RLock()
            _THREAD_LOCKS[key] = lock
        return lock


def _depths() -> dict[str, int]:
    depths = getattr(_THREAD_STATE, "depths", None)
    if depths is None:
        depths = {}
        _THREAD_STATE.depths = depths
    return depths


class OwnerFileLock:
    """A reentrant, thread-safe, cross-process exclusive lock for one sidecar."""

    def __init__(
        self,
        path: str | Path,
        *,
        timeout: float = DEFAULT_LOCK_TIMEOUT,
    ) -> None:
        self.path = Path(path)
        self.timeout = max(0.0, float(timeout))
        self._key = str(self.path.resolve(strict=False))
        self._fd: int | None = None
        self._thread_lock: threading.RLock | None = None
        self._entered = False

    def __enter__(self) -> OwnerFileLock:
        lock = _thread_lock_for(self._key)
        if not lock.acquire(timeout=self.timeout):
            raise LockTimeoutError(f"Timed out waiting for the thread lock: {self.path}")
        self._thread_lock = lock
        try:
            depths = _depths()
            depth = depths.get(self._key, 0)
            if depth == 0:
                self._open_and_lock()
            depths[self._key] = depth + 1
            self._entered = True
        except BaseException:
            self._close_fd()
            lock.release()
            raise
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        try:
            depths = _depths()
            depth = depths.get(self._key, 0)
            if depth <= 1:
                depths.pop(self._key, None)
                self._close_fd()
            else:
                depths[self._key] = depth - 1
        finally:
            self._entered = False
            if self._thread_lock is not None:
                self._thread_lock.release()
        return False

    def _open_and_lock(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.is_symlink():
            raise OSError(f"Refusing a symlinked lock file: {self.path}")
        self._fd = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o600)
        try:
            self._acquire_os_lock(self._fd)
        except BaseException:
            self._close_fd()
            raise

    def _acquire_os_lock(self, fd: int) -> None:
        deadline = time.monotonic() + self.timeout
        if os.name == "nt":
            if msvcrt is None:  # pragma: no cover - defensive
                raise OSError("msvcrt is required for Windows file locking.")
            msvcrt_module = cast(Any, msvcrt)
            locking = msvcrt_module.locking
            nonblocking = msvcrt_module.LK_NBLCK
            if os.fstat(fd).st_size == 0:
                os.write(fd, b"\0")
            os.lseek(fd, 0, os.SEEK_SET)
            while True:
                try:
                    locking(fd, nonblocking, 1)
                    return
                except OSError:
                    if time.monotonic() >= deadline:
                        raise LockTimeoutError(
                            f"Timed out waiting for the file lock: {self.path}"
                        ) from None
                    time.sleep(_POLL_SECONDS)
        if fcntl is None:  # pragma: no cover - defensive
            raise OSError("fcntl is required for POSIX file locking.")
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise LockTimeoutError(
                        f"Timed out waiting for the file lock: {self.path}"
                    ) from None
                time.sleep(_POLL_SECONDS)

    def _close_fd(self) -> None:
        fd = self._fd
        self._fd = None
        if fd is None:
            return
        try:
            self._release_os_lock(fd)
        finally:
            try:
                os.close(fd)
            except OSError:
                pass

    def _release_os_lock(self, fd: int) -> None:
        if os.name == "nt":
            if msvcrt is None:  # pragma: no cover - defensive
                return
            try:
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt_module = cast(Any, msvcrt)
                msvcrt_module.locking(fd, msvcrt_module.LK_UNLCK, 1)
            except OSError:
                pass
            return
        if fcntl is None:  # pragma: no cover - defensive
            return
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        except OSError:
            pass


def lock_path_is_managed(
    lock_path: str | Path,
    *,
    root: str | Path,
    storage_registry: Any,
) -> Path:
    """Validate a derived lock path through the one storage registry."""
    return storage_registry.validate_path(lock_path, root=root, allow_root=False)


__all__ = [
    "CHARACTER_LEARNING_LOCK_SUFFIX",
    "DEFAULT_LOCK_TIMEOUT",
    "LEARNING_STORE_LOCK_FILENAME",
    "LockTimeoutError",
    "OwnerFileLock",
    "character_learning_lock_path",
    "learning_store_lock_path",
    "lock_path_is_managed",
]
