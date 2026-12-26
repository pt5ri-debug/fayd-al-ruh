"""The one approved desktop health operation.

R7-A0.01 measured ``GET /health`` as the only capability whose Python operation
exists and whose authorization semantics are already established: it returns
three fixed fields, reads no owner store, carries no token, and exposes no
memory content.

This module is the narrow server-side half of the first React-to-Python slice.
The desktop workspace server calls :func:`health_check_response` for one exact
route and one exact operation. It never proxies another path, never forwards a
bearer token, and never accepts an owner or actor from the frontend.
"""

from __future__ import annotations

import http.client
import json
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

DESKTOP_CONTRACT_VERSION = "1.0"
HEALTH_OPERATION = "health.check"
LOCAL_API_SERVICE = "fayd-al-ruh-local-api"
LOCAL_API_HEALTH_PATH = "/health"

HEALTH_MIN_TIMEOUT_MS = 250
HEALTH_MAX_TIMEOUT_MS = 3_000
DESKTOP_HEALTH_BODY_BYTES = 4_096
LOCAL_API_HEALTH_BYTES = 65_536

_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{7,127}$")
_REQUEST_KEYS = frozenset({"contract_version", "operation", "request_id", "timeout_ms", "payload"})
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
    """One normalized health observation.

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


def timeout_probe() -> HealthProbe:
    return HealthProbe(
        ok=False,
        category="failed",
        code="TIMEOUT",
        message="The Python health check timed out before the local service answered.",
        retryable=True,
    )


def invalid_probe(message: str = "The Python service returned an invalid health response.") -> HealthProbe:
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


def _http_failure(status: int) -> HealthProbe:
    if status in (401, 403):
        return HealthProbe(
            ok=False,
            category="unauthorized",
            code="AUTH_REQUIRED",
            message="The local Python service refused the health request.",
            retryable=False,
        )
    if status in (400, 404, 405, 422):
        return invalid_probe("The local Python service did not expose the expected health endpoint.")
    if status == 429 or status >= 500:
        return unavailable_probe("The local Python service is unavailable.")
    return HealthProbe(
        ok=False,
        category="failed",
        code="FAILED",
        message="The local Python service rejected the health check.",
        retryable=True,
    )


def probe_local_health(
    *,
    timeout_seconds: float = 1.5,
    target: HealthTarget | None = None,
) -> HealthProbe:
    """Read ``GET /health`` from the configured loopback Local API.

    The request deliberately carries no ``Authorization`` header and no owner
    identifier. The response is accepted only when it is the documented three
    public fields of the existing health handler.
    """

    resolved = target if target is not None else resolve_health_target()
    if not resolved.usable:
        return unavailable_probe(resolved.error or "No loopback Local API target is configured.")

    timeout = max(0.1, float(timeout_seconds))
    connection = http.client.HTTPConnection(resolved.host, resolved.port, timeout=timeout)
    try:
        connection.request(
            "GET",
            LOCAL_API_HEALTH_PATH,
            headers={"Accept": "application/json", "Connection": "close"},
        )
        response = connection.getresponse()
        body = response.read(LOCAL_API_HEALTH_BYTES + 1)
        if len(body) > LOCAL_API_HEALTH_BYTES:
            return invalid_probe("The Python health response exceeded the allowed size.")
        if response.status != 200:
            return _http_failure(response.status)
        content_type = str(response.getheader("Content-Type") or "")
        if not content_type.lower().startswith("application/json"):
            return invalid_probe("The Python health response was not JSON.")
        try:
            payload = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return invalid_probe("The Python health response was not valid JSON.")
        if not isinstance(payload, dict) or set(payload) != _RESULT_KEYS:
            return invalid_probe("The Python health response did not match the public health contract.")
        if payload.get("status") != "ok":
            return invalid_probe("The Python health response did not report the service as ok.")
        if payload.get("service") != LOCAL_API_SERVICE:
            return invalid_probe("The Python health response named a different service.")
        version = payload.get("contract_version")
        if not isinstance(version, str) or not version or len(version) > 64:
            return invalid_probe("The Python health response carried no usable contract version.")
        result = {
            "status": "ok",
            "service": LOCAL_API_SERVICE,
            "contract_version": version,
        }
        return HealthProbe(ok=True, result=result, category="", code="", message="", retryable=False)
    except TimeoutError:
        return timeout_probe()
    except (ConnectionError, OSError):
        return unavailable_probe("The local Python service is not reachable on its configured loopback endpoint.")
    finally:
        try:
            connection.close()
        except OSError:
            pass


def _failure(
    *,
    request_id: str,
    status: int,
    category: str,
    code: str,
    message: str,
    retryable: bool,
) -> tuple[int, dict[str, Any]]:
    return status, {
        "contract_version": DESKTOP_CONTRACT_VERSION,
        "operation": HEALTH_OPERATION,
        "request_id": request_id,
        "ok": False,
        "error": {
            "category": category,
            "code": code,
            "message": message,
            "retryable": retryable,
        },
    }


def _safe_request_id(value: object) -> str:
    if isinstance(value, str) and _REQUEST_ID_RE.fullmatch(value):
        return value
    return "invalid-request"


def _valid_request(value: object) -> tuple[dict[str, Any] | None, str, str]:
    request_id = _safe_request_id(value.get("request_id") if isinstance(value, dict) else None)
    if not isinstance(value, dict) or set(value) != _REQUEST_KEYS:
        return None, request_id, "INVALID_REQUEST"
    if value.get("contract_version") != DESKTOP_CONTRACT_VERSION:
        return None, request_id, "INVALID_REQUEST"
    operation = value.get("operation")
    if operation != HEALTH_OPERATION:
        code = "UNSUPPORTED_OPERATION" if isinstance(operation, str) else "INVALID_REQUEST"
        return None, request_id, code
    if not isinstance(value.get("request_id"), str) or not _REQUEST_ID_RE.fullmatch(value["request_id"]):
        return None, request_id, "INVALID_REQUEST"
    timeout = value.get("timeout_ms")
    if (
        isinstance(timeout, bool)
        or not isinstance(timeout, int)
        or timeout < HEALTH_MIN_TIMEOUT_MS
        or timeout > HEALTH_MAX_TIMEOUT_MS
    ):
        return None, request_id, "INVALID_REQUEST"
    payload = value.get("payload")
    if not isinstance(payload, dict) or payload:
        return None, request_id, "INVALID_REQUEST"
    return value, request_id, ""


def health_check_response(
    request: object,
    *,
    probe: Callable[[float], HealthProbe] | None = None,
) -> tuple[int, dict[str, Any]]:
    """Validate one desktop envelope and return one contract response.

    The function is deliberately operation-specific. An unsupported operation
    is refused rather than forwarded, which is what keeps this from becoming a
    generic Python invocation bridge.
    """

    validated, request_id, code = _valid_request(request)
    if validated is None:
        message = (
            "This bridge exposes only the health.check operation."
            if code == "UNSUPPORTED_OPERATION"
            else "The desktop health request did not match DesktopOperationRequest.v1."
        )
        return _failure(
            request_id=request_id,
            status=400,
            category="invalid",
            code=code,
            message=message,
            retryable=False,
        )

    timeout_seconds = int(validated["timeout_ms"]) / 1000.0
    try:
        observation = (probe or (lambda timeout: probe_local_health(timeout_seconds=timeout)))(
            timeout_seconds
        )
    except Exception:
        return _failure(
            request_id=request_id,
            status=503,
            category="unavailable",
            code="UNAVAILABLE",
            message="The Python health check could not be completed.",
            retryable=True,
        )

    if not isinstance(observation, HealthProbe):
        return _failure(
            request_id=request_id,
            status=503,
            category="failed",
            code="FAILED",
            message="The Python health check returned an invalid observation.",
            retryable=True,
        )

    if observation.ok:
        result = dict(observation.result or {})
        if set(result) != _RESULT_KEYS or not all(isinstance(value, str) for value in result.values()):
            return _failure(
                request_id=request_id,
                status=502,
                category="invalid",
                code="INVALID_RESPONSE",
                message="The Python health check returned an invalid result.",
                retryable=False,
            )
        return 200, {
            "contract_version": DESKTOP_CONTRACT_VERSION,
            "operation": HEALTH_OPERATION,
            "request_id": request_id,
            "ok": True,
            "result": result,
        }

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
    return _failure(
        request_id=request_id,
        status=status,
        category=observation.category,
        code=observation.code,
        message=observation.message,
        retryable=observation.retryable,
    )


__all__ = [
    "DESKTOP_CONTRACT_VERSION",
    "HEALTH_MAX_TIMEOUT_MS",
    "HEALTH_MIN_TIMEOUT_MS",
    "HEALTH_OPERATION",
    "LOCAL_API_HEALTH_PATH",
    "LOCAL_API_SERVICE",
    "HealthProbe",
    "HealthTarget",
    "health_check_response",
    "invalid_probe",
    "probe_local_health",
    "resolve_health_target",
    "timeout_probe",
    "unavailable_probe",
]
