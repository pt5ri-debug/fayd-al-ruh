"""The desktop workspace must start, adopt, expose, and stop the Local API safely."""

from __future__ import annotations

import http.client
import json
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from api.desktop_health import (
    HealthTarget,
    probe_budget_seconds,
    probe_local_health,
    timeout_probe,
    unavailable_probe,
)
from api.lifecycle import ApiLifecycleManager
from api.settings import ApiSettings, ApiSettingsStore
from core import desktop_runtime, desktop_ui
from core.desktop_runtime import DesktopRuntime, DesktopRuntimeState
from core.desktop_ui import DesktopUiServer, launch_ui, ui_assets


def _source(tmp_path: Path) -> Path:
    source = tmp_path / "ui"
    dist = source / "dist"
    (dist / "assets").mkdir(parents=True, exist_ok=True)
    (dist / "index.html").write_text("<!doctype html><div id=root></div>", encoding="utf-8")
    return source


def _free_port() -> int:
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = int(sock.getsockname()[1])
    sock.close()
    return port


def _manager(tmp_path: Path, *, enabled: bool = True, port: int | None = None) -> ApiLifecycleManager:
    settings = ApiSettings(enabled=enabled, port=port or _free_port())
    return ApiLifecycleManager(
        settings,
        data_root=tmp_path,
        settings_store=ApiSettingsStore(tmp_path),
    )


def _started_runtime(tmp_path: Path, *, port: int) -> DesktopRuntime:
    manager = _manager(tmp_path, port=port)
    manager.provision_token()
    runtime = DesktopRuntime(manager, readiness_timeout=3.0)
    assert runtime.start().state == DesktopRuntimeState.READY.value
    return runtime


def _request(operation: str, *, request_id: str = "runtime-test-0001") -> dict[str, object]:
    return {
        "contract_version": "1.0",
        "operation": operation,
        "request_id": request_id,
        "timeout_ms": 1_500,
        "payload": {},
    }


def _post(port: int, path: str, body: object, *, timeout: float = 5.0) -> tuple[int, dict[str, object]]:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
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
    return status, json.loads(raw.decode("utf-8")) if raw else {}


def _local_api_threads() -> int:
    return sum(thread.name == "fayd-local-api" for thread in threading.enumerate())


def test_a_disabled_service_is_reported_immediately_and_never_starts(tmp_path: Path) -> None:
    runtime = DesktopRuntime(_manager(tmp_path, enabled=False))
    before = runtime.snapshot()
    assert before.state == DesktopRuntimeState.DISABLED.value
    assert "Local API settings" in before.detail

    started_at = time.monotonic()
    snapshot = runtime.start()
    elapsed = time.monotonic() - started_at

    assert elapsed < 0.5
    assert snapshot.state == DesktopRuntimeState.DISABLED.value
    assert snapshot.running is False
    assert "disabled" in snapshot.detail.lower()
    assert _local_api_threads() == 0

    probe = runtime.health_probe(1.5)
    assert probe.ok is False
    assert probe.code == "UNAVAILABLE"
    assert "Local API settings" in probe.message


def test_an_enabled_service_without_a_token_reports_the_real_next_step(tmp_path: Path) -> None:
    runtime = DesktopRuntime(_manager(tmp_path, enabled=True))

    snapshot = runtime.start()

    assert snapshot.state == DesktopRuntimeState.UNAVAILABLE.value
    assert snapshot.running is False
    assert "token" in snapshot.detail.lower()
    assert _local_api_threads() == 0


def test_a_timeout_on_the_initial_probe_is_reported_as_unreachable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    manager = _manager(tmp_path, enabled=True)
    runtime = DesktopRuntime(manager)
    monkeypatch.setattr(
        desktop_runtime,
        "probe_local_ready",
        lambda **kwargs: timeout_probe("closed loopback port timed out"),
    )

    snapshot = runtime.start()

    assert snapshot.state == DesktopRuntimeState.UNAVAILABLE.value
    assert "token" in snapshot.detail.lower()
    assert _local_api_threads() == 0


