"""The central storage registry and path-security boundary.

Phase 5A keeps the project's existing storage layout. It adds one policy above
that layout: every application storage path is resolved from a known category
and owner, then validated before it is used. A caller-supplied path can no longer
quietly point a managed store at another owner's file.

Nothing here creates, moves, renames, deletes, or migrates data. The registry
only resolves and validates the locations the project already uses.
"""

from __future__ import annotations

import ntpath
import os
import re
import secrets
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath

from core.paths import data_dir

CATEGORY_MEMORY = "memory"
CATEGORY_LEARNING = "learning"
CATEGORY_CHARACTERS = "characters"
CATEGORY_CHARACTER_LEARNING = "character_learning"
CATEGORY_CHARACTER_KNOWLEDGE = "character_knowledge"
CATEGORY_ROMANCE = "romance"
CATEGORY_WORKPLACE = "workplace"
CATEGORY_KNOWLEDGE_BASE = "knowledge_base"
CATEGORY_BACKUPS = "backups"
CATEGORY_LOCAL_API = "local_api"
CATEGORY_CONFIG = "config"
CATEGORY_TRAINING = "training"
CATEGORY_MODELS = "models"
CATEGORY_MODEL_DOWNLOADS = "model_downloads"

CATEGORIES: tuple[str, ...] = (
    CATEGORY_MEMORY,
    CATEGORY_LEARNING,
    CATEGORY_CHARACTERS,
    CATEGORY_CHARACTER_LEARNING,
    CATEGORY_CHARACTER_KNOWLEDGE,
    CATEGORY_ROMANCE,
    CATEGORY_WORKPLACE,
    CATEGORY_KNOWLEDGE_BASE,
    CATEGORY_BACKUPS,
    CATEGORY_LOCAL_API,
    CATEGORY_CONFIG,
    CATEGORY_TRAINING,
    CATEGORY_MODELS,
    CATEGORY_MODEL_DOWNLOADS,
)

OWNER_CATEGORIES: frozenset[str] = frozenset(
    {
        CATEGORY_MEMORY,
        CATEGORY_LEARNING,
        CATEGORY_CHARACTERS,
        CATEGORY_CHARACTER_KNOWLEDGE,
    }
)

_CATEGORY_DIRS: dict[str, tuple[str, ...]] = {
    CATEGORY_MEMORY: ("memory",),
    CATEGORY_LEARNING: ("learning",),
    CATEGORY_CHARACTERS: ("characters",),
    CATEGORY_CHARACTER_LEARNING: ("characters", "learning"),
    CATEGORY_CHARACTER_KNOWLEDGE: ("characters",),
    CATEGORY_ROMANCE: ("romance",),
    CATEGORY_WORKPLACE: ("workplace",),
    CATEGORY_KNOWLEDGE_BASE: ("knowledge_base",),
    CATEGORY_BACKUPS: ("backups",),
    CATEGORY_LOCAL_API: ("local_api",),
    CATEGORY_CONFIG: ("config",),
    CATEGORY_TRAINING: ("training",),
    CATEGORY_MODELS: ("models",),
    CATEGORY_MODEL_DOWNLOADS: ("model_downloads",),
}

MEMORY_DB_NAME = "memory.sqlite3"
LEARNING_DB_NAME = "learning.sqlite3"


@dataclass(frozen=True)
class LegacyStoreSpec:
    """An explicit, documented mapping for one legacy database."""

    name: str
    owner: str
    title: str
    relative: str
    env: str = ""


LEGACY_STORES: dict[str, LegacyStoreSpec] = {
    "companion": LegacyStoreSpec(
        "companion", "natasha", "Natasha's companion database", "companion.db", "FAYD_NATASHA_DB"
    ),
    "hakeem": LegacyStoreSpec(
        "hakeem", "hakeem", "Hakeem's scholar database", "hakeem.db", "FAYD_HAKEEM_DB"
    ),
    "romance": LegacyStoreSpec(
        "romance", "fayd_al_ruh", "Romance & Companion Studio database", "romance/romance.db"
    ),
}
LEGACY_OWNERS: dict[str, str] = {name: spec.owner for name, spec in LEGACY_STORES.items()}
LEGACY_TITLES: dict[str, str] = {name: spec.title for name, spec in LEGACY_STORES.items()}

_WINDOWS_ABSOLUTE = re.compile(r"^(?:[A-Za-z]:[\\/]|\\\\)")
_WINDOWS_DRIVE_RELATIVE = re.compile(r"^[A-Za-z]:")


class StoragePathError(ValueError):
    """A storage path could not be validated safely; fail closed."""


