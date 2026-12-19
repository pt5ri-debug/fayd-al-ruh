"""Explicit lifecycle and operational status for the local API.

The desktop window and the CLI both use this one manager. Nothing here starts a
server at import time, and an enabled setting is only *permission* to run; a
caller must still call :meth:`ApiLifecycleManager.start`.

Security boundaries are preserved: the manager never returns a token, a token
path, a memory record, a private owner's data, a stack trace, or a raw operating
system path in :class:`ApiStatus`. The HTTP layer remains the only memory
boundary; this module only starts and stops it.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import Enum
from pathlib import Path
from typing import Any

from api.authentication import TokenStatus, TokenStore, TokenStoreError
from api.config import ApiConfig, ApiConfigError
from api.server import LocalApiServer
from api.settings import ApiSettings, ApiSettingsError, ApiSettingsStore

ServerFactory = Callable[[ApiConfig, TokenStore], LocalApiServer]
STOP_REQUEST_FILENAME = "stop.request"


class ApiLifecycleState(str, Enum):
    """The operational states a caller can safely display."""

    DISABLED = "disabled"
    STOPPED = "stopped"
    RUNNING = "running"
    FAILED = "failed"


class ApiLifecycleError(RuntimeError):
    """A lifecycle action was refused or failed safely."""

    def __init__(self, message: str, *, code: str = "API_LIFECYCLE_ERROR") -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class ApiValidation:
    """The result of validating the current configuration without starting it."""

    valid: bool
    error: str = ""
    settings: ApiSettings | None = None

    def to_primitive(self) -> dict[str, Any]:
        settings = None
        if self.settings is not None:
            settings = self.settings.to_primitive()
            settings.pop("token_path", None)
        return {"valid": self.valid, "error": self.error, "settings": settings}


@dataclass(frozen=True)
class ApiStatus:
    """Sanitized operational status for a GUI, a CLI, or a health check.

    It deliberately has no token, token path, memory content, private owner
    record, environment variable, or stack trace.
    """

    enabled: bool
    state: str
    running: bool
    ready: bool
    host: str
    port: int
    started_at: str = ""
    last_error: str = ""
    config_valid: bool = True
    config_error: str = ""
    token: TokenStatus = field(
        default_factory=lambda: TokenStatus(present=False, valid=False, actor="")
    )

    def to_primitive(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "state": self.state,
            "running": self.running,
            "ready": self.ready,
            "host": self.host,
            "port": self.port,
            "started_at": self.started_at,
            "last_error": self.last_error,
            "config_valid": self.config_valid,
            "config_error": self.config_error,
            "token": self.token.to_primitive(),
        }

    def describe(self) -> str:
        lines = [
            f"Local API: {self.state} ({'enabled' if self.enabled else 'disabled'})",
            f"Endpoint: {self.host}:{self.port}",
            f"Running: {'yes' if self.running else 'no'}; ready: {'yes' if self.ready else 'no'}",
        ]
        if self.started_at:
            lines.append(f"Started: {self.started_at}")
        if not self.config_valid:
            lines.append(f"Configuration error: {self.config_error}")
        if self.last_error:
            lines.append(f"Last error: {self.last_error}")
        auth = "present" if self.token.present else "not provisioned"
        valid = "valid" if self.token.valid else "not valid"
        security = (
            "unverified (Windows profile ACL)"
            if self.token.secure is None
            else ("owner-only" if self.token.secure else "insecure permissions")
        )
        lines.append(f"Authentication: {auth}, {valid}, {security}")
        if self.token.note:
            lines.append(f"Authentication note: {self.token.note}")
        return "\n".join(lines)


def _safe_error(error: BaseException) -> str:
    """Return an actionable message that cannot leak a path or a traceback."""
    if isinstance(
        error,
        (ApiConfigError, ApiSettingsError, TokenStoreError, ApiLifecycleError),
    ):
        return str(error)
    if isinstance(error, OSError):
        return "The local API could not open its loopback socket or its local data."
    return "The local API could not start."


class ApiLifecycleManager:
    """One explicitly managed local API service.

    The manager owns at most one :class:`~api.server.LocalApiServer`. Repeated
    starts return the running service instead of binding a second socket, and a
    failed start closes whatever it created before it reports failure.
    """

    def __init__(
        self,
        settings: ApiSettings | None = None,
        *,
        data_root: str | Path | None = None,
        settings_store: ApiSettingsStore | None = None,
        server_factory: ServerFactory | None = None,
    ) -> None:
        self._data_root = Path(data_root) if data_root is not None else None
        self._settings_store = settings_store or ApiSettingsStore(self._data_root)
        self._server_factory = server_factory
        self._lock = threading.RLock()
        self._server: LocalApiServer | None = None
        self._server_config: ApiConfig | None = None
        self._token_store: TokenStore | None = None
        self._started_at: datetime | None = None
        self._last_error = ""
        self._config_error = ""
        self._state = ApiLifecycleState.STOPPED
        if settings is not None:
            self._settings = settings
        else:
            try:
                self._settings = self._settings_store.load()
            except ApiSettingsError as error:
                self._settings = ApiSettings()
                self._config_error = _safe_error(error)
                self._state = ApiLifecycleState.FAILED
        if not self._settings.enabled and not self._config_error:
            self._state = ApiLifecycleState.DISABLED

    # -- configuration ----------------------------------------------------
    @property
    def settings(self) -> ApiSettings:
        return self._settings

    @property
    def config_error(self) -> str:
        return self._config_error

    def validate(self) -> ApiValidation:
        """Validate the current settings without opening a socket or a token."""
        if self._config_error:
            return ApiValidation(False, self._config_error, self._settings)
        try:
            self._settings.to_config(self._data_root)
        except (ApiConfigError, ApiSettingsError) as error:
            return ApiValidation(False, _safe_error(error), self._settings)
        return ApiValidation(True, "", self._settings)

    def save_settings(self, settings: ApiSettings, *, restart: bool = False) -> ApiStatus:
        """Persist validated settings, optionally restarting a running service."""
        if not isinstance(settings, ApiSettings):
            raise ApiLifecycleError("The local API settings are invalid.", code="API_CONFIG_INVALID")
        try:
            settings.to_config(self._data_root)
        except (ApiConfigError, ApiSettingsError) as error:
            raise ApiLifecycleError(_safe_error(error), code="API_CONFIG_INVALID") from error
        changed = settings != self._settings
        was_running = self.running
        if was_running and changed:
            self.stop()
        try:
            self._settings_store.save(settings)
        except ApiSettingsError as error:
            if was_running and not self.running:
                with self._suppress_start_error():
                    self.start()
            raise ApiLifecycleError(_safe_error(error), code="API_CONFIG_INVALID") from error
        self._settings = settings
        self._config_error = ""
        if changed and (was_running or self._server_config is not None):
            # A changed configuration must not keep the old server or its token
            # path; the next explicit start builds both from the saved settings.
            self._server = None
            self._server_config = None
            self._token_store = None
        if not settings.enabled:
            self._state = ApiLifecycleState.DISABLED
        elif not self.running:
            self._state = ApiLifecycleState.STOPPED
        if restart and settings.enabled and not self.running:
            self.start()
        return self.status()

    def set_enabled(self, enabled: bool) -> ApiStatus:
        """Change the permission flag; enabling never starts the service."""
        if enabled == self._settings.enabled:
            return self.status()
        if not enabled and self.running:
            self.stop()
        settings = self._settings.with_enabled(enabled)
        try:
            self._settings_store.save(settings)
        except ApiSettingsError as error:
            raise ApiLifecycleError(_safe_error(error), code="API_CONFIG_INVALID") from error
        self._settings = settings
        self._config_error = ""
        self._state = (
            ApiLifecycleState.STOPPED if enabled else ApiLifecycleState.DISABLED
        )
        return self.status()

    # -- lifecycle --------------------------------------------------------
    @property
    def running(self) -> bool:
        server = self._server
        return bool(server is not None and server.running)

    def status(self) -> ApiStatus:
        """Read status, detecting a server thread that died unexpectedly."""
        with self._lock:
            server = self._server
            if (
                server is not None
                and self._state == ApiLifecycleState.RUNNING
                and not server.running
            ):
                self._state = ApiLifecycleState.FAILED
                self._last_error = "The local API server stopped unexpectedly."
                self._started_at = None
            token = self._token_status_locked()
            return ApiStatus(
                enabled=self._settings.enabled,
                state=self._state.value,
                running=bool(server is not None and server.running),
                ready=bool(
                    server is not None
                    and server.running
                    and server.session is not None
                ),
                host=self._settings.host,
                port=server.port if server is not None else self._settings.port,
                started_at=(
                    self._started_at.isoformat() if self._started_at is not None else ""
                ),
                last_error=self._last_error,
                config_valid=not bool(self._config_error),
                config_error=self._config_error,
                token=token,
            )

    def start(self) -> ApiStatus:
        """Start the service, refusing when it is disabled or misconfigured."""
        with self._lock:
            if self._config_error:
                raise ApiLifecycleError(self._config_error, code="API_CONFIG_INVALID")
            if not self._settings.enabled:
                raise ApiLifecycleError(
                    "The local API is disabled; enable it explicitly before starting it.",
                    code="API_DISABLED",
                )
            if self._server is not None and self._server.running:
                return self.status()
            try:
                config = self._settings.to_config(self._data_root)
            except (ApiConfigError, ApiSettingsError) as error:
                self._config_error = _safe_error(error)
                self._state = ApiLifecycleState.FAILED
                self._last_error = self._config_error
                raise ApiLifecycleError(self._config_error, code="API_CONFIG_INVALID") from error
            if self._server is not None and self._server_config != config:
                self.stop()
                self._server = None
                self._server_config = None
                self._token_store = None
            self._clear_stop_request()
            token_store = self._token_store
            if token_store is None:
                token_store = TokenStore(config.token_file, actor=config.actor)
                self._token_store = token_store
            if not token_store.path.is_file():
                self._state = ApiLifecycleState.FAILED
                self._last_error = (
                    "No local API token is provisioned; provision or rotate it explicitly first."
                )
                raise ApiLifecycleError(self._last_error, code="API_TOKEN_MISSING")
            try:
                # Cache the existing token before constructing the server. The
                # server's Phase 4A ``load_or_create`` then reuses this value and
                # cannot silently create a replacement if the file disappears
                # between the check above and the bind.
                token_store.load_existing()
            except TokenStoreError as error:
                self._state = ApiLifecycleState.FAILED
                self._last_error = _safe_error(error)
                raise ApiLifecycleError(self._last_error, code="API_TOKEN_INVALID") from error
            server = self._server
            if server is None:
                if self._server_factory is not None:
                    server = self._server_factory(config, token_store)
                else:
                    server = LocalApiServer(config, token_store=token_store)
                self._server = server
                self._server_config = config
            try:
                server.start()
            except Exception as error:
                with self._suppress_start_error():
                    server.stop()
                self._state = ApiLifecycleState.FAILED
                self._last_error = _safe_error(error)
                self._started_at = None
                raise ApiLifecycleError(self._last_error, code="API_START_FAILED") from error
            self._state = ApiLifecycleState.RUNNING
            self._last_error = ""
            self._started_at = datetime.now(UTC)
            return self.status()

    def stop(self) -> ApiStatus:
        """Stop the service and release its owned session; idempotent."""
        with self._lock:
            server = self._server
            if server is not None:
                try:
                    server.stop()
                except OSError:
                    self._last_error = "The local API socket could not be closed cleanly."
                    self._state = ApiLifecycleState.FAILED
                    self._started_at = None
                    return self.status()
            self._started_at = None
            self._state = (
                ApiLifecycleState.DISABLED
                if not self._settings.enabled
                else ApiLifecycleState.STOPPED
            )
            return self.status()

    def restart(self) -> ApiStatus:
        """Stop and start explicitly; a disabled service is refused."""
        if not self._settings.enabled:
            raise ApiLifecycleError(
                "The local API is disabled; enable it explicitly before restarting it.",
                code="API_DISABLED",
            )
        self.stop()
        return self.start()

    def recover(self) -> ApiStatus:
        """Recover a failed service only when it is enabled and stopped."""
        if not self._settings.enabled:
            raise ApiLifecycleError(
                "The local API is disabled; enable it explicitly before recovering it.",
                code="API_DISABLED",
            )
        if self.running:
            return self.status()
        return self.start()

    def wait(self, timeout: float | None = None) -> ApiStatus:
        """Wait until the service stops, a stop request arrives, or the timeout expires."""
        import time

        deadline = None if timeout is None else time.monotonic() + max(0.0, timeout)
        while self.running:
            if self._stop_requested():
                self.stop()
                self._clear_stop_request()
                break
            if deadline is not None and time.monotonic() >= deadline:
                break
            time.sleep(0.1)
        return self.status()

    def request_stop(self) -> bool:
        """Ask a foreground service to stop without killing a process.

        The marker is a local file in the private API folder. A foreground
        ``start`` polls it in :meth:`wait` and stops through the normal lifecycle.
        This is deliberately not a pid-file kill: a stale marker is harmless and
        cannot terminate an unrelated process.
        """
        path = self._stop_request_path()
        try:
            path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            if path.parent.stat().st_mode & 0o077:
                path.parent.chmod(0o700)
            path.write_text("stop\n", encoding="utf-8")
            path.chmod(0o600)
        except OSError:
            return False
        return True

    # -- token lifecycle --------------------------------------------------
    def token_status(self) -> TokenStatus:
        with self._lock:
            return self._token_status_locked()

    def provision_token(self) -> ApiStatus:
        """Create a token explicitly; never called by ordinary startup."""
        with self._lock:
            if self._config_error:
                raise ApiLifecycleError(self._config_error, code="API_CONFIG_INVALID")
            try:
                config = self._settings.to_config(self._data_root)
            except (ApiConfigError, ApiSettingsError) as error:
                raise ApiLifecycleError(_safe_error(error), code="API_CONFIG_INVALID") from error
            token_store = self._token_store
            if token_store is None:
                token_store = TokenStore(config.token_file, actor=config.actor)
                self._token_store = token_store
            if token_store.path.is_file():
                raise ApiLifecycleError(
                    "A local API token already exists; use the explicit rotation action.",
                    code="API_TOKEN_EXISTS",
                )
            try:
                token_store.rotate()
            except Exception as error:
                self._last_error = _safe_error(error)
                self._state = ApiLifecycleState.FAILED
                raise ApiLifecycleError(
                    self._last_error, code="API_TOKEN_ROTATION_FAILED"
                ) from error
            return self.status()

    def rotate_token(self) -> ApiStatus:
        """Rotate the token, stopping and restarting a running service safely.

        The old token is invalidated by the atomic file replacement. If rotation
        itself fails, the old file is untouched and a previously running service
        is restarted with it; the caller gets an explicit error, never an
        ambiguous "maybe rotated" state.
        """
        with self._lock:
            if self._config_error:
                raise ApiLifecycleError(self._config_error, code="API_CONFIG_INVALID")
            try:
                config = self._settings.to_config(self._data_root)
            except (ApiConfigError, ApiSettingsError) as error:
                raise ApiLifecycleError(_safe_error(error), code="API_CONFIG_INVALID") from error
            was_running = self.running
            if was_running:
                self.stop()
            token_store = self._token_store
            if token_store is None:
                token_store = TokenStore(config.token_file, actor=config.actor)
                self._token_store = token_store
            try:
                token_store.rotate()
            except Exception as error:
                self._last_error = _safe_error(error)
                self._state = ApiLifecycleState.FAILED
                if was_running:
                    with self._suppress_start_error():
                        self.start()
                raise ApiLifecycleError(self._last_error, code="API_TOKEN_ROTATION_FAILED") from error
            if was_running:
                try:
                    self.start()
                except ApiLifecycleError:
                    # The new token is already on disk; the service is stopped and
                    # the failure is explicit rather than a silent half-state.
                    raise
            return self.status()

    def _runtime_dir(self) -> Path:
        if self._data_root is not None:
            return self._data_root / "local_api"
        return self._settings_store.path.parent

    def _stop_request_path(self) -> Path:
        return self._runtime_dir() / STOP_REQUEST_FILENAME

    def _stop_requested(self) -> bool:
        return self._stop_request_path().is_file()

    def _clear_stop_request(self) -> None:
        try:
            self._stop_request_path().unlink(missing_ok=True)
        except OSError:
            pass

    def _token_status_locked(self) -> TokenStatus:
        if self._config_error:
            return TokenStatus(
                present=False,
                valid=False,
                actor=self._settings.actor,
                note="the configuration is invalid",
            )
        token_store = self._token_store
        if token_store is None:
            try:
                config = self._settings.to_config(self._data_root)
                token_store = TokenStore(config.token_file, actor=config.actor)
            except (ApiConfigError, ApiSettingsError, TokenStoreError) as error:
                return TokenStatus(
                    present=False,
                    valid=False,
                    actor=self._settings.actor,
                    note=_safe_error(error),
                )
        return token_store.status()

    # -- internal ---------------------------------------------------------
    @staticmethod
    def _suppress_start_error():
        """A context manager that keeps best-effort cleanup non-masking."""
        import contextlib

        return contextlib.suppress(Exception)


__all__ = [
    "ApiLifecycleError",
    "ApiLifecycleManager",
    "ApiLifecycleState",
    "ApiStatus",
    "ApiValidation",
]
