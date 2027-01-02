"""Deliver the built React desktop workspace from the local Python program.

The React application in ``ui/`` is the project's new desktop workspace. It is
additive: Tkinter remains available as the default interface (owner decision
D03), and ``python -m gui`` is unchanged. What was missing was a supported
launch path for the built React assets. A successful GitHub merge only changed
source files; it did not build ``ui/dist`` or connect that build to any command a
user runs.

This module is that launch path:

* :func:`ui_assets` reports whether the frontend is built and whether the build
  is stale relative to the source.
* :func:`build_ui` runs the frontend's own ``npm run build``.
* :func:`ensure_assets` builds only when the assets are missing or stale.
* :class:`DesktopUiServer` serves the generated files over a loopback-only HTTP
  server, so the browser UI is a real delivered surface rather than a manual
  ``npm run dev`` step.
* :func:`preview_ui` serves the *same built bundle* on an explicitly named
  interface for a hosted web preview. It is a viewing surface only: every
  same-origin bridge route is refused, so no Local API, token, owner, memory, or
  character data is reachable from the interface a preview binds.

The server is static, plus a **closed set** of approved same-origin read-only
operations. Each operation has its own fixed route; there is no generic
operation path, no arbitrary URL, and no arbitrary Python invocation:

* ``POST /api/health`` -> ``health.check`` -> Local API ``GET /health``.
* ``POST /api/health/ready`` -> ``health.ready`` -> Local API ``GET /ready``.
* ``POST /api/app/info`` -> ``app.info`` -> the project's public build metadata.
* ``POST /api/app/features`` -> ``app.features`` -> a fixed optional-runtime
  feature list.

No operation reads, stores, or forwards the Local API bearer token. No owner,
actor, memory, character, or Romance data is reachable through these routes.
"""

from __future__ import annotations

import gzip
import json
import mimetypes
import os
import shutil
import subprocess
import threading
import webbrowser
from collections.abc import Callable
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

from api.desktop_routes import (
    APP_FEATURES_ROUTE,
    APP_INFO_ROUTE,
    BRIDGE_ROUTES,
    CHARACTERS_CATALOG_ROUTE,
    CHARACTERS_DETAIL_ROUTE,
    CHARACTERS_LIST_AVAILABLE_ROUTE,
    CHARACTERS_REMEMBER_ROUTE,
    CHARACTERS_RUNTIME_ROUTE,
    CHARACTERS_SELECT_ROUTE,
    CHAT_GET_SESSION_ROUTE,
    CHAT_LIST_SESSIONS_ROUTE,
    CHAT_NEW_SESSION_ROUTE,
    CHAT_SEND_MESSAGE_ROUTE,
    CONVERSATION_STATUS_ROUTE,
    HEALTH_ROUTE,
    HOME_STATUS_ROUTE,
    INTERACTIVE_ROUTES,
    KNOWLEDGE_ASK_ROUTE,
    LEARNING_ANSWER_ROUTE,
    LEARNING_CATALOG_ROUTE,
    LEARNING_CURRICULUM_ROUTE,
    LEARNING_LESSON_ROUTE,
    LEARNING_PROGRESS_ROUTE,
    LEARNING_RESUME_ROUTE,
    LEARNING_START_ROUTE,
    LEARNING_STATUS_ROUTE,
    MEMORY_STATUS_ROUTE,
    READY_ROUTE,
    SETTINGS_STATUS_ROUTE,
    STUDIOS_STATUS_ROUTE,
)
from api.interactive_chat import InteractiveChatRuntime

from core import paths
from core.best_effort import best_effort
from core.desktop_runtime import DesktopRuntime

DEFAULT_HOST = "127.0.0.1"
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
WILDCARD_HOSTS = frozenset({"0.0.0.0", "::", ""})
#: ``BaseServer.shutdown()`` waits for ``serve_forever`` to notice the request.
#: The stdlib default poll interval is 0.5 s, which made every stop take ~502 ms.
SERVER_POLL_INTERVAL = 0.05
#: The preview binds loopback like every other local service. A container or a
#: forwarded port passes ``--host 0.0.0.0`` explicitly; nothing widens by default.
PREVIEW_HOST = DEFAULT_HOST
PREVIEW_COMMAND = "python -m cli ui preview"
DEFAULT_PORT = 0
BUILD_TIMEOUT_SECONDS = 600
LAUNCH_COMMAND = "python -m cli ui"
TKINTER_COMMAND = "python -m cli gui"
BUILD_COMMAND = "npm run build"
INSTALL_COMMAND = "npm ci"

_SOURCE_SUFFIXES = frozenset({".css", ".html", ".js", ".json", ".ts", ".tsx"})
#: Text resources are worth compressing; already-compressed formats are not.
_COMPRESSIBLE_TYPES = frozenset(
    {
        "application/javascript",
        "application/json",
        "application/manifest+json",
        "application/xml",
        "image/svg+xml",
        "text/css",
        "text/html",
        "text/javascript",
        "text/plain",
        "text/xml",
    }
)
_COMPRESSIBLE_SUFFIXES = frozenset(
    {".css", ".html", ".js", ".json", ".map", ".mjs", ".svg", ".txt", ".xml"}
)
_INCOMPRESSIBLE_SUFFIXES = frozenset(
    {
        ".avif",
        ".br",
        ".gif",
        ".gz",
        ".ico",
        ".jpeg",
        ".jpg",
        ".mp3",
        ".mp4",
        ".ogg",
        ".otf",
        ".pdf",
        ".png",
        ".ttf",
        ".webm",
        ".webp",
        ".woff",
        ".woff2",
        ".zip",
    }
)
_MIN_COMPRESS_BYTES = 512
_GZIP_LEVEL = 6
_CSP = (
    "default-src 'self'; "
    "img-src 'self' data:; "
    "style-src 'self' 'unsafe-inline'; "
    "script-src 'self'; "
    "font-src 'self'; "
    "connect-src 'self'; "
    "base-uri 'self'; "
    "form-action 'self'; "
    "frame-ancestors 'none'"
)


