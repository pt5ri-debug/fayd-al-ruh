"""Regression tests for the Phase 3-M.12 memory audit boundary.

The tests pin the narrow guarantees the unified memory API promises:

* an application-level write cannot bypass the session's owner authorization;
* a real mutation produces exactly one ``memory_mutation`` event;
* a no-op, a conflict, a refused write, or a persistence failure produces none;
* the controller's Phase-3 learning path uses the same session audit;
* Natasha's private store remains unreachable to the main model.
"""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime, timedelta

import pytest


def _audit(tmp_path):
    from core.learning_audit import LearningAudit

    return LearningAudit(tmp_path / "audit")


def _session(tmp_path, actor: str = "fayd_al_ruh"):
    from core.memory_api import open_session
    from core.trusted_identity import issue_trusted_actor
    from core.trusted_identity_bootstrap import trusted_test_issuer

    authority = (
        issue_trusted_actor(actor, source="test-memory-audit", issuer=trusted_test_issuer())
        if actor == "natasha"
        else None
    )
    audit = _audit(tmp_path)
    return open_session(actor, data_root=tmp_path, audit=audit, authority=authority), audit


def _mutations(audit) -> list:
    return [event for event in audit.events(limit=500) if event.kind == "memory_mutation"]


def _remember(session, text: str = "A durable memory.", *, kind: str = "episodic"):
    return session.remember(text, kind=kind, importance=0.6, source="document")


def test_a_real_write_produces_exactly_one_mutation_event(tmp_path) -> None:
    session, audit = _session(tmp_path)
    record = _remember(session)

    assert record.record_id
    assert len(_mutations(audit)) == 1


def test_a_repeated_remember_is_a_no_op_without_a_mutation_event(tmp_path) -> None:
    session, audit = _session(tmp_path)
    first = _remember(session)
    before = len(_mutations(audit))

    second = _remember(session)

    assert second.record_id == first.record_id
    assert len(_mutations(audit)) == before


def test_a_conflicting_remember_does_not_emit_a_mutation_event(tmp_path) -> None:
    from core.memory_db import MemoryConflictError

    session, audit = _session(tmp_path)
    first = _remember(session)
    before = len(_mutations(audit))

    with pytest.raises(MemoryConflictError):
        session.remember("Different content.", record_id=first.record_id)

    assert len(_mutations(audit)) == before


def test_a_persistence_failure_does_not_emit_a_mutation_event(tmp_path, monkeypatch) -> None:
    session, audit = _session(tmp_path)
    before = len(_mutations(audit))

    def fail(_record):
        raise sqlite3.OperationalError("simulated write failure")

    monkeypatch.setattr(session.memory.database, "insert", fail)
    with pytest.raises(sqlite3.OperationalError):
        _remember(session)

    assert len(_mutations(audit)) == before


def test_verify_is_audited_once_and_a_repeat_is_not_audited(tmp_path) -> None:
    session, audit = _session(tmp_path)
    record = _remember(session)
    before = len(_mutations(audit))

    first = session.verify(record.record_id, status="verified")
    second = session.verify(record.record_id, status="verified")

    assert first.changed == 1
    assert second.changed == 0
    assert len(_mutations(audit)) == before + 1


def test_archive_is_audited_once_and_a_repeat_is_not_audited(tmp_path) -> None:
    session, audit = _session(tmp_path)
    record = _remember(session)
    before = len(_mutations(audit))

    first = session.archive(record.record_id)
    second = session.archive(record.record_id)

    assert first.changed == 1
    assert second.changed == 0
    assert len(_mutations(audit)) == before + 1


def test_working_promotion_is_audited_once_and_a_repeat_is_not_audited(tmp_path) -> None:
    session, audit = _session(tmp_path)
    session.remember("An important working item.", kind="working", importance=0.9)
    before = len(_mutations(audit))

    first = session.promote_working(minimum_importance=0.5)
    second = session.promote_working(minimum_importance=0.5)

    assert first.changed
    assert not second.changed
    assert len(_mutations(audit)) == before + 1


