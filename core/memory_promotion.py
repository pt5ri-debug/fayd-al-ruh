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
from core.memory_record import MemoryKind

CONTRACT_VERSION = "1.0"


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


@dataclass
class PromotionOutcome:
    """What one promotion did, in the approved ``MemoryPromotionResult.v1`` shape."""

    source_owner: str
    target_owner: str
    promoted: list[PromotedRecord] = field(default_factory=list)
    skipped: list[SkippedRecord] = field(default_factory=list)
    refused: list[SkippedRecord] = field(default_factory=list)
    at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())

    @property
    def count(self) -> int:
        return len(self.promoted)

    def to_primitive(self) -> dict[str, Any]:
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
        return (
            f"promotion {self.source_owner} -> {self.target_owner}: "
            f"{self.count} promoted, {len(self.skipped)} skipped, "
            f"{len(self.refused)} refused"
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
    existing = _promoted_source_ids(target_memory)
    outcome = PromotionOutcome(source_owner=source, target_owner=reader_owner)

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
        if record.record_id in existing:
            outcome.skipped.append(SkippedRecord(record.record_id, "already promoted"))
            continue
        copied = target_memory.capture(
            record.content,
            kind=record.kind,
            summary=record.summary,
            source="character",
            source_reference=source,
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
                "promoted_from": source,
                "source_record": record.record_id,
                "promotion_evidence": list(evidence_items),
                # Only knowledge is promoted; a private exchange is never copied.
                "shared_knowledge_only": True,
            },
            persist=False,
        )
        copied = replace(
            copied,
            verification="verified" if verify else "provisional",
        )
        target_memory.database.save(copied)
        existing.add(record.record_id)
        outcome.promoted.append(
            PromotedRecord(record.record_id, copied.record_id)
        )
    return outcome


def _promoted_source_ids(memory: Any) -> set[str]:
    """Source ids already promoted into ``memory`` (the idempotence key)."""
    promoted: set[str] = set()
    try:
        for record in memory.all_records(include_archived=True):
            metadata = record.metadata or {}
            source = metadata.get("source_record")
            if source:
                promoted.add(str(source))
    except Exception:
        return promoted
    return promoted


__all__ = [
    "PromotedRecord",
    "PromotionOutcome",
    "SkippedRecord",
    "authorize_promotion",
    "promote_memory_records",
]
