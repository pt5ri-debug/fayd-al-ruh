"""Owner-isolation regressions for Phase 5A-R1.

Every test uses a pytest temporary directory. No real store, database, backup,
or memory file is opened or modified.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import cast

import pytest
from core.agents.memory_access import PersonalityMemoryAccess
from core.character_learning import CharacterLearning, ReadOnlyCharacterLearning
from core.character_memory_view import CharacterMemoryView
from core.learning_events import KIND_KNOWLEDGE, LearningEvent
from core.learning_isolation import LearningAccessError
from core.learning_store import LearningStore, LearningStoreError
from core.long_term_memory import LongTermMemory
from core.memory_management import ReadOnlyMemory
from core.pattern_learning import LearnedProcedure
from core.storage_registry import StorageRegistry
from core.trusted_identity import issue_trusted_actor
from core.trusted_identity_bootstrap import trusted_test_issuer


def _event(owner: str, target: str) -> LearningEvent:
    return LearningEvent(kind=KIND_KNOWLEDGE, target=target, owner=owner)


def _procedure(owner: str, name: str) -> LearnedProcedure:
    return LearnedProcedure(
        procedure_id=f"procedure:{owner}:{name}",
        name=name,
        owner=owner,
    )


def _stores(tmp_path: Path) -> tuple[LearningStore, LearningStore]:
    registry = StorageRegistry(data_root=tmp_path)
    registry.ensure_root("learning")
    return (
        LearningStore("jarvis", registry.learning_path("jarvis"), storage_registry=registry),
        LearningStore("vision", registry.learning_path("vision"), storage_registry=registry),
    )


def test_owner_can_restore_own_backup(tmp_path: Path) -> None:
    jarvis, _ = _stores(tmp_path)
    jarvis.record_event(_event("jarvis", "own fact"))
    backup = tmp_path / "jarvis-backup.db"

    assert jarvis.backup(backup).ok
    jarvis.record_event(_event("jarvis", "later fact"))
    report = jarvis.restore(backup)

    assert report.ok
    assert [event.target for event in jarvis.events()[0]] == ["own fact"]


def test_cross_owner_restore_is_rejected_without_changing_destination(tmp_path: Path) -> None:
    jarvis, vision = _stores(tmp_path)
    jarvis.record_event(_event("jarvis", "jarvis secret"))
    vision.record_event(_event("vision", "vision secret"))
    backup = tmp_path / "jarvis-backup.db"
    assert jarvis.backup(backup).ok

    before = [event.target for event in vision.events()[0]]
    report = vision.restore(backup)

    assert not report.ok
    assert "another owner" in report.message
    assert [event.target for event in vision.events()[0]] == before == ["vision secret"]


def test_mixed_owner_backup_is_rejected(tmp_path: Path) -> None:
    jarvis, _ = _stores(tmp_path)
    jarvis.record_event(_event("jarvis", "own fact"))
    backup = tmp_path / "mixed.db"
    assert jarvis.backup(backup).ok

    with sqlite3.connect(backup) as connection:
        foreign = _event("vision", "foreign fact")
        connection.execute(
            "INSERT INTO learning_events("
            "event_id, kind, owner, target, source, outcome, applied, version, created_at, payload"
            ") VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                foreign.event_id,
                foreign.kind,
                foreign.owner,
                foreign.target,
                foreign.source,
                foreign.outcome,
                0,
                "",
                foreign.created_at.isoformat(),
                json.dumps(foreign.to_primitive()),
            ),
        )
        connection.commit()

    report = jarvis.restore(backup)

    assert not report.ok
    assert "another owner" in report.message
    assert [event.target for event in jarvis.events()[0]] == ["own fact"]


def test_backup_without_owner_metadata_is_rejected(tmp_path: Path) -> None:
    jarvis, _ = _stores(tmp_path)
    jarvis.record_event(_event("jarvis", "own fact"))
    backup = tmp_path / "ownerless.db"
    assert jarvis.backup(backup).ok

    with sqlite3.connect(backup) as connection:
        connection.execute("DELETE FROM meta WHERE key='store_owner'")
        connection.commit()

    report = jarvis.restore(backup)

    assert not report.ok
    assert "owner metadata" in report.message
    assert [event.target for event in jarvis.events()[0]] == ["own fact"]


def test_foreign_owner_events_are_not_returned_or_counted(tmp_path: Path) -> None:
    jarvis, _ = _stores(tmp_path)
    jarvis.record_event(_event("jarvis", "own"))
    with sqlite3.connect(jarvis.path) as connection:
        foreign = _event("vision", "foreign event")
        connection.execute(
            "INSERT INTO learning_events("
            "event_id, kind, owner, target, source, outcome, applied, version, created_at, payload"
            ") VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                foreign.event_id,
                foreign.kind,
                foreign.owner,
                foreign.target,
                foreign.source,
                foreign.outcome,
                0,
                "",
                foreign.created_at.isoformat(),
                json.dumps(foreign.to_primitive()),
            ),
        )
        connection.commit()

    events, report = jarvis.events()
    assert [event.target for event in events] == ["own"]
    assert report.skipped == 1
    assert jarvis.count() == 1
    assert jarvis.counts_by_kind()[KIND_KNOWLEDGE] == 1
    assert not jarvis.backup(tmp_path / "mixed-events.db").ok


def test_foreign_owner_learning_items_are_not_saved_or_exposed(tmp_path: Path) -> None:
    jarvis, _ = _stores(tmp_path)
    jarvis.save_item(_procedure("jarvis", "own"))
    with pytest.raises(LearningStoreError):
        jarvis.save_item(_procedure("vision", "foreign"))

    with sqlite3.connect(jarvis.path) as connection:
        foreign = _procedure("vision", "direct")
        connection.execute(
            "INSERT INTO learned_items("
            "item_id, kind, owner, status, version, created_at, updated_at, payload"
            ") VALUES(?,?,?,?,?,?,?,?)",
            (
                foreign.item_id,
                foreign.kind,
                foreign.owner,
                foreign.status,
                str(foreign.version),
                datetime.now(UTC).isoformat(),
                datetime.now(UTC).isoformat(),
                json.dumps(foreign.to_primitive()),
            ),
        )
        connection.commit()

    items, _ = jarvis.items()
    assert [item["name"] for item in items] == ["own"]
    assert jarvis.count_items() == 1
    assert jarvis.get_item("procedure:vision:direct") is None
    assert not jarvis.backup(tmp_path / "mixed-items.db").ok


def test_cross_owner_memory_is_read_only(tmp_path: Path) -> None:
    owner = PersonalityMemoryAccess("jarvis", data_root=tmp_path)
    own_memory = owner.memory_for("jarvis")
    own_memory.capture("jarvis memory", kind="episodic")

    main = PersonalityMemoryAccess("fayd_al_ruh", data_root=tmp_path)
    shared = main.memory_for("jarvis")

    assert isinstance(shared, ReadOnlyMemory)
    assert not hasattr(shared, "capture")
    assert not hasattr(shared, "correct")
    assert not hasattr(shared, "archive")
    assert not hasattr(shared, "verify")
    assert shared.count() == own_memory.count()
    assert shared.touch([record.record_id for record in shared.page(limit=10)[0]]) == 0
    assert shared.count() == own_memory.count()
    with pytest.raises(LearningAccessError):
        main.memory_for("natasha")


def test_owner_keeps_its_own_writable_memory(tmp_path: Path) -> None:
    access = PersonalityMemoryAccess("jarvis", data_root=tmp_path)
    memory = access.memory_for("jarvis")

    record = memory.capture("owner may write", kind="episodic")

    assert record.owner == "jarvis"
    assert memory.count() == 1


def test_cross_owner_learning_is_read_only(tmp_path: Path) -> None:
    owner = PersonalityMemoryAccess("jarvis", data_root=tmp_path)
    own_learning = owner.learning_for("jarvis")
    assert own_learning.add_fact("jarvis fact")

    main = PersonalityMemoryAccess("fayd_al_ruh", data_root=tmp_path)
    shared = main.learning_for("jarvis")

    assert isinstance(shared, ReadOnlyCharacterLearning)
    assert shared.facts() == ("jarvis fact",)
    assert not hasattr(shared, "record")
    assert not hasattr(shared, "add_fact")
    assert not hasattr(shared, "remember")
    assert not hasattr(shared, "forget_fact")
    assert not hasattr(shared, "clear")
    with pytest.raises(LearningAccessError):
        main.learning_for("natasha")


def test_owner_keeps_its_own_writable_learning(tmp_path: Path) -> None:
    access = PersonalityMemoryAccess("jarvis", data_root=tmp_path)
    learning = access.learning_for("jarvis")

    assert isinstance(learning, CharacterLearning)
    assert learning.add_fact("owner may write")
    assert learning.facts() == ("owner may write",)


def test_pruning_is_owner_only_and_preview_is_allowed(tmp_path: Path) -> None:
    learning = CharacterLearning("jarvis", root=tmp_path)
    assert learning.add_fact("faded fact")
    future = datetime.now(UTC) + timedelta(days=3650)

    owner_view = CharacterMemoryView("jarvis", root=tmp_path, reader="jarvis")
    assert owner_view.prune_faded(floor=0.5, now=future) == ("faded fact",)

    main_view = CharacterMemoryView("jarvis", root=tmp_path, reader="fayd_al_ruh")
    assert main_view.prune_faded(floor=0.5, now=future) == ("faded fact",)
    with pytest.raises(LearningAccessError):
        main_view.prune_faded(floor=0.5, now=future, apply=True)
    assert learning.facts() == ("faded fact",)

    denied_view = CharacterMemoryView("jarvis", root=tmp_path, reader="ultron")
    assert denied_view.prune_faded(floor=0.5, now=future) == ()
    assert learning.facts() == ("faded fact",)

    assert owner_view.prune_faded(floor=0.5, now=future, apply=True) == ("faded fact",)
    assert CharacterLearning("jarvis", root=tmp_path).facts() == ()


def test_cli_pruning_refuses_an_environment_claimed_owner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import cli.characters as characters_cli

    monkeypatch.setenv("FAYD_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("FAYD_ACTING_OWNER", "jarvis")
    learning = CharacterLearning("jarvis")
    assert learning.add_fact("faded fact")
    learning.record.fact_ages["faded fact"] = (
        datetime.now(UTC) - timedelta(days=4000)
    ).isoformat()
    learning._save(merge=False)

    code = characters_cli.main(["decay", "jarvis", "--apply", "--floor", "0.5"])

    assert code == 4
    assert CharacterLearning("jarvis").facts() == ("faded fact",)


def test_cli_cross_owner_pruning_is_denied_without_changing_data(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import cli.characters as characters_cli

    monkeypatch.setenv("FAYD_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("FAYD_ACTING_OWNER", "fayd_al_ruh")
    learning = CharacterLearning("jarvis")
    assert learning.add_fact("faded fact")
    learning.record.fact_ages["faded fact"] = (
        datetime.now(UTC) - timedelta(days=4000)
    ).isoformat()
    learning._save(merge=False)

    code = characters_cli.main(["decay", "jarvis", "--apply", "--floor", "0.5"])

    assert code == 4
    assert CharacterLearning("jarvis").facts() == ("faded fact",)


# ---------------------------------------------------------------- R1-R2-A/B/E


def _legacy_store(store: LearningStore, path: Path) -> Path:
    """Make a marked backup, then strip its marker to simulate a legacy store."""
    assert store.backup(path).ok
    with sqlite3.connect(path) as connection:
        connection.execute("DELETE FROM meta WHERE key='store_owner'")
        connection.commit()
    return path


def test_unmarked_legacy_store_is_not_claimed_by_either_owner(tmp_path: Path) -> None:
    jarvis, _ = _stores(tmp_path)
    jarvis.record_event(_event("jarvis", "legacy fact"))
    legacy = _legacy_store(jarvis, tmp_path / "legacy.db")

    for owner in ("jarvis", "vision"):
        with pytest.raises(LearningStoreError):
            LearningStore(owner, legacy, allow_unmanaged_path=True)


def test_foreign_backup_cannot_replace_an_unmarked_destination(tmp_path: Path) -> None:
    jarvis, vision = _stores(tmp_path)
    vision.record_event(_event("vision", "vision keeps this"))
    backup = tmp_path / "jarvis.db"
    assert jarvis.backup(backup).ok

    # Remove the destination marker while its live object is still open. The
    # restore must validate the destination again, not trust its constructor.
    with sqlite3.connect(vision.path) as connection:
        connection.execute("DELETE FROM meta WHERE key='store_owner'")
        connection.commit()

    report = vision.restore(backup)

    assert not report.ok
    assert "owner" in report.message.lower()
    with sqlite3.connect(vision.path) as connection:
        rows = connection.execute("SELECT target FROM learning_events").fetchall()
    assert [row[0] for row in rows] == ["vision keeps this"]


def test_foreign_backup_cannot_replace_a_marked_destination(tmp_path: Path) -> None:
    jarvis, vision = _stores(tmp_path)
    jarvis.record_event(_event("jarvis", "jarvis secret"))
    vision.record_event(_event("vision", "vision secret"))
    backup = tmp_path / "jarvis.db"
    assert jarvis.backup(backup).ok

    report = vision.restore(backup)

    assert not report.ok
    assert [event.target for event in vision.events()[0]] == ["vision secret"]


def test_backup_and_copy_refuse_an_unmarked_destination(tmp_path: Path) -> None:
    jarvis, _ = _stores(tmp_path)
    jarvis.record_event(_event("jarvis", "own"))
    unmarked = _legacy_store(jarvis, tmp_path / "unmarked.db")
    before = unmarked.read_bytes()

    assert not jarvis.backup(unmarked).ok
    assert not jarvis.copy_to(unmarked).ok
    assert unmarked.read_bytes() == before


def test_copy_is_wal_safe_and_verifiable(tmp_path: Path) -> None:
    jarvis, _ = _stores(tmp_path)
    jarvis.record_event(_event("jarvis", "wal fact"))
    target = tmp_path / "copy.db"

    report = jarvis.copy_to(target)

    assert report.ok
    copied = LearningStore("jarvis", target, allow_unmanaged_path=True)
    assert [event.target for event in copied.events()[0]] == ["wal fact"]
    ok, message = copied.integrity_check()
    assert ok, message


def test_cross_owner_memory_facade_has_no_writable_internals(tmp_path: Path) -> None:
    owner = PersonalityMemoryAccess("jarvis", data_root=tmp_path)
    owner.memory_for("jarvis").capture("a memory", kind="episodic")
    shared = PersonalityMemoryAccess("fayd_al_ruh", data_root=tmp_path).memory_for("jarvis")

    assert not hasattr(shared, "_memory")
    assert not hasattr(shared, "_database")
    assert not hasattr(shared.database, "_database")
    assert not hasattr(shared.database, "save")
    assert not hasattr(shared, "capture")
    with pytest.raises(AttributeError):
        shared.database.save("not a record")  # type: ignore[attr-defined]
    assert shared.database.touch(["x"]) == 0


def test_both_registries_return_read_only_cross_owner_memory(tmp_path: Path) -> None:
    from core.memory_api import MemoryStoreRegistry
    from core.memory_management import PersonalityMemoryRegistry

    direct = PersonalityMemoryRegistry(data_root=tmp_path)
    cast(LongTermMemory, direct.owner_memory("jarvis", reader="jarvis")).capture(
        "direct fact", kind="episodic"
    )
    assert isinstance(direct.owner_memory("jarvis", reader="fayd_al_ruh"), ReadOnlyMemory)

    unified = MemoryStoreRegistry(data_root=tmp_path)
    cast(LongTermMemory, unified.owner_memory("jarvis", reader="jarvis")).capture(
        "unified fact", kind="episodic"
    )
    shared = unified.owner_memory("jarvis", reader="fayd_al_ruh")
    assert isinstance(shared, ReadOnlyMemory)
    assert not hasattr(shared, "_memory")


def test_cross_owner_learning_snapshot_has_no_root_or_writable_object(tmp_path: Path) -> None:
    owner = PersonalityMemoryAccess("jarvis", data_root=tmp_path)
    owner.learning_for("jarvis").add_fact("a fact")
    shared = PersonalityMemoryAccess("fayd_al_ruh", data_root=tmp_path).learning_for("jarvis")

    assert isinstance(shared, ReadOnlyCharacterLearning)
    assert not hasattr(shared, "_learning")
    assert not hasattr(shared, "root")
    assert not hasattr(shared, "record")
    assert not hasattr(shared, "_save")
    with pytest.raises(AttributeError):
        shared.add_fact("not allowed")  # type: ignore[attr-defined]


def test_direct_private_character_learning_is_refused_and_owner_path_works(
    tmp_path: Path,
) -> None:
    with pytest.raises(LearningAccessError):
        CharacterLearning("natasha", root=tmp_path)

    authority = issue_trusted_actor("natasha", source="test-owner-isolation", issuer=trusted_test_issuer())
    natasha = CharacterLearning(
        "natasha", root=tmp_path, reader="natasha", authority=authority
    )
    assert natasha.add_fact("her own fact")
    assert CharacterLearning(
        "natasha", root=tmp_path, reader="natasha", authority=authority
    ).facts() == ("her own fact",)


def test_memory_view_learning_helper_is_a_snapshot_and_pruning_stays_owner_only(
    tmp_path: Path,
) -> None:
    learning = CharacterLearning("jarvis", root=tmp_path, reader="jarvis")
    assert learning.add_fact("faded fact")
    future = datetime.now(UTC) + timedelta(days=3650)

    view = CharacterMemoryView("jarvis", root=tmp_path, reader="fayd_al_ruh")
    snapshot = view._learning()
    assert isinstance(snapshot, ReadOnlyCharacterLearning)
    assert not hasattr(snapshot, "root")
    assert not hasattr(snapshot, "forget_fact")
    assert view.prune_faded(floor=0.5, now=future) == ("faded fact",)
    with pytest.raises(LearningAccessError):
        view.prune_faded(floor=0.5, now=future, apply=True)


def test_foreign_payload_owner_is_rejected_on_ordinary_event_reads(tmp_path: Path) -> None:
    from core.learning_store import StoreIntegrityError

    jarvis, _ = _stores(tmp_path)
    jarvis.record_event(_event("jarvis", "own"))
    with sqlite3.connect(jarvis.path) as connection:
        event_id, payload = connection.execute(
            "SELECT event_id, payload FROM learning_events"
        ).fetchone()
        data = json.loads(payload)
        data["owner"] = "vision"
        connection.execute(
            "UPDATE learning_events SET payload=? WHERE event_id=?",
            (json.dumps(data), event_id),
        )
        connection.commit()

    with pytest.raises(StoreIntegrityError):
        jarvis.event(event_id)
    with pytest.raises(StoreIntegrityError):
        jarvis.events()


def test_foreign_payload_owner_is_rejected_on_ordinary_item_reads(tmp_path: Path) -> None:
    from core.learning_store import StoreIntegrityError

    jarvis, _ = _stores(tmp_path)
    jarvis.save_item(_procedure("jarvis", "own"))
    with sqlite3.connect(jarvis.path) as connection:
        item_id, payload = connection.execute(
            "SELECT item_id, payload FROM learned_items"
        ).fetchone()
        data = json.loads(payload)
        data["owner"] = "vision"
        connection.execute(
            "UPDATE learned_items SET payload=? WHERE item_id=?",
            (json.dumps(data), item_id),
        )
        connection.commit()

    with pytest.raises(StoreIntegrityError):
        jarvis.get_item(item_id)
    with pytest.raises(StoreIntegrityError):
        jarvis.items()


def test_owner_read_and_write_still_work_after_the_boundaries(tmp_path: Path) -> None:
    jarvis, _ = _stores(tmp_path)
    jarvis.record_event(_event("jarvis", "own"))
    jarvis.save_item(_procedure("jarvis", "own"))

    assert jarvis.count() == 1
    assert jarvis.count_items() == 1
    assert jarvis.get_item("procedure:jarvis:own") is not None
    assert jarvis.backup(tmp_path / "own-backup.db").ok


def test_rejected_restore_preserves_destination_bytes(tmp_path: Path) -> None:
    jarvis, vision = _stores(tmp_path)
    jarvis.record_event(_event("jarvis", "jarvis secret"))
    vision.record_event(_event("vision", "vision secret"))
    backup = tmp_path / "jarvis.db"
    assert jarvis.backup(backup).ok
    before = vision.path.read_bytes()

    assert not vision.restore(backup).ok
    assert vision.path.read_bytes() == before


# ---------------------------------------------------------------- R1-R2-D memory DB


def test_memory_database_has_an_immutable_owner_marker(tmp_path: Path) -> None:
    from core.memory_db import MEMORY_OWNER_KEY, MemoryDatabase, MemoryDatabaseError
    from core.memory_record import MemoryKind, MemoryRecord, make_memory_id

    registry = StorageRegistry(data_root=tmp_path)
    path = registry.memory_path("jarvis")
    database = MemoryDatabase(path, owner="jarvis", storage_registry=registry)
    record = MemoryRecord(
        record_id=make_memory_id(MemoryKind.SEMANTIC, "a fact", owner="jarvis"),
        kind=MemoryKind.SEMANTIC,
        content="a fact",
        owner="jarvis",
    )
    database.save(record)

    reopened = MemoryDatabase(path, owner="jarvis", storage_registry=registry)
    assert reopened.count() == 1
    with sqlite3.connect(path) as connection:
        marker = connection.execute(
            "SELECT value FROM meta WHERE key=?", (MEMORY_OWNER_KEY,)
        ).fetchone()
    assert marker == ("jarvis",)

    with sqlite3.connect(path) as connection:
        connection.execute("DELETE FROM meta WHERE key=?", (MEMORY_OWNER_KEY,))
        connection.commit()
    with pytest.raises(MemoryDatabaseError):
        MemoryDatabase(path, owner="jarvis", storage_registry=registry)


def test_memory_database_cross_owner_restore_is_refused(tmp_path: Path) -> None:
    from core.memory_db import MemoryDatabase
    from core.memory_record import MemoryKind, MemoryRecord, make_memory_id

    registry = StorageRegistry(data_root=tmp_path)
    jarvis = MemoryDatabase(
        registry.memory_path("jarvis"), owner="jarvis", storage_registry=registry
    )
    vision = MemoryDatabase(
        registry.memory_path("vision"), owner="vision", storage_registry=registry
    )
    jarvis.save(
        MemoryRecord(
            record_id=make_memory_id(MemoryKind.SEMANTIC, "secret", owner="jarvis"),
            kind=MemoryKind.SEMANTIC,
            content="secret",
            owner="jarvis",
        )
    )
    vision.save(
        MemoryRecord(
            record_id=make_memory_id(MemoryKind.SEMANTIC, "vision", owner="vision"),
            kind=MemoryKind.SEMANTIC,
            content="vision",
            owner="vision",
        )
    )
    backup = tmp_path / "jarvis-memory.db"
    assert jarvis.backup(backup).ok

    assert not vision.restore(backup).ok
    assert vision.count() == 1


def test_memory_database_foreign_payload_refuses_backup(tmp_path: Path) -> None:
    from core.memory_db import MemoryDatabase
    from core.memory_record import MemoryKind, MemoryRecord, make_memory_id

    registry = StorageRegistry(data_root=tmp_path)
    database = MemoryDatabase(
        registry.memory_path("jarvis"), owner="jarvis", storage_registry=registry
    )
    database.save(
        MemoryRecord(
            record_id=make_memory_id(MemoryKind.SEMANTIC, "own", owner="jarvis"),
            kind=MemoryKind.SEMANTIC,
            content="own",
            owner="jarvis",
        )
    )
    with sqlite3.connect(database.path) as connection:
        record_id, payload = connection.execute(
            "SELECT record_id, payload FROM memories"
        ).fetchone()
        data = json.loads(payload)
        data["owner"] = "vision"
        connection.execute(
            "UPDATE memories SET payload=? WHERE record_id=?",
            (json.dumps(data), record_id),
        )
        connection.commit()

    assert not database.backup(tmp_path / "mixed-memory.db").ok


def test_memory_database_foreign_rows_are_not_exposed_or_counted(tmp_path: Path) -> None:
    from core.memory_db import MemoryDatabase, MemoryDatabaseError
    from core.memory_record import MemoryKind, MemoryRecord, make_memory_id

    registry = StorageRegistry(data_root=tmp_path)
    database = MemoryDatabase(
        registry.memory_path("jarvis"), owner="jarvis", storage_registry=registry
    )
    own = MemoryRecord(
        record_id=make_memory_id(MemoryKind.SEMANTIC, "own", owner="jarvis"),
        kind=MemoryKind.SEMANTIC,
        content="own fact",
        owner="jarvis",
    )
    foreign = MemoryRecord(
        record_id=make_memory_id(MemoryKind.SEMANTIC, "foreign", owner="vision"),
        kind=MemoryKind.SEMANTIC,
        content="foreign secret",
        owner="vision",
    )
    database.save(own)
    with sqlite3.connect(database.path) as connection:
        connection.execute(
            "INSERT INTO memories("
            "record_id, kind, owner, source, verification, confidence, importance, "
            "created_at, access_count, archived, payload"
            ") VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (
                foreign.record_id,
                foreign.kind.value,
                foreign.owner,
                foreign.source,
                foreign.verification,
                foreign.confidence,
                foreign.importance,
                foreign.created_at.isoformat(),
                0,
                0,
                json.dumps(foreign.to_primitive()),
            ),
        )
        connection.executemany(
            "INSERT INTO memory_terms(record_id, term) VALUES(?,?)",
            [(foreign.record_id, term) for term in foreign.terms],
        )
        connection.commit()

    assert database.count() == 1
    assert database.counts_by_kind()[MemoryKind.SEMANTIC.value] == 1
    assert database.exists(foreign.record_id) is False
    assert database.search_terms(list(foreign.terms)) == []
    assert database.duplicates() == []
    assert [record.record_id for record in database.all_records()] == [own.record_id]
    with pytest.raises(MemoryDatabaseError):
        database.get(foreign.record_id)

    database.clear()
    assert database.count() == 0
    with sqlite3.connect(database.path) as connection:
        assert connection.execute(
            "SELECT COUNT(*) FROM memories WHERE owner='vision'"
        ).fetchone()[0] == 1


def test_memory_database_record_id_collision_across_owners_is_refused(tmp_path: Path) -> None:
    from core.memory_db import MemoryDatabase, MemoryDatabaseError
    from core.memory_record import MemoryKind, MemoryRecord, make_memory_id

    registry = StorageRegistry(data_root=tmp_path)
    database = MemoryDatabase(
        registry.memory_path("jarvis"), owner="jarvis", storage_registry=registry
    )
    record_id = make_memory_id(MemoryKind.SEMANTIC, "shared id", owner="jarvis")
    foreign = MemoryRecord(
        record_id=record_id,
        kind=MemoryKind.SEMANTIC,
        content="foreign",
        owner="vision",
    )
    with sqlite3.connect(database.path) as connection:
        connection.execute(
            "INSERT INTO memories("
            "record_id, kind, owner, source, verification, confidence, importance, "
            "created_at, access_count, archived, payload"
            ") VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (
                foreign.record_id,
                foreign.kind.value,
                foreign.owner,
                foreign.source,
                foreign.verification,
                foreign.confidence,
                foreign.importance,
                foreign.created_at.isoformat(),
                0,
                0,
                json.dumps(foreign.to_primitive()),
            ),
        )
        connection.commit()

    own = MemoryRecord(
        record_id=record_id,
        kind=MemoryKind.SEMANTIC,
        content="own",
        owner="jarvis",
    )
    with pytest.raises(MemoryDatabaseError):
        database.save(own)
    with sqlite3.connect(database.path) as connection:
        assert connection.execute(
            "SELECT owner FROM memories WHERE record_id=?", (record_id,)
        ).fetchone() == ("vision",)


def test_memory_database_corrupt_restore_preserves_destination_bytes(tmp_path: Path) -> None:
    from core.memory_db import MemoryDatabase
    from core.memory_record import MemoryKind, MemoryRecord, make_memory_id

    registry = StorageRegistry(data_root=tmp_path)
    database = MemoryDatabase(
        registry.memory_path("jarvis"), owner="jarvis", storage_registry=registry
    )
    database.save(
        MemoryRecord(
            record_id=make_memory_id(MemoryKind.SEMANTIC, "kept", owner="jarvis"),
            kind=MemoryKind.SEMANTIC,
            content="kept",
            owner="jarvis",
        )
    )
    corrupt = tmp_path / "corrupt-memory.db"
    corrupt.write_bytes(b"not a sqlite database")
    before = database.path.read_bytes()

    assert not database.restore(corrupt).ok
    assert database.path.read_bytes() == before
    assert database.count() == 1
