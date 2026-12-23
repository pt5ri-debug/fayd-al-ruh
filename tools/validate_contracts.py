#!/usr/bin/env python3
"""Lightweight structural checks for the Phase 1 Unified Memory contracts.

This utility uses the Python standard library only. It is **not** a complete
JSON Schema or OpenAPI validator: it checks structure, required fields, types,
enums, bounds, internal/external ``$ref`` resolution, examples, and the registered
contract registry. It does not implement every JSON Schema keyword (for
example ``pattern``, ``format`` beyond a date-time sanity check, conditional
schemas, or annotation semantics). A standards validator may be used later as
an optional development dependency; Phase 1 deliberately adds none.

Run:

    python tools/validate_contracts.py

Exit code 0 means every structural check passed; 1 means at least one failed.
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_DIR = ROOT / "contracts" / "json-schema" / "v1"
OPENAPI_PATH = ROOT / "contracts" / "openapi" / "v1" / "openapi.json"

DRAFT_2020_12 = "https://json-schema.org/draft/2020-12/schema"
SUPPORTED_MAJOR = 1

#: The authoritative registered-contract inventory (Phase 1 plus M.15A additions).
CONTRACTS: dict[str, str] = {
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

_OPENAPI_VERSION_RE = re.compile(r"^3\.1\.\d+$")
_DATE_TIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})$")


@dataclass(frozen=True)
class Check:
    """One named structural check and its outcome."""

    name: str
    ok: bool
    detail: str = ""


def load_json(path: Path) -> Any:
    """Parse a JSON file, raising a readable ``ValueError`` on failure."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise ValueError(f"missing file: {path}") from error
    except json.JSONDecodeError as error:
        raise ValueError(f"invalid JSON in {path}: {error}") from error


def contract_major(version: str) -> int | None:
    """Return the major component of a ``major.minor`` version, or ``None``."""
    parts = str(version).split(".")
    if len(parts) < 2 or not parts[0].isdigit():
        return None
    return int(parts[0])


def supports_version(version: str) -> bool:
    """True when this build supports the contract version (major 1 only)."""
    return contract_major(version) == SUPPORTED_MAJOR


def _json_pointer(document: Any, pointer: str) -> Any:
    if pointer in ("", "/"):
        return document
    if not pointer.startswith("/"):
        raise ValueError(f"unsupported JSON pointer: {pointer!r}")
    current = document
    for raw in pointer.lstrip("/").split("/"):
        token = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(current, list):
            current = current[int(token)]
        elif isinstance(current, dict):
            current = current[token]
        else:
            raise ValueError(f"pointer {pointer!r} does not resolve")
    return current


def resolve_ref(ref: str, document: Any, document_path: Path) -> tuple[Any, Any, Path]:
    """Resolve a local or relative-file ``$ref``.

    Returns ``(target, target_document, target_path)``. The target document is
    the root the target belongs to, so a nested ``$ref`` inside the target
    resolves against the correct root rather than against the target itself.
    """
    file_part, _, fragment = ref.partition("#")
    if file_part:
        target_path = (document_path.parent / file_part).resolve()
        target_document = load_json(target_path)
    else:
        target_path = document_path
        target_document = document
    if not fragment:
        return target_document, target_document, target_path
    return _json_pointer(target_document, fragment), target_document, target_path


