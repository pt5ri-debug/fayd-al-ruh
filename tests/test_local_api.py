"""Phase 4A: the loopback-only local API over the Unified Memory API."""

from __future__ import annotations

import ast
import http.client
import json
import os
import stat
import threading
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from api.authentication import TokenStore, TokenStoreError, parse_bearer_header
from api.config import ApiConfig, ApiConfigError
from api.router import Router
from api.server import LocalApiServer
from core.memory_api import open_session
from core.memory_contracts import record_payload
from core.memory_record import MemoryKind, MemoryRecord
from core.trusted_identity import issue_trusted_actor
from core.trusted_identity_bootstrap import trusted_test_issuer

ROOT = Path(__file__).resolve().parents[1]
API_DIR = ROOT / "api"


def _request(
    server: LocalApiServer,
    method: str,
    path: str,
    *,
    body: Any = None,
    raw: bytes | None = None,
    token: str | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, Any]:
    connection = http.client.HTTPConnection("127.0.0.1", server.port, timeout=10)
    request_headers = dict(headers or {})
    if token is not None:
        request_headers["Authorization"] = f"Bearer {token}"
    data = raw
    if data is None and body is not None:
        data = json.dumps(body).encode("utf-8")
    if data is not None:
        request_headers.setdefault("Content-Type", "application/json")
    connection.request(method, path, body=data, headers=request_headers)
    response = connection.getresponse()
    payload = response.read()
    connection.close()
    try:
        parsed = json.loads(payload)
    except (UnicodeDecodeError, json.JSONDecodeError):
        parsed = payload
    return response.status, parsed


@pytest.fixture
def server(tmp_path: Path) -> Iterator[LocalApiServer]:
    instance = LocalApiServer(
        ApiConfig(host="127.0.0.1", port=0, data_root=tmp_path, actor="fayd_al_ruh")
    ).start()
    try:
        yield instance
    finally:
        instance.stop()


def _trusted_record(root: Path, owner: str, content: str) -> str:
    session = open_session(owner, data_root=root)
    record = session.remember(content, kind=MemoryKind.SEMANTIC, source="document")
    session.verify(record.record_id, status="provisional")
    return record.record_id


def test_config_accepts_loopback_and_refuses_everything_else() -> None:
    assert ApiConfig(host="127.0.0.1").host == "127.0.0.1"
    assert ApiConfig(host="::1").host == "::1"
    for host in ("0.0.0.0", "192.168.1.10", "10.0.0.1", "localhost", "example.com", ""):
        with pytest.raises(ApiConfigError):
            ApiConfig(host=host)


def test_config_normalises_the_actor_and_rejects_an_unknown_one() -> None:
    assert ApiConfig(actor="sources").actor == "jarvis"
    with pytest.raises(ApiConfigError):
        ApiConfig(actor="not-an-owner")


def test_importing_the_package_does_not_start_a_server() -> None:
    assert not any(thread.name == "fayd-local-api" for thread in threading.enumerate())


def test_start_stop_and_health(server: LocalApiServer) -> None:
    status, payload = _request(server, "GET", "/health")
    assert status == 200
    assert payload["status"] == "ok"
    assert payload["service"] == "fayd-al-ruh-local-api"
    assert "token" not in json.dumps(payload).lower()
    assert "path" not in json.dumps(payload).lower()
    assert server.running is True
    server.stop()
    assert server.running is False


def test_ready_is_public_and_reports_the_internal_components(server: LocalApiServer) -> None:
    status, payload = _request(server, "GET", "/ready")
    assert status == 200
    assert payload["status"] == "ready"


def test_readiness_does_not_open_or_read_an_owner_scoped_memory_store(tmp_path: Path) -> None:
    class SessionWithoutMemory:
        actor = "fayd_al_ruh"
        audit = type("Audit", (), {"log": lambda *args, **kwargs: None})()

        @property
        def memory(self) -> object:
            raise AssertionError("readiness must not touch owner-scoped memory")

    instance = LocalApiServer(
        ApiConfig(host="127.0.0.1", port=0, data_root=tmp_path),
        session=SessionWithoutMemory(),  # type: ignore[arg-type]
    ).start()
    try:
        status, payload = _request(instance, "GET", "/ready")
        assert status == 200
        assert payload["status"] == "ready"
    finally:
        instance.stop()


