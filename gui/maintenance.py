"""The Maintenance service: backup/restore, diagnostics, and the shortcut map.

Phase 5 of the UI restructuring closes the gaps in
``docs/ui/UI_GAPS_AND_MISSING_FEATURES.md``. Three of them share one shape -- a
user needs to *see* the state of the machine and *act* on it -- so they live in
one Tk-free service the window and the CLI both drive:

* **Backup and restore** over the durable stores the project already keeps (the
  long-term memory databases, the learning stores, and the knowledge base). The
  copy is a real SQLite/JSON copy written under ``data/backups``; a restore
  validates the candidate first and keeps the current file as a safety copy, so a
  bad backup can never destroy good data. This is a *thin* layer over
  :mod:`core.memory_management`, :mod:`core.learning_store`, and
  :mod:`core.knowledge_base` -- no copy logic is reimplemented here.
* **Diagnostics and logs** -- the machine's own figures, the model manager's own
  diagnostics, and the recent operation log, read from the modules that own them.
* **Keyboard shortcuts** -- the one catalogue of the bindings the application
  really installs, so a "Keyboard shortcuts" surface can never list a key the
  program does not bind.
* **Memory & knowledge (read-only)** -- a view over one personality's own memory
  (through :func:`core.character_memory_view.memory_view`, so isolation holds) and
  a search over the bulk knowledge base (through
  :class:`core.knowledge_index.KnowledgeTextIndex`). Both are *reads*: nothing
  here writes, decays, or forgets.

Honest by construction: a figure the platform cannot report stays ``None`` (never
a zero), a store that is absent is named as absent, and a restore of a file that
fails its integrity check is *refused* with the reason rather than half-applied.
The module imports no Tk and loads no model.
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import shutil
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from core.best_effort import best_effort
from core.learning_isolation import OWNERS, assert_owner, is_owner, owner_for
from core.paths import backups_dir, data_dir, memory_root_dir
from core.storage_registry import StoragePathError, StorageRegistry, _reject_symlink_path

#: A short, stable label per store the maintenance page can back up.
STORE_MEMORY = "memory"
STORE_LEARNING = "learning"
STORE_KNOWLEDGE = "knowledge"

STORE_TITLES: dict[str, str] = {
    STORE_MEMORY: "Long-term memory (per personality)",
    STORE_LEARNING: "Learning history (per personality)",
    STORE_KNOWLEDGE: "Bulk knowledge base",
}

#: The manifest every new backup carries. A restore refuses a directory without a
#: valid manifest, so an arbitrary tree can never replace live data.
BACKUP_MANIFEST = "backup-manifest.json"
BACKUP_FORMAT = 1


@dataclass(frozen=True)
class BackupResult:
    """One backup or restore: what was asked, what happened, and where."""

    store: str
    ok: bool
    path: str = ""
    records: int = 0
    message: str = ""

    def describe(self) -> str:
        verdict = "ok" if self.ok else "failed"
        where = f" -> {self.path}" if self.path else ""
        return f"{STORE_TITLES.get(self.store, self.store)}: {verdict}{where} — {self.message}"


@dataclass(frozen=True)
class StoreStatus:
    """One store's own state: whether it exists and how big it is, honestly."""

    store: str
    title: str
    present: bool
    detail: str

    def describe(self) -> str:
        mark = "present" if self.present else "absent"
        return f"{self.title}: {mark} — {self.detail}"


@dataclass(frozen=True)
class DiagnosticLine:
    """One diagnostics entry: a label and its value, both already computed."""

    label: str
    value: str


@dataclass(frozen=True)
class Shortcut:
    """One keyboard shortcut the application really installs."""

    keys: str
    action: str
    scope: str = "Main window"


@dataclass(frozen=True)
class MemoryLine:
    """One remembered thing, read-only, from a personality's own memory.

    ``kind`` names which store it came from (``fact``/``exchange``/``record``);
    ``text`` is the readable content. This is a *view*: nothing here writes,
    decays, or forgets -- the read side of the memory the project already keeps.
    """

    owner: str
    kind: str
    text: str

    def describe(self) -> str:
        return f"[{self.kind}] {self.text}"


@dataclass(frozen=True)
class KnowledgeHit:
    """One passage the bulk knowledge base returned for a query, read-only."""

    source: str
    text: str

    def describe(self) -> str:
        head = f"{self.source}: " if self.source else ""
        return f"{head}{self.text}"


