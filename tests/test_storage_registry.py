"""Phase 5A: the storage registry, path security, and owner isolation."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import cast

import pytest
from core.learning_isolation import LearningAccessError
from core.learning_store import LearningStore
from core.long_term_memory import LongTermMemory
from core.memory_api import LegacyStoreAdapter, MemoryStoreRegistry, open_session
from core.memory_db import MemoryDatabase, MemoryDatabaseError
from core.memory_management import PersonalityMemoryRegistry
from core.memory_record import MemoryKind, MemoryRecord, make_memory_id
from core.storage_registry import (
    LEGACY_OWNERS,
    StoragePathError,
    StorageRegistry,
)
from core.trusted_identity import issue_trusted_actor
from core.trusted_identity_bootstrap import trusted_test_issuer


def _registry(tmp_path: Path) -> StorageRegistry:
    return StorageRegistry(data_root=tmp_path / "data")


# -- canonical resolution ---------------------------------------------------
def test_registry_resolves_the_canonical_owner_paths(tmp_path: Path) -> None:
    registry = _registry(tmp_path)
    root = tmp_path / "data"
    assert registry.memory_path("jarvis") == root / "memory" / "jarvis" / "memory.sqlite3"
    assert registry.memory_path("sources") == registry.memory_path("jarvis")
    assert registry.memory_path("model") == registry.memory_path("fayd_al_ruh")
    assert registry.learning_dir("jarvis") == (
        root / "learning" / "fayd_al_ruh" / "characters" / "jarvis"
    )
    assert registry.character_learning_root() == root / "characters" / "learning"
    assert registry.character_knowledge_dir("vision") == (
        root / "characters" / "vision" / "knowledge_base"
    )
    assert registry.learning_audit_dir() == root / "learning" / "fayd_al_ruh" / "audit"


def test_registry_construction_creates_no_directory(tmp_path: Path) -> None:
    root = tmp_path / "not-created"
    registry = StorageRegistry(data_root=root)
    assert registry.data_root == root
    assert not root.exists()
    registry.ensure_root("memory")
    assert (root / "memory").is_dir()


def test_unknown_storage_category_and_owner_are_refused(tmp_path: Path) -> None:
    registry = _registry(tmp_path)
    with pytest.raises(StoragePathError):
        registry.root("not-a-category")
    with pytest.raises(LearningAccessError):
        registry.memory_path("not-a-character")


def test_legacy_mappings_are_explicit_and_stable(tmp_path: Path) -> None:
    registry = _registry(tmp_path)
    root = tmp_path / "data"
    assert registry.legacy_path("companion") == root / "companion.db"
    assert registry.legacy_path("hakeem") == root / "hakeem.db"
    assert registry.legacy_path("romance") == root / "romance" / "romance.db"
    assert LEGACY_OWNERS == {
        "companion": "natasha",
        "hakeem": "hakeem",
        "romance": "fayd_al_ruh",
    }
    with pytest.raises(KeyError):
        registry.legacy_path("not-a-legacy-store")


def test_legacy_environment_override_is_registered(tmp_path: Path, monkeypatch) -> None:
    override = tmp_path / "custom" / "natasha.db"
    monkeypatch.setenv("FAYD_NATASHA_DB", str(override))
    registry = _registry(tmp_path)
    assert registry.legacy_path("companion") == override


# -- managed path enforcement ----------------------------------------------
def test_memory_database_requires_the_owner_path(tmp_path: Path) -> None:
    registry = _registry(tmp_path)
    jarvis = registry.memory_path("jarvis")
    vision = registry.memory_path("vision")
    assert MemoryDatabase(jarvis, owner="jarvis", storage_registry=registry).path == jarvis
    with pytest.raises(StoragePathError):
        MemoryDatabase(vision, owner="jarvis", storage_registry=registry)
    with pytest.raises(StoragePathError):
        registry.validate_memory_path("jarvis", vision)


def test_direct_owner_database_uses_the_default_registry(tmp_path: Path) -> None:
    # A direct constructor with an owner is not a quiet path bypass: the default
    # registry refuses a path that is not that owner's canonical memory file.
    with pytest.raises(StoragePathError):
        MemoryDatabase(tmp_path / "not-the-owner.sqlite3", owner="jarvis")


def test_memory_database_refuses_a_foreign_record(tmp_path: Path) -> None:
    registry = _registry(tmp_path)
    database = MemoryDatabase(
        registry.memory_path("jarvis"), owner="jarvis", storage_registry=registry
    )
    foreign = MemoryRecord(
        record_id=make_memory_id(MemoryKind.SEMANTIC, "foreign", owner="vision"),
        kind=MemoryKind.SEMANTIC,
        content="foreign",
        owner="vision",
    )
    with pytest.raises(MemoryDatabaseError):
        database.save(foreign)


def test_learning_store_requires_the_owner_path(tmp_path: Path) -> None:
    registry = _registry(tmp_path)
    jarvis = registry.learning_path("jarvis")
    vision = registry.learning_path("vision")
    assert LearningStore("jarvis", jarvis, storage_registry=registry).path == jarvis
    with pytest.raises(StoragePathError):
        LearningStore("jarvis", vision, storage_registry=registry)


def test_personality_registry_uses_the_same_paths(tmp_path: Path) -> None:
    registry = _registry(tmp_path)
    personalities = PersonalityMemoryRegistry(
        data_root=tmp_path / "data", storage_registry=registry
    )
    unified = MemoryStoreRegistry(data_root=tmp_path / "data", storage_registry=registry)
    assert personalities.db_path("jarvis") == registry.memory_path("jarvis")
    assert unified.memory_path("jarvis") == registry.memory_path("jarvis")
    assert unified.learning_path("jarvis") == registry.learning_dir("jarvis")


def test_legacy_store_resolvers_delegate_to_the_registry(tmp_path: Path) -> None:
    from core.learning_isolation import store_dir, store_dir_for

    registry = _registry(tmp_path)
    assert store_dir_for("jarvis", tmp_path / "data") == registry.learning_dir("jarvis")
    assert store_dir_for("model", tmp_path / "data") == registry.learning_dir("fayd_al_ruh")
    assert store_dir("jarvis") == StorageRegistry().learning_dir("jarvis")


def test_registry_owns_the_learning_layout_without_the_legacy_resolver(
    tmp_path: Path, monkeypatch
) -> None:
    from core.learning_isolation import store_dir_for

    legacy = store_dir_for

    def _must_not_be_called(*_args: object, **_kwargs: object) -> Path:
        raise AssertionError("StorageRegistry must own the learning layout")

    monkeypatch.setattr("core.learning_isolation.store_dir_for", _must_not_be_called)
    registry = _registry(tmp_path)
    assert registry.learning_dir("jarvis") == (
        tmp_path / "data" / "learning" / "fayd_al_ruh" / "characters" / "jarvis"
    )
    assert legacy("jarvis", tmp_path / "data") == registry.learning_dir("jarvis")


def test_character_learning_default_root_uses_the_registry(
    tmp_path: Path, monkeypatch
) -> None:
    from core.character_learning import CharacterLearning

    expected = tmp_path / "registry-owned" / "characters" / "learning"
    monkeypatch.setattr(StorageRegistry, "character_learning_root", lambda _self: expected)
    learning = CharacterLearning("jarvis", root=tmp_path)
    assert learning.root == expected


def test_character_learning_store_default_root_uses_the_registry(
    tmp_path: Path, monkeypatch
) -> None:
    from core.character_learning_store import CharacterLearningStore

    expected = tmp_path / "registry-owned" / "learning" / "jarvis"
    monkeypatch.setattr(
        StorageRegistry,
        "learning_dir",
        lambda _self, owner: expected if owner == "jarvis" else tmp_path / "other" / owner,
    )
    store = CharacterLearningStore("jarvis", root=tmp_path)
    assert store.root == expected


def test_unknown_owner_errors_do_not_disclose_a_path(tmp_path: Path) -> None:
    from core.learning_isolation import store_dir_for

    with pytest.raises(LearningAccessError) as error:
        store_dir_for("not-a-character", tmp_path)
    assert str(tmp_path) not in str(error.value)


def test_a_bound_registry_refuses_another_reader(tmp_path: Path) -> None:
    registry = MemoryStoreRegistry(data_root=tmp_path, actor="jarvis")
    with pytest.raises(LearningAccessError):
        registry.owner_memory("vision", reader="vision")
    with pytest.raises(LearningAccessError):
        registry.bind_actor("vision")


# -- path security ----------------------------------------------------------
def test_parent_traversal_and_absolute_escape_are_refused(tmp_path: Path) -> None:
    registry = _registry(tmp_path)
    owner_dir = registry.memory_dir("jarvis")
    with pytest.raises(StoragePathError):
        registry.validate_path(owner_dir / ".." / "vision" / "memory.sqlite3", root=owner_dir)
    with pytest.raises(StoragePathError):
        registry.validate_path(tmp_path / "outside.sqlite3", root=owner_dir)
    with pytest.raises(StoragePathError):
        registry.validate_memory_path("jarvis", tmp_path / "outside.sqlite3")


def test_symlink_escape_is_refused(tmp_path: Path) -> None:
    registry = _registry(tmp_path)
    owner_dir = registry.memory_dir("jarvis")
    owner_dir.mkdir(parents=True)
    outside = tmp_path / "outside.sqlite3"
    outside.write_text("not a database", encoding="utf-8")
    link = owner_dir / "escape.sqlite3"
    try:
        link.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks are not available on this platform")
    with pytest.raises(StoragePathError):
        registry.validate_path(link, root=owner_dir)


def test_invalid_components_are_refused(tmp_path: Path) -> None:
    registry = _registry(tmp_path)
    owner_dir = registry.memory_dir("jarvis")
    with pytest.raises(StoragePathError):
        registry.validate_path("", root=owner_dir)
    with pytest.raises(StoragePathError):
        registry.validate_path(owner_dir / "bad\x00name", root=owner_dir)
    with pytest.raises(StoragePathError):
        registry.learning_path("jarvis", "../memory.sqlite3")


def test_windows_drive_and_unc_paths_are_validated(tmp_path: Path) -> None:
    registry = _registry(tmp_path)
    registry.validate_windows_path(r"C:\data\jarvis\memory.sqlite3", r"C:\data")
    registry.validate_windows_path(
        r"\\server\share\data\jarvis\memory.sqlite3", r"\\server\share\data"
    )
    for path, root in (
        (r"C:\data2\memory.sqlite3", r"C:\data"),
        (r"D:\data\memory.sqlite3", r"C:\data"),
        (r"\\other\share\data\memory.sqlite3", r"\\server\share\data"),
        (r"C:\data\..\outside.sqlite3", r"C:\data"),
    ):
        with pytest.raises(StoragePathError):
            registry.validate_windows_path(path, root)


def test_temporary_paths_stay_under_an_approved_directory(tmp_path: Path) -> None:
    registry = _registry(tmp_path)
    owner_dir = registry.memory_dir("jarvis")
    temporary = registry.temporary_path(owner_dir)
    assert temporary.parent == owner_dir
    assert temporary.name.startswith(".fayd-")
    with pytest.raises(StoragePathError):
        registry.temporary_path(tmp_path / "outside")


# -- legacy adapters and isolation -----------------------------------------
def test_legacy_registry_adapter_refuses_an_unregistered_path(tmp_path: Path) -> None:
    registry = _registry(tmp_path)
    unified = MemoryStoreRegistry(data_root=tmp_path / "data", storage_registry=registry)
    with pytest.raises(StoragePathError):
        unified.legacy("companion", path=tmp_path / "fake-companion.db")
    with pytest.raises(StoragePathError):
        LegacyStoreAdapter(
            "companion",
            "natasha",
            tmp_path / "fake-companion.db",
            storage_registry=registry,
        )


def test_legacy_adapter_still_works_at_its_registered_path(tmp_path: Path) -> None:
    registry = _registry(tmp_path)
    companion = registry.legacy_path("companion")
    companion.parent.mkdir(parents=True)
    connection = sqlite3.connect(companion)
    connection.execute("CREATE TABLE companion_settings (key TEXT)")
    connection.execute("INSERT INTO companion_settings VALUES ('mood')")
    connection.commit()
    connection.close()

    unified = MemoryStoreRegistry(
        data_root=tmp_path / "data",
        storage_registry=registry,
        authority=issue_trusted_actor("natasha", source="test-storage-registry", issuer=trusted_test_issuer()),
    )
    adapter = unified.legacy("companion")
    assert adapter.stats(reader="natasha")["companion_settings"] == 1
    with pytest.raises(LearningAccessError):
        adapter.stats(reader="fayd_al_ruh")


def test_natasha_remains_private_and_shareable_reads_still_work(tmp_path: Path) -> None:
    vision = open_session("vision", data_root=tmp_path)
    record = vision.remember("vision knowledge", kind="semantic")
    vision.verify(record.record_id)

    main = open_session("fayd_al_ruh", data_root=tmp_path)
    assert main.recall("vision knowledge", owner="vision").count == 1
    with pytest.raises(LearningAccessError):
        main.recall("anything", owner="natasha")

    natasha = open_session(
        "natasha",
        data_root=tmp_path,
        authority=issue_trusted_actor("natasha", source="test-storage-registry", issuer=trusted_test_issuer()),
    )
    assert natasha.count() == 0
    with pytest.raises(LearningAccessError):
        natasha.recall("anything", owner="vision")


def test_memory_backup_cannot_target_another_owner(tmp_path: Path) -> None:
    registry = _registry(tmp_path)
    memory = cast(
        LongTermMemory,
        PersonalityMemoryRegistry(
            data_root=tmp_path / "data", storage_registry=registry
        ).owner_memory("jarvis", reader="jarvis"),
    )
    memory.capture("a fact")
    with pytest.raises(StoragePathError):
        memory.backup(registry.memory_path("vision"))
    report = memory.backup(tmp_path / "safe-backup.sqlite3")
    assert report.ok


def test_auxiliary_paths_reject_traversal(tmp_path: Path) -> None:
    registry = _registry(tmp_path)
    with pytest.raises(StoragePathError):
        registry.validate_auxiliary_path(tmp_path / ".." / "outside.sqlite3")
    with pytest.raises(StoragePathError):
        registry.validate_auxiliary_path("bad\x00name")
