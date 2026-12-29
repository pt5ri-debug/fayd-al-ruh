# R7-A0.05 — Browser Runtime Integration

**Status:** implemented; verified in Chrome 159, Microsoft Edge 159, and the Vite
dev server.

The React workspace talked to Python through one call path that assumed a
browser could reach the loopback service. That is true of a browser and false of
the desktop shell, and nothing said so: in the shell every read model degraded
into the same generic "not reachable" state, and the interface had no way to
report *which* runtime it was running in or *what that runtime may reach*.

R7-A0.05 puts a named runtime abstraction between the interface and the
transport. The interface asks a **runtime bridge** for an approved read-only
operation; the bridge for the runtime the window is really running in answers.
No security boundary was widened: the approved set is *derived* from the
versioned contract, and every operation the contract allows but this build must
not expose stays unreachable and is now named on screen.

## What was already true (inspection)

- **One transport.** `ui/src/lib/backend/desktop-call.ts` selects the route from
  a closed contract table, sends `credentials: 'omit'`, validates the
  `DesktopOperationResponse.v1` envelope, then parses the operation-specific
  result. A caller cannot pass a URL, a function name, an owner, or a token.
- **The shell has no bridge.** `ui/src-tauri/src/lib.rs` registers **no**
  custom command (`"No custom commands are registered"`), and
  `ui/src-tauri/capabilities/default.json` grants only `core:default`.
  `tauri.conf.json`'s CSP is `connect-src 'self' ipc: http://ipc.localhost`, so
  the shell cannot reach the loopback service either. There was never a Tauri
  transport to lose — only a name that implied one.
- **Thirteen approvable operations** exist in the contract (four runtime
  operations plus nine read-only, owner-free read models). Thirteen more exist
  and must stay unreachable: the owner-scoped memory operations, the audit
  trail, the character identity list, and the whole Local API/token surface.

## The runtime layer (`ui/src/lib/runtime/`)