def iter_refs(node: Any) -> Iterator[str]:
    """Yield every ``$ref`` string in a JSON document."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "$ref" and isinstance(value, str):
                yield value
            else:
                yield from iter_refs(value)
    elif isinstance(node, list):
        for item in node:
            yield from iter_refs(item)


def check_refs(document: Any, document_path: Path) -> list[str]:
    """Every ``$ref`` in ``document`` must resolve."""
    errors: list[str] = []
    for ref in iter_refs(document):
        try:
            resolve_ref(ref, document, document_path)
        except (ValueError, KeyError, IndexError) as error:
            errors.append(f"{document_path.name}: unresolved $ref {ref!r} ({error})")
    return errors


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


def validate_instance(
    instance: Any,
    schema: Any,
    document: Any,
    document_path: Path,
    pointer: str = "$",
) -> list[str]:
    """Validate ``instance`` against the supported JSON Schema subset.

    Returns a list of human-readable errors (empty means valid). This is a
    structural subset, not a standards-complete validator.
    """
    if not isinstance(schema, dict):
        return [f"{pointer}: schema is not an object"]
    errors: list[str] = []

    ref = schema.get("$ref")
    if isinstance(ref, str):
        try:
            target, target_document, target_path = resolve_ref(ref, document, document_path)
        except (ValueError, KeyError, IndexError) as error:
            return [f"{pointer}: unresolved $ref {ref!r} ({error})"]
        errors.extend(validate_instance(instance, target, target_document, target_path, pointer))
        schema = {key: value for key, value in schema.items() if key != "$ref"}

    if "const" in schema and instance != schema["const"]:
        errors.append(f"{pointer}: expected const {schema['const']!r}, got {instance!r}")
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
                    validate_instance(value, properties[key], document, document_path, f"{pointer}.{key}")
                )
            elif schema.get("additionalProperties") is False:
                errors.append(f"{pointer}: unexpected field {key!r}")

    if isinstance(instance, list):
        prefix = schema.get("prefixItems", [])
        for index, item_schema in enumerate(prefix):
            if index < len(instance):
                errors.extend(
                    validate_instance(instance[index], item_schema, document, document_path, f"{pointer}[{index}]")
                )
        items = schema.get("items", True)
        if items is False and len(instance) > len(prefix):
            errors.append(f"{pointer}: too many items (max {len(prefix)})")
        elif isinstance(items, dict):
            for index in range(len(prefix), len(instance)):
                errors.extend(
                    validate_instance(instance[index], items, document, document_path, f"{pointer}[{index}]")
                )
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append(f"{pointer}: fewer than {schema['minItems']} items")
        if "maxItems" in schema and len(instance) > schema["maxItems"]:
            errors.append(f"{pointer}: more than {schema['maxItems']} items")
        if schema.get("uniqueItems") and len(instance) != len({json.dumps(item, sort_keys=True) for item in instance}):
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

    if "allOf" in schema:
        for index, sub_schema in enumerate(schema["allOf"]):
            errors.extend(
                validate_instance(instance, sub_schema, document, document_path, f"{pointer}/allOf[{index}]")
            )
    if "anyOf" in schema:
        if not any(
            not validate_instance(instance, sub, document, document_path, pointer)
            for sub in schema["anyOf"]
        ):
            errors.append(f"{pointer}: does not match any anyOf branch")
    if "oneOf" in schema:
        matches = sum(
            1
            for sub in schema["oneOf"]
            if not validate_instance(instance, sub, document, document_path, pointer)
        )
        if matches != 1:
            errors.append(f"{pointer}: matches {matches} oneOf branches (expected exactly 1)")

    return errors


def check_schema_document(name: str, path: Path, document: Any) -> list[str]:
    """Check one contract's own structure and examples."""
    errors: list[str] = []
    if document.get("$schema") != DRAFT_2020_12:
        errors.append(f"{name}: $schema is not Draft 2020-12")
    if not isinstance(document.get("$id"), str) or not document["$id"]:
        errors.append(f"{name}: missing a stable $id")
    if document.get("title") != name:
        errors.append(f"{name}: title is {document.get('title')!r}, expected {name!r}")
    if document.get("type") != "object":
        errors.append(f"{name}: top-level type must be 'object'")
    version = document.get("properties", {}).get("contract_version", {})
    if version.get("const") != "1.0":
        errors.append(f"{name}: contract_version must be const '1.0'")
    if document.get("additionalProperties") is not False:
        errors.append(f"{name}: top-level additionalProperties must be false")
    errors.extend(check_refs(document, path))
    for index, example in enumerate(document.get("examples", [])):
        errors.extend(
            f"{name} example[{index}]: {error}"
            for error in validate_instance(example, document, document, path, f"examples[{index}]")
        )
    return errors


