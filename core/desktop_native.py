"""Native-window proof for the React Desktop shell.

The Tauri app is a real Windows program, so "the dev server is up" is not the
same claim as "the native window is open". This module answers the second claim
without adding a dependency:

* :func:`iter_windows` enumerates the visible top-level windows of this session.
* :func:`find_window_for_process` matches a window belonging to a process **or
  one of its descendants**, because ``npm run tauri:dev`` is the process the
  launcher starts while the window belongs to the Rust app below it.
* :func:`launch_and_prove` starts a built executable, waits for its window,
  closes it with ``WM_CLOSE``, and verifies the process exits.

On a non-Windows machine the enumeration honestly reports nothing; the module
never pretends a native Windows proof ran where it could not.
"""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

IS_WINDOWS = os.name == "nt"

WM_CLOSE = 0x0010
WM_SYSCOMMAND = 0x0112
SC_CLOSE = 0xF060
TH32CS_SNAPPROCESS = 0x00000002
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

if IS_WINDOWS:  # pragma: no cover - exercised by the Windows CI job
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)  # type: ignore[attr-defined]
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("th32DefaultHeapID", ctypes.c_size_t),
            ("th32ModuleID", wintypes.DWORD),
            ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD),
            ("pcPriClassBase", wintypes.LONG),
            ("dwFlags", wintypes.DWORD),
            ("szExeFile", wintypes.WCHAR * 260),
        ]

    _enum_proc = ctypes.WINFUNCTYPE(  # type: ignore[attr-defined]
        wintypes.BOOL, wintypes.HWND, wintypes.LPARAM
    )
    user32.EnumWindows.argtypes = [_enum_proc, wintypes.LPARAM]
    user32.EnumWindows.restype = wintypes.BOOL
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.IsWindowVisible.restype = wintypes.BOOL
    user32.IsWindow.argtypes = [wintypes.HWND]
    user32.IsWindow.restype = wintypes.BOOL
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int
    user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetClassNameW.restype = ctypes.c_int
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.PostMessageW.restype = wintypes.BOOL
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.GetWindowRect.restype = wintypes.BOOL
    user32.SetWindowPos.argtypes = [
        wintypes.HWND,
        wintypes.HWND,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.UINT,
    ]
    user32.SetWindowPos.restype = wintypes.BOOL
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.ShowWindow.restype = wintypes.BOOL
    user32.IsIconic.argtypes = [wintypes.HWND]
    user32.IsIconic.restype = wintypes.BOOL
    user32.IsZoomed.argtypes = [wintypes.HWND]
    user32.IsZoomed.restype = wintypes.BOOL
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    user32.SetForegroundWindow.restype = wintypes.BOOL
    user32.BringWindowToTop.argtypes = [wintypes.HWND]
    user32.BringWindowToTop.restype = wintypes.BOOL
    user32.SetActiveWindow.argtypes = [wintypes.HWND]
    user32.SetActiveWindow.restype = wintypes.HWND
    user32.SetFocus.argtypes = [wintypes.HWND]
    user32.SetFocus.restype = wintypes.HWND
    user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
    user32.AttachThreadInput.restype = wintypes.BOOL
    user32.SwitchToThisWindow.argtypes = [wintypes.HWND, wintypes.BOOL]
    user32.SwitchToThisWindow.restype = None
    user32.GetForegroundWindow.argtypes = []
    user32.GetForegroundWindow.restype = wintypes.HWND
    kernel32.GetCurrentThreadId.argtypes = []
    kernel32.GetCurrentThreadId.restype = wintypes.DWORD
    kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
    kernel32.Process32FirstW.restype = wintypes.BOOL
    kernel32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
    kernel32.Process32NextW.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
else:  # pragma: no cover - the import path is exercised on Linux
    user32 = None
    kernel32 = None


@dataclass(frozen=True)
class NativeWindowInfo:
    """One visible top-level window."""

    hwnd: int
    pid: int
    title: str
    class_name: str
    visible: bool

    def as_dict(self) -> dict[str, object]:
        return {
            "hwnd": self.hwnd,
            "pid": self.pid,
            "title": self.title,
            "class_name": self.class_name,
            "visible": self.visible,
        }


