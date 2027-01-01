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
from dataclasses import dataclass, replace
from datetime import datetime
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
from core.memory_db import MemoryConflictError
from core.memory_management import PersonalityMemoryRegistry
from core.memory_promotion import PromotionOutcome, promote_memory_records
from core.memory_record import MemoryKind, MemoryRecord, as_utc
from core.memory_reference_validation import (
    MODE_OFF,
    MemoryReferenceValidationError,
    MemoryReferenceValidator,
    ReferenceValidationMode,
    ReferenceValidationReport,
    resolve_mode,
)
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
from core.trusted_identity import (
    TrustedActor,
    require_private_authority,
    revoke_trusted_actor,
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
    authority: TrustedActor | None = None

    def __post_init__(self) -> None:
        if self.storage_registry is not None:
            self.path = self.storage_registry.validate_legacy_path(self.name, self.path)
        if self.path.is_symlink() or self.path.parent.is_symlink():
            raise LearningAccessError("The legacy store path is a symbolic link.")
        if self.path.is_file() and self.path.stat().st_nlink > 1:
            raise LearningAccessError("The legacy store path is a hard link.")

    @property
    def available(self) -> bool:
        return self.path.is_file()

    def _authorize(self, reader: str) -> str:
        reader_owner = owner_for(reader)
        target = owner_for(self.owner)
        assert_owner(reader_owner)
        assert_owner(target)
        require_private_authority(
            target, self.authority, operation="reading legacy memory"
        )
        if reader_owner != target:
            raise LearningAccessError(
                f"{self.name} is private to {target}; {reader_owner} may not read it."
            )
        decision = decide(reader_owner, target)
        if not decision.allowed:
            raise LearningAccessError(decision.reason)
        return target

    def _connect(self) -> sqlite3.Connection:
        if self.path.is_symlink() or self.path.parent.is_symlink() or (
            self.path.is_file() and self.path.stat().st_nlink > 1
        ):
            raise LearningAccessError("The legacy store path is a linked file.")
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
        actor: str | None = None,
        authority: TrustedActor | None = None,
    ) -> None:
        if storage_registry is not None:
            self._storage = storage_registry
        elif memory_registry is not None:
            self._storage = memory_registry.storage_registry
        else:
            self._storage = StorageRegistry(data_root=data_root)
        self._data_root = self._storage.data_root if data_root is not None else None
        self._authority = authority
        self._memory_registry = memory_registry or PersonalityMemoryRegistry(
            data_root=self._data_root,
            storage_registry=self._storage,
            authority=authority,
        )
        if authority is not None and getattr(self._memory_registry, "_authority", None) is None:
            self._memory_registry._authority = authority
        if self._authority is None:
            self._authority = getattr(self._memory_registry, "_authority", None)
        self._actor = owner_for(actor) if actor else ""
        if self._actor:
            assert_owner(self._actor)
            require_private_authority(
                self._actor, self._authority, operation="opening session"
            )

    def bind_actor(
        self, actor: str, *, authority: TrustedActor | None = None
    ) -> MemoryStoreRegistry:
        """Bind this registry to one trusted actor, once.

        A registry with an actor can no longer be asked to act as a different
        reader. A registry without an actor is the low-level compatibility
        constructor used by tests and internal builders; application sessions
        always bind before any operation. ``authority`` lets a directly built
        :class:`MemorySession` supply the capability it was given.
        """
        resolved = owner_for(actor)
        assert_owner(resolved)
        effective = authority or self._authority
        require_private_authority(resolved, effective, operation="binding session")
        if self._actor and self._actor != resolved:
            raise LearningAccessError("This registry is already bound to another actor.")
        self._actor = resolved
        if self._authority is None:
            self._authority = effective
        if getattr(self._memory_registry, "_authority", None) is None:
            self._memory_registry._authority = effective
        return self

    def _reader(self, reader: str | None) -> str:
        """Resolve a reader through the registry's trusted binding."""
        if self._actor:
            if reader is None:
                return self._actor
            if owner_for(reader) != self._actor:
                raise LearningAccessError(
                    "A bound registry cannot be asked to act as another reader."
                )
            return self._actor
        return reader or ""

    def _path_access(self, owner: str, reader: str | None) -> None:
        """Check policy before a bound registry resolves an owner path.

        An unbound registry is the low-level compatibility constructor, so it keeps
        resolving paths without a reader. Once an actor is bound, however, a path is
        owner data too: asking for another owner's directory must fail here rather
        than handing the caller a location it could open directly.
        """
        if not self._actor:
            return
        trusted = self._reader(reader)
        decision = decide(trusted, owner)
        if not decision.allowed:
            raise LearningAccessError(decision.reason)

    def promote(
        self,
        reader: str,
        source_owner: str,
        *,
        record_ids: Iterable[str] | None = None,
        evidence: Iterable[str] = (),
        verify: bool = False,
        reference_validator: MemoryReferenceValidator | None = None,
        reference_validation: ReferenceValidationMode | str = MODE_OFF,
    ) -> PromotionOutcome:
        """Run the one governed cross-owner promotion through this registry."""
        trusted = self._reader(reader)
        return promote_memory_records(
            trusted,
            source_owner,
            registry=self._memory_registry,
            record_ids=record_ids,
            evidence=evidence,
            verify=verify,
            reference_validator=reference_validator,
            reference_validation=reference_validation,
        )

    @property
    def storage_registry(self) -> StorageRegistry:
        """The one path policy every store in this registry delegates to."""
        return self._storage

    def memory_path(self, owner: str, *, reader: str | None = None) -> Path:
        """The durable memory database path for ``owner``.

        On a bound registry the policy is checked before the path is resolved, so
        an actor cannot use this method to discover another owner's store location.
        An unbound registry keeps the low-level compatibility behaviour.
        """
        self._path_access(owner, reader)
        return self._storage.memory_path(owner)

    def owner_memory(self, owner: str, *, reader: str | None = None) -> Any:
        """``owner``'s memory as read by the trusted reader (the policy decides)."""
        trusted = self._reader(reader)
        require_private_authority(owner, self._authority, operation="opening memory")
        return self._memory_registry.owner_memory(owner, reader=trusted)

    def read_memory(self, reader: str, owner: str) -> Any:
        """``owner``'s memory as read by the trusted reader -- refused by policy."""
        trusted = self._reader(reader)
        return self._memory_registry.read_memory(trusted, owner)

    def manager_for(self, owner: str, *, reader: str | None = None) -> Any:
        """A self-only management surface, checked before any path is resolved."""
        trusted = self._reader(reader)
        return self._memory_registry.manager_for(owner, reader=trusted)

    def can_read(self, reader: str, owner: str) -> bool:
        """Whether the trusted reader may read ``owner``'s memory."""
        trusted = self._reader(reader)
        return self._memory_registry.can_read(trusted, owner)

    def readable_owners(self, reader: str) -> tuple[str, ...]:
        """The owners the trusted reader may read, resolved by the one policy."""
        trusted = self._reader(reader)
        return self._memory_registry.readable_owners(trusted)

    def learning_store(self, owner: str, *, reader: str | None = None) -> Any:
        """The owner's isolated learning-record store, as read by the trusted reader."""
        from core.character_learning_store import CharacterLearningStore

        trusted = self._reader(reader)
        require_private_authority(owner, self._authority, operation="opening learning")
        return CharacterLearningStore.read_for(
            owner,
            storage_registry=self._storage,
            reader=trusted,
            authority=self._authority,
        )

    def learning_path(self, owner: str, *, reader: str | None = None) -> Path:
        """The owner's isolated learning directory.

        The same pre-resolution policy check as :meth:`memory_path` applies once the
        registry is bound to an actor.
        """
        self._path_access(owner, reader)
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
            authority=self._authority,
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


