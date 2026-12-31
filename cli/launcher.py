"""The unified application launcher (headless entry point).

Usage::

    python -m cli launcher status          # what can start here, and why not
    python -m cli launcher start           # Tkinter + React Web + React Desktop
    python -m cli launcher start --surface tkinter --surface react-web
    python -m cli launcher start --once    # start, report, then stop what it owns
    python -m cli launcher surfaces        # the three independent interfaces

Each interface is independent: a surface that cannot start is reported and the
others still run. The launcher never enables the Local API, never creates a
token, and never stops a process it did not start.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from typing import cast

from core.application_launcher import (
    STATE_RUNNING,
    SURFACE_KEYS,
    SURFACE_SPECS,
    LauncherReport,
    UnifiedLauncher,
    launcher_status,
)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m cli launcher",
        description="Run the three Fayd Al-Ruh interfaces side by side, independently.",
    )
    subparsers = parser.add_subparsers(dest="command")

    status = subparsers.add_parser("status", help="report what can start here")
    status.add_argument("--json", action="store_true", help="print machine-readable JSON")

    start = subparsers.add_parser("start", help="start the requested interfaces")
    start.add_argument(
        "--surface",
        action="append",
        choices=SURFACE_KEYS,
        default=[],
        help="start only this interface (repeatable); default: all three",
    )
    start.add_argument(
        "--all",
        action="store_true",
        help="start all three interfaces (the default when no --surface is given)",
    )
    start.add_argument(
        "--no-browser",
        action="store_true",
        help="serve React Web without opening the default browser",
    )
    start.add_argument(
        "--once",
        action="store_true",
        help="start, report, then stop only what this launcher started",
    )
    start.add_argument(
        "--wait",
        action="store_true",
        help="wait until every started surface has evidence of readiness",
    )
    start.add_argument("--timeout", type=float, default=60.0, help="readiness timeout in seconds")
    start.add_argument("--json", action="store_true", help="print the report as JSON")

    subparsers.add_parser("surfaces", help="list the three independent interfaces")
    subparsers.add_parser("window", help="open the Unified Launcher window")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(list(argv) if argv is not None else None)
    if args.command == "start":
        return _start(args)
    if args.command == "surfaces":
        return _surfaces()
    if args.command == "window":
        return _window()
    return _status(json_output=bool(getattr(args, "json", False)))


def _status(*, json_output: bool) -> int:
    report = launcher_status()
    if json_output:
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0
    print("Fayd Al-Ruh — Unified Launcher")
    print("  principle: each interface is independent; one failure never stops another.")
    surfaces = cast(list[dict[str, object]], report["surfaces"])
    for surface in surfaces:
        available = "ready" if surface["available"] else "unavailable"
        print(f"  {surface['title']:<20} {available:<12} {surface['detail']}")
        if surface.get("native_window"):
            print(f"  {'':<20} native window: {surface.get('window_title', '')}")
    print("  Local API: not started by this launcher, and never provisioned by it.")
    return 0


def _surfaces() -> int:
    print("Fayd Al-Ruh — interfaces")
    for key in SURFACE_KEYS:
        spec = SURFACE_SPECS[key]
        print(f"  {key:<16} {spec.title}")
        print(f"  {'':<16} {spec.summary}")
        where = f" (in {spec.working_dir}/)" if spec.working_dir else ""
        print(f"  {'':<16} command: {' '.join(spec.command)}{where}")
    return 0


def _window() -> int:
    try:
        import tkinter as tk

        from gui.launcher import LauncherService
        from gui.launcher_dialog import LauncherDialog
        from gui.themes import find_theme, load_theme_name
    except Exception as error:
        print(f"The Unified Launcher window is unavailable: {error}", file=sys.stderr)
        print("The headless launcher still works: python -m cli launcher status", file=sys.stderr)
        return 3

    try:
        root = tk.Tk()
    except Exception as error:
        print(f"Tkinter could not open a window: {error}", file=sys.stderr)
        print("Run under a desktop session or xvfb-run, or use 'python -m cli launcher start'.", file=sys.stderr)
        return 3

    root.withdraw()
    theme = find_theme(load_theme_name())
    if theme is None:
        from gui.themes import default_theme

        theme = default_theme()
    dialog = LauncherDialog(
        root,
        LauncherService(),
        theme=theme,
        font="",
        mono="",
        on_close=root.destroy,
    )
    dialog.window.lift()
    root.mainloop()
    return 0


def _selected_keys(args: argparse.Namespace) -> list[str]:
    chosen = list(args.surface or [])
    if args.all or not chosen:
        return list(SURFACE_KEYS)
    return chosen


def _start(args: argparse.Namespace) -> int:
    launcher = UnifiedLauncher(open_browser=not bool(args.no_browser))
    selected = _selected_keys(args)
    report = launcher.start_all(selected)
    if args.wait:
        report = launcher.wait_for_ready(selected, timeout=float(args.timeout))
    _print_report(report, json_output=bool(args.json))

    if not report.running:
        print("No interface could start on this machine.", file=sys.stderr)
        launcher.shutdown()
        return 3

    if args.once:
        stopped = launcher.stop_all()
        if not args.json:
            print("  stopped: " + (", ".join(stopped) if stopped else "nothing"))
        return 0

    if not args.json:
        print("Press Ctrl+C to stop the interfaces this launcher started.")
    try:
        launcher.wait()
    except KeyboardInterrupt:
        if not args.json:
            print("\nStopping the interfaces this launcher started.")
    finally:
        launcher.shutdown()
    return 0


def _print_report(report: LauncherReport, *, json_output: bool) -> None:
    if json_output:
        print(json.dumps(report.as_dict(), indent=2, sort_keys=True))
        return
    print("Fayd Al-Ruh — Unified Launcher session")
    for status in report.statuses:
        if status.state == STATE_RUNNING:
            marker = "ready" if status.ready else "running (not ready)"
        else:
            marker = status.state
        print(f"  {status.title:<20} {marker:<12} {status.detail}")
        if status.url:
            print(f"  {'':<20} {status.url}")
        if status.native_window:
            print(f"  {'':<20} native window: {status.window_title}")


if __name__ == "__main__":
    raise SystemExit(main())
