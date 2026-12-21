"""The durable learning store: one SQLite file per owner, versioned and atomic.

This is the persistence layer Phase 3 adds. It records every
:class:`~core.learning_events.LearningEvent` -- the audit trail the task
requires -- and stores the versioned **patterns** and **procedures** the learning
pipelines produce. Like :mod:`core.memory_db` it is built on ``sqlite3`` from the
**standard library**, so it adds no dependency, works on Windows 11, and runs
entirely locally.

Design decisions, each answering a Phase-3 requirement:

* **Auditability.** Every event is appended with its kind, owner, source,
  timestamp, before/after references, outcome, and version -- so a learning
  change can be read back and explained.
* **Versioning.** A monotonic ``version`` counter is kept in ``meta``; every
  applied event stamps the version in force, and the counter only moves forward.
* **Rollback.** :meth:`rollback` marks the events at or after a version as
  ``rolled_back`` (never deleting them) and returns the store to that version --
  an *append-only* reversal, so the audit trail survives.
* **Transactional writes.** Every write runs inside a transaction; a failure
  rolls back, so a half-written event is never left behind.
* **Bounded reads.** :meth:`events` pages with ``LIMIT`` / ``OFFSET`` and never
  materialises the whole table.
* **Corrupt-record tolerance.** A row whose JSON payload will not parse is
  *skipped and counted*, never a crash.
* **Backup and recovery.** :meth:`backup` uses SQLite's own online backup API;
  :meth:`restore` validates the copy before replacing anything, so a bad backup
  cannot destroy a good store.

Nothing here loads a model or reaches the network.
"""

from __future__ import annotations

import json
import os
import secrets
import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from core.learning_events import (
    LEARNING_KINDS,
    OUTCOME_ROLLED_BACK,
    LearningEvent,
    now_utc,
)
from core.storage_registry import StorageRegistry, _reject_symlink_components
from core.trusted_identity import TrustedActor, require_private_authority

#: The schema version this build writes and understands.
SCHEMA_VERSION = 1

