# Phase 4A — Local API Integration & Security Foundation

**Status:** Implemented and tested.
**Date:** 2026-12-18
**Baseline:** `main` @ `097ae03`
**Authority:** `docs/architecture/PHASE_3M_OWNER_DECISIONS.md` (D01–D10),
`docs/architecture/PHASE_1A_OWNER_DECISIONS.md` (D11–D18), and the Phase 4A task.

> Phase 4A implements only the Python local API. It does not implement Rust,
> TypeScript, Kotlin, a cloud service, file upload/download, arbitrary SQL, shell
> execution, Python evaluation, or filesystem browsing.

---

## 1. Architecture and request lifecycle

```
Client / future UI
        |
        v
Local HTTP API (api/server.py, api/router.py)
        |
        v
Authentication (bearer token -> actor) + strict request validation
        |
        v
MemorySession (core/memory_api.py)
        |
        v
MemoryStoreRegistry -> PersonalityMemoryRegistry -> existing stores
```

The HTTP layer is deliberately thin. It imports `core.memory_api`, never a
database, JSON store, or memory manager. Every memory operation is delegated to
the `MemorySession` created server-side. Authorization is the existing
`core.learning_isolation.decide` policy inside the session; the HTTP layer does
not implement a second owner policy.

A protected request follows this order:

1. Reject a non-loopback `Host`, a non-loopback `Origin`, a forwarded request,
   an invalid path, or an unsupported method.
2. Authenticate `Authorization: Bearer <token>`; the token maps to one actor on
   the server.
3. Read and strictly parse the JSON body (bounded, UTF-8, no duplicate keys).
4. Validate the versioned contract (`contract_version` is exact `1.0`).
5. Resolve the server-side `MemorySession` (never from the payload).
6. Pass the target `owner` only as a requested target.
7. Execute through the Unified Memory API.
8. Return a contract-shaped response; the existing audit records the operation.

The server is not started on import. A caller must construct
`LocalApiServer(...)` and call `start()`.

### Audit endpoint safeguards

`GET /v1/audit` is authenticated by the same bearer token as every memory
endpoint. The actor is the token's server-side binding; the query accepts only
`limit` (1..200), so a client cannot choose an arbitrary audit owner or actor.
`MemorySession.audit_events` returns the actor's own events (or, for the main
model, the events it is authorized to see). A private owner's `record_id` and
`detail` are redacted before the response leaves the server; the event kind,
actor, owner, and timestamp remain so the trail is not lost. Audit responses
contain no token, secret, query text, or memory content, and are bounded by the
same response-size limit as every other endpoint.

---

## 2. Implemented endpoints

| Method | Path | Auth | Behavior |
|---|---|---|---|
| `GET` | `/health` | No | Service metadata only. |
| `GET` | `/ready` | No | Confirms the session can read its own store. |
| `POST` | `/v1/memory/recall` | Yes | `MemoryQuery.v1` -> `MemorySearchResult.v1`. |
| `POST` | `/v1/memory/search` | Yes | Alias of recall. |
| `POST` | `/v1/memory/remember` | Yes | Full `MemoryRecord.v1` or the documented create payload. |
| `POST` | `/v1/memory/promote` | Yes | `MemoryPromotionRequest.v1` -> `MemoryPromotionResult.v1`. |
| `GET` | `/v1/memory/{record_id}` | Yes | Read one record; optional `?owner=` target. |
| `PATCH` | `/v1/memory/{record_id}` | Yes | Correct a record: a new superseding record; the original is kept. |
| `DELETE` | `/v1/memory/{record_id}` | Yes | Archive (soft delete); the record is kept and excluded from default reads. |
| `GET` | `/v1/characters` | Yes | Identity metadata only, never memory content. |
| `GET` | `/v1/audit` | Yes | Bounded audit metadata, `?limit=1..200`; scoped to the actor. |

There is no promotion-inspection endpoint because the existing API does not
store a promotion receipt beyond the returned outcome and the audit event.
There is no hard-delete endpoint because the existing API archives rather than
deletes.

---

## 3. Authentication and token provisioning

- `api/authentication.py` generates a token with `secrets.token_urlsafe(32)`.
- The token is written to `data/local_api/token.json` by default
  (`FAYD_DATA_DIR` aware), or to `ApiConfig.token_path` when a caller supplies
  one.
- On POSIX the file is `0600` and the directory `0700`; the file is created with
  `O_EXCL` and `0600`. On Windows the stdlib cannot set POSIX mode bits, so the
  file inherits the user's profile ACL; this is documented as a limitation.
