"""Validated, non-secret settings for the local API.

The bearer token is deliberately **not** part of this document. It lives in its
own owner-only file (see :mod:`api.authentication`), so an ordinary settings
screen, a log line, or a backup of preferences can never contain it.

The settings are stored under ``<data>/local_api/settings.json`` by default. The
store uses only the standard library, so the API package keeps its dependency-
free, no-storage-import boundary.
"""

from __future__ import annotations

import json
import os
import stat
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any
from uuid import uuid4

from core.learning_isolation import MAIN_MODEL_OWNER
from core.paths import data_dir

from api.config import (
    DEFAULT_HOST,
    DEFAULT_MAX_BODY_BYTES,
    DEFAULT_MAX_RESPONSE_BYTES,
    DEFAULT_PORT,
    DEFAULT_REQUEST_TIMEOUT,
    ApiConfig,
    ApiConfigError,
)

SETTINGS_FILENAME = "settings.json"


class ApiSettingsError(ValueError):
    """The persisted local API settings are malformed or invalid."""


@dataclass(frozen=True)
class ApiSettings:
    """One validated set of local API settings.

    ``enabled`` is the *permission* to run the service; it is not a request to
    start it. The desktop application and the CLI always require an explicit
    ``start`` action, so an enabled setting never exposes a socket by itself.
    """

    enabled: bool = False
    host: str = DEFAULT_HOST
    port: int = DEFAULT_PORT
    max_body_bytes: int = DEFAULT_MAX_BODY_BYTES
    max_response_bytes: int = DEFAULT_MAX_RESPONSE_BYTES
    request_timeout: float = DEFAULT_REQUEST_TIMEOUT
    token_path: str = ""
    actor: str = MAIN_MODEL_OWNER

    def __post_init__(self) -> None:
        if not isinstance(self.enabled, bool):
            raise ApiSettingsError("enabled must be a boolean.")
        if not isinstance(self.host, str):
            raise ApiSettingsError("host must be a string.")
        if not isinstance(self.port, int) or isinstance(self.port, bool):
            raise ApiSettingsError("port must be an integer.")
        for name in ("max_body_bytes", "max_response_bytes"):
            value = getattr(self, name)
            if not isinstance(value, int) or isinstance(value, bool):
                raise ApiSettingsError(f"{name} must be an integer.")
        if not isinstance(self.request_timeout, (int, float)) or isinstance(
            self.request_timeout, bool
        ):
            raise ApiSettingsError("request_timeout must be a number.")
        if not isinstance(self.token_path, str):
            raise ApiSettingsError("token_path must be a string.")
        if not isinstance(self.actor, str):
            raise ApiSettingsError("actor must be a string.")
        # Reuse the one API validator for the host, port, actor, and limits.
        try:
            ApiConfig(
                host=self.host,
                port=self.port,
                actor=self.actor,
                token_path=Path(self.token_path) if self.token_path else None,
                max_body_bytes=self.max_body_bytes,
                max_response_bytes=self.max_response_bytes,
                request_timeout=float(self.request_timeout),
            )
        except ApiConfigError as error:
            raise ApiSettingsError(str(error)) from error

    def to_config(self, data_root: str | Path | None = None) -> ApiConfig:
        """Build the immutable server configuration for this settings record."""
        return ApiConfig(
            host=self.host,
            port=self.port,
            actor=self.actor,
            data_root=Path(data_root) if data_root is not None else None,
            token_path=Path(self.token_path) if self.token_path else None,
            max_body_bytes=self.max_body_bytes,
            max_response_bytes=self.max_response_bytes,
            request_timeout=float(self.request_timeout),
        )

    def with_enabled(self, enabled: bool) -> ApiSettings:
        return replace(self, enabled=bool(enabled))

    def to_primitive(self) -> dict[str, Any]:
        """The persisted shape. It never contains a token or a token's contents."""
        return asdict(self)

    @classmethod
    def from_primitive(cls, value: Any) -> ApiSettings:
        if not isinstance(value, dict):
            raise ApiSettingsError("The local API settings must be a JSON object.")
        allowed = {
            "enabled",
            "host",
            "port",
            "max_body_bytes",
            "max_response_bytes",
            "request_timeout",
            "token_path",
            "actor",
        }
        unknown = set(value) - allowed
        if unknown:
            raise ApiSettingsError("The local API settings contain an unsupported field.")
        try:
            return cls(**value)
        except TypeError as error:
            raise ApiSettingsError("The local API settings have an invalid shape.") from error

    def describe(self) -> str:
        state = "enabled" if self.enabled else "disabled"
        return (
            f"local API {state}; bind {self.host}:{self.port}; "
            f"actor {self.actor}; body {self.max_body_bytes} B; "
            f"response {self.max_response_bytes} B; timeout {self.request_timeout:g} s"
        )


class ApiSettingsStore:
    """Atomic JSON persistence for :class:`ApiSettings`.

    A missing file means the shipped defaults (disabled). A malformed file raises
    :class:`ApiSettingsError` instead of silently replacing a user's settings or
    starting a service with guessed values.
    """

    def __init__(self, root: str | Path | None = None) -> None:
        self.root = Path(root) if root is not None else data_dir()

    @property
    def path(self) -> Path:
        return self.root / "local_api" / SETTINGS_FILENAME

    def load(self) -> ApiSettings:
        if not self.path.exists():
            return ApiSettings()
        try:
            value = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise ApiSettingsError("The local API settings are unreadable.") from error
        return ApiSettings.from_primitive(value)

    def save(self, settings: ApiSettings) -> None:
        if not isinstance(settings, ApiSettings):
            raise ApiSettingsError("The local API settings are invalid.")
        path = self.path
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self._secure_dir(path.parent)
        temporary = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
        try:
            temporary.write_text(
                json.dumps(settings.to_primitive(), ensure_ascii=False, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            self._secure_file(temporary)
            temporary.replace(path)
        except OSError as error:
            raise ApiSettingsError("The local API settings could not be saved.") from error
        finally:
            temporary.unlink(missing_ok=True)

    @staticmethod
    def _secure_dir(path: Path) -> None:
        if os.name != "nt":
            try:
                os.chmod(path, 0o700)
            except OSError:
                pass

    @staticmethod
    def _secure_file(path: Path) -> None:
        if os.name == "nt":
            return
        os.chmod(path, 0o600)
        mode = stat.S_IMODE(path.stat().st_mode)
        if mode & 0o077:
            raise OSError("the settings file is readable by another user")


__all__ = [
    "SETTINGS_FILENAME",
    "ApiSettings",
    "ApiSettingsError",
    "ApiSettingsStore",
]
