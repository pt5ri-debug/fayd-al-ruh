"""The React desktop workspace must be buildable, served, and honestly reported."""

from __future__ import annotations

import http.client
import json
import os
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from core import desktop_ui
from core.desktop_ui import (
    DesktopUiBuildError,
    DesktopUiServer,
    DesktopUiUnavailable,
    build_ui,
    ensure_assets,
    launch_ui,
    open_in_background,
    preview_ui,
    stop_background_workspace,
    ui_assets,
    ui_status,
)


def _source(tmp_path: Path, *, built: bool = True) -> Path:
    source = tmp_path / "ui"
    (source / "src").mkdir(parents=True, exist_ok=True)
    (source / "package.json").write_text('{"name":"test-ui"}', encoding="utf-8")
    (source / "src" / "main.tsx").write_text("export {}\n", encoding="utf-8")
    if built:
        dist = source / "dist"
        (dist / "assets").mkdir(parents=True, exist_ok=True)
        (dist / "index.html").write_text("<!doctype html><div id=root></div>", encoding="utf-8")
        (dist / "assets" / "app.js").write_bytes(b"console.log('ui')\n")
    return source


def _write_build(source: Path) -> subprocess.CompletedProcess[str]:
    dist = source / "dist"
    (dist / "assets").mkdir(parents=True, exist_ok=True)
    (dist / "index.html").write_text("<!doctype html><div id=root></div>", encoding="utf-8")
    (dist / "assets" / "app.js").write_text("console.log('built')\n", encoding="utf-8")
    return subprocess.CompletedProcess(["npm", "run", "build"], 0, "built", "")


def test_assets_report_a_ready_build_and_a_stale_source(tmp_path: Path) -> None:
    source = _source(tmp_path)
    assets = ui_assets(ui_dir=source)

    assert assets.ready is True
    assert assets.source_present is True
    assert assets.asset_count == 2
    assert assets.stale is False

    os.utime(source / "src" / "main.tsx", (2_000_000_000, 2_000_000_000))
    assert ui_assets(ui_dir=source).stale is True


def test_auto_build_repairs_a_missing_bundle_with_an_injected_runner(tmp_path: Path, monkeypatch) -> None:
    source = _source(tmp_path, built=False)
    (source / "node_modules").mkdir()
    calls: list[list[str]] = []

    def runner(command: list[str], *, cwd: Path, timeout: int) -> subprocess.CompletedProcess[str]:
        calls.append(command)
        assert cwd == source
        assert timeout == desktop_ui.BUILD_TIMEOUT_SECONDS
        return _write_build(source)

    monkeypatch.setattr(desktop_ui.shutil, "which", lambda name: "/usr/bin/npm")
    assets = ensure_assets(ui_dir=source, runner=runner)

    assert assets.ready is True
    assert calls == [["/usr/bin/npm", "run", "build"]]


def test_a_stale_bundle_is_rebuilt_unless_auto_build_is_disabled(tmp_path: Path, monkeypatch) -> None:
    source = _source(tmp_path)
    dist_index = source / "dist" / "index.html"
    os.utime(source / "src" / "main.tsx", (2_000_000_000, 2_000_000_000))
    assert ui_assets(ui_dir=source).stale is True

    (source / "node_modules").mkdir()
    monkeypatch.setattr(desktop_ui.shutil, "which", lambda name: "/usr/bin/npm")
    with pytest.raises(DesktopUiUnavailable, match="stale"):
        ensure_assets(ui_dir=source, auto_build=False)
    assert not (source / "dist" / "assets" / "app.js").read_text(encoding="utf-8").startswith("built")

    def runner(command: list[str], *, cwd: Path, timeout: int) -> subprocess.CompletedProcess[str]:
        return _write_build(source)

    assets = ensure_assets(ui_dir=source, runner=runner)
    assert assets.ready is True
    assert "built" in (source / "dist" / "assets" / "app.js").read_text(encoding="utf-8")
    assert dist_index.exists()


def test_a_failed_build_is_reported_as_a_build_error(tmp_path: Path, monkeypatch) -> None:
    source = _source(tmp_path, built=False)
    (source / "node_modules").mkdir()
    monkeypatch.setattr(desktop_ui.shutil, "which", lambda name: "/usr/bin/npm")

    def runner(command: list[str], *, cwd: Path, timeout: int) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(command, 1, "", "vite failed")

    result = build_ui(ui_dir=source, runner=runner)
    assert result.ok is False
    assert result.returncode == 1
    assert "vite failed" in result.output

    with pytest.raises(DesktopUiBuildError, match="vite failed"):
        ensure_assets(ui_dir=source, runner=runner)