- The token file contains the raw token because a local UI must be able to
  reconnect after a restart. It is never committed, never logged, and never
  returned by an endpoint. The Phase 4B application client obtains the token by
  reading this owner-only file directly; no HTTP token endpoint exists.
- The token is bound to one actor. A token file that names a different actor is
  refused rather than reused.
- `hmac.compare_digest` performs the comparison.
- A missing or invalid token receives a generic `401`; it does not reveal whether
  an owner or record exists.
- The client cannot send an actor field to change identity. An unknown `actor`
  field is rejected as an unsupported field.

`LocalApiServer.token` exposes the raw token to the local launcher for
provisioning. It is not serialised, audited, or logged.

---

## 4. Loopback binding

`ApiConfig` accepts only a literal loopback IP (`127.0.0.1` or `::1`). A hostname
is refused deliberately, because resolving one could produce a LAN or public
address. `0.0.0.0`, a LAN address, a public address, and `localhost` are refused
as bind hosts.

At request time the server also checks:

- exactly one `Host` header, naming loopback and the actual port;
- an `Origin`, when present, naming loopback (a `null` origin is refused);
- no `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Host`, `X-Forwarded-Proto`, or `X-Real-IP` header.

No CORS headers are emitted. `OPTIONS` is method-not-allowed.

---

## 5. Offline operation

The service opens no external connection. `http.server` binds loopback only and
the memory path is local. It works when `FAYD_OFFLINE=1`; the project's guard
permits loopback while blocking external hosts. The test
`test_offline_mode_allows_loopback` installs the guard, starts the service, and
reads `/health`.

---

## 6. Session creation and actor identity

`LocalApiServer.start()` builds `MemorySession` with
`core.memory_api.open_session(config.actor, data_root=..., audit=...)`. The
session actor is fixed at construction. `ApiConfig` normalizes the mouth
vocabulary (`sources` -> `jarvis`, `model` -> `fayd_al_ruh`) before the session
is built. The HTTP payload's `owner` is only the target.

A client cannot manufacture a `MemorySession`: no session object, owner token, or
actor identity is accepted from a request. The server's session is the only one
used.

---

## 7. Authorization flow

Every read, search, write, correction, archive, and promotion reaches
`core.learning_isolation.decide` through `MemorySession`:

- a persona reads and writes only its own memory;
- persona-to-persona access is denied;
- the main model reads its own memory and approved shareable personas;
- Natasha is refused before any path is resolved;
- an unknown owner is refused;
- a write may target only the actor's own store;
- a permitted cross-owner read is a read-only facade, so it cannot write or even
  bump the other owner's access count;
- promotion uses `core.memory_promotion`, requires evidence, and never
  auto-verifies.

The HTTP layer maps a refusal to `403 MEMORY_DENIED` with a generic message and
does not name the private target.

---

## 8. Error mappings

The six D18 mappings are used for semantic errors:

| Status | Code | Meaning |
|---|---|---|
| `400` | `VALIDATION_FAILED` | Malformed request, malformed JSON, bad query, oversized body, bad method/path. |
| `403` | `MEMORY_DENIED` | The isolation or promotion policy refused the operation. |
| `404` | `MEMORY_NOT_FOUND` | Unknown record or resource. |
| `409` | `MEMORY_DUPLICATE` | A create used an existing record id. |
| `422` | `VALIDATION_FAILED` / `UNSUPPORTED_CONTRACT_VERSION` | Contract validation failure or an unsupported version. |
| `503` | `OFFLINE_BLOCKED` / `INTERNAL_ERROR` | Offline refusal or an unavailable memory service. |

Authentication is documented separately: `401` uses the `Error.v1` envelope with
`MEMORY_DENIED` and `details.reason = "authentication_required"`, plus
`WWW-Authenticate: Bearer realm="fayd-local-api"`. `405` is used for method
validation. Neither changes the six D18 mappings. Unexpected failures return
`500 INTERNAL_ERROR` with no exception message, traceback, path, token, or
memory content.

---

## 9. Audit behavior

The existing `LearningAudit` is used; there is no second audit store. The API
adds three operational kinds to the documented string vocabulary:

| Kind | Use |
|---|---|
| `api_auth` | Token accepted or rejected; never the token. |
| `api_lifecycle` | Service started or stopped. |
| `api_error` | An operational failure class; never its message or payload. |

Memory operations continue to use `memory_access`, `memory_search`,
`memory_mutation`, and `memory_promotion`. Denied reads are recorded as `denied`
by the existing session/policy path. Audit `detail` contains only operational
metadata; no memory content, query text, bearer token, or private companion
content is written.

---

## 10. Configuration