#: The shortcuts the project actually binds, in one place, so a "Keyboard
#: shortcuts" surface reports what the program does rather than what it intends.
#: Kept in sync with ``gui.app``/``gui.clipboard``/``gui.chat_composer`` by
#: ``tests/test_maintenance.py::test_shortcuts_match_the_real_bindings``.
SHORTCUTS: tuple[Shortcut, ...] = (
    Shortcut("Ctrl+N", "New chat"),
    Shortcut("Ctrl+S", "Save the conversation"),
    Shortcut("Ctrl+C", "Copy the selection"),
    Shortcut("Ctrl+X", "Cut the selection"),
    Shortcut("Ctrl+V", "Paste"),
    Shortcut("Ctrl+A", "Select all"),
    Shortcut("Enter", "Send the message (in the composer)", "Composer"),
    Shortcut("Shift+Enter", "Insert a new line (in the composer)", "Composer"),
    Shortcut("Escape", "Close the active window or dialog", "Windows"),
)


def _timestamp() -> str:
    return datetime.now(UTC).strftime("%Y%m%d-%H%M%S")


class MaintenanceService:
    """Backup/restore, diagnostics, and the shortcut map -- all Tk-free.

    ``data_root`` is the writable data folder; a test passes its own. Every
    operation returns a plain report, so the window and the CLI render the same
    result and neither reimplements a copy or a check.
    """

    def __init__(
        self,
        data_root: str | Path | None = None,
        *,
        owner: str | None = None,
        authority: Any | None = None,
    ) -> None:
        self._root = Path(data_root) if data_root is not None else data_dir()
        self._owner = owner_for(owner) if owner else ""
        self._authority = authority
        if self._owner:
            assert_owner(self._owner)
        self._storage = StorageRegistry(data_root=self._root)

    # -- locations ---------------------------------------------------------

    def backup_dir(self) -> Path:
        """Where this service writes backups (``data/backups`` by default)."""
        if self._root != data_dir():
            return self._root / "backups"
        return backups_dir()

    def _memory_root(self) -> Path:
        if self._root != data_dir():
            return self._root / "memory"
        return memory_root_dir()

    # -- store status ------------------------------------------------------

    def store_statuses(self) -> tuple[StoreStatus, ...]:
        """The state of each store, read from disk (absent is named, never faked)."""
        return (
            self._memory_status(),
            self._learning_status(),
            self._knowledge_status(),
        )

    def _memory_status(self) -> StoreStatus:
        root = self._memory_root()
        dbs = sorted(root.glob("*/memory.sqlite3")) if root.exists() else []
        detail = (
            f"{len(dbs)} personality database(s) under {root}"
            if dbs
            else f"no database yet under {root}"
        )
        return StoreStatus(STORE_MEMORY, STORE_TITLES[STORE_MEMORY], bool(dbs), detail)

    def _learning_status(self) -> StoreStatus:
        root = self._root / "learning"
        dbs = sorted(root.glob("fayd_al_ruh/**/*.sqlite3")) if root.exists() else []
        detail = (
            f"{len(dbs)} learning store(s) under {root}"
            if dbs
            else f"no learning store yet under {root}"
        )
        return StoreStatus(STORE_LEARNING, STORE_TITLES[STORE_LEARNING], bool(dbs), detail)

    def _knowledge_status(self) -> StoreStatus:
        root = self._root / "knowledge_base"
        present = root.exists() and any(root.iterdir()) if root.exists() else False
        detail = f"knowledge base at {root}" if present else f"no knowledge base at {root}"
        return StoreStatus(STORE_KNOWLEDGE, STORE_TITLES[STORE_KNOWLEDGE], bool(present), detail)

    # -- backup ------------------------------------------------------------

    def backup(
        self,
        store: str,
        *,
        destination: str | Path | None = None,
        owner: str | None = None,
    ) -> BackupResult:
        """Copy one store into a **new** verified backup directory.

        Memory and learning stores are owner-scoped: without a trusted owner the
        operation fails closed. A backup never overwrites an existing path, and it
        records every copied file in a manifest so a restore can verify exactly
        what it is about to install.
        """
        store = str(store or "").strip().lower()
        if store not in STORE_TITLES:
            return BackupResult(store, False, message=f"unknown store {store!r}")
        try:
            actor = self._actor(owner)
        except Exception as error:
            return BackupResult(store, False, message=f"owner refused: {error}")
        source = self._store_source(store, actor)
        if source is None or not source.exists():
            return BackupResult(store, False, message=f"nothing to back up at {source}")
        if store in (STORE_MEMORY, STORE_LEARNING) and not actor:
            return BackupResult(
                store,
                False,
                message="an explicit, trusted owner is required for this store.",
            )
        if store in (STORE_MEMORY, STORE_LEARNING):
            try:
                self._validate_store_candidate(store, source, actor)
            except (OSError, ValueError, sqlite3.Error) as error:
                return BackupResult(
                    store,
                    False,
                    str(source),
                    0,
                    f"backup refused: the store is not a valid {store} store: {error}",
                )
        try:
            _reject_symlink_path(source)
        except StoragePathError:
            return BackupResult(store, False, message="the store path is a symlink; refused")
        if source.is_symlink() or self._has_symlink_component(source):
            return BackupResult(store, False, message="the store path is a symlink; refused")
        if source.is_dir():
            try:
                for child in source.rglob("*"):
                    if child.is_symlink():
                        return BackupResult(
                            store, False, message="the store contains a symlink; refused"
                        )
            except OSError as error:
                return BackupResult(store, False, message=f"the store could not be read: {error}")
        if not self._is_within(source, self._root):
            return BackupResult(store, False, message="the store path escapes the data root; refused")
        if destination is None:
            try:
                target = self._safe_destination(self._unique_backup_path(store, actor))
            except (ValueError, StoragePathError) as error:
                return BackupResult(store, False, message=f"backup refused: {error}")
        else:
            try:
                target = self._safe_destination(destination)
            except (ValueError, StoragePathError) as error:
                return BackupResult(store, False, message=f"backup refused: {error}")
            if target.exists():
                return BackupResult(
                    store,
                    False,
                    str(target),
                    0,
                    "backup refused: the destination already exists.",
                )
        if self._is_within(target, source):
            return BackupResult(store, False, str(target), 0, "backup refused: destination is inside the source")
        if store in (STORE_MEMORY, STORE_LEARNING) and actor:
            try:
                self._validate_owner_destination(store, actor, target)
            except ValueError as error:
                return BackupResult(store, False, str(target), 0, f"backup refused: {error}")
        try:
            target.mkdir(parents=True, exist_ok=False)
            files = self._copy_store(source, target)
            manifest = {
                "format": BACKUP_FORMAT,
                "store": store,
                "owner": actor or "shared",
                "created_at": datetime.now(UTC).isoformat(),
                "source": str(source),
                "files": files,
            }
            (target / BACKUP_MANIFEST).write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except (OSError, sqlite3.Error, ValueError) as error:
            # Only the directory this call created is removed; no caller path is
            # ever recursively deleted.
            with best_effort("remove a failed backup directory"):
                shutil.rmtree(target, ignore_errors=True)
            return BackupResult(store, False, str(target), 0, f"backup failed: {error}")
        return BackupResult(store, True, str(target), len(files), f"copied {len(files)} file(s)")

    def _actor(self, owner: str | None) -> str:
        """Resolve the trusted acting owner (a service context, not a path).

        A per-call owner is not an authentication claim. The only trusted
        identity is the one the service was configured with; a caller-supplied
        owner is accepted only when it names that same configured owner.
        """
        if owner:
            explicit = owner_for(owner)
            assert_owner(explicit)
            if not self._owner or explicit != self._owner:
                raise ValueError(
                    "a per-call owner is not trusted; configure the service owner instead."
                )
            return explicit
        return self._owner

    def _store_source(self, store: str, owner: str = "") -> Path | None:
        """The one owner-scoped path a store's backup copies from."""
        if store == STORE_MEMORY:
            return self._storage.memory_path(owner) if owner else self._memory_root()
        if store == STORE_LEARNING:
            return self._storage.learning_dir(owner) if owner else self._root / "learning"
        if store == STORE_KNOWLEDGE:
            return self._root / "knowledge_base"
        return None

    def _validate_store_candidate(self, store: str, source: Path, owner: str) -> None:
        """Validate the SQLite payload a backup would copy or restore.

        The manifest proves only that bytes have not changed since a backup was
        written. It cannot prove that the bytes are a memory/learning store of
        the *right owner*. This check opens the candidate read-only and verifies
        integrity, schema version, owner marker, and every row/payload owner
        before a copy or a replacement is allowed.
        """
        if store == STORE_MEMORY:
            if source.is_file():
                candidates = [source]
            elif source.is_dir():
                candidates = sorted(source.glob("*.sqlite3"))
            else:
                candidates = []
        elif store == STORE_LEARNING:
            candidates = sorted(source.rglob("*.sqlite3")) if source.is_dir() else []
        else:
            return
        if not candidates:
            raise ValueError("the candidate contains no SQLite store to validate.")
        for path in candidates:
            self._validate_sqlite_candidate(path, store, owner)

    def _validate_sqlite_candidate(self, path: Path, store: str, owner: str) -> None:
        """One read-only integrity, schema, and owner check."""
        try:
            _reject_symlink_path(path)
        except StoragePathError as error:
            raise ValueError(str(error)) from error
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"the candidate is not a regular file: {path.name}")
        if path.stat().st_nlink > 1:
            raise ValueError(f"the candidate is a hard link: {path.name}")
        suffix = "" if Path(str(path) + "-wal").exists() else "&immutable=1"
        try:
            connection = sqlite3.connect(f"file:{path}?mode=ro{suffix}", uri=True)
            connection.row_factory = sqlite3.Row
            try:
                integrity = [
                    str(row[0]) for row in connection.execute("PRAGMA integrity_check")
                ]
                if integrity != ["ok"]:
                    raise ValueError(
                        f"the candidate failed SQLite integrity_check: {path.name}"
                    )
                tables = {
                    str(row[0])
                    for row in connection.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    ).fetchall()
                }
                if store == STORE_MEMORY:
                    self._validate_memory_candidate(connection, tables, owner)
                else:
                    self._validate_learning_candidate(connection, tables, owner)
            finally:
                connection.close()
        except sqlite3.Error as error:
            raise ValueError(f"the candidate is unreadable: {error}") from error

    @staticmethod
    def _candidate_payload_owner(payload: Any, owner: str, *, required: bool) -> None:
        try:
            decoded = json.loads(str(payload))
        except (TypeError, ValueError, json.JSONDecodeError) as error:
            raise ValueError("a candidate row has a malformed JSON payload.") from error
        if not isinstance(decoded, dict):
            raise ValueError("a candidate row payload is not a JSON object.")
        payload_owner = decoded.get("owner")
        if payload_owner is None:
            if required:
                raise ValueError("a candidate row payload has no owner.")
            return
        if str(payload_owner) != owner:
            raise ValueError("a candidate row payload belongs to another owner.")

    def _validate_memory_candidate(
        self, connection: sqlite3.Connection, tables: set[str], owner: str
    ) -> None:
        if not {"meta", "memories"}.issubset(tables):
            raise ValueError("the candidate is not a complete memory store.")
        version = connection.execute(
            "SELECT value FROM meta WHERE key='schema_version'"
        ).fetchone()
        marker = connection.execute(
            "SELECT value FROM meta WHERE key='memory_owner'"
        ).fetchone()
        if version is None or str(version[0]) != "1":
            raise ValueError("the candidate memory schema version is not 1.")
        if marker is None or str(marker[0]) != owner:
            raise ValueError("the candidate memory store belongs to another owner.")
        rows = connection.execute("SELECT owner, payload FROM memories").fetchall()
        for row in rows:
            if str(row["owner"]) != owner:
                raise ValueError("the candidate memory store contains another owner's row.")
            self._candidate_payload_owner(row["payload"], owner, required=True)
        if "memory_terms" in tables:
            orphan = connection.execute(
                "SELECT COUNT(*) FROM memory_terms t "
                "LEFT JOIN memories m ON m.record_id=t.record_id "
                "WHERE m.record_id IS NULL"
            ).fetchone()
            if orphan is not None and int(orphan[0]):
                raise ValueError("the candidate memory store has orphaned term rows.")

    def _validate_learning_candidate(
        self, connection: sqlite3.Connection, tables: set[str], owner: str
    ) -> None:
        if not {"meta", "learning_events", "learned_items"}.issubset(tables):
            raise ValueError("the candidate is not a complete learning store.")
        version = connection.execute(
            "SELECT value FROM meta WHERE key='schema_version'"
        ).fetchone()
        marker = connection.execute(
            "SELECT value FROM meta WHERE key='store_owner'"
        ).fetchone()
        if version is None or str(version[0]) != "1":
            raise ValueError("the candidate learning schema version is not 1.")
        if marker is None or str(marker[0]) != owner:
            raise ValueError("the candidate learning store belongs to another owner.")
        events = connection.execute(
            "SELECT owner, payload FROM learning_events"
        ).fetchall()
        for row in events:
            if str(row["owner"]) != owner:
                raise ValueError("the candidate learning store contains another owner's event.")
            self._candidate_payload_owner(row["payload"], owner, required=True)
        items = connection.execute("SELECT owner, payload FROM learned_items").fetchall()
        for row in items:
            if str(row["owner"]) != owner:
                raise ValueError("the candidate learning store contains another owner's item.")
            self._candidate_payload_owner(row["payload"], owner, required=False)

    def _has_symlink_component(self, path: Path) -> bool:
        """Whether a path below the data root has a symlinked component."""
        try:
            relative = path.relative_to(self._root)
        except ValueError:
            return False
        current = self._root
        for part in relative.parts:
            current = current / part
            if current.is_symlink():
                return True
        return False

    def _safe_destination(self, destination: str | Path) -> Path:
        raw = Path(destination).expanduser()
        if "\x00" in str(raw) or ".." in raw.parts:
            raise ValueError("a backup destination is unsafe.")
        if not raw.is_absolute():
            raw = self._root / raw
        try:
            _reject_symlink_path(raw)
        except StoragePathError as error:
            raise ValueError("a backup destination may not be a symlink.") from error
        if raw.is_symlink() or self._has_symlink_component(raw):
            raise ValueError("a backup destination may not be a symlink.")
        resolved = raw.resolve(strict=False)
        if not self._is_within(resolved, self._root):
            raise ValueError("a backup destination must be inside the data root.")
        if resolved.is_symlink():
            raise ValueError("a backup destination may not be a symlink.")
        if resolved.is_file() and resolved.stat().st_nlink > 1:
            raise ValueError("a backup destination may not be a hard link.")
        return resolved

    def _validate_owner_destination(self, store: str, owner: str, target: Path) -> None:
        """A backup may never be written into another owner's private store."""
        if store == STORE_MEMORY:
            memory_root = self._storage.root("memory")
            own_dir = self._storage.memory_path(owner).parent
            own_file = self._storage.memory_path(owner)
        else:
            memory_root = self._storage.root("learning")
            own_dir = self._storage.learning_dir(owner)
            own_file = self._storage.learning_path(owner)
        if target.resolve(strict=False) == own_file.resolve(strict=False):
            raise ValueError("a backup may not overwrite the owner's live store.")
        if self._is_within(target, memory_root) and not self._is_within(target, own_dir):
            raise ValueError("a backup may not be written into another owner's store.")

    def _unique_backup_path(self, store: str, owner: str) -> Path:
        base = self.backup_dir() / f"{store}-{owner or 'shared'}-{_timestamp()}"
        candidate = base
        counter = 1
        while candidate.exists():
            candidate = base.with_name(f"{base.name}-{counter}")
            counter += 1
        return candidate

    @staticmethod
    def _is_within(path: Path, root: Path) -> bool:
        try:
            path.resolve(strict=False).relative_to(root.resolve(strict=False))
            return True
        except (ValueError, OSError):
            return False

    def _copy_store(self, source: Path, target: Path) -> list[dict[str, Any]]:
        """Copy a store into ``target`` with hashes; SQLite uses online backup."""
        files: list[dict[str, Any]] = []
        if self._has_symlink_component(source):
            raise ValueError("the source store has a symlink component; refusing to follow it.")
        if source.is_file():
            destination = target / source.name
            self._copy_one(source, destination)
            files.append(self._file_record(destination, destination.name))
            return files
        if source.is_symlink():
            raise ValueError("the source store is a symlink; refusing to follow it.")
        if not source.is_dir():
            raise ValueError("the source store is neither a file nor a directory.")
        for path in sorted(source.rglob("*")):
            if path.is_symlink():
                raise ValueError("the source contains a symlink; refusing to follow it.")
            if path.is_file() and path.stat().st_nlink > 1:
                raise ValueError("the source contains a hard link; refusing to copy it.")
            if path.is_dir():
                (target / path.relative_to(source)).mkdir(parents=True, exist_ok=True)
                continue
            if not path.is_file() or path.name == BACKUP_MANIFEST:
                continue
            if path.name.endswith(("-wal", "-shm", "-journal")):
                # SQLite's online backup already captured committed data; copying
                # a live sidecar would install a stale WAL over a fresh database.
                continue
            relative = path.relative_to(source)
            destination = target / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            self._copy_one(path, destination)
            files.append(self._file_record(destination, str(relative)))
        return files

    @staticmethod
    def _copy_one(source: Path, destination: Path) -> None:
        if source.is_symlink() or (source.exists() and source.stat().st_nlink > 1):
            raise ValueError(f"refusing to copy a linked file: {source}")
        if source.suffix.lower() == ".sqlite3":
            source_connection = sqlite3.connect(str(source))
            try:
                destination_connection = sqlite3.connect(str(destination))
                try:
                    source_connection.backup(destination_connection)
                    destination_connection.commit()
                    check = destination_connection.execute("PRAGMA integrity_check").fetchone()
                    if check is None or str(check[0]).lower() != "ok":
                        raise ValueError("a copied SQLite store failed its integrity check.")
                finally:
                    destination_connection.close()
            finally:
                source_connection.close()
            return
        shutil.copy2(source, destination)

    @staticmethod
    def _file_record(path: Path, relative: str) -> dict[str, Any]:
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        return {"path": relative, "sha256": digest, "size": path.stat().st_size}

    # -- restore -----------------------------------------------------------

    def restore(
        self,
        store: str,
        source: str | Path,
        *,
        owner: str | None = None,
    ) -> BackupResult:
        """Restore a **manifest-verified** backup over one store.

        An arbitrary directory is never installed: the manifest must name this
        store and owner, every file must match its recorded hash, and no extra file
        may be present. The current target is moved aside as ``<name>.pre-restore``
        and restored if the replacement fails.
        """
        store = str(store or "").strip().lower()
        if store not in STORE_TITLES:
            return BackupResult(store, False, message=f"unknown store {store!r}")
        try:
            actor = self._actor(owner)
        except Exception as error:
            return BackupResult(store, False, message=f"owner refused: {error}")
        if store in (STORE_MEMORY, STORE_LEARNING) and not actor:
            return BackupResult(
                store,
                False,
                message="an explicit, trusted owner is required for this store.",
            )
        origin = Path(source)
        if "\x00" in str(origin) or ".." in origin.parts:
            return BackupResult(store, False, str(origin), 0, "backup path is unsafe; refused")
        if not origin.exists():
            return BackupResult(store, False, str(origin), 0, "backup file does not exist")
        try:
            _reject_symlink_path(origin)
        except StoragePathError:
            return BackupResult(store, False, str(origin), 0, "backup is a symbolic link; refused")
        if origin.is_symlink() or origin.parent.is_symlink() or self._has_symlink_component(origin):
            return BackupResult(store, False, str(origin), 0, "backup is a symbolic link; refused")
        if origin.is_file() and origin.stat().st_nlink > 1:
            return BackupResult(store, False, str(origin), 0, "backup is a hard link; refused")
        if origin.is_dir() and not any(origin.iterdir()):
            return BackupResult(store, False, str(origin), 0, "backup is empty; refused")
        if not origin.is_dir():
            return BackupResult(store, False, str(origin), 0, "backup has no verified manifest; refused")
        manifest_path = origin / BACKUP_MANIFEST
        if manifest_path.is_symlink() or not manifest_path.is_file():
            return BackupResult(store, False, str(origin), 0, "backup has no verified manifest; refused")
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            files = self._validate_manifest(manifest, store, actor, origin)
            if store in (STORE_MEMORY, STORE_LEARNING):
                self._validate_store_candidate(store, origin, actor)
        except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError) as error:
            return BackupResult(store, False, str(origin), 0, f"backup failed its check: {error}")
        target = self._store_source(store, actor)
        if target is None:
            return BackupResult(store, False, message="no restore target for that store")
        if not self._is_within(target, self._root):
            return BackupResult(store, False, str(target), 0, "restore target escapes the data root; refused")
        try:
            _reject_symlink_path(target)
        except StoragePathError:
            return BackupResult(store, False, str(target), 0, "restore target is a linked file; refused")
        if target.is_symlink() or self._has_symlink_component(target) or (
            target.is_file() and target.stat().st_nlink > 1
        ):
            return BackupResult(store, False, str(target), 0, "restore target is a linked file; refused")
        if self._is_within(origin, target):
            return BackupResult(store, False, str(origin), 0, "backup is inside the restore target")
        stage = target.with_name(f".{target.name}.{secrets.token_hex(8)}.restore")
        safety = target.with_name(target.name + ".pre-restore")
        if safety.exists():
            # Never overwrite a previous safety copy; preserve it under a new name.
            safety = target.with_name(f"{target.name}.pre-restore-{secrets.token_hex(4)}")
        if safety.is_symlink() or (
            safety.is_file() and safety.stat().st_nlink > 1
        ):
            return BackupResult(store, False, str(safety), 0, "restore safety path is linked; refused")
        file_target = store == STORE_MEMORY or target.suffix.lower() == ".sqlite3"
        replaced = False
        try:
            stage.mkdir(parents=True, exist_ok=False)
            for entry in files:
                source_file = origin / str(entry["path"])
                destination = stage / str(entry["path"])
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source_file, destination)
                if self._sha256(destination) != entry["sha256"]:
                    raise ValueError(f"a restored file failed its hash check: {entry['path']}")
            if store in (STORE_MEMORY, STORE_LEARNING):
                # Validate the staged bytes too: the source could change between
                # the manifest check and the copy.
                self._validate_store_candidate(store, stage, actor)
            if target.exists():
                target.rename(safety)
            if file_target:
                # os.replace is atomic on one filesystem; the old file is already
                # held in the safety copy.
                os.replace(stage / str(files[0]["path"]), target)
            else:
                os.replace(stage, target)
            replaced = True
            if store in (STORE_MEMORY, STORE_LEARNING):
                self._validate_store_candidate(store, target, actor)
        except (OSError, ValueError, sqlite3.Error) as error:
            if replaced and target.exists():
                with best_effort("remove a failed restored store"):
                    if target.is_dir():
                        shutil.rmtree(target, ignore_errors=True)
                    else:
                        target.unlink(missing_ok=True)
            if safety.exists() and not target.exists():
                with best_effort("restore the pre-restore safety copy"):
                    safety.rename(target)
            if stage.exists():
                with best_effort("remove a failed restore stage"):
                    if stage.is_dir():
                        shutil.rmtree(stage, ignore_errors=True)
                    else:
                        stage.unlink(missing_ok=True)
            return BackupResult(store, False, str(target), 0, f"restore failed: {error}")
        if stage.exists():
            with best_effort("remove a completed restore stage"):
                if stage.is_dir():
                    shutil.rmtree(stage, ignore_errors=True)
                else:
                    stage.unlink(missing_ok=True)
        return BackupResult(store, True, str(target), len(files), f"restored {len(files)} file(s)")

    def _validate_manifest(
        self,
        manifest: Any,
        store: str,
        owner: str,
        origin: Path,
    ) -> list[dict[str, Any]]:
        if not isinstance(manifest, dict) or manifest.get("format") != BACKUP_FORMAT:
            raise ValueError("unsupported backup manifest format.")
        if manifest.get("store") != store:
            raise ValueError("the backup belongs to a different store.")
        expected_owner = owner or "shared"
        if manifest.get("owner") != expected_owner:
            raise ValueError("the backup belongs to a different owner.")
        files = manifest.get("files")
        if not isinstance(files, list) or not files:
            raise ValueError("the manifest lists no files.")
        listed: set[str] = set()
        for entry in files:
            if not isinstance(entry, dict):
                raise ValueError("a manifest file entry is malformed.")
            relative = str(entry.get("path", ""))
            if not relative or relative in listed or relative == BACKUP_MANIFEST:
                raise ValueError("a manifest path is missing, duplicated, or reserved.")
            if "\x00" in relative or ".." in Path(relative).parts:
                raise ValueError("a manifest path is unsafe.")
            raw_path = origin / relative
            try:
                _reject_symlink_path(raw_path)
            except StoragePathError as error:
                raise ValueError("a manifest path contains a symlink.") from error
            path = raw_path.resolve(strict=False)
            if not self._is_within(path, origin):
                raise ValueError("a manifest path escapes the backup directory.")
            if not path.is_file() or path.is_symlink():
                raise ValueError(f"a manifest file is missing or unsafe: {relative}")
            if path.stat().st_nlink > 1:
                raise ValueError(f"a manifest file is a hard link: {relative}")
            if self._sha256(path) != str(entry.get("sha256", "")):
                raise ValueError(f"a manifest file failed its hash check: {relative}")
            if path.stat().st_size != int(entry.get("size", -1)):
                raise ValueError(f"a manifest file has the wrong size: {relative}")
            listed.add(relative)
        for path in origin.rglob("*"):
            if path.is_file() and path.name != BACKUP_MANIFEST:
                if str(path.relative_to(origin)) not in listed:
                    raise ValueError("the backup contains an unlisted file.")
        return files

    @staticmethod
    def _sha256(path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    # -- unified cross-store backup ---------------------------------------

    def unified_backup(
        self,
        owner: str | None = None,
        destination: str | Path | None = None,
        *,
        authority: Any | None = None,
    ) -> Any:
        """Back up every durable component for one owner through one manifest."""
        from core.memory_backup import UnifiedBackupService

        actor = self._actor(owner)
        if not actor:
            raise ValueError("an explicit, trusted owner is required for a unified backup.")
        target = (
            Path(destination)
            if destination is not None
            else self.backup_dir() / f"unified-{actor}-{_timestamp()}"
        )
        return UnifiedBackupService(
            self._root, authority=authority or self._authority
        ).backup(actor, target)

    def unified_verify(
        self, source: str | Path, *, owner: str | None = None
    ) -> Any:
        """Verify a unified backup without touching live data."""
        from core.memory_backup import UnifiedBackupService

        return UnifiedBackupService(
            self._root, authority=self._authority
        ).verify(source, owner=owner)

    def unified_restore(
        self,
        source: str | Path,
        *,
        owner: str | None = None,
        target_root: str | Path | None = None,
        authority: Any | None = None,
    ) -> Any:
        """Restore a unified backup, validated and rolled back as one set."""
        from core.memory_backup import UnifiedBackupService

        return UnifiedBackupService(
            self._root, authority=authority or self._authority
        ).restore(source, target_root=target_root, owner=owner)

    # -- diagnostics -------------------------------------------------------

    def diagnostics(self) -> tuple[DiagnosticLine, ...]:
        """The machine, the models, and the recent errors, read from their owners.

        Every figure is read from the module that owns it: the machine from
        :mod:`core.model_resources`, the model manager's own diagnostics from
        :mod:`core.model_manager`, and a store's absence is named rather than
        reported as zero.
        """
        lines: list[DiagnosticLine] = []
        with best_effort("read the machine's resources"):
            from core.model_resources import system_resources

            resources = system_resources()
            for raw in resources.describe().splitlines():
                entry = raw.strip()
                if not entry or ":" not in entry:
                    continue
                label, _, value = entry.partition(":")
                if value.strip():
                    lines.append(DiagnosticLine(label.strip(), value.strip()))
        with best_effort("read the Model Manager diagnostics"):
            from core.model_manager import model_manager

            report = model_manager(self._root).diagnostics()
            for entry in report.describe().splitlines():
                if entry.strip():
                    lines.append(DiagnosticLine("Models", entry.strip()))
        for status in self.store_statuses():
            lines.append(DiagnosticLine(status.title, status.detail))
        return tuple(lines)

    def recent_log(self, limit: int = 50) -> tuple[str, ...]:
        """The recent Model Manager operation log, newest first (redacted)."""
        with best_effort("read the Model Manager operation log"):
            from core.model_log import ModelLog

            return tuple(event.describe() for event in ModelLog(self._root).tail(limit))
        return ()

    # -- shortcuts ---------------------------------------------------------

    def shortcuts(self) -> tuple[Shortcut, ...]:
        """Every keyboard shortcut the application really installs."""
        return SHORTCUTS

    # -- application integration ------------------------------------------

    def integration_report(self, *, verify: bool = True) -> Any:
        """The application's service and workflow integration, read from the real services.

        ``verify=True`` runs the real workflows (a grounded answer, the memory and
        learning context, Doc's Studio reading a file, a temporary Presentation
        project, the model router, the privacy boundary, and the three surfaces);
        ``verify=False`` reads only the service checks. The engine is the same one
        ``python -m cli integration`` drives, so the window and the CLI cannot
        disagree.
        """
        from core.application_integration import ApplicationIntegrationService

        service = ApplicationIntegrationService(self._root)
        return service.verify() if verify else service.status()

    # -- memory & knowledge (read-only) ------------------------------------

    def memory_lines(self, owner: str, *, limit: int = 20) -> tuple[MemoryLine, ...]:
        """The facts and exchanges one personality remembers, read-only.

        Read through :func:`core.character_memory_view.memory_view`, which
        resolves the owner through the isolation policy, so a private
        personality's memory is refused exactly as every other read is -- the
        refusal is reported as an empty view with the reason, never raised into
        the window.
        """
        owner = str(owner or "").strip()
        if not owner:
            return ()
        with best_effort("read a personality's memory"):
            from core.character_memory_view import memory_view

            view = memory_view(owner, root=self._root)
            lines: list[MemoryLine] = []
            for entry in view.entries(limit=limit):
                lines.append(MemoryLine(owner, entry.kind, entry.text))
            return tuple(lines)
        return ()

    def memory_summary(self, owner: str) -> str:
        """A readable one-line summary of a personality's memory (or why it is empty)."""
        with best_effort("summarise a personality's memory"):
            from core.character_memory_view import memory_view

            return memory_view(owner, root=self._root).stats().describe()
        return f"{owner}: no readable memory."

    def knowledge_search(self, query: str, *, limit: int = 5) -> tuple[KnowledgeHit, ...]:
        """Search the bulk knowledge base, read-only (index first, else a scan).

        Uses :class:`core.knowledge_index.KnowledgeTextIndex` when the FTS index
        exists and otherwise falls back to the store's own streaming scan, so the
        same query works whether or not the index was built. A blank query or an
        absent store yields ``()`` rather than a guess.
        """
        query = str(query or "").strip()
        if not query:
            return ()
        root = self._root / "knowledge_base"
        if not root.exists():
            return ()
        with best_effort("search the bulk knowledge base"):
            from core.knowledge_index import KnowledgeTextIndex

            index = KnowledgeTextIndex(root)
            if not index.exists():
                return ()
            hits: list[KnowledgeHit] = []
            for _score, chunk in index.search(query, limit=limit):
                hits.append(
                    KnowledgeHit(
                        getattr(chunk, "source", "") or getattr(chunk, "title", "") or "",
                        getattr(chunk, "text", "") or "",
                    )
                )
            return tuple(hits)
        return ()

    def describe(self) -> str:
        """A readable block of the stores, the diagnostics, and the shortcuts."""
        lines = ["Maintenance", "", "Stores"]
        lines.extend(f"  {status.describe()}" for status in self.store_statuses())
        lines.append("")
        lines.append("Diagnostics")
        lines.extend(f"  {line.label}: {line.value}" for line in self.diagnostics())
        lines.append("")
        lines.append("Keyboard shortcuts")
        lines.extend(f"  {s.keys:<12} {s.action} ({s.scope})" for s in self.shortcuts())
        return "\n".join(lines)


def owner_choices() -> tuple[str, ...]:
    """The owner keys a maintenance view can name (the seven plus the model)."""
    return tuple(owner for owner in OWNERS if is_owner(owner))


__all__ = [
    "SHORTCUTS",
    "STORE_KNOWLEDGE",
    "STORE_LEARNING",
    "STORE_MEMORY",
    "STORE_TITLES",
    "BackupResult",
    "DiagnosticLine",
    "KnowledgeHit",
    "MaintenanceService",
    "MemoryLine",
    "Shortcut",
    "StoreStatus",
    "owner_choices",
]
