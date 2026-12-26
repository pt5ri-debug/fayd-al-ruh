"""The desktop workspace's Local API lifecycle supervisor.

The React workspace checks ``health.check`` and ``health.ready`` through two
fixed routes on :class:`core.desktop_ui.DesktopUiServer`. Those routes probe the
loopback Local API, so the desktop launch path must know whether that service is
starting, ready, unavailable, stopping, or failed. It must also avoid starting a
second service when one is already answering.

This module is the one supervisor. It owns at most one
:class:`api.lifecycle.ApiLifecycleManager`; it adopts an already-ready Local API
instead of binding a second socket; it starts the service before the desktop UI
server so the first React request cannot race the service; and it exposes two
bounded probes to the fixed routes. It never returns a token, a token path, an
owner record, a stack trace, or an operating-system path.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import Enum
from pathlib import Path
from typing import Any

from api.config import ApiConfigError, validate_bind_host
from api.desktop_health import (
    HealthProbe,
    HealthTarget,
    probe_local_health,
    probe_local_ready,
    unavailable_probe,
)
from api.lifecycle import ApiLifecycleError, ApiLifecycleManager, ApiStatus


class DesktopRuntimeState(str, Enum):
    """The small, display-safe lifecycle vocabulary."""

    STARTING = "starting"
    READY = "ready"
    UNAVAILABLE = "unavailable"
    STOPPING = "stopping"
    FAILED = "failed"
    DISABLED = "disabled"
    STOPPED = "stopped"


@dataclass(frozen=True)
class RuntimeSnapshot:
    """A sanitized lifecycle observation for a CLI, a log, or a test."""

    state: str
    detail: str
    local_api_state: str
    running: bool
    ready: bool
    host: str
    port: int
    owned: bool
    last_error: str = ""
    checked_at: str = ""

    def to_primitive(self) -> dict[str, Any]:
        return {
            "state": self.state,
            "detail": self.detail,
            "local_api_state": self.local_api_state,
            "running": self.running,
            "ready": self.ready,
            "host": self.host,
            "port": self.port,
            "owned": self.owned,
            "last_error": self.last_error,
            "checked_at": self.checked_at,
        }


class DesktopRuntime:
    """Start, adopt, expose, and stop the Local API for the desktop workspace.

    ``start()`` is intentionally non-blocking for a caller that only wants to
    read the current state: a start runs under an operation lock, while the
    health and readiness probes read a small state lock. A React request that
    arrives during startup therefore gets a bounded ``starting`` answer instead
    of waiting on the lifecycle operation.
    """

    def __init__(
        self,
        manager: ApiLifecycleManager | None = None,
        *,
        data_root: str | Path | None = None,
        readiness_timeout: float = 8.0,
        readiness_interval: float = 0.05,
    ) -> None:
        self.manager = manager or ApiLifecycleManager(data_root=data_root)
        self._readiness_timeout = max(0.5, float(readiness_timeout))
        self._readiness_interval = max(0.01, float(readiness_interval))
        self._operation_lock = threading.Lock()
        self._lock = threading.RLock()
        self._state = DesktopRuntimeState.STOPPED
        self._detail = "The desktop runtime has not started the Local API yet."
        self._owned = False
        self._adopted_target: HealthTarget | None = None

    # -- observations -----------------------------------------------------
    def snapshot(self) -> RuntimeSnapshot:
        """Read the current sanitized state without opening a socket."""
        with self._lock:
            status = self.manager.status()
            state = self._state.value
            detail = self._detail
            owned = self._owned
            adopted = self._adopted_target
            if (
                state == DesktopRuntimeState.READY.value
                and not (status.running and status.ready)
                and adopted is None
            ):
                state = DesktopRuntimeState.FAILED.value
                detail = "The Local API stopped after it was reported ready."
            if state == DesktopRuntimeState.STOPPED.value:
                if not status.config_valid:
                    state = DesktopRuntimeState.FAILED.value
                    detail = (
                        "The Local API configuration is invalid. Open the Local API "
                        "settings and correct it."
                    )
                elif status.state == "disabled":
                    state = DesktopRuntimeState.DISABLED.value
                    detail = (
                        "The Local API is disabled. Enable it in Local API settings "
                        "before the desktop workspace can check it."
                    )
                elif not status.token.present:
                    state = DesktopRuntimeState.UNAVAILABLE.value
                    detail = (
                        "The Local API is enabled but its token is not provisioned. "
                        "Provision the token before the desktop workspace can start it."
                    )
            return RuntimeSnapshot(
                state=state,
                detail=detail,
                local_api_state=(
                    "adopted" if adopted is not None and not status.running else status.state
                ),
                running=bool(status.running or adopted is not None),
                ready=bool(status.ready or adopted is not None),
                host=adopted.host if adopted is not None else status.host,
                port=adopted.port if adopted is not None else status.port,
                owned=owned,
                last_error=status.last_error,
                checked_at=datetime.now(UTC).isoformat(),
            )

    @property
    def state(self) -> str:
        return self.snapshot().state

    @property
    def ready(self) -> bool:
        snapshot = self.snapshot()
        return snapshot.state == DesktopRuntimeState.READY.value and snapshot.ready

    @property
    def owned(self) -> bool:
        with self._lock:
            return self._owned

    # -- lifecycle --------------------------------------------------------
    def start(self) -> RuntimeSnapshot:
        """Start or adopt the Local API, bounded by the configured deadline.

        A disabled service is *not* silently enabled. A service with no token is
        not silently provisioned. Both states are reported as ``unavailable``
        with the real next step, so the first React check is a bounded answer
        rather than a timeout.
        """
        with self._operation_lock:
            with self._lock:
                if self._state == DesktopRuntimeState.READY and self.manager.running:
                    return self.snapshot()
                self._state = DesktopRuntimeState.STARTING
                self._detail = "The Local API is starting."
                self._owned = False
                self._adopted_target = None

            status = self.manager.status()
            if not status.config_valid:
                self._set(
                    DesktopRuntimeState.FAILED,
                    "The Local API settings are invalid. Correct them in Local API settings.",
                    status.last_error or status.config_error,
                )
                return self.snapshot()
            if not status.enabled:
                self._set(
                    DesktopRuntimeState.DISABLED,
                    "The Local API is disabled. Enable it in Local API settings before the desktop workspace can check it.",
                )
                return self.snapshot()

            target = self._target_from_status(status)
            if target is None:
                self._set(
                    DesktopRuntimeState.FAILED,
                    "The Local API is not configured for a fixed loopback port.",
                    status.config_error,
                )
                return self.snapshot()

            existing = self._wait_ready(target, timeout=min(0.35, self._readiness_timeout))
            if existing.ok:
                with self._lock:
                    self._owned = False
                    self._adopted_target = target
                    self._state = DesktopRuntimeState.READY
                    self._detail = "The Local API was already running and is ready."
                return self.snapshot()
            # A timeout on the initial probe means no listener answered on this
            # platform (Windows can report a closed loopback port as a timeout
            # rather than an immediate refusal). Treat it as unreachable, not as
            # a service that answered but failed readiness.
            if existing.category != "unavailable" and existing.code != "TIMEOUT":
                self._set(
                    DesktopRuntimeState.FAILED,
                    "The Local API answered but did not become ready.",
                    existing.message,
                )
                return self.snapshot()

            if not status.token.present:
                self._set(
                    DesktopRuntimeState.UNAVAILABLE,
                    "The Local API token is missing. Provision or rotate it in Local API "
                    "settings before starting the service.",
                )
                return self.snapshot()

            if not status.running:
                try:
                    self.manager.start()
                except ApiLifecycleError as error:
                    # A service that started in another process between the
                    # probe and the bind is adopted if it is now ready.
                    adopted = self._wait_ready(target, timeout=1.0)
                    if adopted.ok:
                        with self._lock:
                            self._owned = False
                            self._adopted_target = target
                            self._state = DesktopRuntimeState.READY
                            self._detail = "The Local API was adopted after a concurrent start."
                        return self.snapshot()
                    self._set(
                        DesktopRuntimeState.FAILED,
                        "The Local API could not start.",
                        str(error),
                    )
                    return self.snapshot()
                except Exception:
                    self._set(
                        DesktopRuntimeState.FAILED,
                        "The Local API could not start.",
                        "The service failed before it reported a status.",
                    )
                    return self.snapshot()
                with self._lock:
                    self._owned = True

            ready = self._wait_ready(target, timeout=self._readiness_timeout)
            if ready.ok:
                with self._lock:
                    self._state = DesktopRuntimeState.READY
                    self._detail = "The Local API is running and ready."
                return self.snapshot()

            if self._owned:
                try:
                    self.manager.stop()
                except OSError:
                    pass
                else:
                    with self._lock:
                        self._owned = False
            self._set(
                DesktopRuntimeState.FAILED,
                "The Local API started but did not become ready in time.",
                ready.message,
            )
            return self.snapshot()

    def stop(self) -> RuntimeSnapshot:
        """Stop a service this runtime started; never stop an adopted one."""
        with self._operation_lock:
            with self._lock:
                owned = self._owned
                self._state = DesktopRuntimeState.STOPPING
                self._detail = "The Local API is stopping."
            if owned:
                try:
                    self.manager.stop()
                except OSError:
                    self._set(
                        DesktopRuntimeState.FAILED,
                        "The Local API socket could not be closed cleanly.",
                    )
                    return self.snapshot()
            with self._lock:
                adopted = self._adopted_target is not None
                self._owned = False
                self._adopted_target = None
                self._state = DesktopRuntimeState.STOPPED
                self._detail = (
                    "The Local API was left running because this workspace adopted it."
                    if not owned and adopted
                    else "The Local API is stopped."
                )
            return self.snapshot()

    # -- the two fixed-route probes ---------------------------------------
    def health_probe(self, timeout_seconds: float) -> HealthProbe:
        """Read the Local API health endpoint, or answer with a bounded state."""
        return self._probe(timeout_seconds, ready=False)

    def ready_probe(self, timeout_seconds: float) -> HealthProbe:
        """Read the Local API readiness endpoint, or answer with a bounded state."""
        return self._probe(timeout_seconds, ready=True)

    # -- internals --------------------------------------------------------
    def _probe(self, timeout_seconds: float, *, ready: bool) -> HealthProbe:
        with self._lock:
            state = self._state
            detail = self._detail
            owned = self._owned
            adopted = self._adopted_target
        if state in {
            DesktopRuntimeState.STARTING.value,
            DesktopRuntimeState.STOPPING.value,
            DesktopRuntimeState.DISABLED.value,
            DesktopRuntimeState.FAILED.value,
            DesktopRuntimeState.STOPPED.value,
        }:
            return unavailable_probe(detail)
        status = self.manager.status()
        if not status.running and adopted is None:
            with self._lock:
                if self._owned or owned:
                    self._state = DesktopRuntimeState.FAILED
                    self._detail = "The Local API stopped while the desktop workspace was open."
            return unavailable_probe(self._detail)
        target = adopted if adopted is not None else self._target_from_status(status)
        if target is None:
            return unavailable_probe(
                "The Local API is not configured for a fixed loopback port."
            )
        timeout = max(0.1, float(timeout_seconds))
        if ready:
            return probe_local_ready(target=target, timeout_seconds=timeout)
        return probe_local_health(target=target, timeout_seconds=timeout)

    def _wait_ready(self, target: HealthTarget, *, timeout: float) -> HealthProbe:
        deadline = time.monotonic() + max(0.1, float(timeout))
        last = unavailable_probe("The Local API has not answered yet.")
        while time.monotonic() < deadline:
            remaining = deadline - time.monotonic()
            probe_timeout = min(0.25, max(0.05, remaining))
            last = probe_local_ready(target=target, timeout_seconds=probe_timeout)
            if last.ok:
                return last
            if last.category not in {"unavailable", "failed"}:
                return last
            time.sleep(self._readiness_interval)
        return last

    def _target_from_status(self, status: ApiStatus) -> HealthTarget | None:
        try:
            host = validate_bind_host(status.host)
        except ApiConfigError:
            return None
        port = int(status.port)
        if not 0 < port <= 65535:
            return None
        return HealthTarget(host=host, port=port, source="runtime")

    def _set(self, state: DesktopRuntimeState, detail: str, error: str = "") -> None:
        with self._lock:
            self._state = state
            self._detail = detail
            if error:
                self._detail = f"{detail} {error}".strip()


__all__ = [
    "DesktopRuntime",
    "DesktopRuntimeState",
    "RuntimeSnapshot",
]
