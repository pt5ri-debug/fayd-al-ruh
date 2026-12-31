"""React Desktop runtime readiness and native proof.

The Tauri shell is a real native program, so its readiness has two separate
halves that must never be conflated:

* **the build/runtime prerequisites** -- Node.js, npm, the Rust toolchain, the
  Tauri CLI, and on Windows the Microsoft C++ Build Tools and the WebView2
  Runtime;
* **the native window** -- a Vite dev server listening on port 1420 is *not* a
  Tauri window. Only :mod:`core.desktop_native` can prove the window opened.

:func:`check_readiness` inspects this machine and returns every check with the
real next step. It installs nothing, downloads nothing, and never starts the
Local API. :func:`read_tauri_config` verifies the config still uses the
``beforeDevCommand``/``devUrl`` pair the shell expects.
"""

from __future__ import annotations

import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from core.desktop_native import IS_WINDOWS, NativeWindowProof, launch_and_prove
from core.paths import bundle_root

DEV_PORT = 1420
DEV_URL = "http://localhost:1420"
TAURI_CONFIG_RELATIVE = Path("ui") / "src-tauri" / "tauri.conf.json"
UI_DIR_RELATIVE = Path("ui")

WEBVIEW2_GUID = "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
WEBVIEW2_URL = "https://developer.microsoft.com/microsoft-edge/webview2/"
BUILD_TOOLS_URL = "https://visualstudio.microsoft.com/visual-cpp-build-tools/"
RUSTUP_URL = "https://rustup.rs/"
NODE_URL = "https://nodejs.org/"

_CACHE: dict[str, Readiness] = {}


@dataclass(frozen=True)
class Check:
    """One prerequisite, with the honest next step when it is absent."""

    key: str
    title: str
    available: bool
    detail: str
    next_step: str = ""
    required: bool = True

    def as_dict(self) -> dict[str, object]:
        return {
            "key": self.key,
            "title": self.title,
            "available": self.available,
            "detail": self.detail,
            "next_step": self.next_step,
            "required": self.required,
        }


@dataclass(frozen=True)
class TauriConfig:
    """The parts of ``tauri.conf.json`` the launcher depends on."""

    path: str
    ok: bool
    detail: str
    dev_url: str = ""
    before_dev: str = ""
    before_build: str = ""
    frontend_dist: str = ""
    window_title: str = ""

    def as_dict(self) -> dict[str, object]:
        return {
            "path": self.path,
            "ok": self.ok,
            "detail": self.detail,
            "dev_url": self.dev_url,
            "before_dev": self.before_dev,
            "before_build": self.before_build,
            "frontend_dist": self.frontend_dist,
            "window_title": self.window_title,
        }


@dataclass(frozen=True)
class Readiness:
    """Every React Desktop prerequisite measured on this machine."""

    root: str
    platform: str
    checks: tuple[Check, ...]
    config: TauriConfig
    dev_url_reachable: bool
    artifact: str

    @property
    def ready_for_dev(self) -> bool:
        return self.config.ok and all(check.available for check in self.checks if check.required)

    @property
    def ready_for_build(self) -> bool:
        return self.ready_for_dev

    @property
    def missing(self) -> tuple[Check, ...]:
        return tuple(check for check in self.checks if check.required and not check.available)

    @property
    def next_steps(self) -> tuple[str, ...]:
        steps: list[str] = []
        for check in self.missing:
            if check.next_step and check.next_step not in steps:
                steps.append(check.next_step)
        if not self.config.ok and self.config.detail and self.config.detail not in steps:
            steps.append(self.config.detail)
        return tuple(steps)

    @property
    def native_proof_supported(self) -> bool:
        return IS_WINDOWS

    def as_dict(self) -> dict[str, object]:
        return {
            "root": self.root,
            "platform": self.platform,
            "checks": [check.as_dict() for check in self.checks],
            "config": self.config.as_dict(),
            "dev_url_reachable": self.dev_url_reachable,
            "artifact": self.artifact,
            "ready_for_dev": self.ready_for_dev,
            "ready_for_build": self.ready_for_build,
            "native_proof_supported": self.native_proof_supported,
            "missing": [check.key for check in self.missing],
            "next_steps": list(self.next_steps),
        }

    def describe(self) -> str:
        lines = [f"React Desktop runtime — {self.platform}"]
        for check in self.checks:
            mark = "ok" if check.available else ("missing" if check.required else "not applicable")
            lines.append(f"  [{mark:<14}] {check.title}: {check.detail}")
            if not check.available and check.next_step:
                lines.append(f"  {'':<16} next: {check.next_step}")
        lines.append(f"  [{'ok' if self.config.ok else 'invalid':<14}] Tauri config: {self.config.detail}")
        lines.append(
            f"  [{'listening' if self.dev_url_reachable else 'not listening':<14}] "
            f"Vite on {DEV_URL} (this is not the Tauri window)"
        )
        lines.append(f"  [{'built' if self.artifact else 'not built':<14}] app: {self.artifact or 'not built'}")
        lines.append(f"  ready for development: {'yes' if self.ready_for_dev else 'no'}")
        if self.next_steps:
            lines.append("  next steps:")
            lines.extend(f"    - {step}" for step in self.next_steps)
        return "\n".join(lines)


