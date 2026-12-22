"""Regression tests for the legacy CognitiveMemory / durable memory boundary.

The controller's cognitive loop writes through ``CognitiveMemory`` while
``remember``/``recall`` write through ``LongTermMemory``. These tests pin the
reconciliation: neither surface may silently diverge from the other, and a
failed durable write must not look like a successful in-memory one.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from core.belief import Belief
from core.cognitive_controller import CognitiveController
from core.evidence_processor import EvidencePolarity
from core.learning_isolation import LearningAccessError
from core.long_term_memory import LongTermMemory
from core.memory import CognitiveMemory, MemoryItem, MemoryRecall
from core.memory_bridge import DurableCognitiveMemory
from core.memory_record import (
    SOURCE_USER,
    VERIFICATION_SUPERSEDED,
    MemoryKind,
    MemoryRecord,
)
from core.memory_store import MemoryStore
from core.retention_policy import RetentionPolicy
from core.snapshot import Snapshot
from core.snapshot_loader import SnapshotLoader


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
        confidence=0.82,
        source=SOURCE_USER,
        source_reference="backup-source",
        evidence_ids=("ev-backup",),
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
    restored_item = _item(restored.memory, record.record_id)
    assert restored_item.content == "A durable fact worth restoring."
    assert restored_item.confidence == 0.82
    assert restored_item.source == SOURCE_USER
    assert restored_item.source_reference == "backup-source"
    assert restored_item.evidence_ids == ("ev-backup",)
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


def test_a_duplicate_store_is_rejected_even_after_a_restart(tmp_path: Path) -> None:
    first = _controller(tmp_path)
    first.memory.store("stable-id", "observation", "The first value.", 0.8)

    reopened = _controller(tmp_path)
    with pytest.raises(ValueError, match="already exists"):
        reopened.memory.store("stable-id", "observation", "A competing value.", 0.2)
    assert _item(reopened.memory, "stable-id").content == "The first value."


def test_decay_persists_to_the_durable_row_and_the_local_view(tmp_path: Path) -> None:
    controller = _controller(tmp_path)
    controller.memory.store("obs-decay", "observation", "An old observation.", 0.8)
    record = _durable(controller).get("obs-decay")
    assert record is not None
    old = replace(record, created_at=datetime.now(UTC) - timedelta(hours=100))
    _durable(controller).database.save(old)
    controller.memory.sync()

    values = controller.memory.apply_decay(rate=0.1)
    decayed = _durable(controller).get("obs-decay")
    assert decayed is not None
    assert decayed.importance < old.importance
    assert values == [decayed.importance]
    assert _item(controller.memory, "obs-decay").importance == decayed.importance


def test_remove_archives_through_the_governed_session_and_is_audited(tmp_path: Path) -> None:
    from core.learning_audit import LearningAudit
    from core.memory_api import open_session

    audit = LearningAudit(tmp_path / "audit")
    session = open_session("jarvis", data_root=tmp_path, audit=audit)
    controller = CognitiveController(memory_session=session)
    record = controller.remember("Archive this observation.", importance=0.4)
    assert record is not None

    controller.memory.remove(record.record_id)
    stored = _durable(controller).get(record.record_id)
    assert stored is not None and stored.archived
    assert controller.memory.get(record.record_id) is None
    assert any("archive" in event.detail for event in audit.events(limit=100))


def test_retention_archives_expired_records_through_the_bridge(tmp_path: Path) -> None:
    controller = _controller(tmp_path)
    controller.memory.store("obs-retain", "observation", "Old and weak.", 0.01)
    record = _durable(controller).get("obs-retain")
    assert record is not None
    _durable(controller).database.save(
        replace(record, created_at=datetime.now(UTC) - timedelta(days=100))
    )
    controller.memory.sync()

    report = controller.memory.apply_retention(
        RetentionPolicy(max_age_days=1, minimum_importance=0.5)
    )
    assert report.removed == ["obs-retain"]
    archived = _durable(controller).get("obs-retain")
    assert archived is not None and archived.archived
    assert controller.memory.get("obs-retain") is None


def test_an_archived_legacy_item_does_not_resurface_through_sync(tmp_path: Path) -> None:
    legacy = CognitiveMemory()
    item = legacy.store("stale-archived", "observation", "Do not resurrect me.", 0.7)
    item.archived = True

    controller = CognitiveController(
        memory=legacy,
        long_term_memory=LongTermMemory("fayd_al_ruh", tmp_path / "memory.sqlite3"),
    )
    assert controller.memory.get("stale-archived") is None
    assert controller.memory.size == 0
    assert _durable(controller).get("stale-archived") is None


def test_a_superseded_legacy_item_does_not_resurface_through_sync(tmp_path: Path) -> None:
    legacy = CognitiveMemory()
    item = legacy.store("stale-superseded", "observation", "Superseded text.", 0.7)
    item.verification = VERIFICATION_SUPERSEDED

    controller = CognitiveController(
        memory=legacy,
        long_term_memory=LongTermMemory("fayd_al_ruh", tmp_path / "memory.sqlite3"),
    )
    assert controller.memory.get("stale-superseded") is None
    assert controller.memory.size == 0


def test_the_durable_record_round_trips_supported_fields_into_the_legacy_view(
    tmp_path: Path,
) -> None:
    controller = _controller(tmp_path)
    when = datetime(2020, 1, 2, 3, 4, 5, tzinfo=UTC)
    record = _durable(controller).capture(
        "A sourced fact.",
        kind=MemoryKind.SEMANTIC,
        summary="Sourced fact",
        source=SOURCE_USER,
        source_reference="pilot-log-7",
        confidence=0.73,
        importance=0.62,
        entities=("reservoir",),
        relations=(("reservoir", "contains", "oil"),),
        evidence_ids=("ev-1",),
        task_refs=("task-1",),
        tags=("pilot",),
        metadata={"operator": "EPRI"},
        created_at=when,
    )

    item = _item(controller.memory, record.record_id)
    assert item.owner == "fayd_al_ruh"
    assert item.summary == "Sourced fact"
    assert item.confidence == 0.73
    assert item.source == SOURCE_USER
    assert item.source_reference == "pilot-log-7"
    assert item.verification == "unverified"
    assert item.created_at == when
    assert item.entities == ("reservoir",)
    assert item.relations == (("reservoir", "contains", "oil"),)
    assert item.evidence_ids == ("ev-1",)
    assert item.task_refs == ("task-1",)
    assert item.tags == ("pilot",)
    assert item.metadata["operator"] == "EPRI"


def test_legacy_items_keep_supported_fields_when_adopted_and_rich_content_is_text_after_restart(
    tmp_path: Path,
) -> None:
    from core.observation import Observation

    legacy = CognitiveMemory()
    observation = Observation(content="The pump stopped.", source="sensor", confidence=0.9)
    item = legacy.store("obs-rich", "observation", observation, 0.8)
    when = datetime(2021, 2, 3, 4, 5, 6, tzinfo=UTC)
    item.created_at = when
    item.confidence = 0.81
    item.source = SOURCE_USER
    item.source_reference = "sensor-log"
    item.evidence_ids = ("ev-rich",)
    item.metadata = {"unit": "pump-2"}

    controller = CognitiveController(
        memory=legacy,
        long_term_memory=LongTermMemory("fayd_al_ruh", tmp_path / "memory.sqlite3"),
    )
    record = _durable(controller).get("obs-rich")
    assert record is not None
    assert record.created_at == when
    assert record.confidence == 0.81
    assert record.source == SOURCE_USER
    assert record.source_reference == "sensor-log"
    assert record.evidence_ids == ("ev-rich",)
    assert record.metadata["unit"] == "pump-2"
    live = controller.memory.get("obs-rich")
    assert live is not None and live.content is observation

    reopened = _controller(tmp_path)
    restored = _item(reopened.memory, "obs-rich")
    assert restored.content == "The pump stopped."
    assert not isinstance(restored.content, Observation)


def test_snapshot_restore_preserves_the_supported_memory_fields(tmp_path: Path) -> None:
    controller = _controller(tmp_path)
    item = controller.memory.store("snap-item", "observation", "Snapshot text.", 0.8)
    when = datetime(2019, 5, 6, 7, 8, 9, tzinfo=UTC)
    item.created_at = when
    item.confidence = 0.77
    item.source = SOURCE_USER
    item.source_reference = "snapshot-ref"
    item.evidence_ids = ("ev-snap",)
    item.tags = ("snapshot",)
    item.metadata = {"batch": 3}

    payload = {
        "memory": MemoryStore().dump(controller.memory),
        "graph": {},
        "state": {},
        "contexts": {},
        "causal_graph": {},
        "provenance": {},
    }
    snapshot = Snapshot.create("memory-lifecycle", payload)
    record = {
        "name": snapshot.name,
        "payload": snapshot.payload,
        "checksum": snapshot.checksum,
        "version": snapshot.version,
    }
    restored = SnapshotLoader().restore(record)
    restored_item = _item(restored.memory, "snap-item")
    assert restored_item.created_at == when
    assert restored_item.confidence == 0.77
    assert restored_item.source == SOURCE_USER
    assert restored_item.source_reference == "snapshot-ref"
    assert restored_item.evidence_ids == ("ev-snap",)
    assert restored_item.tags == ("snapshot",)
    assert restored_item.metadata == {"batch": 3}


def test_adopting_another_owners_record_is_refused(tmp_path: Path) -> None:
    bridge = DurableCognitiveMemory(
        LongTermMemory("fayd_al_ruh", tmp_path / "memory.sqlite3")
    )
    foreign = MemoryRecord(
        record_id="foreign-record",
        kind=MemoryKind.EPISODIC,
        content="A record from another owner.",
        owner="jarvis",
    )
    with pytest.raises(ValueError, match="owned by"):
        bridge.adopt(foreign)


def test_controller_remember_accepts_a_stable_id_and_lifecycle_timestamps(
    tmp_path: Path,
) -> None:
    controller = _controller(tmp_path)
    when = datetime(2018, 3, 4, 5, 6, 7, tzinfo=UTC)
    record = controller.remember(
        "A stable record.",
        kind=MemoryKind.SEMANTIC,
        record_id="caller-chosen-id",
        created_at=when,
        valid_from=when,
        valid_until=when + timedelta(days=1),
    )
    assert record is not None
    assert record.record_id == "caller-chosen-id"
    assert record.created_at == when
    assert record.valid_from == when
    assert record.valid_until == when + timedelta(days=1)
    assert _item(controller.memory, "caller-chosen-id").created_at == when


def test_decay_is_audited_through_the_governed_session(tmp_path: Path) -> None:
    from core.learning_audit import LearningAudit
    from core.memory_api import open_session

    audit = LearningAudit(tmp_path / "audit")
    session = open_session("jarvis", data_root=tmp_path, audit=audit)
    controller = CognitiveController(memory_session=session)
    record = controller.remember("An episodic memory.", kind=MemoryKind.EPISODIC, importance=0.8)
    assert record is not None
    old = replace(record, created_at=datetime.now(UTC) - timedelta(hours=100))
    _durable(controller).database.save(old)
    controller.memory.sync()

    controller.memory.apply_decay(rate=0.1)
    assert any(event.detail.startswith("decay") for event in audit.events(limit=100))


def test_clear_archives_every_active_record_and_is_audited(tmp_path: Path) -> None:
    from core.learning_audit import LearningAudit
    from core.memory_api import open_session

    audit = LearningAudit(tmp_path / "audit")
    session = open_session("jarvis", data_root=tmp_path, audit=audit)
    controller = CognitiveController(memory_session=session)
    first = controller.remember("First memory.", importance=0.4)
    second = controller.remember("Second memory.", importance=0.4)
    assert first is not None and second is not None

    controller.memory.clear()
    first_record = _durable(controller).get(first.record_id)
    second_record = _durable(controller).get(second.record_id)
    assert first_record is not None and first_record.archived
    assert second_record is not None and second_record.archived
    assert controller.memory.size == 0
    assert sum("archive" in event.detail for event in audit.events(limit=100)) >= 2


def test_a_legacy_item_from_another_owner_is_not_captured_into_the_main_store(
    tmp_path: Path,
) -> None:
    legacy = CognitiveMemory()
    item = legacy.store("foreign-legacy", "observation", "Not mine.", 0.7)
    item.owner = "jarvis"
    with pytest.raises(ValueError, match="owned by"):
        CognitiveController(
            memory=legacy,
            long_term_memory=LongTermMemory("fayd_al_ruh", tmp_path / "memory.sqlite3"),
        )


def test_a_superseded_durable_record_does_not_resurface_through_sync(tmp_path: Path) -> None:
    controller = _controller(tmp_path)
    controller.memory.store("superseded-durable", "observation", "Old claim.", 0.7)
    record = _durable(controller).get("superseded-durable")
    assert record is not None
    _durable(controller).database.save(
        replace(
            record,
            verification=VERIFICATION_SUPERSEDED,
            superseded_by="new-claim",
            archived=False,
        )
    )
    controller.memory.sync()
    assert controller.memory.size == 0
    assert controller.memory.get("superseded-durable") is None


def test_a_superseded_durable_record_is_not_decayed(tmp_path: Path) -> None:
    controller = _controller(tmp_path)
    controller.memory.store("superseded-decay", "observation", "Old claim.", 0.7)
    record = _durable(controller).get("superseded-decay")
    assert record is not None
    old = replace(
        record,
        verification=VERIFICATION_SUPERSEDED,
        superseded_by="new-claim",
        archived=False,
        created_at=datetime.now(UTC) - timedelta(hours=100),
    )
    _durable(controller).database.save(old)
    controller.memory.apply_decay(rate=0.1)
    stored = _durable(controller).get("superseded-decay")
    assert stored is not None and stored.importance == old.importance


def test_updating_a_record_through_the_session_keeps_its_stable_id(tmp_path: Path) -> None:
    from core.learning_audit import LearningAudit
    from core.memory_api import open_session

    session = open_session("jarvis", data_root=tmp_path, audit=LearningAudit(tmp_path / "audit"))
    first = session.remember("First value.", kind=MemoryKind.SEMANTIC, record_id="stable-update")
    second = session.remember(
        "Second value.",
        kind=MemoryKind.SEMANTIC,
        record_id="stable-update",
        update_existing=True,
    )
    assert second.record_id == first.record_id
    stored = session.get("stable-update")
    assert stored is not None and stored.content == "Second value."


def test_a_duplicate_stable_id_is_idempotent_not_an_implicit_update(tmp_path: Path) -> None:
    from core.learning_audit import LearningAudit
    from core.memory_api import MemoryConflictError, open_session

    session = open_session("jarvis", data_root=tmp_path, audit=LearningAudit(tmp_path / "audit"))
    first = session.remember("First value.", kind=MemoryKind.SEMANTIC, record_id="stable-duplicate")
    repeated = session.remember("First value.", kind=MemoryKind.SEMANTIC, record_id="stable-duplicate")
    assert repeated.record_id == first.record_id
    with pytest.raises(MemoryConflictError):
        session.remember("Second value.", kind=MemoryKind.SEMANTIC, record_id="stable-duplicate")
    stored = session.get("stable-duplicate")
    assert stored is not None and stored.content == "First value."


def test_unsupported_rich_content_is_text_after_restart_but_preserved_in_process(
    tmp_path: Path,
) -> None:
    class Opaque:
        def __str__(self) -> str:
            return "opaque payload"

    controller = _controller(tmp_path)
    controller.memory.store("opaque-item", "observation", Opaque(), 0.6)
    live = controller.memory.get("opaque-item")
    assert live is not None and not isinstance(live.content, str)
    assert controller.memory._text_for(live.content) == "opaque payload"

    reopened = _controller(tmp_path)
    restored = _item(reopened.memory, "opaque-item")
    assert restored.content == "opaque payload"


def test_natasha_private_memory_is_denied_to_the_main_model(tmp_path: Path) -> None:
    from core.learning_audit import LearningAudit
    from core.memory_api import open_session
    from core.trusted_identity import issue_trusted_actor
    from core.trusted_identity_bootstrap import trusted_test_issuer

    authority = issue_trusted_actor(
        "natasha", source="test-memory-lifecycle", issuer=trusted_test_issuer()
    )
    natasha = open_session(
        "natasha", data_root=tmp_path, audit=LearningAudit(tmp_path / "audit"), authority=authority
    )
    natasha.remember("A private memory.", kind=MemoryKind.SEMANTIC)
    main = open_session("fayd_al_ruh", data_root=tmp_path, audit=LearningAudit(tmp_path / "audit"))
    with pytest.raises(LearningAccessError):
        main.recall("private", owner="natasha")


def test_a_successful_store_emits_a_mutation_audit_event(tmp_path: Path) -> None:
    from core.learning_audit import LearningAudit
    from core.memory_api import open_session

    audit = LearningAudit(tmp_path / "audit")
    session = open_session("jarvis", data_root=tmp_path, audit=audit)
    controller = CognitiveController(memory_session=session)
    controller.memory.store("audited-store", "observation", "Audited write.", 0.5)
    assert any(
        event.detail.startswith("remembered") for event in audit.events(limit=100)
    )
