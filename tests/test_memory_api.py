"""Tests for the Phase 3-M unified memory API.

The API is a thin, governed layer over the memory stores the project already
had. These tests pin the properties that make it safe: one owner identity,
per-owner isolation, the main model's read-only sharing, Natasha's privacy,
contract validation at the boundary, a promotion that preserves the source and
its provenance, and an audit trail for every access, mutation, and refusal.
"""

from __future__ import annotations

import sqlite3

import pytest


def _audit(tmp_path):
    from core.learning_audit import LearningAudit

    return LearningAudit(tmp_path / "audit")


def _session(tmp_path, actor: str):
    from core.memory_api import open_session
    from core.trusted_identity import issue_trusted_actor
    from core.trusted_identity_bootstrap import trusted_test_issuer

    authority = (
        issue_trusted_actor(actor, source="test-memory-api", issuer=trusted_test_issuer())
        if actor == "natasha"
        else None
    )
    return open_session(
        actor, data_root=tmp_path, audit=_audit(tmp_path), authority=authority
    )


def _remember(session, text: str = "Porosity is the void fraction of a rock."):
    return session.remember(
        text,
        kind="semantic",
        summary=text[:40],
        source="document",
        source_reference="doc:1",
        confidence=0.8,
        entities=("porosity",),
        relations=(("porosity", "measures", "void_fraction"),),
        evidence_ids=("ev:1",),
    )


def test_open_session_resolves_the_owner_and_rejects_an_unknown_one(tmp_path) -> None:
    from core.learning_isolation import LearningAccessError

    jarvis = _session(tmp_path, "sources")
    assert jarvis.actor == "jarvis"
    with pytest.raises(LearningAccessError):
        _session(tmp_path, "not-a-character")


def test_remember_persists_and_recall_finds_the_record(tmp_path) -> None:
    session = _session(tmp_path, "jarvis")
    record = _remember(session)
    assert record.owner == "jarvis"
    assert session.count() == 1
    report = session.recall("porosity", limit=5)
    assert report.count == 1
    assert report.hits[0].record.record_id == record.record_id
    assert session.search_terms(["porosity"]) == (record.record_id,)


def test_each_owner_gets_its_own_database(tmp_path) -> None:
    jarvis = _session(tmp_path, "jarvis")
    vision = _session(tmp_path, "vision")
    assert jarvis.memory.database.path != vision.memory.database.path
    assert "jarvis" in str(jarvis.memory.database.path)
    assert "vision" in str(vision.memory.database.path)


def test_a_character_cannot_read_another_characters_memory(tmp_path) -> None:
    from core.learning_isolation import LearningAccessError

    jarvis = _session(tmp_path, "jarvis")
    vision = _session(tmp_path, "vision")
    _remember(vision)
    with pytest.raises(LearningAccessError):
        jarvis.recall("porosity", owner="vision")


def test_the_main_model_reads_a_shareable_character_but_not_natasha(tmp_path) -> None:
    from core.learning_isolation import LearningAccessError

    vision = _session(tmp_path, "vision")
    _remember(vision)
    natasha = _session(tmp_path, "natasha")
    _remember(natasha, "A private memory.")
    main = _session(tmp_path, "fayd_al_ruh")

    assert main.recall("porosity", owner="vision").count == 1
    with pytest.raises(LearningAccessError):
        main.recall("private", owner="natasha")


def test_a_session_writes_only_to_its_own_store(tmp_path) -> None:
    from core.learning_isolation import LearningAccessError

    main = _session(tmp_path, "fayd_al_ruh")
    with pytest.raises(LearningAccessError):
        main.remember("not mine", owner="vision")
    assert main.remember("mine", owner="fayd_al_ruh").owner == "fayd_al_ruh"


def test_a_refused_access_is_audited(tmp_path) -> None:
    from core.learning_isolation import LearningAccessError

    audit = _audit(tmp_path)
    jarvis = _session(tmp_path, "jarvis")
    vision = _session(tmp_path, "vision")
    _remember(vision)
    with pytest.raises(LearningAccessError):
        jarvis.recall("porosity", owner="vision")
    denials = audit.denials()
    assert denials
    assert denials[-1].actor == "jarvis"
    assert denials[-1].owner == "vision"


