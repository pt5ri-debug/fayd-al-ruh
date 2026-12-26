# R7-A0.02 — First Safe React-to-Python Integration: `health.check`

**Status:** implemented — one read-only operation was connected in this batch.
**Superseded in part:** R7-A0.03 connects `health.ready`, `app.info`, and
`app.features` beside `health.check`. This document remains the R7-A0.02
snapshot; see
[`R7_A0_03_READ_ONLY_CAPABILITIES.md`](R7_A0_03_READ_ONLY_CAPABILITIES.md).
**Baseline:** `main` @ `dbe8138` (R7-A0.01, PR #397 merged).
**Date:** 2026-12-25.
**D-07:** **DESIGN PROPOSED — ACCEPTANCE PENDING.** This batch does not resolve it.

This batch connects exactly one operation, `health.check`, through exactly one
same-origin route. It does **not** add a generic bridge, an IPC command, a token
in React, an owner resolver, a schema migration, a memory read, a character read,
or a new memory behavior. `python -m cli gui` remains the default interface.

---

## 1. What was true before this batch

R7-A0.01 measured the Local API and found that `GET /health` is the only Python
operation with both a real implementation and established, owner-free
authorization semantics:

| Fact | Source |
|---|---|
| The Local API binds loopback only (`127.0.0.1` / `::1`). | `api/config.py` — `DEFAULT_HOST`, `validate_bind_host` |
| `GET /health` returns only `status`, `service`, and `contract_version`. | `api/server.py` — `_handle_health` |
| Every other operation is bearer-token authenticated. | `api/server.py` — `_authorize` |
| The bearer token is an owner-only file, never a JSON setting. | `api/settings.py` — token store, `api/authentication` |
| The token must never reach React. | R7-A0.01 §5, `backend.reason.tokenBoundary` |
| The React workspace had no transport at all. | `desktop_ui.py`, R7-A0.01 §1 |

The static workspace server (`core/desktop_ui.py`) could serve the built React
files only. It had no POST route and no backend call.

## 2. The connected slice

```
React (same origin)
  POST /api/health
    Content-Type: application/json
    body: DesktopOperationRequest.v1 { operation: "health.check", payload: {} }

core/desktop_ui.DesktopUiServer
  - loopback static server
  - one POST route: /api/health
  - same-origin Origin check
  - 4 KiB body bound
  - no Authorization header
        |
        v
api/desktop_health.health_check_response
  - exact DesktopOperationRequest.v1 validation
  - expects health.check and an empty payload
  - rejects every other operation
        |
        v
api/desktop_health.probe_local_health
  - resolves the configured literal loopback Local API endpoint
  - GET /health
  - no bearer token, no owner, no memory
        |
        v
DesktopOperationResponse.v1
  - success: { status: "ok", service, contract_version }
  - failure: stable category/code/message/retryable
```

### 2.1 Files

| File | Change |
|---|---|
| `api/desktop_health.py` | New. The narrow server-side health facade and the loopback probe. |
| `core/desktop_ui.py` | New `POST /api/health` route; optional `health_probe` test seam; status lines name the operation. |
| `ui/src/lib/backend/health.ts` | New. Versioned request builder, same-origin fetch, strict response validation, timeout/cancel handling. |
| `ui/src/lib/backend/health-provider.tsx` | New. One application-wide snapshot, one check on mount, explicit retry, stale-response protection. |
| `ui/src/components/backend-health.tsx` | New. Shared health panel and header indicator. |
| `ui/src/app/App.tsx` | Wraps the shell in `BackendHealthProvider`. |
| `ui/src/components/app-header.tsx`, `main-nav.tsx` | Static “backend not connected” labels replaced by the live health indicator. |
| `ui/src/features/home/home-workspace.tsx` | The old static backend card is replaced by the real health panel plus a separate boundary card. |
| `ui/src/features/settings/settings-workspace.tsx` | The static integration state is replaced by the real health panel. |
| `ui/src/lib/backend/capabilities.ts` | `health.check` is marked `live: true`; no other capability is. |
| `ui/src/lib/backend/contract.ts` | Documents the one live operation; adds the `INVALID_RESPONSE` error code. |
| `ui/src/lib/i18n/translations.ts` | Bilingual health labels, failure reasons, and corrected boundary copy. |
| `tests/test_desktop_health.py` | New Python tests for resolution, probe, contract, route, timeout, malformed responses, and a real Local API. |
| `ui/src/lib/backend/health.test.ts` | New adapter tests. |
| `ui/src/lib/backend/health-provider.test.tsx` | New provider tests, including stale-response protection. |
| `ui/src/components/backend-health.test.tsx` | New panel tests in English and Arabic. |

### 2.2 Honest states

The UI has exactly these terminal health states:

| State | Meaning |
|---|---|
| `connected` | The `/api/health` facade received the documented three-field Local API health payload. |
| `unavailable` | No Python service is listening, or the facade itself cannot be reached. |
| `unauthorized` | The Local API refused the health request. |
| `invalid` | The response was not the documented contract (wrong operation, wrong fields, malformed JSON, extra fields). |
| `failed` | Timeout, cancellation, or another stable failure. |

The panel shows `Not checked` before the first request and `Checking…` while a
request is in flight. A connected state names only the service and contract
version. It never shows an owner, a memory count, a character, a session, a
token, or any capability result.

The panel states plainly that **connected means only this health endpoint
answered**; it does not mean memory, characters, learning, Romance, or settings
are available. The capability map marks only `home.health` as live.

## 3. Security boundaries

| Rule | Enforcement |
|---|---|
| No bearer token in React | The route never reads `api/authentication`, never accepts an `Authorization` header, and sends no header to `GET /health`. |
| No owner or actor in React | The request payload is required to be exactly `{}`; owner/actor keys are not accepted. |
| No generic operation forwarding | The server accepts only `health.check`; any other operation returns `UNSUPPORTED_OPERATION`. |
| No path proxy | `POST /api/health` is the only POST route; `/api/other` returns 404. |
| Same-origin only | A present `Origin` must match the server’s `Host`; `Forwarded` / `X-Forwarded-*` are refused. |
| Loopback only | The workspace server binds `127.0.0.1` or `::1`; the Local API target must validate as a literal loopback host. |
| No CORS widening | The response adds no CORS header; the call is same-origin. |
| No token in logs/errors | Probe errors use stable messages; exception text and paths are not returned. |
| No memory/character access | The probe reads only `GET /health`; no store, session, or owner is opened. |
| No database migration | No schema, migration, or persisted setting changed. |
| Tkinter remains default | `python -m cli gui` is unchanged; this is the opt-in `python -m cli ui` workspace. |

### 3.1 Known limitations

- The target is the Local API endpoint from `api.settings` (default
  `127.0.0.1:8765`). If the user runs the Local API on an ephemeral port, the
  bridge reports that no fixed target exists instead of guessing.
- There is no automatic start of the Local API. A stopped service is reported
  as `unavailable`, with the health panel’s retry.
- The check runs on mount and on explicit retry; there is no interval polling.
- `health.ready` is **not** connected. It opens the server session and remains
  `CONTRACT_READY_APPROVAL_REQUIRED`.
- Every owner-scoped operation remains blocked by D-07 and is not reachable from
  this route.

## 4. Tests and acceptance

Python:

```bash
python -m pytest -q tests/test_desktop_health.py tests/test_desktop_ui.py
```

Covers:

- a settings-resolved fixed loopback target and the ephemeral-port refusal;
- a real `LocalApiServer` health read;
- malformed, owner-bearing, refused, unavailable, and timed-out probes;
- the versioned success envelope;
- unsupported operations and owner-bearing payloads refused;
- `POST /api/health` success, GET 405, unknown path 404, cross-origin 403,
  malformed body 400, and a real Local API round trip.

Frontend:

```bash
cd ui && npm run typecheck && npm run lint
cd ui && npx vitest run \
  src/lib/backend/health.test.ts \
  src/lib/backend/health-provider.test.tsx \
  src/components/backend-health.test.tsx \
  src/features/home/home-workspace.test.tsx \
  src/app/App.test.tsx \
  src/lib/backend/contract.test.ts \
  src/lib/backend/capabilities.test.ts
```

Covers:

- exact same-origin route, `health.check`, empty payload, no token/owner;
- success, contract failure, 401, malformed JSON, extra result fields, and a
  response for another operation;
- network failure, timeout, cancellation, and no `fetch` implementation;
- one check on mount, retry, stale-response protection, and an adapter that
  throws;
- English and Arabic panel rendering, the health-only caveat, and no fabricated
  service name before a successful check.

Measured on this implementation:

| Check | Result |
|---|---|
| `python -m pytest -q tests/test_desktop_health.py tests/test_desktop_ui.py` | **23 passed** |
| `python -m ruff check` on the four changed Python files | **clean** |
| `python -m mypy` on the four changed Python files | **clean** |
| `npm run typecheck` | **clean** |
| `npm run lint` | **0 errors**; 6 warnings, all the existing “provider exports its hook” pattern |
| `npm test` | **83 passed** (22 files) |
| `npm run build` | **success** |
| `python -m cli ui status --json` | `connected_operations: ["health.check"]`, `health_requires_token: false`, `health_owner_scoped: false` |

## 5. What is explicitly not done

- No `memory.recall`, `characters.list`, `audit.list`, `health.ready`, or
  `localApi.*` operation is connected.
- No Tauri IPC command exists.
- No owner is selected or inferred.
- No token is provisioned, read, rotated, logged, or exposed.
- No Python memory, character, learning, Romance, or database code changed.
- No schema, migration, backup, or stored setting changed.
- No Android, Rust, or other language component was added.

## 6. Next gate

The next operation may be added only after D-07 trusted profile-to-owner mapping
is accepted and the security review authorizes a specific operation. Until then,
the only truthful statement this desktop workspace may make is:

> The Python health endpoint answered, or it did not. Every owner-scoped
> capability remains outside React.
