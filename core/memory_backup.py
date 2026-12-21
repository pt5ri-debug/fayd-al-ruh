"""Unified, cross-store backup inventory for one owner's durable memory.

The project deliberately keeps several physical stores: one SQLite database for
long-term memory, one for learning events/procedures, a small JSON document for a
character's facts and exchanges, and an append-only JSONL record store. They are
not merged here. This module adds the missing *inventory* over them: one
versioned manifest that names every component, its owner, format, schema version,
size, hash, and timestamp, so a restore can verify the whole set before replacing
any live file.

The manifest is intentionally explicit that a snapshot is **not atomic across
stores**. Each file is copied and hashed, and the manifest records the snapshot
window; a restore validates every component first, stages every replacement, and
keeps a verified pre-restore recovery point. A failure rolls every affected
component back, not just the one that failed.

No third-party dependency is used, no schema is changed, and no real data is
touched by the module's tests. A private owner (Natasha) requires the same
trusted capability as her memory stores.
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import shutil
import sqlite3
from contextlib import ExitStack
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from core.learning_isolation import (
    MAIN_MODEL_OWNER,
    LearningAccessError,
    assert_owner,
    owner_for,
)
from core.owner_file_lock import (
    OwnerFileLock,
    character_learning_lock_path,
    learning_store_lock_path,
    lock_path_is_managed,
)
from core.storage_registry import StoragePathError, StorageRegistry, _reject_symlink_path
from core.trusted_identity import TrustedActor, require_private_authority

#: Manifest/version identifiers. A newer manifest is refused rather than read.
BACKUP_FORMAT = "fayd-unified-memory-backup"
BACKUP_FORMAT_VERSION = 1
MANIFEST_NAME = "unified-backup-manifest.json"

#: Component store identities.
STORE_MEMORY = "memory"
STORE_LEARNING = "learning"
STORE_CHARACTER_LEARNING = "character_learning"
STORE_CHARACTER_RECORDS = "character_records"
_CHARACTER_FILE_STORES = frozenset({STORE_CHARACTER_LEARNING, STORE_CHARACTER_RECORDS})
STORE_AUDIT = "audit"

#: The role of each component. ``authoritative`` is the live source of truth;
#: ``derived`` can be rebuilt; ``optional`` may be absent; ``excluded`` is never
#: copied by policy.
ROLE_AUTHORITATIVE = "authoritative"
ROLE_DERIVED = "derived"
ROLE_OPTIONAL = "optional"
ROLE_EXCLUDED = "excluded_by_policy"

FORMAT_SQLITE = "sqlite"
FORMAT_JSON = "json"
FORMAT_JSONL = "jsonl"


class UnifiedBackupError(RuntimeError):
    """A unified backup or restore was refused or failed."""


@dataclass(frozen=True)
class BackupComponent:
    """One file in a unified backup manifest."""

    store: str
    owner: str
    path: str
    target: str
    format: str
    schema_version: int
    role: str
    sha256: str
    size: int
    modified_at: str
    required: bool = True

    def to_primitive(self) -> dict[str, Any]:
        return {
            "store": self.store,
            "owner": self.owner,
            "path": self.path,
            "target": self.target,
            "format": self.format,
            "schema_version": self.schema_version,
            "role": self.role,
            "sha256": self.sha256,
            "size": self.size,
            "modified_at": self.modified_at,
            "required": self.required,
        }

    @classmethod
    def from_primitive(cls, data: dict[str, Any]) -> BackupComponent:
        return cls(
            store=str(data["store"]),
            owner=str(data["owner"]),
            path=str(data["path"]),
            target=str(data["target"]),
            format=str(data["format"]),
            schema_version=int(data["schema_version"]),
            role=str(data["role"]),
            sha256=str(data["sha256"]),
            size=int(data["size"]),
            modified_at=str(data["modified_at"]),
            required=bool(data.get("required", True)),
        )


@dataclass(frozen=True)
class BackupManifest:
    """The versioned inventory of one owner's cross-store backup."""

    owner: str
    created_at: str
    snapshot_started: str
    snapshot_finished: str
    components: tuple[BackupComponent, ...]
    atomic: bool = False
    notes: tuple[str, ...] = ()
    format: str = BACKUP_FORMAT
    format_version: int = BACKUP_FORMAT_VERSION

    def to_primitive(self) -> dict[str, Any]:
        return {
            "format": self.format,
            "format_version": self.format_version,
            "owner": self.owner,
            "created_at": self.created_at,
            "snapshot_started": self.snapshot_started,
            "snapshot_finished": self.snapshot_finished,
            "atomic": self.atomic,
            "notes": list(self.notes),
            "components": [item.to_primitive() for item in self.components],
        }

    @classmethod
    def from_primitive(cls, data: dict[str, Any]) -> BackupManifest:
        if not isinstance(data, dict):
            raise UnifiedBackupError("The backup manifest is not an object.")
        if data.get("format") != BACKUP_FORMAT:
            raise UnifiedBackupError("The backup manifest has an unknown format.")
        if data.get("format_version") != BACKUP_FORMAT_VERSION:
            raise UnifiedBackupError("The backup manifest has an unsupported version.")
        owner = owner_for(str(data.get("owner") or ""))
        assert_owner(owner)
        components = data.get("components")
        if not isinstance(components, list) or not components:
            raise UnifiedBackupError("The backup manifest lists no components.")
        return cls(
            owner=owner,
            created_at=str(data.get("created_at") or ""),
            snapshot_started=str(data.get("snapshot_started") or ""),
            snapshot_finished=str(data.get("snapshot_finished") or ""),
            components=tuple(BackupComponent.from_primitive(item) for item in components),
            atomic=bool(data.get("atomic", False)),
            notes=tuple(str(note) for note in data.get("notes", ())),
            format=str(data["format"]),
            format_version=int(data["format_version"]),
        )


