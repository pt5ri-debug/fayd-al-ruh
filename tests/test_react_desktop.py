from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import core.desktop_native as native
import core.react_desktop as desktop
import pytest
from core.application_launcher import (
    SURFACE_REACT_DESKTOP,
    Availability,
    UnifiedLauncher,
    react_desktop_availability,
)
from core.desktop_native import NativeWindowInfo


def _make_checkout(root: Path, *, valid_config: bool = True) -> Path:
    ui = root / "ui"
    (ui / "node_modules" / ".bin").mkdir(parents=True)
    (ui / "node_modules" / ".bin" / "tauri").write_text("#!/bin/sh\n", encoding="utf-8")
    (ui / "src-tauri").mkdir()
    config: dict[str, Any] = {
        "build": {
            "beforeDevCommand": "npm run dev",
            "devUrl": "http://localhost:1420",
            "beforeBuildCommand": "npm run build",
            "frontendDist": "../dist",
        },
        "app": {"windows": [{"title": "Fayd Al-Ruh"}]},
    }
    if not valid_config:
        config["build"]["devUrl"] = "http://localhost:9999"
    (ui / "src-tauri" / "tauri.conf.json").write_text(json.dumps(config), encoding="utf-8")
    return root


def _fake_which(name: str) -> str | None:
    if name in {"node", "npm", "cargo", "rustc"}:
        return f"/fake/{name}"
    return None


def test_readiness_reports_every_prerequisite_and_the_next_step(tmp_path, monkeypatch):
    root = _make_checkout(tmp_path)
    monkeypatch.setattr(desktop, "_which", _fake_which)
    monkeypatch.setattr(desktop, "port_open", lambda *args, **kwargs: False)
    desktop.clear_readiness_cache()

    readiness = desktop.check_readiness(root, refresh=True)

    assert readiness.ready_for_dev is True
    assert readiness.ready_for_build is True
    assert readiness.native_proof_supported is (os.name == "nt")
    assert readiness.config.ok is True
    assert readiness.config.window_title == "Fayd Al-Ruh"
    assert "Vite on http://localhost:1420" in readiness.describe()
    assert "this is not the Tauri window" in readiness.describe()
    assert readiness.dev_url_reachable is False


def test_a_missing_tool_is_named_with_a_real_next_step(tmp_path, monkeypatch):
    root = _make_checkout(tmp_path)

    def which(name: str) -> str | None:
        return None if name == "cargo" else _fake_which(name)

    monkeypatch.setattr(desktop, "_which", which)
    monkeypatch.setattr(desktop, "port_open", lambda *args, **kwargs: False)
    desktop.clear_readiness_cache()

    readiness = desktop.check_readiness(root, refresh=True)

    assert readiness.ready_for_dev is False
    assert [check.key for check in readiness.missing] == ["cargo"]
    assert any("rustup.rs" in step for step in readiness.next_steps)
    assert "missing" in readiness.describe()


def test_an_invalid_dev_url_is_refused(tmp_path):
    root = _make_checkout(tmp_path, valid_config=False)
    config = desktop.read_tauri_config(root)
    assert config.ok is False
    assert "devUrl" in config.detail


def test_a_missing_config_is_refused(tmp_path):
    config = desktop.read_tauri_config(tmp_path)
    assert config.ok is False
    assert "absent" in config.detail


def test_built_app_prefers_release_and_finds_the_windows_name(tmp_path):
    target = tmp_path / "ui" / "src-tauri" / "target"
    name = "fayd-ui.exe" if os.name == "nt" else "fayd-ui"
    (target / "debug").mkdir(parents=True)
    (target / "debug" / name).write_bytes(b"debug")
    assert desktop.built_app_path(tmp_path) == target / "debug" / name
    (target / "release").mkdir()
    (target / "release" / name).write_bytes(b"release")
    assert desktop.built_app_path(tmp_path) == target / "release" / name


def test_native_proof_off_windows_is_honest():
    assert native.IS_WINDOWS is (os.name == "nt")
    if os.name == "nt":
        pytest.skip("the non-Windows honesty check is for POSIX")
    proof = native.launch_and_prove(Path("/does/not/exist"))
    assert proof.ok is False
    assert proof.opened is False
    assert "only available on Windows" in proof.detail
    assert native.main(["--exe", "x"]) == 3


