"""Public application metadata and runtime-capability operations.

These operations are deliberately not owner-scoped:

* ``app.info`` reads the project's single version string, whether the process is
  a source checkout or a frozen build, the Python major/minor version, the
  default interface, and the offline guard state. It reads no document,
  database, preference, model, or owner store.
* ``app.features`` reports whether a fixed set of non-character optional
  runtime features is usable. It returns only the feature key, its shipped
  title, and a closed availability state -- never a path, import error,
  installation command, model file, or character-private setting.

Both operations are served by fixed same-origin desktop routes. The caller
chooses neither a Python function nor a URL.
"""

from __future__ import annotations

import re
import sys
from collections.abc import Callable, Mapping
from typing import Any

from api.desktop_contract import (
    failure_response,
    success_response,
    validate_operation_request,
)
from api.desktop_routes import APP_FEATURES_ROUTE, APP_INFO_ROUTE

APP_INFO_OPERATION = "app.info"
APP_FEATURES_OPERATION = "app.features"

APP_INFO_MAX_TIMEOUT_MS = 3_000
APP_FEATURES_MAX_TIMEOUT_MS = 3_000

#: General runtime features only. Character/model-mouth installation state is
#: intentionally excluded so this operation cannot become a persona inventory.
PUBLIC_FEATURE_KEYS: tuple[str, ...] = (
    "pdf",
    "ocr",
    "pptx",
    "image",
    "docs",
    "presentation",
    "piper",
    "qwen-asr",
    "qwen-tts",
    "audio.cpp",
    "training",
)

FEATURE_STATES = frozenset({"available", "missing_packages", "needs_system"})
PACKAGING_STATES = frozenset({"source", "frozen"})
OFFLINE_STATES = frozenset({"enforced", "requested", "not_enforced"})

_APP_INFO_KEYS = frozenset(
    {"name", "version", "packaging", "python_version", "default_interface", "offline"}
)
_FEATURE_KEYS = frozenset({"key", "title", "state"})
_PYTHON_VERSION_RE = re.compile(r"^\d{1,2}\.\d{1,2}$")
_VERSION_RE = re.compile(r"^[0-9A-Za-z][0-9A-Za-z.+_-]{0,63}$")


def _packaging() -> str:
    from core.paths import is_frozen

    return "frozen" if is_frozen() else "source"


def _offline_state() -> str:
    from core.offline import guard_active, offline_requested

    if guard_active():
        return "enforced"
    if offline_requested():
        return "requested"
    return "not_enforced"


def app_info() -> dict[str, str]:
    """Read the public build metadata from the project's existing sources."""

    from core.version import __version__

    return {
        "name": "Fayd Al-Ruh",
        "version": str(__version__),
        "packaging": _packaging(),
        "python_version": f"{sys.version_info.major}.{sys.version_info.minor}",
        "default_interface": "tkinter",
        "offline": _offline_state(),
    }


def _feature_state(python_ok: bool, system_ok: bool) -> str:
    if not python_ok:
        return "missing_packages"
    if not system_ok:
        return "needs_system"
    return "available"


def app_features() -> list[dict[str, str]]:
    """Read a fixed, non-character set of optional runtime features."""

    from core.optional_deps import FEATURES, status

    rows: list[dict[str, str]] = []
    for key in PUBLIC_FEATURE_KEYS:
        spec = FEATURES[key]
        detail = status(key)
        rows.append(
            {
                "key": key,
                "title": spec.title,
                "state": _feature_state(detail.python_ok, detail.system_ok),
            }
        )
    return rows


def _valid_app_info(value: object) -> dict[str, str] | None:
    if not isinstance(value, Mapping) or set(value) != _APP_INFO_KEYS:
        return None
    result = {str(key): item for key, item in value.items()}
    if not all(isinstance(item, str) for item in result.values()):
        return None
    if not 1 <= len(result["name"]) <= 64:
        return None
    if not _VERSION_RE.fullmatch(result["version"]):
        return None
    if result["packaging"] not in PACKAGING_STATES:
        return None
    if not _PYTHON_VERSION_RE.fullmatch(result["python_version"]):
        return None
    if result["default_interface"] != "tkinter":
        return None
    if result["offline"] not in OFFLINE_STATES:
        return None
    return result


