"""Bearer-token authentication for the local API.

The token is generated with :mod:`secrets`, written to a private file, and
compared in constant time. The file is never placed in the repository and the
token is never logged. The server maps a valid token to one actor; a client
cannot choose or escalate that actor.
"""

from __future__ import annotations

import hmac
import json
import os
import secrets
import stat
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from core.learning_isolation import MAIN_MODEL_OWNER, LearningAccessError, assert_owner, owner_for

TOKEN_BYTES = 32
MIN_TOKEN_CHARS = 32


class AuthenticationError(RuntimeError):
    """A request did not carry a valid bearer token."""


class TokenStoreError(RuntimeError):
    """The private token file could not be provisioned or read safely."""


@dataclass(frozen=True)
class ApiToken:
    """One provisioned token and the actor it authenticates."""

    actor: str
    token: str = field(repr=False)

    def __repr__(self) -> str:
        return f"ApiToken(actor={self.actor!r}, token=<redacted>)"


def parse_bearer_header(values: list[str] | tuple[str, ...] | None) -> str | None:
    """Return the token from exactly one ``Authorization: Bearer`` header."""
    if not values or len(values) != 1:
        return None
    raw = str(values[0] or "").strip()
    scheme, separator, token = raw.partition(" ")
    if not separator or scheme.lower() != "bearer":
        return None
    token = token.strip()
    if not token or any(character.isspace() for character in token):
        return None
    return token


class TokenStore:
    """A private, owner-readable token file with one actor binding."""

    def __init__(self, path: str | Path, *, actor: str = MAIN_MODEL_OWNER) -> None:
        self.path = Path(path)
        try:
            assert_owner(actor)
        except LearningAccessError as error:
            raise TokenStoreError(str(error)) from error
        self.actor = owner_for(actor)
        self._token: ApiToken | None = None

    def __repr__(self) -> str:
        return f"TokenStore(path={str(self.path)!r}, actor={self.actor!r})"

    def load_or_create(self) -> ApiToken:
        """Read the existing token, or create one atomically on first use."""
        if self._token is not None:
            return self._token
        if self.path.exists():
            self._token = self._load()
            return self._token
        self._token = self._create()
        return self._token

    def verify(self, token: str) -> str | None:
        """Return the bound actor for a valid token, else ``None``.

        The comparison is constant-time. A failure never says whether a file, an
        owner, or a record exists.
        """
        expected = self.load_or_create()
        if not token:
            return None
        if hmac.compare_digest(expected.token, token):
            return expected.actor
        return None

    def _load(self) -> ApiToken:
        try:
            data: Any = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise TokenStoreError("The local API token file is unreadable.") from error
        if not isinstance(data, dict):
            raise TokenStoreError("The local API token file has an invalid shape.")
        token = data.get("token")
        actor = data.get("actor")
        if not isinstance(token, str) or len(token) < MIN_TOKEN_CHARS:
            raise TokenStoreError("The local API token file has an invalid token.")
        if not isinstance(actor, str):
            raise TokenStoreError("The local API token file has no actor.")
        actor = owner_for(actor)
        try:
            assert_owner(actor)
        except LearningAccessError as error:
            raise TokenStoreError("The local API token file names an unknown actor.") from error
        if actor != self.actor:
            raise TokenStoreError(
                "The local API token file belongs to another actor; refusing to reuse it."
            )
        self._secure_file()
        return ApiToken(actor=actor, token=token)

    def _create(self) -> ApiToken:
        token = secrets.token_urlsafe(TOKEN_BYTES)
        payload = json.dumps({"actor": self.actor, "token": token}, sort_keys=True)
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            self._chmod(self.path.parent, 0o700)
            descriptor = os.open(
                self.path,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                0o600,
            )
        except FileExistsError:
            return self._load()
        except OSError as error:
            raise TokenStoreError("The local API token file could not be created.") from error
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                handle.write(payload + "\n")
                handle.flush()
                os.fsync(handle.fileno())
            self._secure_file()
        except OSError as error:
            raise TokenStoreError("The local API token file could not be written.") from error
        return ApiToken(actor=self.actor, token=token)

    def _secure_file(self) -> None:
        try:
            self._chmod(self.path, 0o600)
        except OSError as error:
            raise TokenStoreError("The local API token file could not be secured.") from error

    @staticmethod
    def _chmod(path: Path, mode: int) -> None:
        if os.name == "nt":
            # Windows has no POSIX mode bits; the file inherits the user's
            # profile ACL, which is the safest stdlib-only option available.
            return
        os.chmod(path, mode)
        current = stat.S_IMODE(path.stat().st_mode)
        if current & 0o077:
            raise OSError(f"{path} is readable by another user")


__all__ = [
    "MIN_TOKEN_CHARS",
    "TOKEN_BYTES",
    "ApiToken",
    "AuthenticationError",
    "TokenStore",
    "TokenStoreError",
    "parse_bearer_header",
]