def _which(name: str) -> str | None:
    return shutil.which(name)


def _check_tool(key: str, title: str, names: tuple[str, ...], next_step: str) -> Check:
    found = next((path for name in names if (path := _which(name))), None)
    if found:
        return Check(key, title, True, found)
    return Check(key, title, False, f"not found ({', '.join(names)})", next_step)


def _node_modules(root: Path) -> Check:
    path = root / UI_DIR_RELATIVE / "node_modules"
    if path.is_dir():
        return Check("node_modules", "UI dependencies", True, str(path))
    return Check(
        "node_modules",
        "UI dependencies",
        False,
        "ui/node_modules is absent",
        "Run `npm ci` in the ui folder.",
    )


def _tauri_cli(root: Path) -> Check:
    ui = root / UI_DIR_RELATIVE
    candidates = (
        ui / "node_modules" / ".bin" / "tauri.cmd",
        ui / "node_modules" / ".bin" / "tauri",
        ui / "node_modules" / ".bin" / "tauri.exe",
    )
    for candidate in candidates:
        if candidate.is_file():
            return Check("tauri_cli", "Tauri CLI", True, str(candidate))
    fallback = _which("cargo-tauri")
    if fallback:
        return Check("tauri_cli", "Tauri CLI", True, fallback)
    return Check(
        "tauri_cli",
        "Tauri CLI",
        False,
        "not found in ui/node_modules/.bin",
        "Run `npm ci` in the ui folder (the Tauri CLI is a dev dependency).",
    )


def _msvc() -> Check:
    if not IS_WINDOWS:
        return Check(
            "msvc",
            "Microsoft C++ Build Tools",
            True,
            "not required on this platform",
            required=False,
        )
    vswhere = (
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
        / "Microsoft Visual Studio"
        / "Installer"
        / "vswhere.exe"
    )
    if vswhere.is_file():
        attempts = (
            (
                [
                    str(vswhere),
                    "-latest",
                    "-products",
                    "*",
                    "-requires",
                    "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
                    "-property",
                    "installationPath",
                ],
                True,
            ),
            ([str(vswhere), "-latest", "-products", "*", "-property", "installationPath"], False),
        )
        for command, requires_cpp in attempts:
            try:
                result = subprocess.run(
                    command,
                    capture_output=True,
                    text=True,
                    timeout=15,
                    check=False,
                )
            except (OSError, subprocess.SubprocessError):
                continue
            installation = result.stdout.strip()
            if not installation:
                continue
            if requires_cpp or (Path(installation) / "VC" / "Tools" / "MSVC").is_dir():
                return Check("msvc", "Microsoft C++ Build Tools", True, installation)
    for name in ("cl.exe", "link.exe"):
        found = _which(name)
        if found:
            return Check("msvc", "Microsoft C++ Build Tools", True, found)
    return Check(
        "msvc",
        "Microsoft C++ Build Tools",
        False,
        "vswhere found no C++ toolset, and cl.exe/link.exe are not on PATH",
        f"Install Visual Studio Build Tools with 'Desktop development with C++': {BUILD_TOOLS_URL}",
    )


def _webview2() -> Check:
    if not IS_WINDOWS:
        return Check(
            "webview2",
            "WebView2 Runtime",
            True,
            "not required on this platform",
            required=False,
        )
    version = _webview2_version()
    if version:
        return Check("webview2", "WebView2 Runtime", True, version)
    return Check(
        "webview2",
        "WebView2 Runtime",
        False,
        "the Evergreen WebView2 runtime is not registered",
        f"Install the WebView2 Runtime from Microsoft: {WEBVIEW2_URL}",
    )


def _webview2_version() -> str:
    try:
        import winreg
    except ImportError:
        return ""
    registry: Any = winreg
    keys = (
        (registry.HKEY_LOCAL_MACHINE, rf"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{WEBVIEW2_GUID}"),
        (registry.HKEY_LOCAL_MACHINE, rf"SOFTWARE\Microsoft\EdgeUpdate\Clients\{WEBVIEW2_GUID}"),
        (registry.HKEY_CURRENT_USER, rf"SOFTWARE\Microsoft\EdgeUpdate\Clients\{WEBVIEW2_GUID}"),
    )
    for hive, path in keys:
        try:
            with registry.OpenKey(hive, path) as key:
                value, _ = registry.QueryValueEx(key, "pv")
        except OSError:
            continue
        if value:
            return str(value)
    for base in (
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")),
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")),
    ):
        application = base / "Microsoft" / "EdgeWebView" / "Application"
        if application.is_dir():
            versions = sorted((entry.name for entry in application.iterdir() if entry.is_dir()), reverse=True)
            if versions:
                return versions[0]
    return ""