```python
from api import ApiConfig, LocalApiServer

config = ApiConfig(
    host="127.0.0.1",       # literal loopback only
    port=8765,              # 0 selects an ephemeral port
    actor="fayd_al_ruh",    # fixed server-side identity
    data_root=None,         # None uses the project's data folder
    max_body_bytes=1_048_576,
    max_response_bytes=8_388_608,
    request_timeout=30.0,
)
server = LocalApiServer(config)
```

`ApiConfig.token_file` resolves to `<data_root>/local_api/token.json` when a
data root is supplied, otherwise `core.paths.local_api_dir()/token.json`.

---

## 11. Start and stop

```python
server = LocalApiServer(ApiConfig()).start()
print(server.url)
# ... client uses server.token as the bearer token ...
server.stop()
```

`start()` is non-blocking and runs a daemon thread; `serve_forever()` starts and
blocks until `stop()`. `stop()` calls `shutdown()`, `server_close()`, and joins
the serving thread. Constructing `LocalApiServer` does not bind a socket, and
importing `api` does not start anything.

---

## 12. Security limitations

- `http.server` is a small standard-library server, not a hardened production
  gateway. It is acceptable for loopback use only.
- TLS is not implemented; traffic is loopback-only.
- The token is stored in a private file, not in an OS keychain. On Windows the
  file inherits the user's profile ACL rather than POSIX `0600`.
- No CORS is enabled. A browser UI on another loopback port cannot read the API
  until a future phase adds a deliberate, narrow CORS policy.
- The service exposes identity metadata (including Natasha's `private` flag) to
  an authenticated actor; it never exposes memory content through that endpoint.
- Encryption at rest remains deferred (D06); memory files and backups are
  protected by OS permissions only.
- There is no rate limiting or per-request CPU budget beyond body/response/time
  bounds. The service is local and single-user by design.
- There is no hard-delete endpoint; `DELETE` archives.

---

## 13. Tests

```bash
python -m pytest -q tests/test_local_api.py
python -m pytest -q tests/test_memory_contracts.py tests/test_memory_api.py
python tools/validate_contracts.py
python -m ruff check .
python -m mypy
python -m evaluation
```

The dedicated tests cover loopback binding, non-loopback refusal, no startup on
import, start/stop, health/readiness, valid/missing/invalid tokens, constant-time
comparison use, token file permissions, no token logging, actor identity,
same-owner CRUD, cross-owner denial, Natasha privacy, shareable-persona reads,
unknown owners, denied requests not resolving protected paths, promotion through
the existing gate, audit metadata, request size, malformed JSON, unsupported
contract versions, Host/Origin/forwarded rejection, method/path validation, CORS
absence, offline operation, and the absence of storage imports in the HTTP layer.

---

## 14. Language boundaries (design only)

| Language | Owns | Must not do |
|---|---|---|
| Python | Memory orchestration, domain rules, access control, cognitive decisions, the local API. | Delegate authorization to a client or a native component. |
| Rust | Optional indexing/search/parallel processing later, behind the Python boundary. | Duplicate ownership rules, bypass Python authorization, or own a database the Python layer cannot govern. |
| TypeScript | Future desktop UI / API client. | Open SQLite directly, reimplement memory rules, or supply an actor identity. |
| SQL / SQLite | Authoritative persistent storage in this phase, through the existing repositories. | Bypass the Python transaction, schema-version, backup, or recovery layer. |
| Kotlin | Future Android client consuming the same versioned contracts. | Introduce a separate memory model or direct database access. |

Cross-language structures use the versioned JSON Schema files in
`contracts/json-schema/v1/`. The local HTTP interface is described by
`contracts/openapi/v1/openapi.json`. A Rust component is justified only by a
measured performance need (D07) and must keep the Python API authoritative. No
C++, Go, or additional language is introduced in this phase.

A TypeScript browser UI can be generated from the OpenAPI document and must use
the bearer token. It must not open SQLite or reimplement memory rules. A future
narrow CORS policy, if approved, belongs in `api/server.py` and must still
require the bearer token. Kotlin/Android can consume the same versioned JSON
contracts and local API; no Android implementation is part of this phase.

---

## Application operations (Phase 4B)

Phase 4B adds the application-facing lifecycle over this server:
`api/lifecycle.py` (explicit start/stop/restart/recovery, validated settings,
token provisioning/rotation, sanitized status), `gui/api.py` + `gui/api_dialog.py`
(the GUI window), and `cli/api.py` (`python -m cli api …`). The HTTP contract in
this document is unchanged; the application manager never starts automatically
and never exposes the token. See `PHASE_4B_APPLICATION_INTEGRATION.md`.
