"""The unified application launcher.

The project has three interfaces, and each one stays independent:

* **Tkinter** -- the original desktop program, kept with every function.
* **React Web** -- the React workspace served by the Python Desktop UI Bridge.
* **React Desktop** -- the React + Tauri shell. The shell is structural today:
  it has no approved IPC bridge, so it is reported as environment-dependent.

This module owns **lifecycle only**. It starts and stops the surfaces it created,
reports what is available on this machine, and never touches anything else:

* it never enables, provisions, or authenticates the Local API;
* it never kills a process it did not spawn;
* one surface failing or stopping never stops another.

The engine is Tk-free and dependency-free. The process spawner, the web starter,
and the availability probes are injectable, so the whole launcher is exercised
with no display, no server, and no Tauri toolchain.
"""

from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from core.desktop_native import IS_WINDOWS, NativeWindowInfo, native_window_for_process
from core.paths import bundle_root

SURFACE_TKINTER = "tkinter"
SURFACE_REACT_WEB = "react-web"
SURFACE_REACT_DESKTOP = "react-desktop"

SURFACE_KEYS: tuple[str, ...] = (SURFACE_TKINTER, SURFACE_REACT_WEB, SURFACE_REACT_DESKTOP)

STATE_STOPPED = "stopped"
STATE_STARTING = "starting"
STATE_RUNNING = "running"
STATE_EXITED = "exited"
STATE_FAILED = "failed"
STATE_UNAVAILABLE = "unavailable"

DEFAULT_STOP_TIMEOUT = 5.0
DEFAULT_POLL_INTERVAL = 0.25


class ProcessHandle(Protocol):
    """The small part of ``subprocess.Popen`` the launcher relies on."""

    pid: int

    def poll(self) -> int | None: ...

    def terminate(self) -> None: ...

    def kill(self) -> None: ...

    def wait(self, timeout: float | None = None) -> int: ...


class WebSession(Protocol):
    """The part of :class:`core.desktop_ui.UiLaunch` the launcher uses."""

    @property
    def url(self) -> str: ...

    @property
    def server(self) -> Any: ...

    def stop(self) -> None: ...


@dataclass(frozen=True)
class SurfaceSpec:
    """What one interface is, and why it is independent."""

    key: str
    title: str
    summary: str
    kind: str
    command: tuple[str, ...]
    working_dir: str = ""
    independent: bool = True


SURFACE_SPECS: dict[str, SurfaceSpec] = {
    SURFACE_TKINTER: SurfaceSpec(
        key=SURFACE_TKINTER,
        title="Tkinter Desktop",
        summary="The original desktop program, with every existing function.",
        kind="process",
        command=("python", "-m", "cli", "gui"),
    ),
    SURFACE_REACT_WEB: SurfaceSpec(
        key=SURFACE_REACT_WEB,
        title="React Web",
        summary="The React workspace served by the Python Desktop UI Bridge.",
        kind="service",
        command=("python", "-m", "cli", "ui", "open", "--no-local-api"),
    ),
    SURFACE_REACT_DESKTOP: SurfaceSpec(
        key=SURFACE_REACT_DESKTOP,
        title="React Desktop",
        summary="The React + Tauri shell; its IPC bridge is not approved yet.",
        kind="process",
        command=("npm", "run", "tauri:dev"),
        working_dir="ui",
    ),
}


@dataclass(frozen=True)
class Availability:
    """Whether a surface can start here, and the honest next step if it cannot."""

    available: bool
    detail: str

    def as_dict(self) -> dict[str, object]:
        return {"available": self.available, "detail": self.detail}


