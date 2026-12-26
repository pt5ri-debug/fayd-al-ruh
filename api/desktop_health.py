"""The approved desktop health and readiness operations.

``GET /health`` and ``GET /ready`` are the two Local API endpoints whose Python
implementations exist and whose authorization semantics are already established:
both are unauthenticated, return only a fixed public payload, read no owner
store, carry no token, and expose no memory content.

The desktop workspace server calls :func:`health_check_response` and
:func:`ready_check_response` for two exact same-origin routes. It never proxies
another path, never forwards a bearer token, and never accepts an owner or actor
from the frontend.
"""

from __future__ import annotations

import http.client
import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from api.desktop_contract import (
    DESKTOP_CONTRACT_VERSION,
    failure_response,
    success_response,
    validate_operation_request,
)
from api.desktop_routes import HEALTH_ROUTE, READY_ROUTE

HEALTH_OPERATION = "health.check"
READY_OPERATION = "health.ready"
LOCAL_API_SERVICE = "fayd-al-ruh-local-api"
LOCAL_API_HEALTH_PATH = "/health"
LOCAL_API_READY_PATH = "/ready"

HEALTH_MIN_TIMEOUT_MS = 250
HEALTH_MAX_TIMEOUT_MS = 3_000
READY_MIN_TIMEOUT_MS = 250
READY_MAX_TIMEOUT_MS = 5_000
DESKTOP_HEALTH_BODY_BYTES = 4_096
LOCAL_API_HEALTH_BYTES = 65_536

#: The bridge must answer before the caller's own AbortController fires. Keeping
#: a small margin means a slow or black-holed Local API produces our stable
#: 504/503 envelope instead of a client-side timeout with no body.
PROBE_SAFETY_MARGIN_SECONDS = 0.35
PROBE_MINIMUM_SECONDS = 0.1

_RESULT_KEYS = frozenset({"status", "service", "contract_version"})


@dataclass(frozen=True)
class HealthTarget:
    """The loopback Local API endpoint the bridge is allowed to probe."""

    host: str
    port: int
    source: str
    error: str = ""

    @property
    def usable(self) -> bool:
        return not self.error


@dataclass(frozen=True)
class HealthProbe:
    """One normalized health or readiness observation.

    ``result`` is populated only from the Local API's own three public fields.
    No exception text, filesystem path, token, owner, or session detail is kept.
    """

    ok: bool
    result: Mapping[str, str] | None = None
    category: str = "failed"
    code: str = "FAILED"
    message: str = "The Python health check failed."
    retryable: bool = True


def unavailable_probe(message: str = "The local Python service is not reachable.") -> HealthProbe:
    return HealthProbe(
        ok=False,
        category="unavailable",
        code="UNAVAILABLE",
        message=message,
        retryable=True,
    )


def timeout_probe(
    message: str = "The Python health check timed out before the local service answered.",
) -> HealthProbe:
    return HealthProbe(
        ok=False,
        category="failed",
        code="TIMEOUT",
        message=message,
        retryable=True,
    )


def invalid_probe(message: str = "The Python service returned an invalid response.") -> HealthProbe:
    return HealthProbe(
        ok=False,
        category="invalid",
        code="INVALID_RESPONSE",
        message=message,
        retryable=False,
    )


def resolve_health_target(settings_store: Any | None = None) -> HealthTarget:
    """Resolve the configured Local API loopback endpoint without opening it.

    A malformed settings document or an ephemeral port is reported, not guessed:
    this bridge will not invent a port or fall back to a different host. A
    missing settings document uses the shipped default port, which is what the
    Local API itself uses until the user changes it.
    """

    try:
        from api.config import ApiConfigError, validate_bind_host
        from api.settings import ApiSettingsError, ApiSettingsStore
    except ImportError:
        return HealthTarget("", 0, "settings", "The local API settings are unavailable.")

    try:
        store = settings_store if settings_store is not None else ApiSettingsStore()
        settings = store.load()
    except (ApiSettingsError, OSError, ValueError):
        return HealthTarget(
            "", 0, "settings", "The local API settings could not be read; no health probe was sent."
        )

    try:
        host = validate_bind_host(settings.host)
    except ApiConfigError:
        return HealthTarget(
            "", 0, "settings", "The local API is not configured for a literal loopback host."
        )
    port = int(settings.port)
    if port == 0:
        return HealthTarget(
            "",
            0,
            "settings",
            "The local API is configured for an ephemeral port; the desktop health bridge needs a fixed loopback port.",
        )
    if not 0 < port <= 65535:
        return HealthTarget("", 0, "settings", "The local API port is not valid.")
    return HealthTarget(host=host, port=port, source="settings")