class MemorySession:
    """An authenticated memory operation context.

    ``actor`` is fixed at construction and is the only identity the policy sees.
    The ``owner`` arguments name the **target**; they never grant access. The
    underlying registry is deliberately private: exposing it would let a caller
    ask the registry to act as another reader, which is exactly the identity
    substitution this boundary exists to prevent.

    The session is the application-level mutation boundary. A durable write,
    correction, archive, verification, decay, working-memory promotion, or
    cross-owner promotion goes through this class so it is authorized before a
    store is opened and audited exactly once when it really changes persistent
    state. Low-level ``LongTermMemory``/``MemoryDatabase`` and
    ``MemoryManager`` operations remain available for internal services,
    maintenance, backup/restore, and compatibility, but they do not create the
    session's mutation event.
    """

    def __init__(
        self,
        actor: str,
        registry: MemoryStoreRegistry,
        audit: LearningAudit | None = None,
        *,
        authority: TrustedActor | None = None,
        reference_validator: MemoryReferenceValidator | None = None,
        reference_validation: ReferenceValidationMode | str = MODE_OFF,
    ) -> None:
        self._actor = owner_for(actor)
        self.audit = audit or default_audit()
        self._reference_validation = resolve_mode(reference_validation)
        self._reference_validator = reference_validator
        self._last_reference_report: ReferenceValidationReport | None = None
        try:
            assert_owner(self._actor)
        except LearningAccessError as error:
            self.audit.log_denied(self._actor, self._actor, str(error))
            raise
        effective = authority or getattr(registry, "_authority", None)
        try:
            require_private_authority(
                self._actor, effective, operation="opening session"
            )
        except LearningAccessError as error:
            self.audit.log_denied(self._actor, self._actor, str(error))
            raise
        self._registry = registry.bind_actor(self._actor, authority=effective)
        self._authority = effective
        self._closed = False

    @property
    def actor(self) -> str:
        """The authenticated actor; immutable for the session's lifetime."""
        return self._actor

    @property
    def reference_validator(self) -> MemoryReferenceValidator | None:
        """The validator used by this session, or ``None`` when validation is off."""
        return self._reference_validator

    @property
    def reference_validation(self) -> ReferenceValidationMode:
        """The session's default reference-validation mode."""
        return self._reference_validation

    @property
    def last_reference_report(self) -> ReferenceValidationReport | None:
        """The most recent report produced by a write or explicit validation."""
        return self._last_reference_report

    def _validate_references(
        self,
        record: MemoryRecord,
        *,
        owner: str,
        memory: Any,
        mode: ReferenceValidationMode | str | None = None,
    ) -> ReferenceValidationReport | None:
        """Validate one preview under the session's policy, before persistence.

        The owner has already been authorized and ``memory`` is already the
        actor's own store, so ``memory.get`` is the only record lookup used for
        supersession references. No other owner's store is ever consulted.
        """
        resolved = self._reference_validation if mode is None else resolve_mode(mode)
        if resolved is ReferenceValidationMode.OFF:
            self._last_reference_report = None
            return None
        validator = self._reference_validator or MemoryReferenceValidator()
        report = validator.validate(
            record,
            mode=resolved,
            owner=owner,
            record_lookup=memory.get,
        )
        self._last_reference_report = report
        if report.fatal:
            raise MemoryReferenceValidationError(report)
        return report

    def validate_references(
        self,
        record: MemoryRecord,
        *,
        owner: str | None = None,
        mode: ReferenceValidationMode | str | None = None,
    ) -> ReferenceValidationReport:
        """Validate a proposed record without writing it (read-only helper)."""
        target = self._require_own(owner)
        resolved = self._reference_validation if mode is None else resolve_mode(mode)
        if resolved is ReferenceValidationMode.OFF:
            off_report = ReferenceValidationReport(mode=resolved)
            self._last_reference_report = off_report
            return off_report
        memory = self._registry.owner_memory(target, reader=self.actor)
        report = self._validate_references(record, owner=target, memory=memory, mode=resolved)
        assert report is not None
        return report

    def _require_open(self) -> None:
        if self._closed:
            raise LearningAccessError("This memory session is closed.")

    def close(self) -> None:
        """Close the session and invalidate every retained operation."""
        if self._closed:
            return
        self._closed = True
        revoke_trusted_actor(self._authority)
        self._registry.close()

    def __repr__(self) -> str:
        return f"MemorySession(actor={self._actor!r})"

    # -- identity and authorization ---------------------------------------
    @property
    def memory(self) -> Any:
        """The actor's own memory (opened lazily)."""
        self._require_open()
        return self._registry.owner_memory(self.actor, reader=self.actor)

    @property
    def retriever(self) -> MemoryRetriever:
        self._require_open()
        return MemoryRetriever(self.memory)

    def _authorize(self, owner: str, action: str) -> AccessDecision:
        self._require_open()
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
        self._require_open()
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
        self._require_open()
        self.audit.log(kind, actor=self.actor, owner=owner, detail=detail, record_id=record_id)

    def _log_duplicate(self, owner: str, kind: MemoryKind, record_id: str) -> None:
        """Record an idempotent duplicate without claiming a mutation happened."""
        self._log(
            EVENT_MEMORY_ACCESS,
            owner,
            f"remember duplicate kind={kind.value}; existing record preserved",
            record_id,
        )

    @staticmethod
    def _records_equivalent(existing: MemoryRecord, candidate: MemoryRecord) -> bool:
        """Whether a retry carries the same material record data.

        Lifecycle fields (``created_at``, access counters, verification,
        supersession, archive state) are deliberately excluded: they describe
        what happened to the record, not what the caller asked to store.
        """
        fields = (
            "owner",
            "kind",
            "content",
            "summary",
            "source",
            "source_reference",
            "confidence",
            "importance",
            "valid_from",
            "valid_until",
            "entities",
            "relations",
            "evidence_ids",
            "task_refs",
            "tags",
            "metadata",
        )
        return all(getattr(existing, name) == getattr(candidate, name) for name in fields)

    @staticmethod
    def _existing_record(
        memory: Any, kind: MemoryKind, record_id: str
    ) -> MemoryRecord | None:
        if kind is MemoryKind.WORKING:
            return memory.working.peek(record_id)
        return memory.database.get(record_id)

    @staticmethod
    def _preserve_lifecycle(
        existing: MemoryRecord, candidate: MemoryRecord
    ) -> MemoryRecord:
        """Keep the lifecycle of the record an explicit update is replacing."""
        return replace(
            candidate,
            created_at=existing.created_at,
            valid_from=(
                candidate.valid_from if candidate.valid_from is not None else existing.valid_from
            ),
            valid_until=(
                candidate.valid_until if candidate.valid_until is not None else existing.valid_until
            ),
            verification=existing.verification,
            access_count=existing.access_count,
            last_accessed=existing.last_accessed,
            superseded_by=existing.superseded_by,
            supersedes=existing.supersedes,
            archived=existing.archived,
        )

    def _persist_record(
        self,
        memory: Any,
        record: MemoryRecord,
        *,
        target: str,
        update_existing: bool,
    ) -> tuple[MemoryRecord, bool]:
        """Store a preview under the governed write rules.

        Returns ``(record, changed)``. A duplicate is idempotent when the
        material data matches; a materially different duplicate is a conflict
        unless the caller explicitly asked to update. A conflict never writes.
        """
        existing = self._existing_record(memory, record.kind, record.record_id)
        if existing is not None:
            if self._records_equivalent(existing, record):
                self._log_duplicate(target, record.kind, existing.record_id)
                return existing, False
            if not update_existing:
                self._log(
                    EVENT_MEMORY_ACCESS,
                    target,
                    f"remember conflict kind={record.kind.value}; existing record preserved",
                    record.record_id,
                )
                raise MemoryConflictError(
                    f"A record with id {record.record_id!r} already exists with different data."
                )
            record = self._preserve_lifecycle(existing, record)
            if record.kind is MemoryKind.WORKING:
                return memory.working.update(record), True
            return memory.database.update(record), True
        try:
            if record.kind is MemoryKind.WORKING:
                return memory.working.insert(record), True
            return memory.database.insert(record), True
        except MemoryConflictError:
            current = self._existing_record(memory, record.kind, record.record_id)
            if current is None:
                raise
            if self._records_equivalent(current, record):
                self._log_duplicate(target, record.kind, current.record_id)
                return current, False
            if not update_existing:
                self._log(
                    EVENT_MEMORY_ACCESS,
                    target,
                    f"remember conflict kind={record.kind.value}; existing record preserved",
                    record.record_id,
                )
                raise MemoryConflictError(
                    f"A record with id {record.record_id!r} already exists with different data."
                ) from None
            record = self._preserve_lifecycle(current, record)
            if record.kind is MemoryKind.WORKING:
                return memory.working.put(record), True
            return memory.database.update(record), True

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
        record_id: str | None = None,
        created_at: datetime | None = None,
        update_existing: bool = False,
        reference_validation: ReferenceValidationMode | str | None = None,
    ) -> MemoryRecord:
        """Capture one memory into the actor's own store.

        ``record_id`` is optional and keeps a caller's own stable identifier
        (the legacy cognitive loop names an observation by its own id). Normal
        callers omit it and receive the content-addressed id.

        Ordinary capture is insert-only: a duplicate id returns the existing
        record when the material data matches, and raises
        :class:`~core.memory_db.MemoryConflictError` when it differs.
        ``update_existing=True`` is the explicit replace-or-create operation for
        a caller that really means to update.
        """
        target = self._require_own(owner)
        kind_value = kind if isinstance(kind, MemoryKind) else MemoryKind(str(kind))
        memory = self._registry.owner_memory(target, reader=self.actor)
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
            "record_id": record_id,
            "created_at": created_at,
        }
        preview = memory.capture(content, persist=False, **kwargs)
        record_payload(preview)
        self._validate_references(
            preview, owner=target, memory=memory, mode=reference_validation
        )
        record, changed = self._persist_record(
            memory,
            preview,
            target=target,
            update_existing=update_existing,
        )
        if changed:
            self._log(
                EVENT_MEMORY_MUTATION,
                target,
                f"remembered kind={record.kind.value}",
                record.record_id,
            )
        return record

    def remember_contract(
        self,
        payload: Mapping[str, Any],
        *,
        update_existing: bool = False,
        reference_validation: ReferenceValidationMode | str | None = None,
    ) -> MemoryRecord:
        """Validate a ``MemoryRecord.v1`` payload and store it in the actor's store.

        A repeated id is idempotent when the material record data matches; a
        materially different duplicate raises
        :class:`~core.memory_db.MemoryConflictError` unless
        ``update_existing=True`` explicitly asks for a replace-or-create write.
        """
        stamped = validate_record(dict(payload))
        record = MemoryRecord.from_primitive(stamped)
        record_owner = owner_for(record.owner or self.actor)
        target = self._require_own(record_owner)
        if target != record_owner:
            raise LearningAccessError("a contract record must name the actor's own store.")
        if record.owner != target:
            # ``owner_for`` accepts the mouth vocabulary ("sources", "model").
            # Store the canonical owner so the database owner marker and the
            # payload agree; the identity is still exactly the actor's own.
            record = replace(record, owner=target)
        memory = self._registry.owner_memory(target, reader=self.actor)
        record_payload(record)
        self._validate_references(
            record, owner=target, memory=memory, mode=reference_validation
        )
        saved, changed = self._persist_record(
            memory,
            record,
            target=target,
            update_existing=update_existing,
        )
        if changed:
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
        manager = self._registry.manager_for(target, reader=self.actor)
        report = manager.correct(
            record_id,
            new_content,
            reason=reason,
            confidence=confidence,
            verification=verification,
        )
        if report.ok and report.changed:
            self._log(EVENT_MEMORY_MUTATION, target, f"correct {record_id}", record_id)
        return report

    def archive(self, record_id: str, *, owner: str | None = None) -> Any:
        target = self._require_own(owner)
        manager = self._registry.manager_for(target, reader=self.actor)
        report = manager.archive(record_id)
        if report.ok and report.changed:
            self._log(EVENT_MEMORY_MUTATION, target, f"archive {record_id}", record_id)
        return report

    def verify(self, record_id: str, *, owner: str | None = None, status: str = "verified") -> Any:
        target = self._require_own(owner)
        manager = self._registry.manager_for(target, reader=self.actor)
        report = manager.verify(record_id, status=status)
        if report.ok and report.changed:
            self._log(EVENT_MEMORY_MUTATION, target, f"verify {record_id} -> {status}", record_id)
        return report

    def apply_decay(
        self,
        rate: float = 0.01,
        *,
        owner: str | None = None,
        now: datetime | None = None,
    ) -> tuple[Any, ...]:
        """Decay active episodic memories in the actor's own store."""
        target = self._require_own(owner)
        memory = self._registry.owner_memory(target, reader=self.actor)
        before = {
            record.record_id: record.importance
            for record in memory.all_records(
                kind=MemoryKind.EPISODIC, include_archived=False
            )
        }
        updated = memory.apply_decay(rate, now=now)
        changed = tuple(
            record
            for record in updated
            if before.get(record.record_id) != record.importance
        )
        if changed:
            self._log(EVENT_MEMORY_MUTATION, target, f"decay {len(changed)} record(s)")
        return tuple(updated)

    def promote_working(self, *, minimum_importance: float = 0.5) -> Any:
        """Consolidate the actor's working items through the governed session.

        Working memory is runtime state, but promoting it writes durable episodic
        records. When a session is present that write must be authorized and
        audited like every other mutation, so the controller no longer reaches
        around this layer with its raw ``LongTermMemory``.
        """
        target = self._require_own(None)
        memory = self._registry.owner_memory(target, reader=self.actor)
        report = memory.promote_working(minimum_importance=minimum_importance)
        if report.changed:
            already = len(getattr(report, "already_present", ()))
            skipped = len(report.skipped) - already
            self._log(
                EVENT_MEMORY_MUTATION,
                target,
                (
                    f"promoted {len(report.promoted)} working item(s); "
                    f"already present={already}; below threshold={skipped}"
                ),
            )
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
            parsed_valid_at = _parse_time(payload.get("valid_at"))
            if parsed_valid_at is not None:
                valid_at = parsed_valid_at
            window = payload.get("created_between")
            if window is not None:
                if not isinstance(window, (list, tuple)) or len(window) != 2:
                    raise ValueError("A creation-time window must contain exactly two entries.")
                created_between = (_parse_time(window[0]), _parse_time(window[1]))
        else:
            query_text = str(query)

        target = owner_for(owner or self.actor)
        self._authorize(target, "read")
        memory = self._registry.read_memory(self.actor, target)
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
        record = self._registry.read_memory(self.actor, target).get(record_id)
        self._log(EVENT_MEMORY_ACCESS, target, f"get {record_id}", record_id)
        return record

    def count(self, *, owner: str | None = None, kind: MemoryKind | str | None = None) -> int:
        """Owner-scoped count; the policy runs before the database is opened."""
        target = owner_for(owner or self.actor)
        self._authorize(target, "count")
        value = self._registry.read_memory(self.actor, target).count(kind=kind)
        self._log(EVENT_MEMORY_ACCESS, target, f"count kind={kind or 'all'}")
        return int(value)

    def readable_owners(self) -> tuple[str, ...]:
        """The owners this session's actor may read, own store first.

        The registry resolves this through :mod:`core.learning_isolation`; a
        session for a character therefore sees only that character, while the
        main model sees itself plus the shareable characters. Natasha is absent
        for the main model, so a caller cannot use this list to reach her.
        """
        self._require_open()
        return tuple(self._registry.readable_owners(self.actor))

    def search_terms(
        self,
        terms: Sequence[str],
        *,
        owner: str | None = None,
        limit: int = 50,
        include_archived: bool = False,
    ) -> tuple[str, ...]:
        """Owner-scoped term index; never exposes another owner's ids.

        Ordinary lookup excludes archived and superseded records, so a caller
        cannot use the raw index to discover ids the retrieval path would hide.
        ``include_archived=True`` is the explicit historical read.
        """
        target = owner_for(owner or self.actor)
        self._authorize(target, "search")
        memory = self._registry.read_memory(self.actor, target)
        ids = tuple(
            memory.database.search_terms(
                list(terms), limit=limit, include_archived=include_archived
            )
        )
        self._log(EVENT_MEMORY_SEARCH, target, f"term index ({len(ids)} id(s))")
        return ids

    def duplicates(
        self, *, owner: str | None = None, kind: MemoryKind | str | None = None
    ) -> tuple[tuple[str, ...], ...]:
        """Owner-scoped duplicate detection; detection only, never a merge."""
        target = owner_for(owner or self.actor)
        self._authorize(target, "duplicates")
        groups = tuple(self._registry.read_memory(self.actor, target).duplicates(kind=kind))
        self._log(EVENT_MEMORY_ACCESS, target, f"duplicates ({len(groups)} group(s))")
        return groups

    # -- promotion --------------------------------------------------------
    def promote(self, request: Mapping[str, Any]) -> PromotionOutcome:
        """Promote trusted records from a shareable source into the actor's store."""
        self._require_open()
        payload = validate_promotion_request(dict(request))
        source = str(payload["source_owner"])
        evidence = [str(item) for item in payload["evidence"]]
        record_ids = [str(item) for item in payload["record_ids"]]
        try:
            outcome = self._registry.promote(
                self.actor,
                source,
                record_ids=record_ids,
                evidence=evidence,
                reference_validator=self._reference_validator,
                reference_validation=self._reference_validation,
            )
        except LearningAccessError as error:
            self.audit.log_denied(self.actor, owner_for(source), str(error))
            raise
        reports = tuple(getattr(outcome, "validation_reports", ()))
        self._last_reference_report = reports[-1] if reports else None
        if outcome.count:
            self._log(
                EVENT_MEMORY_MUTATION,
                self.actor,
                f"promoted {outcome.count} record(s) from {owner_for(source)}",
            )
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
        """Audit events the actor may see, with the same privacy as the API.

        The visibility filter and private-owner redaction live in
        :meth:`core.learning_audit.LearningAudit.visible_events`, so a direct
        session caller and the HTTP endpoint cannot disagree. The filter runs
        before the bounded window, so pagination cannot bypass it.
        """
        self._require_open()
        return self.audit.visible_events(self.actor, limit=limit)

    def describe(self) -> str:
        return f"memory session for {self.actor}"