@dataclass(frozen=True)
class NativeWindowProof:
    """The measured result of opening and closing a native window."""

    opened: bool
    closed: bool
    exit_code: int | None
    window: NativeWindowInfo | None
    detail: str

    @property
    def ok(self) -> bool:
        return self.opened and self.closed and self.exit_code == 0

    def as_dict(self) -> dict[str, object]:
        return {
            "ok": self.ok,
            "opened": self.opened,
            "closed": self.closed,
            "exit_code": self.exit_code,
            "window": self.window.as_dict() if self.window is not None else None,
            "detail": self.detail,
        }

    def describe(self) -> str:
        if self.window is not None:
            head = f"Native window '{self.window.title}' (hwnd {self.window.hwnd}, pid {self.window.pid})"
        else:
            head = "No native window"
        return f"{head}; opened={self.opened}, closed={self.closed}, exit={self.exit_code}. {self.detail}"


def _is_windows() -> bool:
    return IS_WINDOWS and user32 is not None and kernel32 is not None


def _window_text(hwnd: int) -> str:
    if user32 is None:
        return ""
    length = user32.GetWindowTextLengthW(hwnd)
    if length <= 0:
        return ""
    buffer = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buffer, length + 1)
    return buffer.value


def _window_class(hwnd: int) -> str:
    if user32 is None:
        return ""
    buffer = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buffer, 256)
    return buffer.value


def iter_windows(*, visible_only: bool = True) -> tuple[NativeWindowInfo, ...]:
    """Every top-level window of this session (empty off Windows)."""
    if not _is_windows():
        return ()
    found: list[NativeWindowInfo] = []

    def callback(hwnd: int, _lparam: int) -> bool:
        if visible_only and not user32.IsWindowVisible(hwnd):
            return True
        title = _window_text(hwnd)
        if not title:
            return True
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        found.append(
            NativeWindowInfo(
                hwnd=int(hwnd),
                pid=int(pid.value),
                title=title,
                class_name=_window_class(hwnd),
                visible=bool(user32.IsWindowVisible(hwnd)),
            )
        )
        return True

    callback_type = ctypes.WINFUNCTYPE(  # type: ignore[attr-defined]
        wintypes.BOOL, wintypes.HWND, wintypes.LPARAM
    )
    user32.EnumWindows(callback_type(callback), 0)
    return tuple(found)


def window_is_open(hwnd: int) -> bool:
    """True while the window handle still names a live window."""
    if not _is_windows():
        return False
    return bool(user32.IsWindow(hwnd))


def close_window(hwnd: int) -> bool:
    """Ask a window to close (never a forced terminate).

    ``WM_CLOSE`` is the normal request. ``WM_SYSCOMMAND``/``SC_CLOSE`` is sent
    as well because a webview that is still finishing its first navigation can
    miss the first request; both are ordinary close requests, not a kill.
    """
    if not _is_windows():
        return False
    posted = bool(user32.PostMessageW(hwnd, WM_CLOSE, 0, 0))
    posted = bool(user32.PostMessageW(hwnd, WM_SYSCOMMAND, SC_CLOSE, 0)) or posted
    return posted


@dataclass(frozen=True)
class WindowRect:
    left: int
    top: int
    right: int
    bottom: int

    @property
    def width(self) -> int:
        return max(0, self.right - self.left)

    @property
    def height(self) -> int:
        return max(0, self.bottom - self.top)

    def as_dict(self) -> dict[str, int]:
        return {
            "left": self.left,
            "top": self.top,
            "right": self.right,
            "bottom": self.bottom,
            "width": self.width,
            "height": self.height,
        }


def window_rect(hwnd: int) -> WindowRect | None:
    """The outer rectangle of a window, or ``None`` off Windows."""
    if not _is_windows():
        return None
    rect = wintypes.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return None
    return WindowRect(rect.left, rect.top, rect.right, rect.bottom)


def resize_window(hwnd: int, width: int, height: int) -> bool:
    """Resize a window without activating or reordering it."""
    if not _is_windows() or width <= 0 or height <= 0:
        return False
    SWP_NOZORDER = 0x0004
    SWP_NOACTIVATE = 0x0010
    return bool(
        user32.SetWindowPos(hwnd, None, 0, 0, int(width), int(height), SWP_NOZORDER | SWP_NOACTIVATE)
    )


def minimize_window(hwnd: int) -> bool:
    if not _is_windows():
        return False
    return bool(user32.ShowWindow(hwnd, 6))  # SW_MINIMIZE


def maximize_window(hwnd: int) -> bool:
    if not _is_windows():
        return False
    return bool(user32.ShowWindow(hwnd, 3))  # SW_MAXIMIZE


def restore_window(hwnd: int) -> bool:
    if not _is_windows():
        return False
    return bool(user32.ShowWindow(hwnd, 9))  # SW_RESTORE


def window_is_minimized(hwnd: int) -> bool:
    return bool(_is_windows() and user32.IsIconic(hwnd))


