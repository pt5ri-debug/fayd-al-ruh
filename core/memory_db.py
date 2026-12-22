"""The durable memory database: one SQLite file per owner, versioned and atomic.

This is the persistence layer Phase 2 adds. It is deliberately built on
``sqlite3`` from the **standard library** -- the project's own
``storage/sqlite_store.py`` proves the pattern -- so it adds no dependency, works
on Windows 11, and runs entirely locally.

Design decisions, each answering a Phase-2 requirement:

* **Transactional writes.** Every write runs inside a transaction; a failure
  rolls back, so a half-written memory is never left behind.
* **Schema versioning and migrations.** ``meta.schema_version`` records the
  version on disk and :meth:`MemoryDatabase.migrate` applies the numbered steps,
  each in its own transaction. A database from a *newer* build is refused rather
  than read with a schema this build does not understand.
* **Bounded reads.** :meth:`MemoryDatabase.list_records` pages with ``LIMIT`` /
  ``OFFSET`` and never materialises the whole table, so a large memory does not
  have to fit in RAM.
* **Corrupt-record tolerance.** A row whose JSON payload will not parse is
  *skipped and counted* in a :class:`MemoryLoadReport`, never a crash.
* **Backup and recovery.** :meth:`backup` uses SQLite's own online backup API to
  write a consistent copy; :meth:`restore` validates the copy before replacing
  anything, so a bad backup cannot destroy a good database.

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
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from core.memory_record import (
    DURABLE_KINDS,
    VERIFICATION_SUPERSEDED,
    MemoryKind,
    MemoryRecord,
    as_utc,
    make_memory_id,
    normalise_window,
)
from core.storage_registry import StorageRegistry, _reject_symlink_components
from core.trusted_identity import TrustedActor, require_private_authority

#: The schema version this build writes and understands.
SCHEMA_VERSION = 1

#: Immutable ownership metadata, written once when a managed store is created.
MEMORY_OWNER_KEY = "memory_owner"

#: Tables are created with ``IF NOT EXISTS`` so opening an empty file is safe.
_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS memories (
    record_id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    owner TEXT NOT NULL,
    source TEXT NOT NULL,
    verification TEXT NOT NULL,
    confidence REAL NOT NULL,
    importance REAL NOT NULL,
    created_at TEXT NOT NULL,
    valid_from TEXT,
    valid_until TEXT,
    access_count INTEGER NOT NULL DEFAULT 0,
    last_accessed TEXT,
    superseded_by TEXT NOT NULL DEFAULT '',
    supersedes TEXT NOT NULL DEFAULT '',
    archived INTEGER NOT NULL DEFAULT 0,
    payload TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_memories_owner_kind ON memories(owner, kind);
CREATE INDEX IF NOT EXISTS idx_memories_kind ON memories(kind);
CREATE INDEX IF NOT EXISTS idx_memories_created ON memories(created_at);
CREATE INDEX IF NOT EXISTS idx_memories_verification ON memories(verification);
CREATE TABLE IF NOT EXISTS memory_terms (
    record_id TEXT NOT NULL,
    term TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_memory_terms_term ON memory_terms(term);
CREATE INDEX IF NOT EXISTS idx_memory_terms_record ON memory_terms(record_id);
"""


class MemoryDatabaseError(RuntimeError):
    """A memory-database failure a caller must handle (never swallowed)."""


class MemoryConflictError(MemoryDatabaseError):
    """A write conflicts with the record already stored under that id.

    Ordinary capture is insert-only: a duplicate id is either an idempotent
    retry or a conflict, never a silent replacement. An explicit update or
    upsert is the caller's deliberate choice.
    """


@dataclass
class MemoryLoadReport:
    """What one read actually did -- including what it could not read."""

    loaded: int = 0
    skipped: int = 0
    reasons: list[str] = field(default_factory=list)
    scanned: int = 0

    @property
    def ok(self) -> bool:
        """True when nothing was skipped."""
        return self.skipped == 0

    def describe(self) -> str:
        base = f"loaded {self.loaded} record(s)"
        if self.skipped:
            return f"{base}; skipped {self.skipped} unreadable row(s)"
        return base


@dataclass(frozen=True)
class BackupReport:
    """The outcome of a backup or restore, with the real path involved."""

    ok: bool
    path: str
    records: int = 0
    message: str = ""

    def describe(self) -> str:
        return f"{'ok' if self.ok else 'failed'}: {self.message} ({self.path})"