@dataclass(frozen=True)
class SurfaceStatus:
    """One surface's state at a moment in time."""

    key: str
    title: str
    state: str
    detail: str
    available: bool
    owned: bool
    pid: int | None = None
    url: str = ""
    native_window: bool = False
    window_title: str = ""
    ready: bool = False
    evidence: str = ""

    @property
    def running(self) -> bool:
        return self.state == STATE_RUNNING

    def as_dict(self) -> dict[str, object]:
        return {
            "key": self.key,
            "title": self.title,
            "state": self.state,
            "detail": self.detail,
            "available": self.available,
            "owned": self.owned,
            "pid": self.pid,
            "url": self.url,
            "native_window": self.native_window,
            "window_title": self.window_title,
            "ready": self.ready,
            "evidence": self.evidence,
        }


@dataclass(frozen=True)
class LauncherReport:
    """The result of starting or inspecting the launcher's surfaces."""

    statuses: tuple[SurfaceStatus, ...]

    def by_key(self, key: str) -> SurfaceStatus | None:
        for status in self.statuses:
            if status.key == key:
                return status
        return None

    @property
    def running(self) -> tuple[SurfaceStatus, ...]:
        return tuple(status for status in self.statuses if status.running)

    @property
    def failures(self) -> tuple[SurfaceStatus, ...]:
        return tuple(status for status in self.statuses if status.state == STATE_FAILED)

    @property
    def ready(self) -> tuple[SurfaceStatus, ...]:
        return tuple(status for status in self.statuses if status.ready)

    def as_dict(self) -> dict[str, object]:
        return {
            "surfaces": [status.as_dict() for status in self.statuses],
            "running": [status.key for status in self.running],
            "failures": [status.key for status in self.failures],
        }


def _command_exists(name: str) -> bool:
    return shutil.which(name) is not None


def _python_command() -> list[str]:
    if getattr(sys, "frozen", False):
        return [sys.executable]
    return [sys.executable, "-m", "cli", "gui"]


def _npm_command() -> list[str]:
    if sys.platform == "win32":
        npm = shutil.which("npm") or "npm"
        if npm.lower().endswith((".cmd", ".bat")):
            return ["cmd", "/c", npm]
    return ["npm"]


def _default_tkinter_window_probe(pid: int) -> NativeWindowInfo | None:
    if not IS_WINDOWS:
        return None
    return native_window_for_process(pid, title_contains="Fayd Al-Ruh")