def window_is_maximized(hwnd: int) -> bool:
    return bool(_is_windows() and user32.IsZoomed(hwnd))


def focus_window(hwnd: int) -> bool:
    """Bring ``hwnd`` to the foreground, tolerating Windows' foreground lock.

    ``SetForegroundWindow`` alone is refused when the calling process is not the
    current foreground process -- which is exactly the CI case, where the test
    runner owns the foreground. Attaching to the foreground thread's input queue
    is the documented way to make the activation request succeed.
    """
    if not _is_windows():
        return False
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, 9)
    user32.BringWindowToTop(hwnd)
    user32.SwitchToThisWindow(hwnd, True)
    foreground = user32.GetForegroundWindow()
    current_thread = kernel32.GetCurrentThreadId()
    foreground_thread = (
        user32.GetWindowThreadProcessId(foreground, ctypes.byref(wintypes.DWORD()))
        if foreground
        else 0
    )
    attached = False
    if foreground_thread and foreground_thread != current_thread:
        attached = bool(user32.AttachThreadInput(current_thread, foreground_thread, True))
    try:
        user32.SetForegroundWindow(hwnd)
        user32.SetActiveWindow(hwnd)
        user32.SetFocus(hwnd)
    finally:
        if attached:
            user32.AttachThreadInput(current_thread, foreground_thread, False)
    return int(user32.GetForegroundWindow() or 0) == int(hwnd)


def foreground_window() -> int:
    if not _is_windows():
        return 0
    return int(user32.GetForegroundWindow())


def descendant_pids(root_pid: int) -> set[int]:
    """The process and every process below it, best-effort.

    On Windows this is a Toolhelp snapshot; elsewhere it reads ``ps`` so the
    launcher's "is the window below the dev process?" question has the same
    answer on a developer machine.
    """
    if root_pid <= 0:
        return set()
    if _is_windows():
        return _descendant_pids_windows(root_pid)
    return _descendant_pids_posix(root_pid)


def _descendant_pids_windows(root_pid: int) -> set[int]:  # pragma: no cover - Windows CI
    snapshot = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if snapshot == INVALID_HANDLE_VALUE:
        return {root_pid}
    entry = PROCESSENTRY32W()
    entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
    parents: dict[int, int] = {}
    try:
        if kernel32.Process32FirstW(snapshot, ctypes.byref(entry)):
            while True:
                parents[int(entry.th32ProcessID)] = int(entry.th32ParentProcessID)
                if not kernel32.Process32NextW(snapshot, ctypes.byref(entry)):
                    break
    finally:
        kernel32.CloseHandle(snapshot)
    children: dict[int, list[int]] = {}
    for pid, parent in parents.items():
        children.setdefault(parent, []).append(pid)
    seen = {root_pid}
    queue = [root_pid]
    while queue:
        current = queue.pop()
        for child in children.get(current, ()):
            if child not in seen:
                seen.add(child)
                queue.append(child)
    return seen