def _valid_features(value: object) -> list[dict[str, str]] | None:
    if not isinstance(value, (list, tuple)) or len(value) > len(PUBLIC_FEATURE_KEYS):
        return None
    rows: list[dict[str, str]] = []
    seen: set[str] = set()
    for row in value:
        if not isinstance(row, Mapping) or set(row) != _FEATURE_KEYS:
            return None
        if not all(isinstance(raw, str) for raw in row.values()):
            return None
        item = {str(key): raw for key, raw in row.items()}
        key = item["key"]
        if key not in PUBLIC_FEATURE_KEYS or key in seen:
            return None
        if not 1 <= len(item["title"]) <= 128:
            return None
        if item["state"] not in FEATURE_STATES:
            return None
        seen.add(key)
        rows.append(item)
    return rows


def _validate_or_error(
    request: object,
    *,
    operation: str,
    max_timeout_ms: int,
    label: str,
) -> tuple[dict[str, Any] | None, str, tuple[int, dict[str, Any]] | None]:
    validated, request_id, code = validate_operation_request(
        request,
        operation=operation,
        max_timeout_ms=max_timeout_ms,
    )
    if validated is not None:
        return validated, request_id, None
    message = (
        f"This bridge does not expose the requested operation; only {operation} is served here."
        if code == "UNSUPPORTED_OPERATION"
        else f"The desktop {label} request did not match DesktopOperationRequest.v1."
    )
    return (
        None,
        request_id,
        (
            400,
            failure_response(
                operation=operation,
                request_id=request_id,
                category="invalid",
                code=code,
                message=message,
                retryable=False,
            ),
        ),
    )


def app_info_response(
    request: object,
    *,
    info_provider: Callable[[], Mapping[str, str]] | None = None,
) -> tuple[int, dict[str, Any]]:
    """Validate one app-info envelope and return one contract response."""

    _validated, request_id, rejected = _validate_or_error(
        request,
        operation=APP_INFO_OPERATION,
        max_timeout_ms=APP_INFO_MAX_TIMEOUT_MS,
        label="application information",
    )
    if rejected is not None:
        return rejected

    try:
        result = _valid_app_info((info_provider or app_info)())
    except Exception:
        return 503, failure_response(
            operation=APP_INFO_OPERATION,
            request_id=request_id,
            category="unavailable",
            code="UNAVAILABLE",
            message="The Python application information could not be read.",
            retryable=True,
        )
    if result is None:
        return 502, failure_response(
            operation=APP_INFO_OPERATION,
            request_id=request_id,
            category="invalid",
            code="INVALID_RESPONSE",
            message="The Python application information did not match its public contract.",
            retryable=False,
        )
    return 200, success_response(
        operation=APP_INFO_OPERATION,
        request_id=request_id,
        result=result,
    )


def app_features_response(
    request: object,
    *,
    features_provider: Callable[[], object] | None = None,
) -> tuple[int, dict[str, Any]]:
    """Validate one app-features envelope and return one contract response."""

    _validated, request_id, rejected = _validate_or_error(
        request,
        operation=APP_FEATURES_OPERATION,
        max_timeout_ms=APP_FEATURES_MAX_TIMEOUT_MS,
        label="runtime capability",
    )
    if rejected is not None:
        return rejected

    try:
        rows = _valid_features((features_provider or app_features)())
    except Exception:
        return 503, failure_response(
            operation=APP_FEATURES_OPERATION,
            request_id=request_id,
            category="unavailable",
            code="UNAVAILABLE",
            message="The Python runtime capability information could not be read.",
            retryable=True,
        )
    if rows is None:
        return 502, failure_response(
            operation=APP_FEATURES_OPERATION,
            request_id=request_id,
            category="invalid",
            code="INVALID_RESPONSE",
            message="The Python runtime capability information did not match its public contract.",
            retryable=False,
        )
    return 200, success_response(
        operation=APP_FEATURES_OPERATION,
        request_id=request_id,
        result={"features": rows},
    )


__all__ = [
    "APP_FEATURES_MAX_TIMEOUT_MS",
    "APP_FEATURES_OPERATION",
    "APP_FEATURES_ROUTE",
    "APP_INFO_MAX_TIMEOUT_MS",
    "APP_INFO_OPERATION",
    "APP_INFO_ROUTE",
    "FEATURE_STATES",
    "OFFLINE_STATES",
    "PACKAGING_STATES",
    "PUBLIC_FEATURE_KEYS",
    "app_features",
    "app_features_response",
    "app_info",
    "app_info_response",
]
