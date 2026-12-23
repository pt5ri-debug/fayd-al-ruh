"""Contract validation at the Unified Memory API boundary.

The Phase 1 contracts are JSON Schema Draft 2020-12 documents under
``contracts/json-schema/v1``. This module is the **runtime** consumer of those
files: it validates a payload before the memory layer acts on it and stamps the
API-boundary ``contract_version`` (D15). It deliberately uses only the standard
library and implements the structural subset the contracts need -- no mandatory
``jsonschema`` dependency (D17).

What it checks: object shape, required fields, types, enums, consts, bounds,
``additionalProperties: false``, array items/prefixItems, and local or
relative-file ``$ref``. What it does **not** check: full JSON Schema semantics
(patterns, conditional schemas, annotation behaviour) or full OpenAPI
conformance. The full registry checker remains ``tools/validate_contracts.py``.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_DIR = ROOT / "contracts" / "json-schema" / "v1"

CONTRACT_VERSION = "1.0"

CONTRACT_FILES: dict[str, str] = {
    "MemoryRecord.v1": "memory-record.v1.schema.json",
    "LearningRecord.v1": "learning-record.v1.schema.json",
    "AccessDecision.v1": "access-decision.v1.schema.json",
    "AuditEvent.v1": "audit-event.v1.schema.json",
    "Error.v1": "error.v1.schema.json",
    "MemoryQuery.v1": "memory-query.v1.schema.json",
    "MemorySearchResult.v1": "memory-search-result.v1.schema.json",
    "MemoryPromotionRequest.v1": "memory-promotion-request.v1.schema.json",
    "MemoryPromotionResult.v1": "memory-promotion-result.v1.schema.json",
    "CharacterIdentity.v1": "character-identity.v1.schema.json",
    "MemoryReferenceValidationResult.v1": "memory-reference-validation-result.v1.schema.json",
    "MemoryReferenceValidationPolicy.v1": "memory-reference-validation-policy.v1.schema.json",
}

_DATE_TIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})$")


class ContractError(ValueError):
    """A payload does not satisfy its versioned contract."""


def contract_path(name: str) -> Path:
    """The schema file for ``name`` (raises ``KeyError`` for an unknown name)."""
    return SCHEMA_DIR / CONTRACT_FILES[name]


def load_contract(name: str) -> dict[str, Any]:
    """Load one contract schema."""
    return json.loads(contract_path(name).read_text(encoding="utf-8"))


def with_contract_version(payload: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of ``payload`` with the API-boundary version stamped.

    The stored records and legacy serializers never carry ``contract_version``
    (D15); only the API boundary does.
    """
    stamped = dict(payload)
    stamped.setdefault("contract_version", CONTRACT_VERSION)
    return stamped


def validate_contract(name: str, payload: Any) -> None:
    """Validate ``payload`` against ``name``, raising :class:`ContractError`."""
    schema = load_contract(name)
    path = contract_path(name)
    errors = _validate(payload, schema, schema, path, "$")
    if errors:
        raise ContractError(f"{name}: " + "; ".join(errors))


def validate_query(payload: dict[str, Any]) -> dict[str, Any]:
    """Stamp and validate a ``MemoryQuery.v1`` payload."""
    stamped = with_contract_version(payload)
    validate_contract("MemoryQuery.v1", stamped)
    return stamped


def validate_record(payload: dict[str, Any]) -> dict[str, Any]:
    """Stamp and validate a ``MemoryRecord.v1`` payload."""
    stamped = with_contract_version(payload)
    validate_contract("MemoryRecord.v1", stamped)
    return stamped


def validate_audit_event(payload: dict[str, Any]) -> dict[str, Any]:
    """Stamp and validate an ``AuditEvent.v1`` payload."""
    stamped = with_contract_version(payload)
    validate_contract("AuditEvent.v1", stamped)
    return stamped


def validate_promotion_request(payload: dict[str, Any]) -> dict[str, Any]:
    """Stamp and validate a ``MemoryPromotionRequest.v1`` payload."""
    stamped = with_contract_version(payload)
    validate_contract("MemoryPromotionRequest.v1", stamped)
    return stamped


def validate_promotion_result(payload: dict[str, Any]) -> dict[str, Any]:
    """Stamp and validate a ``MemoryPromotionResult.v1`` payload."""
    stamped = with_contract_version(payload)
    validate_contract("MemoryPromotionResult.v1", stamped)
    return stamped


def validate_reference_validation_result(payload: dict[str, Any]) -> dict[str, Any]:
    """Stamp and validate a ``MemoryReferenceValidationResult.v1`` payload."""
    stamped = with_contract_version(payload)
    validate_contract("MemoryReferenceValidationResult.v1", stamped)
    return stamped


def validate_reference_validation_policy(payload: dict[str, Any]) -> dict[str, Any]:
    """Stamp and validate a ``MemoryReferenceValidationPolicy.v1`` payload."""
    stamped = with_contract_version(payload)
    validate_contract("MemoryReferenceValidationPolicy.v1", stamped)
    return stamped


def record_payload(record: Any) -> dict[str, Any]:
    """A ``MemoryRecord.v1`` payload for a real :class:`MemoryRecord`."""
    payload = with_contract_version(record.to_primitive())
    validate_contract("MemoryRecord.v1", payload)
    return payload