def test_decay_without_a_change_does_not_emit_a_mutation_event(tmp_path) -> None:
    session, audit = _session(tmp_path)
    _remember(session, "A fresh memory.")
    before = len(_mutations(audit))

    updated = session.apply_decay(rate=0.0)

    assert updated
    assert len(_mutations(audit)) == before


def test_decay_that_changes_a_record_is_audited_once(tmp_path) -> None:
    session, audit = _session(tmp_path)
    session.remember(
        "An old memory.",
        kind="episodic",
        importance=1.0,
        created_at=datetime.now(UTC) - timedelta(days=60),
    )
    before = len(_mutations(audit))

    updated = session.apply_decay(rate=0.5)

    assert updated
    assert len(_mutations(audit)) == before + 1


def test_decay_persistence_failure_does_not_emit_a_mutation_event(tmp_path, monkeypatch) -> None:
    session, audit = _session(tmp_path)
    session.remember(
        "An old memory.",
        kind="episodic",
        importance=1.0,
        created_at=datetime.now(UTC) - timedelta(days=60),
    )
    before = len(_mutations(audit))

    def fail(_records):
        raise sqlite3.OperationalError("simulated write failure")

    monkeypatch.setattr(session.memory.database, "save_many", fail)
    with pytest.raises(sqlite3.OperationalError):
        session.apply_decay(rate=0.5)

    assert len(_mutations(audit)) == before


def test_a_denied_cross_owner_write_does_not_open_or_mutate_the_target(tmp_path) -> None:
    from core.learning_isolation import LearningAccessError

    session, audit = _session(tmp_path, "fayd_al_ruh")
    protected = tmp_path / "memory" / "natasha" / "memory.sqlite3"
    before = len(_mutations(audit))

    with pytest.raises(LearningAccessError):
        session.remember("A private memory.", owner="natasha")

    assert not protected.exists()
    assert len(_mutations(audit)) == before
    assert any(event.kind == "denied" and event.owner == "natasha" for event in audit.events(limit=50))


def test_natasha_private_memory_remains_unreadable_to_the_main_model(tmp_path) -> None:
    from core.learning_isolation import LearningAccessError

    natasha, _ = _session(tmp_path, "natasha")
    record = _remember(natasha, "Natasha's private memory.")
    main, audit = _session(tmp_path, "fayd_al_ruh")

    with pytest.raises(LearningAccessError):
        main.recall("private", owner="natasha")

    assert record.record_id
    assert any(event.kind == "denied" and event.owner == "natasha" for event in audit.events(limit=50))


def test_controller_learning_captures_through_the_session_audit(tmp_path) -> None:
    from core.cognitive_controller import CognitiveController
    from core.experience_learning import experience_from_result

    session, audit = _session(tmp_path)
    controller = CognitiveController(memory_session=session)
    before = len(_mutations(audit))

    controller.learn_experience(
        experience_from_result("raise permeability", "acid stimulation worked", success=True)
    )

    after = _mutations(audit)
    assert len(after) == before + 1
    assert "remembered kind=episodic" in after[-1].detail


def test_controller_feedback_captures_through_the_session_audit(tmp_path) -> None:
    from core.cognitive_controller import CognitiveController

    session, audit = _session(tmp_path)
    controller = CognitiveController(memory_session=session)
    before = len(_mutations(audit))

    controller.record_feedback("correct", "porosity definition")

    after = _mutations(audit)
    assert len(after) == before + 1
    assert "remembered kind=semantic" in after[-1].detail


def test_promotion_is_audited_once_and_a_repeat_is_not_a_mutation(tmp_path) -> None:
    vision, _ = _session(tmp_path, "vision")
    record = _remember(vision, "Vision learned this.", kind="semantic")
    vision.verify(record.record_id)

    main, audit = _session(tmp_path, "fayd_al_ruh")
    before = len(_mutations(audit))
    request = {
        "source_owner": "vision",
        "record_ids": [record.record_id],
        "evidence": ["doc:1"],
    }

    first = main.promote(request)
    second = main.promote(request)

    assert first.count == 1
    assert second.count == 0
    assert len(_mutations(audit)) == before + 1