def open_session(
    actor: str = MAIN_MODEL_OWNER,
    *,
    data_root: str | Path | None = None,
    audit: LearningAudit | None = None,
    authority: TrustedActor | None = None,
    reference_validator: MemoryReferenceValidator | None = None,
    reference_validation: ReferenceValidationMode | str = MODE_OFF,
) -> MemorySession:
    """Build a session for ``actor`` (raises for an unknown owner).

    The actor is an identity *claim* unless a trusted capability is supplied.
    Private owners (Natasha) therefore require ``authority``; the authenticated
    local API mints it after verifying its bearer token.
    """
    registry = MemoryStoreRegistry(data_root=data_root, actor=actor, authority=authority)
    if audit is None:
        if data_root is None:
            audit = default_audit()
        else:
            audit = LearningAudit(storage_registry=registry.storage_registry)
    return MemorySession(
        actor=actor,
        registry=registry,
        audit=audit,
        authority=authority,
        reference_validator=reference_validator,
        reference_validation=reference_validation,
    )


def default_session(
    actor: str = MAIN_MODEL_OWNER,
    *,
    data_root: str | Path | None = None,
    audit: LearningAudit | None = None,
    reference_validator: MemoryReferenceValidator | None = None,
    reference_validation: ReferenceValidationMode | str = MODE_OFF,
) -> MemorySession | None:
    """A session for a UI entry point, or ``None`` when it cannot be opened.

    A GUI or CLI must still start on a read-only data folder; the caller can then
    fall back to the controller without durable memory, exactly as before.
    """
    try:
        session = open_session(
            actor,
            data_root=data_root,
            audit=audit,
            reference_validator=reference_validator,
            reference_validation=reference_validation,
        )
        # Open the actor's own memory now, so a read-only data folder is reported
        # here (and the caller can fall back) instead of on the first turn.
        _ = session.memory
        return session
    except (LearningAccessError, OSError, sqlite3.Error):
        return None


def _parse_time(value: Any) -> datetime | None:
    """Parse an optional ISO timestamp; a malformed value is rejected.

    ``None`` and the empty string mean "no filter". Any other non-datetime value
    must be a parseable ISO timestamp. Silently returning ``None`` for a typo
    would drop the filter and broaden the query, so this raises ``ValueError``
    instead; the HTTP layer already maps that to a 422 validation response.
    """
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return as_utc(value)
    if not isinstance(value, str):
        raise ValueError("A temporal filter must be an ISO timestamp string or datetime.")
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError) as error:
        raise ValueError("A temporal filter is not a valid ISO timestamp.") from error
    return as_utc(parsed)


__all__ = [
    "LEGACY_OWNERS",
    "LEGACY_TITLES",
    "LegacyStoreAdapter",
    "MemoryConflictError",
    "MemoryReferenceValidationError",
    "MemoryReferenceValidator",
    "MemorySession",
    "MemoryStoreRegistry",
    "ReferenceValidationMode",
    "ReferenceValidationReport",
    "default_session",
    "open_session",
]
