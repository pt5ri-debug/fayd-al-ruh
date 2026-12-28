"""R7-A0.03: the read-only desktop operations and their exact boundaries."""

from __future__ import annotations

import http.client
import json
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from api.config import ApiConfig
from api.desktop_app import (
    APP_FEATURES_OPERATION,
    APP_INFO_OPERATION,
    PUBLIC_FEATURE_KEYS,
    app_features,
    app_features_response,
    app_info,
    app_info_response,
)
from api.desktop_contract import DESKTOP_CONTRACT_VERSION
from api.desktop_health import (
    READY_OPERATION,
    HealthProbe,
    HealthTarget,
    probe_local_ready,
    ready_check_response,
)
from api.desktop_routes import (
    APP_FEATURES_ROUTE,
    APP_INFO_ROUTE,
    BRIDGE_ROUTES,
    CHARACTERS_CATALOG_ROUTE,
    CONVERSATION_STATUS_ROUTE,
    HEALTH_ROUTE,
    HOME_STATUS_ROUTE,
    KNOWLEDGE_SEARCH_ROUTE,
    LEARNING_CURRICULUM_ROUTE,
    LEARNING_STATUS_ROUTE,
    MEMORY_STATUS_ROUTE,
    READY_ROUTE,
    SETTINGS_STATUS_ROUTE,
    STUDIOS_STATUS_ROUTE,
)
from api.server import LocalApiServer
from core.desktop_ui import DesktopUiServer, ui_assets


def _assets(tmp_path: Path):
    source = tmp_path / "ui"
    dist = source / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><div id=root></div>", encoding="utf-8")
    return ui_assets(ui_dir=source)


def _request(operation: str, *, request_id: str = "req-readonly-0001") -> dict[str, object]:
    return {
        "contract_version": DESKTOP_CONTRACT_VERSION,
        "operation": operation,
        "request_id": request_id,
        "timeout_ms": 1_500,
        "payload": {},
    }


def _probe(status: str) -> HealthProbe:
    return HealthProbe(
        ok=True,
        result={
            "status": status,
            "service": "fayd-al-ruh-local-api",
            "contract_version": "1.0",
        },
        category="",
        code="",
        message="",
        retryable=False,
    )


def _result(payload: dict[str, object] | None) -> dict[str, object]:
    assert payload is not None
    result = payload.get("result")
    assert isinstance(result, dict)
    return result


def _error_code(payload: dict[str, object] | None) -> object:
    assert payload is not None
    error = payload.get("error")
    assert isinstance(error, dict)
    return error.get("code")


def _post(
    port: int,
    path: str,
    body: object,
    *,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, str], dict[str, object] | None]:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    payload = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
    request_headers = {"Content-Type": "application/json"}
    if headers:
        request_headers.update(headers)
    connection.request("POST", path, body=payload, headers=request_headers)
    response = connection.getresponse()
    raw = response.read()
    response_headers = {key.lower(): value for key, value in response.getheaders()}
    connection.close()
    decoded = json.loads(raw.decode("utf-8")) if raw else None
    return response.status, response_headers, decoded


def test_app_info_is_the_public_build_metadata() -> None:
    info = app_info()
    assert set(info) == {
        "name",
        "version",
        "packaging",
        "python_version",
        "default_interface",
        "offline",
    }
    assert info["name"] == "Fayd Al-Ruh"
    assert re.fullmatch(r"\d+\.\d+", info["python_version"])
    assert info["packaging"] in {"source", "frozen"}
    assert info["default_interface"] == "tkinter"
    assert info["offline"] in {"enforced", "requested", "not_enforced"}
    assert not any("/" in value or "\\" in value for value in info.values())

    status, payload = app_info_response(_request(APP_INFO_OPERATION))
    assert status == 200
    assert payload["ok"] is True
    assert payload["result"] == info


def test_app_info_rejects_an_invalid_provider_without_leaking_it() -> None:
    status, payload = app_info_response(
        _request(APP_INFO_OPERATION),
        info_provider=lambda: {**app_info(), "owner": "natasha"},
    )
    assert status == 502
    assert payload["error"]["code"] == "INVALID_RESPONSE"

    def broken() -> dict[str, str]:
        raise RuntimeError("/private/path")

    status, payload = app_info_response(_request(APP_INFO_OPERATION), info_provider=broken)
    assert status == 503
    assert "path" not in json.dumps(payload).lower()


