"""The first React-to-Python slice is exactly one safe operation."""

from __future__ import annotations

import http.client
import json
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from api.config import ApiConfig
from api.desktop_health import (
    DESKTOP_CONTRACT_VERSION,
    HEALTH_OPERATION,
    HealthProbe,
    HealthTarget,
    health_check_response,
    probe_local_health,
    resolve_health_target,
)
from api.server import LocalApiServer
from core.desktop_ui import DesktopUiServer, ui_assets


def _assets(tmp_path: Path):
    source = tmp_path / "ui"
    dist = source / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><div id=root></div>", encoding="utf-8")
    return ui_assets(ui_dir=source)


def _request(request_id: str = "req-health-0001") -> dict[str, object]:
    return {
        "contract_version": DESKTOP_CONTRACT_VERSION,
        "operation": HEALTH_OPERATION,
        "request_id": request_id,
        "timeout_ms": 1_500,
        "payload": {},
    }


def _success_probe(timeout: float) -> HealthProbe:
    assert timeout > 0
    return HealthProbe(
        ok=True,
        result={
            "status": "ok",
            "service": "fayd-al-ruh-local-api",
            "contract_version": "1.0",
        },
        category="",
        code="",
        message="",
        retryable=False,
    )


def _post(
    port: int,
    body: object,
    *,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, str], dict[str, object] | None]:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    payload = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
    request_headers = {"Content-Type": "application/json"}
    if headers:
        request_headers.update(headers)
    connection.request("POST", "/api/health", body=payload, headers=request_headers)
    response = connection.getresponse()
    raw = response.read()
    response_headers = {key.lower(): value for key, value in response.getheaders()}
    connection.close()
    decoded = json.loads(raw.decode("utf-8")) if raw else None
    return response.status, response_headers, decoded


def test_resolve_uses_the_configured_fixed_loopback_port() -> None:
    from api.settings import ApiSettings

    class Store:
        def load(self):
            return ApiSettings(enabled=True, host="127.0.0.1", port=8765)

    target = resolve_health_target(Store())
    assert target.usable is True
    assert (target.host, target.port, target.source) == ("127.0.0.1", 8765, "settings")


def test_resolve_reports_an_ephemeral_port_instead_of_guessing() -> None:
    from api.settings import ApiSettings

    class Store:
        def load(self):
            return ApiSettings(enabled=True, host="127.0.0.1", port=0)

    target = resolve_health_target(Store())
    assert target.usable is False
    assert "fixed loopback port" in target.error


def test_health_response_success_is_the_versioned_envelope() -> None:
    status, payload = health_check_response(_request(), probe=_success_probe)
    assert status == 200
    assert payload == {
        "contract_version": DESKTOP_CONTRACT_VERSION,
        "operation": HEALTH_OPERATION,
        "request_id": "req-health-0001",
        "ok": True,
        "result": {
            "status": "ok",
            "service": "fayd-al-ruh-local-api",
            "contract_version": "1.0",
        },
    }
    assert set(payload) == {"contract_version", "operation", "request_id", "ok", "result"}


def test_health_response_refuses_unsupported_operations_and_unsafe_payloads() -> None:
    unsupported = dict(_request())
    unsupported["operation"] = "memory.recall"
    status, payload = health_check_response(unsupported, probe=_success_probe)
    assert status == 400
    assert payload["ok"] is False
    assert payload["error"]["code"] == "UNSUPPORTED_OPERATION"  # type: ignore[index]

    owner_payload = dict(_request())
    owner_payload["payload"] = {"owner": "natasha"}
    status, payload = health_check_response(owner_payload, probe=_success_probe)
    assert status == 400
    assert payload["ok"] is False
    assert "result" not in payload
    assert "natasha" not in json.dumps(payload)


def test_health_response_refuses_a_wide_or_non_string_result() -> None:
    def wide_probe(_timeout: float) -> HealthProbe:
        return HealthProbe(
            ok=True,
            result={
                "status": "ok",
                "service": "fayd-al-ruh-local-api",
                "contract_version": "1.0",
                "owner": "natasha",
            },
            retryable=False,
        )

    status, payload = health_check_response(_request(), probe=wide_probe)
    assert status == 502
    assert payload["ok"] is False
    assert payload["error"]["code"] == "INVALID_RESPONSE"  # type: ignore[index]
    assert "natasha" not in json.dumps(payload)