def test_the_launcher_serves_only_the_built_files_on_loopback(tmp_path: Path) -> None:
    source = _source(tmp_path)
    assets = ui_assets(ui_dir=source)
    server = DesktopUiServer(assets, port=0)
    server.start()
    base = f"http://127.0.0.1:{server.port}"
    try:
        with urllib.request.urlopen(f"{base}/", timeout=5) as response:
            body = response.read().decode("utf-8")
            assert response.status == 200
            assert "id=root" in body
            assert response.headers["X-Frame-Options"] == "DENY"
            assert "default-src 'self'" in response.headers["Content-Security-Policy"]

        with urllib.request.urlopen(f"{base}/assets/app.js", timeout=5) as response:
            assert response.read().decode("utf-8") == "console.log('ui')\n"
            assert response.headers["Cache-Control"].startswith("public")

        with pytest.raises(urllib.error.HTTPError) as missing:
            urllib.request.urlopen(f"{base}/assets/missing.js", timeout=5)
        assert missing.value.code == 404

        connection = http.client.HTTPConnection("127.0.0.1", server.port, timeout=5)
        connection.request("GET", "/../package.json")
        assert connection.getresponse().status == 404
        connection.close()

        connection = http.client.HTTPConnection("127.0.0.1", server.port, timeout=5)
        connection.request("GET", "/", headers={"Host": "evil.example"})
        assert connection.getresponse().status == 403
        connection.close()
    finally:
        server.stop()


def test_stopping_releases_the_port_and_leaves_no_owned_thread(tmp_path: Path) -> None:
    server = DesktopUiServer(ui_assets(ui_dir=_source(tmp_path)), port=0)
    server.start()
    port = server.port
    try:
        with urllib.request.urlopen(server.url, timeout=5) as response:
            assert response.status == 200
    finally:
        server.stop()

    assert server.running is False
    assert not any(thread.name == "fayd-desktop-ui" for thread in threading.enumerate())

    probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        probe.bind(("127.0.0.1", port))
    finally:
        probe.close()


def test_stop_is_idempotent_and_closes_a_server_that_never_started(tmp_path: Path) -> None:
    assets = ui_assets(ui_dir=_source(tmp_path))
    server = DesktopUiServer(assets, port=0)
    server.stop()
    server.stop()
    assert server.running is False

    failed = DesktopUiServer(assets, port=0)

    def fail_to_start() -> None:
        raise RuntimeError("thread start failed")

    failed._thread.start = fail_to_start  # type: ignore[method-assign]
    with pytest.raises(RuntimeError, match="thread start failed"):
        failed.start()
    failed.stop()
    failed.stop()
    assert failed.running is False


def test_stop_does_not_wait_for_the_stdlib_half_second_poll(tmp_path: Path) -> None:
    """The old 0.5 s serve_forever poll made every stop take about 502 ms."""
    server = DesktopUiServer(ui_assets(ui_dir=_source(tmp_path)), port=0)
    server.start()
    try:
        started = time.perf_counter()
        server.stop()
        elapsed = time.perf_counter() - started
    finally:
        server.stop()

    assert desktop_ui.SERVER_POLL_INTERVAL < 0.5
    assert elapsed < 0.3, f"stop still waited {elapsed * 1000:.1f} ms"


def test_stopping_one_server_does_not_close_an_unrelated_listener(tmp_path: Path) -> None:
    other = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    other.bind(("127.0.0.1", 0))
    other.listen(1)
    other_port = other.getsockname()[1]
    server = DesktopUiServer(ui_assets(ui_dir=_source(tmp_path)), port=0)
    try:
        server.start()
        server.stop()
        connection = socket.create_connection(("127.0.0.1", other_port), timeout=2)
        connection.close()
    finally:
        server.stop()
        other.close()


