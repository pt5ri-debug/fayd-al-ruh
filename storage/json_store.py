from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote
from uuid import uuid4


class JsonStore:
    """Simple namespaced JSON persistence for local development and snapshots."""
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)

    @staticmethod
    def _encode(part: str) -> str:
        # Namespaces and keys are logical names, not filenames: a document id
        # like "learned:5ab188c4" is perfectly valid, but ':' is illegal in a
        # Windows filename, so ``os.replace`` fails there with WinError 87.
        # Percent-encode the parts so any logical name maps to a path every
        # platform accepts; the mapping is reversible, so keys round-trip.
        return quote(part, safe="")

    def _path(self, namespace: str, key: str) -> Path:
        if not namespace.strip() or not key.strip() or any(part in {".", ".."} for part in (namespace, key)):
            raise ValueError("Namespace and key must be non-empty simple names.")
        return self.root / self._encode(namespace) / f"{self._encode(key)}.json"

    def _legacy_path(self, namespace: str, key: str) -> Path:
        # Files written before keys were encoded used the raw name. Identity
        # names ("one", "episode") are unchanged, but a raw "learned:x.json"
        # saved on a POSIX host must still be readable after the fix.
        return self.root / namespace / f"{key}.json"

    def save(self, namespace: str, key: str, value: Any) -> None:
        path = self._path(namespace, key)
        path.parent.mkdir(parents=True, exist_ok=True)
        # A unique temporary name means two writers cannot interleave their bytes
        # in one shared ``.tmp`` file; ``os.replace`` then publishes a whole file.
        temporary = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
        try:
            payload = json.dumps(value, ensure_ascii=False, sort_keys=True)
            with temporary.open("w", encoding="utf-8") as handle:
                handle.write(payload)
                handle.flush()
                try:
                    os.fsync(handle.fileno())
                except OSError:
                    # Some filesystems/streams cannot sync; the replace remains
                    # atomic, and the limitation is documented rather than hidden.
                    pass
            temporary.replace(path)
            _fsync_directory(path.parent)
        finally:
            temporary.unlink(missing_ok=True)

    def load(self, namespace: str, key: str) -> Any | None:
        path = self._path(namespace, key)
        if not path.exists():
            legacy = self._legacy_path(namespace, key)
            if not legacy.exists():
                return None
            path = legacy
        return json.loads(path.read_text(encoding="utf-8"))

    def delete(self, namespace: str, key: str) -> bool:
        """Remove a stored document, returning whether one was there.

        Needed by a registry that must forget a *record* without touching the
        file the record describes. Both the encoded and the legacy location are
        removed, so a document written before keys were encoded is forgotten too.
        """
        removed = False
        for path in (self._path(namespace, key), self._legacy_path(namespace, key)):
            try:
                if path.exists():
                    path.unlink()
                    removed = True
            except OSError:
                continue
        return removed

    def list_keys(self, namespace: str) -> list[str]:
        path = self.root / self._encode(namespace)
        keys = {unquote(item.stem) for item in path.glob("*.json")} if path.exists() else set()
        legacy = self.root / namespace
        if legacy != path and legacy.exists():
            keys |= {item.stem for item in legacy.glob("*.json")}
        return sorted(keys)


def _fsync_directory(path: Path) -> None:
    """Make a rename durable where the platform supports directory fsync."""
    try:
        descriptor = os.open(path, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(descriptor)
    except OSError:
        pass
    finally:
        os.close(descriptor)
