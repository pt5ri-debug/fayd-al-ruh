"""R7-A0.04: the seven workspace read models and their safe boundaries."""

from __future__ import annotations

import http.client
import json
from pathlib import Path

import pytest
from api.desktop_contract import DESKTOP_CONTRACT_VERSION
from api.desktop_routes import (
    BRIDGE_ROUTES,
    CHARACTERS_CATALOG_ROUTE,
    CONVERSATION_STATUS_ROUTE,
    HOME_STATUS_ROUTE,
    KNOWLEDGE_SEARCH_ROUTE,
    LEARNING_CURRICULUM_ROUTE,
    LEARNING_STATUS_ROUTE,
    MEMORY_STATUS_ROUTE,
    SETTINGS_STATUS_ROUTE,
    STUDIOS_STATUS_ROUTE,
)
from api.desktop_workspaces import (
    CHARACTERS_CATALOG_OPERATION,
    CONVERSATION_STATUS_OPERATION,
    HOME_STATUS_OPERATION,
    KNOWLEDGE_SEARCH_OPERATION,
    LEARNING_CURRICULUM_OPERATION,
    LEARNING_STATUS_OPERATION,
    MEMORY_STATUS_OPERATION,
    SETTINGS_STATUS_OPERATION,
    STUDIOS_STATUS_OPERATION,
    characters_catalog_response,
    conversation_status_response,
    home_status_response,
    knowledge_search_response,
    learning_curriculum_response,
    learning_status_response,
    memory_status_response,
    settings_status_response,
    studios_status_response,
)
from api.lifecycle import ApiLifecycleManager
from api.settings import ApiSettings
from core.desktop_ui import DesktopUiServer, ui_assets, ui_status


def _request(operation: str, *, request_id: str = "req-workspaces-0001") -> dict[str, object]:
    return {
        "contract_version": DESKTOP_CONTRACT_VERSION,
        "operation": operation,
        "request_id": request_id,
        "timeout_ms": 1_500,
        "payload": {},
    }


def _search_request(
    query: str = "porosity",
    limit: int = 5,
    *,
    request_id: str = "req-workspaces-0001",
) -> dict[str, object]:
    return {
        "contract_version": DESKTOP_CONTRACT_VERSION,
        "operation": KNOWLEDGE_SEARCH_OPERATION,
        "request_id": request_id,
        "timeout_ms": 1_500,
        "payload": {"query": query, "limit": limit},
    }


def _result(payload: dict[str, object] | None) -> object:
    assert payload is not None
    assert payload.get("ok") is True
    return payload.get("result")


def _assets(tmp_path: Path):
    source = tmp_path / "ui"
    dist = source / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><div id=root></div>", encoding="utf-8")
    return ui_assets(ui_dir=source)