def test_ctrl_c_stops_the_launch_and_returns_cleanly(tmp_path: Path, monkeypatch) -> None:
    from cli import desktop_ui as cli_ui

    class _Assets:
        dist_dir = tmp_path
        asset_count = 1

    class _Server:
        def wait(self) -> None:
            raise KeyboardInterrupt

    class _Launch:
        assets = _Assets()
        url = "http://127.0.0.1:8765/#/home"
        browser_opened = False
        server = _Server()
        stopped = False

        def stop(self) -> None:
            self.stopped = True

    launch = _Launch()
    monkeypatch.setattr(cli_ui, "launch_ui", lambda **options: launch)
    assert cli_ui.main(["open", "--no-local-api"]) == 0
    assert launch.stopped is True


def test_only_loopback_bind_hosts_are_accepted(tmp_path: Path) -> None:
    assets = ui_assets(ui_dir=_source(tmp_path))
    with pytest.raises(ValueError):
        DesktopUiServer(assets, host="0.0.0.0")


def test_a_static_preview_serves_the_bundle_and_refuses_the_bridge(tmp_path: Path) -> None:
    assets = ui_assets(ui_dir=_source(tmp_path))
    server = DesktopUiServer(assets, host="0.0.0.0", port=0, static_only=True)
    server.start()
    try:
        assert server.static_only is True
        assert server.url.startswith("http://127.0.0.1:")
        base = f"http://127.0.0.1:{server.port}"

        with urllib.request.urlopen(f"{base}/", timeout=5) as response:
            assert response.status == 200
            assert "id=root" in response.read().decode("utf-8")
            assert response.headers["X-Frame-Options"] == "DENY"

        connection = http.client.HTTPConnection("127.0.0.1", server.port, timeout=5)
        connection.request("GET", "/", headers={"Host": "preview.example"})
        assert connection.getresponse().status == 200
        connection.close()

        for headers in ({}, {"Host": "preview.example"}):
            connection = http.client.HTTPConnection("127.0.0.1", server.port, timeout=5)
            connection.request(
                "POST",
                "/api/health",
                body=b"{}",
                headers={"Content-Type": "application/json", **headers},
            )
            assert connection.getresponse().status == 404
            connection.close()

        connection = http.client.HTTPConnection("127.0.0.1", server.port, timeout=5)
        connection.request("GET", "/api/health")
        assert connection.getresponse().status == 404
        connection.close()
    finally:
        server.stop()


def test_the_preview_defaults_to_loopback_and_never_widens_it(tmp_path: Path) -> None:
    """The preview is a local service: only an explicit host widens the bind."""
    from core import desktop_ui as core_ui

    assert core_ui.PREVIEW_HOST == "127.0.0.1"
    assert core_ui.DEFAULT_HOST == "127.0.0.1"

    opened: list[str] = []

    def opener(url: str) -> bool:
        opened.append(url)
        return True

    launch = preview_ui(
        ui_dir=_source(tmp_path),
        auto_build=False,
        browser=opener,
        port=0,
    )
    try:
        assert launch.server.host == "127.0.0.1"
        assert launch.url.startswith("http://127.0.0.1:")
        with urllib.request.urlopen(launch.url.split("#")[0], timeout=5) as response:
            assert response.status == 200
    finally:
        launch.stop()


def test_the_preview_launcher_never_starts_the_local_api(tmp_path: Path) -> None:
    opened: list[str] = []

    def opener(url: str) -> bool:
        opened.append(url)
        return True

    launch = preview_ui(
        ui_dir=_source(tmp_path),
        auto_build=False,
        browser=opener,
        host="127.0.0.1",
        port=0,
    )
    try:
        assert launch.static_only is True
        assert launch.runtime is None
        assert launch.assets.ready is True
        assert opened == [launch.url]
        payload = launch.as_dict()
        assert payload["static_only"] is True
        assert payload["local_api"] is None

        connection = http.client.HTTPConnection("127.0.0.1", launch.server.port, timeout=5)
        connection.request(
            "POST", "/api/health", body=b"{}", headers={"Content-Type": "application/json"}
        )
        assert connection.getresponse().status == 404
        connection.close()

        assert ui_status()["preview"] == {
            "command": "python -m cli ui preview",
            "default_host": "127.0.0.1",
            "bridge_available": False,
            "note": "A preview serves the built bundle only; every bridge route is refused.",
            "opt_in_host": "0.0.0.0",
        }
    finally:
        launch.stop()


