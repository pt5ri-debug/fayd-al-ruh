"""Phase 5A-R4: trusted identity, owner isolation, restore integrity, paths."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

import pytest

from core.character_learning import CharacterLearning
from core.character_learning_store import (
    CharacterLearningStore,
    ReadOnlyCharacterLearningStore,
)
from core.learning_isolation import LearningAccessError
from core.learning_store import LearningStore, LearningStoreError
from core.memory_api import MemorySession, open_session
from core.memory_db import MemoryDatabase, MemoryDatabaseError
from core.memory_record import MemoryKind, MemoryRecord
from core.storage_registry import StoragePathError, StorageRegistry
from core.trusted_identity import issue_trusted_actor
from core.trusted_identity_bootstrap import trusted_test_issuer
from gui.maintenance import (
    BACKUP_FORMAT,
    BACKUP_MANIFEST,
    STORE_MEMORY,
    MaintenanceService,
)


def _record(owner: str, record_id: str, content: str) -> MemoryRecord:
    return MemoryRecord(
        record_id=record_id,
        kind=MemoryKind.SEMANTIC,
        content=content,
        owner=owner,
    )


# ---------------------------------------------------------------- identity


def test_ownerless_memory_construction_is_refused_without_creating_a_file(
    tmp_path: Path,
) -> None:
    path = tmp_path / "unowned.sqlite3"
    with pytest.raises(MemoryDatabaseError):
        MemoryDatabase(path)
    assert not path.exists()


def test_existing_unmarked_memory_is_not_claimed_by_an_ownerless_open(
    tmp_path: Path,
) -> None:
    path = tmp_path / "legacy.sqlite3"
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)")
        connection.commit()
    with pytest.raises(MemoryDatabaseError):
        MemoryDatabase(path)
    with sqlite3.connect(path) as connection:
        assert connection.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='table'"
        ).fetchone()[0] == 1


def test_ownerless_learning_store_construction_is_refused(tmp_path: Path) -> None:
    with pytest.raises(LearningStoreError):
        LearningStore("", tmp_path / "learning.sqlite3")


def test_a_bound_session_cannot_expose_its_registry_or_change_reader(
    tmp_path: Path,
) -> None:
    session = open_session("jarvis", data_root=tmp_path)
    assert isinstance(session, MemorySession)
    assert not hasattr(session, "registry")
    assert session.actor == "jarvis"
    with pytest.raises(LearningAccessError):
        session._registry.owner_memory("jarvis", reader="fayd_al_ruh")


def test_main_reads_a_shareable_store_as_a_snapshot_and_natasha_is_refused(
    tmp_path: Path,
) -> None:
    jarvis = open_session("jarvis", data_root=tmp_path)
    jarvis._registry.owner_memory("jarvis", reader="jarvis").capture(
        "jarvis memory", importance=0.5
    )
    main = open_session("fayd_al_ruh", data_root=tmp_path)
    shared = main._registry.owner_memory("jarvis", reader=None)
    assert shared.__class__.__name__ == "ReadOnlyMemory"
    assert shared.count() == 1
    with pytest.raises(LearningAccessError):
        main._registry.owner_memory("natasha", reader=None)


# --------------------------------------------------------- character stores


def test_private_character_store_refuses_a_cross_owner_reader(tmp_path: Path) -> None:
    # The owner may open its own store; another identity may not, and an omitted
    # reader on ``read_for`` is not inferred from the requested owner.
    authority = issue_trusted_actor("natasha", source="test-security-r4", issuer=trusted_test_issuer())
    assert isinstance(
        CharacterLearningStore(
            "natasha", root=tmp_path, reader="natasha", authority=authority
        ),
        CharacterLearningStore,
    )
    with pytest.raises(LearningAccessError):
        CharacterLearningStore(
            "natasha", root=tmp_path, reader="fayd_al_ruh", authority=authority
        )
    with pytest.raises(LearningAccessError):
        CharacterLearning.read_for("natasha", root=tmp_path, authority=authority)
    with pytest.raises(LearningAccessError):
        CharacterLearningStore("natasha", root=tmp_path, reader="natasha")


def test_cross_owner_read_requires_an_explicit_actor(tmp_path: Path) -> None:
    with pytest.raises(LearningAccessError):
        CharacterLearningStore.read_for("jarvis", root=tmp_path)
    with pytest.raises(LearningAccessError):
        CharacterLearning.read_for("jarvis", root=tmp_path)


def test_permitted_cross_owner_read_is_read_only_and_owner_read_is_writable(
    tmp_path: Path,
) -> None:
    owner = CharacterLearningStore("jarvis", root=tmp_path, reader="jarvis")
    assert not isinstance(owner, ReadOnlyCharacterLearningStore)
    shared = CharacterLearningStore.read_for(
        "jarvis", root=tmp_path, reader="fayd_al_ruh"
    )
    assert isinstance(shared, ReadOnlyCharacterLearningStore)


def test_a_cross_owner_read_does_not_create_or_rewrite_the_store(
    tmp_path: Path,
) -> None:
    shared = CharacterLearningStore.read_for(
        "jarvis", root=tmp_path, reader="fayd_al_ruh"
    )
    assert isinstance(shared, ReadOnlyCharacterLearningStore)
    assert shared.all() == ()
    assert not (tmp_path / "learning").exists()


# ------------------------------------------------------------ restore paths


def _manifest(origin: Path, owner: str) -> None:
    files = [
        {
            "path": path.relative_to(origin).as_posix(),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "size": path.stat().st_size,
        }
        for path in sorted(origin.rglob("*"))
        if path.is_file() and path.name != BACKUP_MANIFEST
    ]
    (origin / BACKUP_MANIFEST).write_text(
        json.dumps(
            {
                "format": BACKUP_FORMAT,
                "store": STORE_MEMORY,
                "owner": owner,
                "files": files,
            }
        ),
        encoding="utf-8",
    )


def test_restore_refuses_a_manifested_foreign_owner_row_and_keeps_the_store(
    tmp_path: Path,
) -> None:
    registry = StorageRegistry(data_root=tmp_path)
    path = registry.memory_path("jarvis")
    database = MemoryDatabase(path, owner="jarvis", storage_registry=registry)
    database.save(_record("jarvis", "own", "own fact"))

    backup = tmp_path / "foreign-backup"
    backup.mkdir()
    sqlite3.connect(backup / "memory.sqlite3").close()
    with sqlite3.connect(path) as source, sqlite3.connect(
        backup / "memory.sqlite3"
    ) as destination:
        source.backup(destination)
    with sqlite3.connect(backup / "memory.sqlite3") as connection:
        connection.execute("UPDATE memories SET owner='vision' WHERE record_id='own'")
        connection.commit()
    _manifest(backup, "jarvis")

    service = MaintenanceService(tmp_path, owner="jarvis")
    result = service.restore(STORE_MEMORY, backup)
    assert result.ok is False
    assert "another owner" in result.message
    assert database.count() == 1


def test_backup_refuses_a_store_with_a_foreign_row(tmp_path: Path) -> None:
    registry = StorageRegistry(data_root=tmp_path)
    path = registry.memory_path("jarvis")
    database = MemoryDatabase(path, owner="jarvis", storage_registry=registry)
    database.save(_record("jarvis", "own", "own fact"))
    with sqlite3.connect(path) as connection:
        connection.execute("UPDATE memories SET owner='vision'")
        connection.commit()
    service = MaintenanceService(tmp_path, owner="jarvis")
    result = service.backup(STORE_MEMORY, destination=tmp_path / "backup")
    assert result.ok is False
    assert "another owner" in result.message


def test_auxiliary_path_rejects_an_intermediate_symlink(tmp_path: Path) -> None:
    root = tmp_path / "data"
    outside = tmp_path / "outside"
    root.mkdir()
    outside.mkdir()
    link = root / "link"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("symlinks are not available on this platform")
    registry = StorageRegistry(data_root=root)
    with pytest.raises(StoragePathError):
        registry.validate_auxiliary_path(link / "backup.sqlite3")
