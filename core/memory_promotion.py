"""The one controlled promotion gate for cross-owner knowledge.

Promotion is the only operation that copies knowledge between owners. It is
deliberately separate from reading: a read never promotes, and a promotion is
explicit, evidence-bearing, and authorized. Both legacy learning paths
(:class:`core.learning_coordinator.LearningCoordinator` and
:class:`core.knowledge_sharing.KnowledgeSharing`) call
:func:`authorize_promotion`, so they cannot disagree about who may be read.

The policy itself is **not** re-implemented here: :func:`authorize_promotion`
delegates to :func:`core.learning_isolation.decide`, the one owner matrix. This
module only adds the promotion-specific rules (no self-promotion, evidence
required, target is the actor's own store).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Any

from core.learning_isolation import (
    AccessDecision,
    LearningAccessError,
    assert_owner,
    decide,
    owner_for,
)
from core.memory_db import MemoryConflictError
from core.memory_record import MemoryKind, MemoryRecord
from core.memory_reference_validation import (
    MODE_OFF,
    MemoryReferenceValidator,
    ReferenceValidationMode,
    ReferenceValidationReport,
    resolve_mode,
)

CONTRACT_VERSION = "1.0"

#: Metadata every promotion target must carry. The two ``source_record_*``
#: keys are newer provenance additions and are therefore optional on an older
#: target: an old promotion is still recognised as already present rather than
#: being misreported as a conflict after an upgrade.
_REQUIRED_PROMOTION_METADATA = (
    "promoted_from",
    "source_record",
    "promotion_evidence",
    "shared_knowledge_only",
)


@dataclass(frozen=True)
class PromotedRecord:
    """One source record and the new target record it became."""

    source_record_id: str
    target_record_id: str

    def to_primitive(self) -> dict[str, str]:
        return {
            "source_record_id": self.source_record_id,
            "target_record_id": self.target_record_id,
        }


@dataclass(frozen=True)
class SkippedRecord:
    """A record the promotion did not copy, and the non-content reason."""

    record_id: str
    reason: str

    def to_primitive(self) -> dict[str, str]:
        return {"record_id": self.record_id, "reason": self.reason}


@dataclass(frozen=True)
class PromotionConflict:
    """A same-ID target record that differs from the proposed promotion.

    This is a typed, programmatic distinction that the existing v1 payload
    cannot express (its ``skipped``/``refused`` items have only a record id and
    a reason). ``to_primitive`` therefore folds conflicts into ``skipped``
    entries whose reason begins with ``conflict:``; the v1 contract itself is
    unchanged.
    """

    record_id: str
    target_record_id: str
    reason: str

    def as_skipped(self) -> SkippedRecord:
        return SkippedRecord(self.record_id, f"conflict: {self.reason}")

    def to_primitive(self) -> dict[str, str]:
        return {
            "record_id": self.record_id,
            "target_record_id": self.target_record_id,
            "reason": self.reason,
        }


@dataclass
class PromotionOutcome:
    """What one promotion did, in the approved ``MemoryPromotionResult.v1`` shape."""

    source_owner: str
    target_owner: str
    promoted: list[PromotedRecord] = field(default_factory=list)
    skipped: list[SkippedRecord] = field(default_factory=list)
    refused: list[SkippedRecord] = field(default_factory=list)
    at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    # Added after the existing fields so positional construction is unchanged.
    conflicts: list[PromotionConflict] = field(default_factory=list)
    # Additive reporting for M.15A; not part of the closed v1 payload.
    validation_reports: list[ReferenceValidationReport] = field(default_factory=list)

    @property
    def count(self) -> int:
        return len(self.promoted)

    @property
    def conflict_count(self) -> int:
        return len(self.conflicts)

    def to_primitive(self) -> dict[str, Any]:
        # ``conflicts`` is additive on the Python object but cannot be added to
        # the v1 object: the contract is closed. Each conflict is also present
        # in ``skipped`` with a ``conflict:`` reason, so an existing v1 consumer
        # still sees the outcome; a Python caller can inspect .conflicts too.
        return {
            "contract_version": CONTRACT_VERSION,
            "source_owner": self.source_owner,
            "target_owner": self.target_owner,
            "promoted": [item.to_primitive() for item in self.promoted],
            "skipped": [item.to_primitive() for item in self.skipped],
            "refused": [item.to_primitive() for item in self.refused],
            "at": self.at,
        }

    def describe(self) -> str:
        skipped = len(self.skipped) - len(self.conflicts)
        return (
            f"promotion {self.source_owner} -> {self.target_owner}: "
            f"{self.count} promoted, {skipped} skipped, "
            f"{len(self.conflicts)} conflict, {len(self.refused)} refused"
        )


def authorize_promotion(
    reader: str,
    source_owner: str,
    *,
    evidence: Iterable[str] = (),
    require_evidence: bool = True,
) -> AccessDecision:
    """Authorize a cross-owner promotion, or raise.

    Refuses before any record is read: an unknown owner, a self-promotion, a
    private source, or an actor the policy does not allow all raise
    :class:`LearningAccessError`. With ``require_evidence`` (the default for the
    unified API), a blank evidence list raises :class:`ValueError`.
    """
    reader_owner = owner_for(reader)
    source = owner_for(source_owner)
    assert_owner(reader_owner)
    assert_owner(source)
    if reader_owner == source:
        raise LearningAccessError("An owner cannot promote from its own store.")
    decision = decide(reader_owner, source)
    if not decision.allowed:
        raise LearningAccessError(decision.reason)
    if require_evidence and not any(str(item).strip() for item in evidence):
        raise ValueError("A promotion requires at least one non-empty evidence item.")
    return decision


def promote_memory_records(
    reader: str,
    source_owner: str,
    *,
    registry: Any,
    record_ids: Iterable[str] | None = None,
    evidence: Iterable[str] = (),
    verify: bool = False,
    min_confidence: float = 0.0,
    limit: int = 200,
    reference_validator: MemoryReferenceValidator | None = None,
    reference_validation: ReferenceValidationMode | str = MODE_OFF,
) -> PromotionOutcome:
    """Copy trusted ``MemoryRecord`` rows into the actor's own store.

    ``registry`` is a :class:`core.memory_management.PersonalityMemoryRegistry`.
    The source is read through :meth:`read_memory` (which applies the policy), the
    target is the actor's own memory, and every copied record keeps its entities,
    relations, and evidence ids (F-11). A working record is skipped because it is
    runtime state, not durable knowledge.
    """
    evidence_items = tuple(str(item) for item in evidence)
    authorize_promotion(
        reader, source_owner, evidence=evidence_items, require_evidence=True
    )
    reader_owner = owner_for(reader)
    source = owner_for(source_owner)
    source_memory = registry.read_memory(reader_owner, source)
    target_memory = registry.owner_memory(reader_owner, reader=reader_owner)
    wanted = {str(record_id) for record_id in (record_ids or ()) if str(record_id).strip()}
    outcome = PromotionOutcome(source_owner=source, target_owner=reader_owner)
    mode = resolve_mode(reference_validation)
    validator = (
        reference_validator or MemoryReferenceValidator()
        if mode is not ReferenceValidationMode.OFF
        else None
    )

    if wanted:
        candidates = []
        for record_id in sorted(wanted):
            record = source_memory.get(record_id)
            if record is None:
                outcome.skipped.append(SkippedRecord(record_id, "not found in the source store"))
            else:
                candidates.append(record)
    else:
        records, _ = source_memory.page(limit=limit)
        candidates = list(records)

    for record in candidates:
        if wanted and record.record_id not in wanted:
            continue
        if record.kind is MemoryKind.WORKING:
            outcome.skipped.append(
                SkippedRecord(record.record_id, "working memory is runtime state, not durable")
            )
            continue
        if not record.trusted:
            outcome.skipped.append(
                SkippedRecord(record.record_id, "not trusted (verification is not trusted)")
            )
            continue
        if record.confidence < min_confidence:
            outcome.skipped.append(
                SkippedRecord(record.record_id, "below the promotion confidence floor")
            )
            continue
        copied = _proposed_target_record(
            target_memory,
            record,
            source_owner=source,
            evidence_items=evidence_items,
            verify=verify,
        )
        existing = target_memory.get(copied.record_id)
        if existing is not None:
            _classify_existing(outcome, record, copied, existing)
            continue
        if validator is not None:
            report = validator.validate(
                copied,
                mode=mode,
                owner=reader_owner,
                record_lookup=target_memory.get,
            )
            outcome.validation_reports.append(report)
            if report.fatal:
                outcome.refused.append(
                    SkippedRecord(
                        record.record_id,
                        "reference validation failed: " + report.describe(),
                    )
                )
                continue
        try:
            # ``insert`` is the insert-only primitive: the unique record id is
            # the atomic check, so two competing promotions cannot both write.
            target_memory.database.insert(copied)
        except MemoryConflictError:
            existing = target_memory.get(copied.record_id)
            if existing is None:
                outcome.refused.append(
                    SkippedRecord(
                        record.record_id,
                        "promotion write failed without a readable target record",
                    )
                )
            else:
                _classify_existing(outcome, record, copied, existing)
            continue
        outcome.promoted.append(PromotedRecord(record.record_id, copied.record_id))
    return outcome


def _proposed_target_record(
    target_memory: Any,
    record: MemoryRecord,
    *,
    source_owner: str,
    evidence_items: tuple[str, ...],
    verify: bool,
) -> MemoryRecord:
    """Build the proposed target record without writing it."""
    copied = target_memory.capture(
        record.content,
        kind=record.kind,
        summary=record.summary,
        source="character",
        source_reference=source_owner,
        confidence=record.confidence,
        importance=record.importance,
        valid_from=record.valid_from,
        valid_until=record.valid_until,
        entities=record.entities,
        relations=record.relations,
        evidence_ids=record.evidence_ids,
        task_refs=record.task_refs,
        tags=record.tags,
        metadata={
            "promoted_from": source_owner,
            "source_record": record.record_id,
            "source_record_source": record.source,
            "source_record_reference": record.source_reference,
            "promotion_evidence": list(evidence_items),
            # Only knowledge is promoted; a private exchange is never copied.
            "shared_knowledge_only": True,
        },
        persist=False,
    )
    return replace(copied, verification="verified" if verify else "provisional")


def _classify_existing(
    outcome: PromotionOutcome,
    source_record: MemoryRecord,
    proposed: MemoryRecord,
    existing: MemoryRecord,
) -> None:
    """Record an existing target as already-present or as a conflict."""
    if _promotion_matches(existing, proposed):
        outcome.skipped.append(
            SkippedRecord(source_record.record_id, "already present (identical target record)")
        )
        return
    conflict = PromotionConflict(
        record_id=source_record.record_id,
        target_record_id=existing.record_id,
        reason=(
            "the target record already exists with different protected "
            "content or provenance"
        ),
    )
    outcome.conflicts.append(conflict)
    outcome.skipped.append(conflict.as_skipped())


def _promotion_matches(existing: MemoryRecord, proposed: MemoryRecord) -> bool:
    """Whether an existing target is semantically the proposed promotion.

    The comparison is deliberately on the **protected** fields only. It covers
    identity, content, owner, source/provenance, confidence, importance,
    verification, validity, entities/relations/evidence, tags/task refs,
    supersession, and archive state.

    ``created_at`` is excluded because a later promotion proposal necessarily
    carries a new insertion timestamp; ``access_count`` and ``last_accessed``
    are excluded because they are read-side counters that may legitimately have
    changed after the first promotion. None of those fields is ever written by
    this path.

    Metadata is compared **one way from the target**: every key the target
    already stores must be present in the proposal with the same value. A key
    only the proposal carries is a new provenance addition, not a target
    mismatch; it is not written because an existing target is never replaced.
    A target key missing from the proposal, or differing from it, is a
    provenance conflict.
    """
    if (
        existing.record_id != proposed.record_id
        or existing.kind is not proposed.kind
        or existing.content != proposed.content
        or existing.summary != proposed.summary
        or existing.owner != proposed.owner
        or existing.source != proposed.source
        or existing.source_reference != proposed.source_reference
        or existing.confidence != proposed.confidence
        or existing.importance != proposed.importance
        or existing.verification != proposed.verification
        or existing.valid_from != proposed.valid_from
        or existing.valid_until != proposed.valid_until
        or existing.entities != proposed.entities
        or existing.relations != proposed.relations
        or existing.evidence_ids != proposed.evidence_ids
        or existing.task_refs != proposed.task_refs
        or existing.tags != proposed.tags
        or existing.superseded_by != proposed.superseded_by
        or existing.supersedes != proposed.supersedes
        or existing.archived != proposed.archived
    ):
        return False
    return _metadata_compatible(existing.metadata, proposed.metadata)


def _metadata_compatible(existing: dict[str, Any], proposed: dict[str, Any]) -> bool:
    for key, value in existing.items():
        if key not in proposed or proposed[key] != value:
            return False
    # An empty or unrelated metadata map is not a promotion provenance record,
    # even when the content is the same; that is a conflict, not a no-op.
    return all(key in existing for key in _REQUIRED_PROMOTION_METADATA)


__all__ = [
    "PromotedRecord",
    "PromotionConflict",
    "PromotionOutcome",
    "SkippedRecord",
    "authorize_promotion",
    "promote_memory_records",
]
