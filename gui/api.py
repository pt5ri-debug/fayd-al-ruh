"""Tk-free service behind the local API window.

The window, the CLI, and any future front end drive the same
:class:`api.lifecycle.ApiLifecycleManager`. This service only adapts its reports
for display; it does not implement a second lifecycle or a second token store.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from api.lifecycle import (
    ApiLifecycleError,
    ApiLifecycleManager,
    ApiStatus,
    ApiValidation,
)


class LocalApiService:
    """The operational surface a GUI can call without importing Tk."""

    def __init__(
        self,
        manager: ApiLifecycleManager | None = None,
        *,
        data_root: str | Path | None = None,
    ) -> None:
        self.manager = manager or ApiLifecycleManager(data_root=data_root)

    def status(self) -> ApiStatus:
        return self.manager.status()

    def validate(self) -> ApiValidation:
        return self.manager.validate()

    def start(self) -> ApiStatus:
        return self.manager.start()

    def stop(self) -> ApiStatus:
        return self.manager.stop()

    def restart(self) -> ApiStatus:
        return self.manager.restart()

    def set_enabled(self, enabled: bool) -> ApiStatus:
        return self.manager.set_enabled(enabled)

    def provision_token(self) -> ApiStatus:
        return self.manager.provision_token()

    def rotate_token(self) -> ApiStatus:
        return self.manager.rotate_token()

    def settings(self) -> dict[str, Any]:
        """The non-secret settings a GUI may display; never the token path."""
        value = self.manager.settings.to_primitive()
        value.pop("token_path", None)
        return value

    def endpoint(self) -> str:
        status = self.status()
        host = f"[{status.host}]" if ":" in status.host else status.host
        return f"{host}:{status.port}"

    def authentication_line(self) -> str:
        status = self.status()
        token = status.token
        if not token.present:
            return "No token provisioned"
        if not token.valid:
            return f"Token present but invalid: {token.note}"
        security = (
            "ACL unverified"
            if token.secure is None
            else ("owner-only" if token.secure else "insecure permissions")
        )
        return f"Token present for {token.actor}; {security}"

    def error_text(self, error: BaseException) -> str:
        """A sanitized message for the window; never a traceback or a path."""
        if isinstance(error, ApiLifecycleError):
            return str(error)
        return "The local API operation could not be completed."

    def describe(self) -> str:
        return self.status().describe()

    def to_primitive(self) -> dict[str, Any]:
        return self.status().to_primitive()


__all__ = ["LocalApiService"]
