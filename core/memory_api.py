"""The Unified Memory API: one authorized, audited entry point for memory.

Phase 3-M adds a single controlled Python surface over the memory the project
already has. It does **not** replace the memory engine:

* :class:`MemorySession` is an authenticated operation context. The **actor** is
  fixed when the session is opened and is never read from a payload; the
  **target owner** is a separate concept (``MemoryQuery.owner`` and the ``owner``
  arguments below). A caller cannot manufacture authorization by naming an owner.
* :class:`MemoryStoreRegistry` resolves every store through
  :mod:`core.learning_isolation` (memory databases, character learning stores)
  or through the project's existing legacy paths (``companion.db``,
  ``hakeem.db``, ``romance.db``). It never accepts a caller-supplied path for a
  managed store.
* Every read, search, write, and promotion calls
  :func:`core.learning_isolation.decide` **before** it touches storage, and
  writes are restricted to the actor's own store.
* Audit events record the operation, the actor, the owner, and a non-content
  detail. Memory content, queries, and secrets never enter the audit.

Legacy databases are exposed through read-only adapters (no migration, no
write): the companion database is Natasha's alone, Hakeem's is his alone, and the
Romance Studio database belongs to the main model's own application store.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from core.learning_audit import (
    EVENT_MEMORY_ACCESS,
    EVENT_MEMORY_MUTATION,
    EVENT_MEMORY_PROMOTION,
    EVENT_MEMORY_SEARCH,
    LearningAudit,
    default_audit,
)
from core.learning_isolation import (
    MAIN_MODEL_OWNER,
    AccessDecision,
    LearningAccessError,
    assert_owner,
    decide,
    owner_for,
)
from core.memory_contracts import (
    record_payload,
    search_result_payload,
    validate_promotion_request,
    validate_promotion_result,
    validate_query,
    validate_record,
)
from core.memory_management import PersonalityMemoryRegistry
from core.memory_promotion import PromotionOutcome, promote_memory_records
from core.memory_record import MemoryKind, MemoryRecord
from core.memory_retrieval import MemoryRetriever, RetrievalReport
from core.storage_registry import (
    LEGACY_OWNERS as REGISTRY_LEGACY_OWNERS,
)
from core.storage_registry import (
    LEGACY_TITLES as REGISTRY_LEGACY_TITLES,
)
from core.storage_registry import (
    StoragePathError,
    StorageRegistry,
)

#: The three legacy SQLite databases, and the owner each belongs to. The mapping
#: lives in the storage registry so there is one source of truth for the path and
#: the owner; Natasha's companion database and Hakeem's database are private to
#: their character, and the Romance Studio database belongs to the main model.
LEGACY_OWNERS: dict[str, str] = dict(REGISTRY_LEGACY_OWNERS)
LEGACY_TITLES: dict[str, str] = dict(REGISTRY_LEGACY_TITLES)


@dataclass
class LegacyStoreAdapter:
    """A read-only, owner-authorized view over one legacy SQLite database.

    It opens the file with SQLite's ``mode=ro`` URI and never runs a migration,
    ``CREATE``, ``INSERT``, or ``UPDATE``. Access is **self-only**: only the owner
    the database belongs to may list or read it, even when the broader policy
    would allow the main model to learn from that character. The knowledge path
    is :class:`core.character_learning_store.CharacterLearningStore`, not this
    raw conversation database.
    """

    name: str
    owner: str
    path: Path
    title: str = ""
    storage_registry: StorageRegistry | None = None

    def __post_init__(self) -> None:
        if self.storage_registry is not None:
            self.path = self.storage_registry.validate_legacy_path(self.name, self.path)

    @property
    def available(self) -> bool:
        return self.path.is_file()

    def _authorize(self, reader: str) -> str:
        reader_owner = owner_for(reader)
        target = owner_for(self.owner)
        assert_owner(reader_owner)
        assert_owner(target)
        if reader_owner != target:
            raise LearningAccessError(
                f"{self.name} is private to {target}; {reader_owner} may not read it."
            )
        decision = decide(reader_owner, target)
        if not decision.allowed:
            raise LearningAccessError(decision.reason)
        return target

    def _connect(self) -> sqlite3.Connection:
        if not self.available:
            raise FileNotFoundError(f"The legacy store {self.name!r} is not present.")
        connection = sqlite3.connect(f"file:{self.path}?mode=ro", uri=True)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA query_only = ON")
        return connection

    def tables(self, reader: str) -> tuple[str, ...]:
        """The table names, for the owner only."""
        self._authorize(reader)
        if not self.available:
            return ()
        connection = self._connect()
        try:
            rows = connection.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()
        finally:
            connection.close()
        return tuple(str(row["name"]) for row in rows)

    def stats(self, reader: str) -> dict[str, int]:
        """A real row count per table, for the owner only."""
        self._authorize(reader)
        counts: dict[str, int] = {}
        for table in self.tables(reader):
            connection = self._connect()
            try:
                quoted = '"' + table.replace('"', '""') + '"'
                row = connection.execute(f"SELECT COUNT(*) AS n FROM {quoted}").fetchone()
            finally:
                connection.close()
            counts[table] = int(row["n"]) if row is not None else 0
        return counts

    def rows(self, reader: str, table: str, *, limit: int = 50) -> tuple[dict[str, Any], ...]:
        """A bounded read of one table, for the owner only."""
        self._authorize(reader)
        if table not in self.tables(reader):
            raise KeyError(f"Unknown table {table!r} in {self.name!r}.")
        bounded = max(1, min(int(limit), 500))
        connection = self._connect()
        try:
            quoted = '"' + table.replace('"', '""') + '"'
            rows = connection.execute(f"SELECT * FROM {quoted} LIMIT ?", (bounded,)).fetchall()
        finally:
            connection.close()
        return tuple({key: row[key] for key in row.keys()} for row in rows)

    def describe(self) -> str:
        state = "present" if self.available else "not present"
        return f"{self.title or self.name} ({self.owner}): {state} at {self.path}"


class MemoryStoreRegistry:
    """One place that resolves every memory store the project has.

    A managed store's path is derived from the owner through
    :mod:`core.learning_isolation`; a caller never supplies it. Legacy stores keep
    their existing paths and are exposed through read-only adapters.
    """

    def __init__(
        self,
        *,
        data_root: str | Path | None = None,
        memory_registry: PersonalityMemoryRegistry | None = None,
        storage_registry: StorageRegistry | None = None,
    ) -> None:
        if storage_registry is not None:
            self._storage = storage_registry
        elif memory_registry is not None:
            self._storage = memory_registry.storage_registry
        else:
            self._storage = StorageRegistry(data_root=data_root)
        self._data_root = self._storage.data_root if data_root is not None else None
        self._memory_registry = memory_registry or PersonalityMemoryRegistry(
            data_root=self._data_root,
            storage_registry=self._storage,
        )

    @property
    def memory_registry(self) -> PersonalityMemoryRegistry:
        return self._memory_registry

    @property
    def storage_registry(self) -> StorageRegistry:
        """The one path policy every store in this registry delegates to."""
        return self._storage

    def memory_path(self, owner: str) -> Path:
        """The durable memory database path for ``owner``."""
        return self._storage.memory_path(owner)

    def owner_memory(self, owner: str, *, reader: str) -> Any:
        """``owner``'s memory as read by ``reader`` (the policy decides)."""
        return self._memory_registry.owner_memory(owner, reader=reader)

    def read_memory(self, reader: str, owner: str) -> Any:
        """``owner``'s memory as read by ``reader`` -- refused by the policy."""
        return self._memory_registry.read_memory(reader, owner)

    def manager_for(self, owner: str, *, reader: str) -> Any:
        """A self-only management surface, checked before any path is resolved."""
        return self._memory_registry.manager_for(owner, reader=reader)

    def can_read(self, reader: str, owner: str) -> bool:
        """Whether ``reader`` may read ``owner``'s memory, by the one policy."""
        return self._memory_registry.can_read(reader, owner)

    def readable_owners(self, reader: str) -> tuple[str, ...]:
        """The owners ``reader`` may read, resolved by the one policy."""
        return self._memory_registry.readable_owners(reader)

    def learning_store(self, owner: str, *, reader: str = MAIN_MODEL_OWNER) -> Any:
        """The owner's isolated learning-record store, as read by ``reader``."""
        from core.character_learning_store import CharacterLearningStore

        return CharacterLearningStore(owner, storage_registry=self._storage, reader=reader)

    def learning_path(self, owner: str) -> Path:
        """The owner's isolated learning directory."""
        return self._storage.learning_dir(owner)

    def legacy(self, name: str, *, path: str | Path | None = None) -> LegacyStoreAdapter:
        """A read-only adapter for ``companion``, ``hakeem``, or ``romance``.

        The path is the registry's registered legacy location. A caller may pass
        the same path explicitly (a compatibility convenience), but a different
        path is refused rather than silently opening an unregistered database.
        A test that needs a synthetic database builds :class:`LegacyStoreAdapter`
        directly, where the path is the test's own temporary file.
        """
        if name not in LEGACY_OWNERS:
            raise KeyError(f"Unknown legacy memory store {name!r}.")
        registered = self._storage.legacy_path(name)
        if path is not None:
            try:
                registered = self._storage.validate_legacy_path(name, path)
            except StoragePathError as error:
                raise StoragePathError(
                    "The legacy adapter path is not the registered legacy location."
                ) from error
        return LegacyStoreAdapter(
            name=name,
            owner=LEGACY_OWNERS[name],
            path=registered,
            title=LEGACY_TITLES[name],
            storage_registry=self._storage,
        )

    def legacy_names(self) -> tuple[str, ...]:
        return tuple(LEGACY_OWNERS)

    def describe(self) -> str:
        lines = [
            f"{name}: owner={owner} path={self._storage.legacy_path(name)}"
            for name, owner in LEGACY_OWNERS.items()
        ]
        return "\n".join(lines)

    def close(self) -> None:
        self._memory_registry.close()


