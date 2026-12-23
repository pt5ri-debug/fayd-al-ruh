"""The loopback-only HTTP service over the Unified Memory API.

Every memory operation is delegated to :class:`core.memory_api.MemorySession`.
The handler never imports a database, a JSON store, or a memory manager, and it
never resolves a storage path itself. Authorization is the existing
:mod:`core.learning_isolation` policy inside the session; the HTTP layer only
authenticates the actor and shapes the request/response.
"""

from __future__ import annotations

import logging
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

from core.character_identity import all_identities
from core.learning_audit import (
    EVENT_API_AUTH,
    EVENT_API_ERROR,
    EVENT_API_LIFECYCLE,
    LearningAudit,
    default_audit,
)
from core.learning_isolation import (
    MAIN_MODEL_OWNER,
    PRIVATE_OWNERS,
    LearningAccessError,
)
from core.memory_api import MemoryConflictError, MemorySession, open_session
from core.memory_contracts import CONTRACT_VERSION, ContractError, record_payload
from core.memory_record import SOURCES, VERIFICATIONS, MemoryKind, MemoryRecord
from core.offline import NetworkDisabled, is_loopback_host
from core.trusted_identity_bootstrap import bootstrap_trusted_service

from api.authentication import TokenStore, parse_bearer_header
from api.config import ApiConfig
from api.request_validation import (
    as_datetime,
    check_contract_version,
    optional_number,
    optional_string,
    parse_json_object,
    query_int,
    query_values,
    relation_list,
    require_string,
    string_list,
    validate_promotion_payload,
    validate_query_payload,
    validate_record_id,
    validate_record_payload,
)
from api.response import (
    CONTENT_TYPE_JSON,
    ApiError,
    authentication_error,
    json_bytes,
)
from api.router import Router

_LOGGER = logging.getLogger("fayd.local_api")
_SERVICE_NAME = "fayd-al-ruh-local-api"
_SERVER_VERSION = "FaydLocalAPI/1.0"


class _ApiHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address: tuple[str, int], handler: type[BaseHTTPRequestHandler], *, api: LocalApiServer) -> None:
        self.api = api
        super().__init__(address, handler)


class _ApiHTTPServerV6(_ApiHTTPServer):
    address_family = socket.AF_INET6