def test_authentication_is_required_and_a_bad_token_is_generic(server: LocalApiServer) -> None:
    status, payload = _request(server, "GET", "/v1/characters")
    assert status == 401
    assert payload["error"]["code"] == "MEMORY_DENIED"
    assert payload["error"]["details"]["reason"] == "authentication_required"
    status, payload = _request(server, "GET", "/v1/characters", token="not-the-token")
    assert status == 401
    assert "owner" not in payload["error"]
    assert "record" not in payload["error"]


def test_token_file_is_owner_only_and_never_returned(server: LocalApiServer) -> None:
    token = server.token
    path = server.config.token_file
    assert path.is_file()
    if os.name != "nt":
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert token not in json.dumps(_request(server, "GET", "/health")[1])
    assert server.session is not None
    audit_path = server.session.audit.path
    if audit_path.is_file():
        assert token not in audit_path.read_text(encoding="utf-8")


def test_a_client_cannot_choose_the_actor(server: LocalApiServer) -> None:
    status, _ = _request(
        server,
        "POST",
        "/v1/memory/remember",
        body={"content": "private thought", "owner": "vision"},
        token=server.token,
    )
    assert status == 403
    status, _ = _request(
        server,
        "POST",
        "/v1/memory/remember",
        body={"content": "own thought", "owner": "fayd_al_ruh"},
        token=server.token,
    )
    assert status == 201
    status, _ = _request(
        server,
        "POST",
        "/v1/memory/remember",
        body={"content": "x", "actor": "vision"},
        token=server.token,
    )
    assert status in (400, 422)


def test_same_owner_create_read_update_archive_and_search(server: LocalApiServer) -> None:
    status, created = _request(
        server,
        "POST",
        "/v1/memory/remember",
        body={"content": "casing collapse pressure", "kind": "semantic"},
        token=server.token,
    )
    assert status == 201
    record_id = created["record_id"]
    assert created["contract_version"] == "1.0"
    assert created["owner"] == "fayd_al_ruh"

    status, fetched = _request(server, "GET", f"/v1/memory/{record_id}", token=server.token)
    assert status == 200
    assert fetched["record_id"] == record_id

    status, search = _request(
        server,
        "POST",
        "/v1/memory/search",
        body={"contract_version": "1.0", "owner": "fayd_al_ruh", "query": "casing"},
        token=server.token,
    )
    assert status == 200
    assert search["hits"]

    status, updated = _request(
        server,
        "PATCH",
        f"/v1/memory/{record_id}",
        body={"content": "casing collapse pressure and yield", "reason": "clarity"},
        token=server.token,
    )
    assert status == 200
    assert updated["supersedes"] == record_id

    status, archived = _request(server, "DELETE", f"/v1/memory/{record_id}", token=server.token)
    assert status == 200
    assert archived["archived"] is True


def test_full_memory_record_contract_and_duplicate_conflict(server: LocalApiServer) -> None:
    record = MemoryRecord(
        record_id="mem:semantic:manual-record-1",
        kind=MemoryKind.SEMANTIC,
        content="A manually addressed record.",
        owner="fayd_al_ruh",
        source="document",
        created_at=datetime.now(UTC),
    )
    payload = record_payload(record)
    status, created = _request(
        server, "POST", "/v1/memory/remember", body=payload, token=server.token
    )
    assert status == 201
    assert created["record_id"] == record.record_id
    status, payload = _request(
        server, "POST", "/v1/memory/remember", body=payload, token=server.token
    )
    assert status == 409
    assert payload["error"]["code"] == "MEMORY_DUPLICATE"