class MemoryDatabase:
    """One owner's durable memory store.

    The path is supplied by the caller -- and the caller is
    :class:`core.long_term_memory.LongTermMemory`, which resolves it from the
    isolation policy -- so a database never chooses where another owner's records
    live. Unless ``allow_unmanaged_path=True`` is passed explicitly for an isolated
    test or recovery case, the path must be the exact managed path for ``owner`` in
    :class:`core.storage_registry.StorageRegistry`.
    """

    def __init__(
        self,
        path: str | Path,
        *,
        timeout: float = 10.0,
        owner: str = "",
        storage_registry: StorageRegistry | None = None,
        allow_unmanaged_path: bool = False,
        authority: TrustedActor | None = None,
    ) -> None:
        self.owner = str(owner or "").strip()
        self._authority = authority
        if not self.owner:
            # An empty identity is never an authorization mode. Refuse before
            # reading, creating a parent, setting a journal mode, or touching a
            # legacy file; recovery of an unmarked store must be an explicit,
            # separately audited operation, not the default constructor.
            raise MemoryDatabaseError(
                "An explicit memory owner is required; ownerless access is refused."
            )
        require_private_authority(self.owner, authority, operation="opening memory")
        self._storage = storage_registry
        raw_path = Path(str(path)).expanduser()
        if "\x00" in str(raw_path) or ".." in raw_path.parts:
            raise MemoryDatabaseError("The memory database path is unsafe.")
        try:
            _reject_symlink_components(raw_path, root=raw_path.parent)
        except ValueError as error:
            raise MemoryDatabaseError("The memory database path is a symbolic link.") from error
        if raw_path.is_symlink() or raw_path.parent.is_symlink():
            raise MemoryDatabaseError("The memory database path has a symbolic link parent.")
        if self.owner:
            if storage_registry is not None or not allow_unmanaged_path:
                # A managed owner store must be the exact path the registry
                # approved. A direct constructor is not a quiet bypass.
                registry = storage_registry or StorageRegistry()
                self._storage = registry
                self.path = registry.validate_memory_path(self.owner, path)
            else:
                # An explicit test/legacy seam: the owner is still named and the
                # marker is still required for an existing file.
                self.path = Path(path)
        self.timeout = timeout
        if self.path.is_file() and self.path.stat().st_nlink > 1:
            raise MemoryDatabaseError("The memory database path is a hard link.")
        fresh = not self.path.exists()

        # Read the schema version with a read-only connection *before* creating a
        # parent, setting WAL, or executing schema. A newer store must be rejected
        # without touching the database or its sidecars.
        if not fresh:
            version, reason = self._schema_version_at(self.path)
            if reason:
                raise MemoryDatabaseError(
                    f"The memory database schema cannot be established safely: {reason}."
                )
            if version is not None and version > SCHEMA_VERSION:
                raise MemoryDatabaseError(
                    f"The memory database was written by a newer build "
                    f"(schema {version} > {SCHEMA_VERSION}); refusing to read it."
                )

        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not fresh:
            # Never write schema, journal, or metadata into a legacy or foreign
            # file before its ownership is established.
            self._require_owner_marker()
        self._initialize()
        if fresh:
            self._set_owner_marker()

    def _check_owner(self, owner: str) -> None:
        """Refuse a record that belongs to another owner on a managed database."""
        if self.owner and owner != self.owner:
            raise MemoryDatabaseError(
                "A memory database may only store records belonging to its own owner."
            )

    def _row_consistent(self, row: Any, expected_owner: str | None = None) -> bool:
        """Whether a row's indexed owner and serialized payload agree.

        An inconsistent row is never returned, counted, searched, or reinforced:
        the row owner and the payload owner must both name the same owner, and that
        owner must be the managed store's owner when one is set.
        """
        row_owner = str(row["owner"])
        if expected_owner is not None and row_owner != expected_owner:
            return False
        if self.owner and row_owner != self.owner:
            return False
        record = _record_from_payload(row["payload"])
        return record is not None and record.owner == row_owner

    @staticmethod
    def _safe_auxiliary(path: str | Path) -> Path:
        raw = Path(str(path)).expanduser()
        if "\x00" in str(raw) or ".." in raw.parts:
            raise MemoryDatabaseError("The memory backup path is unsafe.")
        try:
            _reject_symlink_components(raw, root=raw.parent)
        except ValueError as error:
            raise MemoryDatabaseError("The memory backup path is a symbolic link.") from error
        if raw.is_symlink() or raw.parent.is_symlink():
            raise MemoryDatabaseError("The memory backup path is a symbolic link.")
        if raw.is_file() and raw.stat().st_nlink > 1:
            raise MemoryDatabaseError("The memory backup path is a hard link.")
        return raw

    @staticmethod
    def _readonly_connection(path: Path, *, immutable: bool = False) -> sqlite3.Connection:
        """Read a store/backup without creating sidecars when that is safe.

        ``immutable=1`` avoids a ``-shm``/``-wal`` sidecar for a main-only
        backup, but it deliberately ignores a real WAL. When a WAL is present the
        normal read-only mode is required so the marker and rows are read from the
        authoritative WAL, not a stale main file.
        """
        suffix = ""
        if immutable and not Path(str(path) + "-wal").exists():
            suffix = "&immutable=1"
        return sqlite3.connect(f"file:{path}?mode=ro{suffix}", uri=True)

    @staticmethod
    def _read_owner_marker(path: str | Path, *, immutable: bool = False) -> str:
        """Read a store's marker without modifying the main database file.

        A WAL-mode file is read in normal read-only mode so its current WAL is
        honoured; SQLite may create its usual ``-shm`` sidecar for that read.
        """
        candidate = Path(path)
        if not candidate.exists():
            return ""
        try:
            connection = MemoryDatabase._readonly_connection(candidate, immutable=immutable)
            try:
                row = connection.execute(
                    "SELECT value FROM meta WHERE key=?", (MEMORY_OWNER_KEY,)
                ).fetchone()
            finally:
                connection.close()
        except sqlite3.Error:
            return ""
        return str(row[0]) if row else ""

    @staticmethod
    def _schema_version_at(path: str | Path) -> tuple[int | None, str]:
        """Read schema metadata without a write-capable connection.

        Returns ``(version, reason)``. ``reason`` is non-empty when the file is
        readable but its schema metadata is missing or malformed; a managed owner
        store must fail closed in that case, while an ownerless synthetic store may
        still initialize its own schema.
        """
        candidate = Path(path)
        if not candidate.exists():
            return None, ""
        try:
            connection = MemoryDatabase._readonly_connection(candidate, immutable=True)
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

    def _require_owner_marker(self) -> None:
        marker = self._read_owner_marker(self.path)
        if not marker:
            raise MemoryDatabaseError(
                "The memory database has no owner marker. It may be a legacy store; "
                "owner-assisted recovery is required before it can be opened."
            )
        if marker != self.owner:
            raise MemoryDatabaseError(
                "The memory database belongs to another owner; refusing to open it."
            )

    def _set_owner_marker(self) -> None:
        with self._transaction() as connection:
            connection.execute(
                "INSERT INTO meta(key, value) VALUES(?,?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (MEMORY_OWNER_KEY, self.owner),
            )

    @staticmethod
    def _inspect_backup(path: str | Path) -> tuple[bool, str, int]:
        """Integrity, schema, and count of a backup without modifying it."""
        candidate = Path(path)
        try:
            connection = MemoryDatabase._readonly_connection(candidate, immutable=True)
            try:
                row = connection.execute("PRAGMA integrity_check").fetchone()
                message = str(row[0]) if row else "unknown"
                if message.lower() != "ok":
                    return False, message, 0
                version_row = connection.execute(
                    "SELECT value FROM meta WHERE key='schema_version'"
                ).fetchone()
                try:
                    version = int(version_row[0]) if version_row else 0
                except (TypeError, ValueError):
                    version = 0
                if version > SCHEMA_VERSION:
                    return False, "the backup was written by a newer build", 0
                count_row = connection.execute(
                    "SELECT COUNT(*) FROM memories"
                ).fetchone()
                return True, message, int(count_row[0]) if count_row else 0
            finally:
                connection.close()
        except sqlite3.Error as error:
            return False, f"the backup is unreadable: {error}", 0

    @staticmethod
    def _owner_integrity(
        path: str | Path, owner: str, *, immutable: bool = False
    ) -> tuple[bool, str]:
        """Every stored row and payload must belong to ``owner``."""
        candidate = Path(path)
        if not candidate.exists():
            return False, "the store does not exist"
        try:
            connection = MemoryDatabase._readonly_connection(candidate, immutable=immutable)
            connection.row_factory = sqlite3.Row
            try:
                rows = connection.execute("SELECT owner, payload FROM memories").fetchall()
            finally:
                connection.close()
        except sqlite3.Error as error:
            return False, f"the store is unreadable: {error}"
        for row in rows:
            if str(row["owner"]) != owner:
                return False, "the store contains a record belonging to another owner"
            try:
                payload = json.loads(row["payload"])
            except (TypeError, ValueError):
                return False, "the store contains an invalid record payload"
            if not isinstance(payload, dict) or str(payload.get("owner", "")) != owner:
                return False, "the store contains a payload belonging to another owner"
        return True, "owner metadata and payloads are consistent"

    # -- connection / schema ------------------------------------------------
    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=self.timeout)
        connection.row_factory = sqlite3.Row
        # WAL keeps a reader from blocking a writer; ``foreign_keys`` is off
        # because the only link between rows is ``superseded_by``, a soft pointer.
        try:
            connection.execute("PRAGMA journal_mode=WAL")
        except sqlite3.DatabaseError:
            # A filesystem that cannot do WAL (some network shares) still works
            # with the default journal; the task says local-only, but a failure
            # here must not stop the store from opening.
            pass
        return connection

    @contextmanager
    def _transaction(self, *, immediate: bool = False) -> Iterator[sqlite3.Connection]:
        """Run a block in one transaction; roll back on any error.

        ``immediate=True`` takes the write lock before the block reads, so an
        insert-only check-and-write cannot race another writer between the
        existence check and the insert. Existing callers keep the deferred
        behaviour.
        """
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE" if immediate else "BEGIN")
            yield connection
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _initialize(self) -> None:
        connection = self._connect()
        try:
            connection.executescript(_SCHEMA)
            row = connection.execute(
                "SELECT value FROM meta WHERE key='schema_version'"
            ).fetchone()
            if row is None:
                connection.execute(
                    "INSERT INTO meta(key, value) VALUES('schema_version', ?)",
                    (str(SCHEMA_VERSION),),
                )
            connection.commit()
        finally:
            connection.close()
        self.migrate()

    @property
    def schema_version(self) -> int:
        """The schema version recorded on disk."""
        connection = self._connect()
        try:
            row = connection.execute(
                "SELECT value FROM meta WHERE key='schema_version'"
            ).fetchone()
        finally:
            connection.close()
        try:
            return int(row["value"]) if row is not None else SCHEMA_VERSION
        except (TypeError, ValueError):
            return SCHEMA_VERSION

    def migrate(self) -> int:
        """Bring the database up to :data:`SCHEMA_VERSION`.

        Returns the version now on disk. A database written by a *newer* build is
        refused: reading it with an older schema would silently mis-handle a
        column this build does not know. There is one migration step today (the
        initial schema), so the loop is a no-op on a fresh file -- but the
        mechanism is in place, which is the requirement.
        """
        current = self.schema_version
        if current > SCHEMA_VERSION:
            raise MemoryDatabaseError(
                f"The memory database was written by a newer build "
                f"(schema {current} > {SCHEMA_VERSION}); refusing to read it."
            )
        if current == SCHEMA_VERSION:
            return current
        # Future migrations append numbered steps here, each in its own
        # transaction, so a failure leaves the previous version intact.
        for target in range(current + 1, SCHEMA_VERSION + 1):
            with self._transaction() as connection:
                connection.execute(
                    "INSERT INTO meta(key, value) VALUES('schema_version', ?) "
                    "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (str(target),),
                )
        return self.schema_version

    # -- writes -------------------------------------------------------------
    @staticmethod
    def _row_values(record: MemoryRecord, payload: str) -> tuple[Any, ...]:
        """The 16 bound values of one ``memories`` row, in column order."""
        return (
            record.record_id,
            record.kind.value,
            record.owner,
            record.source,
            record.verification,
            record.confidence,
            record.importance,
            record.created_at.isoformat(),
            record.valid_from.isoformat() if record.valid_from else None,
            record.valid_until.isoformat() if record.valid_until else None,
            record.access_count,
            record.last_accessed.isoformat() if record.last_accessed else None,
            record.superseded_by,
            record.supersedes,
            1 if record.archived else 0,
            payload,
        )

    @staticmethod
    def _write_terms(
        connection: sqlite3.Connection, record: MemoryRecord, terms: Sequence[str]
    ) -> None:
        connection.execute(
            "DELETE FROM memory_terms WHERE record_id=?", (record.record_id,)
        )
        connection.executemany(
            "INSERT INTO memory_terms(record_id, term) VALUES(?,?)",
            [(record.record_id, term) for term in terms],
        )

    @classmethod
    def _insert_row(
        cls,
        connection: sqlite3.Connection,
        record: MemoryRecord,
        payload: str,
        terms: Sequence[str],
    ) -> None:
        """Insert one row; an existing id is an IntegrityError, never an update."""
        try:
            connection.execute(
                """
                INSERT INTO memories(
                    record_id, kind, owner, source, verification, confidence,
                    importance, created_at, valid_from, valid_until, access_count,
                    last_accessed, superseded_by, supersedes, archived, payload
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                cls._row_values(record, payload),
            )
        except sqlite3.IntegrityError as error:
            raise MemoryConflictError(
                f"A record with id {record.record_id!r} already exists."
            ) from error
        cls._write_terms(connection, record, terms)

    @classmethod
    def _update_row(
        cls,
        connection: sqlite3.Connection,
        record: MemoryRecord,
        payload: str,
        terms: Sequence[str],
    ) -> None:
        """Update one existing row; never create one."""
        values = cls._row_values(record, payload)
        cursor = connection.execute(
            """
            UPDATE memories SET
                kind=?, owner=?, source=?, verification=?, confidence=?,
                importance=?, created_at=?, valid_from=?, valid_until=?,
                access_count=?, last_accessed=?, superseded_by=?, supersedes=?,
                archived=?, payload=?
            WHERE record_id=?
            """,
            (*values[1:], record.record_id),
        )
        if cursor.rowcount == 0:
            raise MemoryConflictError(
                f"No record with id {record.record_id!r} exists to update."
            )
        cls._write_terms(connection, record, terms)

    @classmethod
    def _upsert_row(
        cls,
        connection: sqlite3.Connection,
        record: MemoryRecord,
        payload: str,
        terms: Sequence[str],
    ) -> None:
        """Explicit replace-or-create write for the compatibility path."""
        connection.execute(
            """
            INSERT INTO memories(
                record_id, kind, owner, source, verification, confidence,
                importance, created_at, valid_from, valid_until, access_count,
                last_accessed, superseded_by, supersedes, archived, payload
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(record_id) DO UPDATE SET
                kind=excluded.kind, owner=excluded.owner, source=excluded.source,
                verification=excluded.verification, confidence=excluded.confidence,
                importance=excluded.importance, created_at=excluded.created_at,
                valid_from=excluded.valid_from, valid_until=excluded.valid_until,
                access_count=excluded.access_count, last_accessed=excluded.last_accessed,
                superseded_by=excluded.superseded_by, supersedes=excluded.supersedes,
                archived=excluded.archived, payload=excluded.payload
            """,
            cls._row_values(record, payload),
        )
        cls._write_terms(connection, record, terms)

    def _payloads(
        self, records: Sequence[MemoryRecord]
    ) -> list[tuple[MemoryRecord, str, list[str]]]:
        for record in records:
            self._check_owner(record.owner)
        return [
            (
                record,
                json.dumps(record.to_primitive(), ensure_ascii=False, sort_keys=True),
                sorted(record.terms),
            )
            for record in records
        ]

    def save(self, record: MemoryRecord) -> MemoryRecord:
        """Compatibility alias for :meth:`upsert`.

        Existing callers use ``save`` to land a correction or an explicit
        lifecycle update. New ordinary capture should use :meth:`insert` so a
        duplicate id is a conflict rather than a replacement.
        """
        return self.upsert(record)

    def upsert(self, record: MemoryRecord) -> MemoryRecord:
        """Insert or replace one record and its search terms, atomically.

        This is the explicit replace-or-create operation. It is deliberately
        distinct from :meth:`insert`; a caller that uses it is saying that
        replacing the stored record is intended.
        """
        payload, terms = self._payloads((record,))[0][1:]
        with self._transaction() as connection:
            existing = connection.execute(
                "SELECT owner FROM memories WHERE record_id=?", (record.record_id,)
            ).fetchone()
            if existing is not None and str(existing[0]) != record.owner:
                raise MemoryDatabaseError(
                    "A record id already belongs to another owner; refusing to overwrite it."
                )
            self._upsert_row(connection, record, payload, terms)
        return record

    def insert(self, record: MemoryRecord) -> MemoryRecord:
        """Insert one record, refusing an existing ``record_id`` atomically.

        The transaction takes the write lock before checking the id, so a
        competing insert cannot slip between the check and the write; the
        primary-key constraint remains the final guard.
        """
        payload, terms = self._payloads((record,))[0][1:]
        with self._transaction(immediate=True) as connection:
            existing = connection.execute(
                "SELECT owner FROM memories WHERE record_id=?", (record.record_id,)
            ).fetchone()
            if existing is not None:
                if str(existing[0]) != record.owner:
                    raise MemoryDatabaseError(
                        "A record id already belongs to another owner; refusing to overwrite it."
                    )
                raise MemoryConflictError(
                    f"A record with id {record.record_id!r} already exists."
                )
            self._insert_row(connection, record, payload, terms)
        return record

    def update(self, record: MemoryRecord) -> MemoryRecord:
        """Update one existing record, refusing a missing ``record_id`` atomically.

        Schema v1 has no revision column, so this is deliberately a
        last-writer-wins update. The insert-only path is the safe default for
        ordinary capture; optimistic concurrency is deferred rather than
        pretending a revision guard exists.
        """
        payload, terms = self._payloads((record,))[0][1:]
        with self._transaction() as connection:
            existing = connection.execute(
                "SELECT owner FROM memories WHERE record_id=?", (record.record_id,)
            ).fetchone()
            if existing is None:
                raise MemoryConflictError(
                    f"No record with id {record.record_id!r} exists to update."
                )
            if str(existing[0]) != record.owner:
                raise MemoryDatabaseError(
                    "A record id already belongs to another owner; refusing to overwrite it."
                )
            self._update_row(connection, record, payload, terms)
        return record

    def insert_many(self, records: Sequence[MemoryRecord]) -> int:
        """Insert several records in one transaction, refusing any duplicate id.

        The duplicate check and every insert share one transaction, so a
        concurrent writer cannot turn this into a check-then-upsert race. If any
        id already exists, nothing in the batch is written.
        """
        if not records:
            return 0
        payloads = self._payloads(records)
        identifiers = [record.record_id for record in records]
        if len(set(identifiers)) != len(identifiers):
            raise MemoryConflictError("A batch cannot contain the same record id twice.")
        with self._transaction() as connection:
            for record, _payload, _terms in payloads:
                existing = connection.execute(
                    "SELECT owner FROM memories WHERE record_id=?", (record.record_id,)
                ).fetchone()
                if existing is not None:
                    if str(existing[0]) != record.owner:
                        raise MemoryDatabaseError(
                            "A record id already belongs to another owner; refusing to overwrite it."
                        )
                    raise MemoryConflictError(
                        f"A record with id {record.record_id!r} already exists."
                    )
            for record, payload, terms in payloads:
                self._insert_row(connection, record, payload, terms)
        return len(records)

    def save_many(self, records: Sequence[MemoryRecord]) -> int:
        """Store several records in **one** transaction (all or nothing).

        This is the compatibility upsert batch used by correction, decay,
        expiry, and explicit lifecycle writes. A duplicate id *inside one batch*
        is refused rather than silently letting the last writer win.
        """
        if not records:
            return 0
        payloads = self._payloads(records)
        identifiers = [record.record_id for record in records]
        if len(set(identifiers)) != len(identifiers):
            raise MemoryConflictError("A batch cannot contain the same record id twice.")
        with self._transaction() as connection:
            for record, payload, terms in payloads:
                existing = connection.execute(
                    "SELECT owner FROM memories WHERE record_id=?", (record.record_id,)
                ).fetchone()
                if existing is not None and str(existing[0]) != record.owner:
                    raise MemoryDatabaseError(
                        "A record id already belongs to another owner; refusing to overwrite it."
                    )
                self._upsert_row(connection, record, payload, terms)
        return len(records)

    def touch(self, record_ids: Sequence[str], *, moment: datetime | None = None) -> int:
        """Increment the access count of the records a retrieval returned.

        This is the *only* reinforcement the store applies, and it is bounded by
        the caller (one increment per retrieval), so there is no feedback loop.
        """
        if not record_ids:
            return 0
        wanted = tuple(str(record_id) for record_id in record_ids)
        placeholders = ",".join("?" for _ in wanted)
        connection = self._connect()
        try:
            owner_clause = " AND owner=?" if self.owner else ""
            params: list[Any] = [*wanted]
            if self.owner:
                params.append(self.owner)
            rows = connection.execute(
                f"SELECT record_id, owner, payload FROM memories WHERE record_id IN ({placeholders})"
                f"{owner_clause}",
                params,
            ).fetchall()
        finally:
            connection.close()
        valid = {
            str(row["record_id"])
            for row in rows
            if self._row_consistent(row, self.owner or None)
        }
        if not valid:
            return 0
        stamp = (moment or datetime.now(UTC)).isoformat()
        with self._transaction() as connection:
            connection.executemany(
                "UPDATE memories SET access_count=access_count+1, last_accessed=? "
                "WHERE record_id=? AND owner=?",
                [(stamp, record_id, self.owner or next(
                    str(row["owner"]) for row in rows if str(row["record_id"]) == record_id
                )) for record_id in valid],
            )
        return len(valid)

    def archive(self, record_id: str) -> bool:
        """Mark a record archived (kept, never deleted). Returns whether it existed."""
        record = self.get(record_id)
        if record is None:
            return False
        from dataclasses import replace

        self.save(replace(record, archived=True))
        return True

    # -- reads --------------------------------------------------------------
    def get(self, record_id: str) -> MemoryRecord | None:
        """One record by id, or ``None`` (a corrupt row reads as ``None``)."""
        connection = self._connect()
        try:
            row = connection.execute(
                "SELECT owner, payload, access_count, last_accessed FROM memories "
                "WHERE record_id=?",
                (record_id,),
            ).fetchone()
        finally:
            connection.close()
        if row is None:
            return None
        if self.owner and str(row["owner"]) != self.owner:
            raise MemoryDatabaseError(
                "A record row belongs to another owner; refusing to publish it."
            )
        if not self._row_consistent(row):
            raise MemoryDatabaseError(
                "A record row and its payload disagree about ownership; refusing to publish it."
            )
        record = _record_from_payload(row["payload"])
        if record is None:
            return None
        self._check_owner(record.owner)
        return _with_counters(record, row["access_count"], row["last_accessed"])

    def exists(self, record_id: str) -> bool:
        """Whether a consistent record id is present for this owner."""
        connection = self._connect()
        try:
            if self.owner:
                row = connection.execute(
                    "SELECT owner, payload FROM memories WHERE record_id=? AND owner=? LIMIT 1",
                    (record_id, self.owner),
                ).fetchone()
            else:
                row = connection.execute(
                    "SELECT owner, payload FROM memories WHERE record_id=? LIMIT 1", (record_id,)
                ).fetchone()
        finally:
            connection.close()
        return row is not None and self._row_consistent(row, self.owner or None)

    def list_records(
        self,
        *,
        kind: MemoryKind | str | None = None,
        owner: str | None = None,
        verification: str | None = None,
        source: str | None = None,
        include_archived: bool = False,
        created_between: tuple[datetime | None, datetime | None] | None = None,
        valid_at: datetime | None = None,
        limit: int = 100,
        offset: int = 0,
        newest_first: bool = True,
    ) -> tuple[list[MemoryRecord], MemoryLoadReport]:
        """A **bounded page** of records plus what could not be read.

        The whole table is never materialised: SQLite applies the filters, the
        ordering, and the ``LIMIT``/``OFFSET``, and only the page's payloads are
        parsed. A row whose payload will not parse is skipped and counted.
        """
        if limit < 1:
            raise ValueError("A memory page must have a positive limit.")
        if offset < 0:
            raise ValueError("A memory page offset cannot be negative.")
        window = normalise_window(created_between)
        if valid_at is not None and not isinstance(valid_at, datetime):
            raise ValueError("A validity filter must be a datetime or None.")
        normalised_valid_at = as_utc(valid_at) if valid_at is not None else None
        clauses: list[str] = []
        params: list[Any] = []
        if kind is not None:
            clauses.append("kind=?")
            params.append(kind.value if isinstance(kind, MemoryKind) else str(kind))
        if owner is not None:
            self._check_owner(owner)
            clauses.append("owner=?")
            params.append(owner)
        elif self.owner:
            clauses.append("owner=?")
            params.append(self.owner)
        if verification is not None:
            clauses.append("verification=?")
            params.append(verification)
        if source is not None:
            clauses.append("source=?")
            params.append(source)
        if not include_archived:
            clauses.append("archived=0")
            clauses.append("verification!=?")
            params.append(VERIFICATION_SUPERSEDED)
        if window is not None:
            start, end = window
            if start is not None:
                clauses.append("created_at>=?")
                params.append(start.isoformat())
            if end is not None:
                clauses.append("created_at<=?")
                params.append(end.isoformat())
        if normalised_valid_at is not None:
            stamp = normalised_valid_at.isoformat()
            clauses.append("(valid_from IS NULL OR valid_from<=?)")
            params.append(stamp)
            clauses.append("(valid_until IS NULL OR valid_until>=?)")
            params.append(stamp)
        where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        order = "DESC" if newest_first else "ASC"
        query = (
            f"SELECT owner, payload, access_count, last_accessed FROM memories{where} "
            f"ORDER BY created_at {order}, record_id ASC LIMIT ? OFFSET ?"
        )
        params.extend([limit, offset])
        connection = self._connect()
        try:
            rows = connection.execute(query, params).fetchall()
        finally:
            connection.close()
        records: list[MemoryRecord] = []
        report = MemoryLoadReport(scanned=len(rows))
        for row in rows:
            if not self._row_consistent(row, self.owner or None):
                report.skipped += 1
                if len(report.reasons) < 10:
                    report.reasons.append("a row has inconsistent ownership or payload")
                continue
            record = _record_from_payload(row["payload"])
            if record is None:
                report.skipped += 1
                if len(report.reasons) < 10:
                    report.reasons.append("a row payload could not be parsed")
                continue
            self._check_owner(record.owner)
            records.append(
                _with_counters(record, row["access_count"], row["last_accessed"])
            )
        report.loaded = len(records)
        return records, report

    def all_records(
        self, *, kind: MemoryKind | str | None = None, owner: str | None = None,
        include_archived: bool = False, page_size: int = 500,
    ) -> Iterator[MemoryRecord]:
        """Stream every matching record in bounded pages (never all at once).

        Pagination advances by the number of *rows scanned*, not the number of
        successfully decoded records. A page can contain corrupt rows that are
        skipped; stopping because the decoded page is shorter would hide every
        later valid record. A page with no scanned rows is the real end.
        """
        if page_size < 1:
            raise ValueError("A memory page must have a positive limit.")
        offset = 0
        while True:
            page, report = self.list_records(
                kind=kind, owner=owner, include_archived=include_archived,
                limit=page_size, offset=offset,
            )
            if report.scanned == 0:
                return
            yield from page
            offset += report.scanned
            if report.scanned < page_size:
                return

    def search_terms(
        self,
        terms: Sequence[str],
        *,
        limit: int | None = 50,
        kinds: Sequence[MemoryKind | str] | None = None,
        include_archived: bool = False,
        created_between: tuple[datetime | None, datetime | None] | None = None,
        valid_at: datetime | None = None,
    ) -> list[str]:
        """Record ids that share **any** of ``terms``, ordered by match count.

        The index is a plain term table (no FTS extension), so this works on every
        SQLite build including the one bundled with Python on Windows. It is the
        exact/keyword leg of retrieval; the caller fuses it with the other legs.

        Lifecycle, kind, and temporal filters are applied in SQL **before** the
        limit, so archived or superseded rows cannot consume a retrieval budget.
        ``limit=None`` returns every matching id; the retriever uses that when an
        application-side tag/entity filter must still be applied.
        """
        if limit is not None and limit < 1:
            raise ValueError("A term search limit must be positive or None.")
        cleaned = sorted({term for term in terms if term})
        if not cleaned:
            return []
        window = normalise_window(created_between)
        if valid_at is not None and not isinstance(valid_at, datetime):
            raise ValueError("A validity filter must be a datetime or None.")
        normalised_valid_at = as_utc(valid_at) if valid_at is not None else None
        placeholders = ",".join("?" for _ in cleaned)
        clauses = [f"t.term IN ({placeholders})"]
        parameters: list[Any] = [*cleaned]
        if self.owner:
            clauses.append("m.owner=?")
            parameters.append(self.owner)
        kind_values = [
            kind.value if isinstance(kind, MemoryKind) else str(kind)
            for kind in (kinds or ())
        ]
        if kind_values:
            clauses.append(f"m.kind IN ({','.join('?' for _ in kind_values)})")
            parameters.extend(kind_values)
        if not include_archived:
            clauses.append("m.archived=0")
            clauses.append("m.verification!=?")
            parameters.append(VERIFICATION_SUPERSEDED)
        if window is not None:
            start, end = window
            if start is not None:
                clauses.append("m.created_at>=?")
                parameters.append(start.isoformat())
            if end is not None:
                clauses.append("m.created_at<=?")
                parameters.append(end.isoformat())
        if normalised_valid_at is not None:
            stamp = normalised_valid_at.isoformat()
            clauses.append("(m.valid_from IS NULL OR m.valid_from<=?)")
            parameters.append(stamp)
            clauses.append("(m.valid_until IS NULL OR m.valid_until>=?)")
            parameters.append(stamp)
        where = " AND ".join(clauses)
        limit_clause = ""
        if limit is not None:
            limit_clause = " LIMIT ?"
            parameters.append(limit)
        connection = self._connect()
        try:
            rows = connection.execute(
                f"""
                SELECT t.record_id AS record_id, m.owner AS owner, m.payload AS payload,
                       COUNT(*) AS hits
                FROM memory_terms t
                JOIN memories m ON m.record_id = t.record_id
                WHERE {where}
                GROUP BY t.record_id, m.owner, m.payload
                ORDER BY hits DESC, t.record_id ASC{limit_clause}
                """,
                parameters,
            ).fetchall()
        finally:
            connection.close()
        hits = [
            row for row in rows if self._row_consistent(row, self.owner or None)
        ]
        hits.sort(key=lambda row: (-int(row["hits"]), str(row["record_id"])))
        if limit is not None:
            hits = hits[:limit]
        return [str(row["record_id"]) for row in hits]

    def count(self, *, kind: MemoryKind | str | None = None, include_archived: bool = True) -> int:
        """How many records match -- used by the status line and the gate."""
        clauses: list[str] = []
        params: list[Any] = []
        if kind is not None:
            clauses.append("kind=?")
            params.append(kind.value if isinstance(kind, MemoryKind) else str(kind))
        if not include_archived:
            clauses.append("archived=0")
        if self.owner:
            clauses.append("owner=?")
            params.append(self.owner)
        where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        connection = self._connect()
        try:
            rows = connection.execute(
                f"SELECT owner, payload FROM memories{where}", params
            ).fetchall()
        finally:
            connection.close()
        return sum(1 for row in rows if self._row_consistent(row, self.owner or None))

    def counts_by_kind(self, *, include_archived: bool = True) -> dict[str, int]:
        """A per-category count, so a status line reports every category."""
        result = {kind.value: 0 for kind in DURABLE_KINDS}
        clauses: list[str] = []
        params: list[Any] = []
        if not include_archived:
            clauses.append("archived=0")
        if self.owner:
            clauses.append("owner=?")
            params.append(self.owner)
        where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        connection = self._connect()
        try:
            rows = connection.execute(
                f"SELECT kind, owner, payload FROM memories{where}", params
            ).fetchall()
        finally:
            connection.close()
        for row in rows:
            if not self._row_consistent(row, self.owner or None):
                continue
            kind = str(row["kind"])
            result[kind] = result.get(kind, 0) + 1
        return result

    def duplicates(self, *, kind: MemoryKind | str | None = None) -> list[tuple[str, ...]]:
        """Groups of records sharing the same content terms.

        Detection only: nothing is merged or deleted, because a near-duplicate may
        carry different provenance or a later correction. The caller decides.
        """
        connection = self._connect()
        clauses: list[str] = []
        params: list[Any] = []
        if kind is not None:
            clauses.append("m.kind=?")
            params.append(kind.value if isinstance(kind, MemoryKind) else str(kind))
        if self.owner:
            clauses.append("m.owner=?")
            params.append(self.owner)
        where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        try:
            rows = connection.execute(
                "SELECT t.record_id AS record_id, m.owner AS owner, m.payload AS payload, "
                "GROUP_CONCAT(t.term, ' ') AS signature "
                "FROM memory_terms t JOIN memories m ON m.record_id = t.record_id"
                f"{where} GROUP BY t.record_id, m.owner, m.payload",
                params,
            ).fetchall()
        finally:
            connection.close()
        buckets: dict[str, list[str]] = {}
        for row in rows:
            if not self._row_consistent(row, self.owner or None):
                continue
            signature = " ".join(sorted(set(str(row["signature"]).split())))
            buckets.setdefault(signature, []).append(str(row["record_id"]))
        return [tuple(sorted(ids)) for ids in buckets.values() if len(ids) > 1]

    # -- integrity / backup / restore --------------------------------------
    def integrity_check(self) -> tuple[bool, str]:
        """SQLite's own integrity check, surfaced honestly."""
        connection = self._connect()
        try:
            row = connection.execute("PRAGMA integrity_check").fetchone()
        except sqlite3.DatabaseError as error:  # a corrupt file fails to open
            return False, f"the database could not be opened: {error}"
        finally:
            connection.close()
        message = str(row[0]) if row is not None else "unknown"
        return message.lower() == "ok", message

    def backup(self, destination: str | Path) -> BackupReport:
        """Write a consistent copy of the database to ``destination``.

        Uses SQLite's online backup API, so the copy is transactionally
        consistent even while the database is open, and it is validated before
        the report says ``ok``. The copy is assembled beside the destination and
        atomically renamed into place, so a failed backup leaves an existing
        backup intact. On a managed owner store the destination may not be
        another owner's memory folder, and an existing destination must belong
        to the same owner and contain only that owner's records.
        """
        try:
            target = self._safe_auxiliary(destination)
        except MemoryDatabaseError as error:
            return BackupReport(False, str(destination), 0, f"backup refused: {error}")
        if self.owner and self._storage is not None:
            target = self._storage.validate_memory_auxiliary_path(self.owner, target)
            if target == self.path:
                return BackupReport(False, str(target), 0, "a database cannot back up onto itself")
        if target.resolve() == self.path.resolve():
            return BackupReport(False, str(target), 0, "a database cannot back up onto itself")
        if target.exists():
            # A backup is a new recovery point. Overwriting an existing one (even a
            # same-owner backup) could destroy the only copy of an older state.
            return BackupReport(
                False,
                str(target),
                0,
                "backup refused: the destination already exists; choose a new path.",
            )
        if self.owner:
            ok, reason = self._owner_integrity(self.path, self.owner)
            if not ok:
                return BackupReport(False, str(target), 0, f"backup refused: {reason}.")
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            return BackupReport(False, str(target), 0, f"backup failed: {error}")
        temporary = target.with_name(f".{target.name}.{secrets.token_hex(8)}.tmp")
        source = self._connect()
        try:
            destination_connection = sqlite3.connect(temporary)
            try:
                source.backup(destination_connection)
                destination_connection.commit()
            finally:
                destination_connection.close()
            ok, message, records = self._inspect_backup(temporary)
            if not ok:
                temporary.unlink(missing_ok=True)
                return BackupReport(False, str(target), 0, message)
            for suffix in ("-wal", "-shm"):
                Path(str(temporary) + suffix).unlink(missing_ok=True)
            os.replace(temporary, target)
            return BackupReport(True, str(target), records, message)
        except (sqlite3.DatabaseError, OSError, MemoryDatabaseError) as error:
            temporary.unlink(missing_ok=True)
            return BackupReport(False, str(target), 0, f"backup failed: {error}")
        finally:
            source.close()

    def restore(self, source: str | Path) -> BackupReport:
        """Replace this database with a **validated** backup.

        The candidate is opened and integrity-checked first; only a readable,
        consistent database replaces the current one, and the current file is kept
        as ``<name>.pre-restore`` until the swap succeeds. A bad backup therefore
        cannot destroy a good database.
        """
        try:
            candidate = self._safe_auxiliary(source)
        except MemoryDatabaseError as error:
            return BackupReport(False, str(source), 0, f"restore refused: {error}")
        if self.owner and self._storage is not None:
            candidate = self._storage.validate_memory_auxiliary_path(self.owner, candidate)
            if candidate == self.path:
                return BackupReport(False, str(candidate), 0, "a database cannot restore from itself")
        if candidate.resolve() == self.path.resolve():
            return BackupReport(False, str(candidate), 0, "a database cannot restore from itself")
        if not candidate.exists():
            return BackupReport(False, str(candidate), 0, "the backup file does not exist.")
        if not self.owner and self.path.exists() and self._read_owner_marker(self.path):
            return BackupReport(
                False,
                str(candidate),
                0,
                "restore refused: the destination is a managed owner store.",
            )
        if self.owner:
            if self._read_owner_marker(self.path) != self.owner:
                return BackupReport(
                    False, str(candidate), 0, "restore refused: the destination is not this owner's store."
                )
            ok, reason = self._owner_integrity(self.path, self.owner)
            if not ok:
                return BackupReport(False, str(candidate), 0, f"restore refused: {reason}.")
            if self._read_owner_marker(candidate, immutable=True) != self.owner:
                return BackupReport(
                    False, str(candidate), 0, "restore refused: the backup belongs to another owner or is unmarked."
                )
            ok, reason = self._owner_integrity(candidate, self.owner, immutable=True)
            if not ok:
                return BackupReport(False, str(candidate), 0, f"restore refused: {reason}.")
        ok, message, _ = self._inspect_backup(candidate)
        if not ok:
            return BackupReport(False, str(candidate), 0, f"the backup failed its check: {message}")
        safety = self.path.with_suffix(self.path.suffix + ".pre-restore")
        temporary = self.path.with_name(f".{self.path.name}.{secrets.token_hex(8)}.restore")
        try:
            if self.path.exists():
                # Keep an older safety copy under a unique name rather than
                # destroying the previous recovery point.
                if safety.exists():
                    safety.replace(safety.with_name(f"{safety.name}.{secrets.token_hex(4)}"))
                source_connection = self._connect()
                try:
                    safety_connection = sqlite3.connect(safety)
                    try:
                        source_connection.backup(safety_connection)
                        safety_connection.commit()
                    finally:
                        safety_connection.close()
                finally:
                    source_connection.close()
                ok, reason, _ = self._inspect_backup(safety)
                if not ok:
                    return BackupReport(
                        False, str(candidate), 0, f"restore refused: safety copy failed: {reason}"
                    )
            candidate_connection = MemoryDatabase._readonly_connection(
                candidate, immutable=True
            )
            try:
                temporary_connection = sqlite3.connect(temporary)
                try:
                    candidate_connection.backup(temporary_connection)
                    temporary_connection.commit()
                finally:
                    temporary_connection.close()
            finally:
                candidate_connection.close()
            ok, reason, _ = self._inspect_backup(temporary)
            if not ok:
                return BackupReport(
                    False, str(candidate), 0, f"restore refused: staged copy failed: {reason}"
                )
            for suffix in ("-wal", "-shm"):
                Path(str(self.path) + suffix).unlink(missing_ok=True)
                Path(str(temporary) + suffix).unlink(missing_ok=True)
            try:
                os.replace(temporary, self.path)
            except OSError:
                # The live destination may now have no main file. The verified
                # safety copy is the rollback source.
                for suffix in ("-wal", "-shm"):
                    Path(str(self.path) + suffix).unlink(missing_ok=True)
                if safety.exists():
                    os.replace(safety, self.path)
                raise
        except (OSError, sqlite3.Error) as error:
            temporary.unlink(missing_ok=True)
            return BackupReport(False, str(candidate), 0, f"restore failed: {error}")
        self._initialize()
        return BackupReport(True, str(candidate), self.count(), "restored from the backup")

    def clear(self) -> None:
        """Remove this owner's records (used by a confirmed reset, never by retention)."""
        with self._transaction() as connection:
            if self.owner:
                connection.execute(
                    "DELETE FROM memory_terms WHERE record_id IN "
                    "(SELECT record_id FROM memories WHERE owner=?)",
                    (self.owner,),
                )
                connection.execute("DELETE FROM memories WHERE owner=?", (self.owner,))
            else:
                connection.execute("DELETE FROM memories")
                connection.execute("DELETE FROM memory_terms")

    def close(self) -> None:
        """No persistent connection is held; provided for symmetry."""
        return None


def _record_from_payload(payload: Any) -> MemoryRecord | None:
    """Parse one stored payload, returning ``None`` for a corrupt row."""
    try:
        data = json.loads(payload)
    except (TypeError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    try:
        return MemoryRecord.from_primitive(data)
    except (KeyError, TypeError, ValueError):
        return None


def _with_counters(
    record: MemoryRecord, access_count: Any, last_accessed: Any
) -> MemoryRecord:
    """Overlay the authoritative indexed counters onto a parsed payload."""
    from dataclasses import replace

    try:
        moment = datetime.fromisoformat(str(last_accessed)) if last_accessed else None
    except ValueError:
        moment = None
    count = int(access_count or 0)
    if count == record.access_count and moment == record.last_accessed:
        return record
    return replace(record, access_count=count, last_accessed=moment)


__all__ = [
    "MEMORY_OWNER_KEY",
    "SCHEMA_VERSION",
    "BackupReport",
    "MemoryConflictError",
    "MemoryDatabase",
    "MemoryDatabaseError",
    "MemoryLoadReport",
    "make_memory_id",
]
