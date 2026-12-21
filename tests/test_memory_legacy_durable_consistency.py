"""Regression tests for the legacy CognitiveMemory / durable memory boundary.

The controller's cognitive loop writes through ``CognitiveMemory`` while
``remember``/``recall`` write through ``LongTermMemory``. These tests pin the
reconciliation: neither surface may silently diverge from the other, and a
failed durable write must not look like a successful in-memory one.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from core.belief import Belief
from core.cognitive_controller import CognitiveController
from core.evidence_processor import EvidencePolarity
from core.learning_isolation import LearningAccessError
from core.long_term_memory import LongTermMemory
from core.memory import CognitiveMemory, MemoryItem, MemoryRecall
from core.memory_bridge import DurableCognitiveMemory
from core.memory_record import VERIFICATION_SUPERSEDED, MemoryKind


def _controller(tmp_path: Path) -> CognitiveController:
    return CognitiveController(
        long_term_memory=LongTermMemory(
            "fayd_al_ruh",
            tmp_path / "memory.sqlite3",
        )
    )


def _item(memory: CognitiveMemory, item_id: str) -> MemoryItem:
    item = memory.get(item_id)
    assert item is not None
    return item


def _durable(controller: CognitiveController) -> LongTermMemory:
    durable = controller.long_term_memory
    assert durable is not None
    return durable


def _authority(actor: str):
    from core.trusted_identity import issue_trusted_actor
    from core.trusted_identity_bootstrap import trusted_test_issuer

    return issue_trusted_actor(
        actor,
        source="test-legacy-durable-memory",
        issuer=trusted_test_issuer(),
    )


def test_a_durable_write_is_visible_through_the_legacy_read_interface(tmp_path: Path) -> None:
    controller = _controller(tmp_path)
    record = controller.remember(
        "Waterflood raised pressure in the pilot.",
        kind=MemoryKind.EPISODIC,
        importance=0.8,
    )
    assert record is not None

    item = controller.memory.get(record.record_id)
    assert isinstance(item, MemoryItem)
    assert item.content == "Waterflood raised pressure in the pilot."

    recalls = controller.memory.recall("waterflood pressure")
    assert recalls
    assert isinstance(recalls[0], MemoryRecall)
    assert record.record_id in {recall.item.item_id for recall in recalls}


def test_a_durable_update_cannot_be_hidden_by_stale_legacy_state(tmp_path: Path) -> None:
    controller = _controller(tmp_path)
    record = controller.remember("The casing depth is 2000 ft.", importance=0.6)
    assert record is not None
    # Warm the legacy cache with the old content.
    assert _item(controller.memory, record.record_id).content == "The casing depth is 2000 ft."

    old, new = _durable(controller).correct(
        record.record_id,
        "The casing depth is 2500 ft.",
        reason="log correction",
    )
    assert old.verification == VERIFICATION_SUPERSEDED
    assert controller.memory.get(old.record_id) is None
    assert _item(controller.memory, new.record_id).content == "The casing depth is 2500 ft."
    assert "2500" in controller.memory.recall("casing depth")[0].item.content


def test_a_legacy_store_is_persistent_and_keeps_its_return_values(tmp_path: Path) -> None:
    controller = _controller(tmp_path)
    item = controller.memory.store(
        "obs-porosity",
        "observation",
        "Porosity is the void fraction of a rock.",
        0.9,
    )
    assert isinstance(item, MemoryItem)
    assert item.item_type == "observation"
    assert item.item_id == "obs-porosity"

    # The durable answer path sees the legacy write.
    report = controller.recall("porosity")
    assert report.count == 1

    # The legacy duplicate rule is unchanged.
    with pytest.raises(ValueError, match="already exists"):
        controller.memory.store("obs-porosity", "observation", "again", 0.5)

    # A second controller on the same durable store sees it after a restart.
    reopened = CognitiveController(
        long_term_memory=LongTermMemory(
            "fayd_al_ruh",
            tmp_path / "memory.sqlite3",
        )
    )
    assert _item(reopened.memory, "obs-porosity").content == (
        "Porosity is the void fraction of a rock."
    )


def test_the_cognitive_cycle_persists_through_the_same_durable_store(tmp_path: Path) -> None:
    from core.observation import Observation

    controller = _controller(tmp_path)
    belief = Belief(statement="The ball moves.", confidence=0.8)
    observation = Observation(
        content="The ball moved.",
        source="sensor",
        confidence=0.9,
    )
    controller.process(
        observation=observation,
        belief=belief,
        polarity=EvidencePolarity.SUPPORTS,
    )

    assert controller.memory.find_by_type("observation")
    assert controller.memory.size >= 3
    assert _durable(controller).count(include_archived=True) >= 3
    assert controller.recall("ball moved").count >= 1

    reopened = CognitiveController(
        long_term_memory=LongTermMemory(
            "fayd_al_ruh",
            tmp_path / "memory.sqlite3",
        )
    )
    assert reopened.memory.find_by_type("observation")


def test_working_memory_is_visible_but_not_written_to_sqlite(tmp_path: Path) -> None:
    controller = _controller(tmp_path)
    record = controller.remember(
        "A runtime working item.",
        kind=MemoryKind.WORKING,
        importance=0.8,
    )
    assert record is not None
    assert _item(controller.memory, record.record_id).item_type == "working"
    # Working memory remains runtime state: it is not in the durable SQLite rows.
    assert _durable(controller).database.get(record.record_id) is None


def test_explicit_in_memory_only_memory_stays_isolated(tmp_path: Path) -> None:
    memory = CognitiveMemory()
    memory.store("local-only", "observation", "A private runtime note.", 0.5)
    assert memory.size == 1
    assert _item(memory, "local-only").content == "A private runtime note."
    # No durable file is created merely by using the legacy object.
    assert list(tmp_path.iterdir()) == []

    controller = CognitiveController()
    assert controller.long_term_memory is None
    assert controller.remember("not persistent") is None
    controller.memory.store("local-controller", "observation", "runtime", 0.5)
    assert controller.memory.get("local-controller") is not None


def test_a_failed_durable_write_is_not_reported_as_a_successful_store(tmp_path: Path) -> None:
    blocked = tmp_path / "blocked"
    blocked.write_text("not a directory", encoding="utf-8")
    memory = DurableCognitiveMemory(
        LongTermMemory("fayd_al_ruh", blocked / "memory.sqlite3")
    )

    with pytest.raises((OSError, ValueError)):
        memory.store("obs-failed", "observation", "must not be cached", 0.5)
    assert memory._items == {}


def test_owner_isolation_holds_across_both_interfaces(tmp_path: Path) -> None:
    from core.learning_audit import LearningAudit
    from core.memory_api import open_session

    audit = LearningAudit(tmp_path / "audit")
    jarvis = open_session("jarvis", data_root=tmp_path, audit=audit)
    controller = CognitiveController(memory_session=jarvis)
    controller.memory.store(
        "jarvis-observation",
        "observation",
        "Jarvis saw a pressure transient.",
        0.8,
    )
    assert jarvis.recall("pressure transient").count == 1
    # A legacy store is now a governed session mutation, not a silent write.
    assert "memory_mutation" in {event.kind for event in audit.events(limit=100)}

    ultron = open_session("ultron", data_root=tmp_path)
    with pytest.raises(LearningAccessError):
        ultron.recall("pressure transient", owner="jarvis")

    main = open_session("fayd_al_ruh", data_root=tmp_path)
    assert main.recall("pressure transient", owner="jarvis").count == 1


def test_natasha_private_memory_stays_inaccessible_through_both_interfaces(tmp_path: Path) -> None:
    from core.memory_api import open_session

    natasha = open_session(
        "natasha",
        data_root=tmp_path,
        authority=_authority("natasha"),
    )
    controller = CognitiveController(memory_session=natasha)
    controller.memory.store(
        "natasha-private",
        "observation",
        "A private companion memory.",
        0.8,
    )
    assert natasha.recall("private companion").count == 1

    main = open_session("fayd_al_ruh", data_root=tmp_path)
    with pytest.raises(LearningAccessError):
        main.recall("private companion", owner="natasha")
    with pytest.raises(LearningAccessError):
        main.get("natasha-private", owner="natasha")


def test_backup_and_restore_reconcile_the_legacy_view(tmp_path: Path) -> None:
    controller = _controller(tmp_path)
    record = controller.remember(
        "A durable fact worth restoring.",
        kind=MemoryKind.SEMANTIC,
        importance=0.9,
    )
    assert record is not None
    backup = tmp_path / "memory-backup.sqlite3"
    assert _durable(controller).backup(backup).ok

    restored = CognitiveController(
        long_term_memory=LongTermMemory(
            "fayd_al_ruh",
            tmp_path / "restored.sqlite3",
        )
    )
    assert _durable(restored).restore(backup).ok
    assert _item(restored.memory, record.record_id).content == "A durable fact worth restoring."
    assert len(restored.memory.recall("durable fact")) == 1


def test_preexisting_legacy_items_are_adopted_when_durable_memory_is_attached(
    tmp_path: Path,
) -> None:
    legacy = CognitiveMemory()
    legacy.store("legacy-before", "observation", "A note from before durable memory.", 0.7)

    controller = CognitiveController(
        memory=legacy,
        long_term_memory=LongTermMemory(
            "fayd_al_ruh",
            tmp_path / "memory.sqlite3",
        ),
    )
    assert controller.recall("note before durable").count == 1
    assert controller.memory.get("legacy-before") is not None