def probe_web_ready(url: str, *, timeout: float = 1.0) -> tuple[bool, str]:
    """Probe the served workspace with a real HTTP GET (never a process guess)."""
    if not url:
        return False, "The web surface has no URL."
    parts = urllib.parse.urlsplit(url)
    base = f"{parts.scheme}://{parts.netloc}/"
    request = urllib.request.Request(base, method="GET", headers={"Accept": "text/html"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status = int(response.status)
            content_type = response.headers.get_content_type()
            body = response.read(64)
    except (OSError, urllib.error.URLError) as error:
        return False, f"The HTTP probe failed: {error}"
    if status != 200:
        return False, f"The HTTP probe answered {status}."
    if content_type != "text/html" or b"<" not in body:
        return False, "The HTTP probe did not return the built HTML workspace."
    return True, f"HTTP 200 from {base}."


def _default_spawn(command: Sequence[str], *, cwd: Path) -> ProcessHandle:
    return subprocess.Popen(
        list(command),
        cwd=str(cwd),
        stdin=subprocess.DEVNULL,
        stdout=None,
        stderr=None,
        close_fds=True,
    )


def _default_web_starter(*, open_browser: bool, port: int = 0) -> WebSession:
    from core.desktop_ui import launch_ui

    return launch_ui(
        open_browser=open_browser,
        port=port,
        start_local_api=False,
        runtime=None,
    )


def tkinter_availability() -> Availability:
    """Can the Tkinter window start in this environment?"""
    if importlib.util.find_spec("tkinter") is None:
        return Availability(False, "Tkinter is not installed in this Python.")
    if sys.platform.startswith("linux"):
        display = os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")
        if not display:
            return Availability(
                False,
                "No display is set. Start a desktop session or run under xvfb-run.",
            )
    return Availability(True, "Tkinter is importable on this machine.")


def web_availability(root: Path | None = None) -> Availability:
    """Is the built React bundle ready, or can this machine build it?"""
    try:
        from core.desktop_ui import ui_assets, ui_source_dir
    except Exception as error:  # pragma: no cover - defensive import guard
        return Availability(False, f"The Desktop UI bridge could not be imported: {error}")
    assets = ui_assets()
    if assets.ready:
        return Availability(True, f"The React bundle is ready at {assets.dist_dir}.")
    if not ui_source_dir().is_dir():
        return Availability(False, "The React source folder is missing.")
    if not _command_exists("npm"):
        return Availability(False, "npm is not installed, so the React bundle cannot be built.")
    return Availability(True, "The React source is present; the launcher can build it with npm.")


def react_desktop_availability(root: Path | None = None) -> Availability:
    """Can the React + Tauri shell start here? (The IPC bridge is still absent.)

    The answer is the *measured* readiness, not a guess: Node, npm, the UI
    dependencies, Rust, the Tauri CLI, and on Windows the C++ build tools and
    WebView2. A listening Vite server is reported by the readiness module but
    never counted as a Tauri window.
    """
    from core.react_desktop import check_readiness

    readiness = check_readiness(root or bundle_root())
    if readiness.artifact:
        return Availability(
            True,
            f"The built native app is ready at {readiness.artifact}. Its IPC bridge "
            "remains unapproved, so the workspace opens structurally.",
        )
    if readiness.ready_for_dev:
        suffix = (
            "The native window proof is available on Windows."
            if readiness.native_proof_supported
            else "Development is ready here; the native Windows window proof needs Windows."
        )
        return Availability(
            True,
            "Ready for development. Its IPC bridge remains unapproved, so the "
            f"workspace opens structurally. {suffix}",
        )
    missing = ", ".join(check.title for check in readiness.missing)
    next_step = readiness.next_steps[0] if readiness.next_steps else "Run the readiness check."
    return Availability(False, f"Not ready: {missing or 'the Tauri config is invalid'}. Next: {next_step}")


def availability_for(key: str, root: Path | None = None) -> Availability:
    if key == SURFACE_TKINTER:
        return tkinter_availability()
    if key == SURFACE_REACT_WEB:
        return web_availability(root)
    if key == SURFACE_REACT_DESKTOP:
        return react_desktop_availability(root)
    raise KeyError(f"Unknown surface: {key}")


class UnifiedLauncher:
    """Own the lifecycle of the three interfaces without owning their powers.

    ``spawn``, ``web_starter``, and the three availability probes are seams. A
    test injects a fake process and a fake web session, so no display, server,
    or Tauri toolchain is needed.
    """

    def __init__(
        self,
        root: Path | None = None,
        *,
        spawn: Callable[..., ProcessHandle] | None = None,
        web_starter: Callable[..., WebSession] | None = None,
        tkinter_probe: Callable[[], Availability] | None = None,
        web_probe: Callable[[], Availability] | None = None,
        desktop_probe: Callable[[], Availability] | None = None,
        window_probe: Callable[[int], NativeWindowInfo | None] | None = None,
        tkinter_window_probe: Callable[[int], NativeWindowInfo | None] | None = None,
        web_health_probe: Callable[[str], tuple[bool, str]] | None = None,
        open_browser: bool = False,
        stop_timeout: float = DEFAULT_STOP_TIMEOUT,
    ) -> None:
        self.root = (root or bundle_root()).resolve()
        self._spawn = spawn or _default_spawn
        self._web_starter = web_starter or _default_web_starter
        self._window_probe = window_probe or (
            native_window_for_process if IS_WINDOWS else (lambda _pid: None)
        )
        self._tkinter_window_probe = tkinter_window_probe or _default_tkinter_window_probe
        self._web_health_probe = web_health_probe or (lambda url: probe_web_ready(url))
        self._probes = {
            SURFACE_TKINTER: tkinter_probe or tkinter_availability,
            SURFACE_REACT_WEB: web_probe or (lambda: web_availability(self.root)),
            SURFACE_REACT_DESKTOP: desktop_probe or (lambda: react_desktop_availability(self.root)),
        }
        self.open_browser = open_browser
        self.stop_timeout = stop_timeout
        self._processes: dict[str, ProcessHandle] = {}
        self._exited: dict[str, int] = {}
        self._failures: dict[str, str] = {}
        self._web: WebSession | None = None

    # -- inspection -------------------------------------------------------

    def availability(self, key: str) -> Availability:
        return self._probes[key]()

    def status(self, key: str) -> SurfaceStatus:
        spec = SURFACE_SPECS[key]
        availability = self.availability(key)
        if key == SURFACE_REACT_WEB:
            return self._web_status(spec, availability)
        return self._process_status(key, spec, availability)

    def statuses(self) -> LauncherReport:
        return LauncherReport(tuple(self.status(key) for key in SURFACE_KEYS))

    def report(self) -> LauncherReport:
        return self.statuses()

    def running_keys(self) -> tuple[str, ...]:
        return tuple(key for key in SURFACE_KEYS if self.status(key).running)

    def active(self) -> bool:
        return bool(self.running_keys())

    # -- lifecycle --------------------------------------------------------

    def start(self, key: str) -> SurfaceStatus:
        """Start one surface. A failure is reported, never raised."""
        if key not in SURFACE_SPECS:
            raise KeyError(f"Unknown surface: {key}")
        current = self.status(key)
        if current.running:
            return current
        if not current.available:
            return current
        if key == SURFACE_REACT_WEB:
            return self._start_web()
        return self._start_process(key)

    def start_all(self, keys: Iterable[str] | None = None) -> LauncherReport:
        """Start every requested surface independently.

        One surface failing does not stop another: each ``start`` returns its own
        status, and the report names the failures.
        """
        for key in keys or SURFACE_KEYS:
            self.start(key)
        return self.statuses()

    def wait_for_ready(
        self,
        keys: Iterable[str] | None = None,
        *,
        timeout: float = 60.0,
        poll_interval: float = DEFAULT_POLL_INTERVAL,
    ) -> LauncherReport:
        """Wait until every requested surface has *evidence* of readiness.

        ``running`` alone is not enough: Tkinter and React Desktop need a real
        window, and React Web needs a real HTTP answer. A failed or unavailable
        surface stops the wait, so a caller can report the others' state.
        """
        selected = tuple(keys or SURFACE_KEYS)
        deadline = time.monotonic() + max(timeout, 0.0)
        while True:
            report = self.statuses()
            chosen = [status for status in report.statuses if status.key in selected]
            if chosen and all(status.ready for status in chosen):
                return report
            if any(status.state in {STATE_FAILED, STATE_EXITED, STATE_UNAVAILABLE} for status in chosen):
                return report
            if time.monotonic() >= deadline:
                return report
            time.sleep(poll_interval)

    def ready_keys(self) -> tuple[str, ...]:
        return tuple(key for key in SURFACE_KEYS if self.status(key).ready)

    def stop(self, key: str) -> bool:
        """Stop a surface **only if this launcher owns it**."""
        if key == SURFACE_REACT_WEB:
            return self._stop_web()
        return self._stop_process(key)

    def stop_all(self) -> tuple[str, ...]:
        stopped: list[str] = []
        for key in reversed(SURFACE_KEYS):
            if self.stop(key):
                stopped.append(key)
        return tuple(stopped)

    def shutdown(self) -> None:
        """Release every owned surface. Safe to call more than once."""
        self.stop_all()

    def wait(
        self,
        *,
        poll_interval: float = DEFAULT_POLL_INTERVAL,
        should_stop: Callable[[], bool] | None = None,
        on_tick: Callable[[LauncherReport], None] | None = None,
    ) -> None:
        """Block while any owned surface is running, polling its real state."""
        while True:
            if should_stop is not None and should_stop():
                return
            report = self.statuses()
            if on_tick is not None:
                on_tick(report)
            if not any(status.running for status in report.statuses):
                return
            time.sleep(poll_interval)

    # -- process surfaces -------------------------------------------------

    def _process_status(
        self, key: str, spec: SurfaceSpec, availability: Availability
    ) -> SurfaceStatus:
        handle = self._processes.get(key)
        if handle is not None:
            code = handle.poll()
            if code is None:
                window = None
                if key == SURFACE_TKINTER:
                    window = self._tkinter_window_probe(handle.pid)
                elif key == SURFACE_REACT_DESKTOP:
                    window = self._window_probe(handle.pid)
                if window is not None:
                    return SurfaceStatus(
                        key=key,
                        title=spec.title,
                        state=STATE_RUNNING,
                        detail=(
                            f"Started by this launcher (pid {handle.pid}); "
                            f"the native window '{window.title}' is open."
                        ),
                        available=True,
                        owned=True,
                        pid=handle.pid,
                        native_window=True,
                        window_title=window.title,
                        ready=True,
                        evidence=f"native window '{window.title}' (hwnd {window.hwnd})",
                    )
                if key in {SURFACE_TKINTER, SURFACE_REACT_DESKTOP}:
                    label = "Tkinter" if key == SURFACE_TKINTER else "native"
                    return SurfaceStatus(
                        key=key,
                        title=spec.title,
                        state=STATE_RUNNING,
                        detail=(
                            f"Started by this launcher (pid {handle.pid}); the process is "
                            f"running but no {label} window is open yet."
                        ),
                        available=True,
                        owned=True,
                        pid=handle.pid,
                        evidence="process running; no window evidence yet",
                    )
                return SurfaceStatus(
                    key=key,
                    title=spec.title,
                    state=STATE_RUNNING,
                    detail=f"Started by this launcher (pid {handle.pid}).",
                    available=True,
                    owned=True,
                    pid=handle.pid,
                )
            self._processes.pop(key, None)
            self._exited[key] = int(code)
        if key in self._exited:
            return SurfaceStatus(
                key=key,
                title=spec.title,
                state=STATE_EXITED,
                detail=f"The process exited with code {self._exited[key]}.",
                available=availability.available,
                owned=False,
            )
        if key in self._failures:
            return SurfaceStatus(
                key=key,
                title=spec.title,
                state=STATE_FAILED,
                detail=self._failures[key],
                available=availability.available,
                owned=False,
            )
        if not availability.available:
            return SurfaceStatus(
                key=key,
                title=spec.title,
                state=STATE_UNAVAILABLE,
                detail=availability.detail,
                available=False,
                owned=False,
            )
        return SurfaceStatus(
            key=key,
            title=spec.title,
            state=STATE_STOPPED,
            detail=availability.detail,
            available=True,
            owned=False,
        )

    def _start_process(self, key: str) -> SurfaceStatus:
        spec = SURFACE_SPECS[key]
        command = self._command_for(key)
        cwd = self._working_dir_for(key)
        self._failures.pop(key, None)
        try:
            handle = self._spawn(command, cwd=cwd)
        except OSError as error:
            detail = f"Could not start it: {error}"
            self._failures[key] = detail
            return SurfaceStatus(
                key=key,
                title=spec.title,
                state=STATE_FAILED,
                detail=detail,
                available=True,
                owned=False,
            )
        self._processes[key] = handle
        self._exited.pop(key, None)
        return self._process_status(key, spec, Availability(True, "started"))

    def _desktop_app(self) -> Path | None:
        from core.react_desktop import built_app_path

        return built_app_path(self.root)

    def _command_for(self, key: str) -> list[str]:
        if key == SURFACE_TKINTER:
            return _python_command()
        if key == SURFACE_REACT_DESKTOP:
            app = self._desktop_app()
            if app is not None:
                return [str(app)]
            return [*_npm_command(), "run", "tauri:dev"]
        return list(SURFACE_SPECS[key].command)

    def _working_dir_for(self, key: str) -> Path:
        spec = SURFACE_SPECS[key]
        if key == SURFACE_REACT_DESKTOP:
            app = self._desktop_app()
            if app is not None:
                return app.parent
        return self.root / spec.working_dir if spec.working_dir else self.root

    def _stop_process(self, key: str) -> bool:
        handle = self._processes.pop(key, None)
        if handle is None:
            return False
        if handle.poll() is not None:
            self._exited[key] = int(handle.poll() or 0)
            return True
        try:
            handle.terminate()
            handle.wait(timeout=self.stop_timeout)
        except subprocess.TimeoutExpired:
            handle.kill()
            handle.wait(timeout=self.stop_timeout)
        except OSError:
            return False
        code = handle.poll()
        if code is not None:
            self._exited[key] = int(code)
        return True

    # -- web surface ------------------------------------------------------

    def _web_status(self, spec: SurfaceSpec, availability: Availability) -> SurfaceStatus:
        session = self._web
        if session is not None:
            if self._web_running(session):
                url = getattr(session, "url", "")
                ready, evidence = self._web_health_probe(url)
                if ready:
                    return SurfaceStatus(
                        key=spec.key,
                        title=spec.title,
                        state=STATE_RUNNING,
                        detail=(
                            "Served by this launcher; the Local API was not started. "
                            f"{evidence}"
                        ),
                        available=True,
                        owned=True,
                        url=url,
                        ready=True,
                        evidence=evidence,
                    )
                return SurfaceStatus(
                    key=spec.key,
                    title=spec.title,
                    state=STATE_RUNNING,
                    detail=f"The server is running but is not answering yet. {evidence}",
                    available=True,
                    owned=True,
                    url=url,
                    evidence=evidence,
                )
            self._web = None
        if spec.key in self._failures:
            return SurfaceStatus(
                key=spec.key,
                title=spec.title,
                state=STATE_FAILED,
                detail=self._failures[spec.key],
                available=availability.available,
                owned=False,
            )
        if not availability.available:
            return SurfaceStatus(
                key=spec.key,
                title=spec.title,
                state=STATE_UNAVAILABLE,
                detail=availability.detail,
                available=False,
                owned=False,
            )
        return SurfaceStatus(
            key=spec.key,
            title=spec.title,
            state=STATE_STOPPED,
            detail=availability.detail,
            available=True,
            owned=False,
        )

    def _start_web(self) -> SurfaceStatus:
        spec = SURFACE_SPECS[SURFACE_REACT_WEB]
        self._failures.pop(spec.key, None)
        try:
            session = self._web_starter(open_browser=self.open_browser, port=0)
        except Exception as error:  # the launcher reports, it never crashes a sibling
            detail = f"Could not start it: {error}"
            self._failures[spec.key] = detail
            return SurfaceStatus(
                key=spec.key,
                title=spec.title,
                state=STATE_FAILED,
                detail=detail,
                available=True,
                owned=False,
            )
        self._web = session
        return self._web_status(spec, Availability(True, "started"))

    def _stop_web(self) -> bool:
        session = self._web
        if session is None:
            return False
        self._web = None
        try:
            session.stop()
        except Exception:
            return False
        return True

    @staticmethod
    def _web_running(session: WebSession) -> bool:
        server = getattr(session, "server", None)
        return bool(getattr(server, "running", False))


def launcher_status(root: Path | None = None) -> dict[str, object]:
    """A JSON-ready environment report (starts nothing)."""
    launcher = UnifiedLauncher(root)
    report = launcher.statuses()
    return {
        "mode": "unified-launcher",
        "surfaces": [status.as_dict() for status in report.statuses],
        "running": [status.key for status in report.running],
        "local_api": {
            "owned_by_launcher": False,
            "auto_started": False,
            "note": (
                "The launcher never enables, provisions, or authenticates the "
                "Local API; its own window and confirmations remain the only path."
            ),
        },
    }