def test_a_memory_contract_validates_the_record_at_the_boundary(tmp_path) -> None:
    from core.memory_contracts import ContractError, record_payload

    session = _session(tmp_path, "jarvis")
    record = _remember(session)
    payload = record_payload(record)
    assert session.remember_contract(payload).record_id == record.record_id
    with pytest.raises(ContractError):
        session.remember_contract(
            {"contract_version": "1.0", "record": {"owner": "jarvis"}}
        )


def test_a_recall_contract_returns_a_valid_result(tmp_path) -> None:
    from core.memory_contracts import ContractError

    session = _session(tmp_path, "jarvis")
    _remember(session)
    payload = session.recall_contract("porosity", limit=5)
    assert payload["contract_version"] == "1.0"
    assert payload["hits"]
    with pytest.raises(ContractError):
        session.recall_contract({"query": ""})


def test_a_promotion_contract_requires_evidence(tmp_path) -> None:
    from core.memory_contracts import ContractError

    session = _session(tmp_path, "fayd_al_ruh")
    with pytest.raises(ContractError):
        session.promote_contract(
            {
                "contract_version": "1.0",
                "source_owner": "vision",
                "record_ids": ["mem:semantic:missing"],
            }
        )


def test_promotion_copies_the_knowledge_and_preserves_the_source(tmp_path) -> None:
    vision = _session(tmp_path, "vision")
    record = _remember(vision)
    vision.verify(record.record_id)
    main = _session(tmp_path, "fayd_al_ruh")

    outcome = main.promote(
        {
            "source_owner": "vision",
            "record_ids": [record.record_id],
            "evidence": ["doc:1"],
            "reason": "cross-checked",
        }
    )
    assert outcome.count == 1
    copied = main.get(outcome.promoted[0].target_record_id)
    assert copied is not None
    assert copied.owner == "fayd_al_ruh"
    assert copied.entities == ("porosity",)
    assert copied.relations == (("porosity", "measures", "void_fraction"),)
    assert copied.evidence_ids == ("ev:1",)
    assert copied.metadata["shared_knowledge_only"] is True
    assert copied.metadata["source_record"] == record.record_id
    assert copied.verification == "provisional"
    # The source is untouched and still verified.
    source = vision.get(record.record_id)
    assert source is not None
    assert source.verification == "verified"
    # A second promotion is idempotent.
    again = main.promote(
        {
            "source_owner": "vision",
            "record_ids": [record.record_id],
            "evidence": ["doc:1"],
        }
    )
    assert again.count == 0
    assert any("already" in skipped.reason for skipped in again.skipped)


def test_a_private_owner_cannot_be_promoted(tmp_path) -> None:
    from core.learning_isolation import LearningAccessError

    natasha = _session(tmp_path, "natasha")
    record = _remember(natasha, "A private memory.")
    natasha.verify(record.record_id)
    main = _session(tmp_path, "fayd_al_ruh")
    with pytest.raises(LearningAccessError):
        main.promote(
            {
                "source_owner": "natasha",
                "record_ids": [record.record_id],
                "evidence": ["doc:1"],
            }
        )


def test_promotion_records_an_audit_event(tmp_path) -> None:
    audit = _audit(tmp_path)
    from core.memory_api import open_session

    vision = open_session("vision", data_root=tmp_path, audit=audit)
    record = _remember(vision)
    vision.verify(record.record_id)
    main = open_session("fayd_al_ruh", data_root=tmp_path, audit=audit)
    main.promote(
        {
            "source_owner": "vision",
            "record_ids": [record.record_id],
            "evidence": ["doc:1"],
        }
    )
    assert "memory_promotion" in {event.kind for event in audit.events(limit=100)}


def test_the_registry_isolates_managers_and_readers(tmp_path) -> None:
    from core.learning_isolation import LearningAccessError
    from core.memory_api import MemoryStoreRegistry

    registry = MemoryStoreRegistry(data_root=tmp_path)
    jarvis = registry.manager_for("jarvis", reader="jarvis")
    vision = registry.manager_for("vision", reader="vision")
    assert jarvis.memory.database.path != vision.memory.database.path
    assert "natasha" not in registry.readable_owners("fayd_al_ruh")
    assert "vision" in registry.readable_owners("fayd_al_ruh")
    assert registry.readable_owners("natasha") == ("natasha",)
    with pytest.raises(LearningAccessError):
        registry.manager_for("vision", reader="jarvis")
    with pytest.raises(LearningAccessError):
        registry.owner_memory("not-a-character", reader="fayd_al_ruh")