class LocalApiServer:
    """One explicitly started, explicitly stopped local HTTP service."""

    def __init__(
        self,
        config: ApiConfig | None = None,
        *,
        token_store: TokenStore | None = None,
        session: MemorySession | None = None,
        audit: LearningAudit | None = None,
    ) -> None:
        self.config = config or ApiConfig()
        if session is not None and session.actor != self.config.actor:
            raise ValueError("The injected session actor does not match the API configuration.")
        self._session = session
        self._owns_session = session is None
        self._audit = audit
        self._token_store = token_store or TokenStore(
            self.config.token_file, actor=self.config.actor
        )
        self._httpd: _ApiHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self._token: Any = None
        self._lock = threading.Lock()
        self.router = Router()
        self.logger = _LOGGER

    @property
    def token_store(self) -> TokenStore:
        return self._token_store

    @property
    def session(self) -> MemorySession | None:
        return self._session

    @property
    def token(self) -> str:
        """The raw token for the local launcher/UI; never logged or serialised."""
        return self._token_store.load_or_create().token

    @property
    def port(self) -> int:
        if self._httpd is None:
            return self.config.port
        return int(self._httpd.server_address[1])

    @property
    def address(self) -> tuple[str, int]:
        return (self.config.host, self.port)

    @property
    def url(self) -> str:
        host = f"[{self.config.host}]" if ":" in self.config.host else self.config.host
        return f"http://{host}:{self.port}"

    @property
    def running(self) -> bool:
        """Whether the HTTP thread is alive, not merely whether a socket exists."""
        return self.thread_alive

    @property
    def thread_alive(self) -> bool:
        thread = self._thread
        return self._httpd is not None and thread is not None and thread.is_alive()

    def start(self) -> LocalApiServer:
        """Bind the loopback socket and serve on a daemon thread.

        A failure after the session or socket was created is cleaned up here, so
        a caller never sees a half-started server whose status says ``running``
        while nothing is listening.
        """
        with self._lock:
            if self._httpd is not None:
                if self.thread_alive:
                    return self
                try:
                    self._httpd.server_close()
                except OSError:
                    pass
                self._close_owned_session()
                self._httpd = None
                self._thread = None
            httpd: _ApiHTTPServer | None = None
            try:
                token = self._token_store.load_or_create()
                self._token = token
                if self._session is None:
                    audit = self._audit
                    if audit is None:
                        if self.config.data_root is None:
                            audit = default_audit()
                        else:
                            audit = LearningAudit(
                                Path(self.config.data_root)
                                / "learning"
                                / MAIN_MODEL_OWNER
                                / "audit"
                            )
                    self._session = open_session(
                        self.config.actor,
                        data_root=self.config.data_root,
                        audit=audit,
                        authority=bootstrap_trusted_service(
                            "local-api",
                            # The local API is a public-owner service. It may not
                            # issue a private capability; Natasha belongs to the
                            # future Companion Service / Broker boundary.
                            allowed_private_actors=(),
                        ).issue(self.config.actor, source="local-api-token"),
                    )
                    self._owns_session = True
                    _ = self._session.memory
                server_class = _ApiHTTPServerV6 if ":" in self.config.host else _ApiHTTPServer
                httpd = server_class(self.config.bind_address, _LocalApiHandler, api=self)
                self._httpd = httpd
                self._thread = threading.Thread(
                    target=httpd.serve_forever,
                    name="fayd-local-api",
                    daemon=True,
                )
                self._thread.start()
            except Exception:
                if httpd is not None:
                    try:
                        httpd.server_close()
                    except OSError:
                        pass
                self._httpd = None
                self._thread = None
                self._close_owned_session()
                raise
            self._log(EVENT_API_LIFECYCLE, "local api started")
            return self

    def serve_forever(self) -> None:
        """Start and block until :meth:`stop` is called."""
        self.start()
        thread = self._thread
        if thread is not None:
            thread.join()

    def stop(self) -> None:
        """Stop serving, close the socket, and release an owned session."""
        with self._lock:
            httpd = self._httpd
            thread = self._thread
            if httpd is not None:
                if thread is not None and thread.is_alive():
                    httpd.shutdown()
                httpd.server_close()
                if thread is not None and thread is not threading.current_thread():
                    thread.join(timeout=5)
                self._httpd = None
                self._thread = None
                self._log(EVENT_API_LIFECYCLE, "local api stopped")
            self._close_owned_session()

    def _close_owned_session(self) -> None:
        if self._owns_session and self._session is not None:
            self._session.close()
            self._session = None

    def _log(self, kind: str, detail: str, *, actor: str | None = None) -> None:
        session = self._session
        audit = session.audit if session is not None else self._audit
        if audit is None:
            return
        audit.log(
            kind,
            actor=actor or self.config.actor,
            owner=self.config.actor,
            detail=detail,
        )

    def _log_error(self, error: BaseException) -> None:
        self._log(EVENT_API_ERROR, f"{type(error).__name__} while serving a request")