class DesktopUiError(RuntimeError):
    """Base class for a desktop workspace delivery error."""


class DesktopUiUnavailable(DesktopUiError):
    """The built frontend or its build prerequisites are absent."""


class DesktopUiBuildError(DesktopUiError):
    """The frontend build ran and failed."""


@dataclass(frozen=True)
class UiAssets:
    """The delivered React frontend and what is known about its build."""

    ui_dir: Path
    dist_dir: Path
    index: Path
    source_present: bool
    built: bool
    built_at: float | None
    source_latest: float | None
    source_files: int
    asset_count: int

    @property
    def stale(self) -> bool:
        """True when the source is newer than the generated bundle."""
        if not (self.built and self.source_present):
            return False
        if self.built_at is None or self.source_latest is None:
            return False
        return self.source_latest > self.built_at

    @property
    def ready(self) -> bool:
        """True when the launcher can serve a generated bundle right now."""
        return self.built and self.index.is_file()

    def describe(self) -> str:
        """A short human-readable status line."""
        if not self.source_present and not self.built:
            return "React desktop workspace: source and build are both missing."
        if not self.built:
            return (
                "React desktop workspace: not built. "
                f"Run `{LAUNCH_COMMAND}` to build it automatically, or `cd ui && {BUILD_COMMAND}`."
            )
        state = "stale" if self.stale else "ready"
        return (
            f"React desktop workspace: {state} "
            f"({self.asset_count} files in {self.dist_dir})."
        )

    def as_dict(self) -> dict[str, object]:
        """A JSON-ready description for the CLI and diagnostics."""
        return {
            "ready": self.ready,
            "stale": self.stale,
            "source_present": self.source_present,
            "built": self.built,
            "ui_dir": str(self.ui_dir),
            "dist_dir": str(self.dist_dir),
            "index": str(self.index),
            "built_at": self.built_at,
            "source_latest": self.source_latest,
            "source_files": self.source_files,
            "asset_count": self.asset_count,
            "launch_command": LAUNCH_COMMAND,
            "tkinter_command": TKINTER_COMMAND,
            "build_command": f"cd ui && {BUILD_COMMAND}",
            "install_command": f"cd ui && {INSTALL_COMMAND}",
        }


@dataclass(frozen=True)
class UiBuildResult:
    """The outcome of one frontend build."""

    ok: bool
    returncode: int
    command: tuple[str, ...]
    output: str

    def as_dict(self) -> dict[str, object]:
        return {
            "ok": self.ok,
            "returncode": self.returncode,
            "command": list(self.command),
            "output": self.output,
        }


@dataclass(frozen=True)
class UiLaunch:
    """A running desktop workspace server and the Local API it supervises."""

    assets: UiAssets
    server: DesktopUiServer
    url: str
    browser_opened: bool
    runtime: DesktopRuntime | None = None
    owns_runtime: bool = False
    static_only: bool = False

    def stop(self) -> None:
        """Stop the workspace, then any Local API this launch owns."""
        self.server.stop()
        if self.runtime is not None and self.owns_runtime:
            self.runtime.stop()

    def as_dict(self) -> dict[str, object]:
        return {
            "url": self.url,
            "browser_opened": self.browser_opened,
            "static_only": self.static_only,
            "assets": self.assets.as_dict(),
            "local_api": (
                self.runtime.snapshot().to_primitive()
                if self.runtime is not None
                else None
            ),
        }


def _candidate_roots() -> tuple[Path, ...]:
    roots: list[Path] = []
    for candidate in (paths.bundle_root(), paths.executable_dir(), Path.cwd()):
        resolved = candidate.resolve()
        if resolved not in roots:
            roots.append(resolved)
    return tuple(roots)


def ui_source_dir() -> Path:
    """The frontend source directory (``ui/``), or the best candidate for it."""
    for root in _candidate_roots():
        candidate = root / "ui"
        if (candidate / "package.json").is_file():
            return candidate
    return paths.bundle_root() / "ui"


def ui_dist_dir() -> Path:
    """The delivered build directory (``ui/dist``), wherever it was installed."""
    installed = paths.desktop_ui_dir()
    if (installed / "index.html").is_file():
        return installed
    source = ui_source_dir() / "dist"
    if (source / "index.html").is_file() or not installed.exists():
        return source if source.exists() else installed
    return installed


def _newest_source_file(ui_dir: Path) -> tuple[float | None, int]:
    newest: float | None = None
    count = 0
    candidates = [
        ui_dir / "index.html",
        ui_dir / "package.json",
        ui_dir / "vite.config.ts",
        ui_dir / "tsconfig.json",
    ]
    for name in ("src", "public"):
        folder = ui_dir / name
        if folder.is_dir():
            candidates.extend(
                path for path in folder.rglob("*") if path.suffix.lower() in _SOURCE_SUFFIXES
            )
    for path in candidates:
        if not path.is_file():
            continue
        count += 1
        try:
            modified = path.stat().st_mtime
        except OSError:
            continue
        if newest is None or modified > newest:
            newest = modified
    return newest, count