| File | Responsibility |
| --- | --- |
| `types.ts` | `RuntimeKind`, `RuntimeBridgeState`, `RuntimeDescriptor`, `RuntimeBridge`, `DataOrigin`, and the one `refusal()` constructor. |
| `detect.ts` | `detectRuntimeKind(scope)` (the shell's own injected marker, never a user agent), `descriptorFor(kind)` — the single statement of what each runtime may reach — and `describeRuntime(scope)`. |
| `approved.ts` | `APPROVED_OPERATIONS` (13), `isApprovedOperation`, `contractAllowsExposure` (the rule the list must satisfy), and `WITHHELD_OPERATIONS` (the 13 operations this build must not expose, each with a reason key). |
| `browser.ts` | `createBrowserRuntime()` — refuses an unapproved id before any request is built, then delegates to `callDesktopOperation`. |
| `tauri.ts` | `createTauriRuntime()` — reports `not-authorized`, supports nothing, opens no connection, and answers every operation with a named `unavailable`. |
| `index.ts` | `resolveRuntimeBridge` / `resetRuntimeBridge`, `runtimeDescriptor`, `runtimeSupports`, `approvedOperationsForRuntime`, and the one call path `invokeApprovedOperation`. |

The four loaders (`app.info`, `app.features`, `health.check`, `health.ready`) and
the seven read models now call `invokeApprovedOperation`. Nothing else changed
in them: the parsers, the envelope, and the result shapes are the ones R7-A0.01
through R7-A0.04 established.

## Behaviour matrix

| | Browser runtime | Desktop shell (Tauri) |
| --- | --- | --- |
| Bridge state | `authorized` | `not-authorized` |
| Approved operations reachable | 13 of 13 | 0 of 13 |
| Transport | same-origin `POST /api/…`, `credentials: 'omit'`, no token, no owner | none — no request is built |
| Read model result | real backend result, or an honest `unavailable` when the route does not answer | named `unavailable` with the reason (no Python bridge; D-07 is design-proposed) |
| Data origin | `backend` — never demo or placeholder counts | no data |

## Where it is visible

- **Settings → Runtime → “Runtime mode”** (`ui/src/components/runtime-mode.tsx`):
  the runtime kind, the bridge state, how many approved operations this runtime
  really supports, the data-origin rule, and the statement that the interface
  never decides whether a call is authorized. In the shell the reason is named
  instead of a bare failure.
- **Settings → Runtime → “Runtime diagnostics”**: the copyable report gained the
  runtime kind, the approved-operation count, and the data origin, so a shared
  report says which runtime produced it.
- **Settings → Capabilities → “Deliberately not exposed”**: every withheld
  operation with its reason (owner-scoped / Local API / identity list), so the
  gap between "the contract has it" and "this build may not call it" is stated
  rather than implied.
- Every existing panel kept its honest states: a connected health check does not
  make a workspace card claim data the backend did not send.

## Security boundary — what enforces it

1. **Closed contract.** `desktop-call.ts` maps an `OperationId` to a fixed path;
   there is no generic invoke.
2. **Approved set derived, then pinned.** `APPROVED_OPERATIONS` may contain only
   ids for which `contractAllowsExposure` is true (transport, `readOnly`, no
   authentication, `ownerPolicy: 'none'`, an `/api/` path).
   `approved.test.ts` asserts the list is *exactly* the contract's exposable set,
   so adding an exposable operation to the contract fails the test instead of
   silently leaving it unmapped.
3. **Each bridge re-checks.** Both adapters refuse an id outside the set — the
   browser before building a request, the shell before anything.
4. **The shell IPC surface is never touched.** No `@tauri-apps/*` import exists
   anywhere in `ui/src`; `security-boundary.test.ts` asserts that, and that
   `callDesktopOperation` is referenced only by the transport it lives in and by
   `runtime/browser.ts`.
5. **The runtime layer adds no transport.** `security-boundary.test.ts` asserts
   the `runtime/` modules contain no `fetch(`, `XMLHttpRequest`, `WebSocket`, or
   `EventSource`.
6. **No credential is stored or sent.** The browser check reads the backend's
   own request log and asserts every request had **no** `Authorization` header
   and **no** token/owner field in its body; the UI's `localStorage` carries no
   token either.

## Verification (measured, this change)

Environment: the built bundle and the Vite dev server, driven over the Chrome
DevTools Protocol by a dependency-free Node script (`WebSocket` + `Runtime.evaluate`).

| Target | Result |
| --- | --- |
| Chrome 159, production build (`python3 -m http.server` on `dist/`) | 26/26 checks pass, no console errors |
| Microsoft Edge 159, production build | 26/26 checks pass, no console errors |
| Chrome 159, Vite dev server | 26/26 checks pass, no console errors |
| Chrome 159, four read routes answered by a local **test double** | 16/16 checks pass |

The checks cover: the runtime card (kind, bridge state, 13 of 13, data-origin
line, authority note, honest `unavailable` states), the withheld-operations
block (`memory.recall`, `localApi.start`), Arabic + RTL (`نمط التشغيل`,
`متصفح ويب`, `13 من 13`), the theme toggle surviving a reload, the language
surviving a reload, navigation across all seven workspaces, no stored credential,
and no console error.

The connected run proves the success path and the honesty rule together: with
the double answering `health.check`, `health.ready`, `app.info`, and
`app.features`, the panels show a connected service, the backend's own version
and Python version, and all three feature states — while the workspace cards
whose routes the double does **not** implement still report `unavailable`, and
Home invents no counts. The double's request log shows 38 requests across
`app.features`, `app.info`, `health.check`, `health.ready`, `home.status`, and
`settings.status`, **none** carrying an `Authorization` header or a
token/owner field.

### Not verified here, and why

- **A real Tauri shell run.** This container has no Rust toolchain and no
  `webkit2gtk`, so `cargo tauri` cannot build the shell. The shell path is
  covered by unit tests that simulate its injected marker
  (`detect.test.ts`, `adapters.test.ts`, `index.test.ts`), and by static
  inspection of `src-tauri/src/lib.rs`, `capabilities/default.json`, and the CSP
  — the three places that prove it has no bridge today.
- **The Local API itself.** It is opt-in, and no Python bridge is wired into the
  interface (D-07 is design-proposed). The connected run therefore used a
  labelled local test double, not the service.

## Defects found while verifying

- **The application version was labelled “Python version”.** `app.info.version`
  (the *app* version) was rendered under a "Python version" label, directly
  above a "Python runtime" row that is the actual interpreter version. Fixed in
  both languages ("Application version" / "إصدار التطبيق").
- **The runtime card repeated a label as a badge.** The second badge rendered the
  same text as its own row; it now names the operation class ("Read-only").

## Open decision for the owner

The shell reports `not-authorized` because **no approved Python bridge exists**.
Wiring one is a design decision, not a UI change: it needs a narrow, versioned
contract surface and the D-07 approval that defines it. Until then the browser
runtime is the working one, and the shell says so on screen instead of failing
generically. Nothing in this change closes that door — `resolveRuntimeBridge`
accepts an explicit bridge, so a shell that later gains an approved bridge is
wired in `index.ts` alone, with no component changing.

## Running it

```bash
cd ui
npm ci
npm run build                 # produces dist/
npx vite --port 1420          # dev server the Tauri shell expects
npm run typecheck && npm run lint && npm test && npm run build
```

The interface reports the runtime it detects on **Settings → Runtime**; no flag,
environment variable, or query parameter changes it.
