# R7-A0.03 — Integrated Safe Read-Only Backend Capabilities

**Status:** implemented — four read-only operations are connected.
**Baseline:** `main` @ `00500b6` (R7-A0.02, PR #398 merged).
**Date:** 2026-12-26.
**D-07:** **DESIGN PROPOSED — ACCEPTANCE PENDING.** This batch does not resolve it.

This batch widens the React-to-Python integration with the largest coherent set
of operations that are genuinely safe, read-only, and owner-free. It does not
add a generic bridge, a token in React, an owner resolver, a database schema
change, a migration, or a memory/character/Romance read. `python -m cli gui`
remains the default interface.

The four connected operations are:

| Operation | Route | Python source | Returns |
|---|---|---|---|
| `health.check` | `POST /api/health` | Local API `GET /health` | `status`, `service`, `contract_version` |
| `health.ready` | `POST /api/health/ready` | Local API `GET /ready` | `status`, `service`, `contract_version` |
| `app.info` | `POST /api/app/info` | `core.version`, `core.paths`, `core.offline` | public build metadata |
| `app.features` | `POST /api/app/features` | `core.optional_deps` | fixed optional-runtime availability |

Each route has its own request handler and its own response validator. No route
dispatches an operation by caller-supplied name, URL, or Python symbol.

---

## 1. Why these four

A UI screen is not evidence that a backend operation exists. These four were
selected because every one is:

1. **implemented** in Python;
2. **read-only** — no entity, relation, evidence, belief, memory, character,
   learning, Romance, or Workplace record is written;
3. **owner-free** — no owner, actor, profile, or persona is selected;
4. **secret-free** — no bearer token, API key, database path, model path, or
   prompt is read, stored, or returned;
5. **bounded** — a fixed result shape with fixed fields.

`health.ready` was previously classified `CONTRACT_READY_APPROVAL_REQUIRED`
because R7-A0.02 had not reviewed it. R7-A0.03 reviewed the real endpoint: it is
unauthenticated, returns the same three public fields as `/health`, opens no
owner store for the caller, and exposes no memory content. Its classification is
now `SAFE_TO_INTEGRATE`.

---

## 2. Architecture

```
React workspace (same origin)
  POST /api/health
  POST /api/health/ready
  POST /api/app/info
  POST /api/app/features
  body: DesktopOperationRequest.v1
        |
        v
core/desktop_ui.DesktopUiServer
  - loopback-only static server + four POST routes
  - Host must be loopback; Origin, when present, must be same-origin
  - Forwarded / X-Forwarded-* refused
  - 4 KiB request body bound
  - no Authorization header is accepted or forwarded
        |
        +--> api/desktop_health.health_check_response -> probe_local_health -> GET /health
        +--> api/desktop_health.ready_check_response  -> probe_local_ready  -> GET /ready
        +--> api/desktop_app.app_info_response         -> app_info
        +--> api/desktop_app.app_features_response     -> app_features
        |
        v
DesktopOperationResponse.v1
  success: { contract_version, operation, request_id, ok: true, result }
  failure: { contract_version, operation, request_id, ok: false, error }
```

### 2.1 Shared envelope

`api/desktop_contract.py` is the one place the envelope is validated and
constructed:

- exact request keys: `contract_version`, `operation`, `request_id`,
  `timeout_ms`, `payload`;
- `contract_version` must be `"1.0"`;
- `operation` must equal the one operation the receiving route is allowed to
  serve;
- `request_id` must match a bounded identifier pattern;
- `timeout_ms` must be an integer within that route's bounds;
- `payload` must be exactly `{}` for these four operations — no owner, actor,
  credential, query, or arbitrary argument is accepted;
- a failure carries the stable `category`, `code`, `message`, and `retryable`
  fields and never carries a traceback, path, token, or owner.

### 2.2 Routes

`api/desktop_routes.py` is the closed route table:

| Constant | Value |
|---|---|
| `HEALTH_ROUTE` | `/api/health` |
| `READY_ROUTE` | `/api/health/ready` |
| `APP_INFO_ROUTE` | `/api/app/info` |
| `APP_FEATURES_ROUTE` | `/api/app/features` |

`BRIDGE_ROUTES` is the exact tuple the server checks. A path outside it is
served as static content (GET/HEAD) or refused as `404` (POST). The table is
shared by the server, the tests, and `ui_status()`.

---

## 3. Data contracts

All four operations use `DesktopOperationRequest.v1` and
`DesktopOperationResponse.v1` (`contract_version: "1.0"`). The results are
deliberately narrow.

### 3.1 `HealthCheckResult.v1`

| Field | Type | Rule |
|---|---|---|
| `status` | string | exactly `"ok"` |
| `service` | string | exactly `"fayd-al-ruh-local-api"` |
| `contract_version` | string | 1–64 characters |

No other field is accepted.

### 3.2 `HealthReadyResult.v1`

Same three fields, with `status` exactly `"ready"`.

### 3.3 `AppInfoResult.v1`

| Field | Type | Rule |
|---|---|---|
| `name` | string | `"Fayd Al-Ruh"` (1–64 characters) |
| `version` | string | `core.version.__version__`, bounded version pattern |
| `packaging` | enum | `source` or `frozen` |
| `python_version` | string | `major.minor` |
| `default_interface` | string | exactly `"tkinter"` |
| `offline` | enum | `enforced`, `requested`, or `not_enforced` |

No path, owner, token, database, model, preference, or document is exposed.

### 3.4 `AppFeaturesResult.v1`

```
{ "features": [
    { "key": "<fixed key>", "title": "<shipped title>", "state": "<closed state>" }
] }
```

The key set is fixed in `api/desktop_app.PUBLIC_FEATURE_KEYS`: `pdf`, `ocr`,
`pptx`, `image`, `docs`, `presentation`, `piper`, `qwen-asr`, `qwen-tts`,
`audio.cpp`, `training`. Character/model-mouth installation state is excluded on
purpose, so this operation cannot become a persona inventory.

`state` is one of `available`, `missing_packages`, or `needs_system`. No import
error, install command, filesystem path, model file, or private setting is
returned.

### 3.5 Versioning rule

The envelope remains **1.0** because no field was removed or reinterpreted. New
read-only operations are additive route + operation ids. A breaking envelope
change would be a new major (`2.0`) and would require a new directory and a new
validator path; v1 files are never silently widened.

---

## 4. Security boundary

| Rule | Enforcement |
|---|---|
| Loopback only | `DesktopUiServer` binds `127.0.0.1`/`::1`; `Host` must parse to a loopback host. |
| Same origin | A present `Origin` must name the exact server host and port; `Origin: null` is refused. |
| No forwarding | `Forwarded`, `X-Forwarded-For/Host/Proto`, `X-Real-IP` are refused before dispatch. |
| No token | No route reads `api.authentication`, accepts an `Authorization` header, or sends one to the Local API. |
| No owner | Request payload must be `{}`; an owner/actor key makes the request invalid. |
| No generic proxy | The receiver passes one exact operation id; any other id returns `UNSUPPORTED_OPERATION`. |
| No path proxy | POST outside `BRIDGE_ROUTES` returns `404`; a bridge route rejects GET/HEAD with `405`. |
| Bounded body | More than 4 KiB or a non-JSON content type is refused as `INVALID_REQUEST` before a provider runs. |
| Stable errors | Exception text is never returned; providers return a stable `503`/`502`. |
| No CORS widening | No `Access-Control-Allow-*` header is added; the call is same-origin. |
| No DB migration | No schema, migration, backup, or stored setting changed. |
| Tkinter default | `python -m cli gui` is unchanged. This is the opt-in `python -m cli ui`. |

### 4.1 Known limitations

- `app.features` reports what the Python installation can use; it does not mean
  the feature is connected to React.
- `health.ready` reports the Local API's own readiness. It does not select an
  owner and does not return memory.
- The Local API must be running on its configured fixed loopback port; the bridge
  reports an ephemeral port as unusable rather than guessing.
- There is no interval polling. Checks run on mount and on explicit retry.
- Every owner-scoped operation — `characters.list`, `memory.*`, `audit.list`,
  `localApi.*` — remains blocked by D-07 and is not reachable from these routes.

---

## 5. Frontend integration

`ui/src/lib/backend/desktop-call.ts` is the single call path:

- resolves the route from the closed `OPERATION_SPECS` table;
- refuses an operation whose transport is not `desktop-operation`;
- builds a bounded `DesktopOperationRequest.v1` with an empty payload;
- validates the envelope and then the operation-specific result;
- maps HTTP status or a stable failure envelope to a terminal state;
- supports timeout, cancellation, no-`fetch`, and malformed-response paths.

Operation adapters:

| Module | Operation | UI consumer |
|---|---|---|
| `health.ts` | `health.check` | shared header indicator, Home, Settings |
| `readiness.ts` | `health.ready` | Home readiness panel |
| `app-info.ts` | `app.info` | Settings Python-build panel |
| `features.ts` | `app.features` | Settings runtime-features panel |

`use-desktop-resource.ts` is the shared loading lifecycle: one request in
flight, stale responses ignored, previous data kept during a manual refresh, and
explicit `idle/loading/success/unavailable/unauthorized/invalid/failed` states.

The capability map (`ui/src/lib/backend/capabilities.ts`) marks exactly four
entries `live: true`: `home.health`, `home.readiness`, `settings.app-info`, and
`settings.runtime-features`. No owner-scoped capability is marked live or safe.

---

## 6. Files changed

| File | Change |
|---|---|
| `api/desktop_contract.py` | New shared envelope validation/response constructor. |
| `api/desktop_routes.py` | New closed route table. |
| `api/desktop_app.py` | New `app.info` and `app.features` operations with deep providers. |
| `api/desktop_health.py` | Refactored onto the shared contract; adds `health.ready` and a shared status probe. |
| `core/desktop_ui.py` | Four fixed POST routes, provider seams, bridge guards, and status reporting. |
| `ui/src/lib/backend/contract.ts` | Adds `app.info`/`app.features`, `desktop-operation` transport, and the four routes. |
| `ui/src/lib/backend/desktop-call.ts` | New shared call path. |
| `ui/src/lib/backend/readiness.ts` | New readiness adapter. |
| `ui/src/lib/backend/app-info.ts` | New build-metadata adapter. |
| `ui/src/lib/backend/features.ts` | New runtime-features adapter. |
| `ui/src/lib/backend/use-desktop-resource.ts` | New shared loading lifecycle. |
| `ui/src/lib/backend/health.ts` | Refactored onto the shared call path with unchanged public API. |
| `ui/src/components/backend-readiness.tsx` | New readiness panel. |
| `ui/src/components/app-runtime.tsx` | New application-info and runtime-features panels. |
| `ui/src/features/home/home-workspace.tsx` | Adds the readiness panel. |
| `ui/src/features/settings/settings-workspace.tsx` | Adds the build-metadata and runtime-features panels; relabels the frontend version. |
| `ui/src/lib/backend/capabilities.ts` | Four live entries; `home.readiness` reclassified safe. |
| `ui/src/lib/i18n/translations.ts` | Bilingual labels and honest caveats. |
| `tests/test_desktop_readonly.py` | New Python tests for the four operations and the guard set. |
| `tests/test_desktop_ui.py` | Status report now names four operations. |
| `ui/src/lib/backend/readonly-operations.test.ts` | New adapter tests. |
| `ui/src/components/backend-readiness.test.tsx` | New readiness panel tests. |
| `ui/src/components/app-runtime.test.tsx` | New build/features panel tests. |
| `ui/src/lib/backend/capabilities.test.ts` | Four-live and new capability assertions. |
| `ui/src/components/capability-status.test.tsx` | Home now has two safe capabilities. |
| `README.md` | Desktop section describes four operations. |
| `docs/architecture/R7_A0_02_HEALTH_CHECK_INTEGRATION.md` | Marked superseded in part. |

No database, migration, memory, character, learning, Romance, model, or settings
file changed.

---

## 7. Verification

```bash
python -m pytest -q tests/test_desktop_readonly.py tests/test_desktop_health.py tests/test_desktop_ui.py
python -m ruff check api core/desktop_ui.py tests/test_desktop_readonly.py tests/test_desktop_ui.py
python -m mypy api core/desktop_ui.py
cd ui && npm run typecheck && npm run lint && npm test && npm run build
python -m cli ui status --json
```

Measured in this batch:

| Check | Result |
|---|---|
| Focused Python tests | **35 passed** |
| Python type/lint (changed scope) | see PR check |
| `npm run typecheck` | clean |
| `npm run lint` | 0 errors; existing provider-export warnings only |
| `npm test` | **97 passed** (25 files) |
| `npm run build` | success |
| `python -m cli ui status --json` | `connected_operations` has four entries |

Acceptance criteria:

1. Each of the four routes returns its documented result from a real provider.
2. A GET/HEAD on a bridge route returns `405`; a POST outside the table returns
   `404`.
3. A non-loopback `Host`, a foreign `Origin`, `Origin: null`, and a forwarded
   header are refused `403`.
4. A foreign operation, owner-bearing payload, extra request key, wrong content
   type, oversized body, or out-of-bounds timeout is refused `400` before a
   provider runs.
5. A provider that returns a malformed result yields `502`; one that raises
   yields `503`; no exception text or path is returned.
6. A result with an extra field, an unknown operation, a wrong status, or a
   duplicate runtime feature is rejected as `INVALID_RESPONSE`.
7. The React adapters never send an owner/token, validate the exact result shape,
   and report timeout/cancellation/unavailability honestly.
8. The capability map marks exactly four operations live and no owner-scoped
   operation safe.
9. Tkinter remains the default; no owner-scoped capability becomes reachable.

---

## 8. What is explicitly not done

- No `memory.*`, `characters.list`, `audit.list`, or `localApi.*` operation.
- No Tauri IPC command.
- No owner selection, inference, or profile-to-owner mapping.
- No token provisioning, read, rotation, logging, or exposure.
- No Python memory/character/learning/Romance/database code change.
- No schema, migration, backup, or stored setting change.
- No Rust, Kotlin, or Android component.

## 9. Next gate

The next operation requires D-07 trusted profile-to-owner mapping and a specific
security review. Until then this workspace may truthfully state only what the
four read-only routes report; every owner-scoped capability remains outside
React.