def _post(port: int, path: str, body: object) -> tuple[int, dict[str, object] | None]:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    connection.request(
        "POST",
        path,
        body=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    response = connection.getresponse()
    raw = response.read()
    status = response.status
    connection.close()
    return status, json.loads(raw.decode("utf-8")) if raw else None


def _serialized(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def test_home_status_reports_real_app_runtime_and_summaries() -> None:
    status, payload = home_status_response(_request(HOME_STATUS_OPERATION))
    assert status == 200
    result = _result(payload)
    assert isinstance(result, dict)
    assert set(result) == {"app", "local_api", "summaries", "services"}
    assert result["app"]["default_interface"] == "tkinter"
    assert result["summaries"]["characters"] == {
        "total": 8,
        "shareable": 6,
        "private": 1,
        "project": 1,
    }
    assert result["summaries"]["memory_categories"] == 4
    assert result["summaries"]["learning_kinds"] == 6
    assert result["summaries"]["studios"]["total"] == 8
    assert result["summaries"]["features"]["total"] == 11
    assert result["services"]["health"] in {"connected", "unavailable"}
    assert result["services"]["readiness"] in {"connected", "unavailable"}
    if not result["local_api"]["running"]:
        assert result["services"] == {"health": "unavailable", "readiness": "unavailable"}
    assert result["local_api"]["state"] in {
        "disabled",
        "stopped",
        "running",
        "starting",
        "stopping",
        "unavailable",
        "failed",
    }


def test_home_status_uses_the_active_runtime_snapshot_without_a_token() -> None:
    snapshot = {
        "state": "ready",
        "running": True,
        "ready": True,
        "host": "127.0.0.1",
        "port": 8765,
    }
    status, payload = home_status_response(
        _request(HOME_STATUS_OPERATION), snapshot_provider=lambda: snapshot
    )
    assert status == 200
    result = _result(payload)
    assert isinstance(result, dict)
    local = result["local_api"]
    assert local["state"] == "running"
    assert local["running"] is True
    assert local["ready"] is True
    assert local["managed"] is True
    assert result["services"] == {"health": "connected", "readiness": "connected"}
    assert "token" not in _serialized(local).replace("token_provisioned", "").replace(
        "token_valid", ""
    )


def test_conversation_status_is_honest_about_d07_and_has_no_messages() -> None:
    status, payload = conversation_status_response(_request(CONVERSATION_STATUS_OPERATION))
    assert status == 200
    result = _result(payload)
    assert isinstance(result, dict)
    assert set(result) == {"services", "boundaries"}
    services = {row["key"]: row for row in result["services"]}
    assert tuple(services) == (
        "grounded_answers",
        "local_model_answers",
        "cloud_answers",
        "message_submission",
        "conversation_history",
    )
    assert services["grounded_answers"]["state"] == "available"
    assert services["cloud_answers"]["state"] == "approval_required"
    assert services["message_submission"] == {
        "key": "message_submission",
        "state": "blocked",
        "owner_scoped": True,
        "blocked_by": "D-07",
    }
    assert services["conversation_history"]["state"] == "blocked"
    assert result["boundaries"] == {
        "token_in_react": False,
        "history_exposed": False,
        "owner_selected": False,
    }
    assert "message" not in _serialized(result).lower().replace("message_submission", "")


def test_memory_status_reports_architecture_only() -> None:
    status, payload = memory_status_response(_request(MEMORY_STATUS_OPERATION))
    assert status == 200
    result = _result(payload)
    assert isinstance(result, dict)
    assert result["storage"]["schema_version"] >= 1
    assert [row["key"] for row in result["categories"]] == [
        "working",
        "episodic",
        "semantic",
        "procedural",
    ]
    assert result["categories"][0]["durable"] is False
    assert all(row["durable"] is True for row in result["categories"][1:])
    assert result["access"] == {
        "owner_scoped_reads": "blocked_by_d07",
        "private_owner_excluded": True,
    }
    text = _serialized(result).lower()
    assert "/" not in text and "\\" not in text
    assert "natasha" not in text


def test_learning_status_reports_operational_architecture_only() -> None:
    status, payload = learning_status_response(_request(LEARNING_STATUS_OPERATION))
    assert status == 200
    result = _result(payload)
    assert isinstance(result, dict)
    assert [row["key"] for row in result["kinds"]] == [
        "knowledge",
        "experience",
        "feedback",
        "pattern",
        "procedure",
        "rollback",
    ]
    assert result["training"]["state"] in {
        "available",
        "missing_packages",
        "needs_system",
        "unavailable",
    }
    assert result["privacy"]["shareable_owners"] == 6
    assert result["privacy"]["private_owners"] == 1
    assert result["privacy"]["private_owner_excluded"] is True
    assert result["aggregate"]["owner_scoped_reads"] == "blocked_by_d07"
    text = _serialized(result).lower()
    assert "/" not in text and "\\" not in text


def test_characters_catalog_is_the_public_cast_and_respects_privacy() -> None:
    status, payload = characters_catalog_response(_request(CHARACTERS_CATALOG_OPERATION))
    assert status == 200
    rows = _result(payload)
    assert isinstance(rows, list)
    assert [row["key"] for row in rows] == [
        "sources",
        "ultron",
        "vision",
        "banner",
        "natasha",
        "hakeem",
        "cloud",
        "model",
    ]
    assert all(set(row) == {"key", "name", "role", "scope"} for row in rows)
    natasha = next(row for row in rows if row["key"] == "natasha")
    assert natasha["scope"] == "private"
    project = next(row for row in rows if row["key"] == "model")
    assert project["scope"] == "project"
    text = _serialized(rows).lower()
    for forbidden in ("identity", "traits", "rules", "fact", "exchange", "record", "path"):
        assert forbidden not in text


def test_studios_status_reports_real_runtime_availability() -> None:
    status, payload = studios_status_response(_request(STUDIOS_STATUS_OPERATION))
    assert status == 200
    result = _result(payload)
    assert isinstance(result, dict)
    rows = {row["key"]: row for row in result["studios"]}
    assert tuple(rows) == (
        "code",
        "presentation",
        "docs",
        "knowledge",
        "training",
        "scene",
        "romance",
        "workplace",
    )
    assert rows["romance"]["state"] == "gated"
    assert rows["scene"]["state"] == "available"
    assert rows["workplace"]["state"] == "available"
    assert rows["knowledge"]["state"] == "available"
    assert all(row["state"] in {
        "available",
        "missing_packages",
        "needs_system",
        "unavailable",
        "gated",
        "empty",
    } for row in rows.values())


def test_settings_status_excludes_paths_and_tokens(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FAYD_DATA_DIR", str(tmp_path))
    manager = ApiLifecycleManager(data_root=tmp_path)
    manager.save_settings(ApiSettings(enabled=True, port=8765))
    manager.provision_token()
    token = json.loads((tmp_path / "local_api" / "token.json").read_text(encoding="utf-8"))["token"]

    status, payload = settings_status_response(_request(SETTINGS_STATUS_OPERATION))
    assert status == 200
    result = _result(payload)
    assert isinstance(result, dict)
    assert set(result) == {"app", "local_api", "features", "data"}
    assert result["local_api"]["enabled"] is True
    assert result["local_api"]["token_provisioned"] is True
    assert result["local_api"]["token_valid"] is True
    text = _serialized(result)
    assert token not in text
    assert "token.json" not in text
    assert str(tmp_path) not in text
    assert "path" not in text.lower()


def test_knowledge_search_reads_only_the_shared_corpus_shape() -> None:
    seen: dict[str, object] = {}

    def provider(query: str, limit: int) -> object:
        seen["query"] = query
        seen["limit"] = limit
        return {
            "query": query,
            "available": True,
            "results": [
                {
                    "title": "Porosity",
                    "snippet": "Porosity is the fraction of rock volume occupied by pores.",
                    "source": "project-corpus",
                    "category": "petrophysics",
                    "score": 0.91,
                }
            ],
        }

    status, payload = knowledge_search_response(_search_request(), provider=provider)
    assert status == 200
    result = _result(payload)
    assert isinstance(result, dict)
    assert seen == {"query": "porosity", "limit": 5}
    assert result["available"] is True
    assert result["results"][0]["title"] == "Porosity"
    text = _serialized(result).lower()
    assert "/" not in text and "\\" not in text
    for forbidden in ("token", "owner", "path", "chunk_id", "url"):
        assert forbidden not in text


def test_knowledge_search_is_unavailable_without_a_shared_index() -> None:
    status, payload = knowledge_search_response(
        _search_request(),
        provider=lambda query, _limit: {"query": query, "available": False, "results": []},
    )
    assert status == 200
    result = _result(payload)
    assert isinstance(result, dict)
    assert result["available"] is False
    assert result["results"] == []


def test_knowledge_search_rejects_an_unbounded_or_owner_payload() -> None:
    for payload in (
        {"query": "porosity"},
        {"query": "porosity", "limit": 0},
        {"query": "porosity", "limit": 9},
        {"query": "", "limit": 5},
        {"query": "porosity", "limit": 5, "owner": "natasha"},
    ):
        status, response = knowledge_search_response(
            {**_search_request(), "payload": payload}
        )
        assert status == 400
        assert response["error"]["code"] == "INVALID_REQUEST"

    status, response = knowledge_search_response(
        _search_request(),
        provider=lambda _query, _limit: {
            "query": "porosity",
            "available": True,
            "results": [{"title": "x", "snippet": "y", "source": "z", "category": "", "score": 2}],
        },
    )
    assert status == 502
    assert response["error"]["code"] == "INVALID_RESPONSE"

    def broken(_query: str, _limit: int) -> object:
        raise RuntimeError("/private/path")

    status, response = knowledge_search_response(_search_request(), provider=broken)
    assert status == 503
    assert "/private/path" not in json.dumps(response)


def test_learning_curriculum_reads_the_shared_seed_only() -> None:
    status, payload = learning_curriculum_response(_request(LEARNING_CURRICULUM_OPERATION))
    assert status == 200
    result = _result(payload)
    assert isinstance(result, dict)
    assert result["summary"]["courses"] == len(result["courses"])
    assert result["summary"]["concepts"] == sum(row["concepts"] for row in result["courses"])
    assert result["summary"]["relations"] == sum(row["relations"] for row in result["courses"])
    assert result["summary"]["courses"] >= 40
    assert result["categories"]
    text = _serialized(result).lower()
    assert "/" not in text and "\\" not in text
    for forbidden in ("token", "owner", "natasha"):
        assert forbidden not in text


def test_a_malformed_or_raising_provider_is_reported_safely() -> None:
    status, payload = memory_status_response(
        _request(MEMORY_STATUS_OPERATION),
        provider=lambda: {"storage": {}, "categories": [], "knowledge": {}, "access": {}},
    )
    assert status == 502
    assert payload["error"]["code"] == "INVALID_RESPONSE"

    def broken() -> object:
        raise RuntimeError("/private/path")

    status, payload = studios_status_response(
        _request(STUDIOS_STATUS_OPERATION), provider=broken
    )
    assert status == 503
    assert "/private/path" not in json.dumps(payload)


def test_the_envelope_is_strict_for_every_read_model() -> None:
    for response, operation in (
        (home_status_response, HOME_STATUS_OPERATION),
        (conversation_status_response, CONVERSATION_STATUS_OPERATION),
        (memory_status_response, MEMORY_STATUS_OPERATION),
        (learning_status_response, LEARNING_STATUS_OPERATION),
        (learning_curriculum_response, LEARNING_CURRICULUM_OPERATION),
        (characters_catalog_response, CHARACTERS_CATALOG_OPERATION),
        (studios_status_response, STUDIOS_STATUS_OPERATION),
        (settings_status_response, SETTINGS_STATUS_OPERATION),
    ):
        status, payload = response({**_request(operation), "payload": {"owner": "natasha"}})
        assert status == 400
        assert payload["error"]["code"] == "INVALID_REQUEST"

        status, payload = response(_request("health.check"))
        assert status == 400
        assert payload["error"]["code"] == "UNSUPPORTED_OPERATION"


def test_the_server_serves_every_workspace_route(tmp_path: Path) -> None:
    server = DesktopUiServer(_assets(tmp_path), port=0)
    server.start()
    try:
        for route, operation in (
            (HOME_STATUS_ROUTE, HOME_STATUS_OPERATION),
            (CONVERSATION_STATUS_ROUTE, CONVERSATION_STATUS_OPERATION),
            (MEMORY_STATUS_ROUTE, MEMORY_STATUS_OPERATION),
            (LEARNING_STATUS_ROUTE, LEARNING_STATUS_OPERATION),
            (CHARACTERS_CATALOG_ROUTE, CHARACTERS_CATALOG_OPERATION),
            (STUDIOS_STATUS_ROUTE, STUDIOS_STATUS_OPERATION),
            (SETTINGS_STATUS_ROUTE, SETTINGS_STATUS_OPERATION),
            (LEARNING_CURRICULUM_ROUTE, LEARNING_CURRICULUM_OPERATION),
        ):
            status, payload = _post(server.port, route, _request(operation))
            assert status == 200, route
            assert payload is not None and payload["ok"] is True

        status, payload = _post(
            server.port, KNOWLEDGE_SEARCH_ROUTE, _search_request("porosity", 3)
        )
        assert status == 200
        assert payload is not None and payload["ok"] is True
    finally:
        server.stop()


def test_the_route_table_includes_every_read_model() -> None:
    expected = {
        HOME_STATUS_ROUTE,
        CONVERSATION_STATUS_ROUTE,
        MEMORY_STATUS_ROUTE,
        LEARNING_STATUS_ROUTE,
        CHARACTERS_CATALOG_ROUTE,
        STUDIOS_STATUS_ROUTE,
        SETTINGS_STATUS_ROUTE,
        KNOWLEDGE_SEARCH_ROUTE,
        LEARNING_CURRICULUM_ROUTE,
    }
    assert expected.issubset(set(BRIDGE_ROUTES))
    status = ui_status()
    assert status["backend_connected"] is True
    assert status["owner_scoped_connected"] is False
    operations = status["connected_operations"]
    routes = status["bridge_routes"]
    assert isinstance(operations, list)
    assert isinstance(routes, dict)
    assert "home.status" in operations
    assert "knowledge.search" in operations
    assert "learning.curriculum" in operations
    assert routes["characters.catalog"] == CHARACTERS_CATALOG_ROUTE
    assert routes["knowledge.search"] == KNOWLEDGE_SEARCH_ROUTE
    assert routes["learning.curriculum"] == LEARNING_CURRICULUM_ROUTE

def test_the_public_memory_schema_version_matches_the_durable_store() -> None:
    from api.desktop_workspaces import MEMORY_SCHEMA_VERSION
    from core.memory_db import SCHEMA_VERSION

    assert MEMORY_SCHEMA_VERSION == SCHEMA_VERSION
