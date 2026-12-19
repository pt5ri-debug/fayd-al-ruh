"""Operational CLI for the local API.

The CLI drives the same :class:`api.lifecycle.ApiLifecycleManager` as the GUI.
It prints only sanitized status: no bearer token, no token path, no memory
content, no private owner data, and no stack trace.

A foreground ``start`` is the supported persistent form: the process serves until
Ctrl+C and then stops cleanly. ``stop`` also writes a private ``stop.request``
marker that a foreground service polls and acts on, so a second terminal can stop
it without a daemon, a pid-file kill, or a signal to an arbitrary process.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from api.lifecycle import ApiLifecycleError, ApiLifecycleManager
from api.settings import ApiSettings, ApiSettingsStore


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m cli api")
    parser.add_argument("--data-root", type=Path, default=None)
    parser.add_argument("--json", action="store_true")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("status", help="show the sanitized operational status")
    sub.add_parser("validate", help="validate the saved configuration without starting")
    sub.add_parser("enable", help="allow the API to be started (does not start it)")
    sub.add_parser("disable", help="stop the API and forbid starting it")
    sub.add_parser("start", help="start in the foreground until Ctrl+C")
    sub.add_parser("stop", help="request a foreground service to stop")
    sub.add_parser("restart", help="restart in the foreground until Ctrl+C")
    sub.add_parser("recover", help="recover an enabled, stopped service")
    sub.add_parser("token-status", help="show whether a token exists and is secure")
    provision = sub.add_parser("token-provision", help="create the first bearer token")
    provision.add_argument("--approve", action="store_true", help="confirm the administrative action")
    rotate = sub.add_parser("token-rotate", help="replace the bearer token")
    rotate.add_argument("--approve", action="store_true", help="confirm the administrative action")

    config = sub.add_parser("configure", help="validate and save non-secret settings")
    config.add_argument("--host")
    config.add_argument("--port", type=int)
    config.add_argument("--max-body-bytes", type=int)
    config.add_argument("--max-response-bytes", type=int)
    config.add_argument("--request-timeout", type=float)
    config.add_argument("--token-path", help="private token file path (never printed)")
    config.add_argument("--actor")
    state = config.add_mutually_exclusive_group()
    state.add_argument("--enable", action="store_true")
    state.add_argument("--disable", action="store_true")
    config.add_argument("--validate-only", action="store_true")
    return parser


def _manager(args: argparse.Namespace) -> ApiLifecycleManager:
    return ApiLifecycleManager(
        data_root=args.data_root,
        settings_store=ApiSettingsStore(args.data_root),
    )


def _print_status(status: Any, *, as_json: bool) -> None:
    if as_json:
        print(json.dumps(status.to_primitive(), indent=2, sort_keys=True))
    else:
        print(status.describe())


def _configure(manager: ApiLifecycleManager, args: argparse.Namespace) -> int:
    current = manager.settings
    values = current.to_primitive()
    for name in (
        "host",
        "port",
        "max_body_bytes",
        "max_response_bytes",
        "request_timeout",
        "token_path",
        "actor",
    ):
        value = getattr(args, name)
        if value is not None:
            values[name] = value
    if args.enable:
        values["enabled"] = True
    if args.disable:
        values["enabled"] = False
    try:
        settings = ApiSettings.from_primitive(values)
        settings.to_config(args.data_root)
    except (ValueError, TypeError) as error:
        print(f"Invalid local API configuration: {error}", file=sys.stderr)
        return 2
    if args.validate_only:
        print(settings.describe())
        return 0
    try:
        status = manager.save_settings(settings)
    except ApiLifecycleError as error:
        print(str(error), file=sys.stderr)
        return 2
    _print_status(status, as_json=args.json)
    return 0


def _foreground(manager: ApiLifecycleManager, args: argparse.Namespace, *, restart: bool) -> int:
    try:
        if restart:
            status = manager.restart()
        elif args.command == "recover":
            status = manager.recover()
        else:
            status = manager.start()
    except ApiLifecycleError as error:
        print(str(error), file=sys.stderr)
        return 3 if error.code in {"API_DISABLED", "API_TOKEN_MISSING"} else 4
    _print_status(status, as_json=args.json)
    if not args.json:
        print("Serving on loopback. Press Ctrl+C to stop.")
    try:
        manager.wait()
    except KeyboardInterrupt:
        if not args.json:
            print("\nStopping…")
    finally:
        manager.stop()
    _print_status(manager.status(), as_json=args.json)
    return 0


def main(argv: list[str] | None = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    # ``--json`` is a presentation flag and is useful after a subcommand too;
    # argparse otherwise accepts it only before the subcommand.
    json_flag = "--json" in raw
    raw = [item for item in raw if item != "--json"]
    args = _parser().parse_args(raw)
    args.json = bool(json_flag or getattr(args, "json", False))
    manager = _manager(args)
    try:
        if args.command == "status":
            _print_status(manager.status(), as_json=args.json)
            return 0
        if args.command == "validate":
            report = manager.validate()
            if args.json:
                print(json.dumps(report.to_primitive(), indent=2, sort_keys=True))
            else:
                print("Configuration is valid." if report.valid else report.error)
            return 0 if report.valid else 2
        if args.command == "enable":
            _print_status(manager.set_enabled(True), as_json=args.json)
            return 0
        if args.command == "disable":
            _print_status(manager.set_enabled(False), as_json=args.json)
            return 0
        if args.command == "configure":
            return _configure(manager, args)
        if args.command in {"start", "restart", "recover"}:
            return _foreground(manager, args, restart=args.command == "restart")
        if args.command == "stop":
            requested = manager.request_stop()
            status = manager.stop()
            _print_status(status, as_json=args.json)
            if not args.json:
                print(
                    "Stop requested for a foreground 'api start' in this data root."
                    if requested
                    else "The stop request could not be written."
                )
            return 0
        if args.command == "token-status":
            token = manager.token_status()
            if args.json:
                print(json.dumps(token.to_primitive(), indent=2, sort_keys=True))
            else:
                state = "present" if token.present else "not provisioned"
                print(f"Local API token: {state}; actor={token.actor or 'unknown'}")
                print(f"Security: {token.note or 'not reported'}")
                print(f"Valid: {'yes' if token.valid else 'no'}")
            return 0
        if args.command == "token-provision":
            if not args.approve:
                print("Refusing to create the token without --approve.", file=sys.stderr)
                return 2
            try:
                status = manager.provision_token()
            except ApiLifecycleError as error:
                print(str(error), file=sys.stderr)
                return 4
            _print_status(status, as_json=args.json)
            return 0
        if args.command == "token-rotate":
            if not args.approve:
                print("Refusing to rotate the token without --approve.", file=sys.stderr)
                return 2
            try:
                status = manager.rotate_token()
            except ApiLifecycleError as error:
                print(str(error), file=sys.stderr)
                return 4
            _print_status(status, as_json=args.json)
            return 0
    except ApiLifecycleError as error:
        print(str(error), file=sys.stderr)
        return 4
    except Exception as error:
        print(f"The local API operation failed: {type(error).__name__}", file=sys.stderr)
        return 5
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