def ui_assets(ui_dir: Path | None = None) -> UiAssets:
    """Inspect the frontend source and the generated bundle."""
    source = (ui_dir or ui_source_dir()).resolve()
    dist = source / "dist"
    if ui_dir is None:
        dist = ui_dist_dir().resolve()
    index = dist / "index.html"
    source_present = (source / "package.json").is_file()
    built = index.is_file()
    built_at = index.stat().st_mtime if built else None
    source_latest, source_files = _newest_source_file(source) if source_present else (None, 0)
    asset_count = sum(1 for path in dist.rglob("*") if path.is_file()) if dist.is_dir() else 0
    return UiAssets(
        ui_dir=source,
        dist_dir=dist,
        index=index,
        source_present=source_present,
        built=built,
        built_at=built_at,
        source_latest=source_latest,
        source_files=source_files,
        asset_count=asset_count,
    )


def _npm_command() -> str:
    npm = shutil.which("npm")
    if not npm:
        raise DesktopUiUnavailable(
            "npm was not found on PATH. Install Node.js 22+ and run `cd ui && npm ci`."
        )
    return npm


def build_ui(
    *,
    ui_dir: Path | None = None,
    timeout: int = BUILD_TIMEOUT_SECONDS,
    runner: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> UiBuildResult:
    """Build the frontend with its own locked toolchain.

    The function deliberately does not install packages. A missing
    ``ui/node_modules`` is reported as an actionable prerequisite rather than
    silently running ``npm install``, which would be a dependency change the
    task did not authorize.
    """
    source = (ui_dir or ui_source_dir()).resolve()
    if not (source / "package.json").is_file():
        raise DesktopUiUnavailable(
            f"The React frontend source was not found at {source}."
        )
    if not (source / "node_modules").is_dir():
        raise DesktopUiUnavailable(
            f"The frontend dependencies are not installed in {source}. "
            f"Run `cd {source} && {INSTALL_COMMAND}` once, then retry."
        )
    npm = _npm_command()
    command = (npm, "run", "build")
    if runner is not None:
        process = runner(list(command), cwd=source, timeout=timeout)
    else:
        process = subprocess.run(
            list(command),
            cwd=source,
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=os.name == "nt",
        )
    output = "\n".join(part for part in (process.stdout, process.stderr) if part).strip()
    tail = "\n".join(output.splitlines()[-30:])
    return UiBuildResult(
        ok=process.returncode == 0,
        returncode=process.returncode,
        command=command,
        output=tail,
    )


def ensure_assets(
    *,
    build: bool = False,
    auto_build: bool = True,
    ui_dir: Path | None = None,
    runner: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> UiAssets:
    """Return a ready bundle, building it when it is missing or stale.

    ``build=True`` always rebuilds. ``auto_build=True`` (the default) rebuilds a
    missing or stale bundle, which is what makes a freshly pulled frontend
    change visible on the next launch instead of silently serving yesterday's
    ``ui/dist``.
    """
    assets = ui_assets(ui_dir)
    should_build = build or (auto_build and (not assets.built or assets.stale))
    if should_build:
        if not assets.source_present:
            raise DesktopUiUnavailable(
                f"The React frontend source was not found at {assets.ui_dir}, "
                "and no built bundle is installed."
            )
        result = build_ui(ui_dir=assets.ui_dir, runner=runner)
        if not result.ok:
            raise DesktopUiBuildError(
                "The React frontend build failed.\n"
                f"Command: {' '.join(result.command)}\n{result.output}"
            )
        assets = ui_assets(ui_dir)
    if assets.stale and not should_build:
        raise DesktopUiUnavailable(
            "The React frontend build is stale. "
            f"Run `{LAUNCH_COMMAND}` to rebuild it, or `cd ui && {BUILD_COMMAND}`."
        )
    if not assets.ready:
        raise DesktopUiUnavailable(assets.describe())
    return assets


def _handler_for(
    root: Path,
    *,
    health_probe: Callable[[float], Any] | None = None,
    ready_probe: Callable[[float], Any] | None = None,
    app_info_provider: Callable[[], Any] | None = None,
    app_features_provider: Callable[[], Any] | None = None,
    runtime_snapshot_provider: Callable[[], Any] | None = None,
    static_only: bool = False,
    interactive: InteractiveChatRuntime | None = None,
) -> type[BaseHTTPRequestHandler]:
    resolved_root = root.resolve()

    class UiRequestHandler(BaseHTTPRequestHandler):
        server_version = "FaydDesktopUI/1.0"
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: object) -> None:
            return

        def do_GET(self) -> None:
            if self._bridge_path() or self._interactive_path():
                if static_only:
                    self.send_error(404, "The Local API bridge is not served in preview mode.")
                    return
                self._send_method_not_allowed()
                return
            self._serve(head=False)

        def do_HEAD(self) -> None:
            if self._bridge_path() or self._interactive_path():
                if static_only:
                    self.send_error(404, "The Local API bridge is not served in preview mode.")
                    return
                self._send_method_not_allowed()
                return
            self._serve(head=True)

        def do_POST(self) -> None:
            if static_only or not (self._bridge_path() or self._interactive_path()):
                self.send_error(404, "Not found.")
                return
            self._serve_operation()

        def _serve(self, *, head: bool) -> None:
            if not static_only and not self._request_is_allowed():
                self.send_error(403, "This workspace is available on loopback only.")
                return
            target = self._target()
            if target is None:
                self.send_error(404, "Not found.")
                return
            try:
                payload = target.read_bytes()
            except OSError:
                self.send_error(404, "Not found.")
                return
            content_type, _encoding = mimetypes.guess_type(str(target))
            content_type = content_type or "application/octet-stream"
            compressible = _is_compressible(target, content_type, payload)
            content_encoding: str | None = None
            if (
                compressible
                and len(payload) >= _MIN_COMPRESS_BYTES
                and _accepts_gzip(self.headers.get("Accept-Encoding"))
            ):
                compressed = _gzip_payload(payload)
                if len(compressed) < len(payload):
                    payload = compressed
                    content_encoding = "gzip"
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            if content_encoding:
                self.send_header("Content-Encoding", content_encoding)
            if compressible:
                self.send_header("Vary", "Accept-Encoding")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", _cache_control(target))
            self.end_headers()
            if not head:
                self.wfile.write(payload)

        def _serve_operation(self) -> None:
            from api.desktop_app import app_features_response, app_info_response
            from api.desktop_health import health_check_response, ready_check_response
            from api.desktop_workspaces import (
                characters_catalog_response,
                conversation_status_response,
                home_status_response,
                learning_curriculum_response,
                learning_status_response,
                memory_status_response,
                settings_status_response,
                studios_status_response,
            )

            if not self._request_is_allowed() or not self._same_origin():
                self._send_operation(status=403, payload=None)
                return
            content_type = str(self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
            try:
                length = int(str(self.headers.get("Content-Length") or ""))
            except ValueError:
                length = -1
            if content_type != "application/json" or length < 0 or length > 4_096:
                request: object = {}
            else:
                body = self.rfile.read(length)
                try:
                    request = json.loads(body.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
                    request = {}
            path = urlsplit(self.path).path
            if self._interactive_path():
                self._serve_interactive(path=path, request=request)
                return
            if path == HEALTH_ROUTE:
                status, response = health_check_response(request, probe=health_probe)
            elif path == READY_ROUTE:
                status, response = ready_check_response(request, probe=ready_probe)
            elif path == APP_INFO_ROUTE:
                status, response = app_info_response(request, info_provider=app_info_provider)
            elif path == APP_FEATURES_ROUTE:
                status, response = app_features_response(
                    request, features_provider=app_features_provider
                )
            elif path == HOME_STATUS_ROUTE:
                status, response = home_status_response(
                    request, snapshot_provider=runtime_snapshot_provider
                )
            elif path == CONVERSATION_STATUS_ROUTE:
                status, response = conversation_status_response(request)
            elif path == MEMORY_STATUS_ROUTE:
                status, response = memory_status_response(request)
            elif path == LEARNING_STATUS_ROUTE:
                status, response = learning_status_response(request)
            elif path == CHARACTERS_CATALOG_ROUTE:
                status, response = characters_catalog_response(request)
            elif path == STUDIOS_STATUS_ROUTE:
                status, response = studios_status_response(request)
            elif path == SETTINGS_STATUS_ROUTE:
                status, response = settings_status_response(
                    request, snapshot_provider=runtime_snapshot_provider
                )
            elif path == LEARNING_CURRICULUM_ROUTE:
                status, response = learning_curriculum_response(request)
            else:  # The route table is closed; this is defensive only.
                self.send_error(404, "Not found.")
                return
            self._send_operation(status=status, payload=response)

        def _serve_interactive(self, *, path: str, request: object) -> None:
            """Serve one authenticated, state-changing conversation operation.

            The caller is authenticated by the HttpOnly session cookie minted by
            ``chat.new_session``; a missing or forged cookie is refused. The
            origin must be present and exactly this workspace's origin, so a
            different local page cannot drive the session. The runtime fixes the
            owner server-side; no request field can name one.
            """
            from api.interactive_chat import (
                characters_detail_response,
                characters_list_response,
                characters_remember_response,
                characters_runtime_response,
                characters_select_response,
                chat_get_response,
                chat_list_response,
                chat_open_response,
                chat_send_response,
                cookie_header,
                knowledge_ask_response,
                learning_answer_response,
                learning_catalog_response,
                learning_lesson_response,
                learning_progress_response,
                learning_resume_response,
                learning_start_response,
            )

            if interactive is None:
                self.send_error(404, "The interactive conversation is not served here.")
                return
            if not self._interactive_origin_ok():
                self.send_error(403, "The interactive conversation requires this workspace's origin.")
                return
            token = self._cookie_token()
            set_cookie: str | None = None
            if path == CHAT_NEW_SESSION_ROUTE:
                status, response, new_token = chat_open_response(
                    request, interactive, token=""
                )
                if new_token:
                    set_cookie = cookie_header(new_token)
            elif path == CHAT_SEND_MESSAGE_ROUTE:
                status, response = chat_send_response(request, interactive, token=token)
            elif path == CHAT_GET_SESSION_ROUTE:
                status, response = chat_get_response(request, interactive, token=token)
            elif path == CHAT_LIST_SESSIONS_ROUTE:
                status, response = chat_list_response(request, interactive, token=token)
            elif path == CHARACTERS_LIST_AVAILABLE_ROUTE:
                status, response = characters_list_response(request, interactive, token=token)
            elif path == CHARACTERS_SELECT_ROUTE:
                status, response = characters_select_response(request, interactive, token=token)
            elif path == CHARACTERS_RUNTIME_ROUTE:
                status, response = characters_runtime_response(request, interactive, token=token)
            elif path == CHARACTERS_DETAIL_ROUTE:
                status, response = characters_detail_response(request, interactive, token=token)
            elif path == CHARACTERS_REMEMBER_ROUTE:
                status, response = characters_remember_response(request, interactive, token=token)
            elif path == KNOWLEDGE_ASK_ROUTE:
                status, response = knowledge_ask_response(request, interactive, token=token)
            elif path == LEARNING_CATALOG_ROUTE:
                status, response = learning_catalog_response(request, interactive, token=token)
            elif path == LEARNING_LESSON_ROUTE:
                status, response = learning_lesson_response(request, interactive, token=token)
            elif path == LEARNING_START_ROUTE:
                status, response = learning_start_response(request, interactive, token=token)
            elif path == LEARNING_ANSWER_ROUTE:
                status, response = learning_answer_response(request, interactive, token=token)
            elif path == LEARNING_PROGRESS_ROUTE:
                status, response = learning_progress_response(request, interactive, token=token)
            elif path == LEARNING_RESUME_ROUTE:
                status, response = learning_resume_response(request, interactive, token=token)
            else:  # The route table is closed; this is defensive only.
                self.send_error(404, "Not found.")
                return
            self._send_operation(status=status, payload=response, set_cookie=set_cookie)

        def _interactive_path(self) -> bool:
            return urlsplit(self.path).path in INTERACTIVE_ROUTES

        def _interactive_origin_ok(self) -> bool:
            origin = self.headers.get("Origin")
            if not origin:
                return False
            parsed = urlsplit(origin)
            return (
                parsed.scheme in {"http", "https"}
                and parsed.netloc == self.headers.get("Host", "")
                and _loopback_url(self.headers.get("Host", ""))
            )

        def _cookie_token(self) -> str:
            header = str(self.headers.get("Cookie") or "")
            for part in header.split(";"):
                name, _, value = part.strip().partition("=")
                if name == "FAYD_INTERACTIVE_SESSION":
                    return value.strip()
            return ""

        def _send_method_not_allowed(self) -> None:
            self.send_response(405)
            self.send_header("Allow", "POST")
            self.send_header("Content-Length", "0")
            self.send_header("Cache-Control", "no-store")
            self.close_connection = True
            self.end_headers()

        def _send_operation(
            self,
            *,
            status: int,
            payload: dict[str, object] | None,
            set_cookie: str | None = None,
        ) -> None:
            if payload is None:
                self.send_response(status)
                if set_cookie:
                    self.send_header("Set-Cookie", set_cookie)
                self.send_header("Content-Length", "0")
                self.send_header("Cache-Control", "no-store")
                self.close_connection = True
                self.end_headers()
                return
            encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.send_header("Cache-Control", "no-store")
            if set_cookie:
                self.send_header("Set-Cookie", set_cookie)
            self.close_connection = True
            self.end_headers()
            self.wfile.write(encoded)

        def _bridge_path(self) -> bool:
            return urlsplit(self.path).path in BRIDGE_ROUTES

        def _request_is_allowed(self) -> bool:
            host = self.headers.get("Host", "")
            if not _loopback_url(host):
                return False
            origin = self.headers.get("Origin")
            if origin and not _loopback_url(origin, origin=True):
                return False
            forwarded = (
                "Forwarded",
                "X-Forwarded-For",
                "X-Forwarded-Host",
                "X-Forwarded-Proto",
                "X-Real-IP",
            )
            return not any(self.headers.get(header) for header in forwarded)

        def _same_origin(self) -> bool:
            """A browser bridge call must be exactly this workspace's origin.

            A missing Origin is allowed for a local command-line probe; a
            present Origin must name the same loopback host and port, so a
            different local web page cannot drive this route.
            """
            origin = self.headers.get("Origin")
            if not origin:
                return True
            parsed = urlsplit(origin)
            return parsed.scheme in {"http", "https"} and parsed.netloc == self.headers.get("Host", "")

        def _target(self) -> Path | None:
            raw_path = unquote(urlsplit(self.path).path)
            if "\x00" in raw_path:
                return None
            relative = raw_path.lstrip("/") or "index.html"
            target = (resolved_root / relative).resolve()
            if target != resolved_root and resolved_root not in target.parents:
                return None
            if target.is_dir():
                return None
            if target.is_file():
                return target
            if not Path(relative).suffix and (resolved_root / "index.html").is_file():
                return resolved_root / "index.html"
            return None

        def end_headers(self) -> None:
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Content-Security-Policy", _CSP)
            super().end_headers()

    return UiRequestHandler


def _loopback_url(value: str, *, origin: bool = False) -> bool:
    if not value:
        return False
    parsed = urlsplit(value if "://" in value else f"//{value}")
    if origin and parsed.scheme not in {"http", "https"}:
        return False
    return parsed.hostname in LOOPBACK_HOSTS


def _cache_control(target: Path) -> str:
    if target.name == "index.html":
        return "no-store"
    if "/assets/" in target.as_posix():
        return "public, max-age=31536000, immutable"
    return "no-cache"


def _accepts_gzip(value: str | None) -> bool:
    """Return whether the client explicitly accepts gzip (q > 0)."""
    if not value:
        return False
    explicit: float | None = None
    wildcard: float | None = None
    for item in value.split(","):
        parts = [part.strip() for part in item.split(";")]
        coding = parts[0].lower()
        if not coding:
            continue
        quality = 1.0
        for parameter in parts[1:]:
            if parameter.lower().startswith("q="):
                try:
                    quality = float(parameter[2:])
                except ValueError:
                    quality = 0.0
                break
        if coding in {"gzip", "x-gzip"}:
            explicit = quality
        elif coding == "*":
            wildcard = quality
    if explicit is not None:
        return explicit > 0
    return wildcard is not None and wildcard > 0


def _is_compressible(target: Path, content_type: str, payload: bytes) -> bool:
    if payload.startswith(b"\x1f\x8b"):
        return False
    suffix = target.suffix.lower()
    if suffix in _INCOMPRESSIBLE_SUFFIXES:
        return False
    base_type = content_type.split(";", 1)[0].strip().lower()
    return base_type in _COMPRESSIBLE_TYPES or suffix in _COMPRESSIBLE_SUFFIXES


def _gzip_payload(payload: bytes) -> bytes:
    return gzip.compress(payload, compresslevel=_GZIP_LEVEL, mtime=0)


class DesktopUiServer:
    """A loopback-only static server for the generated React workspace.

    ``static_only=True`` is the one documented exception to the loopback bind
    rule: it serves the built bundle on an explicitly named interface for a
    hosted preview and refuses every bridge route, so no Local API, token,
    owner, memory, or character data is reachable through it.
    """

    def __init__(
        self,
        assets: UiAssets | None = None,
        *,
        host: str = DEFAULT_HOST,
        port: int = DEFAULT_PORT,
        health_probe: Callable[[float], Any] | None = None,
        ready_probe: Callable[[float], Any] | None = None,
        app_info_provider: Callable[[], Any] | None = None,
        app_features_provider: Callable[[], Any] | None = None,
        runtime_snapshot_provider: Callable[[], Any] | None = None,
        static_only: bool = False,
        interactive: InteractiveChatRuntime | None = None,
        data_root: Path | None = None,
    ) -> None:
        if host not in {"127.0.0.1", "::1"} and not static_only:
            raise ValueError("The desktop workspace server may bind only to loopback.")
        if not 0 <= port <= 65535:
            raise ValueError("port must be between 0 and 65535")
        bundle = assets or ui_assets()
        if not bundle.ready:
            raise DesktopUiUnavailable(bundle.describe())
        self.assets = bundle
        self.static_only = static_only
        self.interactive = interactive
        if self.interactive is None and not static_only:
            self.interactive = InteractiveChatRuntime(data_root=data_root)
        self._httpd = ThreadingHTTPServer(
            (host, port),
            _handler_for(
                bundle.dist_dir,
                health_probe=health_probe,
                ready_probe=ready_probe,
                app_info_provider=app_info_provider,
                app_features_provider=app_features_provider,
                runtime_snapshot_provider=runtime_snapshot_provider,
                static_only=static_only,
                interactive=self.interactive,
            ),
        )
        self._httpd.daemon_threads = True
        self._thread = threading.Thread(
            target=self._httpd.serve_forever,
            kwargs={"poll_interval": SERVER_POLL_INTERVAL},
            name="fayd-desktop-ui",
            daemon=True,
        )
        self._started = False

    @property
    def running(self) -> bool:
        """True while the serving thread is alive."""
        return self._started and self._thread.is_alive()

    @property
    def host(self) -> str:
        return str(self._httpd.server_address[0])

    @property
    def port(self) -> int:
        return int(self._httpd.server_address[1])

    @property
    def url(self) -> str:
        host = self.host
        if host in WILDCARD_HOSTS:
            host = "127.0.0.1"
        return f"http://{host}:{self.port}/#/home"

    def start(self) -> None:
        """Start serving in a background daemon thread."""
        if not self._started:
            self._thread.start()
            self._started = True

    def wait(self) -> None:
        """Block until the server thread exits."""
        if self._thread.is_alive():
            self._thread.join()

    def stop(self) -> None:
        """Stop the server and release the port."""
        if self._started:
            self._httpd.shutdown()
            self._thread.join(timeout=5)
            self._started = False
        self._httpd.server_close()


def launch_ui(
    *,
    build: bool = False,
    auto_build: bool = True,
    open_browser: bool = True,
    port: int = DEFAULT_PORT,
    ui_dir: Path | None = None,
    runner: Callable[..., subprocess.CompletedProcess[str]] | None = None,
    browser: Callable[[str], bool] | None = None,
    health_probe: Callable[[float], Any] | None = None,
    ready_probe: Callable[[float], Any] | None = None,
    app_info_provider: Callable[[], Any] | None = None,
    app_features_provider: Callable[[], Any] | None = None,
    runtime_snapshot_provider: Callable[[], Any] | None = None,
    runtime: DesktopRuntime | None = None,
    start_local_api: bool = True,
) -> UiLaunch:
    """Build if needed, serve the generated files, and optionally open a browser."""
    assets = ensure_assets(build=build, auto_build=auto_build, ui_dir=ui_dir, runner=runner)
    active_runtime = runtime
    owns_runtime = False
    if active_runtime is None and start_local_api:
        active_runtime = DesktopRuntime()
        owns_runtime = True
    if active_runtime is not None:
        active_runtime.start()
    snapshot_provider = runtime_snapshot_provider
    if snapshot_provider is None and active_runtime is not None:

        def snapshot_provider() -> Any:
            return active_runtime.snapshot().to_primitive()

    try:
        server = DesktopUiServer(
            assets,
            port=port,
            health_probe=health_probe or (active_runtime.health_probe if active_runtime else None),
            ready_probe=ready_probe or (active_runtime.ready_probe if active_runtime else None),
            app_info_provider=app_info_provider,
            app_features_provider=app_features_provider,
            runtime_snapshot_provider=snapshot_provider,
        )
        server.start()
        opened = False
        if open_browser:
            opener = browser or (lambda url: webbrowser.open(url, new=2))
            with best_effort("open the React desktop workspace in a browser"):
                opened = bool(opener(server.url))
    except Exception:
        if owns_runtime and active_runtime is not None:
            active_runtime.stop()
        raise
    return UiLaunch(
        assets=assets,
        server=server,
        url=server.url,
        browser_opened=opened,
        runtime=active_runtime,
        owns_runtime=owns_runtime,
    )


_ACTIVE_LAUNCH: UiLaunch | None = None


def preview_ui(
    *,
    build: bool = False,
    auto_build: bool = True,
    open_browser: bool = True,
    host: str = PREVIEW_HOST,
    port: int = DEFAULT_PORT,
    ui_dir: Path | None = None,
    runner: Callable[..., subprocess.CompletedProcess[str]] | None = None,
    browser: Callable[[str], bool] | None = None,
) -> UiLaunch:
    """Serve the built bundle for a preview, loopback by default.

    This is a *viewing* surface: the built assets are served, the Local API is
    never started, and every bridge route is refused. Live workspace data still
    requires the loopback launcher (:func:`launch_ui`), so a preview cannot widen
    the read-only capability boundary.

    The default interface is loopback, like every other local service. A hosted
    preview passes ``host="0.0.0.0"`` explicitly because a forwarded port cannot
    reach a loopback bind; that opt-in is the caller's decision, never a default.
    """
    assets = ensure_assets(build=build, auto_build=auto_build, ui_dir=ui_dir, runner=runner)
    server = DesktopUiServer(assets, host=host, port=port, static_only=True)
    server.start()
    opened = False
    if open_browser:
        opener = browser or (lambda url: webbrowser.open(url, new=2))
        with best_effort("open the React desktop workspace preview in a browser"):
            opened = bool(opener(server.url))
    return UiLaunch(
        assets=assets,
        server=server,
        url=server.url,
        browser_opened=opened,
        runtime=None,
        owns_runtime=False,
        static_only=True,
    )


def open_in_background(
    *,
    build: bool = False,
    auto_build: bool = True,
    open_browser: bool = True,
    port: int = DEFAULT_PORT,
    ui_dir: Path | None = None,
    runner: Callable[..., subprocess.CompletedProcess[str]] | None = None,
    browser: Callable[[str], bool] | None = None,
    health_probe: Callable[[float], Any] | None = None,
    ready_probe: Callable[[float], Any] | None = None,
    app_info_provider: Callable[[], Any] | None = None,
    app_features_provider: Callable[[], Any] | None = None,
    runtime_snapshot_provider: Callable[[], Any] | None = None,
    runtime: DesktopRuntime | None = None,
    start_local_api: bool = True,
) -> UiLaunch:
    """Open the workspace and return, leaving it served by a daemon thread.

    This is the GUI's entry point. A second request reuses the running server
    rather than starting a second one; the first call owns the process-lifetime
    server and its URL stays valid while the caller lives.
    """
    global _ACTIVE_LAUNCH
    if _ACTIVE_LAUNCH is not None and _ACTIVE_LAUNCH.server.running:
        if open_browser:
            opener = browser or (lambda url: webbrowser.open(url, new=2))
            with best_effort("re-open the React desktop workspace in a browser"):
                opener(_ACTIVE_LAUNCH.url)
        return _ACTIVE_LAUNCH
    if _ACTIVE_LAUNCH is not None:
        _ACTIVE_LAUNCH.stop()
    _ACTIVE_LAUNCH = launch_ui(
        build=build,
        auto_build=auto_build,
        open_browser=open_browser,
        port=port,
        ui_dir=ui_dir,
        runner=runner,
        browser=browser,
        health_probe=health_probe,
        ready_probe=ready_probe,
        app_info_provider=app_info_provider,
        app_features_provider=app_features_provider,
        runtime_snapshot_provider=runtime_snapshot_provider,
        runtime=runtime,
        start_local_api=start_local_api,
    )
    return _ACTIVE_LAUNCH


def stop_background_workspace() -> bool:
    """Stop the workspace server opened by :func:`open_in_background`."""
    global _ACTIVE_LAUNCH
    if _ACTIVE_LAUNCH is None:
        return False
    _ACTIVE_LAUNCH.stop()
    _ACTIVE_LAUNCH = None
    return True


def ui_status() -> dict[str, object]:
    """A JSON-ready status report for the CLI and diagnostics."""
    assets = ui_assets()
    status = assets.as_dict()
    status["mode"] = "react-desktop-workspace"
    status["default_interface"] = "tkinter"
    status["backend_connected"] = True
    status["owner_scoped_connected"] = False
    status["preview"] = {
        "command": PREVIEW_COMMAND,
        "default_host": PREVIEW_HOST,
        "bridge_available": False,
        "note": "A preview serves the built bundle only; every bridge route is refused.",
        "opt_in_host": "0.0.0.0",
    }
    status["connected_operations"] = [
        "health.check",
        "health.ready",
        "app.info",
        "app.features",
        "home.status",
        "conversation.status",
        "memory.status",
        "learning.status",
        "characters.catalog",
        "studios.status",
        "settings.status",
        "learning.curriculum",
    ]
    status["bridge_routes"] = {
        "health.check": HEALTH_ROUTE,
        "health.ready": READY_ROUTE,
        "app.info": APP_INFO_ROUTE,
        "app.features": APP_FEATURES_ROUTE,
        "home.status": HOME_STATUS_ROUTE,
        "conversation.status": CONVERSATION_STATUS_ROUTE,
        "memory.status": MEMORY_STATUS_ROUTE,
        "learning.status": LEARNING_STATUS_ROUTE,
        "characters.catalog": CHARACTERS_CATALOG_ROUTE,
        "studios.status": STUDIOS_STATUS_ROUTE,
        "settings.status": SETTINGS_STATUS_ROUTE,
        "learning.curriculum": LEARNING_CURRICULUM_ROUTE,
    }
    status["withheld_operations"] = {
        "knowledge.search": (
            "excluded by the owner decision D-C (recorded in R7-A0.09); "
            "the route is not registered and the bridge answers 404 for it"
        )
    }
    status["health_operation"] = "health.check"
    status["health_route"] = HEALTH_ROUTE
    status["health_requires_token"] = False
    status["health_owner_scoped"] = False
    status["interactive_chat"] = {
        "available": True,
        "operations": [
            "chat.new_session",
            "chat.send_message",
            "chat.get_session",
            "chat.list_sessions",
            "characters.list_available",
            "characters.select",
            "characters.runtime",
            "characters.detail",
            "characters.remember",
            "knowledge.ask",
            "learning.catalog",
            "learning.lesson",
            "learning.start",
            "learning.answer",
            "learning.progress",
            "learning.resume",
        ],
        "routes": {
            "chat.new_session": CHAT_NEW_SESSION_ROUTE,
            "chat.send_message": CHAT_SEND_MESSAGE_ROUTE,
            "chat.get_session": CHAT_GET_SESSION_ROUTE,
            "chat.list_sessions": CHAT_LIST_SESSIONS_ROUTE,
            "characters.list_available": CHARACTERS_LIST_AVAILABLE_ROUTE,
            "characters.select": CHARACTERS_SELECT_ROUTE,
            "characters.runtime": CHARACTERS_RUNTIME_ROUTE,
            "characters.detail": CHARACTERS_DETAIL_ROUTE,
            "characters.remember": CHARACTERS_REMEMBER_ROUTE,
            "knowledge.ask": KNOWLEDGE_ASK_ROUTE,
            "learning.catalog": LEARNING_CATALOG_ROUTE,
            "learning.lesson": LEARNING_LESSON_ROUTE,
            "learning.start": LEARNING_START_ROUTE,
            "learning.answer": LEARNING_ANSWER_ROUTE,
            "learning.progress": LEARNING_PROGRESS_ROUTE,
            "learning.resume": LEARNING_RESUME_ROUTE,
        },
        "authentication": "HttpOnly same-origin session cookie; React never reads it",
        "owner_policy": "fixed server-side to the project model owner; no owner field",
        "private_owners": "listed as unavailable and refused before a store is opened",
        "state_changing": True,
    }
    status["local_api"] = DesktopRuntime().snapshot().to_primitive()
    return status


def status_text() -> str:
    """The human-readable status the CLI prints."""
    runtime = DesktopRuntime().snapshot()
    return "\n".join(
        [
            "React desktop workspace",
            f"  source : {ui_source_dir()}",
            f"  build  : {ui_dist_dir()}",
            f"  state  : {ui_assets().describe()}",
            f"  launch : {LAUNCH_COMMAND}",
            f"  preview: {PREVIEW_COMMAND} [--host 0.0.0.0] --port <port> (bundle only; loopback by default; the bridge is refused)",
            f"  legacy : {TKINTER_COMMAND} (Tkinter remains the default interface)",
            f"  build  : cd ui && {BUILD_COMMAND}",
            f"  install: cd ui && {INSTALL_COMMAND}",
            "  health : POST /api/health -> local API GET /health (no token, no owner, no memory)",
            "  ready  : POST /api/health/ready -> local API GET /ready (no token, no owner, no memory)",
            "  info   : POST /api/app/info -> version, packaging, Python, offline state",
            "  features: POST /api/app/features -> fixed optional-runtime availability",
            "  home   : POST /api/home/status -> app, Local API, and workspace summaries",
            "  chat   : POST /api/conversation/status -> service availability (no history)",
            "  memory : POST /api/memory/status -> storage and architecture metadata only",
            "  learn  : POST /api/learning/status -> safe learning operations only",
            "  cast   : POST /api/characters/catalog -> public character catalog only",
            "  studio : POST /api/studios/status -> real studio runtime availability",
            "  setting: POST /api/settings/status -> runtime and data availability (no secrets)",
            "  curric : POST /api/learning/curriculum -> authored curriculum counts only",
            "  chat   : POST /api/chat/send_message -> the real Python conversation engine (HttpOnly session cookie; owner fixed server-side)",
            "  cast   : POST /api/characters/list_available -> shareable characters only; private owners are unavailable",
            "  know   : POST /api/knowledge/ask -> a cited grounded answer in a temporary conversation (no corpus passages)",
            "  learn  : POST /api/learning/catalog|lesson|start|answer|progress|resume -> the authored curriculum and a real evaluated activity",
            "  withheld: knowledge.search -> excluded by the owner decision D-C (R7-A0.09); the route is not registered and answers 404",
            "  note   : twelve read-only operations plus sixteen authenticated interactive operations are connected; public character memory and learning use the fixed server-side owner, while caller-selected owners, private owners, and raw corpus search remain gated.",
            f"  local API: {runtime.state} ({runtime.detail})",
        ]
    )


def status_json() -> str:
    """The JSON status report, formatted for a terminal."""
    return json.dumps(ui_status(), indent=2, sort_keys=True)