def _reject_unsafe(raw: Path, *, what: str) -> None:
    text = str(raw)
    if not text.strip():
        raise StoragePathError(f"The {what} path is empty.")
    if "\x00" in text:
        raise StoragePathError(f"The {what} path contains a NUL byte.")
    if ".." in raw.parts:
        raise StoragePathError(f"The {what} path contains a parent traversal.")
    if os.name != "nt" and (_WINDOWS_ABSOLUTE.match(text) or _WINDOWS_DRIVE_RELATIVE.match(text)):
        raise StoragePathError(
            f"The {what} path looks like a Windows path and cannot be validated here."
        )


def _simple_name(value: str, *, what: str) -> str:
    text = str(value).strip()
    if not text or text in {".", ".."}:
        raise StoragePathError(f"The {what} name is empty or reserved.")
    if "\x00" in text or "/" in text or "\\" in text or Path(text).name != text:
        raise StoragePathError(f"The {what} name must be one path component.")
    return text


def _within(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
    except ValueError:
        return False
    return True


def _reject_hardlink(path: Path, *, what: str) -> None:
    """Reject a managed *file* that has another directory entry (a hardlink).

    A hardlink makes the same inode reachable through a path the registry did not
    approve. Directories normally have multiple links and are not rejected here;
    the managed files this project opens are regular files. A platform that does
    not expose ``st_nlink`` simply cannot make this check, which is documented.
    """
    try:
        stat_result = path.stat()
    except OSError:
        return
    if path.is_file() and getattr(stat_result, "st_nlink", 1) > 1:
        raise StoragePathError(
            f"The {what} is a hardlink alias; managed files must have one directory entry."
        )


def _reject_symlink_path(path: Path) -> None:
    """Reject a symlink at any component of ``path`` itself.

    Checking only the final path or its immediate parent leaves an intermediate
    component free to redirect a backup outside the approved root.  Walk every
    component from the filesystem anchor so a path such as
    ``root/backups/link/sub/file`` is refused when ``link`` is a symlink.
    """
    raw = Path(path).expanduser()
    if not raw.is_absolute():
        raw = Path.cwd() / raw
    current = Path(raw.anchor)
    for part in raw.parts[1:]:
        if part in ("", "."):
            continue
        current = current / part
        if current.is_symlink():
            raise StoragePathError("The storage path contains a symlink component.")


def _reject_symlink_components(path: Path, *, root: Path) -> None:
    """Reject a symlink anywhere between the approved root and ``path``."""
    _reject_symlink_path(Path(root))
    _reject_symlink_path(Path(path))
    try:
        relative = path.relative_to(root)
    except ValueError:
        return
    current = root
    for part in relative.parts:
        current = current / part
        if current.is_symlink():
            raise StoragePathError("The storage path contains a symlink component.")



class StorageRegistry:
    """Resolve and validate application storage paths in one place."""

    def __init__(self, *, data_root: str | Path | None = None) -> None:
        self._data_root = Path(data_root).expanduser() if data_root is not None else None

    @property
    def data_root(self) -> Path:
        root = self._data_root if self._data_root is not None else data_dir()
        _reject_unsafe(root, what="data root")
        _reject_symlink_path(root)
        try:
            return root.resolve(strict=False)
        except OSError as error:  # pragma: no cover
            raise StoragePathError("The data root could not be resolved.") from error

    def root(self, category: str) -> Path:
        parts = _CATEGORY_DIRS.get(category)
        if parts is None:
            raise StoragePathError(f"Unknown storage category {category!r}.")
        return self.data_root.joinpath(*parts)

    def ensure_root(self, category: str) -> Path:
        path = self.validate_path(self.root(category), root=self.data_root, allow_root=True)
        try:
            path.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            raise StoragePathError(f"The {category} storage root could not be created.") from error
        return path

    def resolve(
        self,
        category: str,
        *,
        owner: str | None = None,
        filename: str | None = None,
    ) -> Path:
        """Resolve a category root, an owner folder, or a named file in one call."""
        base = self.owner_root(category, owner) if owner is not None else self.root(category)
        if filename is None:
            return base
        return self.validate_path(base / _simple_name(filename, what="storage file"), root=base)

    def owner_root(self, category: str, owner: str) -> Path:
        if category not in OWNER_CATEGORIES:
            raise StoragePathError(f"The {category} category is not owner-scoped.")
        resolved = self._owner(owner)
        if category == CATEGORY_MEMORY:
            return self.root(CATEGORY_MEMORY) / resolved
        if category == CATEGORY_CHARACTERS:
            return self.root(CATEGORY_CHARACTERS) / resolved
        if category == CATEGORY_CHARACTER_KNOWLEDGE:
            return self.root(CATEGORY_CHARACTERS) / resolved / "knowledge_base"
        if category == CATEGORY_LEARNING:
            # The registry owns this layout; ``learning_isolation.store_dir_for``
            # delegates here so the legacy interface and the registry cannot drift.
            from core.learning_isolation import MAIN_MODEL_OWNER

            base = self.root(CATEGORY_LEARNING) / MAIN_MODEL_OWNER
            if resolved == MAIN_MODEL_OWNER:
                return base / "main"
            return base / "characters" / resolved
        raise StoragePathError(f"The {category} category has no owner layout.")

    def memory_dir(self, owner: str) -> Path:
        return self.owner_root(CATEGORY_MEMORY, owner)

    def memory_path(self, owner: str) -> Path:
        directory = self.memory_dir(owner)
        return self.validate_path(directory / MEMORY_DB_NAME, root=directory, require_file=True)

    def learning_dir(self, owner: str) -> Path:
        return self.owner_root(CATEGORY_LEARNING, owner)

    def learning_path(self, owner: str, filename: str = LEARNING_DB_NAME) -> Path:
        directory = self.learning_dir(owner)
        return self.validate_path(
            directory / _simple_name(filename, what="learning database"),
            root=directory,
            require_file=True,
        )

    def character_learning_root(self) -> Path:
        return self.root(CATEGORY_CHARACTER_LEARNING)

    def character_knowledge_dir(self, owner: str) -> Path:
        return self.owner_root(CATEGORY_CHARACTER_KNOWLEDGE, owner)

    def learning_audit_dir(self) -> Path:
        # The audit sits beside the main model's learning directory, not inside
        # its ``main/`` store: ``data/learning/fayd_al_ruh/audit``.
        from core.learning_isolation import MAIN_MODEL_OWNER

        base = self.root(CATEGORY_LEARNING) / MAIN_MODEL_OWNER
        return self.validate_path(base / "audit", root=base, allow_root=True)

    def legacy_path(self, name: str) -> Path:
        spec = LEGACY_STORES.get(name)
        if spec is None:
            raise KeyError(f"Unknown legacy memory store {name!r}.")
        override = os.environ.get(spec.env) if spec.env else ""
        if override:
            path = Path(override).expanduser()
            if not path.is_absolute():
                path = self.data_root / path
            _reject_unsafe(path, what=f"{name} legacy database")
            try:
                return path.resolve(strict=False)
            except OSError as error:  # pragma: no cover
                raise StoragePathError(
                    f"The {name} legacy database path could not be resolved."
                ) from error
        return self.validate_path(
            self.data_root / spec.relative, root=self.data_root, require_file=True
        )

    def validate_path(
        self,
        path: str | Path,
        *,
        root: str | Path,
        must_exist: bool = False,
        allow_root: bool = False,
        require_file: bool = False,
    ) -> Path:
        root_path = Path(root).expanduser()
        if not root_path.is_absolute():
            root_path = self.data_root / root_path
        _reject_unsafe(root_path, what="storage root")
        _reject_symlink_path(root_path)
        try:
            root_resolved = root_path.resolve(strict=False)
        except OSError as error:  # pragma: no cover
            raise StoragePathError("The approved storage root could not be resolved.") from error

        raw = Path(str(path)).expanduser()
        if not raw.is_absolute():
            raw = root_resolved / raw
        _reject_unsafe(raw, what="storage")
        _reject_symlink_components(raw, root=root_resolved)
        try:
            resolved = raw.resolve(strict=False)
        except OSError as error:  # pragma: no cover
            raise StoragePathError("The storage path could not be resolved.") from error

        if resolved == root_resolved:
            if not allow_root:
                raise StoragePathError("The storage path must name a file below its root.")
        elif not _within(resolved, root_resolved):
            raise StoragePathError("The storage path is outside its approved root.")

        if must_exist and not resolved.exists():
            raise StoragePathError("The storage path does not exist.")
        if require_file and resolved.exists() and not resolved.is_file():
            raise StoragePathError("The storage path is not a regular file.")
        if resolved.exists():
            _reject_hardlink(resolved, what="storage path")
        return resolved

    def validate_memory_path(self, owner: str, path: str | Path) -> Path:
        expected = self.memory_path(owner)
        _reject_symlink_components(self.memory_dir(owner), root=self.data_root)
        resolved = self.validate_path(path, root=expected.parent, require_file=True)
        if resolved != expected:
            raise StoragePathError("The memory database path is not the approved owner path.")
        return resolved

    def validate_learning_path(self, owner: str, path: str | Path) -> Path:
        expected = self.learning_path(owner)
        _reject_symlink_components(self.owner_root(CATEGORY_LEARNING, owner), root=self.data_root)
        resolved = self.validate_path(path, root=expected.parent, require_file=True)
        if resolved != expected:
            raise StoragePathError("The learning database path is not the approved owner path.")
        return resolved

    def validate_legacy_path(self, name: str, path: str | Path) -> Path:
        expected = self.legacy_path(name)
        raw = Path(path).expanduser()
        if raw.is_symlink() or raw.parent.is_symlink():
            raise StoragePathError("The legacy store path is a symlink.")
        resolved = self.validate_path(path, root=expected.parent, require_file=True)
        if resolved != expected:
            raise StoragePathError("The legacy database path is not its registered location.")
        return resolved

    def validate_character_knowledge_dir(self, owner: str, path: str | Path) -> Path:
        expected = self.character_knowledge_dir(owner)
        _reject_symlink_components(expected, root=self.data_root)
        resolved = self.validate_path(path, root=expected, allow_root=True)
        if resolved != expected:
            raise StoragePathError("The character knowledge path is not the approved owner path.")
        return resolved

    def validate_auxiliary_path(self, path: str | Path) -> Path:
        """Validate a user-chosen backup/export path without confining its folder.

        A backup or export may deliberately go outside the data root (a user's
        chosen drive or folder), so this checks the path's *components* rather
        than its root: no NUL, no parent traversal, and a resolved path that does
        not depend on the current directory for a relative name.
        """
        raw = Path(str(path)).expanduser()
        if not raw.is_absolute():
            raw = self.data_root / raw
        _reject_unsafe(raw, what="backup or export")
        _reject_symlink_path(raw)
        if raw.is_symlink() or raw.parent.is_symlink():
            raise StoragePathError("The backup or export path is a symbolic link.")
        try:
            resolved = raw.resolve(strict=False)
        except OSError as error:  # pragma: no cover
            raise StoragePathError("The backup or export path could not be resolved.") from error
        if resolved.exists():
            _reject_hardlink(resolved, what="backup or export path")
        return resolved

    def validate_memory_auxiliary_path(self, owner: str, path: str | Path) -> Path:
        """Keep a memory backup/restore away from another owner's memory folder."""
        resolved = self.validate_auxiliary_path(path)
        memory_root = self.root(CATEGORY_MEMORY)
        if _within(resolved, memory_root) and not _within(resolved, self.memory_dir(owner)):
            raise StoragePathError("A memory backup cannot target another owner's memory folder.")
        return resolved

    def temporary_path(
        self,
        directory: str | Path,
        *,
        prefix: str = ".fayd-",
        suffix: str = ".tmp",
    ) -> Path:
        parent = self.validate_path(directory, root=self.data_root, allow_root=True)
        name = f"{prefix}{secrets.token_hex(8)}{suffix}"
        return self.validate_path(parent / name, root=parent)

    def validate_windows_path(self, path: str | Path, root: str | Path) -> PureWindowsPath:
        candidate = PureWindowsPath(str(path))
        base = PureWindowsPath(str(root))
        if not candidate.is_absolute() or not base.is_absolute():
            raise StoragePathError("A Windows storage path and root must both be absolute.")
        if ".." in candidate.parts:
            raise StoragePathError("The Windows storage path contains a parent traversal.")
        if candidate.drive.casefold() != base.drive.casefold():
            raise StoragePathError("The Windows storage path is on a different drive.")
        try:
            common = ntpath.commonpath(
                [ntpath.normcase(str(candidate)), ntpath.normcase(str(base))]
            )
        except ValueError as error:
            raise StoragePathError("The Windows storage path is outside its root.") from error
        if common != ntpath.normcase(str(base)):
            raise StoragePathError("The Windows storage path is outside its root.")
        return candidate

    def describe(self) -> str:
        lines = [f"data_root: {self.data_root}"]
        lines.extend(f"{category}: {self.root(category)}" for category in CATEGORIES)
        lines.extend(f"legacy {name}: {self.legacy_path(name)}" for name in LEGACY_STORES)
        return "\n".join(lines)

    def _owner(self, owner: str) -> str:
        from core.learning_isolation import assert_owner, owner_for

        resolved = owner_for(owner)
        assert_owner(resolved)
        return resolved


__all__ = [
    "CATEGORIES",
    "CATEGORY_BACKUPS",
    "CATEGORY_CHARACTERS",
    "CATEGORY_CHARACTER_KNOWLEDGE",
    "CATEGORY_CHARACTER_LEARNING",
    "CATEGORY_CONFIG",
    "CATEGORY_KNOWLEDGE_BASE",
    "CATEGORY_LEARNING",
    "CATEGORY_LOCAL_API",
    "CATEGORY_MEMORY",
    "CATEGORY_MODELS",
    "CATEGORY_MODEL_DOWNLOADS",
    "CATEGORY_ROMANCE",
    "CATEGORY_TRAINING",
    "CATEGORY_WORKPLACE",
    "LEARNING_DB_NAME",
    "LEGACY_OWNERS",
    "LEGACY_STORES",
    "LEGACY_TITLES",
    "MEMORY_DB_NAME",
    "OWNER_CATEGORIES",
    "LegacyStoreSpec",
    "StoragePathError",
    "StorageRegistry",
]