def test_a_conflicting_promotion_does_not_emit_a_mutation_event(tmp_path) -> None:
    vision, _ = _session(tmp_path, "vision")
    record = _remember(vision, "Vision learned this.", kind="semantic")
    vision.verify(record.record_id)

    main, audit = _session(tmp_path, "fayd_al_ruh")
    # Create the target id first with different provenance, so the promotion is a
    # conflict rather than an already-present no-op.
    main.remember(
        record.content,
        kind="semantic",
        summary=record.summary,
        source="model",
        confidence=record.confidence,
        importance=record.importance,
        entities=record.entities,
        relations=record.relations,
        evidence_ids=record.evidence_ids,
    )
    before = len(_mutations(audit))

    outcome = main.promote(
        {
            "source_owner": "vision",
            "record_ids": [record.record_id],
            "evidence": ["doc:1"],
        }
    )

    assert outcome.count == 0
    assert outcome.conflicts
    assert len(_mutations(audit)) == before


def test_perception_bridge_uses_the_controller_session_for_remember(tmp_path) -> None:
    from core.cognitive_controller import CognitiveController
    from core.perception_bridge import PerceptionBridge
    from perception.schema import ContentType, PerceptionResult, PerceptionStatus, SourceType

    session, audit = _session(tmp_path)
    controller = CognitiveController(memory_session=session)
    bridge = PerceptionBridge(controller=controller)
    result = PerceptionResult(
        source_type=SourceType.DOCUMENT,
        source_reference="a.txt",
        content="A perceived observation.",
        content_type=ContentType.NATIVE,
        status=PerceptionStatus.OK,
        provenance={"source_digest": "abc"},
    )
    before = len(_mutations(audit))

    outcome = bridge.ingest(
        result,
        index=False,
        record_evidence=False,
        submit_claims=False,
        remember=True,
    )

    assert outcome.memory_ids
    assert len(_mutations(audit)) == before + 1


def test_learning_coordinator_promotion_uses_the_session_audit(tmp_path) -> None:
    from core.cognitive_controller import CognitiveController

    vision, _ = _session(tmp_path, "vision")
    record = _remember(vision, "A shareable fact.", kind="semantic")
    vision.verify(record.record_id)

    main, audit = _session(tmp_path, "fayd_al_ruh")
    controller = CognitiveController(memory_session=main)
    before = len(_mutations(audit))

    events = controller.learning(data_root=str(tmp_path)).learn_from("vision")

    assert events
    assert len(_mutations(audit)) == before + 1
    assert any(event.kind == "memory_promotion" for event in audit.events(limit=100))


def test_agent_learning_scope_can_audit_its_promotion(tmp_path) -> None:
    from core.agents.learning_scope import AgentLearningScope

    vision, _ = _session(tmp_path, "vision")
    record = _remember(vision, "An agent-shareable fact.", kind="semantic")
    vision.verify(record.record_id)

    audit = _audit(tmp_path)
    scope = AgentLearningScope("fayd_al_ruh", data_root=tmp_path, audit=audit)
    before = len(_mutations(audit))

    events = scope.learn_from("vision")

    assert events
    assert len(_mutations(audit)) == before + 1
    assert any(event.kind == "memory_promotion" for event in audit.events(limit=100))


def test_low_level_memory_and_manager_compatibility_remain_intact(tmp_path) -> None:
    from core.long_term_memory import LongTermMemory
    from core.memory_management import MemoryManager

    memory = LongTermMemory("jarvis", tmp_path / "memory.sqlite3")
    record = memory.capture("A low-level compatibility record.", importance=0.6)
    manager = MemoryManager(memory)

    first = manager.verify(record.record_id, status="verified")
    second = manager.verify(record.record_id, status="verified")
    archive_first = manager.archive(record.record_id)
    archive_second = manager.archive(record.record_id)

    assert memory.get(record.record_id) is not None
    assert first.changed == 1
    assert second.changed == 0
    assert archive_first.changed == 1
    assert archive_second.changed == 0