@dataclass
class MemorySession:
    """An authenticated memory operation context.

    ``actor`` is fixed at construction and is the only identity the policy sees.
    The ``owner`` arguments name the **target**; they never grant access.
    """

    actor: str
    registry: MemoryStoreRegistry
    audit: LearningAudit = field(default_factory=default_audit)

    def __post_init__(self) -> None:
        self.actor = owner_for(self.actor)
        try:
            assert_owner(self.actor)
        except LearningAccessError as error:
            self.audit.log_denied(self.actor, self.actor, str(error))
            raise

    # -- identity and authorization ---------------------------------------
    @property
    def memory(self) -> Any:
        """The actor's own memory (opened lazily)."""
        return self.registry.owner_memory(self.actor, reader=self.actor)

    @property
    def retriever(self) -> MemoryRetriever:
        return MemoryRetriever(self.memory)

    def _authorize(self, owner: str, action: str) -> AccessDecision:
        target = owner_for(owner)
        try:
            assert_owner(target)
        except LearningAccessError as error:
            self.audit.log_denied(self.actor, target, str(error))
            raise
        decision = decide(self.actor, target)
        if not decision.allowed:
            self.audit.log_denied(self.actor, target, decision.reason)
            raise LearningAccessError(decision.reason)
        return decision

    def _require_own(self, owner: str | None) -> str:
        target = owner_for(owner or self.actor)
        try:
            assert_owner(target)
        except LearningAccessError as error:
            self.audit.log_denied(self.actor, target, str(error))
            raise
        if target != self.actor:
            reason = "a write may target only the actor's own store."
            self.audit.log_denied(self.actor, target, reason)
            raise LearningAccessError(reason)
        self._authorize(target, "write")
        return target

    def _log(self, kind: str, owner: str, detail: str, record_id: str = "") -> None:
        self.audit.log(kind, actor=self.actor, owner=owner, detail=detail, record_id=record_id)

    # -- write ------------------------------------------------------------
    def remember(
        self,
        content: str,
        *,
        owner: str | None = None,
        kind: MemoryKind | str = MemoryKind.EPISODIC,
        summary: str = "",
        source: str = "system",
        source_reference: str = "",
        confidence: float = 0.5,
        importance: float = 0.5,
        valid_from: datetime | None = None,
        valid_until: datetime | None = None,
        entities: Iterable[str] = (),
        relations: Iterable[tuple[str, str, str]] = (),
        evidence_ids: Iterable[str] = (),
        task_refs: Iterable[str] = (),
        tags: Iterable[str] = (),
        metadata: Mapping[str, Any] | None = None,
    ) -> MemoryRecord:
        """Capture one memory into the actor's own store."""
        target = self._require_own(owner)
        memory = self.registry.owner_memory(target, reader=self.actor)
        kind_value = kind if isinstance(kind, MemoryKind) else MemoryKind(str(kind))
        kwargs: dict[str, Any] = {
            "kind": kind_value,
            "summary": summary,
            "source": source,
            "source_reference": source_reference,
            "confidence": confidence,
            "importance": importance,
            "valid_from": valid_from,
            "valid_until": valid_until,
            "entities": tuple(entities),
            "relations": tuple(relations),
            "evidence_ids": tuple(evidence_ids),
            "task_refs": tuple(task_refs),
            "tags": tuple(tags),
            "metadata": dict(metadata or {}),
        }
        if kind_value is MemoryKind.WORKING:
            record = memory.capture(content, **kwargs)
            record_payload(record)
        else:
            preview = memory.capture(content, persist=False, **kwargs)
            record_payload(preview)
            record = memory.database.save(preview)
        self._log(
            EVENT_MEMORY_MUTATION,
            target,
            f"remembered kind={record.kind.value}",
            record.record_id,
        )
        return record

    def remember_contract(self, payload: Mapping[str, Any]) -> MemoryRecord:
        """Validate a ``MemoryRecord.v1`` payload and store it in the actor's store."""
        stamped = validate_record(dict(payload))
        record = MemoryRecord.from_primitive(stamped)
        target = self._require_own(record.owner or self.actor)
        if target != record.owner:
            raise LearningAccessError("a contract record must name the actor's own store.")
        memory = self.registry.owner_memory(target, reader=self.actor)
        if record.kind is MemoryKind.WORKING:
            saved = memory.working.put(record)
        else:
            saved = memory.database.save(record)
        self._log(
            EVENT_MEMORY_MUTATION,
            target,
            f"remembered kind={saved.kind.value}",
            saved.record_id,
        )
        return saved

    def correct(
        self,
        record_id: str,
        new_content: str,
        *,
        owner: str | None = None,
        reason: str = "",
        confidence: float | None = None,
        verification: str = "provisional",
    ) -> Any:
        """Correct a record through a new superseding record (old one kept)."""
        target = self._require_own(owner)
        manager = self.registry.manager_for(target, reader=self.actor)
        report = manager.correct(
            record_id,
            new_content,
            reason=reason,
            confidence=confidence,
            verification=verification,
        )
        self._log(EVENT_MEMORY_MUTATION, target, f"correct {record_id}", record_id)
        return report

    def archive(self, record_id: str, *, owner: str | None = None) -> Any:
        target = self._require_own(owner)
        manager = self.registry.manager_for(target, reader=self.actor)
        report = manager.archive(record_id)
        self._log(EVENT_MEMORY_MUTATION, target, f"archive {record_id}", record_id)
        return report

    def verify(self, record_id: str, *, owner: str | None = None, status: str = "verified") -> Any:
        target = self._require_own(owner)
        manager = self.registry.manager_for(target, reader=self.actor)
        report = manager.verify(record_id, status=status)
        self._log(EVENT_MEMORY_MUTATION, target, f"verify {record_id} -> {status}", record_id)
        return report

    # -- read / search ----------------------------------------------------
    def recall(
        self,
        query: str | Mapping[str, Any] = "",
        *,
        owner: str | None = None,
        kinds: Sequence[MemoryKind | str] | None = None,
        entities: Sequence[str] = (),
        limit: int = 20,
        min_score: float = 0.0,
        created_between: tuple[datetime | None, datetime | None] | None = None,
        valid_at: datetime | None = None,
        tags: Sequence[str] = (),
        include_archived: bool = False,
        touch: bool = True,
    ) -> RetrievalReport:
        """Retrieve memories the actor may read, through the policy."""
        if isinstance(query, Mapping):
            payload = validate_query(dict(query))
            owner = str(payload["owner"])
            query_text = str(payload.get("query", ""))
            kinds = payload.get("kinds", kinds)
            entities = payload.get("entities", entities)
            limit = int(payload.get("limit", limit))
            min_score = float(payload.get("min_score", min_score))
            include_archived = bool(payload.get("include_archived", include_archived))
            touch = bool(payload.get("touch", touch))
            tags = payload.get("tags", tags)
            valid_at = _parse_time(payload.get("valid_at")) or valid_at
            window = payload.get("created_between")
            if window is not None:
                created_between = (_parse_time(window[0]), _parse_time(window[1]))
        else:
            query_text = str(query)

        target = owner_for(owner or self.actor)
        self._authorize(target, "read")
        memory = self.registry.read_memory(self.actor, target)
        report = MemoryRetriever(memory).retrieve(
            query_text,
            kinds=kinds,
            entities=entities,
            limit=limit,
            min_score=min_score,
            created_between=created_between,
            valid_at=valid_at,
            tags=tags,
            include_archived=include_archived,
            touch=touch,
        )
        self._log(
            EVENT_MEMORY_SEARCH,
            target,
            f"{report.count} hit(s) over {report.scanned} record(s)",
        )
        return report

    def recall_contract(self, query: str | Mapping[str, Any] = "", **kwargs: Any) -> dict[str, Any]:
        """A ``MemorySearchResult.v1`` payload for :meth:`recall`."""
        return search_result_payload(self.recall(query, **kwargs))

    def search(self, query: str | Mapping[str, Any] = "", **kwargs: Any) -> RetrievalReport:
        """Alias of :meth:`recall`."""
        return self.recall(query, **kwargs)

    def get(self, record_id: str, *, owner: str | None = None) -> MemoryRecord | None:
        target = owner_for(owner or self.actor)
        self._authorize(target, "read")
        record = self.registry.read_memory(self.actor, target).get(record_id)
        self._log(EVENT_MEMORY_ACCESS, target, f"get {record_id}", record_id)
        return record

    def count(self, *, owner: str | None = None, kind: MemoryKind | str | None = None) -> int:
        """Owner-scoped count; the policy runs before the database is opened."""
        target = owner_for(owner or self.actor)
        self._authorize(target, "count")
        value = self.registry.read_memory(self.actor, target).count(kind=kind)
        self._log(EVENT_MEMORY_ACCESS, target, f"count kind={kind or 'all'}")
        return int(value)

    def search_terms(
        self, terms: Sequence[str], *, owner: str | None = None, limit: int = 50
    ) -> tuple[str, ...]:
        """Owner-scoped term index; never exposes another owner's ids."""
        target = owner_for(owner or self.actor)
        self._authorize(target, "search")
        memory = self.registry.read_memory(self.actor, target)
        ids = tuple(memory.database.search_terms(list(terms), limit=limit))
        self._log(EVENT_MEMORY_SEARCH, target, f"term index ({len(ids)} id(s))")
        return ids

    def duplicates(
        self, *, owner: str | None = None, kind: MemoryKind | str | None = None
    ) -> tuple[tuple[str, ...], ...]:
        """Owner-scoped duplicate detection; detection only, never a merge."""
        target = owner_for(owner or self.actor)
        self._authorize(target, "duplicates")
        groups = tuple(self.registry.read_memory(self.actor, target).duplicates(kind=kind))
        self._log(EVENT_MEMORY_ACCESS, target, f"duplicates ({len(groups)} group(s))")
        return groups

    # -- promotion --------------------------------------------------------
    def promote(self, request: Mapping[str, Any]) -> PromotionOutcome:
        """Promote trusted records from a shareable source into the actor's store."""
        payload = validate_promotion_request(dict(request))
        source = str(payload["source_owner"])
        evidence = [str(item) for item in payload["evidence"]]
        record_ids = [str(item) for item in payload["record_ids"]]
        try:
            outcome = promote_memory_records(
                self.actor,
                source,
                registry=self.registry.memory_registry,
                record_ids=record_ids,
                evidence=evidence,
            )
        except LearningAccessError as error:
            self.audit.log_denied(self.actor, owner_for(source), str(error))
            raise
        self._log(
            EVENT_MEMORY_PROMOTION,
            owner_for(source),
            outcome.describe(),
        )
        return outcome

    def promote_contract(self, request: Mapping[str, Any]) -> dict[str, Any]:
        """A ``MemoryPromotionResult.v1`` payload for :meth:`promote`."""
        payload = validate_promotion_result(self.promote(request).to_primitive())
        return payload

    # -- audit ------------------------------------------------------------
    def audit_events(self, *, limit: int = 200) -> tuple[Any, ...]:
        """Audit events the actor may see (its own acts or its own store)."""
        events = self.audit.events(limit=limit)
        if self.actor == MAIN_MODEL_OWNER:
            return events
        return tuple(
            event for event in events if event.actor == self.actor or event.owner == self.actor
        )

    def describe(self) -> str:
        return f"memory session for {self.actor}"


