"""Phase 1/M.15A contract tests: the registered schemas, OpenAPI, and the validator.

These tests are structural. They do not test authorization (that is Phase 3-M)
and they do not claim standards-complete JSON Schema or OpenAPI conformance.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_DIR = ROOT / "contracts" / "json-schema" / "v1"
OPENAPI_PATH = ROOT / "contracts" / "openapi" / "v1" / "openapi.json"


def _load_validator():
    spec = importlib.util.spec_from_file_location("validate_contracts", ROOT / "tools" / "validate_contracts.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


vc = _load_validator()


def _schema(name: str) -> dict:
    return json.loads((SCHEMA_DIR / vc.CONTRACTS[name]).read_text(encoding="utf-8"))


def test_all_twelve_contracts_are_registered() -> None:
    assert len(vc.CONTRACTS) == 12
    for filename in vc.CONTRACTS.values():
        assert (SCHEMA_DIR / filename).is_file(), filename


def test_validator_passes() -> None:
    results = vc.run_checks()
    failed = [check for check in results if not check.ok]
    assert not failed, failed


def test_every_contract_declares_draft_2020_12_and_a_stable_id() -> None:
    ids = set()
    for name in vc.CONTRACTS:
        document = _schema(name)
        assert document["$schema"] == "https://json-schema.org/draft/2020-12/schema"
        assert document["$id"].startswith("https://fayd-al-ruh.local/")
        assert document["$id"] not in ids
        ids.add(document["$id"])
        assert document["properties"]["contract_version"]["const"] == "1.0"


def test_every_example_is_valid() -> None:
    for name in vc.CONTRACTS:
        path = SCHEMA_DIR / vc.CONTRACTS[name]
        document = json.loads(path.read_text(encoding="utf-8"))
        assert document.get("examples"), f"{name} has no examples"
        for index, example in enumerate(document["examples"]):
            errors = vc.validate_instance(example, document, document, path, f"examples[{index}]")
            assert not errors, (name, index, errors)


def test_missing_required_field_is_rejected() -> None:
    document = _schema("MemoryRecord.v1")
    example = copy.deepcopy(document["examples"][0])
    example.pop("owner")
    errors = vc.validate_instance(example, document, document, SCHEMA_DIR / vc.CONTRACTS["MemoryRecord.v1"])
    assert any("owner" in error for error in errors)


def test_unknown_field_is_rejected() -> None:
    document = _schema("MemoryRecord.v1")
    example = copy.deepcopy(document["examples"][0])
    example["private_content"] = "must not be accepted"
    errors = vc.validate_instance(example, document, document, SCHEMA_DIR / vc.CONTRACTS["MemoryRecord.v1"])
    assert any("private_content" in error for error in errors)


def test_wrong_type_is_rejected() -> None:
    document = _schema("MemoryRecord.v1")
    example = copy.deepcopy(document["examples"][0])
    example["confidence"] = "high"
    errors = vc.validate_instance(example, document, document, SCHEMA_DIR / vc.CONTRACTS["MemoryRecord.v1"])
    assert errors


def test_out_of_range_value_is_rejected() -> None:
    document = _schema("MemoryRecord.v1")
    example = copy.deepcopy(document["examples"][0])
    example["confidence"] = 9
    errors = vc.validate_instance(example, document, document, SCHEMA_DIR / vc.CONTRACTS["MemoryRecord.v1"])
    assert any("maximum" in error for error in errors)


def test_unknown_major_version_is_rejected() -> None:
    assert vc.supports_version("1.0") is True
    assert vc.supports_version("1.1") is True
    assert vc.supports_version("2.0") is False
    assert vc.supports_version("not-a-version") is False


def test_payload_with_unknown_major_version_is_rejected() -> None:
    document = _schema("MemoryRecord.v1")
    example = copy.deepcopy(document["examples"][0])
    example["contract_version"] = "2.0"
    errors = vc.validate_instance(
        example, document, document, SCHEMA_DIR / vc.CONTRACTS["MemoryRecord.v1"]
    )
    assert any("const" in error or "2.0" in error for error in errors)


def test_optional_field_may_be_absent_for_backward_compatibility() -> None:
    document = _schema("AccessDecision.v1")
    example = copy.deepcopy(document["examples"][1])
    assert "action" not in example
    errors = vc.validate_instance(
        example, document, document, SCHEMA_DIR / vc.CONTRACTS["AccessDecision.v1"]
    )
    assert not errors


def test_error_contract_serialises_denials_without_memory_content() -> None:
    document = _schema("Error.v1")
    error_object = document["properties"]["error"]
    assert error_object["additionalProperties"] is False
    forbidden = {"content", "summary", "knowledge", "answer", "private_content"}
    assert forbidden.isdisjoint(error_object["properties"])
    denied = next(example for example in document["examples"] if example["error"]["code"] == "MEMORY_DENIED")
    assert "owner" not in denied["error"]
    assert json.loads(json.dumps(denied)) == denied
    assert not vc.validate_instance(denied, document, document, SCHEMA_DIR / vc.CONTRACTS["Error.v1"])


def test_character_identity_is_metadata_only() -> None:
    document = _schema("CharacterIdentity.v1")
    properties = document["properties"]
    forbidden = {"content", "summary", "knowledge", "answer", "memory"}
    assert forbidden.isdisjoint(properties)
    assert properties["private"]["type"] == "boolean"
    assert "natasha" in properties["owner"]["enum"]
    assert properties["owner"]["enum"] == [
        "fayd_al_ruh",
        "jarvis",
        "ultron",
        "vision",
        "banner",
        "natasha",
        "hakeem",
        "cloud",
    ]


def test_access_decision_has_no_memory_content() -> None:
    document = _schema("AccessDecision.v1")
    forbidden = {"content", "summary", "knowledge", "answer", "memory"}
    assert forbidden.isdisjoint(document["properties"])
    assert document["properties"]["allowed"]["type"] == "boolean"


def test_openapi_is_31_and_loopback_only() -> None:
    document = json.loads(OPENAPI_PATH.read_text(encoding="utf-8"))
    assert document["openapi"].startswith("3.1.")
    assert document["x-implemented"] is True
    assert document["x-phase"] == "4A"
    for server in document["servers"]:
        assert "127.0.0.1" in server["url"] or "localhost" in server["url"]


def test_openapi_references_resolve() -> None:
    document = json.loads(OPENAPI_PATH.read_text(encoding="utf-8"))
    assert not vc.check_refs(document, OPENAPI_PATH)


def test_openapi_registers_all_registered_contracts() -> None:
    document = json.loads(OPENAPI_PATH.read_text(encoding="utf-8"))
    schemas = set(document["components"]["schemas"])
    expected = {name.removesuffix(".v1") for name in vc.CONTRACTS}
    assert schemas == expected


def test_validator_imports_only_the_standard_library() -> None:
    assert not vc.check_no_third_party()