def test_one_runtime_starts_one_service_and_the_ui_routes_reach_it(tmp_path: Path) -> None:
    port = _free_port()
    runtime = _started_runtime(tmp_path, port=port)
    launch = launch_ui(
        ui_dir=_source(tmp_path),
        auto_build=False,
        open_browser=False,
        port=0,
        runtime=runtime,
    )
    try:
        assert launch.runtime is runtime
        assert _local_api_threads() == 1
        status, health = _post(launch.server.port, "/api/health", _request("health.check"))
        assert status == 200
        assert health["ok"] is True
        assert health["result"]["status"] == "ok"  # type: ignore[index]
        status, ready = _post(launch.server.port, "/api/health/ready", _request("health.ready"))
        assert status == 200
        assert ready["ok"] is True
        assert ready["result"]["status"] == "ready"  # type: ignore[index]
    finally:
        launch.stop()
    try:
        # The caller supplied this runtime, so the workspace must not stop the
        # Local API it did not create.
        assert runtime.ready is True
        assert _local_api_threads() == 1
    finally:
        runtime.stop()

    assert _local_api_threads() == 0
    assert runtime.state == DesktopRuntimeState.STOPPED.value


def test_a_second_runtime_adopts_a_ready_service_instead_of_binding_again(tmp_path: Path) -> None:
    port = _free_port()
    first = _started_runtime(tmp_path, port=port)
    second_manager = _manager(tmp_path, port=port)
    second = DesktopRuntime(second_manager, readiness_timeout=2.0)
    try:
        adopted = second.start()
        assert adopted.state == DesktopRuntimeState.READY.value
        assert adopted.owned is False
        assert _local_api_threads() == 1

        stopped = second.stop()
        assert "adopted" in stopped.detail.lower()
        assert _local_api_threads() == 1
        assert first.health_probe(1.0).ok is True
    finally:
        second.stop()
        first.stop()
    assert _local_api_threads() == 0


def test_the_bridge_budget_answers_before_the_caller_aborts() -> None:
    assert probe_budget_seconds(1_500) == 1.15
    assert probe_budget_seconds(2_000) == 1.65
    assert probe_budget_seconds(250) == 0.1


def test_a_slow_local_api_returns_a_504_before_the_client_timeout(tmp_path: Path) -> None:
    class SlowHealth(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            return

        def do_GET(self) -> None:
            time.sleep(3.0)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b"{}")

    fake = ThreadingHTTPServer(("127.0.0.1", 0), SlowHealth)
    fake.daemon_threads = True
    thread = threading.Thread(target=fake.serve_forever, daemon=True)
    thread.start()
    target = HealthTarget("127.0.0.1", int(fake.server_address[1]), "test")

    def probe(timeout: float):
        return probe_local_health(target=target, timeout_seconds=timeout)

    server = DesktopUiServer(
        ui_assets(ui_dir=_source(tmp_path)),
        port=0,
        health_probe=probe,
    )
    server.start()
    started_at = time.monotonic()
    try:
        status, payload = _post(
            server.port,
            "/api/health",
            _request("health.check"),
            timeout=1.5,
        )
        elapsed = time.monotonic() - started_at
        assert status == 504
        assert payload["ok"] is False
        assert payload["error"]["code"] == "TIMEOUT"  # type: ignore[index]
        assert elapsed < 1.5
    finally:
        server.stop()
        fake.shutdown()
        fake.server_close()


def test_launch_ui_can_leave_the_local_api_alone(tmp_path: Path) -> None:
    launch = launch_ui(
        ui_dir=_source(tmp_path),
        auto_build=False,
        open_browser=False,
        port=0,
        start_local_api=False,
    )
    try:
        assert launch.runtime is None
        assert launch.as_dict()["local_api"] is None
    finally:
        launch.stop()