@dataclass(frozen=True)
class VerificationReport:
    """What a manifest verification actually proved, including warnings."""

    ok: bool
    owner: str
    path: str
    components: int = 0
    warnings: tuple[str, ...] = ()
    data_loss: bool = False
    message: str = ""

    def describe(self) -> str:
        state = "ok" if self.ok else "failed"
        return f"{state}: {self.message or 'verified'} ({self.path})"


@dataclass(frozen=True)
class BackupReport:
    """The outcome of a unified backup or restore."""

    ok: bool
    path: str
    owner: str
    components: int = 0
    recovery_path: str = ""
    warnings: tuple[str, ...] = ()
    data_loss: bool = False
    message: str = ""

    def describe(self) -> str:
        state = "ok" if self.ok else "failed"
        return f"{state}: {self.message} ({self.path})"


@dataclass(frozen=True)
class _SourceComponent:
    store: str
    source: Path
    target: str
    format: str
    role: str
    required: bool = True


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _safe_relative(value: str) -> str:
    if not value or "\x00" in value:
        raise UnifiedBackupError("A backup path is empty or invalid.")
    path = Path(value)
    if path.is_absolute() or any(part in {".", ".."} for part in path.parts):
        raise UnifiedBackupError("A backup path is unsafe.")
    return path.as_posix()


def _sqlite_schema(path: Path) -> int:
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        row = connection.execute(
            "SELECT value FROM meta WHERE key='schema_version'"
        ).fetchone()
        if row is None:
            raise UnifiedBackupError(f"{path} has no schema version.")
        return int(row[0])
    finally:
        connection.close()


def _sqlite_owner(path: Path) -> str:
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        for key in ("memory_owner", "store_owner"):
            row = connection.execute(
                "SELECT value FROM meta WHERE key=?", (key,)
            ).fetchone()
            if row is not None:
                return str(row[0])
        return ""
    finally:
        connection.close()


def _sqlite_integrity(path: Path) -> None:
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        row = connection.execute("PRAGMA integrity_check").fetchone()
        if row is None or str(row[0]).lower() != "ok":
            raise UnifiedBackupError(f"{path} failed its SQLite integrity check.")
    finally:
        connection.close()


