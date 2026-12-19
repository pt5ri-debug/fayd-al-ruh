# Phase 4B — Application Integration & API Operations

**Status:** implemented and validated. Phase 4A is merged at
`73a13c8f72fd607311c51bbc32f665a6beca57d8` (PR #358).

This document describes the operational layer added over the Phase 4A
loopback-only HTTP API. It is additive: no memory architecture, schema,
migration, owner policy, promotion rule, TypeScript UI, Rust engine, or cloud
service was introduced.

---

## 1. Application lifecycle architecture

```
Tk window / CLI
      │
      ▼
ApiLifecycleManager  (api/lifecycle.py)
      │  one server, one lock, explicit actions
      ▼
LocalApiServer       (api/server.py)
      │  loopback socket + daemon HTTP thread
      ▼
MemorySession        (core/memory_api.py)
      │  the only memory authorization boundary
      ▼
existing memory stores, isolation policy, promotion gate
```

The manager is constructed when the GUI starts or when a CLI command runs, but
construction **never opens a socket and never provisions a token**. A server is
created only by an explicit `start`.

The GUI keeps one manager for the lifetime of the main window and stops it in
`FaydGUI._on_close`. The CLI creates a manager per invocation; its foreground
`start` stops the service in a `finally` block on Ctrl+C.

### Lifecycle states

| State | Meaning |
|---|---|
| `disabled` | The saved setting forbids starting. No server exists. |
| `stopped` | The setting allows starting, but no server is running. |
| `running` | The HTTP thread is alive and the memory session is open. |
| `failed` | The last start/operation failed, or the server thread died unexpectedly. |

`running` is derived from the **HTTP thread's liveness**, not merely from a
socket object. A dead thread is reported as `failed` with a sanitized
`last_error`, never as a false success.

---

## 2. API lifecycle manager

`api.lifecycle.ApiLifecycleManager` provides:

- `status()` — sanitized `ApiStatus`, including endpoint, state, readiness,
  start time, last error, configuration validity, and token presence/security.
- `start()` — explicit start. Refuses when disabled, misconfigured, or when no
  token has been provisioned. Repeated calls return the same running server.
- `stop()` — idempotent; closes the HTTP socket and releases the owned
  `MemorySession`/registry.
- `restart()` — explicit stop then start.
- `recover()` — explicit recovery of an enabled, stopped/failed service.
- `wait(timeout=...)` — wait for a foreground service to stop, including a
  cooperative `stop.request` marker.
- `request_stop()` — write the private stop marker a foreground service polls;
  no pid-file kill and no signal to an arbitrary process.
- `set_enabled(bool)` — persist the permission flag; enabling never starts.
- `save_settings(...)` — validate and persist non-secret settings.
- `validate()` — validate without opening a socket or token.
- `provision_token()` — explicit first-token creation; refuses an existing file.
- `rotate_token()` — explicit rotation; stops/restarts a running service.
- `token_status()` — present/valid/secure without returning the token.

A failed start closes any socket, session, or registry it created before the
error is reported. A failed bind does not leave `running=True`, and it never
selects another port or interface.

---

## 3. Configuration

`api.settings.ApiSettings` is the validated, non-secret configuration record:

| Field | Default | Validation |
|---|---|---|
| `enabled` | `False` | boolean; permission only, never auto-start |
| `host` | `127.0.0.1` | literal loopback IP only; hostnames and LAN/public IPs refused |
| `port` | `8765` | integer `0..65535`; `0` selects an ephemeral port for tests |
| `max_body_bytes` | `1_048_576` | positive integer |
| `max_response_bytes` | `8_388_608` | positive integer |
| `request_timeout` | `30.0` | positive number |
| `token_path` | empty → `<data>/local_api/token.json` | string path; never printed by status |
| `actor` | `fayd_al_ruh` | an owner accepted by `core.learning_isolation` |

`api.settings.ApiSettingsStore` persists the record atomically at
`<data>/local_api/settings.json`. A missing file means the shipped defaults. A
malformed file raises `ApiSettingsError`; the manager reports `config_valid=False`
and refuses to start rather than silently replacing the user's settings.

The bearer token is **never** part of this document. It has its own file.

---

## 4. GUI integration

`gui/api.py` is the Tk-free `LocalApiService`; `gui/api_dialog.py` is the window.
It is opened from the sidebar's **System → Local API** entry.

The window shows:

- enabled/disabled, running/stopped, ready/unavailable;
- the bound loopback endpoint;
- start time, sanitized last error, and configuration validity;
- token present/valid/security status — never the token or its path.

Controls:

- **Enable the local API** checkbox (permission only; no start);
- **Create token…** (explicit first provisioning; confirmation; no token shown);
- **Start**, **Stop**, **Restart**, **Refresh**;
- **Rotate token…** (confirmation; explicit administrative action).

Lifecycle work runs on a worker thread and is returned through a queue drained
by the Tk event loop. Start/Stop buttons are disabled while a lifecycle action
is in flight, so a double click cannot create a second server. A startup failure
is displayed as a sanitized message; the window remains responsive.

The main window owns the manager and stops it on close. Closing the API window
does not stop the service; use its Stop control or close the application.

---

## 5. CLI integration

`cli/api.py` drives the **same** `ApiLifecycleManager`:

```text
python -m cli api status [--json]
python -m cli api validate [--json]
python -m cli api enable
python -m cli api disable
python -m cli api configure --port 8765 --max-body-bytes 1048576 [--validate-only]
python -m cli api token-status [--json]
python -m cli api token-provision --approve
python -m cli api token-rotate --approve
python -m cli api start            # foreground until Ctrl+C
python -m cli api restart          # foreground until Ctrl+C
python -m cli api recover          # explicit recovery
python -m cli api stop             # request a foreground service to stop
```

`--data-root` selects a test or portable data root. `--json` is accepted before
or after the subcommand.

A foreground `start` is the supported persistent CLI form: it serves until
Ctrl+C and then stops cleanly. `stop` also writes a private `stop.request`
marker in `<data>/local_api/`; the foreground process polls it in
`ApiLifecycleManager.wait()` and stops through the normal lifecycle. This gives a
second terminal a safe stop path without a daemon, a pid-file kill, or a signal
to an arbitrary process. A stale marker is harmless and is cleared by the next
`start`.

Exit codes: `0` success, `2` invalid arguments/configuration or missing
`--approve`, `3` disabled or missing token, `4` a lifecycle/security gate
refused the operation, `5` unexpected failure.

---

## 6. Token provisioning and rotation

### Initial provisioning

`ApiLifecycleManager.start()` requires an existing token file. The first token is
created only by an explicit `provision_token()` / `token-provision --approve` /
the GUI **Create token…** action. Ordinary startup never regenerates a missing
token.

`TokenStore` still supports its Phase 4A `load_or_create()` for direct server
callers, but the application lifecycle manager does not use it to silently
replace a deleted token. `TokenStore.verify()` now reads only an existing token
(`load_existing()`); a deleted token file makes subsequent requests fail with
`401` and is never recreated by request handling.

### Authorized local client delivery

There is deliberately **no HTTP token endpoint and no CLI/GUI token display**.
The one delivery mechanism is the owner-only token file:

1. An authorized local operator runs `python -m cli api token-provision --approve`
   or presses **Create token…** in the GUI.
2. The token is generated with `secrets.token_urlsafe(32)` and written to
   `<data>/local_api/token.json` by default (or the configured `token_path`).
   The token directory is `0700` and the file `0600` on POSIX; Windows inherits
   the user's profile ACL and is reported as unverified.
3. The authorized local client — the future desktop/TypeScript client, or a
   local integration test — reads that file directly, keeps the token in memory,
   and sends `Authorization: Bearer <token>`. It must not copy the token into a
   repository, log, settings file, diagnostic, or another persistent location.
4. After an explicit rotation, the old token is invalid immediately; the client
   re-reads the same private file to obtain the new one.

The token file is the only persistent copy. It is never returned by `/health`,
`/ready`, a status object, a validation report, a CLI status line, a GUI label,
an exception message, or an audit event. A client that cannot read the file has
no supported way to obtain the token and must ask the local owner to provision
or rotate it.

### Rotation

`rotate_token()`:

1. stops a running server;
2. writes the new token to a private temporary file in the same directory;
3. sets `0600`, flushes and fsyncs it;
4. atomically replaces the token file;
5. updates the in-memory token;
6. restarts the server when it was running.

The old token is invalid immediately after the atomic replacement. If writing,
securing, or replacing fails before the rename, the old file is untouched. If the
restart fails after a successful replacement, the new token is on disk, the
service is stopped, and the failure is reported explicitly — never a silent
half-state.

### Missing/corrupt files

- A missing token is reported as `API_TOKEN_MISSING`; it is not recreated.
- A corrupt token is reported as unreadable/invalid; it is not overwritten.
- A token bound to another actor is refused.
- A failed rotation leaves the old token valid and the service in its previous
  running state where restart succeeds.

### POSIX and Windows

**POSIX:** the token directory is `0700`, the token file `0600`. An existing
file with group/other bits is repaired to `0600`; the status reports
`permissions_repaired=True`. If the repair fails, the file is refused.

**Windows:** this stdlib-only build does not call a Windows ACL API and cannot
validate the profile ACL. The file inherits the user's profile ACL. Status reports
`secure=None` with the note “Windows profile ACL; this build cannot validate it”.
It never claims POSIX-equivalent verification. A future ACL implementation must
add an explicit validation path rather than changing that claim.

---

## 7. Startup and shutdown

### GUI

1. `FaydGUI.__init__` constructs the manager and reads settings.
2. No server starts and no token is created.
3. The user opens **Local API**, enables it if needed, creates a token, and
   presses Start.
4. `FaydGUI._on_close` stops the manager before destroying the root window.

### CLI foreground

1. The manager is constructed.
2. `start` validates configuration and token presence.
3. The server binds the exact configured loopback address/port.
4. Ctrl+C enters the `finally` block and calls `stop`.
5. The process exits after the socket and session are released.

### Failure

A bind/configuration/token failure:
- closes any socket/session created;
- leaves `running=False`;
- records a sanitized `last_error`;
- returns a non-zero CLI exit or a GUI error message;
- never falls back to another port or interface.

---

## 8. Recovery

- **Port in use:** reported as a start failure; no process is killed and no
  alternate port is chosen. Free the port or change the configured port.
- **Invalid configuration:** `validate`/status reports it; `start` refuses.
- **Missing token:** explicit provisioning required.
- **Invalid permissions:** repaired where possible; otherwise refused.
- **Unexpected server-thread termination:** `status()` detects the dead thread,
  sets `failed`, and reports a sanitized error. `recover()` or `restart()` is an
  explicit recovery action.
- **Application shutdown during a request:** the server is stopped; the HTTP
  thread is a daemon and `stop` closes the socket. A request in flight may be
  interrupted, but the manager does not report a false running state.
- **Second-terminal stop:** `python -m cli api stop` writes the private stop
  marker; the foreground `start` stops at the next poll.
- **Repeated start/stop:** idempotent; one server per manager.

---

## 9. Offline operation

The API remains loopback-only and uses no external network. `core.offline` is
unchanged. The API process opens only the local socket, local token/settings
files, and the existing local memory stores. No model download, cloud call, or
LAN exposure is added.

---

## 10. Troubleshooting

| Symptom | Meaning / next step |
|---|---|
| `disabled` | Enable the API explicitly; enabling does not start it. |
| `API_TOKEN_MISSING` | Run `token-provision --approve` or use **Create token…**. |
| `API_TOKEN_EXISTS` | Use the explicit rotation action instead of provisioning. |
| `API_CONFIG_INVALID` | Run `api validate`; fix host/port/limits. |
| `API_START_FAILED` | Port in use or local resource failure; free the port and retry. |
| `failed` after a run | The server thread died; use `recover`/`restart`. |
| `secure: null` on Windows | Expected: profile ACL is not validated by this build. |
| CLI `stop` says “Stop requested” | A foreground `start` in the same data root stops at the next poll; otherwise the marker is stale and the next `start` clears it. |

---

## 11. Known limitations

- No TLS; loopback only by design.
- No OS keychain integration.
- No Windows ACL validation (documented above).
- No daemon; cross-process stop is the cooperative `stop.request` marker, not a pid-file kill.
- No CORS.
- No rate limiter beyond body/response/time bounds.
- No encryption at rest.
- The GUI does not show the token value by design; provisioning/rotation only
  report that the operation succeeded.

---

## 12. Test procedure

Focused:

```bash
python -m pytest -q tests/test_local_api_lifecycle.py
python -m pytest -q tests/test_local_api_cli.py
xvfb-run -a python -m pytest -q tests/test_local_api_window.py
python -m pytest -q tests/test_local_api.py
```

Full gates:

```bash
python tools/validate_contracts.py
python -m pytest -q
python -m ruff check .
python -m mypy
python -m evaluation
```

The lifecycle tests use real sockets, real HTTP requests, real token files, and
real thread-liveness checks; a port conflict is a real listening socket, not a
mocked exception.

---

## 13. Packaging and configuration examples

The API package remains standard-library only. `pyproject.toml` already includes
`api*`; `fayd-al-ruh.spec` collects `api` submodules and now lists the dynamically
invoked `cli.api` module so a portable bundle can run `python -m cli api` and the
GUI's Local API window.

Example non-secret settings file (`<data>/local_api/settings.json`):

```json
{
  "actor": "fayd_al_ruh",
  "enabled": true,
  "host": "127.0.0.1",
  "max_body_bytes": 1048576,
  "max_response_bytes": 8388608,
  "port": 8765,
  "request_timeout": 30.0,
  "token_path": ""
}
```

The token is **not** in this file. An empty `token_path` means
`<data>/local_api/token.json`.

Equivalent CLI configuration:

```bash
python -m cli api configure --enable --host 127.0.0.1 --port 8765 \
  --max-body-bytes 1048576 --max-response-bytes 8388608 --request-timeout 30
python -m cli api validate
python -m cli api token-provision --approve
python -m cli api start
```

On Windows the token file inherits the user's profile ACL; this build reports
that as unverified rather than claiming a POSIX permission check.
