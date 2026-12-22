"""Regression tests for memory write integrity, idempotency, and promotion.

These tests pin the Phase 3-M.08 rules:

* ordinary capture is insert-only, while an explicit update is opt-in;
* a materially different duplicate is a conflict, not a silent replacement;
* the database has separate insert, update, and compatibility-upsert paths;
* working memory follows the same duplicate rule as durable memory;
* promotion preserves source lifecycle/provenance and never overwrites an
  existing episodic destination;
* promotion reports and audit events describe only real persistent changes.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

import pytest
from core.learning_audit import LearningAudit
from core.long_term_memory import LongTermMemory
from core.memory_api import MemoryConflictError, open_session
from core.memory_db import MemoryConflictError as DatabaseConflictError
from core.memory_record import (
    VERIFICATION_VERIFIED,
    MemoryKind,
    MemoryRecord,
    make_memory_id,
    now_utc,
)


def _memory(tmp_path, owner: str = "jarvis") -> LongTermMemory:
    return LongTermMemory(owner, tmp_path / f"{owner}.sqlite3")


def _session(tmp_path, actor: str = "jarvis"):
    return open_session(actor, data_root=tmp_path, audit=LearningAudit(tmp_path / "audit"))


def _mutations(audit: LearningAudit) -> list:
    return [event for event in audit.events(limit=200) if event.kind == "memory_mutation"]


# -- governed capture: F-01 and F-04 --------------------------------------


def test_durable_duplicate_with_equivalent_data_is_idempotent(tmp_path) -> None:
    session = _session(tmp_path)
    first = session.remember(
        "Porosity is the void fraction of a rock.",
        kind=MemoryKind.SEMANTIC,
        summary="porosity",
        source="document",
        source_reference="doc:1",
        confidence=0.8,
        record_id="stable-semantic",
    )
    second = session.remember(
        "Porosity is the void fraction of a rock.",
        kind=MemoryKind.SEMANTIC,
        summary="porosity",
        source="document",
        source_reference="doc:1",
        confidence=0.8,
        record_id="stable-semantic",
    )
    assert second.record_id == first.record_id
    assert second.content == first.content
    assert session.count() == 1


def test_durable_duplicate_with_different_data_conflicts_without_overwriting(tmp_path) -> None:
    session = _session(tmp_path)
    first = session.remember(
        "First value.", kind=MemoryKind.SEMANTIC, record_id="stable-conflict"
    )
    with pytest.raises(MemoryConflictError):
        session.remember(
            "Second value.", kind=MemoryKind.SEMANTIC, record_id="stable-conflict"
        )
    stored = session.get("stable-conflict")
    assert stored is not None
    assert stored.record_id == first.record_id
    assert stored.content == "First value."


def test_explicit_update_replaces_a_stable_record(tmp_path) -> None:
    session = _session(tmp_path)
    first = session.remember(
        "First value.", kind=MemoryKind.SEMANTIC, record_id="stable-update"
    )
    second = session.remember(
        "Second value.",
        kind=MemoryKind.SEMANTIC,
        record_id="stable-update",
        update_existing=True,
    )
    assert second.record_id == first.record_id
    stored = session.get("stable-update")
    assert stored is not None and stored.content == "Second value."


def test_explicit_update_preserves_source_lifecycle(tmp_path) -> None:
    created = now_utc() - timedelta(days=1)
    valid_until = now_utc() + timedelta(days=3)
    session = _session(tmp_path)
    first = session.remember(
        "First lifecycle value.",
        kind=MemoryKind.SEMANTIC,
        record_id="stable-lifecycle",
        created_at=created,
        valid_until=valid_until,
    )
    updated = session.remember(
        "Updated lifecycle value.",
        kind=MemoryKind.SEMANTIC,
        record_id="stable-lifecycle",
        update_existing=True,
    )
    assert updated.record_id == first.record_id
    stored = session.get("stable-lifecycle")
    assert stored is not None
    assert stored.content == "Updated lifecycle value."
    assert stored.created_at == first.created_at
    assert stored.valid_until == valid_until


def test_working_duplicate_with_equivalent_data_is_idempotent(tmp_path) -> None:
    session = _session(tmp_path)
    first = session.remember(
        "A runtime note.", kind=MemoryKind.WORKING, record_id="working-stable"
    )
    second = session.remember(
        "A runtime note.", kind=MemoryKind.WORKING, record_id="working-stable"
    )
    assert second.record_id == first.record_id
    assert session.memory.working.peek("working-stable") is not None


def test_working_duplicate_with_different_data_conflicts_without_replacing(tmp_path) -> None:
    session = _session(tmp_path)
    first = session.remember(
        "First working value.", kind=MemoryKind.WORKING, record_id="working-conflict"
    )
    with pytest.raises(MemoryConflictError):
        session.remember(
            "Second working value.", kind=MemoryKind.WORKING, record_id="working-conflict"
        )
    stored = session.memory.working.peek("working-conflict")
    assert stored is not None
    assert stored.record_id == first.record_id
    assert stored.content == "First working value."


def test_explicit_working_update_replaces_the_item(tmp_path) -> None:
    session = _session(tmp_path)
    first = session.remember(
        "First working value.", kind=MemoryKind.WORKING, record_id="working-update"
    )
    second = session.remember(
        "Second working value.",
        kind=MemoryKind.WORKING,
        record_id="working-update",
        update_existing=True,
    )
    assert second.record_id == first.record_id
    stored = session.memory.working.peek("working-update")
    assert stored is not None and stored.content == "Second working value."


def test_contract_duplicate_with_equivalent_data_is_idempotent(tmp_path) -> None:
    from core.memory_contracts import record_payload

    session = _session(tmp_path)
    record = session.remember(
        "A contract record.", kind=MemoryKind.SEMANTIC, record_id="contract-stable"
    )
    again = session.remember_contract(record_payload(record))
    assert again.record_id == record.record_id
    assert session.count() == 1


def test_contract_duplicate_with_different_data_conflicts(tmp_path) -> None:
    from core.memory_contracts import record_payload

    session = _session(tmp_path)
    record = session.remember(
        "A contract record.", kind=MemoryKind.SEMANTIC, record_id="contract-conflict"
    )
    with pytest.raises(MemoryConflictError):
        session.remember_contract(
            record_payload(replace(record, content="A different contract record."))
        )
    stored = session.get("contract-conflict")
    assert stored is not None and stored.content == "A contract record."


def test_contract_explicit_update_replaces_the_record(tmp_path) -> None:
    from core.memory_contracts import record_payload

    session = _session(tmp_path)
    record = session.remember(
        "A contract record.", kind=MemoryKind.SEMANTIC, record_id="contract-update"
    )
    updated = session.remember_contract(
        record_payload(replace(record, content="An updated contract record.")),
        update_existing=True,
    )
    assert updated.record_id == record.record_id
    stored = session.get("contract-update")
    assert stored is not None and stored.content == "An updated contract record."


def test_duplicate_capture_does_not_emit_a_mutation_event(tmp_path) -> None:
    audit = LearningAudit(tmp_path / "audit")
    session = open_session("jarvis", data_root=tmp_path, audit=audit)
    session.remember("A stable value.", kind=MemoryKind.SEMANTIC, record_id="audit-stable")
    before = len(_mutations(audit))
    session.remember("A stable value.", kind=MemoryKind.SEMANTIC, record_id="audit-stable")
    assert len(_mutations(audit)) == before


def test_conflicting_capture_does_not_emit_a_mutation_event(tmp_path) -> None:
    audit = LearningAudit(tmp_path / "audit")
    session = open_session("jarvis", data_root=tmp_path, audit=audit)
    session.remember("A stable value.", kind=MemoryKind.SEMANTIC, record_id="audit-conflict")
    before = len(_mutations(audit))
    with pytest.raises(MemoryConflictError):
        session.remember("A different value.", kind=MemoryKind.SEMANTIC, record_id="audit-conflict")
    assert len(_mutations(audit)) == before


# -- working-memory primitive: F-02 ---------------------------------------


def test_working_store_insert_returns_existing_and_peek_does_not_touch() -> None:
    from core.long_term_memory import WorkingMemoryStore

    store = WorkingMemoryStore(capacity=2)
    first = store.insert(
        MemoryRecord(record_id="w1", kind=MemoryKind.WORKING, content="first")
    )
    second = store.insert(
        MemoryRecord(record_id="w1", kind=MemoryKind.WORKING, content="second")
    )
    assert second.content == "first"
    assert store.peek("w1").content == "first"  # type: ignore[union-attr]
    assert store.get("w1").access_count == first.access_count + 1  # type: ignore[union-attr]


def test_working_store_update_requires_an_existing_item() -> None:
    from core.long_term_memory import WorkingMemoryStore
    from core.memory_record import MemoryRecord

    store = WorkingMemoryStore()
    with pytest.raises(KeyError):
        store.update(MemoryRecord(record_id="missing", kind=MemoryKind.WORKING, content="x"))


def test_working_capture_duplicate_preserves_content_and_capacity(tmp_path) -> None:
    memory = _memory(tmp_path)
    first = memory.capture("first", kind=MemoryKind.WORKING, record_id="w-stable")
    second = memory.capture("second", kind=MemoryKind.WORKING, record_id="w-stable")
    assert second.content == first.content
    assert memory.working.peek("w-stable").content == "first"  # type: ignore[union-attr]
    assert memory.working.capacity >= 1


def test_durable_capture_duplicate_preserves_existing_and_explicit_update_replaces(tmp_path) -> None:
    memory = _memory(tmp_path)
    first = memory.capture("durable first", kind=MemoryKind.SEMANTIC, record_id="d-stable")
    repeated = memory.capture("durable second", kind=MemoryKind.SEMANTIC, record_id="d-stable")
    assert repeated.content == first.content
    updated = memory.capture(
        "durable second",
        kind=MemoryKind.SEMANTIC,
        record_id="d-stable",
        update_existing=True,
    )
    assert updated.content == "durable second"
    stored = memory.database.get("d-stable")
    assert stored is not None and stored.content == "durable second"


# -- database semantics: F-03 --------------------------------------------


def test_database_insert_refuses_duplicate_and_preserves_original(tmp_path) -> None:
    memory = _memory(tmp_path)
    record = memory.capture("database record", persist=False, record_id="db-insert")
    memory.database.insert(record)
    with pytest.raises(DatabaseConflictError):
        memory.database.insert(replace(record, content="replacement"))
    stored = memory.database.get("db-insert")
    assert stored is not None and stored.content == "database record"


def test_database_update_requires_existing_and_replaces(tmp_path) -> None:
    memory = _memory(tmp_path)
    record = memory.capture("database record", persist=False, record_id="db-update")
    memory.database.insert(record)
    updated = memory.database.update(replace(record, content="updated database record"))
    assert updated.content == "updated database record"
    stored = memory.database.get("db-update")
    assert stored is not None and stored.content == "updated database record"


def test_database_update_missing_record_is_a_conflict(tmp_path) -> None:
    memory = _memory(tmp_path)
    record = memory.capture("missing record", persist=False, record_id="db-missing")
    with pytest.raises(DatabaseConflictError):
        memory.database.update(record)


def test_database_save_remains_compatibility_upsert(tmp_path) -> None:
    memory = _memory(tmp_path)
    record = memory.capture("compatibility record", persist=False, record_id="db-save")
    memory.database.save(record)
    memory.database.save(replace(record, content="compatibility replacement"))
    stored = memory.database.get("db-save")
    assert stored is not None and stored.content == "compatibility replacement"


def test_database_save_many_refuses_duplicate_ids_before_writing(tmp_path) -> None:
    memory = _memory(tmp_path)
    first = memory.capture("first batch record", persist=False, record_id="db-batch")
    second = memory.capture("second batch record", persist=False, record_id="db-batch")
    with pytest.raises(DatabaseConflictError):
        memory.database.save_many([first, second])
    assert memory.database.count(include_archived=True) == 0


def test_database_insert_many_is_atomic_on_conflict(tmp_path) -> None:
    memory = _memory(tmp_path)
    first = memory.capture("first insert-many record", persist=False, record_id="db-im-1")
    existing = memory.capture("existing insert-many record", persist=False, record_id="db-im-2")
    memory.database.insert(existing)
    second = memory.capture("second insert-many record", persist=False, record_id="db-im-3")
    with pytest.raises(DatabaseConflictError):
        memory.database.insert_many([first, existing, second])
    assert memory.database.get("db-im-1") is None
    assert memory.database.get("db-im-3") is None
    assert memory.database.get("db-im-2") is not None


# -- promotion: F-05, F-06, F-17 ------------------------------------------


def test_promotion_preserves_source_lifecycle_and_provenance(tmp_path) -> None:
    memory = _memory(tmp_path)
    created = now_utc() - timedelta(days=3)
    valid_from = now_utc() - timedelta(days=2)
    valid_until = now_utc() + timedelta(days=2)
    last_accessed = now_utc() - timedelta(hours=1)
    working = memory.capture(
        "A working item worth keeping.",
        kind=MemoryKind.WORKING,
        record_id="working-source",
        created_at=created,
        valid_from=valid_from,
        valid_until=valid_until,
        source="document",
        source_reference="doc:working",
        confidence=0.8,
        importance=0.9,
        entities=("porosity",),
        relations=(("porosity", "affects", "permeability"),),
        evidence_ids=("EV-1",),
        task_refs=("TASK-1",),
        tags=("petroleum",),
        metadata={"origin": "test"},
    )
    memory.working.put(
        replace(
            working,
            verification=VERIFICATION_VERIFIED,
            access_count=4,
            last_accessed=last_accessed,
        )
    )
    report = memory.promote_working(minimum_importance=0.5)
    assert report.changed
    promoted = memory.get(report.promoted[0])
    assert promoted is not None
    assert promoted.kind is MemoryKind.EPISODIC
    assert promoted.created_at == created
    assert promoted.valid_from == valid_from
    assert promoted.valid_until == valid_until
    assert promoted.access_count == 4
    assert promoted.last_accessed == last_accessed
    assert promoted.verification == VERIFICATION_VERIFIED
    assert promoted.source == "document"
    assert promoted.source_reference == "doc:working"
    assert promoted.confidence == 0.8
    assert promoted.importance == 0.9
    assert promoted.entities == ("porosity",)
    assert promoted.relations == (("porosity", "affects", "permeability"),)
    assert promoted.evidence_ids == ("EV-1",)
    assert promoted.task_refs == ("TASK-1",)
    assert promoted.tags == ("petroleum",)
    assert promoted.metadata["origin"] == "test"
    assert promoted.metadata["promoted_from"] == "working"
    assert promoted.metadata["source_record"] == "working-source"


def test_promotion_repeat_is_idempotent_and_preserves_existing_destination(tmp_path) -> None:
    memory = _memory(tmp_path)
    working = memory.capture(
        "A promoted item.", kind=MemoryKind.WORKING, importance=0.9, record_id="working-repeat"
    )
    first = memory.promote_working(minimum_importance=0.5)
    assert first.changed
    destination = make_memory_id(MemoryKind.EPISODIC, working.content, owner=memory.owner)
    before = memory.database.get(destination)
    assert before is not None
    second = memory.promote_working(minimum_importance=0.5)
    after = memory.database.get(destination)
    assert second.changed is False
    assert second.promoted == ()
    assert second.already_present == ("working-repeat",)
    assert after == before


def test_promotion_does_not_overwrite_an_existing_episodic_destination(tmp_path) -> None:
    memory = _memory(tmp_path)
    content = "An already durable item."
    existing = memory.capture(
        content,
        kind=MemoryKind.EPISODIC,
        importance=0.1,
        metadata={"original": True},
    )
    memory.capture(content, kind=MemoryKind.WORKING, importance=0.9, record_id="working-existing")
    report = memory.promote_working(minimum_importance=0.5)
    stored = memory.database.get(existing.record_id)
    assert report.changed is False
    assert report.already_present == ("working-existing",)
    assert stored == existing


def test_promotion_mixed_batch_reports_new_and_existing_separately(tmp_path) -> None:
    memory = _memory(tmp_path)
    existing = memory.capture("already present", kind=MemoryKind.EPISODIC, importance=0.1)
    memory.capture(
        "already present", kind=MemoryKind.WORKING, importance=0.9, record_id="working-present"
    )
    memory.capture(
        "brand new", kind=MemoryKind.WORKING, importance=0.9, record_id="working-new"
    )
    report = memory.promote_working(minimum_importance=0.5)
    assert len(report.promoted) == 1
    assert report.already_present == ("working-present",)
    assert "working-present" in report.skipped
    assert memory.database.get(existing.record_id) == existing
    assert memory.get(report.promoted[0]) is not None


def test_promotion_audit_is_absent_on_pure_repeat(tmp_path) -> None:
    audit = LearningAudit(tmp_path / "audit")
    session = open_session("jarvis", data_root=tmp_path, audit=audit)
    session.remember("audit promotion", kind=MemoryKind.WORKING, importance=0.9, record_id="audit-w")
    session.promote_working(minimum_importance=0.5)
    before = len(_mutations(audit))
    report = session.promote_working(minimum_importance=0.5)
    assert report.changed is False
    assert len(_mutations(audit)) == before


def test_promotion_audit_is_one_mutation_for_a_real_promotion(tmp_path) -> None:
    audit = LearningAudit(tmp_path / "audit")
    session = open_session("jarvis", data_root=tmp_path, audit=audit)
    session.remember("audit promotion", kind=MemoryKind.WORKING, importance=0.9, record_id="audit-real")
    before = len(_mutations(audit))
    report = session.promote_working(minimum_importance=0.5)
    after = _mutations(audit)
    assert report.changed
    assert len(after) == before + 1
    assert "promoted 1" in after[-1].detail
    assert "already present=0" in after[-1].detail