def test_a_cross_owner_read_is_a_read_only_facade(tmp_path) -> None:
    from core.learning_isolation import MAIN_MODEL_OWNER
    from core.memory_api import MemoryStoreRegistry

    registry = MemoryStoreRegistry(data_root=tmp_path)
    vision = registry.owner_memory("vision", reader="vision")
    record = vision.capture("vision owns this", kind="semantic", source="document")

    shared = registry.read_memory(MAIN_MODEL_OWNER, "vision")
    assert shared.get(record.record_id) is not None
    # The read path cannot become a write.
    assert not hasattr(shared, "capture")
    assert shared.touch([record.record_id]) == 0
    assert vision.get(record.record_id).access_count == 0
    assert shared.duplicates() == vision.duplicates()
    # The owner's own read stays writable, so its frequency signal still works.
    own = registry.read_memory("vision", "vision")
    assert hasattr(own, "capture")


def test_the_learning_coordinator_uses_the_same_promotion_gate(tmp_path) -> None:
    from core.learning_coordinator import coordinator_for
    from core.memory_record import MemoryKind

    vision = _session(tmp_path, "vision")
    record = _remember(vision)
    vision.verify(record.record_id)
    coordinator = coordinator_for("fayd_al_ruh", data_root=tmp_path)
    events = coordinator.learn_from("vision")
    assert events
    copied = coordinator.memory.page(kind=MemoryKind.SEMANTIC)[0][0]
    assert copied.entities == ("porosity",)
    assert copied.metadata["shared_knowledge_only"] is True


def test_a_denied_character_memory_view_returns_nothing(tmp_path) -> None:
    from core.character_learning import CharacterLearning
    from core.character_memory_view import CharacterMemoryView

    learning = CharacterLearning("vision", root=tmp_path)
    learning.add_fact("Porosity is the void fraction.")
    view = CharacterMemoryView("vision", root=tmp_path)
    assert view.allowed
    assert view.stats().facts == 1
    assert view.entries()

    denied = CharacterMemoryView("vision", root=tmp_path, reader="jarvis")
    assert not denied.allowed
    assert denied.stats().facts == 0
    assert denied.stats().allowed is False
    assert denied.entries() == ()
    assert denied.search("porosity") == ()
    assert denied.fact_decay() == ()
    assert denied.prune_faded() == ()


def test_the_legacy_adapters_are_read_only_and_owner_checked(tmp_path) -> None:
    from core.learning_isolation import LearningAccessError
    from core.memory_api import LEGACY_OWNERS, LegacyStoreAdapter
    from core.trusted_identity import issue_trusted_actor
    from core.trusted_identity_bootstrap import trusted_test_issuer

    path = tmp_path / "legacy.db"
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE companion_settings (key TEXT)")
    connection.execute("INSERT INTO companion_settings VALUES ('mood')")
    connection.commit()
    connection.close()
    companion = LegacyStoreAdapter(
        "companion",
        LEGACY_OWNERS["companion"],
        path,
        authority=issue_trusted_actor("natasha", source="test-memory-api", issuer=trusted_test_issuer()),
    )
    assert companion.stats(reader="natasha")["companion_settings"] == 1
    with pytest.raises(LearningAccessError):
        companion.stats(reader="fayd_al_ruh")

    hakeem = LegacyStoreAdapter("hakeem", LEGACY_OWNERS["hakeem"], path)
    assert hakeem.stats(reader="hakeem")["companion_settings"] == 1
    with pytest.raises(LearningAccessError):
        hakeem.stats(reader="fayd_al_ruh")

    romance = LegacyStoreAdapter("romance", LEGACY_OWNERS["romance"], path)
    assert romance.stats(reader="fayd_al_ruh")["companion_settings"] == 1
    with pytest.raises(KeyError):
        LEGACY_OWNERS["not-a-store"]
