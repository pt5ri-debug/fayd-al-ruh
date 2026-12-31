"""The Unified Application Launcher: independence, ownership, and the Local API rule."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from core.application_launcher import (
    STATE_EXITED,
    STATE_FAILED,
    STATE_RUNNING,
    STATE_UNAVAILABLE,
    SURFACE_KEYS,
    SURFACE_REACT_WEB,
    SURFACE_TKINTER,
    Availability,
    LauncherReport,
    UnifiedLauncher,
    launcher_status,
)
from gui.launcher import LauncherService


class FakeProcess:
    def __init__(self, *, pid: int = 4100, running: bool = True, code: int = 0) -> None:
        self.pid = pid
        self._running = running
        self._code = code
        self.terminated = False
        self.killed = False
        self.waited = False

    def poll(self) -> int | None:
        return None if self._running else self._code

    def terminate(self) -> None:
        self.terminated = True
        self._running = False

    def kill(self) -> None:
        self.killed = True
        self._running = False

    def wait(self, timeout: float | None = None) -> int:
        self.waited = True
        return self._code


class FakeServer:
    def __init__(self) -> None:
        self.running = True


class FakeWeb:
    url = "http://127.0.0.1:4321/#/home"

    def __init__(self) -> None:
        self.server = FakeServer()
        self.stopped = False

    def stop(self) -> None:
        self.stopped = True
        self.server.running = False


def _ready() -> Availability:
    return Availability(True, "ready for the test")


def _missing(detail: str = "not available here") -> Availability:
    return Availability(False, detail)


def _engine(**kwargs: object) -> UnifiedLauncher:
    defaults: dict[str, object] = {
        "tkinter_probe": _ready,
        "web_probe": _ready,
        "desktop_probe": _missing,
        "spawn": lambda command, cwd: FakeProcess(),
        "web_starter": lambda **options: FakeWeb(),
    }
    defaults.update(kwargs)
    return UnifiedLauncher(**defaults)  # type: ignore[arg-type]


# -- environment report ------------------------------------------------------


def test_status_names_the_three_independent_surfaces() -> None:
    report = _engine().statuses()
    assert [status.key for status in report.statuses] == list(SURFACE_KEYS)
    assert report.running == ()


def test_status_is_honest_about_what_cannot_start() -> None:
    engine = _engine(
        tkinter_probe=lambda: _missing("Tkinter is not installed"),
        web_probe=lambda: _missing("npm is not installed"),
        desktop_probe=lambda: _missing("cargo is not installed"),
    )
    report = engine.statuses()
    assert all(status.state == STATE_UNAVAILABLE for status in report.statuses)
    assert all(not status.available for status in report.statuses)
    assert "Tkinter" in report.by_key(SURFACE_TKINTER).detail  # type: ignore[union-attr]


def test_launcher_status_never_claims_the_local_api() -> None:
    report = launcher_status()
    local = report["local_api"]
    assert isinstance(local, dict)
    assert local["owned_by_launcher"] is False
    assert local["auto_started"] is False


# -- independence ------------------------------------------------------------


def test_one_surface_failing_does_not_stop_another() -> None:
    def failing_spawn(command: list[str], cwd: Path) -> FakeProcess:
        raise OSError("no display")

    engine = _engine(spawn=failing_spawn)
    report = engine.start_all([SURFACE_TKINTER, SURFACE_REACT_WEB])
    assert report.by_key(SURFACE_TKINTER).state == STATE_FAILED  # type: ignore[union-attr]
    assert report.by_key(SURFACE_REACT_WEB).state == STATE_RUNNING  # type: ignore[union-attr]
    assert report.by_key(SURFACE_REACT_WEB).owned is True  # type: ignore[union-attr]


def test_start_all_runs_all_three_when_they_are_available() -> None:
    commands: list[list[str]] = []

    def spawn(command: list[str], cwd: Path) -> FakeProcess:
        commands.append(list(command))
        return FakeProcess()

    engine = _engine(spawn=spawn, desktop_probe=_ready)
    report = engine.start_all()
    assert [status.key for status in report.running] == list(SURFACE_KEYS)
    assert commands[0][1:] == ["-m", "cli", "gui"]
    assert commands[1] == ["npm", "run", "tauri:dev"]


def test_a_web_failure_leaves_the_tkinter_process_running() -> None:
    def failing_web(**options: object) -> FakeWeb:
        raise RuntimeError("the bridge could not start")

    engine = _engine(web_starter=failing_web)
    report = engine.start_all([SURFACE_TKINTER, SURFACE_REACT_WEB])
    assert report.by_key(SURFACE_REACT_WEB).state == STATE_FAILED  # type: ignore[union-attr]
    assert report.by_key(SURFACE_TKINTER).state == STATE_RUNNING  # type: ignore[union-attr]


def test_stopping_tkinter_leaves_react_web_running() -> None:
    process = FakeProcess()
    web = FakeWeb()
    engine = _engine(spawn=lambda command, cwd: process, web_starter=lambda **options: web)
    engine.start_all([SURFACE_TKINTER, SURFACE_REACT_WEB])
    assert engine.stop(SURFACE_TKINTER) is True
    assert process.terminated is True
    assert engine.status(SURFACE_REACT_WEB).state == STATE_RUNNING
    assert web.server.running is True
    assert engine.stop(SURFACE_REACT_WEB) is True
    assert web.stopped is True
    assert engine.running_keys() == ()


def test_stopping_react_web_leaves_tkinter_running() -> None:
    process = FakeProcess()
    web = FakeWeb()
    engine = _engine(spawn=lambda command, cwd: process, web_starter=lambda **options: web)
    engine.start_all([SURFACE_TKINTER, SURFACE_REACT_WEB])
    assert engine.stop(SURFACE_REACT_WEB) is True
    assert engine.status(SURFACE_TKINTER).state == STATE_RUNNING
    assert process.terminated is False


# -- ownership ---------------------------------------------------------------


def test_stop_never_touches_a_process_the_launcher_did_not_spawn() -> None:
    external = FakeProcess(pid=9999)
    engine = _engine()
    assert engine.stop(SURFACE_TKINTER) is False
    assert external.terminated is False
    assert external.killed is False


def test_stop_does_not_terminate_a_process_that_already_exited() -> None:
    process = FakeProcess(running=False, code=0)
    engine = _engine(spawn=lambda command, cwd: process)
    engine.start(SURFACE_TKINTER)
    assert engine.status(SURFACE_TKINTER).state == STATE_EXITED
    assert engine.stop(SURFACE_TKINTER) is False
    assert process.terminated is False


def test_stop_all_only_reports_the_surfaces_it_owned() -> None:
    engine = _engine()
    assert engine.stop_all() == ()


# -- Local API ---------------------------------------------------------------


def test_the_default_web_starter_never_starts_the_local_api(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, object]] = []

    def fake_launch_ui(**options: object) -> FakeWeb:
        calls.append(dict(options))
        return FakeWeb()

    import core.desktop_ui as desktop_ui

    monkeypatch.setattr(desktop_ui, "launch_ui", fake_launch_ui)
    from core.application_launcher import _default_web_starter

    session = _default_web_starter(open_browser=False)
    assert session.url.startswith("http://127.0.0.1")
    assert calls == [
        {
            "open_browser": False,
            "port": 0,
            "start_local_api": False,
            "runtime": None,
        }
    ]


def test_the_launcher_has_no_option_to_start_the_local_api() -> None:
    with pytest.raises(TypeError):
        UnifiedLauncher(start_local_api=True)  # type: ignore[call-arg]


# -- waiting and idempotence -------------------------------------------------


def test_wait_returns_once_every_owned_surface_has_stopped() -> None:
    process = FakeProcess()
    engine = _engine(spawn=lambda command, cwd: process)
    engine.start(SURFACE_TKINTER)
    ticks: list[LauncherReport] = []
    process._running = False
    engine.wait(poll_interval=0.01, on_tick=ticks.append)
    assert ticks
    assert ticks[-1].by_key(SURFACE_TKINTER).state == STATE_EXITED  # type: ignore[union-attr]


def test_start_is_idempotent_for_a_running_surface() -> None:
    process = FakeProcess()
    spawned: list[object] = []

    def spawn(command: list[str], cwd: Path) -> FakeProcess:
        spawned.append(command)
        return process

    engine = _engine(spawn=spawn)
    first = engine.start(SURFACE_TKINTER)
    second = engine.start(SURFACE_TKINTER)
    assert first.state == second.state == STATE_RUNNING
    assert len(spawned) == 1


def test_unknown_surface_is_refused() -> None:
    with pytest.raises(KeyError):
        _engine().start("word-processor")


# -- the Tk-free service -----------------------------------------------------


def test_service_rows_match_the_engine_statuses() -> None:
    service = LauncherService(_engine())
    rows = service.rows()
    assert [row["key"] for row in rows] == list(SURFACE_KEYS)
    assert service.surface_keys() == SURFACE_KEYS
    assert service.spec(SURFACE_TKINTER).title == "Tkinter Desktop"


# -- CLI ---------------------------------------------------------------------


def _cli_engine(monkeypatch: pytest.MonkeyPatch, engine: UnifiedLauncher) -> None:
    import cli.launcher as cli_launcher

    monkeypatch.setattr(cli_launcher, "UnifiedLauncher", lambda **kwargs: engine)


def test_cli_status_reports_the_environment(capsys: pytest.CaptureFixture[str]) -> None:
    from cli.launcher import main

    assert main(["status"]) == 0
    output = capsys.readouterr().out
    assert "Unified Launcher" in output
    assert "Tkinter Desktop" in output
    assert "Local API" in output


def test_cli_status_json_is_machine_readable(capsys: pytest.CaptureFixture[str]) -> None:
    from cli.launcher import main

    assert main(["status", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert len(payload["surfaces"]) == 3
    assert payload["local_api"]["auto_started"] is False


def test_cli_start_once_starts_and_stops_what_it_owns(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    process = FakeProcess()
    engine = _engine(spawn=lambda command, cwd: process)
    _cli_engine(monkeypatch, engine)
    from cli.launcher import main

    assert main(["start", "--surface", SURFACE_TKINTER, "--once"]) == 0
    output = capsys.readouterr().out
    assert "running" in output
    assert "stopped: tkinter" in output
    assert process.terminated is True


def test_cli_start_refuses_when_nothing_can_run(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    engine = _engine(
        tkinter_probe=lambda: _missing(),
        web_probe=lambda: _missing(),
        desktop_probe=lambda: _missing(),
    )
    _cli_engine(monkeypatch, engine)
    from cli.launcher import main

    assert main(["start", "--surface", SURFACE_TKINTER]) == 3
    assert "No interface could start" in capsys.readouterr().err


def test_cli_surfaces_lists_all_three(capsys: pytest.CaptureFixture[str]) -> None:
    from cli.launcher import main

    assert main(["surfaces"]) == 0
    output = capsys.readouterr().out
    for key in SURFACE_KEYS:
        assert key in output


def test_cli_is_wired_into_the_menu_and_dispatch() -> None:
    from cli.__main__ import _COMMANDS
    from cli.menu import MENU, run_launcher

    assert _COMMANDS["launcher"] is run_launcher
    assert _COMMANDS["unified-launcher"] is run_launcher
    assert any(action is run_launcher for _, action, _ in MENU)


def test_the_sidebar_offers_the_launcher() -> None:
    from gui.actions import action_by_key, grouped_visible_actions

    action = action_by_key("launcher")
    assert action is not None
    assert action.hidden is False
    visible = [entry.key for _, entries in grouped_visible_actions() for entry in entries]
    assert "launcher" in visible


# -- the real React Web server, with a stand-in Tk process -------------------


def test_real_react_web_and_a_child_process_stay_independent(tmp_path: Path) -> None:
    """A real bridge server and a real child process; stopping one keeps the other.

    Tkinter itself is unavailable in this headless container, so the child is a
    long-running Python process standing in for the Tk process. The React Web
    surface is the **real** Desktop UI Bridge server, not a fake.
    """
    from core.desktop_ui import ui_assets

    if not ui_assets().ready:
        pytest.skip("the React bundle has not been built")
    engine = UnifiedLauncher(
        open_browser=False,
        tkinter_probe=_ready,
        web_probe=_ready,
        desktop_probe=_missing,
        spawn=lambda command, cwd: subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(60)"],
            cwd=str(tmp_path),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ),
    )
    try:
        engine.start(SURFACE_TKINTER)
        engine.start(SURFACE_REACT_WEB)
        assert engine.status(SURFACE_TKINTER).running is True
        web = engine.status(SURFACE_REACT_WEB)
        assert web.running is True
        assert web.url.startswith("http://127.0.0.1:")
        assert engine.stop(SURFACE_TKINTER) is True
        assert engine.status(SURFACE_REACT_WEB).running is True
        assert engine.stop(SURFACE_REACT_WEB) is True
        assert engine.running_keys() == ()
    finally:
        engine.shutdown()


@pytest.mark.skipif(
    not os.environ.get("DISPLAY"),
    reason="the Unified Launcher window needs a display (CI runs under xvfb-run)",
)
def test_the_unified_launcher_window_draws_three_independent_cards() -> None:
    tk = pytest.importorskip("tkinter")
    from gui.launcher_dialog import LauncherDialog
    from gui.themes import LIGHT_THEME, default_theme

    root = tk.Tk()
    root.withdraw()
    try:
        dialog = LauncherDialog(
            root,
            LauncherService(_engine()),
            theme=default_theme(),
            font="",
            mono="",
        )
        root.update()
        assert set(dialog._cards) == set(SURFACE_KEYS)
        for key in SURFACE_KEYS:
            assert dialog._cards[key]["start"].winfo_exists() == 1
            assert dialog._cards[key]["stop"].winfo_exists() == 1
        dialog.retheme(LIGHT_THEME)
        assert set(dialog._cards) == set(SURFACE_KEYS)
        dialog.retype(None)
        assert set(dialog._cards) == set(SURFACE_KEYS)
        dialog._close()
    finally:
        root.destroy()


@pytest.mark.skipif(
    not os.environ.get("DISPLAY"),
    reason="a real Tkinter window needs a display (CI runs under xvfb-run)",
)
def test_real_tkinter_and_react_web_run_together_and_stop_independently() -> None:
    """The required proof: the real Tk GUI and the real React Web bridge together.

    Closing (stopping) the Tk process must leave the React Web server running, and
    stopping the server must not have required the Tk process. Both are the real
    commands the launcher runs -- ``python -m cli gui`` and the Desktop UI Bridge --
    not stand-ins.
    """
    pytest.importorskip("tkinter")
    from core.desktop_ui import ui_assets

    if not ui_assets().ready:
        pytest.skip("the React bundle has not been built")

    engine = UnifiedLauncher(open_browser=False)
    try:
        tk_status = engine.start(SURFACE_TKINTER)
        assert tk_status.running is True
        deadline = time.monotonic() + 15.0
        while time.monotonic() < deadline:
            current = engine.status(SURFACE_TKINTER)
            if not current.running:
                pytest.fail(f"the Tkinter window exited early: {current.detail}")
            if current.owned:
                break
            time.sleep(0.1)
        time.sleep(1.0)
        assert engine.status(SURFACE_TKINTER).running is True

        web_status = engine.start(SURFACE_REACT_WEB)
        assert web_status.running is True
        assert web_status.url.startswith("http://127.0.0.1:")

        assert engine.stop(SURFACE_TKINTER) is True
        assert engine.status(SURFACE_TKINTER).running is False
        assert engine.status(SURFACE_REACT_WEB).running is True

        assert engine.stop(SURFACE_REACT_WEB) is True
        assert engine.running_keys() == ()
    finally:
        engine.shutdown()


def test_tkinter_window_is_the_evidence_of_readiness() -> None:
    from core.desktop_native import NativeWindowInfo

    process = FakeProcess(pid=5100)
    engine = _engine(
        spawn=lambda command, cwd: process,
        tkinter_window_probe=lambda pid: NativeWindowInfo(
            hwnd=9001, pid=pid, title="Fayd Al-Ruh", class_name="TkTopLevel", visible=True
        ),
    )
    status = engine.start(SURFACE_TKINTER)
    assert status.running
    assert status.ready
    assert status.native_window
    assert status.window_title == "Fayd Al-Ruh"
    assert "hwnd 9001" in status.evidence


def test_a_tkinter_process_without_a_window_is_running_but_not_ready() -> None:
    process = FakeProcess(pid=5101)
    engine = _engine(
        spawn=lambda command, cwd: process,
        tkinter_window_probe=lambda _pid: None,
    )
    status = engine.start(SURFACE_TKINTER)
    assert status.running
    assert not status.ready
    assert "no Tkinter window" in status.detail


def test_wait_for_ready_waits_for_a_window_and_a_web_answer() -> None:
    from core.desktop_native import NativeWindowInfo

    process = FakeProcess(pid=5102)
    calls = {"n": 0}

    def window_probe(pid: int) -> NativeWindowInfo | None:
        calls["n"] += 1
        if calls["n"] < 2:
            return None
        return NativeWindowInfo(9002, pid, "Fayd Al-Ruh", "TkTopLevel", True)

    engine = _engine(
        spawn=lambda command, cwd: process,
        tkinter_window_probe=window_probe,
        web_health_probe=lambda _url: (True, "HTTP 200"),
    )
    engine.start(SURFACE_TKINTER)
    report = engine.wait_for_ready((SURFACE_TKINTER,), timeout=2, poll_interval=0.01)
    status = report.by_key(SURFACE_TKINTER)
    assert status is not None and status.ready