def _descendant_pids_posix(root_pid: int) -> set[int]:
    try:
        result = subprocess.run(
            ["ps", "-eo", "pid=,ppid="],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return {root_pid}
    parents: dict[int, int] = {}
    for line in result.stdout.splitlines():
        parts = line.split()
        if len(parts) != 2:
            continue
        try:
            pid, parent = int(parts[0]), int(parts[1])
        except ValueError:
            continue
        parents[pid] = parent
    children: dict[int, list[int]] = {}
    for pid, parent in parents.items():
        children.setdefault(parent, []).append(pid)
    seen = {root_pid}
    queue = [root_pid]
    while queue:
        current = queue.pop()
        for child in children.get(current, ()):
            if child not in seen:
                seen.add(child)
                queue.append(child)
    return seen


def find_window(
    *,
    pid: int | None = None,
    title_contains: str = "",
    visible_only: bool = True,
) -> NativeWindowInfo | None:
    """The first window matching the process and title filters, if any."""
    wanted = title_contains.casefold()
    for window in iter_windows(visible_only=visible_only):
        if pid is not None and window.pid != pid:
            continue
        if wanted and wanted not in window.title.casefold():
            continue
        return window
    return None


def find_window_for_process(
    root_pid: int,
    *,
    title_contains: str = "",
    timeout: float = 0.0,
    poll_interval: float = 0.5,
    is_running: Callable[[], bool] | None = None,
) -> NativeWindowInfo | None:
    """Find a window owned by ``root_pid`` or any descendant.

    ``timeout=0`` is one look; a positive timeout waits for the app to create
    its window, and ``is_running`` lets a caller stop early when the app died.
    """
    deadline = time.monotonic() + max(timeout, 0.0)
    while True:
        pids = descendant_pids(root_pid)
        for window in iter_windows():
            if window.pid in pids and (
                not title_contains or title_contains.casefold() in window.title.casefold()
            ):
                return window
        if is_running is not None and not is_running():
            return None
        if time.monotonic() >= deadline:
            return None
        time.sleep(poll_interval)


def native_window_for_process(root_pid: int, *, title_contains: str = "") -> NativeWindowInfo | None:
    """One non-blocking look for a process's native window."""
    return find_window_for_process(root_pid, title_contains=title_contains, timeout=0.0)


def wait_for_window_closed(hwnd: int, *, timeout: float = 10.0, poll_interval: float = 0.2) -> bool:
    """Wait until a window handle is gone."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not window_is_open(hwnd):
            return True
        time.sleep(poll_interval)
    return not window_is_open(hwnd)


def prove_native_window(
    process: subprocess.Popen[bytes],
    *,
    title_contains: str = "Fayd Al-Ruh",
    timeout: float = 90.0,
    close_timeout: float = 15.0,
) -> NativeWindowProof:
    """Wait for a process's native window, close it, and verify the exit."""
    if not _is_windows():
        return NativeWindowProof(
            opened=False,
            closed=False,
            exit_code=process.poll(),
            window=None,
            detail="A native-window proof is only available on Windows.",
        )
    window = find_window_for_process(
        process.pid,
        title_contains=title_contains,
        timeout=timeout,
        is_running=lambda: process.poll() is None,
    )
    if window is None:
        code = process.poll()
        if code is None:
            process.terminate()
            try:
                code = process.wait(timeout=close_timeout)
            except subprocess.TimeoutExpired:
                process.kill()
                code = process.wait(timeout=close_timeout)
            detail = f"No window matching '{title_contains}' appeared within {timeout:.0f}s; the app was stopped."
        else:
            detail = f"The process exited with code {code} before opening a window."
        return NativeWindowProof(False, False, code, None, detail)
    # A remote frontend starts navigating as soon as the window exists. Give it
    # a moment, then retry a close request rather than treating one lost message
    # as a window that cannot close.
    time.sleep(1.0)
    closed = False
    attempts = 3
    for _attempt in range(attempts):
        close_window(window.hwnd)
        remaining = max(1.0, close_timeout / attempts)
        if wait_for_window_closed(window.hwnd, timeout=remaining):
            closed = True
            break
    if not closed:
        process.terminate()
    try:
        exit_code = process.wait(timeout=close_timeout)
    except subprocess.TimeoutExpired:
        process.kill()
        exit_code = process.wait(timeout=close_timeout)
    detail = "The window opened and closed cleanly." if closed else "The window did not close; it was terminated."
    return NativeWindowProof(True, closed, exit_code, window, detail)


def launch_and_prove(
    executable: Path,
    *,
    title_contains: str = "Fayd Al-Ruh",
    timeout: float = 90.0,
) -> NativeWindowProof:
    """Start a built desktop app and prove its native window opens and closes."""
    executable = executable.resolve()
    if not _is_windows():
        return NativeWindowProof(
            False,
            False,
            None,
            None,
            "A native-window proof is only available on Windows.",
        )
    if not executable.is_file():
        return NativeWindowProof(False, False, None, None, f"The executable does not exist: {executable}")
    try:
        process = subprocess.Popen(
            [str(executable)],
            cwd=str(executable.parent),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except OSError as error:
        return NativeWindowProof(False, False, None, None, f"The app could not start: {error}")
    return prove_native_window(process, title_contains=title_contains, timeout=timeout)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m core.desktop_native",
        description="Open a built Tauri app, prove its native window, and close it.",
    )
    parser.add_argument("--exe", type=Path, required=True, help="the built desktop executable")
    parser.add_argument("--title", default="Fayd Al-Ruh", help="a substring of the window title")
    parser.add_argument("--timeout", type=float, default=90.0, help="seconds to wait for the window")
    parser.add_argument("--json", action="store_true", help="print machine-readable JSON")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(list(argv) if argv is not None else None)
    if not _is_windows():
        print("The native-window proof requires Windows.", file=sys.stderr)
        return 3
    proof = launch_and_prove(args.exe, title_contains=args.title, timeout=args.timeout)
    if args.json:
        print(json.dumps(proof.as_dict(), indent=2, sort_keys=True))
    else:
        print(proof.describe())
    return 0 if proof.ok else 5


if __name__ == "__main__":
    raise SystemExit(main())
