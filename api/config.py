"""Configuration and loopback validation for the Phase 4A local API."""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass
from pathlib import Path

from core.learning_isolation import MAIN_MODEL_OWNER, LearningAccessError, assert_owner, owner_for
from core.paths import local_api_dir

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
DEFAULT_MAX_BODY_BYTES = 1_048_576
DEFAULT_MAX_RESPONSE_BYTES = 8_388_608
DEFAULT_REQUEST_TIMEOUT = 30.0
TOKEN_FILENAME = "token.json"


class ApiConfigError(ValueError):
    """A configuration value would make the local service unsafe or unusable."""


def validate_bind_host(host: str) -> str:
    """Return a literal loopback address, or raise :class:`ApiConfigError`.

    A hostname is deliberately refused: resolving one could produce a LAN or
    public address, and the service must bind to loopback only.
    """
    text = str(host or "").strip()
    try:
        address = ipaddress.ip_address(text)
    except ValueError as error:
        raise ApiConfigError(
            "The local API must bind to a literal loopback IP address (127.0.0.1 or ::1)."
        ) from error
    if not address.is_loopback:
        raise ApiConfigError("The local API may bind only to a loopback address.")
    return text


@dataclass(frozen=True)
class ApiConfig:
    """One validated local API configuration.

    ``actor`` is the identity the service acts as. It is fixed server-side; a
    request can name a target owner but can never replace the actor.
    """

    host: str = DEFAULT_HOST
    port: int = DEFAULT_PORT
    actor: str = MAIN_MODEL_OWNER
    data_root: Path | None = None
    token_path: Path | None = None
    max_body_bytes: int = DEFAULT_MAX_BODY_BYTES
    max_response_bytes: int = DEFAULT_MAX_RESPONSE_BYTES
    request_timeout: float = DEFAULT_REQUEST_TIMEOUT

    def __post_init__(self) -> None:
        object.__setattr__(self, "host", validate_bind_host(self.host))
        if isinstance(self.port, bool) or not isinstance(self.port, int):
            raise ApiConfigError("The local API port must be an integer.")
        if not 0 <= self.port <= 65535:
            raise ApiConfigError("The local API port must be between 0 and 65535.")
        object.__setattr__(self, "actor", owner_for(self.actor))
        try:
            assert_owner(self.actor)
        except LearningAccessError as error:
            raise ApiConfigError(str(error)) from error
        if self.data_root is not None:
            object.__setattr__(self, "data_root", Path(self.data_root))
        if self.token_path is not None:
            object.__setattr__(self, "token_path", Path(self.token_path))
        for name in ("max_body_bytes", "max_response_bytes"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ApiConfigError(f"{name} must be a positive integer.")
        if isinstance(self.request_timeout, bool) or not isinstance(
            self.request_timeout, (int, float)
        ):
            raise ApiConfigError("request_timeout must be a number.")
        if self.request_timeout <= 0:
            raise ApiConfigError("request_timeout must be positive.")

    @property
    def token_file(self) -> Path:
        """The private bearer-token file this configuration uses."""
        if self.token_path is not None:
            return self.token_path
        base = Path(self.data_root) / "local_api" if self.data_root else local_api_dir()
        return base / TOKEN_FILENAME

    @property
    def bind_address(self) -> tuple[str, int]:
        return (self.host, self.port)

    def describe(self) -> str:
        return f"local API on {self.host}:{self.port} as {self.actor}"


__all__ = [
    "DEFAULT_HOST",
    "DEFAULT_MAX_BODY_BYTES",
    "DEFAULT_MAX_RESPONSE_BYTES",
    "DEFAULT_PORT",
    "DEFAULT_REQUEST_TIMEOUT",
    "TOKEN_FILENAME",
    "ApiConfig",
    "ApiConfigError",
    "validate_bind_host",
]
