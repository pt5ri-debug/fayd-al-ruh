"""Shared validation and response shapes for the desktop operation bridge.

R7-A0.02 introduced one operation-specific route. R7-A0.03 adds several
read-only operations, so the envelope validation, stable error mapping, and
response construction live here instead of being copied per operation.

The module is deliberately small and dependency-free. It never dispatches an
operation by name: each caller passes the one operation id it is allowed to
serve, so an unsupported id is refused rather than forwarded.
"""

from __future__ import annotations

import re
from typing import Any

DESKTOP_CONTRACT_VERSION = "1.0"
MIN_OPERATION_TIMEOUT_MS = 250
REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{7,127}$")
REQUEST_KEYS = frozenset({"contract_version", "operation", "request_id", "timeout_ms", "payload"})


def safe_request_id(value: object) -> str:
    """Return a bounded correlation id, or the stable placeholder."""
    if isinstance(value, str) and REQUEST_ID_RE.fullmatch(value):
        return value
    return "invalid-request"


def validate_operation_request(
    value: object,
    *,
    operation: str,
    max_timeout_ms: int,
    payload_keys: frozenset[str] | None = None,
) -> tuple[dict[str, Any] | None, str, str]:
    """Validate one exact ``DesktopOperationRequest.v1`` envelope.

    The returned code is ``""`` on success. With no ``payload_keys`` the payload
    must be empty. An operation that needs bounded input passes its exact key set
    and validates the values itself; no owner, actor, or credential can be
    smuggled into an ignored field because the request and payload keys are
    exact.
    """

    request_id = safe_request_id(value.get("request_id") if isinstance(value, dict) else None)
    if not isinstance(value, dict) or set(value) != REQUEST_KEYS:
        return None, request_id, "INVALID_REQUEST"
    if value.get("contract_version") != DESKTOP_CONTRACT_VERSION:
        return None, request_id, "INVALID_REQUEST"
    requested_operation = value.get("operation")
    if requested_operation != operation:
        code = "UNSUPPORTED_OPERATION" if isinstance(requested_operation, str) else "INVALID_REQUEST"
        return None, request_id, code
    if not isinstance(value.get("request_id"), str) or not REQUEST_ID_RE.fullmatch(value["request_id"]):
        return None, request_id, "INVALID_REQUEST"
    timeout = value.get("timeout_ms")
    if (
        isinstance(timeout, bool)
        or not isinstance(timeout, int)
        or timeout < MIN_OPERATION_TIMEOUT_MS
        or timeout > max_timeout_ms
    ):
        return None, request_id, "INVALID_REQUEST"
    payload = value.get("payload")
    if not isinstance(payload, dict):
        return None, request_id, "INVALID_REQUEST"
    if payload_keys is None:
        if payload:
            return None, request_id, "INVALID_REQUEST"
    elif set(payload) != payload_keys:
        return None, request_id, "INVALID_REQUEST"
    return value, request_id, ""


def failure_response(
    *,
    operation: str,
    request_id: str,
    category: str,
    code: str,
    message: str,
    retryable: bool,
) -> dict[str, Any]:
    """Build one stable failure envelope; callers choose the HTTP status."""
    return {
        "contract_version": DESKTOP_CONTRACT_VERSION,
        "operation": operation,
        "request_id": request_id,
        "ok": False,
        "error": {
            "category": category,
            "code": code,
            "message": message,
            "retryable": retryable,
        },
    }


def success_response(
    *,
    operation: str,
    request_id: str,
    result: dict[str, Any],
) -> dict[str, Any]:
    """Build one success envelope around an already validated result."""
    return {
        "contract_version": DESKTOP_CONTRACT_VERSION,
        "operation": operation,
        "request_id": request_id,
        "ok": True,
        "result": result,
    }


__all__ = [
    "DESKTOP_CONTRACT_VERSION",
    "MIN_OPERATION_TIMEOUT_MS",
    "REQUEST_ID_RE",
    "REQUEST_KEYS",
    "failure_response",
    "safe_request_id",
    "success_response",
    "validate_operation_request",
]