def read_tauri_config(root: Path | None = None) -> TauriConfig:
    """Read and validate the Tauri build wiring."""
    base = (root or bundle_root()).resolve()
    path = base / TAURI_CONFIG_RELATIVE
    if not path.is_file():
        return TauriConfig(str(path), False, "ui/src-tauri/tauri.conf.json is absent")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return TauriConfig(str(path), False, f"the config could not be read: {error}")
    build = data.get("build") if isinstance(data, dict) else None
    app = data.get("app") if isinstance(data, dict) else None
    if not isinstance(build, dict) or not isinstance(app, dict):
        return TauriConfig(str(path), False, "the config has no build/app object")
    windows = app.get("windows")
    window_title = ""
    if isinstance(windows, list) and windows and isinstance(windows[0], dict):
        window_title = str(windows[0].get("title", ""))
    dev_url = str(build.get("devUrl", ""))
    before_dev = str(build.get("beforeDevCommand", ""))
    before_build = str(build.get("beforeBuildCommand", ""))
    frontend_dist = str(build.get("frontendDist", ""))
    problems: list[str] = []
    if dev_url != DEV_URL:
        problems.append(f"devUrl is {dev_url!r}, expected {DEV_URL!r}")
    if before_dev != "npm run dev":
        problems.append(f"beforeDevCommand is {before_dev!r}, expected 'npm run dev'")
    if not before_build:
        problems.append("beforeBuildCommand is empty")
    if not frontend_dist:
        problems.append("frontendDist is empty")
    if not window_title:
        problems.append("the main window has no title")
    detail = "build wiring is valid" if not problems else "; ".join(problems)
    return TauriConfig(
        path=str(path),
        ok=not problems,
        detail=detail,
        dev_url=dev_url,
        before_dev=before_dev,
        before_build=before_build,
        frontend_dist=frontend_dist,
        window_title=window_title,
    )