class _LocalApiHandler(BaseHTTPRequestHandler):
    server_version = _SERVER_VERSION
    sys_version = ""
    protocol_version = "HTTP/1.1"

    @property
    def api(self) -> LocalApiServer:
        return self.server.api  # type: ignore[attr-defined]

    def setup(self) -> None:
        super().setup()
        self.connection.settimeout(self.api.config.request_timeout)

    def log_request(self, code: int | str = "-", size: int | str = "-") -> None:
        path = urlsplit(self.path).path
        self.api.logger.info("%s %s -> %s", self.command, path, code)

    def log_error(self, format: str, *args: Any) -> None:
        self.api.logger.warning("request error: %s", format % args)

    def do_GET(self) -> None:
        self._dispatch()

    def do_POST(self) -> None:
        self._dispatch()

    def do_PATCH(self) -> None:
        self._dispatch()

    def do_DELETE(self) -> None:
        self._dispatch()

    def do_OPTIONS(self) -> None:
        self._dispatch()

    def do_HEAD(self) -> None:
        self._dispatch()

    def _dispatch(self) -> None:
        try:
            self._validate_connection()
            split = urlsplit(self.path)
            if split.scheme or split.netloc:
                raise ApiError(400, "VALIDATION_FAILED", "The request target is not valid.")
            path = unquote(split.path)
            if self._unsafe_path(path):
                raise ApiError(400, "VALIDATION_FAILED", "The request path is not valid.")
            match = self.api.router.match(self.command, path)
            if match is None:
                methods = self.api.router.allowed_methods(path)
                if methods:
                    raise ApiError(
                        405,
                        "VALIDATION_FAILED",
                        "The method is not allowed for this resource.",
                        headers={"Allow": ", ".join(methods)},
                    )
                raise ApiError(404, "MEMORY_NOT_FOUND", "The requested resource was not found.")
            if match.route.auth_required:
                self._authenticate()
            handler = getattr(self, f"_handle_{match.route.handler}", None)
            if handler is None:
                raise ApiError(404, "MEMORY_NOT_FOUND", "The requested resource was not found.")
            handler(match.params, split.query)
        except ApiError as error:
            self._send_error(error)
        except LearningAccessError:
            self._send_error(
                ApiError(403, "MEMORY_DENIED", "This operation is not permitted.")
            )
        except ContractError:
            self._send_error(
                ApiError(
                    422,
                    "VALIDATION_FAILED",
                    "The payload does not satisfy its versioned contract.",
                )
            )
        except MemoryConflictError:
            self._send_error(
                ApiError(409, "MEMORY_DUPLICATE", "A record with this id already exists.")
            )
        except ValueError:
            self._send_error(
                ApiError(422, "VALIDATION_FAILED", "The request could not be accepted.")
            )
        except KeyError:
            self._send_error(
                ApiError(404, "MEMORY_NOT_FOUND", "The requested record was not found.")
            )
        except NetworkDisabled:
            self._send_error(
                ApiError(503, "OFFLINE_BLOCKED", "The offline guard refused the operation.")
            )
        except Exception as error:  # the boundary must never leak a traceback
            self.api._log_error(error)
            if isinstance(error, OSError) or type(error).__module__.startswith("sqlite3"):
                self._send_error(
                    ApiError(503, "INTERNAL_ERROR", "The memory service is unavailable.")
                )
            else:
                self._send_error(
                    ApiError(500, "INTERNAL_ERROR", "An unexpected error occurred.")
                )

    @staticmethod
    def _unsafe_path(path: str) -> bool:
        if not path.startswith("/") or "\\" in path or "\x00" in path:
            return True
        return any(part in {".", ".."} for part in path.split("/"))

    def _validate_connection(self) -> None:
        host_values = self.headers.get_all("Host") or []
        if len(host_values) != 1:
            raise ApiError(400, "VALIDATION_FAILED", "The Host header is required.")
        host = str(host_values[0] or "").strip()
        try:
            parsed_host = urlsplit("//" + host)
            hostname = parsed_host.hostname
            host_port = parsed_host.port
        except ValueError as error:
            raise ApiError(400, "VALIDATION_FAILED", "The Host header is not valid.") from error
        if not hostname or not is_loopback_host(hostname):
            raise ApiError(400, "VALIDATION_FAILED", "The Host header must name loopback.")
        if parsed_host.path not in ("", "/"):
            raise ApiError(400, "VALIDATION_FAILED", "The Host header is not valid.")
        if host_port is not None and host_port != self.api.port:
            raise ApiError(400, "VALIDATION_FAILED", "The Host header names the wrong port.")
        if any(
            self.headers.get(name)
            for name in (
                "Forwarded",
                "X-Forwarded-For",
                "X-Forwarded-Host",
                "X-Forwarded-Proto",
                "X-Real-IP",
            )
        ):
            raise ApiError(400, "VALIDATION_FAILED", "Forwarded requests are not accepted.")
        origin = self.headers.get("Origin")
        if origin:
            if origin == "null":
                raise ApiError(400, "VALIDATION_FAILED", "A null Origin is not accepted.")
            try:
                parsed_origin = urlsplit(origin)
            except ValueError as error:
                raise ApiError(400, "VALIDATION_FAILED", "The Origin header is not valid.") from error
            if not parsed_origin.hostname or not is_loopback_host(parsed_origin.hostname):
                raise ApiError(400, "VALIDATION_FAILED", "The Origin must name loopback.")

    def _authenticate(self) -> None:
        values = self.headers.get_all("Authorization") or []
        token = parse_bearer_header(values)
        actor = self.api.token_store.verify(token) if token else None
        session = self.api.session
        if actor is None or session is None or actor != session.actor:
            self.api._log(EVENT_API_AUTH, "bearer token rejected", actor="anonymous")
            raise authentication_error()
        self.api._log(EVENT_API_AUTH, "bearer token accepted", actor=actor)

    def _read_json(self) -> dict[str, Any]:
        if self.headers.get("Transfer-Encoding"):
            raise ApiError(400, "VALIDATION_FAILED", "Chunked requests are not accepted.")
        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            raise ApiError(400, "VALIDATION_FAILED", "A Content-Length header is required.")
        try:
            length = int(raw_length, 10)
        except ValueError as error:
            raise ApiError(400, "VALIDATION_FAILED", "Content-Length is not valid.") from error
        if length <= 0:
            raise ApiError(400, "VALIDATION_FAILED", "A non-empty JSON body is required.")
        if length > self.api.config.max_body_bytes:
            raise ApiError(400, "VALIDATION_FAILED", "The request body is too large.")
        content_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
        if content_type != "application/json":
            raise ApiError(400, "VALIDATION_FAILED", "Content-Type must be application/json.")
        raw = self.rfile.read(length)
        if len(raw) != length:
            raise ApiError(400, "VALIDATION_FAILED", "The request body was truncated.")
        return parse_json_object(raw)

    def _no_body(self) -> None:
        if self.headers.get("Transfer-Encoding"):
            raise ApiError(400, "VALIDATION_FAILED", "Chunked requests are not accepted.")
        raw_length = self.headers.get("Content-Length")
        if raw_length not in (None, "0", ""):
            raise ApiError(400, "VALIDATION_FAILED", "This request does not accept a body.")

    def _send_error(self, error: ApiError) -> None:
        self._send_json(error.payload(), status=error.status, headers=error.headers)

    def _send_json(
        self,
        payload: Any,
        *,
        status: int = 200,
        headers: dict[str, str] | None = None,
    ) -> None:
        try:
            body = json_bytes(payload)
        except (TypeError, ValueError):
            status = 500
            body = json_bytes(
                ApiError(500, "INTERNAL_ERROR", "An unexpected error occurred.").payload()
            )
        if len(body) > self.api.config.max_response_bytes:
            status = 500
            body = json_bytes(
                ApiError(500, "INTERNAL_ERROR", "The response is too large.").payload()
            )
        self.send_response(status)
        self.send_header("Content-Type", CONTENT_TYPE_JSON)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Connection", "close")
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)
        self.close_connection = True

    # -- handlers ---------------------------------------------------------
    def _handle_health(self, params: dict[str, str], query: str) -> None:
        del params
        query_values(query, allowed=set())
        self._send_json(
            {
                "status": "ok",
                "service": _SERVICE_NAME,
                "contract_version": CONTRACT_VERSION,
            }
        )

    def _handle_ready(self, params: dict[str, str], query: str) -> None:
        del params
        query_values(query, allowed=set())
        session = self.api.session
        try:
            if session is None:
                raise RuntimeError("the session is not initialized")
            _ = session.memory
        except Exception as error:
            self.api._log_error(error)
            self._send_json(
                {
                    "status": "unavailable",
                    "service": _SERVICE_NAME,
                    "contract_version": CONTRACT_VERSION,
                },
                status=503,
            )
            return
        self._send_json(
            {
                "status": "ready",
                "service": _SERVICE_NAME,
                "contract_version": CONTRACT_VERSION,
            }
        )

    def _handle_characters(self, params: dict[str, str], query: str) -> None:
        del params
        query_values(query, allowed=set())
        identities = []
        for identity in all_identities():
            payload = {
                "contract_version": CONTRACT_VERSION,
                "owner": identity.owner,
                "mouth": identity.mouth,
                "name": identity.name,
                "role": identity.role,
                "private": identity.private,
            }
            _validate_internal("CharacterIdentity.v1", payload)
            identities.append(payload)
        self._send_json(identities)

    def _handle_audit(self, params: dict[str, str], query: str) -> None:
        del params
        values = query_values(query, allowed={"limit"})
        limit = query_int(values, "limit", default=50, minimum=1, maximum=200)
        session = self._require_session()
        events = []
        for event in session.audit_events(limit=limit):
            payload = event.to_primitive()
            if event.owner in PRIVATE_OWNERS and self.api.config.actor != event.owner:
                # A private owner's record id and detail are not exposed to another
                # actor; the event kind, actor, owner, and time still show that an
                # act happened, so the audit trail is not lost.
                payload["record_id"] = ""
                payload["detail"] = "activity in a private store"
            payload["contract_version"] = CONTRACT_VERSION
            _validate_internal("AuditEvent.v1", payload)
            events.append(payload)
        self._send_json(events)

    def _handle_recall(self, params: dict[str, str], query: str) -> None:
        del params
        query_values(query, allowed=set())
        body = self._read_json()
        payload = validate_query_payload(body)
        result = self._require_session().recall_contract(payload)
        self._send_json(result)

    def _handle_remember(self, params: dict[str, str], query: str) -> None:
        del params
        query_values(query, allowed=set())
        body = self._read_json()
        check_contract_version(body)
        session = self._require_session()
        if "record_id" in body:
            payload = validate_record_payload(body)
            record = MemoryRecord.from_primitive(payload)
            if session.get(record.record_id, owner=record.owner) is not None:
                raise ApiError(409, "MEMORY_DUPLICATE", "A record with this id already exists.")
            saved = session.remember_contract(payload)
        else:
            saved = self._remember_minimal(body, session)
        self._send_json(record_payload(saved), status=201)

    def _remember_minimal(self, body: dict[str, Any], session: MemorySession) -> MemoryRecord:
        allowed = {
            "contract_version",
            "owner",
            "kind",
            "content",
            "summary",
            "source",
            "source_reference",
            "confidence",
            "importance",
            "valid_from",
            "valid_until",
            "entities",
            "relations",
            "evidence_ids",
            "task_refs",
            "tags",
            "metadata",
        }
        unknown = set(body) - allowed
        if unknown:
            raise ApiError(422, "VALIDATION_FAILED", "The create payload has an unsupported field.")
        content = require_string(body, "content")
        kind_value = body.get("kind", MemoryKind.EPISODIC.value)
        if not isinstance(kind_value, str):
            raise ApiError(422, "VALIDATION_FAILED", "kind must be a string.")
        try:
            kind = MemoryKind(kind_value)
        except ValueError as error:
            raise ApiError(422, "VALIDATION_FAILED", "kind is not a supported memory kind.") from error
        source = optional_string(body, "source", "system")
        if source not in SOURCES:
            raise ApiError(422, "VALIDATION_FAILED", "source is not a supported memory source.")
        metadata = body.get("metadata", {})
        if not isinstance(metadata, dict):
            raise ApiError(422, "VALIDATION_FAILED", "metadata must be an object.")
        return session.remember(
            content,
            owner=optional_string(body, "owner", session.actor),
            kind=kind,
            summary=optional_string(body, "summary"),
            source=source,
            source_reference=optional_string(body, "source_reference"),
            confidence=optional_number(body, "confidence", 0.5),
            importance=optional_number(body, "importance", 0.5),
            valid_from=as_datetime(body.get("valid_from"), "valid_from"),
            valid_until=as_datetime(body.get("valid_until"), "valid_until"),
            entities=string_list(body, "entities"),
            relations=relation_list(body, "relations"),
            evidence_ids=string_list(body, "evidence_ids"),
            task_refs=string_list(body, "task_refs"),
            tags=string_list(body, "tags"),
            metadata=metadata,
        )

    def _handle_get_record(self, params: dict[str, str], query: str) -> None:
        record_id = validate_record_id(params.get("record_id", ""))
        values = query_values(query, allowed={"owner"})
        owner = values.get("owner") or None
        record = self._require_session().get(record_id, owner=owner)
        if record is None:
            raise ApiError(404, "MEMORY_NOT_FOUND", "The requested record was not found.")
        self._send_json(record_payload(record))

    def _handle_update_record(self, params: dict[str, str], query: str) -> None:
        record_id = validate_record_id(params.get("record_id", ""))
        query_values(query, allowed=set())
        body = self._read_json()
        check_contract_version(body)
        allowed = {"contract_version", "owner", "content", "reason", "confidence", "verification"}
        if set(body) - allowed:
            raise ApiError(422, "VALIDATION_FAILED", "The update payload has an unsupported field.")
        content = require_string(body, "content")
        verification = optional_string(body, "verification", "provisional")
        if verification not in VERIFICATIONS:
            raise ApiError(422, "VALIDATION_FAILED", "verification is not supported.")
        confidence = body.get("confidence")
        if confidence is not None:
            confidence = optional_number(body, "confidence", 0.5)
        owner = optional_string(body, "owner", self.api.config.actor)
        session = self._require_session()
        report = session.correct(
            record_id,
            content,
            owner=owner,
            reason=optional_string(body, "reason"),
            confidence=confidence,
            verification=verification,
        )
        if not report.changed or not report.record_ids:
            raise ApiError(404, "MEMORY_NOT_FOUND", "The requested record was not found.")
        updated = session.get(report.record_ids[-1], owner=owner)
        if updated is None:
            raise ApiError(404, "MEMORY_NOT_FOUND", "The corrected record could not be read.")
        self._send_json(record_payload(updated))

    def _handle_archive_record(self, params: dict[str, str], query: str) -> None:
        record_id = validate_record_id(params.get("record_id", ""))
        query_values(query, allowed=set())
        self._no_body()
        session = self._require_session()
        report = session.archive(record_id)
        if not report.changed and not report.message.startswith("already archived"):
            raise ApiError(404, "MEMORY_NOT_FOUND", "The requested record was not found.")
        archived = session.get(record_id)
        if archived is None:
            raise ApiError(404, "MEMORY_NOT_FOUND", "The archived record could not be read.")
        self._send_json(record_payload(archived))

    def _handle_promote(self, params: dict[str, str], query: str) -> None:
        del params
        query_values(query, allowed=set())
        body = self._read_json()
        payload = validate_promotion_payload(body)
        result = self._require_session().promote_contract(payload)
        self._send_json(result)

    def _require_session(self) -> MemorySession:
        session = self.api.session
        if session is None:
            raise ApiError(503, "INTERNAL_ERROR", "The memory service is unavailable.")
        return session


def _validate_internal(contract: str, payload: dict[str, Any]) -> None:
    """Validate a server-built payload; a failure is an internal error, not a 4xx."""
    from core.memory_contracts import validate_contract

    try:
        validate_contract(contract, payload)
    except ContractError as error:
        raise ApiError(500, "INTERNAL_ERROR", "The service produced an invalid response.") from error


__all__ = ["LocalApiServer"]