def check_openapi(document: Any, path: Path) -> list[str]:
    """Check the OpenAPI 3.1 document's structure and references."""
    errors: list[str] = []
    version = str(document.get("openapi", ""))
    if not _OPENAPI_VERSION_RE.match(version):
        errors.append(f"openapi: version {version!r} is not 3.1.x")
    info = document.get("info", {})
    if not info.get("title") or not info.get("version"):
        errors.append("openapi: info.title and info.version are required")
    servers = document.get("servers", [])
    if not servers:
        errors.append("openapi: at least one server is required")
    for server in servers:
        url = str(server.get("url", ""))
        if not any(host in url for host in ("127.0.0.1", "localhost", "[::1]")):
            errors.append(f"openapi: server {url!r} is not loopback-only")
    if not document.get("security"):
        errors.append("openapi: a security requirement is required")
    if "bearerAuth" not in document.get("components", {}).get("securitySchemes", {}):
        errors.append("openapi: bearerAuth security scheme is required")
    if document.get("x-implemented") is not True:
        errors.append("openapi: x-implemented must be true in Phase 4A")
    if document.get("x-phase") != "4A":
        errors.append("openapi: x-phase must be '4A'")
    schemas = document.get("components", {}).get("schemas", {})
    # OpenAPI component keys are the contract stem (``MemoryRecord`` for
    # ``MemoryRecord.v1``); the version lives in the referenced schema file.
    expected = {name.removesuffix(".v1") for name in CONTRACTS}
    missing = sorted(expected - set(schemas))
    extra = sorted(set(schemas) - expected)
    if missing:
        errors.append(f"openapi: missing contract schemas {missing}")
    if extra:
        errors.append(f"openapi: unexpected contract schemas {extra}")
    for path_name, operations in document.get("paths", {}).items():
        for method, operation in operations.items():
            if not isinstance(operation, dict):
                continue
            if operation.get("x-implemented") is not True:
                errors.append(f"openapi: {method.upper()} {path_name} must be x-implemented=true")
            if operation.get("x-status") != "implemented":
                errors.append(f"openapi: {method.upper()} {path_name} must be x-status=implemented")
    errors.extend(check_refs(document, path))
    return errors


def check_registry() -> list[str]:
    """Check that exactly the registered contracts are present and consistent."""
    errors: list[str] = []
    if len(CONTRACTS) != 12:
        errors.append(f"registry: expected 12 contracts, found {len(CONTRACTS)}")
    actual = {path.name for path in SCHEMA_DIR.glob("*.schema.json")}
    expected = set(CONTRACTS.values())
    if actual != expected:
        errors.append(f"registry: files {sorted(actual)} != expected {sorted(expected)}")
    ids: set[str] = set()
    for name, filename in CONTRACTS.items():
        path = SCHEMA_DIR / filename
        if not path.is_file():
            errors.append(f"registry: missing {filename}")
            continue
        document = load_json(path)
        identifier = document.get("$id")
        if identifier in ids:
            errors.append(f"registry: duplicate $id {identifier!r}")
        ids.add(identifier)
        errors.extend(check_schema_document(name, path, document))
    return errors


def check_no_third_party() -> list[str]:
    """The validator itself must import only the standard library."""
    errors: list[str] = []
    source = Path(__file__).read_text(encoding="utf-8")
    stdlib = set(sys.stdlib_module_names)
    for line in source.splitlines():
        stripped = line.strip()
        if stripped.startswith("from __future__ import"):
            continue
        module = ""
        if stripped.startswith("import "):
            module = stripped[len("import "):].split()[0].split(".")[0]
        elif stripped.startswith("from ") and " import " in stripped:
            module = stripped[len("from "):].split(" import ")[0].split(".")[0]
        if module and module not in stdlib:
            errors.append(f"validator: non-stdlib import {module!r}")
    return errors


def run_checks() -> list[Check]:
    """Run every check and return the results in a stable order."""
    results: list[Check] = []

    def record(name: str, errors: list[str]) -> None:
        results.append(Check(name, not errors, "; ".join(errors)))

    try:
        registry_errors = check_registry()
    except ValueError as error:
        registry_errors = [str(error)]
    record("contract-registry", registry_errors)

    try:
        openapi_document = load_json(OPENAPI_PATH)
        openapi_errors = check_openapi(openapi_document, OPENAPI_PATH)
    except ValueError as error:
        openapi_errors = [str(error)]
    record("openapi-structure", openapi_errors)

    record("validator-stdlib-only", check_no_third_party())
    record("contract-count-is-twelve", [] if len(CONTRACTS) == 12 else [f"found {len(CONTRACTS)}"])
    return results


def main(argv: list[str] | None = None) -> int:
    """Print the checks and return 0 when all pass, else 1."""
    del argv
    results = run_checks()
    for check in results:
        status = "PASS" if check.ok else "FAIL"
        print(f"{status}  {check.name}" + (f"  -- {check.detail}" if check.detail else ""))
    failed = [check for check in results if not check.ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} checks passed")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
