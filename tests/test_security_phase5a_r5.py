"""Phase 5A-R5: trusted authority, audit privacy, knowledge privacy, backup."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from core.character_knowledge import CharacterKnowledge, character_knowledge_dir
from core.character_learning import CharacterLearning
from core.character_learning_store import CharacterLearningStore
from core.learning_audit import (
    EVENT_DENIED,
    EVENT_MEMORY_MUTATION,
    LearningAudit,
)
from core.learning_isolation import LearningAccessError
from core.learning_records import LearningRecord
from core.learning_store import LearningStore
from core.memory_api import open_session
from core.memory_backup import (
    MANIFEST_NAME,
    UnifiedBackupError,
    UnifiedBackupService,
)
from core.memory_db import MemoryDatabase
from core.memory_record import MemoryKind, MemoryRecord
from core.storage_registry import StorageRegistry
from core.trusted_identity import (
    TrustedActor,
    TrustedAuthority,
    TrustedIdentityError,
    TrustedIssuer,
    issue_trusted_actor,
    require_private_authority,
    verify_trusted_actor,
)
from core.trusted_identity_bootstrap import trusted_test_issuer


def _auth(owner: str) -> TrustedActor:
    return issue_trusted_actor(owner, source="test-r5", issuer=trusted_test_issuer())


# --------------------------------------------------------------- authority


def test_private_capability_requires_the_trusted_test_issuer() -> None:
    with pytest.raises(TrustedIdentityError):
        issue_trusted_actor("natasha")
    with pytest.raises(TrustedIdentityError):
        issue_trusted_actor("natasha", issuer=TrustedIssuer(TrustedAuthority()))
    with pytest.raises(TrustedIdentityError):
        require_private_authority(
            "natasha", TrustedActor(actor="natasha", capability="forged")
        )
    assert verify_trusted_actor(_auth("natasha")) is True
    assert verify_trusted_actor(TrustedAuthority().issue("natasha")) is False


def test_capability_is_bound_to_its_actor() -> None:
    natasha = _auth("natasha")
    require_private_authority("natasha", natasha)
    with pytest.raises(TrustedIdentityError):
        require_private_authority("natasha", _auth("hakeem"))


def test_public_owner_behavior_is_unchanged() -> None:
    require_private_authority("jarvis", None)
    assert issue_trusted_actor("jarvis").actor == "jarvis"


def test_memory_session_requires_a_private_capability(tmp_path: Path) -> None:
    with pytest.raises(TrustedIdentityError):
        open_session("natasha", data_root=tmp_path)
    session = open_session("natasha", data_root=tmp_path, authority=_auth("natasha"))
    assert session.actor == "natasha"
    main = open_session("fayd_al_ruh", data_root=tmp_path)
    with pytest.raises(LearningAccessError):
        main._registry.owner_memory("natasha", reader=None)


# ------------------------------------------------------------- audit privacy


def _audit(tmp_path: Path) -> LearningAudit:
    audit = LearningAudit(root=tmp_path / "learning" / "fayd_al_ruh" / "audit")
    audit.log(
        EVENT_MEMORY_MUTATION,
        actor="natasha",
        owner="natasha",
        detail="private detail",
        record_id="private-record",
    )
    audit.log(
        EVENT_DENIED,
        actor="fayd_al_ruh",
        owner="natasha",
        detail="denied private detail",
        record_id="denied-record",
    )
    return audit


def test_direct_session_audit_applies_the_api_privacy_rules(tmp_path: Path) -> None:
    audit = _audit(tmp_path)
    main = open_session("fayd_al_ruh", data_root=tmp_path, audit=audit)
    events = main.audit_events(limit=10)
    assert events
    assert all(event.record_id == "" for event in events)
    assert all(event.detail == "activity in a private store" for event in events)
    natasha = open_session("natasha", data_root=tmp_path, audit=audit, authority=_auth("natasha"))
    own = natasha.audit_events(limit=10)
    assert {event.record_id for event in own} == {"private-record", "denied-record"}


def test_audit_pagination_cannot_bypass_the_filter(tmp_path: Path) -> None:
    audit = _audit(tmp_path)
    main = open_session("fayd_al_ruh", data_root=tmp_path, audit=audit)
    one = main.audit_events(limit=1)
    assert len(one) == 1
    assert one[0].record_id == ""
    assert one[0].detail == "activity in a private store"


# --------------------------------------------------------- knowledge privacy


def test_natasha_knowledge_requires_a_capability_and_creates_no_path(
    tmp_path: Path,
) -> None:
    with pytest.raises(TrustedIdentityError):
        CharacterKnowledge("natasha", root=tmp_path)
    with pytest.raises(TrustedIdentityError):
        character_knowledge_dir("natasha", root=tmp_path)
    assert not (tmp_path / "characters" / "natasha").exists()

    knowledge = CharacterKnowledge("natasha", root=tmp_path, authority=_auth("natasha"))
    assert knowledge.owner == "natasha"
    with pytest.raises(LearningAccessError):
        CharacterKnowledge(
            "natasha", root=tmp_path, reader="fayd_al_ruh", authority=_auth("natasha")
        )


def test_public_character_knowledge_is_unchanged(tmp_path: Path) -> None:
    knowledge = CharacterKnowledge("hakeem", root=tmp_path)
    assert knowledge.owner == "hakeem"
    assert knowledge.available is False


def test_character_training_corpus_excludes_natasha() -> None:
    from ml.llm.corpus import _permitted_corpus_keys

    assert "natasha" not in _permitted_corpus_keys(["natasha", "jarvis"])


# ------------------------------------------------------------- backup engine


def _build_owner(root: Path, owner: str) -> None:
    root.mkdir(parents=True, exist_ok=True)
    registry = StorageRegistry(data_root=root)
    memory = MemoryDatabase(
        registry.memory_path(owner),
        owner=owner,
        storage_registry=registry,
        authority=_auth(owner),
    )
    memory.save(
        MemoryRecord(
            record_id=f"mem:{owner}",
            kind=MemoryKind.SEMANTIC,
            content=f"{owner} memory",
            owner=owner,
        )
    )
    learning = LearningStore(
        owner,
        registry.learning_path(owner),
        storage_registry=registry,
        authority=_auth(owner),
    )
    learning.close()
    character = CharacterLearning(owner, root=root, reader=owner, authority=_auth(owner))
    character.add_fact(f"{owner} fact")
    records = CharacterLearningStore(owner, root=root, reader=owner, authority=_auth(owner))
    records.append(
        LearningRecord(
            record_id=f"record:{owner}",
            owner=owner,
            source_type="user",
            source_reference="test",
            question="q",
            answer="a",
            knowledge=f"{owner} knowledge",
        )
    )
    audit = LearningAudit(root=root / "learning" / "fayd_al_ruh" / "audit")
    audit.log(EVENT_MEMORY_MUTATION, actor=owner, owner=owner, detail="test")


def _manifest(backup: Path) -> dict:
    return json.loads((backup / MANIFEST_NAME).read_text(encoding="utf-8"))


def test_full_synthetic_backup_has_exact_manifest_and_hashes(tmp_path: Path) -> None:
    root = tmp_path / "data"
    _build_owner(root, "fayd_al_ruh")
    service = UnifiedBackupService(root)
    report = service.backup("fayd_al_ruh", root / "backup")
    assert report.ok
    manifest = _manifest(root / "backup")
    assert manifest["atomic"] is False
    assert manifest["snapshot_started"] <= manifest["snapshot_finished"]
    assert len(manifest["components"]) == 6
    assert {item["store"] for item in manifest["components"]} == {
        "memory",
        "learning",
        "character_learning",
        "character_records",
        "audit",
    }
    for item in manifest["components"]:
        path = root / "backup" / item["path"]
        assert path.is_file()
        assert path.stat().st_size == item["size"]
        import hashlib

        assert hashlib.sha256(path.read_bytes()).hexdigest() == item["sha256"]


def test_verify_rejects_missing_extra_and_modified_files(tmp_path: Path) -> None:
    root = tmp_path / "data"
    _build_owner(root, "jarvis")
    service = UnifiedBackupService(root)
    service.backup("jarvis", root / "backup")
    backup = root / "backup"
    assert service.verify(backup, owner="jarvis").ok

    memory = next((backup / "memory" / "jarvis").glob("*.sqlite3"))
    memory.write_bytes(memory.read_bytes() + b"tamper")
    assert service.verify(backup, owner="jarvis").ok is False


def test_restore_to_a_separate_root_reproduces_the_records(tmp_path: Path) -> None:
    root = tmp_path / "data"
    _build_owner(root, "jarvis")
    service = UnifiedBackupService(root)
    service.backup("jarvis", root / "backup")
    target = tmp_path / "restored"
    report = service.restore(root / "backup", target_root=target, owner="jarvis")
    assert report.ok
    restored = MemoryDatabase(
        target / "memory" / "jarvis" / "memory.sqlite3",
        owner="jarvis",
        storage_registry=StorageRegistry(data_root=target),
    )
    assert restored.count() == 1
    assert (target / "characters" / "learning" / "character_learning" / "jarvis.json").is_file()
    assert (target / "learning" / "fayd_al_ruh" / "characters" / "jarvis" / "learning.sqlite3").is_file()


def test_natasha_backup_and_restore_require_her_capability(tmp_path: Path) -> None:
    root = tmp_path / "data"
    _build_owner(root, "natasha")
    with pytest.raises(TrustedIdentityError):
        UnifiedBackupService(root).backup("natasha", root / "backup")
    service = UnifiedBackupService(root, authority=_auth("natasha"))
    assert service.backup("natasha", root / "backup").ok
    other = UnifiedBackupService(root, authority=_auth("jarvis"))
    assert other.verify(root / "backup", owner="jarvis").ok is False
    assert other.restore(root / "backup", target_root=tmp_path / "x", owner="jarvis").ok is False


def test_mixed_owner_component_is_rejected(tmp_path: Path) -> None:
    root = tmp_path / "data"
    _build_owner(root, "jarvis")
    service = UnifiedBackupService(root)
    service.backup("jarvis", root / "backup")
    manifest = _manifest(root / "backup")
    manifest["components"][0]["owner"] = "vision"
    (root / "backup" / MANIFEST_NAME).write_text(json.dumps(manifest), encoding="utf-8")
    assert service.verify(root / "backup", owner="jarvis").ok is False


def test_backup_never_overwrites_an_existing_directory(tmp_path: Path) -> None:
    root = tmp_path / "data"
    _build_owner(root, "jarvis")
    service = UnifiedBackupService(root)
    (root / "backup").mkdir()
    with pytest.raises(UnifiedBackupError):
        service.backup("jarvis", root / "backup")


def test_failed_restore_rolls_back_every_component(tmp_path: Path, monkeypatch) -> None:
    root = tmp_path / "data"
    target = tmp_path / "target"
    _build_owner(root, "jarvis")
    _build_owner(target, "jarvis")
    service = UnifiedBackupService(root)
    service.backup("jarvis", root / "backup")
    before = (target / "memory" / "jarvis" / "memory.sqlite3").read_bytes()

    real_replace = os.replace

    def failing_replace(source, destination):
        if str(destination).endswith("learning.sqlite3"):
            raise OSError("simulated replacement failure")
        return real_replace(source, destination)

    monkeypatch.setattr("core.memory_backup.os.replace", failing_replace)
    report = service.restore(root / "backup", target_root=target, owner="jarvis")
    assert report.ok is False
    assert (target / "memory" / "jarvis" / "memory.sqlite3").read_bytes() == before


def test_jsonl_partial_tail_is_reported_as_data_loss(tmp_path: Path) -> None:
    root = tmp_path / "data"
    _build_owner(root, "jarvis")
    records = root / "learning" / "fayd_al_ruh" / "characters" / "jarvis" / "records.jsonl"
    records.write_text(records.read_text(encoding="utf-8") + '{"incomplete":', encoding="utf-8")
    service = UnifiedBackupService(root)
    service.backup("jarvis", root / "backup")
    report = service.verify(root / "backup", owner="jarvis")
    assert report.ok is True
    assert report.data_loss is True
    assert report.warnings


def test_verify_rejects_missing_and_extra_files(tmp_path: Path) -> None:
    root = tmp_path / "data"
    _build_owner(root, "jarvis")
    service = UnifiedBackupService(root)
    service.backup("jarvis", root / "backup")
    backup = root / "backup"
    manifest = _manifest(backup)
    missing = backup / manifest["components"][0]["path"]
    missing.unlink()
    assert service.verify(backup, owner="jarvis").ok is False

    service2 = UnifiedBackupService(root)
    service2.backup("jarvis", root / "backup2")
    (root / "backup2" / "unexpected.txt").write_text("extra", encoding="utf-8")
    assert service2.verify(root / "backup2", owner="jarvis").ok is False


def test_wrong_owner_backup_is_refused(tmp_path: Path) -> None:
    root = tmp_path / "data"
    _build_owner(root, "jarvis")
    service = UnifiedBackupService(root)
    service.backup("jarvis", root / "backup")
    assert service.verify(root / "backup", owner="vision").ok is False


def test_invalid_candidate_does_not_replace_live_data(tmp_path: Path) -> None:
    root = tmp_path / "data"
    target = tmp_path / "target"
    _build_owner(root, "jarvis")
    _build_owner(target, "jarvis")
    service = UnifiedBackupService(root)
    service.backup("jarvis", root / "backup")
    before = (target / "memory" / "jarvis" / "memory.sqlite3").read_bytes()
    memory = next((root / "backup" / "memory" / "jarvis").glob("*.sqlite3"))
    memory.write_bytes(memory.read_bytes() + b"tamper")
    report = service.restore(root / "backup", target_root=target, owner="jarvis")
    assert report.ok is False
    assert (target / "memory" / "jarvis" / "memory.sqlite3").read_bytes() == before


def test_interrupted_backup_preserves_the_previous_valid_backup(
    tmp_path: Path, monkeypatch
) -> None:
    root = tmp_path / "data"
    _build_owner(root, "jarvis")
    service = UnifiedBackupService(root)
    first = service.backup("jarvis", root / "backup")
    assert first.ok

    def failing_copy(source, destination):
        raise OSError("simulated interrupted copy")

    monkeypatch.setattr("core.memory_backup._copy_file", failing_copy)
    with pytest.raises(Exception):
        service.backup("jarvis", root / "backup2")
    assert not (root / "backup2").exists()
    assert service.verify(root / "backup", owner="jarvis").ok


def test_successful_restore_keeps_a_rollback_recovery_point(tmp_path: Path) -> None:
    root = tmp_path / "data"
    target = tmp_path / "target"
    _build_owner(root, "jarvis")
    _build_owner(target, "jarvis")
    service = UnifiedBackupService(root)
    service.backup("jarvis", root / "backup")
    report = service.restore(root / "backup", target_root=target, owner="jarvis")
    assert report.ok and report.recovery_path
    live = target / "memory" / "jarvis" / "memory.sqlite3"
    live.write_bytes(b"changed after restore")
    rolled = service.rollback(report.recovery_path, target_root=target)
    assert rolled.ok
    assert live.read_bytes() != b"changed after restore"


def test_natasha_knowledge_rejects_a_wrong_owner_capability_and_other_persona(
    tmp_path: Path,
) -> None:
    with pytest.raises(TrustedIdentityError):
        CharacterKnowledge("natasha", root=tmp_path, authority=_auth("hakeem"))
    with pytest.raises(LearningAccessError):
        CharacterKnowledge(
            "natasha", root=tmp_path, reader="hakeem", authority=_auth("natasha")
        )


def test_natasha_knowledge_is_not_copied_into_a_unified_backup(tmp_path: Path) -> None:
    root = tmp_path / "data"
    _build_owner(root, "natasha")
    knowledge_dir = character_knowledge_dir(
        "natasha", root=root, authority=_auth("natasha")
    )
    knowledge_dir.mkdir(parents=True)
    (knowledge_dir / "shard-00001.jsonl").write_text(
        '{"text": "private corpus"}\n', encoding="utf-8"
    )
    service = UnifiedBackupService(root, authority=_auth("natasha"))
    service.backup("natasha", root / "backup")
    manifest = _manifest(root / "backup")
    assert all("knowledge_base" not in item["path"] for item in manifest["components"])


def test_maintenance_service_exposes_the_unified_backup(tmp_path: Path) -> None:
    from gui.maintenance import MaintenanceService

    root = tmp_path / "data"
    _build_owner(root, "jarvis")
    service = MaintenanceService(root, owner="jarvis")
    report = service.unified_backup(destination=root / "backup")
    assert report.ok
    assert service.unified_verify(root / "backup", owner="jarvis").ok