def test_the_preview_subcommand_binds_an_explicit_interface() -> None:
    from cli import desktop_ui as cli_ui

    args = cli_ui._parser().parse_args(
        ["preview", "--host", "0.0.0.0", "--port", "12000", "--no-browser"]
    )
    assert args.command == "preview"
    assert args.host == "0.0.0.0"
    assert args.port == 12000
    assert args.no_browser is True
    assert args.build is False

    defaults = cli_ui._parser().parse_args(["preview"])
    assert defaults.host == "127.0.0.1"  # local-first: a wildcard bind is opt-in
    assert defaults.port == 0

    assert cli_ui.main(["preview", "--port", "70000"]) == 2
    assert cli_ui.main(["preview", "--host", "   "]) == 2


def test_launch_ui_reports_the_url_and_can_open_a_browser(tmp_path: Path) -> None:
    source = _source(tmp_path)
    opened: list[str] = []

    def opener(url: str) -> bool:
        opened.append(url)
        return True

    launch = launch_ui(
        ui_dir=source,
        auto_build=False,
        browser=opener,
        port=0,
    )
    try:
        assert launch.assets.ready is True
        assert launch.url.startswith("http://127.0.0.1:")
        assert launch.url.endswith("/#/home")
        assert launch.browser_opened is True
        assert opened == [launch.url]
        status = launch.as_dict()
        assert status["url"] == launch.url
        assert status["assets"]["ready"] is True  # type: ignore[index]
    finally:
        launch.server.stop()


def test_status_is_honest_about_the_tkinter_default_and_backend(tmp_path: Path) -> None:
    status = ui_status()
    assert status["mode"] == "react-desktop-workspace"
    assert status["default_interface"] == "tkinter"
    assert status["backend_connected"] is True
    assert status["owner_scoped_connected"] is False
    assert status["connected_operations"] == [
        "health.check",
        "health.ready",
        "app.info",
        "app.features",
        "home.status",
        "conversation.status",
        "memory.status",
        "learning.status",
        "characters.catalog",
        "studios.status",
        "settings.status",
        "learning.curriculum",
    ]
    assert status["bridge_routes"] == {
        "health.check": "/api/health",
        "health.ready": "/api/health/ready",
        "app.info": "/api/app/info",
        "app.features": "/api/app/features",
        "home.status": "/api/home/status",
        "conversation.status": "/api/conversation/status",
        "memory.status": "/api/memory/status",
        "learning.status": "/api/learning/status",
        "characters.catalog": "/api/characters/catalog",
        "studios.status": "/api/studios/status",
        "settings.status": "/api/settings/status",
        "learning.curriculum": "/api/learning/curriculum",
    }
    assert "knowledge.search" not in status["connected_operations"]
    assert "knowledge.search" not in status["bridge_routes"]
    withheld = status["withheld_operations"]
    assert isinstance(withheld, dict)
    assert "knowledge.search" in withheld
    assert "D-C" in withheld["knowledge.search"]
    assert len(status["connected_operations"]) == 12
    assert status["health_requires_token"] is False
    assert status["health_owner_scoped"] is False
    assert status["launch_command"] == "python -m cli ui"
    assert status["tkinter_command"] == "python -m cli gui"
    assert json.loads(desktop_ui.status_json())["mode"] == "react-desktop-workspace"


def test_the_cli_registers_the_ui_command_and_a_menu_entry() -> None:
    from cli import menu
    from cli.__main__ import _COMMANDS

    assert menu.run_desktop_ui in _COMMANDS.values()
    assert "run_desktop_ui" in menu.__all__
    labels = [title for title, _command, _argv in menu.MENU]
    assert "Open the new React desktop workspace (browser UI, distinct from Tkinter)" in labels


def test_open_flags_work_before_or_after_the_subcommand() -> None:
    from cli.desktop_ui import _parser

    before = _parser().parse_args(["--build", "--port", "8765", "open", "--no-browser"])
    after = _parser().parse_args(["open", "--build", "--port", "8765", "--no-browser"])
    for args in (before, after):
        assert args.build is True
        assert args.port == 8765
        assert args.no_browser is True
        assert args.no_local_api is False

    skipped = _parser().parse_args(["open", "--no-local-api"])
    assert skipped.no_local_api is True