def port_open(host: str = "127.0.0.1", port: int = DEV_PORT, timeout: float = 0.2) -> bool:
    """True when something is listening on the Vite dev port (loopback only)."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def built_app_path(root: Path | None = None) -> Path | None:
    """The first built desktop executable, release before debug."""
    base = (root or bundle_root()).resolve()
    target = base / "ui" / "src-tauri" / "target"
    names = (
        ("fayd-ui.exe", "Fayd Al-Ruh.exe", "fayd-ui")
        if IS_WINDOWS
        else ("fayd-ui", "Fayd Al-Ruh")
    )
    for profile in ("release", "debug"):
        for name in names:
            candidate = target / profile / name
            if candidate.is_file():
                return candidate
    return None


def check_readiness(root: Path | None = None, *, refresh: bool = False) -> Readiness:
    """Measure the React Desktop prerequisites on this machine."""
    base = (root or bundle_root()).resolve()
    key = str(base)
    if not refresh and key in _CACHE:
        return _CACHE[key]
    config = read_tauri_config(base)
    artifact = built_app_path(base)
    checks = (
        Check("platform", "Operating system", True, f"{platform.system()} {platform.release()}"),
        _check_tool("node", "Node.js", ("node",), f"Install Node.js 22: {NODE_URL}"),
        _check_tool("npm", "npm", ("npm",), f"Install Node.js 22 (it includes npm): {NODE_URL}"),
        _node_modules(base),
        _check_tool("cargo", "Rust cargo", ("cargo",), f"Install the Rust toolchain: {RUSTUP_URL}"),
        _check_tool("rustc", "Rust compiler", ("rustc",), f"Install the Rust toolchain: {RUSTUP_URL}"),
        _tauri_cli(base),
        _msvc(),
        _webview2(),
    )
    readiness = Readiness(
        root=str(base),
        platform=f"{platform.system()} {platform.release()}",
        checks=checks,
        config=config,
        dev_url_reachable=port_open(),
        artifact=str(artifact) if artifact is not None else "",
    )
    _CACHE[key] = readiness
    return readiness


def clear_readiness_cache() -> None:
    """Forget cached probes (after installing a prerequisite)."""
    _CACHE.clear()


def native_proof(executable: Path | None = None, *, timeout: float = 90.0) -> NativeWindowProof:
    """Open a built app and prove its native window (Windows only)."""
    app = executable or built_app_path()
    if app is None:
        return NativeWindowProof(False, False, None, None, "No built desktop executable was found.")
    return launch_and_prove(app, timeout=timeout)


@dataclass(frozen=True)
class LauncherNativeProof:
    """The measured result of the Unified Launcher managing React Desktop."""

    started: bool
    native_window: bool
    window_title: str
    stopped: bool
    detail: str

    @property
    def ok(self) -> bool:
        return self.started and self.native_window and self.stopped

    def as_dict(self) -> dict[str, object]:
        return {
            "ok": self.ok,
            "started": self.started,
            "native_window": self.native_window,
            "window_title": self.window_title,
            "stopped": self.stopped,
            "detail": self.detail,
        }

    def describe(self) -> str:
        return (
            f"Unified Launcher: started={self.started}, native_window={self.native_window}"
            f"{f' ({self.window_title})' if self.window_title else ''}, stopped={self.stopped}. "
            f"{self.detail}"
        )


def prove_launcher_manages_native(
    root: Path | None = None,
    *,
    timeout: float = 90.0,
    launcher_factory: Any = None,
) -> LauncherNativeProof:
    """Start React Desktop through the Unified Launcher, prove its window, stop it.

    This is the integration half of the native proof: the launcher must start the
    built app (or the Tauri dev process), see the real HWND through its own
    ``window_probe``, and stop only the process it started.
    """
    if not IS_WINDOWS:
        return LauncherNativeProof(
            False,
            False,
            "",
            False,
            "The Unified Launcher native-window proof is only available on Windows.",
        )
    from core.application_launcher import SURFACE_REACT_DESKTOP, UnifiedLauncher

    factory = launcher_factory or UnifiedLauncher
    launcher = factory(root=root) if root is not None else factory()
    started = False
    native = False
    title = ""
    stopped = False
    detail = ""
    try:
        report = launcher.start(SURFACE_REACT_DESKTOP)
        started = report.running
        if not started:
            detail = report.detail
        else:
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                status = launcher.status(SURFACE_REACT_DESKTOP)
                if status.native_window:
                    native = True
                    title = status.window_title
                    detail = status.detail
                    break
                if not status.running:
                    detail = status.detail
                    break
                time.sleep(0.5)
            if not native and not detail:
                detail = f"No native window appeared within {timeout:.0f}s."
        stopped = launcher.stop(SURFACE_REACT_DESKTOP)
    finally:
        launcher.shutdown()
    if native and stopped and not detail:
        detail = "The launcher started the native app, saw its window, and stopped it."
    return LauncherNativeProof(started, native, title, stopped, detail)


def _parser() -> Any:
    import argparse

    parser = argparse.ArgumentParser(
        prog="python -m core.react_desktop",
        description="Inspect React Desktop readiness and prove its native window.",
    )
    subparsers = parser.add_subparsers(dest="command")
    status = subparsers.add_parser("status", help="report every prerequisite")
    status.add_argument("--json", action="store_true")
    status.add_argument("--root", type=Path, default=None)
    status.add_argument("--refresh", action="store_true")
    check = subparsers.add_parser("check", help="exit 0 only when development is ready")
    check.add_argument("--json", action="store_true")
    check.add_argument("--root", type=Path, default=None)
    smoke = subparsers.add_parser("smoke", help="open a built app and prove its native window")
    smoke.add_argument("--exe", type=Path, default=None)
    smoke.add_argument("--timeout", type=float, default=90.0)
    smoke.add_argument("--json", action="store_true")
    manage = subparsers.add_parser(
        "manage", help="start React Desktop through the Unified Launcher and prove its window"
    )
    manage.add_argument("--root", type=Path, default=None)
    manage.add_argument("--timeout", type=float, default=90.0)
    manage.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "smoke":
        proof = native_proof(args.exe, timeout=args.timeout)
        if args.json:
            print(json.dumps(proof.as_dict(), indent=2, sort_keys=True))
        else:
            print(proof.describe())
        return 0 if proof.ok else 5
    if args.command == "manage":
        if not IS_WINDOWS:
            print("The Unified Launcher native-window proof requires Windows.", file=sys.stderr)
            return 3
        managed = prove_launcher_manages_native(args.root, timeout=args.timeout)
        if args.json:
            print(json.dumps(managed.as_dict(), indent=2, sort_keys=True))
        else:
            print(managed.describe())
        return 0 if managed.ok else 5
    readiness = check_readiness(getattr(args, "root", None), refresh=bool(getattr(args, "refresh", False)))
    if args.command == "check":
        if args.json:
            print(json.dumps(readiness.as_dict(), indent=2, sort_keys=True))
        else:
            print(readiness.describe())
        return 0 if readiness.ready_for_dev else 4
    if args.json:
        print(json.dumps(readiness.as_dict(), indent=2, sort_keys=True))
    else:
        print(readiness.describe())
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
