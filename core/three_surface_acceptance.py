"""The three-surface concurrent runtime acceptance.

The Unified Launcher owns three independent interfaces. This module proves the
claim on a real machine: it starts all three, waits for **evidence** of readiness
(a real Tkinter window, a real HTTP answer, a real Tauri HWND), stops and restarts
each one while the others keep running, stops everything it owns, and checks that
no process it started is left behind.

It is deliberately read-only with respect to the product: it drives the launcher
the user already runs, never enables the Local API, never adds a Tauri command,
and never touches the database or user data.
"""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import sys
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from core.application_launcher import (
    SURFACE_KEYS,
    LauncherReport,
    SurfaceStatus,
    UnifiedLauncher,
    probe_web_ready,
)
from core.desktop_native import IS_WINDOWS

STATE_OK = "ok"
STATE_FAILED = "failed"
STATE_BLOCKED = "blocked"


class LauncherLike(Protocol):
    """The launcher surface this acceptance drives."""

    def statuses(self) -> LauncherReport: ...

    def start_all(self, keys: Iterable[str] | None = None) -> LauncherReport: ...

    def start(self, key: str) -> SurfaceStatus: ...

    def stop(self, key: str) -> bool: ...

    def stop_all(self) -> tuple[str, ...]: ...

    def shutdown(self) -> None: ...

    def wait_for_ready(
        self,
        keys: Iterable[str] | None = None,
        *,
        timeout: float = 60.0,
        poll_interval: float = 0.25,
    ) -> LauncherReport: ...


def process_alive(pid: int) -> bool:
    """Whether ``pid`` is still running, without using a name-based kill."""
    if pid <= 0:
        return False
    if os.name == "nt":
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
        handle = kernel32.OpenProcess(0x1000, False, pid)
        if not handle:
            return False
        try:
            code = ctypes.c_ulong()
            if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
                return False
            return code.value == 259  # STILL_ACTIVE
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


@dataclass(frozen=True)
class SurfaceSnapshot:
    key: str
    title: str
    state: str
    ready: bool
    running: bool
    owned: bool
    pid: int | None
    url: str
    native_window: bool
    window_title: str
    evidence: str
    detail: str

    @classmethod
    def from_status(cls, status: SurfaceStatus) -> SurfaceSnapshot:
        return cls(
            key=status.key,
            title=status.title,
            state=status.state,
            ready=status.ready,
            running=status.running,
            owned=status.owned,
            pid=status.pid,
            url=status.url,
            native_window=status.native_window,
            window_title=status.window_title,
            evidence=status.evidence,
            detail=status.detail,
        )

    def as_dict(self) -> dict[str, object]:
        return {
            "key": self.key,
            "title": self.title,
            "state": self.state,
            "ready": self.ready,
            "running": self.running,
            "owned": self.owned,
            "pid": self.pid,
            "url": self.url,
            "native_window": self.native_window,
            "window_title": self.window_title,
            "evidence": self.evidence,
            "detail": self.detail,
        }


@dataclass(frozen=True)
class StepResult:
    name: str
    ok: bool
    detail: str
    statuses: tuple[SurfaceSnapshot, ...] = ()
    extra: dict[str, object] | None = None
    blocked: bool = False

    @property
    def status(self) -> str:
        if self.blocked:
            return STATE_BLOCKED
        return STATE_OK if self.ok else STATE_FAILED

    def as_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "status": self.status,
            "ok": self.ok,
            "blocked": self.blocked,
            "detail": self.detail,
            "surfaces": [status.as_dict() for status in self.statuses],
            "extra": self.extra or {},
        }