def _http_failure(status: int, *, label: str) -> HealthProbe:
    if status in (401, 403):
        return HealthProbe(
            ok=False,
            category="unauthorized",
            code="AUTH_REQUIRED",
            message=f"The local Python service refused the {label} request.",
            retryable=False,
        )
    if status in (400, 404, 405, 422):
        return invalid_probe(f"The local Python service did not expose the expected {label} endpoint.")
    if status == 429 or status >= 500:
        return unavailable_probe("The local Python service is unavailable.")
    return HealthProbe(
        ok=False,
        category="failed",
        code="FAILED",
        message=f"The local Python service rejected the {label} check.",
        retryable=True,
    )


def _probe_local_status(
    *,
    path: str,
    expected_status: str,
    label: str,
    timeout_seconds: float = 1.5,
    target: HealthTarget | None = None,
) -> HealthProbe:
    """Read one fixed, unauthenticated Local API status endpoint."""

    resolved = target if target is not None else resolve_health_target()
    if not resolved.usable:
        return unavailable_probe(resolved.error or "No loopback Local API target is configured.")

    timeout = max(0.1, float(timeout_seconds))
    connection = http.client.HTTPConnection(resolved.host, resolved.port, timeout=timeout)
    try:
        connection.request(
            "GET",
            path,
            headers={"Accept": "application/json", "Connection": "close"},
        )
        response = connection.getresponse()
        body = response.read(LOCAL_API_HEALTH_BYTES + 1)
        if len(body) > LOCAL_API_HEALTH_BYTES:
            return invalid_probe(f"The Python {label} response exceeded the allowed size.")
        if response.status != 200:
            return _http_failure(response.status, label=label)
        content_type = str(response.getheader("Content-Type") or "")
        if not content_type.lower().startswith("application/json"):
            return invalid_probe(f"The Python {label} response was not JSON.")
        try:
            payload = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return invalid_probe(f"The Python {label} response was not valid JSON.")
        if not isinstance(payload, dict) or set(payload) != _RESULT_KEYS:
            return invalid_probe(
                f"The Python {label} response did not match the public {label} contract."
            )
        if payload.get("status") != expected_status:
            return invalid_probe(
                f"The Python {label} response did not report the expected status."
            )
        if payload.get("service") != LOCAL_API_SERVICE:
            return invalid_probe(f"The Python {label} response named a different service.")
        version = payload.get("contract_version")
        if not isinstance(version, str) or not version or len(version) > 64:
            return invalid_probe(
                f"The Python {label} response carried no usable contract version."
            )
        result = {
            "status": expected_status,
            "service": LOCAL_API_SERVICE,
            "contract_version": version,
        }
        return HealthProbe(ok=True, result=result, category="", code="", message="", retryable=False)
    except TimeoutError:
        return timeout_probe(
            f"The Python {label} check timed out before the local service answered."
        )
    except (ConnectionError, OSError):
        return unavailable_probe(
            "The local Python service is not reachable on its configured loopback endpoint."
        )
    finally:
        try:
            connection.close()
        except OSError:
            pass


def probe_local_health(
    *,
    timeout_seconds: float = 1.5,
    target: HealthTarget | None = None,
) -> HealthProbe:
    """Read ``GET /health`` from the configured loopback Local API."""

    return _probe_local_status(
        path=LOCAL_API_HEALTH_PATH,
        expected_status="ok",
        label="health",
        timeout_seconds=timeout_seconds,
        target=target,
    )


def probe_local_ready(
    *,
    timeout_seconds: float = 2.0,
    target: HealthTarget | None = None,
) -> HealthProbe:
    """Read ``GET /ready`` from the configured loopback Local API."""

    return _probe_local_status(
        path=LOCAL_API_READY_PATH,
        expected_status="ready",
        label="readiness",
        timeout_seconds=timeout_seconds,
        target=target,
    )


def probe_budget_seconds(timeout_ms: int) -> float:
    """The upstream budget left after reserving the caller's safety margin."""
    return max(
        PROBE_MINIMUM_SECONDS,
        (float(timeout_ms) / 1000.0) - PROBE_SAFETY_MARGIN_SECONDS,
    )