def test_health_response_maps_timeout_and_unavailable() -> None:
    status, payload = health_check_response(
        _request(),
        probe=lambda _timeout: HealthProbe(
            ok=False,
            category="failed",
            code="TIMEOUT",
            message="The Python health check timed out.",
            retryable=True,
        ),
    )
    assert status == 504
    assert payload["error"]["code"] == "TIMEOUT"  # type: ignore[index]

    status, payload = health_check_response(
        _request(),
        probe=lambda _timeout: HealthProbe(
            ok=False,
            category="unavailable",
            code="UNAVAILABLE",
            message="The local Python service is not reachable.",
            retryable=True,
        ),
    )
    assert status == 503
    assert payload["error"]["category"] == "unavailable"  # type: ignore[index]


def test_probe_reads_the_real_local_api_health_endpoint(tmp_path: Path) -> None:
    server = LocalApiServer(ApiConfig(host="127.0.0.1", port=0, data_root=tmp_path))
    server.start()
    try:
        probe = probe_local_health(
            target=HealthTarget(host="127.0.0.1", port=server.port, source="test"),
            timeout_seconds=2.0,
        )
        assert probe.ok is True
        assert probe.result == {
            "status": "ok",
            "service": "fayd-al-ruh-local-api",
            "contract_version": "1.0",
        }
    finally:
        server.stop()


def test_probe_rejects_a_malformed_or_owner_bearing_health_response() -> None:
    class BadHealth(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            return

        def do_GET(self) -> None:
            body = json.dumps(
                {"status": "ok", "service": "fayd-al-ruh-local-api", "owner": "natasha"}
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), BadHealth)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        probe = probe_local_health(
            target=HealthTarget("127.0.0.1", int(httpd.server_address[1]), "test"),
            timeout_seconds=1.0,
        )
        assert probe.ok is False
        assert probe.code == "INVALID_RESPONSE"
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_probe_reports_unavailable_when_nothing_is_listening() -> None:
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = int(sock.getsockname()[1])
    sock.close()
    probe = probe_local_health(
        target=HealthTarget("127.0.0.1", port, "test"), timeout_seconds=0.5
    )
    assert probe.ok is False
    assert probe.code == "UNAVAILABLE"


def test_probe_reports_timeout_without_leaking_the_exception() -> None:
    class SlowHealth(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            return

        def do_GET(self) -> None:
            time.sleep(0.5)
            self.send_response(200)
            self.end_headers()

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), SlowHealth)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        probe = probe_local_health(
            target=HealthTarget("127.0.0.1", int(httpd.server_address[1]), "test"),
            timeout_seconds=0.1,
        )
        assert probe.ok is False
        assert probe.code == "TIMEOUT"
        assert "timed out" in probe.message.lower()
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_the_desktop_server_exposes_only_the_health_route(tmp_path: Path) -> None:
    server = DesktopUiServer(_assets(tmp_path), port=0, health_probe=_success_probe)
    server.start()
    try:
        status, headers, payload = _post(server.port, _request())
        assert status == 200
        assert headers["content-type"].startswith("application/json")
        assert headers["cache-control"] == "no-store"
        assert payload is not None and payload["ok"] is True

        connection = http.client.HTTPConnection("127.0.0.1", server.port, timeout=5)
        connection.request("GET", "/api/health")
        assert connection.getresponse().status == 405
        connection.close()

        connection = http.client.HTTPConnection("127.0.0.1", server.port, timeout=5)
        connection.request("POST", "/api/other", body=b"{}", headers={"Content-Type": "application/json"})
        assert connection.getresponse().status == 404
        connection.close()

        bad_origin = {"Origin": f"http://127.0.0.1:{server.port + 1}"}
        status, _headers, payload = _post(server.port, _request(), headers=bad_origin)
        assert status == 403
        assert payload is None

        status, _headers, payload = _post(server.port, b"not-json")
        assert status == 400
        assert payload is not None and payload["error"]["code"] == "INVALID_REQUEST"  # type: ignore[index]
    finally:
        server.stop()


def test_the_desktop_route_reads_the_real_local_api_health_payload(tmp_path: Path) -> None:
    api = LocalApiServer(ApiConfig(host="127.0.0.1", port=0, data_root=tmp_path / "api"))
    api.start()
    target = HealthTarget("127.0.0.1", api.port, "test")
    server = DesktopUiServer(
        _assets(tmp_path),
        port=0,
        health_probe=lambda timeout: probe_local_health(
            timeout_seconds=timeout, target=target
        ),
    )
    server.start()
    try:
        status, _headers, payload = _post(server.port, _request("req-health-real-1"))
        assert status == 200
        assert payload is not None
        assert payload["result"] == {
            "status": "ok",
            "service": "fayd-al-ruh-local-api",
            "contract_version": "1.0",
        }
    finally:
        server.stop()
        api.stop()
