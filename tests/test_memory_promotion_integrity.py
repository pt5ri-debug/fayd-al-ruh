"""Phase 3-M.11: promotion never overwrites an existing target record.

The tests use isolated temporary data roots and synthetic records. They exercise
the real registry, the real SQLite store, the real isolation policy, and the real
audit trail.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from typing import Any

import pytest
from core.learning_audit import LearningAudit
from core.learning_isolation import LearningAccessError
from core.memory_api import open_session
from core.memory_contracts import validate_promotion_result
from core.memory_management import MemoryManager, PersonalityMemoryRegistry
from core.memory_promotion import PromotionOutcome, promote_memory_records
from core.memory_record import MemoryKind, MemoryRecord, make_memory_id, now_utc


def _registry(root):
    return PersonalityMemoryRegistry(data_root=root)


def _memory(root, owner: str):
    return _registry(root).owner_memory(owner, reader=owner)


def _source(root, content: str, **kwargs):
    memory = _memory(root, "vision")
    record = memory.capture(
        content,
        kind=kwargs.pop("kind", MemoryKind.SEMANTIC),
        source=kwargs.pop("source", "document"),
        source_reference=kwargs.pop("source_reference", "doc:source"),
        confidence=kwargs.pop("confidence", 0.8),
        evidence_ids=kwargs.pop("evidence_ids", ("ev:source",)),
        **kwargs,
    )
    MemoryManager(memory).verify(record.record_id)
    return memory.get(record.record_id)


def _target_id(source: MemoryRecord) -> str:
    return make_memory_id(source.kind, source.content, owner="fayd_al_ruh")


def _promotion_metadata(source: MemoryRecord, evidence=("doc:1",)) -> dict:
    return {
        "promoted_from": "vision",
        "source_record": source.record_id,
        "source_record_source": source.source,
        "source_record_reference": source.source_reference,
        "promotion_evidence": list(evidence),
        "shared_knowledge_only": True,
    }


def _put_target(root, source: MemoryRecord, **overrides) -> MemoryRecord:
    """Create a target row directly, with the same id the promotion will use."""
    values: dict[str, Any] = {
        "record_id": _target_id(source),
        "kind": source.kind,
        "content": source.content,
        "summary": source.summary,
        "owner": "fayd_al_ruh",
        "source": "character",
        "source_reference": "vision",
        "confidence": source.confidence,
        "importance": source.importance,
        "verification": "provisional",
        "created_at": now_utc() - timedelta(days=2),
        "valid_from": source.valid_from,
        "valid_until": source.valid_until,
        "entities": source.entities,
        "relations": source.relations,
        "evidence_ids": source.evidence_ids,
        "task_refs": source.task_refs,
        "tags": source.tags,
        "metadata": _promotion_metadata(source),
    }
    values.update(overrides)
    record = MemoryRecord(**values)
    _memory(root, "fayd_al_ruh").database.insert(record)
    return record


def _promote(root, record_ids, *, evidence=("doc:1",), verify=False, reader="fayd_al_ruh"):
    return promote_memory_records(
        reader,
        "vision",
        registry=_registry(root),
        record_ids=record_ids,
        evidence=evidence,
        verify=verify,
    )


def _mutations(audit: LearningAudit):
    return [event for event in audit.events(limit=500) if event.kind == "memory_mutation"]


# -- insertion and provenance ---------------------------------------------


def test_promotion_into_an_empty_target_inserts_exactly_one_record(tmp_path):
    source = _source(tmp_path, "A knowledge record to promote.")
    outcome = _promote(tmp_path, [source.record_id])

    assert outcome.count == 1
    assert outcome.conflict_count == 0
    target = _memory(tmp_path, "fayd_al_ruh")
    assert target.count(include_archived=True) == 1
    copied = target.get(outcome.promoted[0].target_record_id)
    assert copied is not None


def test_inserted_target_has_the_correct_target_owner(tmp_path):
    source = _source(tmp_path, "Owner check.")
    outcome = _promote(tmp_path, [source.record_id])
    copied = _memory(tmp_path, "fayd_al_ruh").get(outcome.promoted[0].target_record_id)
    assert copied is not None
    assert copied.owner == "fayd_al_ruh"
    assert copied.record_id == _target_id(source)


def test_source_identity_and_provenance_are_preserved(tmp_path):
    source = _source(
        tmp_path,
        "Provenance survives promotion.",
        source="document",
        source_reference="report:42",
        evidence_ids=("ev:42",),
        entities=("porosity",),
        relations=(("porosity", "measures", "void_fraction"),),
    )
    outcome = _promote(tmp_path, [source.record_id], evidence=("review:7",))
    copied = _memory(tmp_path, "fayd_al_ruh").get(outcome.promoted[0].target_record_id)
    assert copied is not None
    assert copied.source == "character"
    assert copied.source_reference == "vision"
    assert copied.metadata["promoted_from"] == "vision"
    assert copied.metadata["source_record"] == source.record_id
    assert copied.metadata["source_record_source"] == "document"
    assert copied.metadata["source_record_reference"] == "report:42"
    assert copied.metadata["promotion_evidence"] == ["review:7"]
    assert copied.evidence_ids == ("ev:42",)
    assert copied.entities == ("porosity",)
    assert copied.relations == (("porosity", "measures", "void_fraction"),)


def test_a_second_identical_promotion_is_a_noop(tmp_path):
    source = _source(tmp_path, "Repeated promotion.")
    first = _promote(tmp_path, [source.record_id])
    target = _memory(tmp_path, "fayd_al_ruh")
    before = target.get(first.promoted[0].target_record_id)
    assert before is not None

    second = _promote(tmp_path, [source.record_id])
    assert second.count == 0
    assert second.conflict_count == 0
    assert any("already" in item.reason for item in second.skipped)
    assert target.get(first.promoted[0].target_record_id) == before


def test_repeated_promotion_does_not_change_the_target_record(tmp_path):
    source = _source(tmp_path, "Stable target.")
    first = _promote(tmp_path, [source.record_id])
    before = _memory(tmp_path, "fayd_al_ruh").get(first.promoted[0].target_record_id)
    assert before is not None
    for _ in range(3):
        assert _promote(tmp_path, [source.record_id]).count == 0
    assert _memory(tmp_path, "fayd_al_ruh").get(first.promoted[0].target_record_id) == before


def test_existing_target_with_same_id_and_identical_content_is_preserved(tmp_path):
    source = _source(tmp_path, "Identical target.")
    existing = _put_target(tmp_path, source)
    before = _memory(tmp_path, "fayd_al_ruh").get(existing.record_id)
    outcome = _promote(tmp_path, [source.record_id])
    assert outcome.count == 0
    assert outcome.conflict_count == 0
    assert any("already" in item.reason for item in outcome.skipped)
    assert _memory(tmp_path, "fayd_al_ruh").get(existing.record_id) == before


# -- conflicts -------------------------------------------------------------


def test_existing_target_with_same_id_but_different_content_is_not_overwritten(tmp_path):
    source = _source(tmp_path, "Source content.")
    existing = _put_target(tmp_path, source, content="Different target content.")
    before = _memory(tmp_path, "fayd_al_ruh").get(existing.record_id)
    outcome = _promote(tmp_path, [source.record_id])
    assert outcome.count == 0
    assert outcome.conflict_count == 1
    assert outcome.conflicts[0].target_record_id == existing.record_id
    assert any(item.reason.startswith("conflict:") for item in outcome.skipped)
    assert _memory(tmp_path, "fayd_al_ruh").get(existing.record_id) == before


def test_an_older_promoted_target_is_still_already_present(tmp_path):
    source = _source(tmp_path, "Older promoted target.")
    metadata = _promotion_metadata(source)
    metadata.pop("source_record_source")
    metadata.pop("source_record_reference")
    existing = _put_target(tmp_path, source, metadata=metadata)
    before = _memory(tmp_path, "fayd_al_ruh").get(existing.record_id)
    outcome = _promote(tmp_path, [source.record_id])
    assert outcome.count == 0
    assert outcome.conflict_count == 0
    assert _memory(tmp_path, "fayd_al_ruh").get(existing.record_id) == before


def test_a_provenance_mismatch_is_a_conflict(tmp_path):
    source = _source(tmp_path, "Provenance conflict.")
    metadata = _promotion_metadata(source)
    metadata["promoted_from"] = "ultron"
    existing = _put_target(tmp_path, source, metadata=metadata)
    before = _memory(tmp_path, "fayd_al_ruh").get(existing.record_id)
    outcome = _promote(tmp_path, [source.record_id])
    assert outcome.conflict_count == 1
    assert _memory(tmp_path, "fayd_al_ruh").get(existing.record_id) == before


def test_existing_target_verification_status_remains_unchanged(tmp_path):
    source = _source(tmp_path, "Verification conflict.")
    existing = _put_target(tmp_path, source, verification="verified")
    before = _memory(tmp_path, "fayd_al_ruh").get(existing.record_id)
    outcome = _promote(tmp_path, [source.record_id], verify=False)
    assert outcome.conflict_count == 1
    stored = _memory(tmp_path, "fayd_al_ruh").get(existing.record_id)
    assert stored == before
    assert stored.verification == "verified"


def test_existing_target_evidence_references_remain_unchanged(tmp_path):
    source = _source(tmp_path, "Evidence conflict.")
    existing = _put_target(tmp_path, source, evidence_ids=("ev:old",))
    before = _memory(tmp_path, "fayd_al_ruh").get(existing.record_id)
    outcome = _promote(tmp_path, [source.record_id])
    assert outcome.conflict_count == 1
    stored = _memory(tmp_path, "fayd_al_ruh").get(existing.record_id)
    assert stored == before
    assert stored.evidence_ids == ("ev:old",)


def test_existing_target_creation_and_validity_timestamps_remain_unchanged(tmp_path):
    source = _source(tmp_path, "Timestamp preservation.")
    created = now_utc() - timedelta(days=30)
    existing = _put_target(tmp_path, source, created_at=created)
    before = _memory(tmp_path, "fayd_al_ruh").get(existing.record_id)
    outcome = _promote(tmp_path, [source.record_id])
    # created_at is deliberately excluded from the comparison (a proposal has a
    # new timestamp), so this identical record is already present and untouched.
    assert outcome.conflict_count == 0
    stored = _memory(tmp_path, "fayd_al_ruh").get(existing.record_id)
    assert stored == before
    assert stored.created_at == created
    assert stored.valid_until == source.valid_until


def test_existing_target_validity_mismatch_is_a_conflict_and_is_preserved(tmp_path):
    source = _source(tmp_path, "Validity conflict.")
    existing = _put_target(
        tmp_path,
        source,
        valid_until=now_utc() + timedelta(days=30),
    )
    before = _memory(tmp_path, "fayd_al_ruh").get(existing.record_id)
    outcome = _promote(tmp_path, [source.record_id])
    assert outcome.conflict_count == 1
    assert _memory(tmp_path, "fayd_al_ruh").get(existing.record_id) == before
    assert _memory(tmp_path, "fayd_al_ruh").get(existing.record_id).valid_until == existing.valid_until


def test_existing_target_metadata_and_supersession_remain_unchanged(tmp_path):
    source = _source(tmp_path, "Supersession conflict.")
    metadata = _promotion_metadata(source)
    metadata["origin"] = "target-owned"
    existing = _put_target(
        tmp_path,
        source,
        supersedes="mem:semantic:previous",
        metadata=metadata,
    )
    before = _memory(tmp_path, "fayd_al_ruh").get(existing.record_id)
    outcome = _promote(tmp_path, [source.record_id])
    assert outcome.conflict_count == 1
    stored = _memory(tmp_path, "fayd_al_ruh").get(existing.record_id)
    assert stored == before
    assert stored.supersedes == "mem:semantic:previous"
    assert stored.metadata["origin"] == "target-owned"


def test_a_conflicting_promotion_does_not_mutate_the_source_record(tmp_path):
    source = _source(tmp_path, "Source must survive.")
    _put_target(tmp_path, source, content="A different target.")
    before = _memory(tmp_path, "vision").get(source.record_id)
    outcome = _promote(tmp_path, [source.record_id])
    assert outcome.conflict_count == 1
    assert _memory(tmp_path, "vision").get(source.record_id) == before


# -- batches ---------------------------------------------------------------


def test_mixed_batch_reports_new_and_already_present_records(tmp_path):
    first = _source(tmp_path, "Already promoted.")
    second = _source(tmp_path, "New in this batch.")
    _promote(tmp_path, [first.record_id])
    before = _memory(tmp_path, "fayd_al_ruh").get(_target_id(first))
    outcome = _promote(tmp_path, [first.record_id, second.record_id])
    assert outcome.count == 1
    assert outcome.conflict_count == 0
    assert any(item.record_id == first.record_id for item in outcome.skipped)
    assert _memory(tmp_path, "fayd_al_ruh").get(_target_id(first)) == before
    assert _memory(tmp_path, "fayd_al_ruh").get(_target_id(second)) is not None


def test_a_batch_with_a_conflict_does_not_overwrite_any_target(tmp_path):
    conflict = _source(tmp_path, "Batch conflict source.")
    fresh = _source(tmp_path, "Batch fresh source.")
    existing = _put_target(tmp_path, conflict, content="Protected target.")
    before = _memory(tmp_path, "fayd_al_ruh").get(existing.record_id)
    outcome = _promote(tmp_path, [conflict.record_id, fresh.record_id])
    assert outcome.conflict_count == 1
    assert outcome.count == 1
    assert _memory(tmp_path, "fayd_al_ruh").get(existing.record_id) == before
    assert _memory(tmp_path, "fayd_al_ruh").get(_target_id(fresh)) is not None


# -- concurrency -----------------------------------------------------------


def test_concurrent_identical_promotions_insert_at_most_once(tmp_path):
    source = _source(tmp_path, "Concurrent identical source.")
    # Opening the target store is an ordinary session-start step; do it before
    # racing promotions so this test measures the promotion write, not SQLite
    # schema initialisation on an empty file.
    _memory(tmp_path, "fayd_al_ruh").count()
    barrier = Barrier(2)

    def run():
        barrier.wait()
        return _promote(tmp_path, [source.record_id])

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(lambda _: run(), range(2)))

    assert sum(outcome.count for outcome in outcomes) == 1
    assert _memory(tmp_path, "fayd_al_ruh").count(include_archived=True) == 1
    assert all(outcome.conflict_count == 0 for outcome in outcomes)


def test_concurrent_conflicting_promotions_do_not_overwrite_the_winner(tmp_path):
    source = _source(tmp_path, "Concurrent conflict source.")
    existing = _put_target(tmp_path, source, content="The winner stays.")
    before = _memory(tmp_path, "fayd_al_ruh").get(existing.record_id)
    barrier = Barrier(2)

    def run():
        barrier.wait()
        return _promote(tmp_path, [source.record_id])

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(lambda _: run(), range(2)))

    assert all(outcome.conflict_count == 1 for outcome in outcomes)
    assert _memory(tmp_path, "fayd_al_ruh").get(existing.record_id) == before


# -- audit and compatibility ----------------------------------------------


def test_audit_reports_a_real_insertion_as_a_mutation(tmp_path):
    audit = LearningAudit(tmp_path / "audit")
    vision = open_session("vision", data_root=tmp_path, audit=audit)
    record = vision.remember(
        "Audit insertion.",
        kind=MemoryKind.SEMANTIC,
        source="document",
        evidence_ids=("ev:audit",),
    )
    vision.verify(record.record_id)
    main = open_session("fayd_al_ruh", data_root=tmp_path, audit=audit)
    before = len(_mutations(audit))
    main.promote(
        {
            "source_owner": "vision",
            "record_ids": [record.record_id],
            "evidence": ["doc:audit"],
        }
    )
    assert len(_mutations(audit)) == before + 1


def test_audit_does_not_report_an_already_present_noop_as_a_mutation(tmp_path):
    audit = LearningAudit(tmp_path / "audit")
    vision = open_session("vision", data_root=tmp_path, audit=audit)
    record = vision.remember("Audit repeat.", kind=MemoryKind.SEMANTIC)
    vision.verify(record.record_id)
    main = open_session("fayd_al_ruh", data_root=tmp_path, audit=audit)
    request = {
        "source_owner": "vision",
        "record_ids": [record.record_id],
        "evidence": ["doc:audit"],
    }
    main.promote(request)
    before = len(_mutations(audit))
    main.promote(request)
    assert len(_mutations(audit)) == before


def test_audit_does_not_report_a_conflict_as_a_successful_mutation(tmp_path):
    audit = LearningAudit(tmp_path / "audit")
    source = _source(tmp_path, "Audit conflict source.")
    _put_target(tmp_path, source, content="Protected audit target.")
    main = open_session("fayd_al_ruh", data_root=tmp_path, audit=audit)
    before = len(_mutations(audit))
    outcome = main.promote(
        {
            "source_owner": "vision",
            "record_ids": [source.record_id],
            "evidence": ["doc:audit"],
        }
    )
    assert outcome.conflict_count == 1
    assert len(_mutations(audit)) == before


def test_character_reader_cannot_promote_from_another_character(tmp_path):
    source = _source(tmp_path, "Isolation source.")
    with pytest.raises(LearningAccessError):
        _promote(tmp_path, [source.record_id], reader="jarvis")


def test_promotion_result_still_validates_against_the_v1_contract(tmp_path):
    source = _source(tmp_path, "Contract shape.")
    first = _promote(tmp_path, [source.record_id])
    second = _promote(tmp_path, [source.record_id])
    conflict_source = _source(tmp_path, "Contract conflict.")
    _put_target(tmp_path, conflict_source, content="Different.")
    conflict = _promote(tmp_path, [conflict_source.record_id])
    assert conflict.conflict_count == 1
    for outcome in (first, second, conflict):
        assert isinstance(outcome, PromotionOutcome)
        validate_promotion_result(outcome.to_primitive())
