# Phase 4B — Application Integration & API Operations: Implementation Report

**Status:** implemented and validated. Phase 4A is present on `main` at
`73a13c8f72fd607311c51bbc32f665a6beca57d8` (PR #358, squash merge).

## 1. What changed

| Area | File | Change |
|---|---|---|
| Lifecycle | `api/lifecycle.py` (new) | `ApiLifecycleManager`, `ApiStatus`, `ApiValidation`, `ApiLifecycleState`, sanitized errors; explicit start/stop/restart/recover, enable/disable, settings save/validate, token provision/rotate, status/recovery. |
| Settings | `api/settings.py` (new) | Validated non-secret `ApiSettings` and atomic `ApiSettingsStore` under `<data>/local_api/settings.json`. |
| Authentication | `api/authentication.py` | `TokenStatus`; thread-safe `TokenStore`; atomic, fsync'd, permission-repaired `rotate()`; injectable token factory; no secret in status. |
| Server | `api/server.py` | Thread-liveness `running`; start-failure cleanup; safe restart; owned-session release on stop. |
| GUI service | `gui/api.py` (new) | Tk-free `LocalApiService` over the one manager. |
| GUI window | `gui/api_dialog.py` (new) | Status, enable, provision token, start, stop, restart, refresh, rotate; worker-thread lifecycle; no token/path display. |
| GUI wiring | `gui/app.py`, `gui/actions.py` | One app-level manager; System → Local API action; app close stops the service. |
| CLI | `cli/api.py` (new) | `python -m cli api status|validate|enable|disable|configure|token-status|token-provision|token-rotate|start|restart|recover|stop`. |
| CLI wiring | `cli/__main__.py`, `cli/menu.py` | `api` / `local-api` command and menu entry. |
| Packaging | `fayd-al-ruh.spec` | Dynamically invoked `cli.api` added to hidden imports; `api*` already in `pyproject.toml`. |
| Docs | this folder | Phase 4B integration guide and this report; index and Phase 4A cross-link. |

No memory schema, SQLite migration, owner policy, promotion rule, model weight,
training job, cloud service, Rust component, TypeScript UI, or Android code was
added.

### Release file manifest

Modified:

- `api/__init__.py`
- `api/authentication.py`
- `api/server.py`
- `cli/__main__.py`
- `cli/menu.py`
- `docs/architecture/PHASE_4A_LOCAL_API.md`
- `docs/architecture/README.md`
- `fayd-al-ruh.spec`
- `gui/actions.py`
- `gui/app.py`

Added:

- `api/lifecycle.py`
- `api/settings.py`
- `cli/api.py`
- `docs/architecture/PHASE_4B_APPLICATION_INTEGRATION.md`
- `docs/architecture/PHASE_4B_IMPLEMENTATION_REPORT.md`
- `gui/api.py`
- `gui/api_dialog.py`
- `tests/test_local_api_cli.py`
- `tests/test_local_api_lifecycle.py`
- `tests/test_local_api_window.py`

## 2. Lifecycle behavior

- Constructing the manager does **not** open a socket or provision a token.
- `enabled` is permission only; the GUI and CLI both start explicitly.
- One server per manager; repeated `start()` returns the running service.
- A failed start closes the socket/session it created, leaves `running=False`,
  records a sanitized error, and does not choose another port or host.
- `running` is the HTTP thread's liveness, so a dead server thread is reported as
  `failed`, not as success.
- `stop()` is idempotent and releases the owned `MemorySession`/registry.
- `restart()` and `recover()` are explicit recovery actions.
- The GUI stops the app-level manager on close; the CLI foreground `start` stops
  in a `finally` block on Ctrl+C.

## 3. Configuration and token handling

`ApiSettings` validates the literal loopback host, port, body/response/time limits,
actor, and optional token path. `ApiSettingsStore` writes atomically; a malformed
file is reported, never replaced.

Token handling:

- The token is **not** in the settings file.
- Ordinary startup requires an existing token. The first token is created only by
  `provision_token()` / `token-provision --approve` / the GUI **Create token…**
  action. A missing token is not silently recreated.
- A corrupt token is reported and not overwritten.
- Rotation stops a running service, writes a private temp file, fsyncs it,
  sets `0600`, atomically replaces the token file, updates the in-memory token, and
  restarts if it was running.
- A failure before the atomic replace leaves the old file untouched; a failed
  rotation does not claim success.
- Status reports present/valid/security, never the token or its path.
- **Authorized local delivery:** there is no HTTP token endpoint and no CLI/GUI
  token display. The one mechanism is the owner-only token file
  (`<data>/local_api/token.json` by default, or the configured `token_path`).
  The authorized local client reads that file directly, keeps the token in
  memory, and sends it as `Authorization: Bearer`. Rotation replaces the file
  atomically; the client re-reads it. The token is never copied into settings,
  logs, diagnostics, audit events, or exception messages.
- `TokenStore.verify()` uses `load_existing()`; deleting the token file makes
  subsequent requests fail with `401` and never regenerates a token. The manager
  also caches the existing token before binding the server, closing the
  check-to-bind race with Phase 4A's direct-server `load_or_create()` path.
- POSIX: `0700` directory, `0600` token, repaired/reported insecure modes.
- Windows: the stdlib-only build reports `secure=None` with
  “Windows profile ACL; this build cannot validate it”; it never claims a POSIX
  verification it did not perform.

## 4. Security and privacy preserved

- The HTTP layer still uses `MemorySession` as the only authorization boundary.
- The bearer actor remains server-side; the client cannot choose an owner.
- No endpoint, token, status line, or GUI label returns memory content, a private
  owner record, a token, a token path, a stack trace, or a raw OS path.
- Natasha's isolation and the promotion gate are untouched.
- Loopback-only binding is unchanged; no LAN/public/TLS/CORS/rate-limit expansion.
- Offline behavior is unchanged; the API uses only the local socket and local
  files.

## 5. Tests and measured gates

Focused Phase 4B tests:

- `tests/test_local_api_lifecycle.py` — 20 passed. Real sockets, real HTTP,
  real token files, real thread-liveness checks, port-in-use, failed-start cleanup,
  repeated start/stop, missing/corrupt token, rotation invalidation, permission
  repair, no secret/path in status, authorized client file delivery, and no
  recreation of a deleted token.
- `tests/test_local_api_cli.py` — 13 passed. Status/validate/enable/disable,
  configure/validate-only, explicit token provisioning and rotation, missing-token
  refusal, safe stop, JSON without secret/path.
- `tests/test_local_api_window.py` — 4 passed under `xvfb-run` in this
  environment. They cover status, start/stop, duplicate start, startup failure,
  token provisioning, and rotation without showing the token. The test helper
  pumps the Tk event loop so the window's worker-result queue is actually
  drained; no test was weakened or skipped.
- Existing `tests/test_local_api.py` + `tests/test_packaging.py` remain green.

Full gates (measured on this checkout under Xvfb):

```
xvfb-run -a python -m pytest -q
  8832 passed, 16 skipped in 3414.32s (0:56:54)   # 0 failed

python -m ruff check .
  All checks passed!

python -m mypy
  Success: no issues found in 1232 source files

python -m evaluation
  PASS; overall 0.9918 -> 0.9918 (+0.0000)

python tools/validate_contracts.py
  4/4 checks passed
```

Focused bundle under Xvfb (Phase 3-M memory API/contracts, Phase 4A, Phase 4B,
packaging):

```
109 passed
```

The 109 includes 20 lifecycle, 13 CLI, and 4 GUI tests for Phase 4B, plus the
Phase 4A API tests, memory API/contract tests, and packaging tests. The GUI tests
are no longer skipped: Xvfb is installed and the four window tests pass.

## 6. Acceptance checklist

- [x] Phase 4A verified on `main` before implementation.
- [x] Explicit GUI start/stop/restart; no automatic startup.
- [x] Explicit CLI lifecycle; no automatic startup.
- [x] Shared lifecycle manager for GUI and CLI.
- [x] Duplicate start protection; one server.
- [x] Startup failure cleanup; no half-running state.
- [x] Graceful shutdown releases the port/session; app close stops the service.
- [x] Safe cross-process CLI stop through the cooperative stop marker (no pid kill).
- [x] Explicit recovery from a failed/stopped service.
- [x] Validated non-secret settings; atomic persistence; malformed config refused.
- [x] Token initial provisioning is explicit; ordinary startup never regenerates.
- [x] Explicit token rotation invalidates the old token.
- [x] Missing/corrupt/invalid token handling is safe.
- [x] POSIX permission enforcement/reporting; Windows limitation documented.
- [x] GUI and CLI status; sanitized errors; no token/path/content leakage.
- [x] Loopback-only and offline behavior preserved.
- [x] No memory isolation, promotion, schema, migration, weights, training, or
  cloud changes.
- [x] Focused tests, full pytest, ruff, mypy, evaluation, and contracts pass.
- [x] GUI window tests under a display/Xvfb (4 passed locally; CI already installs Xvfb).

## 7. Residual limitations

- No TLS (loopback only by design).
- No OS keychain.
- No Windows ACL validation in this stdlib-only build.
- No daemon; cross-process stop is the cooperative `stop.request` marker, not a pid-file kill.
- No CORS, rate limiter beyond body/response/time bounds, or encryption at rest.
- GUI token provisioning/rotation reports success but never displays the token.

## 8. Next steps

1. The GUI window tests now run under Xvfb locally and in the existing CI job;
   no CI restructuring was needed.
2. Decide whether a future phase should add a Windows ACL validator or OS keychain.
3. Decide whether a supervised daemon is worth adding; Phase 4B uses a safe
   cooperative stop marker instead of a pid-file kill.
4. Keep the Phase 3-M owner decisions and Phase 4A HTTP contract authoritative for
   any future TypeScript/Rust/Kotlin integration.
