"""JSON response and error envelopes for the local API."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from core.memory_contracts import CONTRACT_VERSION

CONTENT_TYPE_JSON = "application/json; charset=utf-8"


@dataclass
class ApiError(Exception):
    """One controlled HTTP error, with a safe client-facing envelope."""

    status: int
    code: str
    message: str
    details: dict[str, Any] | None = None
    headers: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        Exception.__init__(self, self.message)

    def payload(self) -> dict[str, Any]:
        error: dict[str, Any] = {
            "code": self.code,
            "message": self.message,
            "at": datetime.now(UTC).isoformat(),
        }
        if self.details:
            error["details"] = self.details
        return {"contract_version": CONTRACT_VERSION, "error": error}


def error_payload(
    code: str,
    message: str,
    *,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """A contract-shaped error body with no memory content or secret."""
    return ApiError(500, code, message, details=details).payload()


def authentication_error() -> ApiError:
    """A generic 401 that does not reveal whether an owner or record exists."""
    return ApiError(
        401,
        "MEMORY_DENIED",
        "A valid bearer token is required.",
        details={"reason": "authentication_required"},
        headers={"WWW-Authenticate": 'Bearer realm="fayd-local-api"'},
    )


def json_bytes(payload: Any) -> bytes:
    """Encode a response deterministically and without NaN/Infinity."""
    return json.dumps(
        payload,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")


__all__ = [
    "CONTENT_TYPE_JSON",
    "ApiError",
    "authentication_error",
    "error_payload",
    "json_bytes",
]
