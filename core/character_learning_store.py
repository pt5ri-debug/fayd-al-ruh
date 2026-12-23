"""One character's independent learning store, and the main model's.

Every owner -- each of the seven characters and the project's own model -- has its
**own** store, resolved from :func:`core.learning_isolation.store_dir` and nowhere
else. A store is built for exactly one owner and has no method that takes another
owner's key, so a character *cannot* read or write another character's records even
if a caller asks it to: the isolation is structural rather than a policy flag the
caller could skip.

What a store holds, on disk:

* ``records.jsonl`` -- an **append-only** log of :class:`~core.learning_records.LearningRecord`
  lines. Nothing is ever rewritten: revising a record appends a new version that
  points back at the one it supersedes, so a conclusion's history -- and the reason
  it changed -- is preserved exactly as the task requires.
* ``stats.json`` -- a small, atomically-replaced count of records by status, so a
  statistics view is one read rather than a full scan.

Reading is streaming and bounded: :meth:`CharacterLearningStore.recent` reads the
file line by line and keeps only the tail, so a long-lived store is never loaded
whole into RAM. A corrupt line is skipped and counted, never crashing the reader.

Nothing here imports Tk or loads a model, so a store is cheap to build and testable
with no display.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from core.best_effort import best_effort
from core.learning_audit import (
    EVENT_LEARNED,
    EVENT_RESET,
    EVENT_STATUS,
    LearningAudit,
    default_audit,
)
from core.learning_isolation import (
    MAIN_MODEL_OWNER,
    assert_owner,
    is_main_model,
    owner_for,
)
from core.learning_records import (
    LEARNING_STATUSES,
    LearningRecord,
)
from core.owner_file_lock import (
    OwnerFileLock,
    learning_store_lock_path,
    lock_path_is_managed,
)
from core.storage_registry import _reject_symlink_components
from core.trusted_identity import TrustedActor, require_private_authority

#: The store's files.
RECORDS_FILENAME = "records.jsonl"
STATS_FILENAME = "stats.json"

#: How many records a bounded read returns by default.
DEFAULT_LIMIT = 200

#: The record-metadata fields that make an idempotency key durable without a
#: schema or contract change. The key is scoped by this store's owner: a record
#: in one owner's store can never collide with a key in another owner's store.
IDEMPOTENCY_KEY_FIELD = "idempotency_key"
IDEMPOTENCY_SCOPE_FIELD = "idempotency_scope"
MAX_IDEMPOTENCY_KEY_CHARS = 200


class LearningIdempotencyConflictError(ValueError):
    """An idempotency key was reused with a materially different payload.

    The message names the owner and the key, never a path or a record body, so a
    caller can report the conflict without exposing another owner's data.
    """

    def __init__(self, owner: str, key: str, existing_record_id: str) -> None:
        super().__init__(
            f"{owner} already used idempotency key {key!r} for record {existing_record_id!r}."
        )
        self.owner = owner
        self.idempotency_key = key
        self.existing_record_id = existing_record_id


@dataclass(frozen=True)
class LearningAppendOutcome:
    """Whether one learning-store append reached the durable JSONL file."""

    record: LearningRecord
    appended: bool
    persisted: bool
    error_type: str = ""
    reason: str = ""
    cause: BaseException | None = field(default=None, repr=False, compare=False)

    @property
    def ok(self) -> bool:
        return self.persisted

    @property
    def failed(self) -> bool:
        return not self.persisted

    def describe(self) -> str:
        if self.persisted and self.appended:
            return f"Stored learning record {self.record.record_id} for {self.record.owner}."
        if self.persisted:
            return (
                f"Learning record {self.record.record_id} was already present for "
                f"{self.record.owner}; nothing was appended."
            )
        return (
            f"Learning record {self.record.record_id} was not stored for "
            f"{self.record.owner}: {self.reason or 'the durable append failed'}"
            + (f" ({self.error_type})." if self.error_type else ".")
        )

    def to_primitive(self) -> dict[str, Any]:
        return {
            "record_id": self.record.record_id,
            "owner": self.record.owner,
            "appended": self.appended,
            "persisted": self.persisted,
            "error_type": self.error_type,
            "reason": self.reason,
        }


def learning_payload_signature(record: LearningRecord) -> tuple[Any, ...]:
    """The material identity of a learning record, for idempotency comparison.

    Lifecycle fields (the record id, timestamp, status, note, supersession link)
    are deliberately excluded: a retry is about the same logical submission, not
    about the same stored row. Metadata is excluded too, because it carries the
    idempotency key itself.
    """
    return (
        record.owner,
        record.source_type,
        record.source_reference,
        record.question,
        record.answer,
        record.knowledge,
        record.confidence,
        record.statements,
        record.evidence,
        record.source_character,
        record.source_record_id,
        record.source_date,
    )


def equivalent_learning_payload(first: LearningRecord, second: LearningRecord) -> bool:
    """Whether two records represent the same logical learning submission."""
    return learning_payload_signature(first) == learning_payload_signature(second)


def derive_idempotency_key(record: LearningRecord) -> str:
    """A stable submission identity derived from the record's material payload.

    The key is deterministic across retries and process restarts, owner-scoped by
    the store, and includes the record's provenance (source type/reference,
    source record, character, and date). Two observations with the same words but
    different provenance therefore stay distinct. Caller-supplied keys remain
    authoritative; this is only the fallback for legacy callers that pass none.
    """
    payload = json.dumps(
        list(learning_payload_signature(record)),
        ensure_ascii=False,
        separators=(",", ":"),
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return f"auto:{digest}"


def normalise_idempotency_key(key: str) -> str:
    """Validate and strip an optional idempotency key.

    A blank key means "no idempotency" and keeps the historical behaviour. A key
    that is too long or contains a control character is rejected rather than
    silently truncated, because truncation could merge two different operations.
    """
    value = str(key or "").strip()
    if not value:
        return ""
    if len(value) > MAX_IDEMPOTENCY_KEY_CHARS:
        raise ValueError(
            f"An idempotency key may be at most {MAX_IDEMPOTENCY_KEY_CHARS} characters."
        )
    if any(ord(char) < 32 for char in value):
        raise ValueError("An idempotency key may not contain control characters.")
    return value


@dataclass(frozen=True)
class LearningStats:
    """How many records a store holds, by status, with the newest timestamp."""

    owner: str
    total: int = 0
    by_status: dict[str, int] = field(default_factory=dict)
    by_source: dict[str, int] = field(default_factory=dict)
    latest: str = ""
    corrupt_lines: int = 0

    @property
    def verified(self) -> int:
        return self.by_status.get("verified", 0)

    @property
    def provisional(self) -> int:
        return self.by_status.get("provisional", 0)

    @property
    def pending(self) -> int:
        return self.by_status.get("pending", 0)

    @property
    def rejected(self) -> int:
        return self.by_status.get("rejected", 0)

    @property
    def contradicted(self) -> int:
        return self.by_status.get("contradicted", 0)

    @property
    def superseded(self) -> int:
        return self.by_status.get("superseded", 0)

    def to_primitive(self) -> dict[str, Any]:
        return {
            "owner": self.owner,
            "total": self.total,
            "by_status": dict(self.by_status),
            "by_source": dict(self.by_source),
            "latest": self.latest,
            "corrupt_lines": self.corrupt_lines,
        }

    @classmethod
    def from_primitive(cls, owner: str, data: dict[str, Any] | None) -> LearningStats:
        if not isinstance(data, dict):
            return cls(owner=owner)
        return cls(
            owner=owner,
            total=int(data.get("total") or 0),
            by_status={str(k): int(v) for k, v in (data.get("by_status") or {}).items()},
            by_source={str(k): int(v) for k, v in (data.get("by_source") or {}).items()},
            latest=str(data.get("latest") or ""),
            corrupt_lines=int(data.get("corrupt_lines") or 0),
        )

    def summary(self) -> str:
        """One honest line: how much this store holds and how settled it is."""
        return (
            f"{self.owner}: {self.total} records "
            f"({self.verified} verified, {self.provisional} provisional, "
            f"{self.pending} pending, {self.rejected} rejected, "
            f"{self.contradicted} contradicted, {self.superseded} superseded)"
        )


class CharacterLearningStore:
    """One owner's independent learning store.

    ``owner`` is a character key or :data:`core.learning_isolation.MAIN_MODEL_OWNER`.
    The directory is resolved once, from the isolation policy, and the store never
    accepts a path from a caller -- which is what makes "a character writes only to
    its own store" a property of the code rather than a promise.
    """

    def __init__(
        self,
        owner: str,
        *,
        root: Path | None = None,
        audit: LearningAudit | None = None,
        storage_registry: Any | None = None,
        reader: str | None = None,
        authority: TrustedActor | None = None,
    ) -> None:
        from core.learning_isolation import LearningAccessError, decide

        assert_owner(owner)
        require_private_authority(owner, authority, operation="opening character learning")
        # The store's identity is the *owner* name (``jarvis``), whatever vocabulary
        # the caller used (``sources`` or ``jarvis``): the directory and every record
        # written here then agree, and an isolation check never has to guess which
        # vocabulary it was handed.
        self.owner = owner_for(owner)
        self._authority = authority
        # Constructing the store is the owner's own action; a cross-owner read must
        # go through ``read_for`` (which applies the sharing policy first and
        # requires an explicit authenticated reader). Omitting the reader means
        # "the owner", never "the main model": a private store is not opened by
        # another identity merely because no reader was supplied.
        self.reader = owner_for(reader or self.owner)
        decision = decide(self.reader, self.owner)
        if not decision.allowed:
            raise LearningAccessError(decision.reason)
        if self.reader != self.owner:
            raise LearningAccessError(
                "A cross-owner CharacterLearningStore is read-only; use "
                "CharacterLearningStore.read_for(...) to receive a snapshot."
            )
        self._writable = True
        # ``root`` overrides the *base* the isolation policy resolves from, which a
        # test uses to keep everything under a temp folder. The final path is still
        # the policy's own layout, so the isolation property is preserved.
        if storage_registry is not None:
            registry = storage_registry
        else:
            from core.storage_registry import StorageRegistry

            registry = StorageRegistry(data_root=root)
        self._storage_registry = registry
        self.root = registry.learning_dir(self.owner)
        if self.root.is_symlink():
            raise OSError(f"Refusing a symlinked learning store folder: {self.root}")
        store_root = registry.data_root
        if store_root.is_symlink():
            raise OSError(f"Refusing a symlinked character learning data root: {store_root}")
        try:
            relative = self.root.relative_to(store_root)
        except ValueError as error:
            raise OSError("The learning store folder escapes the data root.") from error
        current = store_root
        for part in relative.parts:
            current = current / part
            if current.is_symlink():
                raise OSError("The learning store path contains a symlink.")
        try:
            self.root.resolve(strict=False).relative_to(store_root.resolve(strict=False))
        except ValueError as error:
            raise OSError("The learning store folder escapes the data root.") from error
        self._lock_path = lock_path_is_managed(
            learning_store_lock_path(self.root),
            root=self.root,
            storage_registry=registry,
        )
        self._audit = audit
        self._last_append_outcome: LearningAppendOutcome | None = None
        self._last_append_error: BaseException | None = None

    @classmethod
    def read_for(
        cls,
        owner: str,
        *,
        root: Path | None = None,
        audit: LearningAudit | None = None,
        storage_registry: Any | None = None,
        reader: str = "",
        authority: TrustedActor | None = None,
    ) -> ReadOnlyCharacterLearningStore | CharacterLearningStore:
        """Open ``owner``'s store as read by ``reader``.

        The owner receives the writable store. A permitted cross-owner read
        receives an immutable snapshot with no root, no record path, and no write
        method. A denied read raises before any path is resolved.
        """
        from core.learning_isolation import (
            LearningAccessError,
            decide,
            owner_for,
        )

        target = owner_for(owner)
        assert_owner(target)
        if not reader:
            raise LearningAccessError(
                "A cross-owner read requires an authenticated actor; "
                "read_for() does not infer one from the requested owner."
            )
        actor = owner_for(reader)
        decision = decide(actor, target)
        if not decision.allowed:
            raise LearningAccessError(decision.reason)
        if actor == target:
            return cls(
                target,
                root=root,
                audit=audit,
                storage_registry=storage_registry,
                reader=target,
                authority=authority,
            )
        # A cross-owner read must not create a store or refresh its stats: that
        # would be a write performed by a reader. Read the owner's files directly
        # and return an immutable snapshot.
        if storage_registry is not None:
            store_root = Path(storage_registry.learning_dir(target))
        else:
            from core.storage_registry import StorageRegistry

            store_root = Path(StorageRegistry(data_root=root).learning_dir(target))
        return _read_only_snapshot(target, store_root, storage_registry=storage_registry)

    # ------------------------------------------------------------- locations

    @property
    def records_path(self) -> Path:
        return self.root / RECORDS_FILENAME

    @property
    def stats_path(self) -> Path:
        return self.root / STATS_FILENAME

    @property
    def audit(self) -> LearningAudit:
        """The audit to log to (the caller's, or the process-wide one)."""
        return self._audit if self._audit is not None else default_audit()

    @property
    def last_append_outcome(self) -> LearningAppendOutcome | None:
        """The outcome of the most recent append, or ``None`` before any append."""
        return self._last_append_outcome

    @property
    def is_main_model(self) -> bool:
        """True when this store belongs to the project's own model."""
        return is_main_model(self.owner)

    def _require_writable(self) -> None:
        if not self._writable:
            from core.learning_isolation import LearningAccessError

            raise LearningAccessError(
                f"{self.reader} may read {self.owner}'s records but may not write them."
            )

    def _lock(self) -> OwnerFileLock:
        """The stable sidecar lock for this owner's records and stats."""
        return OwnerFileLock(self._lock_path)

    @staticmethod
    def _assert_managed_file(path: Path) -> None:
        """Refuse a store file reachable through a symlink or hard link."""
        if path.is_symlink():
            raise OSError(f"Refusing a symlinked learning store file: {path}")
        if path.is_file() and path.stat().st_nlink > 1:
            raise OSError(f"Refusing a hard-linked learning store file: {path}")

    # --------------------------------------------------------------- writing

    def _require_record_owner(self, record: LearningRecord) -> None:
        if record.owner != self.owner:
            from core.learning_isolation import LearningAccessError

            error = LearningAccessError(
                f"{self.owner} cannot write a record owned by {record.owner}."
            )
            self.audit.log_denied(self.owner, record.owner, str(error))
            raise error

    def append(self, record: LearningRecord) -> LearningRecord:
        """Append one record. The owner of the record must be this store's owner.

        A record whose ``owner`` is another character is **refused**, not
        silently rewritten: writing someone else's record into this store is
        exactly the cross-character write the task forbids, and it is logged as a
        refusal.

        The return value stays the record for compatibility. A durable failure is
        available on :attr:`last_append_outcome`; the audit and stats are only
        updated when the line really reached the file.
        """
        self._require_writable()
        self._require_record_owner(record)
        with self._lock():
            appended = self._append_line(record.to_primitive())
            outcome = self._append_outcome(record, appended=appended)
            self._last_append_outcome = outcome
            if appended:
                self.audit.log(
                    EVENT_LEARNED,
                    actor=self.owner,
                    owner=self.owner,
                    detail=record.describe(),
                    record_id=record.record_id,
                )
                self._refresh_stats()
            return record

    def append_idempotent(
        self,
        record: LearningRecord,
        *,
        idempotency_key: str = "",
        equivalent: Any | None = None,
    ) -> LearningAppendOutcome:
        """Append a record, or return the record already stored for this key.

        The key scan and the append share the owner's existing file lock, so two
        processes submitting the same key cannot both append a new record. The
        key is stored in the record's metadata, which makes the association
        survive a process restart without a schema or contract change.

        A blank key means ordinary append-only behaviour. A non-blank key with a
        different material payload raises
        :class:`LearningIdempotencyConflictError`; a matching payload returns the
        existing record with ``appended=False``.
        """
        self._require_writable()
        self._require_record_owner(record)
        key = normalise_idempotency_key(idempotency_key)
        if key and (
            str(record.metadata.get(IDEMPOTENCY_KEY_FIELD) or "") != key
            or str(record.metadata.get(IDEMPOTENCY_SCOPE_FIELD) or "") != self.owner
        ):
            from dataclasses import replace

            metadata = dict(record.metadata)
            metadata[IDEMPOTENCY_KEY_FIELD] = key
            metadata[IDEMPOTENCY_SCOPE_FIELD] = self.owner
            record = replace(record, metadata=metadata)
        comparison = equivalent or equivalent_learning_payload
        with self._lock():
            if key:
                existing = self._find_idempotent_locked(key)
                if existing is not None:
                    if comparison(existing, record):
                        outcome = LearningAppendOutcome(
                            record=existing,
                            appended=False,
                            persisted=True,
                        )
                        self._last_append_outcome = outcome
                        return outcome
                    raise LearningIdempotencyConflictError(
                        self.owner, key, existing.record_id
                    )
            appended = self._append_line(record.to_primitive())
            outcome = self._append_outcome(record, appended=appended)
            self._last_append_outcome = outcome
            if appended:
                self.audit.log(
                    EVENT_LEARNED,
                    actor=self.owner,
                    owner=self.owner,
                    detail=record.describe(),
                    record_id=record.record_id,
                )
                self._refresh_stats()
            return outcome

    def find_idempotent(self, idempotency_key: str) -> LearningRecord | None:
        """The latest record stored for ``idempotency_key`` in this owner's store."""
        key = normalise_idempotency_key(idempotency_key)
        if not key:
            return None
        with self._lock():
            return self._find_idempotent_locked(key)

    def _find_idempotent_locked(self, key: str) -> LearningRecord | None:
        found: LearningRecord | None = None
        for record in self._iter():
            if str(record.metadata.get(IDEMPOTENCY_KEY_FIELD) or "") == key:
                found = record
        return found

    def _append_outcome(
        self, record: LearningRecord, *, appended: bool
    ) -> LearningAppendOutcome:
        error = self._last_append_error
        return LearningAppendOutcome(
            record=record,
            appended=appended,
            persisted=appended,
            error_type=type(error).__name__ if error is not None else "",
            reason=(
                "the learning record could not be appended"
                if error is not None
                else ""
            ),
            cause=error,
        )

    def append_many(self, records: tuple[LearningRecord, ...]) -> int:
        """Append several records in one write. Returns how many were persisted."""
        self._require_writable()
        stored = 0
        payload: list[dict[str, Any]] = []
        for record in records:
            self._require_record_owner(record)
            payload.append(record.to_primitive())
        with self._lock():
            persisted_payload: list[dict[str, Any]] = []
            for item in payload:
                if self._append_line(item):
                    persisted_payload.append(item)
                    stored += 1
            for item in persisted_payload:
                self.audit.log(
                    EVENT_LEARNED,
                    actor=self.owner,
                    owner=self.owner,
                    detail=str(item.get("knowledge") or item.get("answer") or ""),
                    record_id=str(item.get("record_id") or ""),
                )
            if stored:
                self._refresh_stats()
            return stored

    def revise(
        self,
        record_id: str,
        status: str,
        *,
        note: str = "",
        confidence: float | None = None,
    ) -> LearningRecord | None:
        """Supersede ``record_id`` with a new version in ``status``.

        The original record is **not** edited: a new line is appended carrying the
        new status, the reason (``note``), and ``supersedes=<record_id>``, so the
        history of a conclusion survives. Returns the new record, or ``None`` when
        the id is unknown (an honest "nothing to revise" rather than a guess).
        """
        self._require_writable()
        with self._lock():
            original = self.find(record_id)
            if original is None:
                return None
            revised = original.with_status(status, note=note, confidence=confidence)
            from dataclasses import replace

            revised = replace(revised, supersedes=record_id, record_id=_new_id())
            appended = self._append_line(revised.to_primitive())
            self._last_append_outcome = self._append_outcome(revised, appended=appended)
            if appended:
                self.audit.log(
                    EVENT_STATUS,
                    actor=self.owner,
                    owner=self.owner,
                    detail=(
                        f"{record_id} -> {status} ({note})"
                        if note
                        else f"{record_id} -> {status}"
                    ),
                    record_id=revised.record_id,
                )
                self._refresh_stats()
            return revised

    def clear(self) -> None:
        """Forget everything in **this** store (the task's explicit reset).

        The caller must have already asked the user for confirmation; the store
        itself only performs the reset. The reset is logged, and the stats file is
        rewritten so a statistics view is immediately honest.
        """
        self._require_writable()
        with self._lock():
            self._assert_managed_file(self.records_path)
            with best_effort("reset a learning store"):
                if self.records_path.exists():
                    self.records_path.unlink()
            self.audit.log(EVENT_RESET, actor=self.owner, owner=self.owner, detail="store reset.")
            self._write_stats(LearningStats(owner=self.owner))

    # --------------------------------------------------------------- reading

    def recent(self, *, limit: int = DEFAULT_LIMIT) -> tuple[LearningRecord, ...]:
        """The most recent ``limit`` records, oldest first within the window.

        Streaming and bounded: the file is read line by line and only the tail is
        kept, so a long store is never held whole in memory.
        """
        if limit <= 0:
            return ()
        from collections import deque

        window: deque[LearningRecord] = deque(maxlen=limit)
        for record in self._iter():
            window.append(record)
        return tuple(window)

    def all(self) -> tuple[LearningRecord, ...]:
        """Every record, oldest first. For a small store, or an export.

        A store is bounded by the number of things a character actually learned, so
        this is safe for an export or a search; a *statistics* view uses
        :meth:`stats` instead, which is one small read.
        """
        return tuple(self._iter())

    def find(self, record_id: str) -> LearningRecord | None:
        """The most recent record with ``record_id`` (its latest revision)."""
        wanted = record_id.strip()
        if not wanted:
            return None
        found: LearningRecord | None = None
        for record in self._iter():
            if record.record_id == wanted:
                found = record
        return found

    def search(self, query: str, *, limit: int = 50) -> tuple[LearningRecord, ...]:
        """Records whose knowledge, answer, or question contains ``query``.

        A simple, honest substring search over the store's own records -- no index,
        no fuzzy matching -- so it can never return something that is not there.
        """
        needle = query.strip().casefold()
        if not needle:
            return ()
        hits: list[LearningRecord] = []
        for record in self._iter():
            haystack = " ".join(
                (record.knowledge, record.answer, record.question, record.source_reference)
            ).casefold()
            if needle in haystack:
                hits.append(record)
        return tuple(hits[-limit:])

    def trusted(self, *, limit: int = DEFAULT_LIMIT) -> tuple[LearningRecord, ...]:
        """Only the records that count as knowledge (provisional or verified)."""
        return tuple(record for record in self.recent(limit=limit) if record.trusted)

    def export(self) -> dict[str, Any]:
        """The whole store as plain data, for a backup or a transfer."""
        return {
            "owner": self.owner,
            "format": 1,
            "records": [record.to_primitive() for record in self._iter()],
        }

    def stats(self) -> LearningStats:
        """The store's statistics, read from the small stats file when present.

        When the file is missing (a store written by an older build, or one whose
        stats write failed), the counts are recomputed by streaming the records --
        the slow path is the fallback, never the default.
        """
        if (
            not self.stats_path.exists()
            and not self.stats_path.is_symlink()
            and not self.records_path.exists()
            and not self.records_path.is_symlink()
        ):
            return LearningStats(owner=self.owner)
        with self._lock():
            self._assert_managed_file(self.stats_path)
            if self.stats_path.is_file():
                with best_effort("read learning stats"):
                    data = json.loads(self.stats_path.read_text(encoding="utf-8"))
                    return LearningStats.from_primitive(self.owner, data)
            return self._compute_stats()

    # -------------------------------------------------------------- internals

    def _iter(self) -> Iterator[LearningRecord]:
        """Stream the records, skipping and counting a corrupt line."""
        if not self.records_path.exists() and not self.records_path.is_symlink():
            return
        with self._lock():
            self._assert_managed_file(self.records_path)
            if not self.records_path.is_file():
                return
            with best_effort("read a learning store"):
                with self.records_path.open("r", encoding="utf-8") as handle:
                    for line in handle:
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            data = json.loads(line)
                        except json.JSONDecodeError:
                            continue
                        if isinstance(data, dict):
                            try:
                                record = LearningRecord.from_primitive(data)
                            except (KeyError, TypeError, ValueError):
                                continue
                            if record.owner != self.owner:
                                continue
                            yield record

    def _append_line(self, payload: dict[str, Any]) -> bool:
        """Append one JSONL line, reporting whether it reached the file.

        The write is deliberately not swallowed: a caller that reports a stored
        record must know whether the durable append really happened. The return
        value keeps the historical non-raising API; the failure is available as
        the outcome's ``cause``.
        """
        self._require_writable()
        self._last_append_error = None
        line = json.dumps(payload, ensure_ascii=False, sort_keys=True)
        with self._lock():
            # A symlink/hard-link refusal is a security decision, not a transient
            # write failure: keep it outside the catch so it still raises.
            self._assert_managed_file(self.records_path)
            try:
                self.root.mkdir(parents=True, exist_ok=True)
                with self.records_path.open("a", encoding="utf-8") as handle:
                    handle.write(line + "\n")
            except Exception as error:
                self._last_append_error = error
                return False
        return True

    def _compute_stats(self) -> LearningStats:
        by_status: dict[str, int] = dict.fromkeys(LEARNING_STATUSES, 0)
        by_source: dict[str, int] = {}
        total = 0
        latest = ""
        for record in self._iter():
            total += 1
            by_status[record.learning_status] = by_status.get(record.learning_status, 0) + 1
            by_source[record.source_type] = by_source.get(record.source_type, 0) + 1
            if record.created_at > latest:
                latest = record.created_at
        return LearningStats(
            owner=self.owner,
            total=total,
            by_status={k: v for k, v in by_status.items() if v},
            by_source=by_source,
            latest=latest,
        )

    def _refresh_stats(self) -> None:
        self._write_stats(self._compute_stats())

    def _write_stats(self, stats: LearningStats) -> None:
        self._require_writable()
        with self._lock():
            self._assert_managed_file(self.stats_path)
            with best_effort(f"write {self.owner}'s learning stats"):
                from uuid import uuid4

                self.root.mkdir(parents=True, exist_ok=True)
                temporary = self.stats_path.with_name(
                    f".{self.stats_path.name}.{uuid4().hex}.tmp"
                )
                temporary.write_text(
                    json.dumps(stats.to_primitive(), ensure_ascii=False, sort_keys=True),
                    encoding="utf-8",
                )
                temporary.replace(self.stats_path)


def _read_only_snapshot(
    owner: str,
    root: Path,
    *,
    storage_registry: Any | None = None,
) -> ReadOnlyCharacterLearningStore:
    """Read an owner's files without creating or refreshing anything."""
    try:
        _reject_symlink_components(root, root=root.parent)
    except ValueError as error:
        raise OSError(f"Refusing a symlinked learning store folder: {root}") from error
    if not root.exists() or (
        not (root / RECORDS_FILENAME).exists()
        and not (root / RECORDS_FILENAME).is_symlink()
        and not (root / STATS_FILENAME).exists()
        and not (root / STATS_FILENAME).is_symlink()
    ):
        return ReadOnlyCharacterLearningStore(
            owner, stats=LearningStats(owner=owner), records=()
        )
    lock_path = learning_store_lock_path(root)
    if storage_registry is not None:
        lock_path = lock_path_is_managed(
            lock_path, root=root, storage_registry=storage_registry
        )
    with OwnerFileLock(lock_path):
        records: list[LearningRecord] = []
        records_path = root / RECORDS_FILENAME
        if records_path.is_symlink() or (
            records_path.is_file() and records_path.stat().st_nlink > 1
        ):
            raise OSError("Refusing a linked learning store records file.")
        if records_path.is_file():
            try:
                for line in records_path.read_text(encoding="utf-8").splitlines():
                    if not line.strip():
                        continue
                    try:
                        record = LearningRecord.from_primitive(json.loads(line))
                    except (ValueError, TypeError, KeyError):
                        continue
                    if record.owner == owner:
                        records.append(record)
            except OSError:
                records = []
        stats = LearningStats(owner=owner, total=len(records))
        stats_path = root / STATS_FILENAME
        if stats_path.is_symlink() or (
            stats_path.is_file() and stats_path.stat().st_nlink > 1
        ):
            raise OSError("Refusing a linked learning store stats file.")
        if stats_path.is_file():
            try:
                stored = LearningStats.from_primitive(
                    owner, json.loads(stats_path.read_text(encoding="utf-8"))
                )
                if stored.total == len(records):
                    stats = stored
            except (OSError, ValueError, TypeError):
                pass
        return ReadOnlyCharacterLearningStore(
            owner, stats=stats, records=tuple(records)
        )


class ReadOnlyCharacterLearningStore:
    """An immutable snapshot of a permitted cross-owner learning store.

    It deliberately holds no ``root``, no ``records_path``, no audit object, and no
    writable method. A caller that needs a later write must use the owner's own
    authorized store, never this facade.
    """

    def __init__(
        self,
        owner: str,
        *,
        stats: LearningStats,
        records: tuple[LearningRecord, ...],
    ) -> None:
        self.owner = owner
        self._stats = stats
        self._records = tuple(records)

    def stats(self) -> LearningStats:
        return self._stats

    def recent(self, *, limit: int = DEFAULT_LIMIT) -> tuple[LearningRecord, ...]:
        if limit <= 0:
            return ()
        return self._records[-limit:]

    def all(self) -> tuple[LearningRecord, ...]:
        return self._records

    def find(self, record_id: str) -> LearningRecord | None:
        wanted = record_id.strip()
        if not wanted:
            return None
        found: LearningRecord | None = None
        for record in self._records:
            if record.record_id == wanted:
                found = record
        return found

    def search(self, query: str, *, limit: int = 50) -> tuple[LearningRecord, ...]:
        needle = query.strip().casefold()
        if not needle or limit <= 0:
            return ()
        hits = [
            record
            for record in self._records
            if needle
            in " ".join(
                (record.knowledge, record.answer, record.question, record.source_reference)
            ).casefold()
        ]
        return tuple(hits[-limit:])

    def trusted(self, *, limit: int = DEFAULT_LIMIT) -> tuple[LearningRecord, ...]:
        return tuple(record for record in self.recent(limit=limit) if record.trusted)

    def export(self) -> dict[str, Any]:
        return {
            "owner": self.owner,
            "format": 1,
            "records": [record.to_primitive() for record in self._records],
        }


def _new_id() -> str:
    from uuid import uuid4

    return f"LR-{uuid4().hex[:12]}"


def main_model_store(
    *,
    root: Path | None = None,
    audit: LearningAudit | None = None,
    reader: str | None = MAIN_MODEL_OWNER,
    authority: TrustedActor | None = None,
) -> CharacterLearningStore:
    """The project model's own store (the one that learns from the characters)."""
    return CharacterLearningStore(
        MAIN_MODEL_OWNER, root=root, audit=audit, reader=reader, authority=authority
    )


def character_store(
    key: str,
    *,
    root: Path | None = None,
    audit: LearningAudit | None = None,
    reader: str | None = None,
    authority: TrustedActor | None = None,
) -> CharacterLearningStore:
    """One character's own store. Refuses an unknown key."""
    return CharacterLearningStore(
        key, root=root, audit=audit, reader=reader, authority=authority
    )


__all__ = [
    "DEFAULT_LIMIT",
    "IDEMPOTENCY_KEY_FIELD",
    "IDEMPOTENCY_SCOPE_FIELD",
    "MAX_IDEMPOTENCY_KEY_CHARS",
    "RECORDS_FILENAME",
    "STATS_FILENAME",
    "CharacterLearningStore",
    "LearningAppendOutcome",
    "LearningIdempotencyConflictError",
    "LearningStats",
    "ReadOnlyCharacterLearningStore",
    "character_store",
    "derive_idempotency_key",
    "equivalent_learning_payload",
    "learning_payload_signature",
    "main_model_store",
    "normalise_idempotency_key",
]
