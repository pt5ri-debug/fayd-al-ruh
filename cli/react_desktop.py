"""React Desktop readiness and native proof (headless entry point).

Usage::

    python -m cli react-desktop status          # every prerequisite, with next steps
    python -m cli react-desktop check           # exit 0 only when development is ready
    python -m cli react-desktop config          # verify the Tauri build wiring
    python -m cli react-desktop artifact        # where the built app is
    python -m cli react-desktop dev             # npm run tauri:dev in ui/
    python -m cli react-desktop build           # npm run tauri:build -- --no-bundle
    python -m cli react-desktop smoke           # prove the native window (Windows)

The readiness check never installs anything and never starts the Local API. The
smoke command is the only one that opens the app, and it closes it again.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

from core.desktop_native import IS_WINDOWS, launch_and_prove
from core.react_desktop import (
    Readiness,
    built_app_path,
    check_readiness,
    read_tauri_config,
)

EXIT_OK = 0
EXIT_INVALID = 2
EXIT_UNSUPPORTED = 3
EXIT_GATE = 4
EXIT_FAILURE = 5


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m cli react-desktop",
        description="Check and run the React + Tauri desktop shell.",
    )
    parser.add_argument("--root", type=Path, default=None, help="the checkout root")
    subparsers = parser.add_subparsers(dest="command")

    status = subparsers.add_parser("status", help="report every prerequisite")
    status.add_argument("--json", action="store_true")
    status.add_argument("--refresh", action="store_true")

    check = subparsers.add_parser("check", help="exit 0 only when development is ready")
    check.add_argument("--json", action="store_true")

    config = subparsers.add_parser("config", help="verify the Tauri build wiring")
    config.add_argument("--json", action="store_true")

    artifact = subparsers.add_parser("artifact", help="print the built app path")
    artifact.add_argument("--json", action="store_true")

    dev = subparsers.add_parser("dev", help="run npm run tauri:dev in ui/")
    dev.add_argument("--no-check", action="store_true", help="skip the readiness gate")

    build = subparsers.add_parser("build", help="build the desktop app without installers")
    build.add_argument("--bundle", action="store_true", help="also build the installers")
    build.add_argument("--no-check", action="store_true", help="skip the readiness gate")

    smoke = subparsers.add_parser("smoke", help="open the built app and prove its window")
    smoke.add_argument("--exe", type=Path, default=None)
    smoke.add_argument("--timeout", type=float, default=90.0)
    smoke.add_argument("--json", action="store_true")
    return parser


def _npm_command() -> list[str]:
    npm = shutil.which("npm") or "npm"
    if IS_WINDOWS and npm.lower().endswith((".cmd", ".bat")):
        return ["cmd", "/c", npm]
    return [npm]


def _ui_dir(root: Path) -> Path:
    return root / "ui"


def _readiness(root: Path, *, refresh: bool = False) -> Readiness:
    return check_readiness(root, refresh=refresh)


def _print_readiness(readiness: Readiness, *, json_output: bool) -> None:
    if json_output:
        print(json.dumps(readiness.as_dict(), indent=2, sort_keys=True))
    else:
        print(readiness.describe())


def _gate(root: Path, *, json_output: bool) -> int:
    readiness = _readiness(root, refresh=True)
    if not json_output:
        print(readiness.describe())
    if readiness.ready_for_dev:
        return EXIT_OK
    if json_output:
        print(json.dumps(readiness.as_dict(), indent=2, sort_keys=True))
    return EXIT_GATE


def _run(command: list[str], *, cwd: Path) -> int:
    try:
        completed = subprocess.run(command, cwd=str(cwd), check=False)
    except OSError as error:
        print(f"Could not run {' '.join(command)}: {error}", file=sys.stderr)
        return EXIT_FAILURE
    return int(completed.returncode)


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(list(argv) if argv is not None else None)
    root = (args.root or Path.cwd()).resolve()
    if args.command in (None, "status"):
        readiness = _readiness(root, refresh=bool(getattr(args, "refresh", False)))
        _print_readiness(readiness, json_output=bool(getattr(args, "json", False)))
        return EXIT_OK
    if args.command == "check":
        return _gate(root, json_output=bool(args.json))
    if args.command == "config":
        config = read_tauri_config(root)
        if args.json:
            print(json.dumps(config.as_dict(), indent=2, sort_keys=True))
        else:
            print(f"Tauri config: {config.path}")
            print(f"  valid: {config.ok}")
            print(f"  detail: {config.detail}")
            print(f"  devUrl: {config.dev_url}")
            print(f"  beforeDevCommand: {config.before_dev}")
            print(f"  beforeBuildCommand: {config.before_build}")
            print(f"  window title: {config.window_title}")
        return EXIT_OK if config.ok else EXIT_GATE
    if args.command == "artifact":
        app = built_app_path(root)
        if args.json:
            print(json.dumps({"artifact": str(app) if app else "", "built": app is not None}, indent=2))
        else:
            print(str(app) if app is not None else "The desktop app has not been built.")
        return EXIT_OK if app is not None else EXIT_GATE
    if args.command == "dev":
        if not args.no_check:
            gate = _gate(root, json_output=False)
            if gate != EXIT_OK:
                return gate
        try:
            return _run([*_npm_command(), "run", "tauri:dev"], cwd=_ui_dir(root))
        except KeyboardInterrupt:
            return EXIT_OK
    if args.command == "build":
        if not args.no_check:
            gate = _gate(root, json_output=False)
            if gate != EXIT_OK:
                return gate
        command = [*_npm_command(), "run", "tauri:build"]
        if not args.bundle:
            command.extend(["--", "--no-bundle"])
        return _run(command, cwd=_ui_dir(root))
    if args.command == "smoke":
        if not IS_WINDOWS:
            print("The native-window proof requires Windows.", file=sys.stderr)
            return EXIT_UNSUPPORTED
        app = args.exe or built_app_path(root)
        if app is None:
            print("No built desktop app was found. Run `python -m cli react-desktop build`.", file=sys.stderr)
            return EXIT_GATE
        proof = launch_and_prove(app, timeout=args.timeout)
        if args.json:
            print(json.dumps(proof.as_dict(), indent=2, sort_keys=True))
        else:
            print(proof.describe())
        return EXIT_OK if proof.ok else EXIT_FAILURE
    print(f"Unknown command: {args.command}", file=sys.stderr)
    return EXIT_INVALID


if __name__ == "__main__":
    raise SystemExit(main())
