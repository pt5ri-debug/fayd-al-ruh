"""Phase 3-M.02: managed construction boundaries for memory stores.

These tests exercise the constructors production uses, not helper functions:
a managed store must resolve to the registry's exact owner path, an ordinary
caller cannot choose an arbitrary managed path, and the explicit isolated seam
remains available for tests and legacy recovery.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from core.learning_store import LearningStore
from core.long_term_memory import LongTermMemory
from core.memory_db import MemoryDatabase
from core.memory_management import PersonalityMemoryRegistry
from core.storage_registry import StoragePathError, StorageRegistry


def _registry(tmp_path: Path) -> StorageRegistry:
    return StorageRegistry(data_root=tmp_path / "data")


def test_learning_store_managed_construction_uses_the_registry(tmp_path: Path) -> None:
    registry = _registry(tmp_path)
    path = registry.learning_path("jarvis")
    store = LearningStore("jarvis", path, storage_registry=registry)

    assert path == (
        tmp_path / "data" / "learning" / "fayd_al_ruh" / "characters" / "jarvis"
        / "learning.sqlite3"
    )
    assert store.path == path
    assert store.storage_registry is registry
    assert store.count() == 0


def test_learning_store_default_construction_is_managed(tmp_path: Path) -> None:
    arbitrary = tmp_path / "arbitrary-learning.sqlite3"

    with pytest.raises(StoragePathError):
        LearningStore("jarvis", arbitrary)

    assert not arbitrary.exists()


def test_learning_store_registry_refuses_another_owners_path(tmp_path: Path) -> None:
    registry = _registry(tmp_path)
    with pytest.raises(StoragePathError):
        LearningStore(
            "jarvis", registry.learning_path("vision"), storage_registry=registry
        )


def test_learning_store_explicit_unmanaged_seam_is_isolated(tmp_path: Path) -> None:
    path = tmp_path / "isolated-learning.sqlite3"
    store = LearningStore("jarvis", path, allow_unmanaged_path=True)

    assert store.path == path
    assert store.storage_registry is None
    assert store.count() == 0


def test_memory_database_managed_construction_uses_the_registry(tmp_path: Path) -> None:
    registry = _registry(tmp_path)
    path = registry.memory_path("jarvis")
    database = MemoryDatabase(path, owner="jarvis", storage_registry=registry)

    assert database.path == path
    assert database.schema_version >= 1


def test_memory_database_refuses_an_arbitrary_managed_path(tmp_path: Path) -> None:
    arbitrary = tmp_path / "arbitrary-memory.sqlite3"

    with pytest.raises(StoragePathError):
        MemoryDatabase(arbitrary, owner="jarvis")

    assert not arbitrary.exists()


def test_memory_database_registry_refuses_another_owners_path(tmp_path: Path) -> None:
    registry = _registry(tmp_path)
    with pytest.raises(StoragePathError):
        MemoryDatabase(
            registry.memory_path("vision"), owner="jarvis", storage_registry=registry
        )


def test_memory_database_explicit_unmanaged_seam_is_isolated(tmp_path: Path) -> None:
    path = tmp_path / "isolated-memory.sqlite3"
    database = MemoryDatabase(path, owner="jarvis", allow_unmanaged_path=True)

    assert database.path == path
    assert database.schema_version >= 1


def test_production_memory_registry_resolves_managed_paths(tmp_path: Path) -> None:
    registry = _registry(tmp_path)
    personalities = PersonalityMemoryRegistry(
        data_root=tmp_path / "data", storage_registry=registry
    )
    memory = personalities.owner_memory("jarvis", reader="jarvis")

    assert isinstance(memory, LongTermMemory)
    assert memory.database.path == registry.memory_path("jarvis")