def test_contract_validation_malformed_json_and_versions(server: LocalApiServer) -> None:
    status, payload = _request(
        server, "POST", "/v1/memory/search", body={"owner": "fayd_al_ruh"}, token=server.token
    )
    assert status == 200
    status, payload = _request(
        server,
        "POST",
        "/v1/memory/search",
        body={"contract_version": "2.0", "owner": "fayd_al_ruh"},
        token=server.token,
    )
    assert status in (400, 422)
    assert payload["error"]["code"] == "UNSUPPORTED_CONTRACT_VERSION"
    status, payload = _request(
        server,
        "POST",
        "/v1/memory/search",
        body={
            "contract_version": "1.0",
            "owner": "fayd_al_ruh",
            "valid_at": "not-a-date",
        },
        token=server.token,
    )
    assert status == 422
    assert payload["error"]["code"] == "VALIDATION_FAILED"
    status, payload = _request(
        server,
        "POST",
        "/v1/memory/search",
        body={
            "contract_version": "1.0",
            "owner": "fayd_al_ruh",
            "created_between": [
                "2026-01-02T00:00:00+00:00",
                "2026-01-01T00:00:00+00:00",
            ],
        },
        token=server.token,
    )
    assert status == 422
    assert payload["error"]["code"] == "VALIDATION_FAILED"
    status, payload = _request(
        server, "POST", "/v1/memory/search", raw=b"{", token=server.token
    )
    assert status == 400
    assert payload["error"]["code"] == "VALIDATION_FAILED"
    status, _ = _request(
        server,
        "POST",
        "/v1/memory/search",
        raw=b"{}",
        token=server.token,
        headers={"Content-Type": "text/plain"},
    )
    assert status == 400


def test_request_size_limit(tmp_path: Path) -> None:
    small = LocalApiServer(
        ApiConfig(port=0, data_root=tmp_path, max_body_bytes=64)
    ).start()
    try:
        status, payload = _request(
            small,
            "POST",
            "/v1/memory/remember",
            raw=b'{"content":"' + b"x" * 100 + b'"}',
            token=small.token,
        )
        assert status == 400
        assert payload["error"]["code"] == "VALIDATION_FAILED"
    finally:
        small.stop()


def test_host_origin_and_forwarded_headers_are_rejected(server: LocalApiServer) -> None:
    status, _ = _request(server, "GET", "/health", headers={"Host": "evil.example"})
    assert status == 400
    status, _ = _request(
        server,
        "GET",
        "/health",
        headers={"Origin": "https://evil.example"},
    )
    assert status == 400
    status, _ = _request(
        server,
        "GET",
        "/health",
        headers={"X-Forwarded-For": "10.0.0.1"},
    )
    assert status == 400
    status, _ = _request(
        server,
        "GET",
        "/health",
        headers={"X-Forwarded-Host": "evil.example"},
    )
    assert status == 400
    status, _ = _request(
        server,
        "GET",
        "/health",
        headers={"X-Forwarded-Proto": "https"},
    )
    assert status == 400


def test_method_and_path_validation(server: LocalApiServer) -> None:
    status, _ = _request(server, "OPTIONS", "/v1/characters", token=server.token)
    assert status == 405
    status, _ = _request(server, "GET", "/v1/memory/../secret", token=server.token)
    assert status == 400
    status, _ = _request(server, "GET", "/v1/does-not-exist", token=server.token)
    assert status == 404


def test_main_model_reads_a_shareable_character_and_natasha_is_private(
    server: LocalApiServer, tmp_path: Path
) -> None:
    vision_id = _trusted_record(tmp_path, "vision", "Vision knows casing pressure.")
    status, record = _request(
        server, "GET", f"/v1/memory/{vision_id}?owner=vision", token=server.token
    )
    assert status == 200
    assert record["owner"] == "vision"

    status, _ = _request(
        server, "GET", "/v1/memory/mem:semantic:unknown?owner=natasha", token=server.token
    )
    assert status == 403
    assert not (tmp_path / "memory" / "natasha").exists()


def test_denied_cross_character_write_is_refused_before_storage(server: LocalApiServer, tmp_path: Path) -> None:
    status, _ = _request(
        server,
        "POST",
        "/v1/memory/remember",
        body={"content": "do not write", "owner": "natasha"},
        token=server.token,
    )
    assert status == 403
    assert not (tmp_path / "memory" / "natasha").exists()


