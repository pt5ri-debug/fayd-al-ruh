"""Tests for the three-surface concurrent runtime acceptance."""

from __future__ import annotations

from dataclasses import replace

import pytest
from core.application_launcher import (
    STATE_RUNNING,
    STATE_STOPPED,
    SURFACE_KEYS,
    SURFACE_REACT_WEB,
    Availability,
    SurfaceStatus,
    UnifiedLauncher,
    probe_web_ready,
)
from core.desktop_native import IS_WINDOWS
from core.three_surface_acceptance import (
    AcceptanceReport,
    ThreeSurfaceAcceptance,
    process_alive,
)


class FakeLauncher:
    """A launcher-shaped double with real independent stop/restart semantics."""

    def __init__(self, *, ready: dict[str, bool] | None = None) -> None:
        self.ready = ready or dict.fromkeys(SURFACE_KEYS, True)
        self.states = dict.fromkeys(SURFACE_KEYS, STATE_STOPPED)
        self.pids = {key: 2_147_000_000 + index for index, key in enumerate(SURFACE_KEYS)}
        self.owned = dict.fromkeys(SURFACE_KEYS, False)
        self.start_calls = 0
        self.stop_calls: list[str] = []

    def _status(self, key: str) -> SurfaceStatus:
        running = self.states[key] == STATE_RUNNING
        return SurfaceStatus(
            key=key,
            title=key,
            state=self.states[key],
            detail=f"{key} {self.states[key]}",
            available=True,
            owned=self.owned[key],
            pid=self.pids[key] if running else None,
            url="http://127.0.0.1:9/" if key == SURFACE_REACT_WEB and running else "",
            ready=running and self.ready[key],
            evidence="fake evidence" if running and self.ready[key] else "",
        )

    def statuses(self):
        from core.application_launcher import LauncherReport

        return LauncherReport(tuple(self._status(key) for key in SURFACE_KEYS))

    def start_all(self, keys: object = None):
        self.start_calls += 1
        for key in SURFACE_KEYS:
            if self.states[key] != STATE_RUNNING:
                self.states[key] = STATE_RUNNING
                self.owned[key] = True
        return self.statuses()

    def wait_for_ready(self, keys: object = None, **_kwargs: object):
        return self.statuses()

    def start(self, key: str) -> SurfaceStatus:
        self.states[key] = STATE_RUNNING
        self.owned[key] = True
        return self._status(key)

    def stop(self, key: str) -> bool:
        self.stop_calls.append(key)
        if not self.owned[key]:
            return False
        self.states[key] = STATE_STOPPED
        self.owned[key] = False
        return True

    def stop_all(self) -> tuple[str, ...]:
        stopped = []
        for key in reversed(SURFACE_KEYS):
            if self.stop(key):
                stopped.append(key)
        return tuple(stopped)

    def shutdown(self) -> None:
        self.stop_all()


def test_the_whole_concurrent_acceptance_passes_on_a_correct_launcher() -> None:
    report = ThreeSurfaceAcceptance(FakeLauncher(), require_windows=False).run()
    assert isinstance(report, AcceptanceReport)
    assert report.ok, report.describe()
    assert not report.blocked
    names = {step.name for step in report.steps}
    assert "start-all" in names
    assert "start-all-twice" in names
    assert "stop-all" in names
    assert "launcher-close" in names
    for key in SURFACE_KEYS:
        assert f"independent-stop-{key}" in names
        assert f"independent-restart-{key}" in names


def test_start_all_requires_evidence_not_just_a_process() -> None:
    launcher = FakeLauncher(ready={"tkinter": False, "react-web": True, "react-desktop": True})
    report = ThreeSurfaceAcceptance(launcher, require_windows=False).run()
    start = next(step for step in report.steps if step.name == "start-all")
    assert not start.ok
    assert not report.ok
    assert any(status.key == "tkinter" and not status.ready for status in start.statuses)


def test_one_unready_surface_does_not_hide_the_others() -> None:
    launcher = FakeLauncher(ready={"tkinter": True, "react-web": True, "react-desktop": False})
    report = ThreeSurfaceAcceptance(launcher, require_windows=False).run()
    start = next(step for step in report.steps if step.name == "start-all")
    assert {status.key for status in start.statuses if status.ready} == {"tkinter", "react-web"}


def test_stop_all_is_idempotent_and_reports_no_orphan() -> None:
    launcher = FakeLauncher()
    report = ThreeSurfaceAcceptance(launcher, require_windows=False).run()
    stop_all = next(step for step in report.steps if step.name == "stop-all")
    twice = next(step for step in report.steps if step.name == "stop-all-twice")
    assert stop_all.ok
    assert twice.ok
    assert twice.extra == {"stopped": []}


def test_a_non_windows_host_is_blocked_not_failed() -> None:
    if IS_WINDOWS:
        pytest.skip("this negative control is for a non-Windows host")
    report = ThreeSurfaceAcceptance(FakeLauncher(), require_windows=True).run()
    assert report.blocked
    assert not report.ok
    assert report.steps[0].name == "platform"


def test_process_alive_is_false_for_a_pid_that_does_not_exist() -> None:
    assert process_alive(0) is False
    assert process_alive(2_147_483_000) is False


def test_probe_web_ready_requires_the_built_html_workspace() -> None:
    from core.desktop_ui import launch_ui, ui_assets

    if not ui_assets().ready:
        pytest.skip("the React bundle is not built in this environment")
    session = launch_ui(open_browser=False, port=0, start_local_api=False)
    try:
        ok, evidence = probe_web_ready(session.url)
        assert ok, evidence
        assert "HTTP 200" in evidence
    finally:
        session.stop()


def test_web_status_is_not_ready_without_an_http_answer() -> None:
    class Server:
        running = True

    class Session:
        server = Server()
        url = "http://127.0.0.1:9/"

        def stop(self) -> None:
            Server.running = False

    launcher = UnifiedLauncher(
        web_starter=lambda **_kwargs: Session(),
        web_probe=lambda: Availability(True, "fake"),
        web_health_probe=lambda _url: (False, "connection refused"),
    )
    status = launcher.start(SURFACE_REACT_WEB)
    assert status.running
    assert not status.ready
    assert "not answering" in status.detail


def test_web_status_becomes_ready_on_a_real_answer() -> None:
    class Server:
        running = True

    class Session:
        server = Server()
        url = "http://127.0.0.1:9/"

        def stop(self) -> None:
            Server.running = False

    launcher = UnifiedLauncher(
        web_starter=lambda **_kwargs: Session(),
        web_probe=lambda: Availability(True, "fake"),
        web_health_probe=lambda _url: (True, "HTTP 200 from http://127.0.0.1:9/."),
    )
    status = launcher.start(SURFACE_REACT_WEB)
    assert status.ready
    assert "HTTP 200" in status.evidence


def test_a_window_status_can_be_replaced_without_mutating_the_original() -> None:
    status = SurfaceStatus(
        key="tkinter",
        title="Tkinter Desktop",
        state=STATE_RUNNING,
        detail="running",
        available=True,
        owned=True,
        pid=10,
    )
    ready = replace(status, ready=True, evidence="window")
    assert not status.ready
    assert ready.ready and ready.evidence == "window"