def open_session(
    actor: str = MAIN_MODEL_OWNER,
    *,
    data_root: str | Path | None = None,
    audit: LearningAudit | None = None,
) -> MemorySession:
    """Build a session for ``actor`` (raises for an unknown owner)."""
    registry = MemoryStoreRegistry(data_root=data_root)
    if audit is None:
        if data_root is None:
            audit = default_audit()
        else:
            audit = LearningAudit(storage_registry=registry.storage_registry)
    return MemorySession(actor=actor, registry=registry, audit=audit)


def default_session(
    actor: str = MAIN_MODEL_OWNER,
    *,
    data_root: str | Path | None = None,
    audit: LearningAudit | None = None,
) -> MemorySession | None:
    """A session for a UI entry point, or ``None`` when it cannot be opened.

    A GUI or CLI must still start on a read-only data folder; the caller can then
    fall back to the controller without durable memory, exactly as before.
    """
    try:
        session = open_session(actor, data_root=data_root, audit=audit)
        # Open the actor's own memory now, so a read-only data folder is reported
        # here (and the caller can fall back) instead of on the first turn.
        _ = session.memory
        return session
    except (LearningAccessError, OSError, sqlite3.Error):
        return None


def _parse_time(value: Any) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value
    try:
        parsed = datetime.fromisoformat(str(value))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed


__all__ = [
    "LEGACY_OWNERS",
    "LEGACY_TITLES",
    "LegacyStoreAdapter",
    "MemorySession",
    "MemoryStoreRegistry",
    "default_session",
    "open_session",
]
