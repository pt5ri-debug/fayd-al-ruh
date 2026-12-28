"""Launch the built React desktop workspace from the local Python program.

Usage::

    python -m cli ui                  # build if needed, serve, open the browser
    python -m cli ui status           # is the delivered frontend ready?
    python -m cli ui build            # run the frontend's own build
    python -m cli ui open --no-browser --port 8765

This is an opt-in surface. ``python -m cli gui`` still opens the Tkinter window,
which remains the default interface until the owner approves a replacement.
"""

from __future__ import annotations

import argparse
import json
import sys

from core.desktop_ui import (
    PREVIEW_HOST,
    DesktopUiBuildError,
    DesktopUiUnavailable,
    build_ui,
    launch_ui,
    open_in_background,
    preview_ui,
    status_json,
    status_text,
    ui_assets,
)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m cli ui",
        description="Serve the built React desktop workspace on loopback.",
    )
    subparsers = parser.add_subparsers(dest="command")

    status = subparsers.add_parser("status", help="report the frontend build state")
    status.add_argument("--json", action="store_true", help="print machine-readable JSON")

    build = subparsers.add_parser("build", help="build the React frontend")
    build.add_argument("--json", action="store_true", help="print machine-readable JSON")

    open_command = subparsers.add_parser("open", help="serve the workspace (the default)")
    _add_open_flags(open_command, suppress_defaults=True)
    _add_open_flags(parser)

    preview = subparsers.add_parser(
        "preview",
        help="serve the built bundle on an explicit interface (viewing only)",
    )
    _add_preview_flags(preview, suppress_defaults=True)
    return parser


def _add_preview_flags(
    parser: argparse.ArgumentParser, *, suppress_defaults: bool = False
) -> None:
    default = argparse.SUPPRESS if suppress_defaults else False
    parser.add_argument(
        "--host",
        default=PREVIEW_HOST,
        help=(
            f"interface to bind (default {PREVIEW_HOST}); pass 0.0.0.0 only when a "
            "forwarded port must reach the preview"
        ),
    )
    parser.add_argument(
        "--port",
        type=int,
        default=argparse.SUPPRESS if suppress_defaults else 0,
        help="port to bind (0 chooses a free port)",
    )
    parser.add_argument(
        "--build",
        action="store_true",
        default=default,
        help="rebuild the frontend before serving",
    )
    parser.add_argument(
        "--no-build",
        action="store_true",
        default=default,
        help="refuse a missing or stale build instead of rebuilding it",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        default=default,
        help="serve without opening the default browser",
    )


def _add_open_flags(
    parser: argparse.ArgumentParser, *, suppress_defaults: bool = False
) -> None:
    default = argparse.SUPPRESS if suppress_defaults else False
    parser.add_argument(
        "--build",
        action="store_true",
        default=default,
        help="rebuild the frontend before serving",
    )
    parser.add_argument(
        "--no-build",
        action="store_true",
        default=default,
        help="refuse a missing or stale build instead of rebuilding it",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        default=default,
        help="serve without opening the default browser",
    )
    parser.add_argument(
        "--no-wait",
        action="store_true",
        default=default,
        help="leave the server running and return (the GUI uses this)",
    )
    parser.add_argument(
        "--no-local-api",
        action="store_true",
        default=default,
        help="leave the Local API alone (a caller manages it separately)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=argparse.SUPPRESS if suppress_defaults else 0,
        help="loopback port (0 chooses a free port)",
    )


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "status":
        return _status(json_output=args.json)
    if args.command == "build":
        return _build(json_output=args.json)
    if args.command == "preview":
        return _preview(args)
    return _open(args)


def _status(*, json_output: bool) -> int:
    assets = ui_assets()
    if json_output:
        print(status_json())
    else:
        print(status_text())
    return 0 if assets.ready else 3


def _build(*, json_output: bool) -> int:
    try:
        result = build_ui()
    except DesktopUiUnavailable as error:
        print(str(error), file=sys.stderr)
        return 3
    if json_output:
        print(json.dumps(result.as_dict(), indent=2, sort_keys=True))
    else:
        print("$ " + " ".join(result.command))
        if result.output:
            print(result.output)
        print("React frontend build: " + ("ok" if result.ok else "failed"))
    return 0 if result.ok else 4


def _open(args: argparse.Namespace) -> int:
    if args.port < 0 or args.port > 65535:
        print("port must be between 0 and 65535", file=sys.stderr)
        return 2
    opener = open_in_background if args.no_wait else launch_ui
    try:
        launch = opener(
            build=bool(args.build),
            auto_build=not bool(args.no_build),
            open_browser=not bool(args.no_browser),
            port=int(args.port),
            start_local_api=not bool(args.no_local_api),
        )
    except DesktopUiUnavailable as error:
        print(str(error), file=sys.stderr)
        print("Tkinter remains available: python -m cli gui", file=sys.stderr)
        return 3
    except DesktopUiBuildError as error:
        print(str(error), file=sys.stderr)
        return 4

    print("React desktop workspace")
    print(f"  build : {launch.assets.dist_dir} ({launch.assets.asset_count} files)")
    print(f"  url   : {launch.url}")
    print("  legacy: python -m cli gui  (Tkinter remains the default interface)")
    if not launch.browser_opened:
        print("  browser: no browser was opened automatically; use the URL above.")
    if args.no_wait:
        print("  server: running in the background while this program is open.")
        return 0
    print("Press Ctrl+C to stop the workspace server.")
    try:
        launch.server.wait()
    except KeyboardInterrupt:
        print("\nStopping the React desktop workspace.")
    finally:
        launch.stop()
    return 0


def _preview(args: argparse.Namespace) -> int:
    if not 0 <= args.port <= 65535:
        print("port must be between 0 and 65535", file=sys.stderr)
        return 2
    host = str(args.host or "").strip()
    if not host:
        print("host must name an interface, for example 0.0.0.0", file=sys.stderr)
        return 2
    try:
        launch = preview_ui(
            build=bool(args.build),
            auto_build=not bool(args.no_build),
            open_browser=not bool(args.no_browser),
            host=host,
            port=int(args.port),
        )
    except DesktopUiUnavailable as error:
        print(str(error), file=sys.stderr)
        print("Tkinter remains available: python -m cli gui", file=sys.stderr)
        return 3
    except DesktopUiBuildError as error:
        print(str(error), file=sys.stderr)
        return 4

    print("React desktop workspace preview")
    print(f"  build : {launch.assets.dist_dir} ({launch.assets.asset_count} files)")
    print(f"  bind  : {host}:{launch.server.port}")
    print(f"  url   : {launch.url}")
    print("  note  : the built bundle only; every Local API bridge route is refused.")
    print("  live  : python -m cli ui  (loopback launcher with the read-only bridge)")
    print("Press Ctrl+C to stop the preview server.")
    try:
        launch.server.wait()
    except KeyboardInterrupt:
        print("\nStopping the preview.")
    finally:
        launch.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