def _operation_response(
    request: object,
    *,
    operation: str,
    max_timeout_ms: int,
    expected_status: str,
    label: str,
    probe: Callable[[float], HealthProbe] | None,
    default_probe: Callable[[float], HealthProbe],
) -> tuple[int, dict[str, Any]]:
    validated, request_id, code = validate_operation_request(
        request,
        operation=operation,
        max_timeout_ms=max_timeout_ms,
    )
    if validated is None:
        message = (
            f"This bridge does not expose the requested operation; only {operation} is served here."
            if code == "UNSUPPORTED_OPERATION"
            else f"The desktop {label} request did not match DesktopOperationRequest.v1."
        )
        return 400, failure_response(
            operation=operation,
            request_id=request_id,
            category="invalid",
            code=code,
            message=message,
            retryable=False,
        )

    timeout_seconds = probe_budget_seconds(int(validated["timeout_ms"]))
    try:
        observation = (probe or default_probe)(timeout_seconds)
    except Exception:
        return 503, failure_response(
            operation=operation,
            request_id=request_id,
            category="unavailable",
            code="UNAVAILABLE",
            message=f"The Python {label} check could not be completed.",
            retryable=True,
        )

    if not isinstance(observation, HealthProbe):
        return 503, failure_response(
            operation=operation,
            request_id=request_id,
            category="failed",
            code="FAILED",
            message=f"The Python {label} check returned an invalid observation.",
            retryable=True,
        )

    if observation.ok:
        result = dict(observation.result or {})
        if (
            set(result) != _RESULT_KEYS
            or not all(isinstance(value, str) for value in result.values())
            or result.get("status") != expected_status
        ):
            return 502, failure_response(
                operation=operation,
                request_id=request_id,
                category="invalid",
                code="INVALID_RESPONSE",
                message=f"The Python {label} check returned an invalid result.",
                retryable=False,
            )
        return 200, success_response(operation=operation, request_id=request_id, result=result)

    if observation.code == "TIMEOUT":
        status = 504
    elif observation.category == "unauthorized":
        status = 401
    elif observation.category == "invalid":
        status = 502
    elif observation.category == "unavailable":
        status = 503
    else:
        status = 500
    return status, failure_response(
        operation=operation,
        request_id=request_id,
        category=observation.category,
        code=observation.code,
        message=observation.message,
        retryable=observation.retryable,
    )


def health_check_response(
    request: object,
    *,
    probe: Callable[[float], HealthProbe] | None = None,
) -> tuple[int, dict[str, Any]]:
    """Validate one health envelope and return one contract response."""

    return _operation_response(
        request,
        operation=HEALTH_OPERATION,
        max_timeout_ms=HEALTH_MAX_TIMEOUT_MS,
        expected_status="ok",
        label="health",
        probe=probe,
        default_probe=lambda timeout: probe_local_health(timeout_seconds=timeout),
    )


def ready_check_response(
    request: object,
    *,
    probe: Callable[[float], HealthProbe] | None = None,
) -> tuple[int, dict[str, Any]]:
    """Validate one readiness envelope and return one contract response."""

    return _operation_response(
        request,
        operation=READY_OPERATION,
        max_timeout_ms=READY_MAX_TIMEOUT_MS,
        expected_status="ready",
        label="readiness",
        probe=probe,
        default_probe=lambda timeout: probe_local_ready(timeout_seconds=timeout),
    )


__all__ = [
    "DESKTOP_CONTRACT_VERSION",
    "HEALTH_MAX_TIMEOUT_MS",
    "HEALTH_MIN_TIMEOUT_MS",
    "HEALTH_OPERATION",
    "HEALTH_ROUTE",
    "LOCAL_API_HEALTH_PATH",
    "LOCAL_API_READY_PATH",
    "LOCAL_API_SERVICE",
    "READY_MAX_TIMEOUT_MS",
    "READY_MIN_TIMEOUT_MS",
    "READY_OPERATION",
    "READY_ROUTE",
    "HealthProbe",
    "HealthTarget",
    "health_check_response",
    "invalid_probe",
    "probe_local_health",
    "probe_local_ready",
    "ready_check_response",
    "resolve_health_target",
    "timeout_probe",
    "unavailable_probe",
]