def test_the_gui_sidebar_opens_the_react_workspace(tmp_path: Path) -> None:
    from gui.actions import ACTION_GROUPS, action_by_key, visible_actions

    action = action_by_key("desktop-ui")
    assert action.hidden is False
    assert action.sidebar_label == "React workspace (new UI)"
    assert action.argv == ("open", "--no-wait")
    visible = {item.key for item in visible_actions()}
    assert "desktop-ui" in visible
    assistant = next(group for group in ACTION_GROUPS if group.key == "assistant")
    assert "desktop-ui" in assistant.keys

    first = open_in_background(
        ui_dir=_source(tmp_path), auto_build=False, open_browser=False, port=0
    )
    try:
        assert first.server.running is True
        second = open_in_background(
            ui_dir=_source(tmp_path), auto_build=False, open_browser=False, port=0
        )
        assert second is first
    finally:
        assert stop_background_workspace() is True
    assert first.server.running is False

def test_no_local_api_is_forwarded_to_the_launcher(monkeypatch, tmp_path: Path) -> None:
    from cli import desktop_ui as cli_ui

    captured: dict[str, object] = {}

    class _Assets:
        dist_dir = tmp_path
        asset_count = 1

    class _Launch:
        assets = _Assets()
        url = "http://127.0.0.1:8765/"
        browser_opened = False
        server = object()

    def _fake_open(**kwargs: object) -> _Launch:
        captured.update(kwargs)
        return _Launch()

    monkeypatch.setattr(cli_ui, "open_in_background", _fake_open)
    assert cli_ui.main(["open", "--no-wait", "--no-local-api"]) == 0
    assert captured["start_local_api"] is False

    captured.clear()
    assert cli_ui.main(["open", "--no-wait"]) == 0
    assert captured["start_local_api"] is True


def _bridge(tmp_path: Path):
    from core.desktop_ui import DesktopUiServer, ui_assets

    server = DesktopUiServer(ui_assets(ui_dir=_source(tmp_path)), port=0)
    server.start()
    return server


def _post_operation(port: int, path: str, body: bytes) -> tuple[int, bytes]:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        connection.request(
            "POST",
            path,
            body=body,
            headers={"Content-Type": "application/json", "Content-Length": str(len(body))},
        )
        response = connection.getresponse()
        return response.status, response.read()
    finally:
        connection.close()


def test_the_excluded_knowledge_search_route_is_refused_at_runtime(tmp_path: Path) -> None:
    server = _bridge(tmp_path)
    body = json.dumps(
        {
            "contract_version": "DesktopOperationRequest.v1",
            "operation": "knowledge.search",
            "request_id": "req-d-c-0001",
            "timeout_ms": 1_500,
            "payload": {"query": "porosity", "limit": 3},
        }
    ).encode("utf-8")
    try:
        # The closed route table answers 404, with no operation envelope at all.
        for path in (
            "/api/knowledge/search",
            "/api/knowledge/search/",
            "/api/knowledge/search?limit=3",
        ):
            status, payload = _post_operation(server.port, path, body)
            assert status == 404, path
            # The stdlib error page, never an operation envelope.
            assert b'"operation"' not in payload, path
            assert b'"result"' not in payload, path
    finally:
        server.stop()


def test_no_other_bridge_route_serves_a_knowledge_search(tmp_path: Path) -> None:
    server = _bridge(tmp_path)
    body = json.dumps(
        {
            "contract_version": "DesktopOperationRequest.v1",
            "operation": "knowledge.search",
            "request_id": "req-d-c-0002",
            "timeout_ms": 1_500,
            "payload": {"query": "porosity", "limit": 3},
        }
    ).encode("utf-8")
    try:
        from api.desktop_routes import BRIDGE_ROUTES

        for route in BRIDGE_ROUTES:
            status, payload = _post_operation(server.port, route, body)
            assert status != 404, f"{route} is no longer routed"
            if payload:
                decoded = json.loads(payload.decode("utf-8"))
                assert decoded.get("operation") != "knowledge.search", route
                assert decoded.get("result", {}).get("results") is None, route
    finally:
        server.stop()


def test_every_remaining_operation_is_still_routed_and_answers(tmp_path: Path) -> None:
    server = _bridge(tmp_path)
    try:
        from api.desktop_routes import BRIDGE_ROUTES

        assert len(BRIDGE_ROUTES) == 12
        for route in BRIDGE_ROUTES:
            status, payload = _post_operation(server.port, route, b"{}")
            assert status in (200, 400), route
            assert status != 404, route
            if payload:
                json.loads(payload.decode("utf-8"))
    finally:
        server.stop()