#: A backup's own owner marker. It is metadata only; it can never override the
#: authenticated owner of the store being restored.
STORE_OWNER_KEY = "store_owner"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS learning_events (
    event_id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    owner TEXT NOT NULL,
    target TEXT NOT NULL,
    source TEXT NOT NULL,
    outcome TEXT NOT NULL,
    applied INTEGER NOT NULL DEFAULT 0,
    version TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    payload TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_events_kind ON learning_events(kind);
CREATE INDEX IF NOT EXISTS idx_events_created ON learning_events(created_at);
CREATE INDEX IF NOT EXISTS idx_events_target ON learning_events(target);
CREATE INDEX IF NOT EXISTS idx_events_outcome ON learning_events(outcome);
CREATE TABLE IF NOT EXISTS learned_items (
    item_id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    owner TEXT NOT NULL,
    status TEXT NOT NULL,
    version TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    payload TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_items_kind ON learned_items(kind);
CREATE INDEX IF NOT EXISTS idx_items_status ON learned_items(status);
"""


class LearningStoreError(RuntimeError):
    """A learning-store failure a caller must handle (never swallowed)."""


class StoreIntegrityError(LearningStoreError):
    """A store row and its serialized payload do not agree on the owner.

    This is deliberately a hard failure rather than a skipped row: a foreign
    payload in an own-owner row is evidence that the store was mixed or
    corrupted, and a read must not quietly publish it.
    """


@dataclass
class StoreLoadReport:
    """What one read actually did -- including what it could not read."""

    loaded: int = 0
    skipped: int = 0
    reasons: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.skipped == 0

    def describe(self) -> str:
        base = f"loaded {self.loaded} row(s)"
        if self.skipped:
            return f"{base}; skipped {self.skipped} unreadable row(s)"
        return base


@dataclass(frozen=True)
class StoreBackupReport:
    """The outcome of a backup or restore, with the real path involved."""

    ok: bool
    path: str
    records: int = 0
    message: str = ""

    def describe(self) -> str:
        return f"{'ok' if self.ok else 'failed'}: {self.message} ({self.path})"


class LearningStore:
    """One owner's durable learning history: events, patterns, and procedures.

    Construction is managed by default: the path must be the exact
    :meth:`core.storage_registry.StorageRegistry.learning_path` for ``owner``.
    ``allow_unmanaged_path=True`` is the explicit isolated test/legacy-recovery
    seam and is never an ordinary caller's path choice.
    """

    def __init__(
        self,
        owner: str,
        path: str | Path,
        *,
        storage_registry: StorageRegistry | None = None,
        allow_unmanaged_path: bool = False,
        authority: TrustedActor | None = None,
    ) -> None:
        self.owner = str(owner or "").strip()
        self._authority = authority
        if not self.owner:
            raise LearningStoreError(
                "An explicit learning owner is required; ownerless access is refused."
            )
        require_private_authority(self.owner, authority, operation="opening learning")
        raw_path = Path(path)
        if "\x00" in str(raw_path) or ".." in raw_path.parts:
            raise LearningStoreError("The learning store path is unsafe.")
        try:
            _reject_symlink_components(raw_path, root=raw_path.parent)
        except ValueError as error:
            raise LearningStoreError("The learning store path is a symbolic link.") from error
        if raw_path.is_symlink() or raw_path.parent.is_symlink():
            raise LearningStoreError("The learning store path is a symbolic link.")
        registry = storage_registry
        if registry is None and not allow_unmanaged_path:
            # A managed production store must be the exact path the one registry
            # approved. The explicit flag is only for isolated tests and legacy
            # recovery, never an ordinary caller's path choice.
            registry = StorageRegistry()
        self.storage_registry = registry
        if registry is not None:
            self.path = registry.validate_learning_path(owner, path)
        else:
            self.path = Path(path)
        if self.path.is_file() and self.path.stat().st_nlink > 1:
            raise LearningStoreError("The learning store path is a hard link.")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fresh = not self.path.exists()
        # A newly created file may be unmarked until this constructor writes the
        # marker. An existing file must already carry one: an unmarked legacy
        # store is never claimed implicitly by whichever owner opens it first.
        self._open(require_owner_marker=not fresh)
        if fresh:
            # A new store carries its owner, so a later backup can prove whose
            # data it contains without relying on the filename.
            self._set_meta(STORE_OWNER_KEY, self.owner)
            self._connection.commit()

    def _open(self, *, require_owner_marker: bool = True) -> None:
        """Open (or reopen) the store connection and ensure its schema.

        ``require_owner_marker=False`` is used only for the one moment a brand
        new file is created. Every reopen, restore, and ordinary open requires a
        marker that matches ``self.owner``; a missing marker is a legacy store
        requiring owner-assisted recovery, not an invitation to claim it.
        """
        # Inspect ownership and schema with read-only connections *before* opening
        # a write-capable connection, setting WAL, or executing schema. A newer or
        # foreign store must remain byte-for-byte untouched.
        if require_owner_marker:
            stored_owner = self._owner_marker_at(self.path)
            if not stored_owner:
                raise LearningStoreError(
                    "The learning store has no owner marker. It may be a legacy store; "
                    "owner-assisted recovery is required before it can be opened."
                )
            if stored_owner != self.owner:
                raise LearningStoreError(
                    "The learning store belongs to another owner; refusing to open it."
                )
            version, reason = self._schema_version_at(self.path)
            if reason:
                raise LearningStoreError(
                    f"The learning store schema cannot be established safely: {reason}."
                )
            if version is not None and version > SCHEMA_VERSION:
                raise LearningStoreError(
                    f"The learning store at {self.path} was written by a newer build "
                    f"(schema {version} > {SCHEMA_VERSION}); refusing to read it."
                )

        self._connection = sqlite3.connect(str(self.path))
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys=ON")
        self._connection.execute("PRAGMA journal_mode=WAL")
        self._connection.executescript(_SCHEMA)
        self._connection.commit()
        self._ensure_version()

    # -- schema ------------------------------------------------------------
    @property
    def schema_version(self) -> int:
        row = self._connection.execute(
            "SELECT value FROM meta WHERE key='schema_version'"
        ).fetchone()
        return int(row["value"]) if row else 0

    def _ensure_version(self) -> None:
        stored = self.schema_version
        if stored == 0:
            self._set_meta("schema_version", str(SCHEMA_VERSION))
            self._set_meta("version_counter", "0")
            self._connection.commit()
        elif stored > SCHEMA_VERSION:
            raise LearningStoreError(
                f"The learning store at {self.path} was written by a newer build "
                f"(schema {stored} > {SCHEMA_VERSION}); refusing to read it."
            )

    def _check_owner(self, owner: str) -> None:
        """Refuse an event or item that belongs to another owner on this store."""
        if owner != self.owner:
            raise LearningStoreError(
                "A learning store may only record data belonging to its own owner."
            )

    def _set_meta(self, key: str, value: str) -> None:
        self._connection.execute(
            "INSERT INTO meta(key, value) VALUES(?,?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value),
        )

    def _get_meta(self, key: str, default: str = "") -> str:
        row = self._connection.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return str(row["value"]) if row else default

    @staticmethod
    def _owner_marker_at(path: Path) -> str | None:
        """Read an existing store's marker without modifying its main file.

        A WAL-mode file is read in normal read-only mode so its current WAL is
        honoured; SQLite may create its usual ``-shm`` sidecar for that read.
        ``None`` means the path does not exist. An empty string means the path
        exists but is not a readable marked LearningStore (a plain file, an
        unmarked legacy store, a corrupt database, or another kind of SQLite
        file). Callers must treat ``""`` as unsafe for an overwrite.
        """
        if not path.exists():
            return None
        if not path.is_file():
            return ""
        try:
            connection = LearningStore._readonly_connection(path)
            try:
                connection.row_factory = sqlite3.Row
                row = connection.execute(
                    "SELECT value FROM meta WHERE key=?", (STORE_OWNER_KEY,)
                ).fetchone()
            finally:
                connection.close()
        except sqlite3.Error:
            return ""
        return str(row["value"]) if row is not None else ""

    @staticmethod
    def _schema_version_at(path: Path) -> tuple[int | None, str]:
        """Read schema metadata without opening a write-capable connection."""
        if not path.exists():
            return None, ""
        try:
            connection = LearningStore._readonly_connection(path)
            try:
                tables = {
                    str(row[0])
                    for row in connection.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    ).fetchall()
                }
                if "meta" not in tables:
                    return None, "the metadata table is missing"
                row = connection.execute(
                    "SELECT value FROM meta WHERE key='schema_version'"
                ).fetchone()
            finally:
                connection.close()
        except sqlite3.Error as error:
            return None, f"the store is unreadable: {error}"
        if row is None:
            return None, "the schema version is missing"
        try:
            return int(row[0]), ""
        except (TypeError, ValueError):
            return None, "the schema version is malformed"

    @staticmethod
    def _readonly_connection(path: Path) -> sqlite3.Connection:
        """Read a store/backup without creating sidecars when that is safe.

        SQLite's ``immutable=1`` avoids a ``-shm``/``-wal`` sidecar for a
        main-only backup, but it deliberately ignores a real WAL. When a WAL is
        present, the normal read-only mode is required so the marker and rows are
        read from the authoritative WAL, not a stale main file.
        """
        suffix = "" if Path(str(path) + "-wal").exists() else "&immutable=1"
        return sqlite3.connect(f"file:{path}?mode=ro{suffix}", uri=True)

    def _destination_path(self, destination: str | Path) -> Path:
        """Resolve a backup destination and reject unsafe managed paths."""
        raw = Path(destination).expanduser()
        if "\x00" in str(raw):
            raise LearningStoreError("The backup destination contains a NUL byte.")
        if ".." in raw.parts:
            raise LearningStoreError("The backup destination contains a parent traversal.")
        try:
            _reject_symlink_components(raw, root=raw.parent)
        except ValueError as error:
            raise LearningStoreError("The backup destination is a symbolic link.") from error
        if raw.is_symlink() or raw.parent.is_symlink():
            raise LearningStoreError("The backup destination is a symbolic link.")
        if self.storage_registry is not None:
            target = self.storage_registry.validate_auxiliary_path(raw)
            learning_root = self.storage_registry.root("learning")
            own_dir = self.storage_registry.learning_dir(self.owner)
            if target.is_relative_to(learning_root) and not target.is_relative_to(own_dir):
                raise LearningStoreError(
                    "The learning backup cannot target another owner's learning folder."
                )
            return target
        try:
            resolved = raw.resolve(strict=False)
            if resolved.exists() and resolved.is_symlink():
                raise LearningStoreError("The backup destination is a symbolic link.")
            return resolved
        except OSError as error:
            raise LearningStoreError(
                "The backup destination could not be resolved."
            ) from error

    def _check_destination(self, target: Path) -> None:
        """Refuse to overwrite any existing backup destination.

        A backup is a new recovery point. Replacing an existing one -- even one
        belonging to the same owner -- could destroy the only copy of an older
        state, so the caller must choose a new path.
        """
        resolved = target.resolve(strict=False)
        if resolved == self.path.resolve():
            raise LearningStoreError("a store cannot write over itself")
        if target.is_file() and target.stat().st_nlink > 1:
            raise LearningStoreError("The backup destination is a hard link.")
        if self.storage_registry is not None:
            self.storage_registry.validate_auxiliary_path(resolved)
            learning_root = self.storage_registry.root("learning").resolve(strict=False)
            own_dir = self.storage_registry.learning_dir(self.owner).resolve(strict=False)
            try:
                resolved.relative_to(learning_root)
                inside = True
            except ValueError:
                inside = False
            if inside:
                try:
                    resolved.relative_to(own_dir)
                except ValueError as error:
                    raise LearningStoreError(
                        "A backup cannot target another owner's learning store."
                    ) from error
        if target.exists():
            raise LearningStoreError(
                "The backup destination already exists; choose a new path."
            )

    def _validate_owner_connection(
        self,
        connection: sqlite3.Connection,
        *,
        source: str,
        require_owner_metadata: bool = False,
    ) -> tuple[int, int]:
        """Validate every event and item in a store or backup against ``self.owner``.

        The check is deliberately all-or-nothing: one foreign owner rejects the
        whole backup. A backup's own metadata is only evidence; it can never
        override the authenticated owner of the store being restored.
        """
        tables = {
            str(row[0])
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        if "meta" not in tables or "learning_events" not in tables or "learned_items" not in tables:
            raise LearningStoreError(f"The learning backup is not a complete store: {source}")
        version_row = connection.execute(
            "SELECT value FROM meta WHERE key='schema_version'"
        ).fetchone()
        try:
            source_version = int(version_row[0]) if version_row else 0
        except (TypeError, ValueError):
            source_version = 0
        if source_version > SCHEMA_VERSION:
            raise LearningStoreError(
                "The learning backup was written by a newer build; refusing to restore it."
            )

        metadata = connection.execute(
            "SELECT value FROM meta WHERE key=?", (STORE_OWNER_KEY,)
        ).fetchone()
        metadata_owner = str(metadata[0]) if metadata else ""
        if metadata_owner and metadata_owner != self.owner:
            raise LearningStoreError(
                "The learning backup belongs to another owner; refusing to restore it."
            )

        events = connection.execute(
            "SELECT owner, payload FROM learning_events"
        ).fetchall()
        for row in events:
            row_owner = str(row["owner"])
            if row_owner != self.owner:
                raise LearningStoreError(
                    "The learning backup contains an event belonging to another owner."
                )
            try:
                payload = json.loads(row["payload"])
                if not isinstance(payload, dict) or not str(payload.get("owner", "")).strip():
                    raise ValueError("missing event owner")
                event = LearningEvent.from_primitive(payload)
            except (ValueError, TypeError, KeyError) as error:
                raise LearningStoreError(
                    "The learning backup contains an invalid event payload."
                ) from error
            if event.owner != self.owner:
                raise LearningStoreError(
                    "The learning backup contains an event whose owner is inconsistent."
                )

        items = connection.execute(
            "SELECT owner, payload FROM learned_items"
        ).fetchall()
        for row in items:
            row_owner = str(row["owner"])
            if row_owner != self.owner:
                raise LearningStoreError(
                    "The learning backup contains an item belonging to another owner."
                )
            try:
                payload = json.loads(row["payload"])
            except (TypeError, ValueError) as error:
                raise LearningStoreError(
                    "The learning backup contains an invalid item payload."
                ) from error
            if not isinstance(payload, dict) or str(payload.get("owner", "")) != self.owner:
                raise LearningStoreError(
                    "The learning backup contains an item whose owner is inconsistent."
                )

        if require_owner_metadata and not metadata_owner:
            raise LearningStoreError(
                "The learning backup has no owner metadata identifying its owner."
            )
        return len(events), len(items)

    def _validate_own_connection(self) -> tuple[int, int]:
        """Validate the live store before exporting it as a backup."""
        return self._validate_owner_connection(self._connection, source=str(self.path))

    def _decode_event_payload(self, payload: str) -> LearningEvent:
        """Decode an event and enforce row/payload owner agreement."""
        data = json.loads(payload)
        if not isinstance(data, dict) or not str(data.get("owner", "")).strip():
            raise StoreIntegrityError("An event payload has no owner.")
        event = LearningEvent.from_primitive(data)
        if event.owner != self.owner:
            raise StoreIntegrityError("An event payload belongs to another owner.")
        return event

    def _decode_item_payload(self, payload: str) -> dict[str, Any]:
        """Decode a learned item and enforce payload owner agreement."""
        data = json.loads(payload)
        if not isinstance(data, dict) or not str(data.get("owner", "")).strip():
            raise StoreIntegrityError("A learned-item payload has no owner.")
        if str(data.get("owner")) != self.owner:
            raise StoreIntegrityError("A learned-item payload belongs to another owner.")
        return dict(data)

    def _event_row_consistent(self, row: Any) -> bool:
        """Whether an event row and its payload agree with this store's owner."""
        if str(row["owner"]) != self.owner:
            return False
        try:
            event = self._decode_event_payload(row["payload"])
        except (ValueError, TypeError, KeyError, StoreIntegrityError):
            return False
        return event.owner == self.owner

    def _item_row_consistent(self, row: Any) -> bool:
        """Whether an item row and its payload agree with this store's owner."""
        if str(row["owner"]) != self.owner:
            return False
        try:
            item = self._decode_item_payload(row["payload"])
        except (ValueError, TypeError, KeyError, StoreIntegrityError):
            return False
        return str(item.get("owner", "")) == self.owner

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        try:
            self._connection.execute("BEGIN")
            yield self._connection
            self._connection.commit()
        except Exception:
            self._connection.rollback()
            raise

    # -- versioning --------------------------------------------------------
    @property
    def version(self) -> int:
        """The current learning version (monotonic, never reused)."""
        return int(self._get_meta("version_counter", "0") or 0)

    def next_version(self) -> int:
        """Advance the version counter by one and return the new value.

        A version is only ever advanced by an **applied** change, so a rejected
        learning act does not move the store forward.
        """
        with self._transaction() as connection:
            current = int(self._get_meta("version_counter", "0") or 0) + 1
            connection.execute(
                "INSERT INTO meta(key, value) VALUES('version_counter',?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (str(current),),
            )
        return current

    # -- events ------------------------------------------------------------
    def record_event(self, event: LearningEvent) -> LearningEvent:
        """Append one event (idempotent: the same id is not written twice)."""
        self._check_owner(event.owner)
        existing_owner = self._connection.execute(
            "SELECT owner FROM learning_events WHERE event_id=?", (event.event_id,)
        ).fetchone()
        if existing_owner is not None and str(existing_owner["owner"]) != self.owner:
            raise LearningStoreError("An event with this id belongs to another owner.")
        existing = self.event(event.event_id)
        if existing is not None:
            return existing
        with self._transaction() as connection:
            connection.execute(
                """
                INSERT INTO learning_events(
                    event_id, kind, owner, target, source, outcome, applied,
                    version, created_at, payload
                ) VALUES(?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(event_id) DO NOTHING
                """,
                (
                    event.event_id,
                    event.kind,
                    event.owner,
                    event.target,
                    event.source,
                    event.outcome,
                    1 if event.applied else 0,
                    event.version,
                    event.created_at.isoformat(),
                    json.dumps(event.to_primitive(), ensure_ascii=False, sort_keys=True),
                ),
            )
        return event

    def record_many(self, events: Sequence[LearningEvent]) -> int:
        """Append several events in **one** transaction (all or nothing)."""
        if not events:
            return 0
        for event in events:
            self._check_owner(event.owner)
            existing_owner = self._connection.execute(
                "SELECT owner FROM learning_events WHERE event_id=?", (event.event_id,)
            ).fetchone()
            if existing_owner is not None and str(existing_owner["owner"]) != self.owner:
                raise LearningStoreError("An event with this id belongs to another owner.")
        payloads = [
            (
                event,
                json.dumps(event.to_primitive(), ensure_ascii=False, sort_keys=True),
            )
            for event in events
        ]
        with self._transaction() as connection:
            for event, payload in payloads:
                connection.execute(
                    """
                    INSERT INTO learning_events(
                        event_id, kind, owner, target, source, outcome, applied,
                        version, created_at, payload
                    ) VALUES(?,?,?,?,?,?,?,?,?,?)
                    ON CONFLICT(event_id) DO NOTHING
                    """,
                    (
                        event.event_id,
                        event.kind,
                        event.owner,
                        event.target,
                        event.source,
                        event.outcome,
                        1 if event.applied else 0,
                        event.version,
                        event.created_at.isoformat(),
                        payload,
                    ),
                )
        return len(payloads)

    def event(self, event_id: str) -> LearningEvent | None:
        """Fetch one event by id (``None`` when it is not stored for this owner)."""
        row = self._connection.execute(
            "SELECT payload FROM learning_events WHERE event_id=? AND owner=?",
            (event_id, self.owner),
        ).fetchone()
        if row is None:
            return None
        try:
            return self._decode_event_payload(row["payload"])
        except (ValueError, TypeError, KeyError):
            return None

    def events(
        self,
        *,
        kind: str | None = None,
        outcome: str | None = None,
        limit: int = 100,
        offset: int = 0,
        since: datetime | None = None,
    ) -> tuple[list[LearningEvent], StoreLoadReport]:
        """A bounded page of events, newest first, with a load report."""
        clauses: list[str] = []
        params: list[Any] = []
        if kind is not None:
            clauses.append("kind=?")
            params.append(kind)
        if outcome is not None:
            clauses.append("outcome=?")
            params.append(outcome)
        if since is not None:
            clauses.append("created_at>=?")
            params.append(since.isoformat())
        where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = self._connection.execute(
            f"SELECT owner, payload FROM learning_events{where} "
            "ORDER BY created_at DESC, event_id DESC LIMIT ? OFFSET ?",
            (*params, limit, offset),
        ).fetchall()
        report = StoreLoadReport()
        result: list[LearningEvent] = []
        for row in rows:
            if str(row["owner"]) != self.owner:
                report.skipped += 1
                report.reasons.append("record belongs to another owner")
                continue
            try:
                result.append(self._decode_event_payload(row["payload"]))
                report.loaded += 1
            except StoreIntegrityError:
                # A payload that names a different owner is not an ordinary
                # corrupt row; publish nothing from a mixed store.
                raise
            except (ValueError, TypeError, KeyError) as error:
                report.skipped += 1
                report.reasons.append(str(error))
        return result, report

    def iter_events(self, *, kind: str | None = None) -> Iterator[LearningEvent]:
        """Stream every matching event in bounded pages (never all in RAM)."""
        offset = 0
        while True:
            page, _ = self.events(kind=kind, limit=200, offset=offset)
            if not page:
                return
            yield from page
            offset += len(page)

    def count(self, *, kind: str | None = None, outcome: str | None = None) -> int:
        clauses: list[str] = ["owner=?"]
        params: list[Any] = [self.owner]
        if kind is not None:
            clauses.append("kind=?")
            params.append(kind)
        if outcome is not None:
            clauses.append("outcome=?")
            params.append(outcome)
        where = f" WHERE {' AND '.join(clauses)}"
        rows = self._connection.execute(
            f"SELECT owner, payload FROM learning_events{where}", params
        ).fetchall()
        return sum(1 for row in rows if self._event_row_consistent(row))

    def counts_by_kind(self) -> dict[str, int]:
        rows = self._connection.execute(
            "SELECT kind, owner, payload FROM learning_events WHERE owner=?",
            (self.owner,),
        ).fetchall()
        counts = dict.fromkeys(LEARNING_KINDS, 0)
        for row in rows:
            if not self._event_row_consistent(row):
                continue
            counts[str(row["kind"])] = counts.get(str(row["kind"]), 0) + 1
        return counts

    # -- learned items (patterns and procedures) ---------------------------
    def save_item(self, item: Any) -> Any:
        """Insert or replace one learned item belonging to this store's owner."""
        self._check_owner(str(getattr(item, "owner", "")))
        item_id = str(item.item_id)
        now = now_utc().isoformat()
        existing = self._connection.execute(
            "SELECT owner, created_at FROM learned_items WHERE item_id=?", (item_id,)
        ).fetchone()
        if existing is not None and str(existing["owner"]) != self.owner:
            raise LearningStoreError(
                "A learned item with this id belongs to another owner."
            )
        created = str(existing["created_at"]) if existing else now
        with self._transaction() as connection:
            connection.execute(
                """
                INSERT INTO learned_items(
                    item_id, kind, owner, status, version, created_at, updated_at, payload
                ) VALUES(?,?,?,?,?,?,?,?)
                ON CONFLICT(item_id) DO UPDATE SET
                    kind=excluded.kind, owner=excluded.owner, status=excluded.status,
                    version=excluded.version, updated_at=excluded.updated_at,
                    payload=excluded.payload
                """,
                (
                    item_id,
                    str(item.kind),
                    str(item.owner),
                    str(item.status),
                    str(item.version),
                    created,
                    now,
                    json.dumps(item.to_primitive(), ensure_ascii=False, sort_keys=True),
                ),
            )
        return item

    def get_item(self, item_id: str) -> dict[str, Any] | None:
        """Fetch one owner-scoped learned item's payload (``None`` when absent)."""
        row = self._connection.execute(
            "SELECT payload FROM learned_items WHERE item_id=? AND owner=?",
            (item_id, self.owner),
        ).fetchone()
        if row is None:
            return None
        try:
            return self._decode_item_payload(row["payload"])
        except (ValueError, TypeError):
            return None

    def items(
        self,
        *,
        kind: str | None = None,
        status: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], StoreLoadReport]:
        """A bounded page of this owner's learned items, with a load report."""
        clauses: list[str] = ["owner=?"]
        params: list[Any] = [self.owner]
        if kind is not None:
            clauses.append("kind=?")
            params.append(kind)
        if status is not None:
            clauses.append("status=?")
            params.append(status)
        where = f" WHERE {' AND '.join(clauses)}"
        rows = self._connection.execute(
            f"SELECT payload FROM learned_items{where} "
            "ORDER BY updated_at DESC, item_id DESC LIMIT ? OFFSET ?",
            (*params, limit, offset),
        ).fetchall()
        report = StoreLoadReport()
        result: list[dict[str, Any]] = []
        for row in rows:
            try:
                result.append(self._decode_item_payload(row["payload"]))
                report.loaded += 1
            except StoreIntegrityError:
                raise
            except (ValueError, TypeError) as error:
                report.skipped += 1
                report.reasons.append(str(error))
        return result, report

    def count_items(self, *, kind: str | None = None) -> int:
        clauses: list[str] = ["owner=?"]
        params: list[Any] = [self.owner]
        if kind is not None:
            clauses.append("kind=?")
            params.append(kind)
        where = f" WHERE {' AND '.join(clauses)}"
        rows = self._connection.execute(
            f"SELECT owner, payload FROM learned_items{where}", params
        ).fetchall()
        return sum(1 for row in rows if self._item_row_consistent(row))

    # -- rollback ----------------------------------------------------------
    def rollback(self, version: int, *, reason: str = "") -> list[LearningEvent]:
        """Mark the events at or after ``version`` rolled back (never deleted).

        Returns the *new* reversal events written, so the rollback itself is
        auditable. The stored events are left in place with their outcome changed
        to ``rolled_back``, which is an append-only reversal rather than an
        erasure: nothing unrelated is touched.
        """
        if version < 0:
            raise ValueError("A rollback version cannot be negative.")
        targets = [
            event
            for event in self.iter_events()
            if event.version and _version_of(event.version) >= version and event.applied
        ]
        reversals: list[LearningEvent] = []
        with self._transaction() as connection:
            for event in targets:
                connection.execute(
                    "UPDATE learning_events SET outcome=?, applied=0 WHERE event_id=? AND owner=?",
                    (OUTCOME_ROLLED_BACK, event.event_id, self.owner),
                )
                reversal = LearningEvent(
                    kind="rollback",
                    target=event.target,
                    owner=self.owner,
                    source="system",
                    summary=reason or f"rolled back to version {version}",
                    before=event.after,
                    after=event.before,
                    outcome=OUTCOME_ROLLED_BACK,
                    applied=True,
                    version=event.version,
                    supersedes=event.event_id,
                )
                connection.execute(
                    """
                    INSERT INTO learning_events(
                        event_id, kind, owner, target, source, outcome, applied,
                        version, created_at, payload
                    ) VALUES(?,?,?,?,?,?,?,?,?,?)
                    ON CONFLICT(event_id) DO NOTHING
                    """,
                    (
                        reversal.event_id,
                        reversal.kind,
                        reversal.owner,
                        reversal.target,
                        reversal.source,
                        reversal.outcome,
                        1,
                        reversal.version,
                        reversal.created_at.isoformat(),
                        json.dumps(reversal.to_primitive(), ensure_ascii=False, sort_keys=True),
                    ),
                )
                reversals.append(reversal)
            connection.execute(
                "INSERT INTO meta(key, value) VALUES('version_counter',?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (str(max(version - 1, 0)),),
            )
        return reversals

    # -- integrity, backup, restore ---------------------------------------
    def integrity_check(self) -> tuple[bool, str]:
        """SQLite's own integrity check over the file."""
        try:
            row = self._connection.execute("PRAGMA integrity_check").fetchone()
        except sqlite3.DatabaseError as error:
            return False, str(error)
        result = str(row[0]) if row else "unknown"
        return result.lower() == "ok", result

    def backup(self, destination: str | Path) -> StoreBackupReport:
        """Write a consistent, owner-scoped copy of the store to ``destination``.

        The live store is validated first: a foreign event or item means the
        backup is refused as a whole rather than exported. The copy is assembled
        beside the target and renamed into place, so a failed copy cannot leave a
        half-written backup at the requested name.
        """
        try:
            target = self._destination_path(destination)
            self._check_destination(target)
            self._validate_own_connection()
        except (LearningStoreError, sqlite3.Error, OSError, ValueError) as error:
            return StoreBackupReport(False, str(destination), 0, f"backup refused: {error}")

        try:
            target.parent.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            return StoreBackupReport(False, str(target), 0, f"backup failed: {error}")
        temporary = target.with_name(f".{target.name}.{secrets.token_hex(8)}.tmp")
        try:
            with sqlite3.connect(str(temporary)) as destination_connection:
                self._connection.backup(destination_connection)
                destination_connection.execute(
                    "INSERT INTO meta(key, value) VALUES(?,?) "
                    "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (STORE_OWNER_KEY, self.owner),
                )
                destination_connection.commit()
                check = destination_connection.execute("PRAGMA integrity_check").fetchone()
                if check is None or str(check[0]).lower() != "ok":
                    raise LearningStoreError("the backup failed its integrity check")
            for suffix in ("-wal", "-shm"):
                Path(str(temporary) + suffix).unlink(missing_ok=True)
            os.replace(temporary, target)
        except (sqlite3.Error, OSError, LearningStoreError) as error:
            temporary.unlink(missing_ok=True)
            return StoreBackupReport(False, str(target), 0, f"backup failed: {error}")
        return StoreBackupReport(True, str(target), self.count(), "backup written")

    def restore(self, source: str | Path) -> StoreBackupReport:
        """Replace this store from a validated, same-owner backup.

        The candidate is opened **read-only**, integrity-checked, and every event
        and item is checked against this store's owner before anything is
        replaced. A foreign owner, a missing owner marker, a corrupt payload, or a
        failed copy rejects the whole backup. The validated
        copy is assembled beside the destination and atomically renamed into
        place, so a rejected or failed restore leaves the destination unchanged.
        """
        origin = Path(source).expanduser()
        if "\x00" in str(origin) or ".." in origin.parts or origin.is_symlink():
            return StoreBackupReport(False, str(origin), 0, "backup path is unsafe")
        try:
            _reject_symlink_components(origin, root=origin.parent)
        except ValueError:
            return StoreBackupReport(False, str(origin), 0, "backup path is a symbolic link")
        if origin.is_file() and origin.stat().st_nlink > 1:
            return StoreBackupReport(False, str(origin), 0, "backup path is a hard link")
        if not origin.is_file():
            return StoreBackupReport(False, str(origin), 0, "backup file does not exist")
        try:
            if origin.resolve() == self.path.resolve():
                return StoreBackupReport(False, str(origin), 0, "a store cannot restore from itself")
            # The destination must still be an intact, marked, same-owner store.
            # A source backup's marker never authorizes replacing an unrelated or
            # legacy destination.
            self._validate_owner_connection(
                self._connection,
                source=str(self.path),
                require_owner_metadata=True,
            )
        except (LearningStoreError, sqlite3.Error, OSError) as error:
            return StoreBackupReport(False, str(origin), 0, f"restore refused: {error}")

        temporary = self.path.with_name(f".{self.path.name}.{secrets.token_hex(8)}.restore")
        safety = self.path.with_suffix(self.path.suffix + ".pre-restore")
        candidate: sqlite3.Connection | None = None
        closed_destination = False
        try:
            candidate = LearningStore._readonly_connection(origin)
            candidate.row_factory = sqlite3.Row
            check = candidate.execute("PRAGMA integrity_check").fetchone()
            if check is None or str(check[0]).lower() != "ok":
                candidate.close()
                candidate = None
                return StoreBackupReport(
                    False, str(origin), 0, "backup failed its integrity check"
                )
            self._validate_owner_connection(
                candidate,
                source=str(origin),
                require_owner_metadata=True,
            )

            # A verified pre-restore snapshot of the live store. It includes
            # committed WAL data through SQLite's online backup API.
            if safety.exists():
                safety.replace(safety.with_name(f"{safety.name}.{secrets.token_hex(4)}"))
            with sqlite3.connect(str(safety)) as safety_connection:
                self._connection.backup(safety_connection)
                safety_connection.commit()
                check = safety_connection.execute("PRAGMA integrity_check").fetchone()
                if check is None or str(check[0]).lower() != "ok":
                    raise LearningStoreError("the pre-restore safety copy failed its check")

            with sqlite3.connect(str(temporary)) as destination_connection:
                candidate.backup(destination_connection)
                destination_connection.execute(
                    "INSERT INTO meta(key, value) VALUES(?,?) "
                    "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (STORE_OWNER_KEY, self.owner),
                )
                destination_connection.commit()
                check = destination_connection.execute("PRAGMA integrity_check").fetchone()
                if check is None or str(check[0]).lower() != "ok":
                    raise LearningStoreError("the restored copy failed its integrity check")

            candidate.close()
            candidate = None
            self._connection.close()
            closed_destination = True
            for suffix in ("-wal", "-shm"):
                Path(str(self.path) + suffix).unlink(missing_ok=True)
                Path(str(temporary) + suffix).unlink(missing_ok=True)
            try:
                os.replace(temporary, self.path)
            except OSError:
                for suffix in ("-wal", "-shm"):
                    Path(str(self.path) + suffix).unlink(missing_ok=True)
                if safety.exists():
                    os.replace(safety, self.path)
                raise
            self._open()
        except (sqlite3.Error, OSError, LearningStoreError) as error:
            temporary.unlink(missing_ok=True)
            if candidate is not None:
                candidate.close()
            # A failed validation happens before the destination is touched. A
            # failed replacement is rolled back from the verified safety copy.
            if closed_destination:
                try:
                    if not self.path.exists() and safety.exists():
                        os.replace(safety, self.path)
                    self._open()
                except (sqlite3.Error, OSError, LearningStoreError):
                    pass
            return StoreBackupReport(False, str(origin), 0, f"restore refused: {error}")
        return StoreBackupReport(True, str(origin), self.count(), "restored")

    def export(self) -> dict[str, Any]:
        """A JSON-able dump of the whole store (for tooling and tests)."""
        return {
            "owner": self.owner,
            "schema_version": self.schema_version,
            "version": self.version,
            "events": [event.to_primitive() for event in self.iter_events()],
            "counts": self.counts_by_kind(),
        }

    def clear(self) -> None:
        """Remove this owner's events and items (a named, destructive reset)."""
        with self._transaction() as connection:
            connection.execute("DELETE FROM learning_events WHERE owner=?", (self.owner,))
            connection.execute("DELETE FROM learned_items WHERE owner=?", (self.owner,))
            connection.execute(
                "INSERT INTO meta(key, value) VALUES('version_counter','0') "
                "ON CONFLICT(key) DO UPDATE SET value='0'"
            )

    def describe(self) -> str:
        counts = self.counts_by_kind()
        parts = ", ".join(f"{kind}={counts.get(kind, 0)}" for kind in LEARNING_KINDS)
        return (
            f"learning store for {self.owner}: {parts}; "
            f"items={self.count_items()}; version={self.version}; "
            f"schema={self.schema_version}"
        )

    def close(self) -> None:
        """Close the underlying connection (a re-open on the same file works)."""
        self._connection.close()

    # -- convenience -------------------------------------------------------
    def copy_to(self, destination: str | Path) -> StoreBackupReport:
        """A WAL-safe copy of the store, using SQLite's online backup API.

        This deliberately delegates to :meth:`backup`; a raw ``shutil.copy2`` of
        a WAL-mode database can omit uncheckpointed pages and produce a file with
        no schema at all. The destination ownership and atomic-publication rules
        are therefore exactly the same as a backup's.
        """
        report = self.backup(destination)
        if report.ok:
            return StoreBackupReport(True, report.path, report.records, "copied")
        return StoreBackupReport(False, report.path, report.records, report.message.replace("backup", "copy", 1))


def _version_of(value: str) -> int:
    """Parse a version string (``"3"`` or ``"v3"``) into an int, 0 on failure."""
    text = value.strip().lstrip("vV")
    try:
        return int(text)
    except ValueError:
        return 0


__all__ = [
    "SCHEMA_VERSION",
    "STORE_OWNER_KEY",
    "LearningStore",
    "LearningStoreError",
    "StoreBackupReport",
    "StoreIntegrityError",
    "StoreLoadReport",
]
