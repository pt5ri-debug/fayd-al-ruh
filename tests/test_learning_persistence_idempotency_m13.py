"""Phase 3-M.13: durable character-learning writes and stable submissions.

These tests pin the two behaviours the phase exists for:

* a durable ``CharacterLearning`` mutation either reaches disk or is rolled
  back; a failed write is never published as a successful in-memory change;
* a ``LearningPipeline`` submission has a stable owner-scoped identity even when
  a legacy caller supplies no idempotency key, while different source
  observations stay distinct.

They also pin the audit boundary: exactly one learned event for a real new
record, and no successful mutation event for a retry, conflict, or failed write.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from core.character_learning import (
    PERSISTENCE_FAILED,
    PERSISTENCE_IN_MEMORY,
    CharacterLearning,
    CharacterLearningPersistenceError,
)
from core.character_learning_store import CharacterLearningStore
from core.learning_audit import EVENT_DENIED, EVENT_LEARNED, LearningAudit
from core.learning_pipeline import LearningPipeline
from core.learning_records import SOURCE_USER, STATUS_PROVISIONAL, LearningRecord
from storage.json_store import JsonStore


def _learning(tmp_path: Path) -> CharacterLearning:
    return CharacterLearning("jarvis", root=tmp_path)


def _fail_save(*args, **kwargs):
    raise OSError("simulated disk failure")


def _pipeline(tmp_path: Path, *, audit: LearningAudit | None = None) -> LearningPipeline:
    store = CharacterLearningStore("jarvis", root=tmp_path, audit=audit)
    return LearningPipeline("jarvis", store=store, audit=audit)


def _submit(
    pipeline: LearningPipeline,
    *,
    statement: str = "Porosity is the void fraction of a rock.",
    key: str = "",
    source_reference: str = "the user",
):
    return pipeline.learn(
        source_type=SOURCE_USER,
        question="what is porosity?",
        answer=statement,
        source_reference=source_reference,
        idempotency_key=key,
    )


# --------------------------------------------------------- CharacterLearning


def test_durable_add_fact_is_persisted_before_success_is_returned(tmp_path: Path) -> None:
    learning = _learning(tmp_path)
    assert learning.add_fact("porosity is the void fraction") is True
    assert learning.last_outcome is not None
    assert learning.last_outcome.persisted is True
    assert _learning(tmp_path).facts() == ("porosity is the void fraction",)


def test_failed_add_fact_raises_and_does_not_publish_the_candidate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    learning = _learning(tmp_path)
    assert learning.add_fact("first fact")
    before = learning.facts()

    monkeypatch.setattr(JsonStore, "save", _fail_save)
    with pytest.raises(CharacterLearningPersistenceError):
        learning.add_fact("second fact")

    assert learning.facts() == before
    assert _learning(tmp_path).facts() == before
    assert learning.last_outcome is not None
    assert learning.last_outcome.status == PERSISTENCE_FAILED
    assert learning.last_outcome.failed is True


def test_failed_remember_raises_and_does_not_publish_the_exchange(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    learning = _learning(tmp_path)
    monkeypatch.setattr(JsonStore, "save", _fail_save)
    with pytest.raises(CharacterLearningPersistenceError):
        learning.remember("q", "a")
    assert learning.exchanges() == ()


def test_explicit_best_effort_is_the_only_pending_in_memory_mode(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    learning = _learning(tmp_path)
    monkeypatch.setattr(JsonStore, "save", _fail_save)
    assert learning.add_fact("pending fact", best_effort=True) is True
    assert learning.facts() == ("pending fact",)
    assert learning.last_outcome is not None and learning.last_outcome.failed
    assert _learning(tmp_path).facts() == ()


def test_non_raising_mode_rolls_back_a_failed_remember(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    learning = _learning(tmp_path)
    monkeypatch.setattr(JsonStore, "save", _fail_save)
    exchange = learning.remember("q", "a", strict=False)
    assert exchange.question == "q"
    assert learning.exchanges() == ()
    assert learning.last_outcome is not None and learning.last_outcome.failed


def test_in_memory_record_stays_explicitly_in_memory() -> None:
    learning = CharacterLearning("jarvis", in_memory=True)
    assert learning.add_fact("runtime fact") is True
    assert learning.last_outcome is not None
    assert learning.last_outcome.status == PERSISTENCE_IN_MEMORY
    assert learning.facts() == ("runtime fact",)


def test_concurrent_updates_keep_one_consistent_file(tmp_path: Path) -> None:
    def add(index: int) -> bool:
        return _learning(tmp_path).add_fact(f"fact {index}")

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(add, range(6)))

    assert all(results)
    assert set(_learning(tmp_path).facts()) == {f"fact {i}" for i in range(6)}


# ------------------------------------------------------------ LearningPipeline


def test_missing_key_creates_one_record_for_a_retry(tmp_path: Path) -> None:
    pipeline = _pipeline(tmp_path)
    first = _submit(pipeline)
    second = _submit(pipeline)

    assert first.record is not None and second.record is not None
    assert first.record.record_id == second.record.record_id
    assert first.idempotency_key_source == "derived"
    assert second.idempotent is True
    assert len(pipeline.store.all()) == 1


def test_caller_key_remains_authoritative_and_reports_conflicts(tmp_path: Path) -> None:
    pipeline = _pipeline(tmp_path)
    first = _submit(pipeline, key="caller-key")
    conflict = _submit(pipeline, key="caller-key", statement="A different statement.")

    assert first.record is not None
    assert first.idempotency_key_source == "caller"
    assert conflict.conflict is True
    assert conflict.existing_record_id == first.record.record_id
    assert len(pipeline.store.all()) == 1


def test_same_content_from_two_sources_is_not_collapsed(tmp_path: Path) -> None:
    pipeline = _pipeline(tmp_path)
    first = _submit(pipeline, source_reference="source:one")
    second = _submit(pipeline, source_reference="source:two")

    assert first.record is not None and second.record is not None
    assert first.record.record_id != second.record.record_id
    assert first.idempotency_key != second.idempotency_key
    assert len(pipeline.store.all()) == 2


def test_concurrent_derived_submissions_store_one_record(tmp_path: Path) -> None:
    def submit(_: int):
        return _submit(_pipeline(tmp_path))

    with ThreadPoolExecutor(max_workers=8) as pool:
        outcomes = list(pool.map(submit, range(8)))

    records = _pipeline(tmp_path).store.all()
    assert len(records) == 1
    assert all(outcome.record is not None for outcome in outcomes)
    assert {outcome.record.record_id for outcome in outcomes} == {records[0].record_id}


def test_failed_append_can_be_retried_without_a_duplicate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pipeline = _pipeline(tmp_path)
    original = pipeline.store._append_line
    failed = {"done": False}

    def fail_once(payload):
        if not failed["done"]:
            failed["done"] = True
            return False
        return original(payload)

    monkeypatch.setattr(pipeline.store, "_append_line", fail_once)
    first = _submit(pipeline)
    assert first.persistence_failed is True
    assert pipeline.store.all() == ()

    retry = _submit(pipeline)
    assert retry.persistence_failed is False
    assert retry.record is not None
    assert len(pipeline.store.all()) == 1


# -------------------------------------------------------------------- audit


def test_new_durable_submission_is_audited_exactly_once(tmp_path: Path) -> None:
    audit = LearningAudit(root=tmp_path / "audit")
    pipeline = _pipeline(tmp_path / "store", audit=audit)
    outcome = _submit(pipeline)
    assert outcome.record is not None

    events = audit.events()
    assert len(events) == 1
    assert events[0].kind == EVENT_LEARNED
    assert events[0].record_id == outcome.record.record_id


def test_idempotent_retry_does_not_add_a_second_audit_event(tmp_path: Path) -> None:
    audit = LearningAudit(root=tmp_path / "audit")
    pipeline = _pipeline(tmp_path / "store", audit=audit)
    _submit(pipeline)
    _submit(pipeline)
    assert len(audit.events()) == 1


def test_failed_append_does_not_emit_a_learned_event(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    audit = LearningAudit(root=tmp_path / "audit")
    pipeline = _pipeline(tmp_path / "store", audit=audit)
    monkeypatch.setattr(pipeline.store, "_append_line", lambda payload: False)
    outcome = _submit(pipeline)
    assert outcome.persistence_failed is True
    assert audit.events() == ()


def test_conflict_does_not_emit_a_learned_event(tmp_path: Path) -> None:
    audit = LearningAudit(root=tmp_path / "audit")
    pipeline = _pipeline(tmp_path / "store", audit=audit)
    _submit(pipeline, key="conflict")
    _submit(pipeline, key="conflict", statement="A different statement.")
    assert len(audit.events()) == 1


def test_cross_owner_write_is_denied_and_audited_without_a_learned_event(tmp_path: Path) -> None:
    audit = LearningAudit(root=tmp_path / "audit")
    store = CharacterLearningStore("jarvis", root=tmp_path / "store", audit=audit)
    foreign = LearningRecord(
        record_id="LR-foreign",
        owner="vision",
        source_type=SOURCE_USER,
        source_reference="the user",
        question="q",
        answer="a",
        knowledge="a",
        learning_status=STATUS_PROVISIONAL,
    )
    from core.learning_isolation import LearningAccessError

    with pytest.raises(LearningAccessError):
        store.append(foreign)
    events = audit.events()
    assert [event.kind for event in events] == [EVENT_DENIED]
    assert all(event.kind != EVENT_LEARNED for event in events)


def test_owner_scoping_keeps_derived_identities_independent(tmp_path: Path) -> None:
    jarvis = _pipeline(tmp_path / "jarvis")
    vision = LearningPipeline(
        "vision",
        store=CharacterLearningStore("vision", root=tmp_path / "vision"),
    )
    first = _submit(jarvis)
    second = _submit(vision)
    assert first.record is not None and second.record is not None
    assert first.record.owner == "jarvis"
    assert second.record.owner == "vision"
    assert len(jarvis.store.all()) == 1
    assert len(vision.store.all()) == 1