def search_result_payload(report: Any) -> dict[str, Any]:
    """A ``MemorySearchResult.v1`` payload for a real ``RetrievalReport``."""
    hits: list[dict[str, Any]] = []
    for hit in report.hits:
        hits.append(
            {
                "record": record_payload(hit.record),
                "score": hit.score,
                "signals": {
                    "relevance": hit.signals.relevance,
                    "semantic": hit.signals.semantic,
                    "recency": hit.signals.recency,
                    "frequency": hit.signals.frequency,
                    "importance": hit.signals.importance,
                    "source_quality": hit.signals.source_quality,
                },
                "matched_terms": list(hit.matched_terms),
                "via": hit.via,
            }
        )
    payload = {
        "contract_version": CONTRACT_VERSION,
        "query": report.query,
        "hits": hits,
        "scanned": report.scanned,
        "skipped": report.skipped,
        "semantic_used": report.semantic_used,
        "terms": list(report.terms),
        "reasons": list(report.reasons),
    }
    validate_contract("MemorySearchResult.v1", payload)
    return payload


def _type_ok(value: Any, expected: str) -> bool:
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "null":
        return value is None
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return True


def _resolve_ref(ref: str, document: Any, document_path: Path) -> tuple[Any, Any, Path]:
    file_part, _, fragment = ref.partition("#")
    if file_part:
        target_path = (document_path.parent / file_part).resolve()
        target_document = json.loads(target_path.read_text(encoding="utf-8"))
    else:
        target_path = document_path
        target_document = document
    if not fragment:
        return target_document, target_document, target_path
    current: Any = target_document
    for token in fragment.lstrip("/").split("/"):
        token = token.replace("~1", "/").replace("~0", "~")
        current = current[int(token)] if isinstance(current, list) else current[token]
    return current, target_document, target_path


def _validate(
    instance: Any,
    schema: Any,
    document: Any,
    document_path: Path,
    pointer: str,
) -> list[str]:
    if not isinstance(schema, dict):
        return [f"{pointer}: schema is not an object"]
    errors: list[str] = []

    ref = schema.get("$ref")
    if isinstance(ref, str):
        try:
            target, target_document, target_path = _resolve_ref(ref, document, document_path)
        except (OSError, KeyError, IndexError, ValueError) as error:
            return [f"{pointer}: unresolved $ref {ref!r} ({error})"]
        errors.extend(_validate(instance, target, target_document, target_path, pointer))
        schema = {key: value for key, value in schema.items() if key != "$ref"}

    if "const" in schema and instance != schema["const"]:
        errors.append(f"{pointer}: expected const {schema['const']!r}")
    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{pointer}: {instance!r} is not one of {schema['enum']!r}")

    expected_type = schema.get("type")
    if expected_type is not None:
        types = expected_type if isinstance(expected_type, list) else [expected_type]
        if not any(_type_ok(instance, item) for item in types):
            errors.append(f"{pointer}: expected type {types!r}, got {type(instance).__name__}")

    if isinstance(instance, dict):
        for field in schema.get("required", []):
            if field not in instance:
                errors.append(f"{pointer}: missing required field {field!r}")
        properties = schema.get("properties", {})
        for key, value in instance.items():
            if key in properties:
                errors.extend(
                    _validate(value, properties[key], document, document_path, f"{pointer}.{key}")
                )
            elif schema.get("additionalProperties") is False:
                errors.append(f"{pointer}: unexpected field {key!r}")

    if isinstance(instance, list):
        prefix = schema.get("prefixItems", [])
        for index, item_schema in enumerate(prefix):
            if index < len(instance):
                errors.extend(
                    _validate(instance[index], item_schema, document, document_path, f"{pointer}[{index}]")
                )
        items = schema.get("items", True)
        if items is False and len(instance) > len(prefix):
            errors.append(f"{pointer}: too many items")
        elif isinstance(items, dict):
            for index in range(len(prefix), len(instance)):
                errors.extend(
                    _validate(instance[index], items, document, document_path, f"{pointer}[{index}]")
                )
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append(f"{pointer}: fewer than {schema['minItems']} items")
        if "maxItems" in schema and len(instance) > schema["maxItems"]:
            errors.append(f"{pointer}: more than {schema['maxItems']} items")
        if schema.get("uniqueItems"):
            encoded = {json.dumps(item, sort_keys=True) for item in instance}
            if len(encoded) != len(instance):
                errors.append(f"{pointer}: items are not unique")

    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append(f"{pointer}: shorter than {schema['minLength']} characters")
        if "maxLength" in schema and len(instance) > schema["maxLength"]:
            errors.append(f"{pointer}: longer than {schema['maxLength']} characters")
        if schema.get("format") == "date-time" and not _DATE_TIME_RE.match(instance):
            errors.append(f"{pointer}: not an RFC 3339 date-time")

    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append(f"{pointer}: below minimum {schema['minimum']}")
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append(f"{pointer}: above maximum {schema['maximum']}")

    for sub_schema in schema.get("allOf", []):
        errors.extend(_validate(instance, sub_schema, document, document_path, pointer))
    if "anyOf" in schema:
        if not any(not _validate(instance, sub, document, document_path, pointer) for sub in schema["anyOf"]):
            errors.append(f"{pointer}: does not match any anyOf branch")
    if "oneOf" in schema:
        matches = sum(
            1 for sub in schema["oneOf"] if not _validate(instance, sub, document, document_path, pointer)
        )
        if matches != 1:
            errors.append(f"{pointer}: matches {matches} oneOf branches (expected 1)")

    return errors


__all__ = [
    "CONTRACT_FILES",
    "CONTRACT_VERSION",
    "ContractError",
    "contract_path",
    "load_contract",
    "record_payload",
    "search_result_payload",
    "validate_audit_event",
    "validate_contract",
    "validate_promotion_request",
    "validate_promotion_result",
    "validate_query",
    "validate_record",
    "validate_reference_validation_policy",
    "validate_reference_validation_result",
    "with_contract_version",
]