def _copy_sqlite(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(f"file:{source}?mode=ro", uri=True) as origin:
        with sqlite3.connect(destination) as target:
            origin.backup(target)
            target.execute("PRAGMA journal_mode=DELETE")
    for suffix in ("-wal", "-shm"):
        destination.with_name(destination.name + suffix).unlink(missing_ok=True)
    _sqlite_integrity(destination)


def _copy_file(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


def _is_within(path: Path, root: Path) -> bool:
    try:
        path.resolve(strict=False).relative_to(root.resolve(strict=False))
        return True
    except ValueError:
        return False


def _relative_target(path: Path, root: Path, fallback: str) -> str:
    """The restore path a source occupies under this data root.

    Deriving it from the source itself (rather than rebuilding the convention)
    keeps a restore in the exact folder the owning store reads, including the
    owner-scoped ``learning/fayd_al_ruh/...`` layout.
    """
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return fallback


def _reject_link(path: Path) -> None:
    try:
        _reject_symlink_path(path)
    except StoragePathError as error:
        raise UnifiedBackupError("A backup path contains a symlink.") from error
    if path.is_symlink() or (path.is_file() and path.stat().st_nlink > 1):
        raise UnifiedBackupError("A backup path is a symbolic or hard link.")


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise UnifiedBackupError(f"{path} is not valid JSON.") from error


def _verify_jsonl(path: Path) -> tuple[bool, tuple[str, ...]]:
    """Parse every complete JSONL line; report an incomplete trailing record."""
    warnings: list[str] = []
    partial = False
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as error:
        raise UnifiedBackupError(f"{path} could not be read.") from error
    for index, line in enumerate(lines):
        if not line.strip():
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError as error:
            if index == len(lines) - 1:
                partial = True
                warnings.append(
                    f"{path.name} has an incomplete trailing record; "
                    "the complete records were preserved."
                )
                break
            raise UnifiedBackupError(f"{path} has an invalid JSONL record.") from error
        if not isinstance(value, dict):
            raise UnifiedBackupError(f"{path} has a non-object JSONL record.")
    return partial, tuple(warnings)


class UnifiedBackupService:
    """Create, verify, and restore one owner's cross-store backup."""

    def __init__(
        self,
        root: str | Path | None = None,
        *,
        authority: TrustedActor | None = None,
        storage_registry: StorageRegistry | None = None,
    ) -> None:
        self.root = Path(root) if root is not None else Path("data")
        self._storage = storage_registry or StorageRegistry(data_root=self.root)
        self._authority = authority

    # ------------------------------------------------------------ ownership

    def _owner(self, owner: str) -> str:
        resolved = owner_for(owner)
        assert_owner(resolved)
        require_private_authority(
            resolved, self._authority, operation="opening unified backup"
        )
        return resolved

    # -------------------------------------------------------------- sources

    def _sources(self, owner: str) -> tuple[_SourceComponent, ...]:
        sources: list[_SourceComponent] = []
        memory = self._storage.memory_path(owner)
        if memory.is_file():
            sources.append(
                _SourceComponent(
                    STORE_MEMORY,
                    memory,
                    _relative_target(memory, self.root, f"memory/{owner}/memory.sqlite3"),
                    FORMAT_SQLITE,
                    ROLE_AUTHORITATIVE,
                )
            )
        learning = self._storage.learning_dir(owner) / "learning.sqlite3"
        if learning.is_file():
            sources.append(
                _SourceComponent(
                    STORE_LEARNING,
                    learning,
                    _relative_target(
                        learning, self.root, f"learning/{owner}/learning.sqlite3"
                    ),
                    FORMAT_SQLITE,
                    ROLE_AUTHORITATIVE,
                )
            )
        character_learning = (
            self._storage.character_learning_root() / "character_learning" / f"{owner}.json"
        )
        if character_learning.is_file():
            sources.append(
                _SourceComponent(
                    STORE_CHARACTER_LEARNING,
                    character_learning,
                    _relative_target(
                        character_learning,
                        self.root,
                        f"characters/learning/character_learning/{owner}.json",
                    ),
                    FORMAT_JSON,
                    ROLE_AUTHORITATIVE,
                )
            )
        records_dir = self._storage.learning_dir(owner)
        for name, role in (("records.jsonl", ROLE_AUTHORITATIVE), ("stats.json", ROLE_OPTIONAL)):
            path = records_dir / name
            if path.is_file():
                relative_dir = "main" if owner == MAIN_MODEL_OWNER else f"characters/{owner}"
                sources.append(
                    _SourceComponent(
                        STORE_CHARACTER_RECORDS,
                        path,
                        _relative_target(
                            path,
                            self.root,
                            f"learning/fayd_al_ruh/{relative_dir}/{name}",
                        ),
                        FORMAT_JSONL if name.endswith(".jsonl") else FORMAT_JSON,
                        role,
                        required=name == "records.jsonl",
                    )
                )
        # The learning audit is shared by every owner, so it is included only
        # in the main model's own backup. A character backup must not carry
        # another owner's audit trail (mixed-owner sets are refused).
        if owner == MAIN_MODEL_OWNER:
            audit = self._storage.learning_audit_dir() / "learning-audit.jsonl"
            if audit.is_file():
                sources.append(
                    _SourceComponent(
                        STORE_AUDIT,
                        audit,
                        _relative_target(
                            audit,
                            self.root,
                            "learning/fayd_al_ruh/audit/learning-audit.jsonl",
                        ),
                        FORMAT_JSONL,
                        ROLE_OPTIONAL,
                        required=False,
                    )
                )
        return tuple(sources)

    def _owner_file_locks(
        self,
        owner: str,
        *,
        base: Path | None = None,
    ) -> tuple[Path, Path]:
        """The two character-learning sidecars for ``owner``, in a fixed order."""
        registry = self._storage if base is None else StorageRegistry(data_root=base)
        character_root = registry.character_learning_root()
        character_lock = lock_path_is_managed(
            character_learning_lock_path(character_root, owner),
            root=character_root,
            storage_registry=registry,
        )
        learning_root = registry.learning_dir(owner)
        records_lock = lock_path_is_managed(
            learning_store_lock_path(learning_root),
            root=learning_root,
            storage_registry=registry,
        )
        return character_lock, records_lock

    def _enter_owner_file_locks(
        self,
        stack: ExitStack,
        owner: str,
        *,
        base: Path | None = None,
    ) -> None:
        for lock_path in self._owner_file_locks(owner, base=base):
            stack.enter_context(OwnerFileLock(lock_path))

    # --------------------------------------------------------------- backup

    def backup(
        self,
        owner: str,
        destination: str | Path,
    ) -> BackupReport:
        """Copy every existing owner component into a new verified backup."""
        resolved = self._owner(owner)
        target = Path(destination)
        if target.exists():
            raise UnifiedBackupError(
                "The backup destination already exists; refusing to overwrite it."
            )
        lock_stack = ExitStack()
        try:
            sources = self._sources(resolved)
            if not sources:
                raise UnifiedBackupError(f"There is nothing to back up for {resolved!r}.")
            if any(source.store in _CHARACTER_FILE_STORES for source in sources):
                self._enter_owner_file_locks(lock_stack, resolved)
            started = _now()
            target.mkdir(parents=True, exist_ok=False)
            try:
                components: list[BackupComponent] = []
                for source in sources:
                    _reject_link(source.source)
                    if not _is_within(source.source, self.root):
                        raise UnifiedBackupError("A source path escapes the data root.")
                    destination_path = target / _safe_relative(source.target)
                    if source.format == FORMAT_SQLITE:
                        _copy_sqlite(source.source, destination_path)
                        schema = _sqlite_schema(destination_path)
                        marker = _sqlite_owner(destination_path)
                        if marker not in ("", resolved):
                            raise UnifiedBackupError(
                                f"{source.store} belongs to another owner."
                            )
                    else:
                        _copy_file(source.source, destination_path)
                        schema = 1
                    components.append(
                        BackupComponent(
                            store=source.store,
                            owner=resolved,
                            path=_safe_relative(source.target),
                            target=_safe_relative(source.target),
                            format=source.format,
                            schema_version=schema,
                            role=source.role,
                            sha256=_sha256(destination_path),
                            size=destination_path.stat().st_size,
                            modified_at=datetime.fromtimestamp(
                                source.source.stat().st_mtime, UTC
                            ).isoformat(),
                            required=source.required,
                        )
                    )
                finished = _now()
                manifest = BackupManifest(
                    owner=resolved,
                    created_at=finished,
                    snapshot_started=started,
                    snapshot_finished=finished,
                    components=tuple(components),
                    atomic=False,
                    notes=(
                        "The snapshot is not atomic across stores; each component was "
                        "copied and hashed during the recorded snapshot window.",
                    ),
                )
                _write_manifest(target / MANIFEST_NAME, manifest)
                verification = self.verify(target, owner=resolved)
                if not verification.ok:
                    raise UnifiedBackupError(verification.message)
            except Exception:
                shutil.rmtree(target, ignore_errors=True)
                raise
            return BackupReport(
                ok=True,
                path=str(target),
                owner=resolved,
                components=len(components),
                warnings=verification.warnings,
                data_loss=verification.data_loss,
                message="copied and verified every available component",
            )
        finally:
            lock_stack.close()

    # --------------------------------------------------------------- verify

    def verify(self, source: str | Path, *, owner: str | None = None) -> VerificationReport:
        """Verify every component before any live file is considered for restore."""
        origin = Path(source)
        if not origin.is_dir():
            return VerificationReport(
                False,
                owner_for(owner) if owner else "",
                str(origin),
                message="backup is not a directory",
            )
        manifest_path = origin / MANIFEST_NAME
        if not manifest_path.is_file() or manifest_path.is_symlink():
            return VerificationReport(
                False, "", str(origin), message="backup has no verified manifest"
            )
        try:
            _reject_link(manifest_path)
            raw_manifest = _read_json(manifest_path)
            # Authorize from the raw owner before parsing the component list: a
            # caller without Natasha's capability must not learn her file names
            # or hashes from an error path.
            candidate_owner = owner_for(str(raw_manifest.get("owner") or ""))
            resolved = self._owner(candidate_owner)
            manifest = BackupManifest.from_primitive(raw_manifest)
            if owner is not None and owner_for(owner) != resolved:
                raise UnifiedBackupError("The backup belongs to a different owner.")
            expected: set[str] = set()
            warnings: list[str] = []
            data_loss = False
            for component in manifest.components:
                if component.owner != resolved:
                    raise UnifiedBackupError("The backup mixes more than one owner.")
                relative = _safe_relative(component.path)
                if relative in expected:
                    raise UnifiedBackupError("The manifest lists a path twice.")
                expected.add(relative)
                path = origin / relative
                _reject_link(path)
                if not path.is_file():
                    raise UnifiedBackupError(f"A manifest file is missing: {relative}")
                if path.stat().st_size != component.size:
                    raise UnifiedBackupError(
                        f"A manifest file has the wrong size: {relative}"
                    )
                if _sha256(path) != component.sha256:
                    raise UnifiedBackupError(
                        f"A manifest file failed its hash check: {relative}"
                    )
                if component.format == FORMAT_SQLITE:
                    _sqlite_integrity(path)
                    if _sqlite_schema(path) != component.schema_version:
                        raise UnifiedBackupError(
                            f"A SQLite component has the wrong schema: {relative}"
                        )
                    marker = _sqlite_owner(path)
                    if marker and marker != resolved:
                        raise UnifiedBackupError(
                            f"A SQLite component belongs to another owner: {relative}"
                        )
                elif component.format == FORMAT_JSON:
                    if not isinstance(_read_json(path), dict):
                        raise UnifiedBackupError(
                            f"A JSON component is not an object: {relative}"
                        )
                elif component.format == FORMAT_JSONL:
                    partial, jsonl_warnings = _verify_jsonl(path)
                    warnings.extend(jsonl_warnings)
                    data_loss = data_loss or partial
                else:
                    raise UnifiedBackupError(
                        f"Unknown component format: {component.format}"
                    )
            actual = {
                path.relative_to(origin).as_posix()
                for path in origin.rglob("*")
                if path.is_file() and path.name != MANIFEST_NAME
            }
            if actual != expected:
                missing = expected - actual
                extra = actual - expected
                raise UnifiedBackupError(
                    f"The backup file set is not exact (missing={sorted(missing)}, "
                    f"extra={sorted(extra)})."
                )
        except (
            UnifiedBackupError,
            LearningAccessError,
            OSError,
            sqlite3.Error,
            ValueError,
        ) as error:
            return VerificationReport(False, owner or "", str(origin), message=str(error))
        return VerificationReport(
            True,
            resolved,
            str(origin),
            len(manifest.components),
            tuple(warnings),
            data_loss,
            "all components verified",
        )

    # -------------------------------------------------------------- restore

    def restore(
        self,
        source: str | Path,
        *,
        target_root: str | Path | None = None,
        owner: str | None = None,
    ) -> BackupReport:
        """Validate the whole backup, stage every file, then replace live files.

        No live file is touched until every candidate has passed its manifest,
        hash, size, SQLite, JSON, and JSONL checks. A pre-restore recovery point
        is written first; a failure restores every affected component from it.
        """
        origin = Path(source)
        verification = self.verify(origin, owner=owner)
        if not verification.ok:
            return BackupReport(
                False, str(origin), verification.owner, message=verification.message
            )
        manifest = BackupManifest.from_primitive(_read_json(origin / MANIFEST_NAME))
        resolved = self._owner(manifest.owner)
        target_base = Path(target_root) if target_root is not None else self.root
        target_base.mkdir(parents=True, exist_ok=True)
        token = secrets.token_hex(8)
        stage = target_base / f".unified-restore-{token}"
        recovery = target_base / f".unified-pre-restore-{token}"
        replacements: list[tuple[Path, Path, bool, Path | None]] = []
        lock_stack = ExitStack()
        try:
            if any(
                component.store in _CHARACTER_FILE_STORES
                for component in manifest.components
            ):
                self._enter_owner_file_locks(lock_stack, resolved, base=target_base)
            try:
                stage.mkdir(parents=True, exist_ok=False)
                for component in manifest.components:
                    relative = _safe_relative(component.target)
                    source_path = origin / _safe_relative(component.path)
                    staged = stage / relative
                    _copy_file(source_path, staged)
                    if _sha256(staged) != component.sha256:
                        raise UnifiedBackupError(
                            f"A staged file failed its hash check: {relative}"
                        )
                    if component.format == FORMAT_SQLITE:
                        _sqlite_integrity(staged)
                    elif component.format == FORMAT_JSON:
                        if not isinstance(_read_json(staged), dict):
                            raise UnifiedBackupError(
                                f"A staged JSON file is not an object: {relative}"
                            )
                    elif component.format == FORMAT_JSONL:
                        _verify_jsonl(staged)
                # Every candidate is staged and verified. Only now touch live data.
                recovery.mkdir(parents=True, exist_ok=False)
                for component in manifest.components:
                    relative = _safe_relative(component.target)
                    target = target_base / relative
                    if not _is_within(target, target_base):
                        raise UnifiedBackupError(
                            "A restore target escapes the target root."
                        )
                    existed = target.exists()
                    saved: Path | None = None
                    if existed:
                        saved = recovery / relative
                        _copy_file(target, saved)
                    replacements.append((stage / relative, target, existed, saved))
                for staged, target, _existed, _saved in replacements:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    os.replace(staged, target)
                    if target.suffix == ".sqlite3":
                        for suffix in ("-wal", "-shm"):
                            target.with_name(target.name + suffix).unlink(missing_ok=True)
                _write_manifest(recovery / MANIFEST_NAME, manifest)
            except Exception as error:
                # Roll back every component that may have been replaced.
                for _staged, target, existed, saved in reversed(replacements):
                    try:
                        if existed and saved is not None and saved.exists():
                            target.parent.mkdir(parents=True, exist_ok=True)
                            _copy_file(saved, target)
                        elif not existed:
                            target.unlink(missing_ok=True)
                    except OSError:
                        pass
                shutil.rmtree(stage, ignore_errors=True)
                return BackupReport(
                    False,
                    str(origin),
                    resolved,
                    recovery_path=str(recovery),
                    message=f"restore failed and was rolled back: {error}",
                )
            shutil.rmtree(stage, ignore_errors=True)
            return BackupReport(
                ok=True,
                path=str(origin),
                owner=resolved,
                components=len(manifest.components),
                recovery_path=str(recovery),
                warnings=verification.warnings,
                data_loss=verification.data_loss,
                message="staged, validated, and restored every component",
            )
        finally:
            lock_stack.close()

    def rollback(
        self, recovery: str | Path, *, target_root: str | Path | None = None
    ) -> BackupReport:
        """Restore the pre-restore recovery point written by :meth:`restore`."""
        origin = Path(recovery)
        manifest_path = origin / MANIFEST_NAME
        if not manifest_path.is_file():
            raise UnifiedBackupError("The recovery point has no manifest.")
        raw_manifest = _read_json(manifest_path)
        candidate_owner = owner_for(str(raw_manifest.get("owner") or ""))
        resolved = self._owner(candidate_owner)
        manifest = BackupManifest.from_primitive(raw_manifest)
        base = Path(target_root) if target_root is not None else self.root
        lock_stack = ExitStack()
        try:
            if any(
                component.store in _CHARACTER_FILE_STORES
                for component in manifest.components
            ):
                self._enter_owner_file_locks(lock_stack, resolved, base=base)
            for component in manifest.components:
                relative = _safe_relative(component.target)
                saved = origin / relative
                if not saved.is_file():
                    continue
                target = base / relative
                if not _is_within(target, base):
                    raise UnifiedBackupError(
                        "A recovery target escapes the target root."
                    )
                _copy_file(saved, target)
            return BackupReport(
                True,
                str(origin),
                resolved,
                len(manifest.components),
                message="recovery point restored",
            )
        finally:
            lock_stack.close()


def _write_manifest(path: Path, manifest: BackupManifest) -> None:
    temporary = path.with_name(f".{path.name}.{secrets.token_hex(8)}.tmp")
    try:
        temporary.write_text(
            json.dumps(manifest.to_primitive(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


__all__ = [
    "BACKUP_FORMAT",
    "BACKUP_FORMAT_VERSION",
    "MANIFEST_NAME",
    "BackupComponent",
    "BackupManifest",
    "BackupReport",
    "UnifiedBackupError",
    "UnifiedBackupService",
    "VerificationReport",
]
