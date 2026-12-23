"""Optional, owner-scoped idempotency for LearningPipeline submissions."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from core.character_learning_store import (
    IDEMPOTENCY_KEY_FIELD,
    IDEMPOTENCY_SCOPE_FIELD,
    CharacterLearningStore,
)
from core.learning_pipeline import LearningPipeline
from core.learning_records import STATUS_PROVISIONAL


def _store(owner: str, root: Path) -> CharacterLearningStore:
    return CharacterLearningStore(owner, root=root)


def _pipeline(owner: str, root: Path) -> LearningPipeline:
    return LearningPipeline(owner, store=_store(owner, root))


def _submit(
    pipeline: LearningPipeline,
    *,
    statement: str = "Porosity is the void fraction of a rock.",
    key: str = "submission-1",
    verify: bool = False,
):
    return pipeline.learn_from_user(
        question="what is porosity?",
        statement=statement,
        idempotency_key=key,
        verify=verify,
    )


def test_same_key_and_equivalent_payload_returns_the_same_record(tmp_path: Path) -> None:
    pipeline = _pipeline("jarvis", tmp_path)
    first = _submit(pipeline)
    second = _submit(pipeline)
    assert first.record is not None
    assert second.record is not None
    assert second.idempotent is True
    assert second.newly_stored is False
    assert second.record.record_id == first.record.record_id
    assert len(_store("jarvis", tmp_path).all()) == 1


def test_same_key_with_different_payload_is_a_conflict(tmp_path: Path) -> None:
    pipeline = _pipeline("jarvis", tmp_path)
    first = _submit(pipeline)
    conflict = _submit(pipeline, statement="Permeability is the ability to flow.")
    assert first.record is not None
    assert conflict.conflict is True
    assert conflict.count == 0
    assert conflict.existing_record_id == first.record.record_id
    assert len(_store("jarvis", tmp_path).all()) == 1


def test_different_keys_create_distinct_submissions(tmp_path: Path) -> None:
    pipeline = _pipeline("jarvis", tmp_path)
    first = _submit(pipeline, key="one")
    second = _submit(pipeline, key="two")
    assert first.record is not None and second.record is not None
    assert first.record.record_id != second.record.record_id
    assert len(_store("jarvis", tmp_path).all()) == 2


def test_missing_key_derives_a_stable_identity(tmp_path: Path) -> None:
    pipeline = _pipeline("jarvis", tmp_path)
    first = _submit(pipeline, key="")
    second = _submit(pipeline, key="")
    assert first.record is not None and second.record is not None
    assert first.record.record_id == second.record.record_id
    assert first.idempotency_key_source == "derived"
    assert second.idempotent is True
    assert second.newly_stored is False
    assert len(_store("jarvis", tmp_path).all()) == 1


def test_blank_key_uses_the_same_derived_identity_as_missing_key(tmp_path: Path) -> None:
    pipeline = _pipeline("jarvis", tmp_path)
    first = _submit(pipeline, key="   ")
    second = _submit(pipeline, key="")
    assert first.record is not None and second.record is not None
    assert first.record.record_id == second.record.record_id
    assert first.idempotency_key_source == "derived"
    assert len(_store("jarvis", tmp_path).all()) == 1


def test_same_content_from_different_sources_stays_distinct(tmp_path: Path) -> None:
    pipeline = _pipeline("jarvis", tmp_path)
    first = pipeline.learn(
        source_type="user",
        question="what is porosity?",
        answer="Porosity is the void fraction of a rock.",
        source_reference="observation:one",
    )
    second = pipeline.learn(
        source_type="user",
        question="what is porosity?",
        answer="Porosity is the void fraction of a rock.",
        source_reference="observation:two",
    )
    assert first.record is not None and second.record is not None
    assert first.record.record_id != second.record.record_id
    assert first.idempotency_key != second.idempotency_key
    assert len(_store("jarvis", tmp_path).all()) == 2


def test_owner_scoping_prevents_cross_owner_collisions(tmp_path: Path) -> None:
    jarvis = _pipeline("jarvis", tmp_path)
    vision = _pipeline("vision", tmp_path)
    first = _submit(jarvis, key="same-key")
    second = _submit(vision, key="same-key")
    assert first.record is not None and second.record is not None
    assert first.record.record_id != second.record.record_id
    assert len(_store("jarvis", tmp_path).all()) == 1
    assert len(_store("vision", tmp_path).all()) == 1
    assert first.record.metadata[IDEMPOTENCY_KEY_FIELD] == "same-key"
    assert first.record.metadata[IDEMPOTENCY_SCOPE_FIELD] == "jarvis"
    assert second.record.metadata[IDEMPOTENCY_KEY_FIELD] == "same-key"
    assert second.record.metadata[IDEMPOTENCY_SCOPE_FIELD] == "vision"


def test_repeated_submission_does_not_duplicate_append_only_history(tmp_path: Path) -> None:
    pipeline = _pipeline("jarvis", tmp_path)
    _submit(pipeline)
    _submit(pipeline)
    _submit(pipeline)
    lines = _store("jarvis", tmp_path).records_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1


def test_idempotency_survives_a_new_process_store_instance(tmp_path: Path) -> None:
    first = _submit(_pipeline("jarvis", tmp_path))
    assert first.record is not None

    reopened = _pipeline("jarvis", tmp_path)
    repeated = _submit(reopened)
    assert repeated.idempotent is True
    assert repeated.record is not None
    assert repeated.record.record_id == first.record.record_id
    assert len(_store("jarvis", tmp_path).all()) == 1


def test_derived_idempotency_survives_a_new_process_store_instance(tmp_path: Path) -> None:
    first = _submit(_pipeline("jarvis", tmp_path), key="")
    assert first.record is not None

    repeated = _submit(_pipeline("jarvis", tmp_path), key="")
    assert repeated.idempotent is True
    assert repeated.record is not None
    assert repeated.record.record_id == first.record.record_id
    assert len(_store("jarvis", tmp_path).all()) == 1


def test_idempotency_does_not_auto_verify_a_repeated_submission(tmp_path: Path) -> None:
    pipeline = _pipeline("jarvis", tmp_path)
    first = _submit(pipeline, verify=False)
    assert first.record is not None
    assert first.record.learning_status == STATUS_PROVISIONAL

    repeated = _submit(pipeline, verify=True)
    assert repeated.idempotent is True
    assert repeated.record is not None
    assert repeated.record.learning_status == STATUS_PROVISIONAL
    assert repeated.record.verification != "verified"
    assert len(_store("jarvis", tmp_path).all()) == 1


def test_concurrent_duplicate_submissions_store_one_record(tmp_path: Path) -> None:
    def submit(_: int):
        return _submit(_pipeline("jarvis", tmp_path), key="concurrent-key")

    with ThreadPoolExecutor(max_workers=8) as pool:
        outcomes = list(pool.map(submit, range(8)))

    records = _store("jarvis", tmp_path).all()
    assert len(records) == 1
    assert all(outcome.record is not None for outcome in outcomes)
    assert {outcome.record.record_id for outcome in outcomes} == {records[0].record_id}


def test_persistence_failure_is_reported_and_a_retry_stores_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pipeline = _pipeline("jarvis", tmp_path)
    store = pipeline.store
    original = store._append_line
    failed_once = {"done": False}

    def fail_once(payload):
        if not failed_once["done"]:
            failed_once["done"] = True
            return False
        return original(payload)

    monkeypatch.setattr(store, "_append_line", fail_once)
    first = _submit(pipeline)
    assert first.persistence_failed is True
    assert first.count == 0
    assert _store("jarvis", tmp_path).all() == ()

    retry = _submit(pipeline)
    assert retry.persistence_failed is False
    assert retry.record is not None
    assert len(_store("jarvis", tmp_path).all()) == 1


def test_conflict_does_not_append_or_audit_a_new_record(tmp_path: Path) -> None:
    pipeline = _pipeline("jarvis", tmp_path)
    _submit(pipeline, key="conflict-key")
    before = _store("jarvis", tmp_path).records_path.read_text(encoding="utf-8")
    conflict = _submit(pipeline, statement="A different statement entirely.", key="conflict-key")
    after = _store("jarvis", tmp_path).records_path.read_text(encoding="utf-8")
    assert conflict.conflict is True
    assert before == after


def test_invalid_idempotency_keys_are_rejected(tmp_path: Path) -> None:
    pipeline = _pipeline("jarvis", tmp_path)
    with pytest.raises(ValueError):
        _submit(pipeline, key="x" * 201)
    with pytest.raises(ValueError):
        _submit(pipeline, key="bad\nkey")


def test_store_append_outcome_reports_durable_success(tmp_path: Path) -> None:
    store = _store("jarvis", tmp_path)
    outcome = store.append_idempotent(
        _record("jarvis", "store-outcome"),
        idempotency_key="store-key",
    )
    assert outcome.persisted is True
    assert outcome.appended is True
    assert store.last_append_outcome is outcome
    found = store.find_idempotent("store-key")
    assert found is not None
    assert found.record_id == outcome.record.record_id
    assert found.metadata[IDEMPOTENCY_KEY_FIELD] == "store-key"
    assert found.metadata[IDEMPOTENCY_SCOPE_FIELD] == "jarvis"


def test_store_append_failure_is_not_misreported_as_success(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = _store("jarvis", tmp_path)

    def fail(payload):
        return False

    monkeypatch.setattr(store, "_append_line", fail)
    outcome = store.append_idempotent(_record("jarvis", "store-failure"))
    assert outcome.persisted is False
    assert outcome.failed is True
    assert store.last_append_outcome is outcome


def _record(owner: str, record_id: str):
    from core.learning_records import LearningRecord

    return LearningRecord(
        record_id=record_id,
        owner=owner,
        source_type="user",
        source_reference="test",
        question="q",
        answer="a",
        knowledge="a",
        learning_status=STATUS_PROVISIONAL,
    )