def test_app_features_is_a_fixed_public_runtime_list() -> None:
    rows = app_features()
    assert tuple(row["key"] for row in rows) == PUBLIC_FEATURE_KEYS
    assert len(rows) == len(PUBLIC_FEATURE_KEYS)
    for row in rows:
        assert set(row) == {"key", "title", "state"}
        assert row["state"] in {"available", "missing_packages", "needs_system"}
        assert row["title"]
    serialized = json.dumps(rows).lower()
    for forbidden in ("owner", "actor", "token", "natasha", "hakeem", "authorization"):
        assert forbidden not in serialized

    status, payload = app_features_response(_request(APP_FEATURES_OPERATION))
    assert status == 200
    assert payload["result"] == {"features": rows}


def test_app_features_rejects_duplicates_and_non_string_fields() -> None:
    duplicate = [
        {"key": "pdf", "title": "PDF", "state": "available"},
        {"key": "pdf", "title": "PDF", "state": "available"},
    ]
    status, payload = app_features_response(
        _request(APP_FEATURES_OPERATION), features_provider=lambda: duplicate
    )
    assert status == 502
    assert payload["error"]["code"] == "INVALID_RESPONSE"

    bad = [{"key": "pdf", "title": 5, "state": "available"}]
    status, _payload = app_features_response(
        _request(APP_FEATURES_OPERATION), features_provider=lambda: bad
    )
    assert status == 502


def test_ready_operation_reads_the_real_local_api_endpoint(tmp_path: Path) -> None:
    api = LocalApiServer(ApiConfig(host="127.0.0.1", port=0, data_root=tmp_path))
    api.start()
    try:
        probe = probe_local_ready(
            target=HealthTarget("127.0.0.1", api.port, "test"), timeout_seconds=2.0
        )
        assert probe.ok is True
        assert probe.result == {
            "status": "ready",
            "service": "fayd-al-ruh-local-api",
            "contract_version": "1.0",
        }
    finally:
        api.stop()


def test_ready_operation_maps_a_failed_probe_to_a_stable_failure() -> None:
    status, payload = ready_check_response(
        _request(READY_OPERATION),
        probe=lambda timeout: HealthProbe(
            ok=False,
            category="unavailable",
            code="UNAVAILABLE",
            message="The local Python service is not reachable.",
            retryable=True,
        ),
    )
    assert status == 503
    assert payload["operation"] == READY_OPERATION
    assert payload["error"]["code"] == "UNAVAILABLE"


