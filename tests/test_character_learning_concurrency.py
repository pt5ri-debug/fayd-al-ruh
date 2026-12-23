"""Cross-process and cross-thread coordination for character learning.

The tests use only temporary data roots and synthetic records.  They never touch
the project's real data folder, a production database, or Natasha's records.
"""

from __future__ import annotations

import json
import multiprocessing
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, cast

import pytest
from core.character_learning import CharacterLearning, CharacterLearningPersistenceError
from core.character_learning_store import CharacterLearningStore
from core.learning_isolation import LearningAccessError
from core.learning_records import LearningRecord
from core.memory_backup import UnifiedBackupService
from core.owner_file_lock import (
    OwnerFileLock,
    character_learning_lock_path,
    learning_store_lock_path,
)
from storage.json_store import JsonStore


class _SilentAudit:
    """A test audit sink: the audit is not the subject of these tests."""

    def log(self, *args, **kwargs):
        return None

    def log_denied(self, *args, **kwargs):
        return None


def _data_root(tmp_path: Path) -> Path:
    return tmp_path / "data"


def _add_facts_worker(root: str, owner: str, facts: tuple[str, ...]) -> None:
    learning = CharacterLearning(owner, root=root)
    for fact in facts:
        learning.add_fact(fact)


def _append_records_worker(root: str, owner: str, prefix: str, count: int) -> None:
    store = CharacterLearningStore(owner, root=Path(root), audit=cast(Any, _SilentAudit()))
    for index in range(count):
        store.append(
            LearningRecord(
                record_id=f"{prefix}-{index}",
                owner=owner,
                source_type="user",
                source_reference="concurrency-test",
                question=f"{prefix} question {index}",
                answer=f"{prefix} answer {index}",
                knowledge=f"{prefix} knowledge {index}",
            )
        )


def _mp_context():
    methods = multiprocessing.get_all_start_methods()
    return multiprocessing.get_context("fork" if "fork" in methods else "spawn")


def test_threads_updating_separate_instances_do_not_lose_json_facts(tmp_path: Path) -> None:
    root = _data_root(tmp_path)
    facts = tuple(f"thread fact {index}" for index in range(24))

    def add(fact: str) -> None:
        CharacterLearning("jarvis", root=root).add_fact(fact)

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(add, facts))

    stored = CharacterLearning("jarvis", root=root).facts()
    assert set(stored) == set(facts)


def test_threads_updating_one_instance_do_not_lose_json_facts(tmp_path: Path) -> None:
    root = _data_root(tmp_path)
    learning = CharacterLearning("jarvis", root=root)
    facts = tuple(f"shared fact {index}" for index in range(24))

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(learning.add_fact, facts))

    assert set(CharacterLearning("jarvis", root=root).facts()) == set(facts)


def test_processes_updating_the_same_json_record_do_not_lose_facts(tmp_path: Path) -> None:
    root = _data_root(tmp_path)
    facts = tuple(f"process fact {index}" for index in range(8))
    context = _mp_context()
    processes = [
        context.Process(target=_add_facts_worker, args=(str(root), "jarvis", (fact,)))
        for fact in facts
    ]
    for process in processes:
        process.start()
    for process in processes:
        process.join(timeout=60)
        assert process.exitcode == 0

    assert set(CharacterLearning("jarvis", root=root).facts()) == set(facts)


def test_concurrent_jsonl_appends_are_complete_and_parseable(tmp_path: Path) -> None:
    root = _data_root(tmp_path)
    context = _mp_context()
    processes = [
        context.Process(
            target=_append_records_worker,
            args=(str(root), "jarvis", f"writer-{index}", 8),
        )
        for index in range(4)
    ]
    for process in processes:
        process.start()
    for process in processes:
        process.join(timeout=60)
        assert process.exitcode == 0

    store = CharacterLearningStore("jarvis", root=root, audit=cast(Any, _SilentAudit()))
    records = store.all()
    assert len(records) == 32
    lines = store.records_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 32
    assert all(isinstance(json.loads(line), dict) for line in lines)
    assert {record.record_id for record in records} == {
        f"writer-{writer}-{index}" for writer in range(4) for index in range(8)
    }
    assert store.stats().total == 32


