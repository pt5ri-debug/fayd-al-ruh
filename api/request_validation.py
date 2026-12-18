"""Strict request parsing and contract validation for the local API."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from typing import Any
from urllib.parse import parse_qs

from core.memory_contracts import (
    CONTRACT_VERSION,
    ContractError,
    validate_promotion_request,
    validate_query,
    validate_record,
)

from api.response import ApiError

_RECORD_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,199}$")


def parse_json_object(raw: bytes) -> dict[str, Any]:
    """Parse one UTF-8 JSON object, rejecting duplicates and non-finite numbers."""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ApiError(400, "VALIDATION_FAILED", "The request body must be UTF-8 JSON.") from error
    try:
        value = json.loads(
            text,
            object_pairs_hook=_unique_object,
            parse_constant=_reject_constant,
        )
    except (json.JSONDecodeError, ValueError) as error:
        raise ApiError(400, "VALIDATION_FAILED", "The request body is not valid JSON.") from error
    if not isinstance(value, dict):
        raise ApiError(400, "VALIDATION_FAILED", "The request body must be a JSON object.")
    return value


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate field {key!r}")
        result[key] = value
    return result


def _reject_constant(value: str) -> Any:
    raise ValueError(f"non-finite number {value!r}")


def check_contract_version(payload: dict[str, Any]) -> None:
    """Reject an explicitly unsupported contract version before any work."""
    if "contract_version" not in payload:
        return
    version = payload["contract_version"]
    if version != CONTRACT_VERSION:
        raise ApiError(
            422,
            "UNSUPPORTED_CONTRACT_VERSION",
            "This build supports contract version 1.0 only.",
            details={"supported": CONTRACT_VERSION},
        )


def validate_query_payload(payload: dict[str, Any]) -> dict[str, Any]:
    check_contract_version(payload)
    try:
        return validate_query(payload)
    except ContractError as error:
        raise _contract_error("MemoryQuery.v1") from error


def validate_record_payload(payload: dict[str, Any]) -> dict[str, Any]:
    check_contract_version(payload)
    try:
        return validate_record(payload)
    except ContractError as error:
        raise _contract_error("MemoryRecord.v1") from error


def validate_promotion_payload(payload: dict[str, Any]) -> dict[str, Any]:
    check_contract_version(payload)
    try:
        return validate_promotion_request(payload)
    except ContractError as error:
        raise _contract_error("MemoryPromotionRequest.v1") from error


def _contract_error(contract: str) -> ApiError:
    return ApiError(
        422,
        "VALIDATION_FAILED",
        "The payload does not satisfy its versioned contract.",
        details={"contract": contract},
    )


def validate_record_id(value: str) -> str:
    """Return a safe record id, or raise a 400 before any store is reached."""
    text = str(value or "").strip()
    if not _RECORD_ID_RE.fullmatch(text):
        raise ApiError(400, "VALIDATION_FAILED", "The record id is not valid.")
    return text


def query_values(query_string: str, *, allowed: set[str]) -> dict[str, str]:
    """Parse a query string, rejecting duplicate and unknown parameters."""
    parsed = parse_qs(query_string, keep_blank_values=True, strict_parsing=False)
    result: dict[str, str] = {}
    for key, values in parsed.items():
        if key not in allowed:
            raise ApiError(400, "VALIDATION_FAILED", "The request has an unsupported query parameter.")
        if len(values) != 1:
            raise ApiError(400, "VALIDATION_FAILED", "A query parameter may appear only once.")
        result[key] = values[0]
    return result


def query_int(
    values: dict[str, str],
    name: str,
    *,
    default: int,
    minimum: int,
    maximum: int,
) -> int:
    raw = values.get(name)
    if raw is None:
        return default
    try:
        value = int(raw, 10)
    except ValueError as error:
        raise ApiError(400, "VALIDATION_FAILED", f"The {name} parameter must be an integer.") from error
    if not minimum <= value <= maximum:
        raise ApiError(
            400,
            "VALIDATION_FAILED",
            f"The {name} parameter must be between {minimum} and {maximum}.",
        )
    return value


def as_datetime(value: Any, field: str) -> datetime | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo is not None else value.replace(tzinfo=UTC)
    if not isinstance(value, str):
        raise ApiError(422, "VALIDATION_FAILED", f"{field} must be an RFC 3339 string.")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise ApiError(422, "VALIDATION_FAILED", f"{field} must be an RFC 3339 string.") from error
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)


def require_string(payload: dict[str, Any], field: str, *, allow_empty: bool = False) -> str:
    value = payload.get(field)
    if not isinstance(value, str) or (not allow_empty and not value.strip()):
        raise ApiError(422, "VALIDATION_FAILED", f"{field} must be a non-empty string.")
    return value


def optional_string(payload: dict[str, Any], field: str, default: str = "") -> str:
    value = payload.get(field, default)
    if not isinstance(value, str):
        raise ApiError(422, "VALIDATION_FAILED", f"{field} must be a string.")
    return value


def optional_number(payload: dict[str, Any], field: str, default: float) -> float:
    value = payload.get(field, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ApiError(422, "VALIDATION_FAILED", f"{field} must be a number.")
    return float(value)


def string_list(payload: dict[str, Any], field: str) -> tuple[str, ...]:
    value = payload.get(field, [])
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise ApiError(422, "VALIDATION_FAILED", f"{field} must be an array of strings.")
    return tuple(value)


def relation_list(payload: dict[str, Any], field: str) -> tuple[tuple[str, str, str], ...]:
    value = payload.get(field, [])
    if not isinstance(value, list):
        raise ApiError(422, "VALIDATION_FAILED", f"{field} must be an array.")
    relations: list[tuple[str, str, str]] = []
    for item in value:
        if (
            not isinstance(item, list)
            or len(item) != 3
            or any(not isinstance(part, str) for part in item)
        ):
            raise ApiError(
                422,
                "VALIDATION_FAILED",
                f"{field} must contain exactly three strings per relation.",
            )
        relations.append((item[0], item[1], item[2]))
    return tuple(relations)


__all__ = [
    "as_datetime",
    "check_contract_version",
    "optional_number",
    "optional_string",
    "parse_json_object",
    "query_int",
    "query_values",
    "relation_list",
    "require_string",
    "string_list",
    "validate_promotion_payload",
    "validate_query_payload",
    "validate_record_id",
    "validate_record_payload",
]