def test_descendant_pids_includes_the_caller():
    assert os.getpid() in native.descendant_pids(os.getpid())


def test_iter_windows_is_empty_off_windows():
    if os.name == "nt":
        pytest.skip("this checks the POSIX fallback")
    assert native.iter_windows() == ()
    assert native.find_window_for_process(os.getpid(), timeout=0) is None


def test_launcher_uses_the_ui_folder_for_react_desktop(tmp_path, monkeypatch):
    root = _make_checkout(tmp_path)
    seen: list[Path] = []

    class FakeProcess:
        pid = 4242

        def poll(self):
            return None

        def terminate(self):
            return None

        def kill(self):
            return None

        def wait(self, timeout=None):
            return 0

    def spawn(command, *, cwd):
        seen.append(cwd)
        return FakeProcess()

    launcher = UnifiedLauncher(
        root=root,
        spawn=spawn,
        tkinter_probe=lambda: Availability(True, "ok"),
        web_probe=lambda: Availability(False, "off"),
        desktop_probe=lambda: Availability(True, "ok"),
        window_probe=lambda pid: None,
    )
    report = launcher.start(SURFACE_REACT_DESKTOP)
    assert report.state == "running"
    assert seen == [root / "ui"]


def test_a_running_desktop_without_a_window_is_not_called_native(tmp_path):
    class FakeProcess:
        pid = 4242

        def poll(self):
            return None

        def terminate(self):
            return None

        def kill(self):
            return None

        def wait(self, timeout=None):
            return 0

    launcher = UnifiedLauncher(
        root=tmp_path,
        spawn=lambda command, *, cwd: FakeProcess(),
        tkinter_probe=lambda: Availability(False, "off"),
        web_probe=lambda: Availability(False, "off"),
        desktop_probe=lambda: Availability(True, "ok"),
        window_probe=lambda pid: None,
    )
    report = launcher.start(SURFACE_REACT_DESKTOP)
    assert report.state == "running"
    assert report.native_window is False
    assert "no native window is open yet" in report.detail


def test_a_running_desktop_with_a_window_is_reported_as_native(tmp_path):
    class FakeProcess:
        pid = 4242

        def poll(self):
            return None

        def terminate(self):
            return None

        def kill(self):
            return None

        def wait(self, timeout=None):
            return 0

    window = NativeWindowInfo(hwnd=99, pid=4242, title="Fayd Al-Ruh", class_name="Tauri", visible=True)
    launcher = UnifiedLauncher(
        root=tmp_path,
        spawn=lambda command, *, cwd: FakeProcess(),
        tkinter_probe=lambda: Availability(False, "off"),
        web_probe=lambda: Availability(False, "off"),
        desktop_probe=lambda: Availability(True, "ok"),
        window_probe=lambda pid: window,
    )
    report = launcher.start(SURFACE_REACT_DESKTOP)
    assert report.native_window is True
    assert report.window_title == "Fayd Al-Ruh"
    assert "native window 'Fayd Al-Ruh' is open" in report.detail


def test_availability_uses_the_measured_readiness(tmp_path, monkeypatch):
    root = _make_checkout(tmp_path)
    monkeypatch.setattr(desktop, "_which", _fake_which)
    monkeypatch.setattr(desktop, "port_open", lambda *args, **kwargs: False)
    desktop.clear_readiness_cache()

    ready = react_desktop_availability(root)
    assert ready.available is True
    assert "Ready for development" in ready.detail
    assert "IPC bridge remains unapproved" in ready.detail

    def which(name: str) -> str | None:
        return None if name == "cargo" else _fake_which(name)

    monkeypatch.setattr(desktop, "_which", which)
    desktop.clear_readiness_cache()
    missing = react_desktop_availability(root)
    assert missing.available is False
    assert "Rust cargo" in missing.detail
    assert "Next:" in missing.detail