def test_ready_probe_reports_timeout_without_leaking_the_exception() -> None:
    class SlowReady(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            return

        def do_GET(self) -> None:
            time.sleep(0.4)
            self.send_response(200)
            self.end_headers()

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), SlowReady)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        probe = probe_local_ready(
            target=HealthTarget("127.0.0.1", int(httpd.server_address[1]), "test"),
            timeout_seconds=0.1,
        )
        assert probe.ok is False
        assert probe.code == "TIMEOUT"
        assert "timed out" in probe.message.lower()
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_the_desktop_bridge_exposes_thirteen_fixed_operations(tmp_path: Path) -> None:
    calls = {"health": 0, "ready": 0, "info": 0, "features": 0}

    def health(_timeout: float) -> HealthProbe:
        calls["health"] += 1
        return _probe("ok")

    def ready(_timeout: float) -> HealthProbe:
        calls["ready"] += 1
        return _probe("ready")

    def info() -> dict[str, str]:
        calls["info"] += 1
        return app_info()

    def features():
        calls["features"] += 1
        return app_features()

    server = DesktopUiServer(
        _assets(tmp_path),
        port=0,
        health_probe=health,
        ready_probe=ready,
        app_info_provider=info,
        app_features_provider=features,
    )
    server.start()
    try:
        status, headers, payload = _post(server.port, HEALTH_ROUTE, _request("health.check"))
        assert status == 200
        assert headers["cache-control"] == "no-store"
        assert _result(payload)["status"] == "ok"

        status, _headers, payload = _post(server.port, READY_ROUTE, _request(READY_OPERATION))
        assert status == 200
        assert _result(payload)["status"] == "ready"

        status, _headers, payload = _post(server.port, APP_INFO_ROUTE, _request(APP_INFO_OPERATION))
        assert status == 200
        assert _result(payload) == app_info()

        status, _headers, payload = _post(
            server.port, APP_FEATURES_ROUTE, _request(APP_FEATURES_OPERATION)
        )
        assert status == 200
        assert _result(payload) == {"features": app_features()}

        assert calls == {"health": 1, "ready": 1, "info": 1, "features": 1}
        assert set(BRIDGE_ROUTES) == {
            HEALTH_ROUTE,
            READY_ROUTE,
            APP_INFO_ROUTE,
            APP_FEATURES_ROUTE,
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
    finally:
        server.stop()


def _counting_info(calls: dict[str, int]):
    def info() -> dict[str, str]:
        calls["info"] += 1
        return app_info()

    return info


def _counting_features(calls: dict[str, int]):
    def features() -> list[dict[str, str]]:
        calls["features"] += 1
        return app_features()

    return features


def test_an_operation_never_invokes_an_unrelated_python_service(tmp_path: Path) -> None:
    calls = {"info": 0, "features": 0}
    server = DesktopUiServer(
        _assets(tmp_path),
        port=0,
        health_probe=lambda timeout: _probe("ok"),
        ready_probe=lambda timeout: _probe("ready"),
        app_info_provider=_counting_info(calls),
        app_features_provider=_counting_features(calls),
    )
    server.start()
    try:
        status, _headers, payload = _post(
            server.port,
            APP_INFO_ROUTE,
            _request("memory.recall"),
        )
        assert status == 400
        assert _error_code(payload) == "UNSUPPORTED_OPERATION"
        assert calls == {"info": 0, "features": 0}

        status, _headers, payload = _post(
            server.port,
            HEALTH_ROUTE,
            {**_request("health.check"), "payload": {"owner": "natasha"}},
        )
        assert status == 400
        assert _error_code(payload) == "INVALID_REQUEST"
        assert calls == {"info": 0, "features": 0}
    finally:
        server.stop()


def test_the_bridge_enforces_host_origin_forwarding_and_body_bounds(tmp_path: Path) -> None:
    probes = {"health": 0}

    def health(_timeout: float) -> HealthProbe:
        probes["health"] += 1
        return _probe("ok")

    server = DesktopUiServer(_assets(tmp_path), port=0, health_probe=health)
    server.start()
    try:
        for path in BRIDGE_ROUTES:
            connection = http.client.HTTPConnection("127.0.0.1", server.port, timeout=5)
            connection.request("GET", path)
            assert connection.getresponse().status == 405
            connection.close()

        connection = http.client.HTTPConnection("127.0.0.1", server.port, timeout=5)
        connection.request(
            "POST", "/api/other", body=b"{}", headers={"Content-Type": "application/json"}
        )
        assert connection.getresponse().status == 404
        connection.close()

        status, _headers, payload = _post(
            server.port,
            APP_INFO_ROUTE,
            _request(APP_INFO_OPERATION),
            headers={"Origin": "null"},
        )
        assert status == 403
        assert payload is None

        status, _headers, payload = _post(
            server.port,
            APP_INFO_ROUTE,
            _request(APP_INFO_OPERATION),
            headers={"Origin": f"http://127.0.0.1:{server.port + 1}"},
        )
        assert status == 403
        assert payload is None

        status, _headers, payload = _post(
            server.port,
            APP_INFO_ROUTE,
            _request(APP_INFO_OPERATION),
            headers={"Host": "evil.example"},
        )
        assert status == 403
        assert payload is None

        status, _headers, payload = _post(
            server.port,
            HEALTH_ROUTE,
            _request("health.check"),
            headers={"X-Forwarded-For": "203.0.113.9"},
        )
        assert status == 403
        assert payload is None

        status, _headers, payload = _post(
            server.port,
            APP_INFO_ROUTE,
            _request(APP_INFO_OPERATION),
            headers={"Content-Type": "text/plain"},
        )
        assert status == 400
        assert _error_code(payload) == "INVALID_REQUEST"

        status, _headers, payload = _post(
            server.port,
            APP_INFO_ROUTE,
            b"x" * 5_000,
        )
        assert status == 400
        assert _error_code(payload) == "INVALID_REQUEST"
        assert probes["health"] == 0
    finally:
        server.stop()


def test_a_timeout_outside_the_contract_is_refused_before_the_provider() -> None:
    called = {"info": 0}

    def info() -> dict[str, str]:
        called["info"] += 1
        return app_info()

    request = {**_request(APP_INFO_OPERATION), "timeout_ms": 1}
    status, payload = app_info_response(request, info_provider=info)
    assert status == 400
    assert _error_code(payload) == "INVALID_REQUEST"
    assert called["info"] == 0


def test_bounded_response_size_is_still_enforced_by_the_health_probe() -> None:
    class Oversized(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            return

        def do_GET(self) -> None:
            body = b"{" + b" " * 70_000 + b"}"
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Oversized)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        probe = probe_local_ready(
            target=HealthTarget("127.0.0.1", int(httpd.server_address[1]), "test"),
            timeout_seconds=1.0,
        )
        assert probe.ok is False
        assert probe.code == "INVALID_RESPONSE"
        assert "size" in probe.message.lower()
    finally:
        httpd.shutdown()
        httpd.server_close()