def test_the_runtime_status_surfaces_never_expose_the_token(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    port = _free_port()
    runtime = _started_runtime(tmp_path, port=port)
    launch = launch_ui(
        ui_dir=_source(tmp_path),
        auto_build=False,
        open_browser=False,
        port=0,
        runtime=runtime,
    )
    try:
        token = json.loads(
            (tmp_path / "local_api" / "token.json").read_text(encoding="utf-8")
        )["token"]
        monkeypatch.setattr(desktop_ui, "DesktopRuntime", lambda: runtime)
        surfaces = {
            "runtime snapshot": json.dumps(runtime.snapshot().to_primitive()),
            "launch payload": json.dumps(launch.as_dict()),
            "health probe": str(runtime.health_probe(1.0)),
            "ready probe": str(runtime.ready_probe(1.0)),
            "ui status": json.dumps(desktop_ui.ui_status()),
            "status text": desktop_ui.status_text(),
        }
        for label, surface in surfaces.items():
            assert token not in surface, label
    finally:
        launch.stop()
        runtime.stop()


def test_failure_and_shutdown_status_never_expose_the_token(tmp_path: Path) -> None:
    occupied = socket.socket()
    occupied.bind(("127.0.0.1", 0))
    occupied.listen(1)
    port = int(occupied.getsockname()[1])
    manager = _manager(tmp_path, port=port)
    manager.provision_token()
    runtime = DesktopRuntime(manager, readiness_timeout=0.5)
    try:
        failed = runtime.start()
        token = json.loads(
            (tmp_path / "local_api" / "token.json").read_text(encoding="utf-8")
        )["token"]
        assert failed.state == DesktopRuntimeState.FAILED.value
        assert token not in json.dumps(failed.to_primitive())
        assert token not in manager.status().describe()
        stopped = runtime.stop()
        assert token not in json.dumps(stopped.to_primitive())
    finally:
        occupied.close()
        runtime.stop()


def test_a_failed_readiness_stop_clears_runtime_ownership(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    manager = _manager(tmp_path)
    manager.provision_token()
    runtime = DesktopRuntime(manager, readiness_timeout=0.5)
    monkeypatch.setattr(
        runtime,
        "_wait_ready",
        lambda target, timeout: unavailable_probe("The Local API did not answer."),
    )

    snapshot = runtime.start()

    assert snapshot.state == DesktopRuntimeState.FAILED.value
    assert snapshot.owned is False
    assert manager.status().running is False
    assert _local_api_threads() == 0


def test_a_failed_launch_stops_only_the_runtime_it_created(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class FakeRuntime:
        def __init__(self) -> None:
            self.started = False
            self.stopped = False

        def start(self) -> object:
            self.started = True
            return object()

        def stop(self) -> object:
            self.stopped = True
            return object()

        def health_probe(self, timeout: float) -> object:
            return object()

        def ready_probe(self, timeout: float) -> object:
            return object()

        def snapshot(self) -> object:
            return object()

    def refuse(*args: object, **kwargs: object) -> object:
        raise ValueError("the workspace server could not be created")

    created = FakeRuntime()
    monkeypatch.setattr(desktop_ui, "DesktopRuntime", lambda: created)
    monkeypatch.setattr(desktop_ui, "DesktopUiServer", refuse)

    with pytest.raises(ValueError):
        launch_ui(
            ui_dir=_source(tmp_path),
            auto_build=False,
            open_browser=False,
            port=0,
        )
    assert created.started is True
    assert created.stopped is True

    supplied = FakeRuntime()
    with pytest.raises(ValueError):
        launch_ui(
            ui_dir=_source(tmp_path),
            auto_build=False,
            open_browser=False,
            port=0,
            runtime=supplied,  # type: ignore[arg-type]
        )
    assert supplied.started is True
    assert supplied.stopped is False


def test_concurrent_starts_share_one_local_api_listener(tmp_path: Path) -> None:
    port = _free_port()
    manager = _manager(tmp_path, port=port)
    manager.provision_token()
    runtime = DesktopRuntime(manager, readiness_timeout=3.0)
    results: list[object] = []
    workers = [
        threading.Thread(target=lambda: results.append(runtime.start()), daemon=True)
        for _ in range(4)
    ]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(timeout=5)

    try:
        assert len(results) == 4
        assert all(
            result.state == DesktopRuntimeState.READY.value  # type: ignore[attr-defined]
            for result in results
        )
        assert _local_api_threads() == 1
        assert runtime.ready is True
    finally:
        runtime.stop()

    assert _local_api_threads() == 0