def test_readers_do_not_observe_partial_jsonl_records(tmp_path: Path) -> None:
    root = _data_root(tmp_path)
    writer = CharacterLearningStore("jarvis", root=root, audit=cast(Any, _SilentAudit()))
    reader = CharacterLearningStore("jarvis", root=root, audit=cast(Any, _SilentAudit()))
    writer.append(
        LearningRecord(
            record_id="seed",
            owner="jarvis",
            source_type="user",
            source_reference="seed",
            question="seed",
            answer="seed",
            knowledge="seed",
        )
    )
    failures: list[BaseException] = []

    def write_more() -> None:
        try:
            for index in range(40):
                writer.append(
                    LearningRecord(
                        record_id=f"live-{index}",
                        owner="jarvis",
                        source_type="user",
                        source_reference="live",
                        question=f"q{index}",
                        answer=f"a{index}",
                        knowledge=f"k{index}",
                    )
                )
        except BaseException as error:  # pragma: no cover - reported below
            failures.append(error)

    def read_while_writing() -> None:
        try:
            for _ in range(80):
                records = reader.recent(limit=200)
                assert all(record.owner == "jarvis" for record in records)
        except BaseException as error:  # pragma: no cover - reported below
            failures.append(error)

    writer_thread = threading.Thread(target=write_more)
    reader_thread = threading.Thread(target=read_while_writing)
    writer_thread.start()
    reader_thread.start()
    writer_thread.join(timeout=30)
    reader_thread.join(timeout=30)
    assert not failures
    assert len(CharacterLearningStore("jarvis", root=root, audit=cast(Any, _SilentAudit())).all()) == 41


def test_lock_is_released_after_an_exception(tmp_path: Path) -> None:
    path = tmp_path / "owner.lock"
    with pytest.raises(RuntimeError):
        with OwnerFileLock(path):
            raise RuntimeError("inside the lock")
    with OwnerFileLock(path):
        assert path.exists()


def test_failed_json_save_keeps_the_previous_valid_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _data_root(tmp_path)
    learning = CharacterLearning("jarvis", root=root)
    assert learning.add_fact("first fact")
    before = CharacterLearning("jarvis", root=root).facts()

    def fail_save(*args, **kwargs):
        raise OSError("simulated disk failure")

    monkeypatch.setattr(JsonStore, "save", fail_save)
    with pytest.raises(CharacterLearningPersistenceError):
        learning.add_fact("second fact")
    assert learning.facts() == before
    assert CharacterLearning("jarvis", root=root).facts() == before

    monkeypatch.undo()
    with OwnerFileLock(character_learning_lock_path(root / "characters" / "learning", "jarvis")):
        pass


def test_independent_owners_have_independent_locks(tmp_path: Path) -> None:
    root = _data_root(tmp_path)
    jarvis_lock = OwnerFileLock(
        character_learning_lock_path(root / "characters" / "learning", "jarvis")
    )
    vision_lock = OwnerFileLock(
        character_learning_lock_path(root / "characters" / "learning", "vision")
    )
    with jarvis_lock:
        with vision_lock:
            assert jarvis_lock.path != vision_lock.path


def test_natasha_private_records_remain_unreachable_to_the_main_model(tmp_path: Path) -> None:
    with pytest.raises(LearningAccessError):
        CharacterLearning.read_for(
            "natasha", root=_data_root(tmp_path), reader="fayd_al_ruh"
        )
    with pytest.raises(LearningAccessError):
        CharacterLearningStore.read_for(
            "natasha", root=_data_root(tmp_path), reader="fayd_al_ruh"
        )


def test_backup_and_restore_coordinate_with_active_json_writers(tmp_path: Path) -> None:
    root = _data_root(tmp_path)
    learning = CharacterLearning("jarvis", root=root)
    assert learning.add_fact("before backup")
    service = UnifiedBackupService(root)
    backup = tmp_path / "backup"
    failures: list[BaseException] = []

    def write_more() -> None:
        try:
            writer = CharacterLearning("jarvis", root=root)
            for index in range(30):
                writer.add_fact(f"live backup fact {index}")
        except BaseException as error:  # pragma: no cover - reported below
            failures.append(error)

    writer_thread = threading.Thread(target=write_more)
    writer_thread.start()
    report = service.backup("jarvis", backup)
    writer_thread.join(timeout=30)
    assert not failures
    assert report.ok
    stored = json.loads(
        (backup / "characters/learning/character_learning/jarvis.json").read_text(
            encoding="utf-8"
        )
    )
    assert "before backup" in stored["facts"]

    restore_root = tmp_path / "restore"
    assert CharacterLearning("jarvis", root=restore_root).add_fact("stale live fact")
    restore_failures: list[BaseException] = []

    def write_during_restore() -> None:
        try:
            writer = CharacterLearning("jarvis", root=restore_root)
            for index in range(20):
                writer.add_fact(f"restore live fact {index}")
        except BaseException as error:  # pragma: no cover - reported below
            restore_failures.append(error)

    restore_thread = threading.Thread(target=write_during_restore)
    restore_thread.start()
    restored = service.restore(backup, target_root=restore_root)
    restore_thread.join(timeout=30)
    assert not restore_failures
    assert restored.ok
    restored_facts = CharacterLearning("jarvis", root=restore_root).facts()
    assert "before backup" in restored_facts


def test_jsonl_lock_path_is_stable_and_inside_the_owner_folder(tmp_path: Path) -> None:
    root = _data_root(tmp_path)
    lock_path = learning_store_lock_path(root / "learning" / "jarvis")
    assert lock_path == root / "learning" / "jarvis" / ".learning-store.lock"
    with OwnerFileLock(lock_path):
        pass
    assert lock_path.exists()