@dataclass(frozen=True)
class AcceptanceReport:
    steps: tuple[StepResult, ...]
    platform: str
    started_at: str
    finished_at: str

    @property
    def ok(self) -> bool:
        return bool(self.steps) and all(step.ok for step in self.steps)

    @property
    def blocked(self) -> bool:
        return any(step.blocked for step in self.steps)

    def as_dict(self) -> dict[str, object]:
        return {
            "ok": self.ok,
            "blocked": self.blocked,
            "platform": self.platform,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "steps": [step.as_dict() for step in self.steps],
        }

    def describe(self) -> str:
        lines = [f"Three-surface acceptance on {self.platform}"]
        for step in self.steps:
            lines.append(f"  [{step.status:<7}] {step.name}: {step.detail}")
            for status in step.statuses:
                window = f" window={status.window_title!r}" if status.window_title else ""
                pid = f" pid={status.pid}" if status.pid else ""
                lines.append(
                    f"      {status.key:<14} {status.state:<9} ready={status.ready}"
                    f"{pid}{window} {status.evidence}"
                )
        lines.append(f"  overall: {'PASS' if self.ok else 'BLOCKED' if self.blocked else 'FAIL'}")
        return "\n".join(lines)


class ThreeSurfaceAcceptance:
    """Run the concurrent runtime acceptance over the real Unified Launcher."""

    def __init__(
        self,
        launcher: LauncherLike | None = None,
        *,
        require_windows: bool = True,
        timeout: float = 90.0,
        poll_interval: float = 0.5,
    ) -> None:
        self.launcher = launcher or UnifiedLauncher()
        self.require_windows = require_windows
        self.timeout = timeout
        self.poll_interval = poll_interval
        self._steps: list[StepResult] = []

    def _statuses(self) -> tuple[SurfaceSnapshot, ...]:
        report: LauncherReport = self.launcher.statuses()
        return tuple(SurfaceSnapshot.from_status(status) for status in report.statuses)

    def _wait(self) -> tuple[SurfaceSnapshot, ...]:
        waiter = getattr(self.launcher, "wait_for_ready", None)
        if callable(waiter):
            waiter(timeout=self.timeout, poll_interval=self.poll_interval)
        return self._statuses()

    def _record(
        self,
        name: str,
        ok: bool,
        detail: str,
        *,
        statuses: tuple[SurfaceSnapshot, ...] = (),
        extra: dict[str, object] | None = None,
        blocked: bool = False,
    ) -> None:
        self._steps.append(StepResult(name, ok, detail, statuses, extra, blocked))

    @staticmethod
    def _ready(statuses: tuple[SurfaceSnapshot, ...], keys: tuple[str, ...]) -> bool:
        chosen = [status for status in statuses if status.key in keys]
        return bool(chosen) and all(status.ready for status in chosen)

    def _pids(self, statuses: tuple[SurfaceSnapshot, ...]) -> dict[str, int | None]:
        return {status.key: status.pid for status in statuses}

    def _no_orphans(
        self,
        statuses: tuple[SurfaceSnapshot, ...],
        pids: dict[str, int | None] | None = None,
    ) -> tuple[bool, str]:
        recorded = pids if pids is not None else self._pids(statuses)
        alive = [
            f"{key}={pid}"
            for key, pid in recorded.items()
            if pid is not None and process_alive(pid)
        ]
        if alive:
            return False, "processes still alive: " + ", ".join(alive)
        web = next((status for status in statuses if status.key == "react-web"), None)
        if web is not None and web.url and probe_web_ready(web.url, timeout=0.5)[0]:
            return False, f"the web surface still answers at {web.url}"
        return True, "no process this launcher started is still alive"

    def run(self) -> AcceptanceReport:
        started = datetime.now(UTC).isoformat()
        self._steps = []
        if self.require_windows and not IS_WINDOWS:
            self._record(
                "platform",
                False,
                "The real three-surface acceptance requires Windows; this host is not Windows.",
                blocked=True,
            )
            return AcceptanceReport(
                tuple(self._steps), sys.platform, started, datetime.now(UTC).isoformat()
            )
        try:
            self._run_steps()
        finally:
            self.launcher.shutdown()
        return AcceptanceReport(
            tuple(self._steps), sys.platform, started, datetime.now(UTC).isoformat()
        )

    def _run_steps(self) -> None:
        # 1. Start all, and require evidence -- not merely a process.
        self.launcher.start_all()
        statuses = self._wait()
        self._record(
            "start-all",
            self._ready(statuses, SURFACE_KEYS),
            "Start all: every surface must expose a real window or HTTP answer.",
            statuses=statuses,
            extra={"pids": self._pids(statuses)},
        )
        first_pids = self._pids(statuses)

        # 2. Start all again: idempotent, no duplicate process.
        self.launcher.start_all()
        statuses = self._wait()
        second_pids = self._pids(statuses)
        self._record(
            "start-all-twice",
            self._ready(statuses, SURFACE_KEYS) and first_pids == second_pids,
            "A second Start all must reuse the running surfaces, not duplicate them.",
            statuses=statuses,
            extra={"pids": second_pids, "same_pids": first_pids == second_pids},
        )

        # 3. Stop and restart each surface independently.
        for key in SURFACE_KEYS:
            current = {status.key: status for status in statuses}
            if not current[key].running:
                self._record(f"independent-{key}", False, f"{key} was not running before the stop.")
                continue
            stopped = self.launcher.stop(key)
            after_stop = self._statuses()
            by_key = {status.key: status for status in after_stop}
            others = tuple(other for other in SURFACE_KEYS if other != key)
            others_ok = all(by_key[other].ready for other in others)
            self._record(
                f"independent-stop-{key}",
                stopped and not by_key[key].running and others_ok,
                f"Stopping {key} must leave {', '.join(others)} ready.",
                statuses=after_stop,
                extra={"stopped": stopped},
            )

            started = self.launcher.start(key)
            after_start = self._wait()
            by_start = {status.key: status for status in after_start}
            self._record(
                f"independent-restart-{key}",
                started.running and by_start[key].ready and others_ok,
                f"Restarting {key} must restore it without disturbing {', '.join(others)}.",
                statuses=after_start,
            )
            statuses = after_start

        # 4. Stop all, then Stop all again.
        before_stop_all = self._statuses()
        stop_all_pids = self._pids(before_stop_all)
        stopped_keys = self.launcher.stop_all()
        after_stop_all = self._statuses()
        clean, clean_detail = self._no_orphans(after_stop_all, stop_all_pids)
        self._record(
            "stop-all",
            clean and all(not status.running for status in after_stop_all),
            f"Stop all must stop only owned surfaces and leave no orphan. {clean_detail}",
            statuses=after_stop_all,
            extra={"stopped": list(stopped_keys)},
        )
        second_stop = self.launcher.stop_all()
        self._record(
            "stop-all-twice",
            second_stop == (),
            "A second Stop all must be a safe no-op.",
            statuses=self._statuses(),
            extra={"stopped": list(second_stop)},
        )

        # 5. Repeat the whole start/stop cycle.
        for cycle in (1, 2):
            self.launcher.start_all()
            cycle_statuses = self._wait()
            cycle_pids = self._pids(cycle_statuses)
            ready = self._ready(cycle_statuses, SURFACE_KEYS)
            self.launcher.stop_all()
            after = self._statuses()
            clean, clean_detail = self._no_orphans(after, cycle_pids)
            self._record(
                f"repeated-cycle-{cycle}",
                ready and clean and all(not status.running for status in after),
                f"Start/stop cycle {cycle} must be repeatable. {clean_detail}",
                statuses=after,
            )

        # 6. Closing the launcher while the surfaces are running must release them.
        self.launcher.start_all()
        before_close = self._wait()
        close_pids = self._pids(before_close)
        self.launcher.shutdown()
        after_close = self._statuses()
        clean, clean_detail = self._no_orphans(after_close, close_pids)
        self._record(
            "launcher-close",
            self._ready(before_close, SURFACE_KEYS)
            and clean
            and all(not status.running for status in after_close),
            f"Closing the launcher must release every surface it owns. {clean_detail}",
            statuses=after_close,
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=float, default=90.0)
    parser.add_argument("--json", action="store_true")
    parser.add_argument(
        "--allow-non-windows",
        action="store_true",
        help="run the harness on this host (tests only; the real acceptance needs Windows)",
    )
    parser.add_argument("--root", type=Path, default=None)
    args = parser.parse_args(argv)
    launcher = UnifiedLauncher(args.root)
    report = ThreeSurfaceAcceptance(
        launcher, require_windows=not args.allow_non_windows, timeout=args.timeout
    ).run()
    if args.json:
        print(json.dumps(report.as_dict(), indent=2, sort_keys=True))
    else:
        print(report.describe())
    if report.ok:
        return 0
    return 3 if report.blocked else 4


if __name__ == "__main__":
    raise SystemExit(main())