def test_promotion_uses_the_existing_gate(server: LocalApiServer, tmp_path: Path) -> None:
    vision_id = _trusted_record(tmp_path, "vision", "A shareable, verified fact.")
    status, result = _request(
        server,
        "POST",
        "/v1/memory/promote",
        body={
            "contract_version": "1.0",
            "source_owner": "vision",
            "record_ids": [vision_id],
            "evidence": ["ev:test-1"],
        },
        token=server.token,
    )
    assert status == 200
    assert result["promoted"]
    status, result = _request(
        server,
        "POST",
        "/v1/memory/promote",
        body={
            "contract_version": "1.0",
            "source_owner": "vision",
            "record_ids": [vision_id],
            "evidence": ["ev:test-1"],
        },
        token=server.token,
    )
    assert status == 200
    assert result["skipped"]
    status, _ = _request(
        server,
        "POST",
        "/v1/memory/promote",
        body={
            "contract_version": "1.0",
            "source_owner": "natasha",
            "record_ids": ["mem:semantic:x"],
            "evidence": ["ev:test-1"],
        },
        token=server.token,
    )
    assert status == 403
    status, _ = _request(
        server,
        "POST",
        "/v1/memory/promote",
        body={
            "contract_version": "1.0",
            "source_owner": "vision",
            "record_ids": [vision_id],
            "evidence": [],
        },
        token=server.token,
    )
    assert status in (400, 422)


def test_audit_records_operations_without_content(server: LocalApiServer) -> None:
    _request(
        server,
        "POST",
        "/v1/memory/remember",
        body={"content": "audit does not store this text", "kind": "episodic"},
        token=server.token,
    )
    status, events = _request(server, "GET", "/v1/audit", token=server.token)
    assert status == 200
    assert events
    serialized = json.dumps(events)
    assert "audit does not store this text" not in serialized
    kinds = {event["kind"] for event in events}
    assert "memory_mutation" in kinds
    assert "api_auth" in kinds


def test_audit_requires_authentication_and_rejects_unknown_filters(
    server: LocalApiServer,
) -> None:
    status, payload = _request(server, "GET", "/v1/audit")
    assert status == 401
    assert payload["error"]["code"] == "MEMORY_DENIED"

    for path in ("/v1/audit?owner=vision", "/v1/audit?actor=vision", "/v1/audit?limit=0", "/v1/audit?limit=201"):
        status, payload = _request(server, "GET", path, token=server.token)
        assert status == 400, path
        assert payload["error"]["code"] == "VALIDATION_FAILED", path


def test_audit_is_scoped_to_the_authenticated_actor(tmp_path: Path) -> None:
    main = open_session("fayd_al_ruh", data_root=tmp_path)
    main.remember("main-model audit content", kind=MemoryKind.SEMANTIC)
    vision = open_session("vision", data_root=tmp_path)
    vision.remember("vision audit content", kind=MemoryKind.SEMANTIC)

    server = LocalApiServer(
        ApiConfig(host="127.0.0.1", port=0, data_root=tmp_path, actor="vision")
    ).start()
    try:
        status, events = _request(server, "GET", "/v1/audit?limit=200", token=server.token)
        assert status == 200
        assert events
        assert all(
            event["actor"] == "vision" or event["owner"] == "vision" for event in events
        )
        serialized = json.dumps(events)
        assert "main-model audit content" not in serialized
        assert "vision audit content" not in serialized
    finally:
        server.stop()


def test_audit_redacts_a_private_owners_record_id_and_detail(
    server: LocalApiServer, tmp_path: Path
) -> None:
    natasha = open_session(
        "natasha",
        data_root=tmp_path,
        authority=issue_trusted_actor("natasha", source="test-local-api", issuer=trusted_test_issuer()),
    )
    natasha.remember("natasha private audit text", kind=MemoryKind.SEMANTIC)

    status, events = _request(server, "GET", "/v1/audit?limit=200", token=server.token)
    assert status == 200
    serialized = json.dumps(events)
    assert "natasha private audit text" not in serialized
    private = [event for event in events if event["owner"] == "natasha"]
    assert private
    assert all(event["record_id"] == "" for event in private)
    assert all(event["detail"] == "activity in a private store" for event in private)


def test_token_store_actor_binding_and_corrupt_file(tmp_path: Path) -> None:
    path = tmp_path / "token.json"
    first = TokenStore(path, actor="fayd_al_ruh").load_or_create()
    assert TokenStore(path, actor="fayd_al_ruh").verify(first.token) == "fayd_al_ruh"
    with pytest.raises(TokenStoreError):
        TokenStore(path, actor="vision").load_or_create()
    path.write_text("not json", encoding="utf-8")
    with pytest.raises(TokenStoreError):
        TokenStore(path, actor="fayd_al_ruh").load_or_create()


