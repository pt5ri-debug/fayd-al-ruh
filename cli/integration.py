"""The application-integration CLI: the headless twin of the integration check.

It drives the *same* :class:`core.application_integration.ApplicationIntegrationService`
the Maintenance window drives, so the CLI and the window share one set of service
checks and one workflow report -- no logic is reimplemented here.

Commands:

* ``status`` -- the service checks (read-only);
* ``services`` -- the service checks as a table;
* ``workflows`` -- run every real workflow;
* ``verify`` -- services + workflows, with the exit code reflecting the verdict;
* ``run KEY`` -- run one workflow by key;
* ``matrix`` -- every service and workflow as one status matrix;
* ``characters``, ``context``, ``ask``, ``docs``, ``presentation``, ``models``,
  ``privacy``, ``surfaces`` -- one workflow each, for a targeted check.

Exit codes: ``0`` the report is operational (degraded is allowed), ``2`` invalid
arguments, ``3`` a workflow or service is unavailable, ``4`` a boundary blocked
the report, ``5`` an unexpected failure.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from typing import Any

from core.application_integration import (
    SERVICE_KEYS,
    WORKFLOW_KEYS,
    ApplicationIntegrationService,
    IntegrationReport,
)

_EXIT_INVALID = 2
_EXIT_UNAVAILABLE = 3
_EXIT_BLOCKED = 4
_EXIT_FAILURE = 5

_WORKFLOW_COMMANDS = {
    "characters": "characters.catalog",
    "context": "conversation.context",
    "ask": "conversation.answer",
    "docs": "studio.docs",
    "presentation": "studio.presentation",
    "models": "models.routing",
    "privacy": "privacy.boundaries",
    "surfaces": "surfaces.independent",
}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m cli integration",
        description="Check that the application's services and workflows really work together.",
    )
    parser.add_argument(
        "--root",
        default=None,
        help="the data folder to read (default: the project's own data folder)",
    )
    parser.add_argument(
        "--project-root",
        default=None,
        help="the checkout to inspect for the studio and launcher checks",
    )
    subparsers = parser.add_subparsers(dest="command")

    def common(sub: argparse.ArgumentParser) -> None:
        # SUPPRESS keeps a value given before the subcommand: a plain default of
        # None on the subparser would overwrite it, silently checking the wrong
        # data folder.
        sub.add_argument("--root", default=argparse.SUPPRESS, help="the data folder to read")
        sub.add_argument(
            "--project-root", default=argparse.SUPPRESS, help="the checkout to inspect"
        )
        sub.add_argument("--json", action="store_true", help="print machine-readable JSON")

    for name in ("status", "services", "workflows", "verify", "matrix"):
        common(subparsers.add_parser(name))

    run = subparsers.add_parser("run", help="run one workflow by key")
    run.add_argument("key", choices=WORKFLOW_KEYS)
    common(run)

    for name in _WORKFLOW_COMMANDS:
        common(subparsers.add_parser(name, help=f"run the {name} workflow"))

    return parser


def _service(args: argparse.Namespace) -> ApplicationIntegrationService:
    return ApplicationIntegrationService(
        root=getattr(args, "root", None),
        project_root=getattr(args, "project_root", None),
    )


def _verdict(report: IntegrationReport) -> int:
    if report.blocked:
        return _EXIT_BLOCKED
    items: tuple[Any, ...] = (*report.services, *report.workflows)
    if any(not item.operational for item in items):
        return _EXIT_UNAVAILABLE
    return 0 if report.ok else _EXIT_FAILURE


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(list(argv) if argv is not None else None)
    command = args.command or "status"
    try:
        service = _service(args)
        if command in ("status", "services"):
            report = service.status()
            if getattr(args, "json", False):
                print(json.dumps(report.as_dict(), ensure_ascii=False, indent=2))
            else:
                print(report.describe())
            return 0
        if command == "workflows":
            results = service.workflows()
            if getattr(args, "json", False):
                print(json.dumps([item.as_dict() for item in results], ensure_ascii=False, indent=2))
            else:
                for item in results:
                    print(item.describe())
            return 0
        if command == "verify":
            report = service.verify()
            if getattr(args, "json", False):
                print(json.dumps(report.as_dict(), ensure_ascii=False, indent=2))
            else:
                print(report.describe())
            return _verdict(report)
        if command == "matrix":
            report = service.verify()
            rows = _matrix(report)
            if getattr(args, "json", False):
                print(json.dumps(rows, ensure_ascii=False, indent=2))
            else:
                print("kind\tkey\tstatus\tdetail")
                for row in rows:
                    print(f"{row['kind']}\t{row['key']}\t{row['status']}\t{row['detail']}")
            return _verdict(report)
        if command == "run":
            result = service.run_workflow(args.key)
            if getattr(args, "json", False):
                print(json.dumps(result.as_dict(), ensure_ascii=False, indent=2))
            else:
                print(result.describe())
            return 0 if result.operational else _EXIT_UNAVAILABLE
        key = _WORKFLOW_COMMANDS.get(command)
        if key is None:
            return _EXIT_INVALID
        result = service.run_workflow(key)
        if getattr(args, "json", False):
            print(json.dumps(result.as_dict(), ensure_ascii=False, indent=2))
        else:
            print(result.describe())
        return 0 if result.operational else _EXIT_UNAVAILABLE
    except Exception as error:  # the CLI reports, never crashes
        print(f"The integration check failed: {type(error).__name__}: {error}")
        return _EXIT_FAILURE


def _matrix(report: IntegrationReport) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for service in report.services:
        rows.append(
            {
                "kind": "service",
                "key": service.key,
                "status": service.status,
                "detail": service.detail,
            }
        )
    for workflow in report.workflows:
        rows.append(
            {
                "kind": "workflow",
                "key": workflow.key,
                "status": workflow.status,
                "detail": workflow.detail,
            }
        )
    return rows


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = ["SERVICE_KEYS", "WORKFLOW_KEYS", "main"]