def test_cli_status_check_config_and_artifact(tmp_path, monkeypatch, capsys):
    from cli import react_desktop as cli

    root = _make_checkout(tmp_path)
    monkeypatch.setattr(desktop, "_which", _fake_which)
    monkeypatch.setattr(desktop, "port_open", lambda *args, **kwargs: False)
    desktop.clear_readiness_cache()

    assert cli.main(["--root", str(root), "status", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ready_for_dev"] is True
    assert payload["native_proof_supported"] is (os.name == "nt")

    assert cli.main(["--root", str(root), "check"]) == 0
    capsys.readouterr()
    assert cli.main(["--root", str(root), "config", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True

    assert cli.main(["--root", str(root), "artifact"]) == 4
    target = root / "ui" / "src-tauri" / "target" / "release"
    target.mkdir(parents=True)
    (target / ("fayd-ui.exe" if os.name == "nt" else "fayd-ui")).write_bytes(b"app")
    assert cli.main(["--root", str(root), "artifact"]) == 0


def test_cli_smoke_is_unsupported_off_windows(tmp_path):
    from cli import react_desktop as cli

    if os.name == "nt":
        pytest.skip("this checks the POSIX refusal")
    assert cli.main(["--root", str(tmp_path), "smoke"]) == 3


def test_cli_build_uses_no_bundle_by_default(tmp_path, monkeypatch):
    from cli import react_desktop as cli

    seen: list[list[str]] = []
    monkeypatch.setattr(cli, "_run", lambda command, *, cwd: seen.append(command) or 0)
    assert cli.main(["--root", str(tmp_path), "build", "--no-check"]) == 0
    assert seen
    assert seen[0][-2:] == ["--", "--no-bundle"]


def test_menu_and_gui_expose_the_readiness_action():
    import cli.menu as menu
    from gui import actions

    assert "run_react_desktop" in menu.__all__
    assert menu.run_react_desktop is not None
    assert any(action.key == "react-desktop" for action in actions.ACTIONS)
    assert any("React Desktop" in title for title, _, _ in menu.MENU)


def _built_app(root: Path) -> Path:
    target = root / "ui" / "src-tauri" / "target" / "release"
    target.mkdir(parents=True, exist_ok=True)
    app = target / ("fayd-ui.exe" if os.name == "nt" else "fayd-ui")
    app.write_bytes(b"app")
    return app


def test_launcher_prefers_the_built_app_and_runs_it_in_place(tmp_path):
    root = _make_checkout(tmp_path)
    app = _built_app(root)
    seen: list[tuple[list[str], Path]] = []

    class FakeProcess:
        pid = 4242

        def poll(self):
            return None

        def terminate(self):
            return None

        def kill(self):
            return None

        def wait(self, timeout=None):
            return 0

    def spawn(command, *, cwd):
        seen.append((list(command), cwd))
        return FakeProcess()

    launcher = UnifiedLauncher(
        root=root,
        spawn=spawn,
        tkinter_probe=lambda: Availability(False, "off"),
        web_probe=lambda: Availability(False, "off"),
        desktop_probe=lambda: Availability(True, "ok"),
        window_probe=lambda pid: None,
    )
    launcher.start(SURFACE_REACT_DESKTOP)
    assert seen == [([str(app)], app.parent)]


def test_launcher_availability_accepts_a_built_app_without_rust(tmp_path, monkeypatch):
    root = _make_checkout(tmp_path)
    _built_app(root)

    def which(name: str) -> str | None:
        return None if name in {"cargo", "rustc"} else _fake_which(name)

    monkeypatch.setattr(desktop, "_which", which)
    monkeypatch.setattr(desktop, "port_open", lambda *args, **kwargs: False)
    desktop.clear_readiness_cache()
    availability = react_desktop_availability(root)
    assert availability.available is True
    assert "built native app" in availability.detail


def test_launcher_native_proof_uses_the_launcher_seam(tmp_path, monkeypatch):
    monkeypatch.setattr(desktop, "IS_WINDOWS", True)

    class Status:
        running = True
        native_window = True
        window_title = "Fayd Al-Ruh"
        detail = "the launcher sees the window"

    class FakeLauncher:
        def __init__(self, root=None):
            self.stopped = False
            self.shut = False

        def start(self, key):
            return Status()

        def status(self, key):
            return Status()

        def stop(self, key):
            self.stopped = True
            return True

        def shutdown(self):
            self.shut = True

    proof = desktop.prove_launcher_manages_native(
        tmp_path, timeout=1, launcher_factory=lambda root=None: FakeLauncher(root)
    )
    assert proof.ok is True
    assert proof.native_window is True
    assert proof.window_title == "Fayd Al-Ruh"


def test_manage_cli_is_unsupported_off_windows():
    if os.name == "nt":
        pytest.skip("this checks the POSIX refusal")
    assert desktop.main(["manage", "--timeout", "1"]) == 3