def test_bearer_header_parser() -> None:
    assert parse_bearer_header(["Bearer abc"]) == "abc"
    assert parse_bearer_header(["bearer abc"]) == "abc"
    assert parse_bearer_header([]) is None
    assert parse_bearer_header(["Basic abc"]) is None
    assert parse_bearer_header(["Bearer abc", "Bearer def"]) is None
    assert parse_bearer_header(["Bearer "]) is None


def test_router_matches_static_and_dynamic_paths() -> None:
    router = Router()
    assert router.match("GET", "/health") is not None
    found = router.match("GET", "/v1/memory/mem:semantic:1")
    assert found is not None
    assert found.params["record_id"] == "mem:semantic:1"
    assert router.match("GET", "/v1/memory") is None
    assert router.allowed_methods("/v1/memory/x") == ("GET", "PATCH", "DELETE")


def test_offline_mode_allows_loopback(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from core import offline

    monkeypatch.setenv(offline.OFFLINE_ENV, "1")
    offline.install_guard()
    instance = LocalApiServer(ApiConfig(port=0, data_root=tmp_path)).start()
    try:
        status, payload = _request(instance, "GET", "/health")
        assert status == 200
        assert payload["status"] == "ok"
    finally:
        instance.stop()
        offline.uninstall_guard()


def test_the_http_layer_imports_no_storage_module() -> None:
    forbidden = {
        "sqlite3",
        "core.memory_db",
        "core.long_term_memory",
        "core.memory_management",
        "core.character_learning_store",
        "storage.json_store",
        "storage.sqlite_store",
    }
    for path in API_DIR.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        modules: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                modules.add(node.module)
        assert modules.isdisjoint(forbidden), (path.name, modules & forbidden)


def test_actor_bound_token_is_the_token_owner(tmp_path: Path) -> None:
    instance = LocalApiServer(
        ApiConfig(port=0, data_root=tmp_path, actor="vision")
    ).start()
    try:
        status, _ = _request(
            instance,
            "POST",
            "/v1/memory/remember",
            body={"content": "Vision's own memory", "owner": "vision"},
            token=instance.token,
        )
        assert status == 201
        status, _ = _request(
            instance,
            "POST",
            "/v1/memory/remember",
            body={"content": "not Vision's memory", "owner": "jarvis"},
            token=instance.token,
        )
        assert status == 403
    finally:
        instance.stop()


def test_health_sends_no_cors_or_wildcard_origin(server: LocalApiServer) -> None:
    connection = http.client.HTTPConnection("127.0.0.1", server.port, timeout=5)
    connection.request("GET", "/health")
    response = connection.getresponse()
    response.read()
    assert response.getheader("Access-Control-Allow-Origin") is None
    assert response.getheader("Access-Control-Allow-Credentials") is None
    assert response.getheader("X-Content-Type-Options") == "nosniff"
    connection.close()


def test_a_bad_token_is_not_written_to_the_log(
    server: LocalApiServer, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("INFO")
    _request(server, "GET", "/v1/characters", token="this-token-must-not-be-logged")
    assert "this-token-must-not-be-logged" not in caplog.text


def test_header_actor_spoofing_is_ignored(server: LocalApiServer) -> None:
    status, created = _request(
        server,
        "POST",
        "/v1/memory/remember",
        body={"content": "header spoof"},
        token=server.token,
        headers={"X-Actor": "natasha", "X-Owner": "natasha", "X-User": "natasha"},
    )
    assert status == 201
    assert created["owner"] == "fayd_al_ruh"


def test_query_actor_spoofing_is_rejected(server: LocalApiServer) -> None:
    status, _ = _request(
        server,
        "POST",
        "/v1/memory/remember?actor=natasha&owner=natasha",
        body={"content": "query spoof"},
        token=server.token,
    )
    assert status in (400, 422)


def test_vision_token_cannot_become_natasha(tmp_path: Path) -> None:
    instance = LocalApiServer(
        ApiConfig(port=0, data_root=tmp_path, actor="vision")
    ).start()
    try:
        status, _ = _request(
            instance,
            "POST",
            "/v1/memory/remember",
            body={"content": "not allowed", "owner": "natasha"},
            token=instance.token,
        )
        assert status == 403
        status, _ = _request(
            instance,
            "GET",
            "/v1/memory/mem:semantic:unknown?owner=natasha",
            token=instance.token,
        )
        assert status in (403, 404)
    finally:
        instance.stop()
