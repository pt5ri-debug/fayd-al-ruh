"""Memory management: inspect, search, correct, archive, export, back up, restore.

Phase 2 requires the memory to be *manageable*, not merely stored: a user must be
able to look at a record, see where it came from, correct it through an auditable
operation, mark it superseded, archive it, export it, back it up, restore it, and
find duplicates -- **without anything being deleted automatically**.

Two objects live here:

* :class:`MemoryManager` -- the operations over one owner's memory. Every mutating
  operation is explicit and returns a report; none is triggered by a read.
* :class:`PersonalityMemoryRegistry` -- one memory per personality, resolved
  through :mod:`core.learning_isolation`. This is what makes the task's isolation
  rule *structural*: a caller asks for a personality's memory **as** a reader, and
  the registry refuses a read the policy does not allow *before* it resolves a
  path. Natasha's memory is private, so no other personality and not even the main
  model can reach it through this interface.

Nothing here deletes a memory record. ``forget`` archives; a confirmed ``reset``
is the only thing that clears, and it is named as a destructive act.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from types import MappingProxyType
from typing import Any

from core.learning_isolation import (
    LearningAccessError,
    assert_owner,
    decide,
    is_owner,
    owner_for,
)
from core.long_term_memory import LongTermMemory, MemoryStatus
from core.memory_db import BackupReport, MemoryLoadReport
from core.memory_record import (
    DURABLE_KINDS,
    MemoryKind,
    MemoryRecord,
    as_utc,
    normalise_window,
    now_utc,
)
from core.memory_retrieval import DEFAULT_LIMIT, MemoryRetriever, RetrievalReport
from core.storage_registry import StorageRegistry
from core.trusted_identity import TrustedActor, require_private_authority

#: The file name the durable memory database uses inside an owner's folder.
MEMORY_DB_NAME = "memory.sqlite3"

#: The file name a default export/backup uses.
EXPORT_NAME = "memory-export.json"
BACKUP_NAME = "memory-backup.sqlite3"

#: The memory database schema version this build writes (re-exported for docs).
MEMORY_EXPORT_VERSION = 1


@dataclass
class ExportReport:
    """What an export wrote and how much of it."""

    ok: bool
    path: str
    records: int = 0
    message: str = ""

    def describe(self) -> str:
        return f"{'ok' if self.ok else 'failed'}: {self.message} ({self.path})"


@dataclass
class DuplicateGroup:
    """A set of records with identical content terms (detected, never merged)."""

    record_ids: tuple[str, ...]
    kinds: tuple[str, ...] = ()
    owners: tuple[str, ...] = ()

    @property
    def size(self) -> int:
        return len(self.record_ids)

    def describe(self) -> str:
        return f"{self.size} records share content: {', '.join(self.record_ids)}"


@dataclass
class ManagementReport:
    """The outcome of one management operation, in one readable object."""

    action: str
    changed: int = 0
    record_ids: tuple[str, ...] = ()
    message: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.message.lower().startswith("refused")

    def describe(self) -> str:
        base = f"{self.action}: {self.changed} record(s) affected"
        return f"{base} -- {self.message}" if self.message else base


class MemoryManager:
    """The internal management surface over one owner's long-term memory.

    Application-level mutations must go through
    :class:`core.memory_api.MemorySession`, which supplies the authenticated
    actor, the isolation check, and the mutation audit. This manager is the
    low-level service ``MemorySession`` delegates to; a direct caller gets the
    storage operation but not the session audit.
    """

    def __init__(
        self,
        memory: LongTermMemory,
        *,
        retriever: MemoryRetriever | None = None,
        export_dir: str | Path | None = None,
    ) -> None:
        self.memory = memory
        self.retriever = retriever or MemoryRetriever(memory)
        self.export_dir = Path(export_dir) if export_dir is not None else None

    # -- inspect ------------------------------------------------------------
    def inspect(self, record_id: str) -> MemoryRecord | None:
        """One record, with everything it carries (a working item is included)."""
        return self.memory.get(record_id)

    def provenance(self, record_id: str) -> dict[str, Any]:
        """Where a record came from and how it is regarded.

        Returns the source, the reference, the confidence, the verification
        status, the timestamps, and the supersession links -- the whole chain, so
        a correction is visible rather than hidden.
        """
        record = self.memory.get(record_id)
        if record is None:
            return {}
        return {
            "record_id": record.record_id,
            "kind": record.kind.value,
            "owner": record.owner,
            "source": record.source,
            "source_reference": record.source_reference,
            "confidence": record.confidence,
            "verification": record.verification,
            "trusted": record.trusted,
            "created_at": record.created_at.isoformat(),
            "valid_from": record.valid_from.isoformat() if record.valid_from else "",
            "valid_until": record.valid_until.isoformat() if record.valid_until else "",
            "supersedes": record.supersedes,
            "superseded_by": record.superseded_by,
            "archived": record.archived,
            "entities": list(record.entities),
            "relations": [list(relation) for relation in record.relations],
            "evidence_ids": list(record.evidence_ids),
        }

    def search(
        self,
        query: str,
        *,
        kinds: Iterable[MemoryKind | str] | None = None,
        limit: int = DEFAULT_LIMIT,
        include_archived: bool = False,
        touch: bool = False,
    ) -> RetrievalReport:
        """Search the memory through the one retrieval interface.

        ``touch=False`` by default here: a *management* search is an inspection,
        not a use, so it does not reinforce anything. The answer path calls the
        retriever directly and does touch.
        """
        return self.retriever.retrieve(
            query,
            kinds=kinds,
            limit=limit,
            include_archived=include_archived,
            touch=touch,
        )

    def page(
        self,
        *,
        kind: MemoryKind | str | None = None,
        limit: int = 50,
        offset: int = 0,
        include_archived: bool = False,
        verification: str | None = None,
        created_between: tuple[datetime | None, datetime | None] | None = None,
    ) -> tuple[list[MemoryRecord], MemoryLoadReport]:
        """A bounded page for a UI list (never the whole store)."""
        return self.memory.page(
            kind=kind,
            limit=limit,
            offset=offset,
            include_archived=include_archived,
            verification=verification,
            created_between=created_between,
        )

    # -- correct / supersede ------------------------------------------------
    def correct(
        self,
        record_id: str,
        new_content: str,
        *,
        reason: str = "",
        confidence: float | None = None,
        verification: str = "provisional",
    ) -> ManagementReport:
        """Correct a record through a new, superseding record (old one kept)."""
        try:
            old, new = self.memory.correct(
                record_id,
                new_content,
                reason=reason,
                confidence=confidence,
                verification=verification,
            )
        except KeyError:
            return ManagementReport("correct", 0, (), f"refused: no record {record_id!r}")
        return ManagementReport(
            "correct",
            2,
            (old.record_id, new.record_id),
            f"superseded {old.record_id} with {new.record_id}"
            + (f" ({reason})" if reason else ""),
        )

    def mark_superseded(self, record_id: str, *, superseded_by: str = "") -> ManagementReport:
        """Mark a record superseded without writing a replacement."""
        if not self.memory.mark_superseded(record_id, superseded_by=superseded_by):
            return ManagementReport("supersede", 0, (), f"refused: no record {record_id!r}")
        return ManagementReport("supersede", 1, (record_id,), "marked superseded")

    def verify(self, record_id: str, *, status: str = "verified") -> ManagementReport:
        """Explicitly set a record's verification status (an auditable act).

        This is the *only* way a record becomes trusted. Capture never verifies.
        """
        record = self.memory.get(record_id)
        if record is None:
            return ManagementReport("verify", 0, (), f"refused: no record {record_id!r}")
        if record.kind is MemoryKind.WORKING:
            return ManagementReport(
                "verify",
                0,
                (),
                "refused: working memory is runtime state, not a durable record",
            )
        from dataclasses import replace

        from core.memory_record import VERIFICATIONS

        if status not in VERIFICATIONS:
            return ManagementReport("verify", 0, (), f"refused: unknown status {status!r}")
        if record.verification == status:
            return ManagementReport(
                "verify", 0, (record_id,), f"already {status}; no change"
            )
        self.memory.database.save(replace(record, verification=status))
        return ManagementReport("verify", 1, (record_id,), f"verification set to {status}")

    # -- archive ------------------------------------------------------------
    def archive(self, record_id: str) -> ManagementReport:
        """Archive a record: kept, and excluded from default reads."""
        record = self.memory.database.get(record_id)
        if record is None:
            return ManagementReport("archive", 0, (), f"refused: no record {record_id!r}")
        if record.archived:
            return ManagementReport("archive", 0, (record_id,), "already archived; no change")
        if not self.memory.archive(record_id):
            return ManagementReport("archive", 0, (), f"refused: no record {record_id!r}")
        return ManagementReport("archive", 1, (record_id,), "archived")

    def archive_expired(self, *, before: datetime | None = None) -> ManagementReport:
        """Archive every record whose validity ended before ``before``."""
        moment = before or now_utc()
        expired = self.memory.expire(before=moment, archive=True)
        return ManagementReport(
            "archive-expired", len(expired), expired, f"validity ended before {moment.date()}"
        )

    # -- duplicate detection ------------------------------------------------
    def duplicates(self, *, kind: MemoryKind | str | None = None) -> tuple[DuplicateGroup, ...]:
        """Detect near-duplicates by identical content terms -- never merge them.

        A duplicate may carry different provenance or a later correction, so the
        manager only *reports* the groups; a caller decides what to do.
        """
        groups: list[DuplicateGroup] = []
        for ids in self.memory.duplicates(kind=kind):
            records = [self.memory.database.get(record_id) for record_id in ids]
            present = [record for record in records if record is not None]
            groups.append(
                DuplicateGroup(
                    record_ids=tuple(ids),
                    kinds=tuple(sorted({record.kind.value for record in present})),
                    owners=tuple(sorted({record.owner for record in present})),
                )
            )
        return tuple(groups)

    # -- export / backup / restore -----------------------------------------
    def export(self, destination: str | Path | None = None) -> ExportReport:
        """Write the memory as a portable JSON document (provenance included)."""
        target = Path(destination) if destination is not None else (
            (self.export_dir / EXPORT_NAME) if self.export_dir is not None else None
        )
        if target is None:
            return ExportReport(False, "", 0, "no export destination was given")
        target.parent.mkdir(parents=True, exist_ok=True)
        records = [record.to_primitive() for record in self.memory.all_records(include_archived=True)]
        document = {
            "version": MEMORY_EXPORT_VERSION,
            "owner": self.memory.owner,
            "exported_at": now_utc().isoformat(),
            "count": len(records),
            "records": records,
        }
        try:
            target.write_text(json.dumps(document, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError as error:
            return ExportReport(False, str(target), 0, f"export failed: {error}")
        return ExportReport(True, str(target), len(records), "exported")

    def backup(self, destination: str | Path | None = None) -> BackupReport:
        """Write a consistent copy of the database (SQLite online backup)."""
        target = Path(destination) if destination is not None else (
            (self.export_dir / BACKUP_NAME) if self.export_dir is not None else None
        )
        if target is None:
            return BackupReport(False, "", 0, "no backup destination was given")
        return self.memory.backup(target)

    def restore(self, source: str | Path) -> BackupReport:
        """Restore from a validated backup (the current file is kept as a safety copy)."""
        return self.memory.restore(source)

    # -- reset (destructive, named as such) --------------------------------
    def reset(self, *, confirmed: bool = False) -> ManagementReport:
        """Clear every durable record -- refused unless ``confirmed=True``."""
        if not confirmed:
            return ManagementReport(
                "reset", 0, (), "refused: reset is destructive and needs confirmed=True"
            )
        before = self.memory.database.count(include_archived=True)
        self.memory.database.clear()
        return ManagementReport("reset", before, (), f"cleared {before} record(s)")


class ReadOnlyMemory:
    """An immutable snapshot of one owner's :class:`LongTermMemory`.

    A cross-owner read (the main model reading a shareable character) must never
    become a write. This facade deliberately holds **no** writable memory or
    database object: it snapshots the records and the lexical term index at
    construction and serves every read from that snapshot. There is therefore no
    ``_memory`` or ``database._database`` to reach, even by ordinary attribute
    access. ``touch`` remains a no-op.

    The trade-off is that a snapshot is not live: a caller that needs to see a
    later write must ask the registry for a fresh read facade. That is the
    correct direction for a cross-owner reader and is documented here rather than
    hidden.
    """

    def __init__(self, memory: LongTermMemory, *, page_size: int = 500) -> None:
        self._owner = memory.owner
        records = tuple(memory.all_records(include_archived=True, page_size=page_size))
        self._records = MappingProxyType({record.record_id: record for record in records})
        terms: dict[str, set[str]] = {}
        for record in records:
            for term in record.terms:
                terms.setdefault(term, set()).add(record.record_id)
        self._terms = MappingProxyType(
            {term: tuple(sorted(ids)) for term, ids in terms.items()}
        )
        self._status = memory.status()

    @property
    def owner(self) -> str:
        return self._owner

    @property
    def database(self) -> _ReadOnlyDatabase:
        return _ReadOnlyDatabase(self._records, self._terms)

    def get(self, record_id: str) -> MemoryRecord | None:
        return self._records.get(record_id)

    def _selected(
        self,
        *,
        kind: MemoryKind | str | None = None,
        include_archived: bool = False,
        verification: str | None = None,
        source: str | None = None,
        created_between: tuple[datetime | None, datetime | None] | None = None,
        valid_at: datetime | None = None,
        newest_first: bool = True,
    ) -> list[MemoryRecord]:
        kind_value = kind.value if isinstance(kind, MemoryKind) else (
            str(kind) if kind is not None else None
        )
        window = normalise_window(created_between)
        if valid_at is not None and not isinstance(valid_at, datetime):
            raise ValueError("A validity filter must be a datetime or None.")
        normalised_valid_at = as_utc(valid_at) if valid_at is not None else None
        start, end = window if window is not None else (None, None)
        selected = []
        for record in self._records.values():
            if kind_value is not None and record.kind.value != kind_value:
                continue
            if not include_archived and not record.active:
                continue
            if verification is not None and record.verification != verification:
                continue
            if source is not None and record.source != source:
                continue
            if start is not None and record.created_at < start:
                continue
            if end is not None and record.created_at > end:
                continue
            if normalised_valid_at is not None and not record.is_valid_at(normalised_valid_at):
                continue
            selected.append(record)
        # Match ``MemoryDatabase.list_records`` exactly: created_at DESC/ASC, then
        # record_id ASC in both directions. Two stable sorts express that without
        # reversing the tie-breaker along with the timestamp.
        selected.sort(key=lambda record: record.record_id)
        selected.sort(key=lambda record: record.created_at, reverse=newest_first)
        return selected

    def page(self, **kwargs: Any) -> tuple[list[MemoryRecord], MemoryLoadReport]:
        limit = int(kwargs.pop("limit", 50))
        offset = int(kwargs.pop("offset", 0))
        if limit < 1:
            raise ValueError("A memory page must have a positive limit.")
        if offset < 0:
            raise ValueError("A memory page offset cannot be negative.")
        selected = self._selected(**kwargs)
        page = selected[offset : offset + limit]
        return page, MemoryLoadReport(loaded=len(page), scanned=len(page))

    def all_records(self, **kwargs: Any) -> tuple[MemoryRecord, ...]:
        return tuple(self._selected(**kwargs))

    def count(self, **kwargs: Any) -> int:
        kwargs.setdefault("include_archived", True)
        return len(self._selected(**kwargs))

    def counts_by_kind(self, *, include_archived: bool = True) -> dict[str, int]:
        counts = {kind.value: 0 for kind in DURABLE_KINDS}
        for record in self._selected(include_archived=include_archived):
            counts[record.kind.value] = counts.get(record.kind.value, 0) + 1
        return counts

    def duplicates(self, *, kind: MemoryKind | str | None = None) -> list[tuple[str, ...]]:
        kind_value = kind.value if isinstance(kind, MemoryKind) else (
            str(kind) if kind is not None else None
        )
        buckets: dict[str, list[str]] = {}
        for record in self._records.values():
            if kind_value is not None and record.kind.value != kind_value:
                continue
            signature = " ".join(sorted(record.terms))
            buckets.setdefault(signature, []).append(record.record_id)
        return [tuple(sorted(ids)) for ids in buckets.values() if len(ids) > 1]

    def status(self) -> MemoryStatus:
        return self._status

    def touch(self, record_ids: Sequence[str], **kwargs: Any) -> int:
        return 0


class _ReadOnlyDatabase:
    """An immutable snapshot of the read methods the retriever needs.

    It deliberately has no underlying ``MemoryDatabase``; ``touch`` is a no-op
    and every lookup is served from the snapshot built by :class:`ReadOnlyMemory`.
    """

    def __init__(
        self,
        records: Mapping[str, MemoryRecord],
        terms: Mapping[str, tuple[str, ...]],
    ) -> None:
        self._records = records
        self._terms = terms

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
        if limit is not None and limit < 1:
            raise ValueError("A term search limit must be positive or None.")
        window = normalise_window(created_between)
        if valid_at is not None and not isinstance(valid_at, datetime):
            raise ValueError("A validity filter must be a datetime or None.")
        normalised_valid_at = as_utc(valid_at) if valid_at is not None else None
        kind_values = {
            kind.value if isinstance(kind, MemoryKind) else str(kind)
            for kind in (kinds or ())
        }
        hits: dict[str, int] = {}
        for term in {term for term in terms if term}:
            for record_id in self._terms.get(term, ()):
                record = self._records.get(record_id)
                if record is None:
                    continue
                if not include_archived and not record.active:
                    continue
                if kind_values and record.kind.value not in kind_values:
                    continue
                if window is not None:
                    start, end = window
                    if start is not None and record.created_at < start:
                        continue
                    if end is not None and record.created_at > end:
                        continue
                if normalised_valid_at is not None and not record.is_valid_at(normalised_valid_at):
                    continue
                hits[record_id] = hits.get(record_id, 0) + 1
        ordered = sorted(hits, key=lambda record_id: (-hits[record_id], record_id))
        return ordered if limit is None else ordered[:limit]

    def get(self, record_id: str) -> MemoryRecord | None:
        return self._records.get(record_id)

    def touch(self, record_ids: Sequence[str], **kwargs: Any) -> int:
        return 0


class PersonalityMemoryRegistry:
    """One long-term memory per personality, isolated by the project's own policy.

    The registry resolves an owner's database path from
    :func:`core.learning_isolation.store_dir` and enforces the same access rules
    the learning stores use: a personality reads its own memory, the main model
    may read a *shareable* personality's memory, and **Natasha's memory is private**
    -- refused before any path is resolved. Each personality therefore has its own
    episodic and procedural memory, and a cross-personality read is impossible
    through this interface rather than merely discouraged.

    Shared *semantic* knowledge is the Phase-1 Cognitive Core, not this store: a
    semantic memory here is one personality's own record that *references* the
    shared graph. Reading shared knowledge never transfers a private experience.
    """

    def __init__(
        self,
        *,
        data_root: str | Path | None = None,
        storage_registry: StorageRegistry | None = None,
        authority: TrustedActor | None = None,
    ) -> None:
        self._storage = storage_registry or StorageRegistry(data_root=data_root)
        self._data_root = self._storage.data_root if data_root is not None else None
        self._authority = authority
        self._stores: dict[str, LongTermMemory] = {}

    @property
    def storage_registry(self) -> StorageRegistry:
        """The one path policy this registry delegates to."""
        return self._storage

    def _db_path(self, owner: str) -> Path:
        """The database path for ``owner`` -- its own isolated folder.

        The path is resolved by :class:`core.storage_registry.StorageRegistry`, so
        one owner's database can never be opened as another's. The owner name
        determines the folder; a caller never supplies a path.
        """
        resolved = owner_for(owner)
        assert_owner(resolved)
        return self._storage.memory_path(resolved)

    def db_path(self, owner: str) -> Path:
        """Public path resolution for the unified registry (F-07)."""
        return self._db_path(owner)

    def _owner_memory(
        self, owner: str, *, authority: TrustedActor | None = None
    ) -> LongTermMemory:
        """Open (or reuse) one owner's store -- the internal, already-checked path."""
        resolved = owner_for(owner)
        if not is_owner(resolved):
            raise LearningAccessError(f"{owner!r} is not a known memory owner.")
        trusted = authority or self._authority
        require_private_authority(resolved, trusted, operation="opening memory")
        if resolved not in self._stores:
            self._stores[resolved] = LongTermMemory(
                resolved,
                self._db_path(resolved),
                storage_registry=self._storage,
                authority=trusted,
            )
        return self._stores[resolved]

    def owner_memory(self, owner: str, *, reader: str) -> LongTermMemory | ReadOnlyMemory:
        """``owner``'s memory **as read by** ``reader`` -- refused by the policy.

        The reader is explicit and required, so no caller can reach another
        owner's store by simply naming it (F-03). An owner's own read passes and
        returns the writable store; a permitted cross-owner read returns an
        immutable :class:`ReadOnlyMemory` snapshot. There is no public registry
        method that hands a cross-owner reader a writable ``LongTermMemory``.
        """
        resolved = owner_for(owner)
        reader_owner = owner_for(reader)
        assert_owner(resolved)
        assert_owner(reader_owner)
        require_private_authority(
            resolved, self._authority, operation="reading memory"
        )
        decision = decide(reader_owner, resolved)
        if not decision.allowed:
            raise LearningAccessError(decision.reason)
        memory = self._owner_memory(resolved, authority=self._authority)
        return memory if reader_owner == resolved else ReadOnlyMemory(memory)

    def read_memory(self, reader: str, owner: str) -> LongTermMemory | ReadOnlyMemory:
        """``owner``'s memory **as read by** ``reader`` -- refused if not permitted.

        This is a named alias for :meth:`owner_memory`; both now enforce the
        same rule, so there is no second public path that returns a writable
        cross-owner store.
        """
        return self.owner_memory(owner, reader=reader)

    def can_read(self, reader: str, owner: str) -> bool:
        """Whether ``reader`` may read ``owner``'s memory (a pure policy check)."""
        return decide(reader, owner).allowed

    def readable_owners(self, reader: str) -> tuple[str, ...]:
        """Every owner whose memory ``reader`` may read (its own first)."""
        from core.learning_isolation import OWNERS

        resolved = owner_for(reader)
        return tuple(owner for owner in OWNERS if self.can_read(resolved, owner))

    def manager_for(self, owner: str, *, reader: str) -> MemoryManager:
        """A **self-only** management surface over ``owner``'s own memory.

        Management includes writes (correct, verify, archive, reset), so it is
        never granted to a cross-owner reader: the main model may *read* a
        shareable character's memory, but only that character may manage it.
        ``reader`` is required and checked before any path is resolved (F-03).
        """
        resolved = owner_for(owner)
        reader_owner = owner_for(reader)
        assert_owner(resolved)
        assert_owner(reader_owner)
        if reader_owner != resolved:
            raise LearningAccessError(
                "memory management is self-only; use read_memory for a permitted read."
            )
        decision = decide(reader_owner, resolved)
        if not decision.allowed:
            raise LearningAccessError(decision.reason)
        return MemoryManager(self._owner_memory(resolved, authority=self._authority))

    def close(self) -> None:
        """Drop the cached stores (the databases hold no open connection)."""
        self._stores.clear()


__all__ = [
    "BACKUP_NAME",
    "EXPORT_NAME",
    "MEMORY_DB_NAME",
    "MEMORY_EXPORT_VERSION",
    "DuplicateGroup",
    "ExportReport",
    "ManagementReport",
    "MemoryManager",
    "PersonalityMemoryRegistry",
    "ReadOnlyMemory",
]


def memory_sequence(memory: LongTermMemory, kind: MemoryKind | str | None = None) -> Sequence[MemoryRecord]:
    """A convenience: every record of a kind, as a tuple (bounded by the store)."""
    return tuple(memory.all_records(kind=kind))
