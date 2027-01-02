# Fayd Al-Ruh desktop UI

This is the new desktop interface foundation for Fayd Al-Ruh. It is part of the
repository, not a standalone prototype.

- **React 19** with **TypeScript strict**.
- **Tauri 2** shell scaffold in `src-tauri/`.
- **Tailwind CSS 4** design tokens in `src/styles.css`.
- **Radix UI** primitives behind locally owned, shadcn-style components in
  `src/components/ui/`.
- English LTR and Arabic RTL at the application level.
- A grouped workspace navigation: Home, Conversation, Memory and knowledge,
  Learning, Characters, Studios, and Settings.
- Responsive shell: an icon rail at `lg`, the full grouped sidebar at `xl`, and
  a mobile navigation menu with language, preferences, and about actions.
- Deep-linkable workspaces (`#/conversation`, `#/memory`, ...) with browser
  back/forward support and a remembered last workspace.
- Real local view controls on the workspace screens: filter the character cast by
  sharing policy, memory stores by lifetime, learning capabilities by role,
  studios by work type, and answering characters by runtime.
- Tkinter remains the default interface until functional parity and explicit
  owner approval.

## Requirements

- Node.js 20 or newer.
- npm 10 or newer.
- Optional for the desktop shell: a Rust toolchain and the platform webview
  dependencies required by Tauri 2. On Windows this means the **Microsoft C++
  Build Tools** (Desktop development with C++) and the **WebView2 Runtime**
  (normally present on Windows 10 and later).

The current environment has Node and npm. `npm run tauri -- info` reports that
`rustc`, `cargo`, `webkit2gtk-4.1`, and `rsvg2` are missing, so the Tauri shell
is scaffolded but its native build is not verified here.

Run the project's measured gate before building:

```bash
cd ..
python -m cli react-desktop status   # every prerequisite and its next step
python -m cli react-desktop check    # exit 0 only when development is ready
```

A listening Vite server is not a Tauri window. The native proof opens the built
app, waits for the real HWND, closes it, and requires a clean exit:
`python -m cli react-desktop smoke` (Windows).

The production build splits React, Radix, icons, and common vendor code into
separate chunks, and loads each non-Home workspace on demand. Home stays eager so
the first screen is immediate.

## Launch from the project

The project ships a launcher that serves the **built** workspace, so a user does
not have to know Vite or keep a development server running:

```bash
python -m cli ui            # build if needed, serve on loopback, open the browser
python -m cli ui status     # source/build state, without starting a server
python -m cli ui build      # run the frontend's own build
python -m cli ui open --no-browser --port 8765
```

The Tkinter window exposes the same launcher as the visible sidebar action
**AI Interaction → React workspace (new UI)**, so the built workspace can also be
opened from the application a user already runs. `--no-wait` is the internal
variant that action uses: the server keeps running while the window stays open.

This is an opt-in surface. `python -m cli gui` still opens Tkinter, which remains
the default interface. The launcher serves `ui/dist` plus twelve fixed same-origin
read-only status and workspace-read-model routes; it has no generic Python proxy
and fabricates no backend data. A wheel and the portable bundle carry `ui/dist` as a read-only data asset;
a source checkout builds it when it is missing or stale.

## One owner, one machine

This is a **single-owner** desktop application, not a multi-user platform. There is
no registration, no login, no username, no access code, and no user switching: the
window opens directly on the owner's workspace. The header carries an
**application** menu (Preferences, About), not a user profile.

Removing user-facing sign-in removes no internal control. The Local API keeps its
bearer token in Python only, requires a loopback `Host` header, refuses non-loopback
binds, and the React side never receives a token, a token path, or an owner key
(it sees `token_provisioned` / `token_valid` booleans and nothing else). Memory
ownership, Natasha's private isolation, and the Broker boundaries are unchanged,
and D-07 (profile-to-owner mapping) remains the gate for every owner-scoped
capability.

## View the workspace in a hosted web preview

A remote or containerised environment usually exposes a port instead of a local
browser. Use the **static preview**, which serves the built bundle:

```bash
cd ui && npm ci && npm run build     # once, when ui/dist is missing
cd ..
python -m cli ui preview --port 12000 --no-browser   # binds 127.0.0.1 by default
```

The preview binds **loopback by default**, like every other local service. A
container whose port is forwarded cannot reach a loopback bind, so that case names
the wildcard interface explicitly — an opt-in, never a default:

```bash
python -m cli ui preview --host 0.0.0.0 --port 12000 --no-browser
```

Then open the environment's forwarded URL for that port.

The preview is a **viewing surface only**. It never starts the Local API and it
refuses every bridge route (`POST /api/...` and `GET /api/...` answer `404`), so no
token, owner, memory, learning, or character data is reachable from the interface
the preview binds. The screens therefore report their honest "not connected"
state; the Python health card says the check failed, because it did.

To see the workspaces with live read models, run the loopback launcher on the
machine itself and open `http://127.0.0.1:<port>/#/home`:

```bash
python -m cli ui
```

That loopback server is the only transport for the bridge: it requires a loopback
`Host` header, has no CORS headers, and never forwards the bearer token.

## Development

```bash
cd ui
npm install
npm run dev
```

Vite serves the browser preview at `http://localhost:1420`. The preview and the
project launcher are the same React application; the difference is that the
launcher serves the production `ui/dist` build.

## Verification

```bash
cd ui
npm run typecheck
npm run lint
npm test
npm run build
```

`npm run lint` currently exits successfully with six Fast Refresh warnings
from files that intentionally export both a component and its context/hook or
variant helper. They are warnings, not lint errors.

## Desktop shell

```bash
cd ui
npm run dev          # Python runtime on 127.0.0.1:12000, then Vite
npm run tauri:dev    # the same runtime, inside the Tauri window
npm run tauri:build
```

`npm run dev` starts the real Python runtime (or reuses one already on the
port) and proxies `/api` to it, so the browser keeps one origin and the
HttpOnly session cookie. The built Tauri app loads the same Python-served
workspace at `http://127.0.0.1:12000`; start that service first with
`python -m cli ui open --no-browser --no-local-api --port 12000`.

On Windows the launcher reaches npm through its JavaScript CLI when npm
provides `npm_execpath`, with `cmd.exe /d /s /c` as the documented fallback. It
never spawns the `npm.cmd` shim directly (Node 24 rejects that with
`spawn EINVAL`) and never enables `shell: true`. Vite keeps port 1420 as its
exclusive development port; an occupied port is refused with a readable
message before Tauri starts. Ctrl+C and a Vite failure stop only the runtime
and Vite this launcher started; a runtime it reused is left running.

These commands require Rust and the Tauri platform prerequisites. The shell
registers **no custom IPC commands**. There is no generic `invoke` surface.

## Information architecture

The desktop shell is organized around the real project capabilities, not a flat
list of placeholder links:

| Group | Workspace | Responsibility |
| --- | --- | --- |
| Workspace | **Home** | Operational overview, status, and workspace entry points. |
| Workspace | **Conversation** | Answering characters, transcript canvas, and the governed message composer. |
| Knowledge | **Memory and knowledge** | Working, episodic, semantic, and procedural memory; concept graph; local corpus. |
| Knowledge | **Learning** | Curriculum, evaluation gate, Training Center, continuous learning, study, and consolidation. |
| Characters | **Characters** | Seven independent personas, the project model, and the isolation policy. |
| System | **Studios** | Code, presentations, documents, knowledge, training, 3D scenes, companions, and workplace. |
| System | **Settings** | Language, direction, appearance, build information, and integration boundaries. |

Every screen states what is **not** connected. Thirteen read-only operations are
live: `health.check`, `health.ready`, `app.info`, `app.features`, the seven
workspace read models (`home.status`, `conversation.status`, `memory.status`,
`learning.status`, `characters.catalog`, `studios.status`, `settings.status`),
and the two safe workspace workflows (`knowledge.search`,
`learning.curriculum`).
The screens do not fabricate a transcript, a memory record, a character
configuration, a training result, or a studio operation. This is deliberate: the
Python core is authoritative, and the UI must not imply a bridge that does not
exist.

The filters and deep links are **presentation and navigation only**. They do not
read memory, change ownership, or widen access. They move between screens and
narrow the already-authored static descriptions the screen owns.

## Python integration boundary

The Python application is authoritative for AI, domain, memory, learning, and
business behavior. This foundation calls it through twelve fixed same-origin
read-only routes only. It has no generic Python proxy and no owner-scoped route.

`knowledge.search` is **not** one of them: the owner decision D-C (recorded in
`docs/architecture/R7_A0_08_…DECISIONS.md` §0) excludes it, and R7-A0.10 enforced
that — the bridge serves no route for it (the path answers `404`), the interface
holds no loader for it, and the memory workspace shows a note instead of a search
box. No substitute endpoint or indirect search was added.

Current boundaries are documented in the UI and in
`docs/architecture/R7_A0_03_READ_ONLY_CAPABILITIES.md`:

- No generic Tauri IPC contract for Python operations.
- The loopback Python API emits no CORS headers, so browser preview cannot call
  it directly; the same-origin desktop launcher is the only transport.
- The bearer token is owner-only file material and must never be exposed to
  React; these routes neither read nor forward it.
- No desktop authentication or owner-selection protocol has been approved.

The Home screen reports the real health/readiness state and does not fake a
connection, a count, or a successful operation.

## Security rules for future work

1. Keep the Python token inside the native process. Never put it in React state,
   `localStorage`, a query string, or a log.
2. Add narrow, named Tauri commands only after the owner approves the contract.
3. Validate every command argument in Rust before calling Python.
4. Do not expose a generic HTTP proxy or a generic `invoke` command.
5. Do not let the UI read SQLite directly or duplicate Python memory/ownership
   rules.
6. Treat navigation visibility as presentation, never authorization.
7. Preserve Natasha's private-memory boundary and the existing persona
   isolation policy.

## Structure

```
ui/
  src/app/               application composition and shell
  src/components/        shared shell, filters, cards, and UI primitives
  src/features/home/     the Home workspace
  src/features/conversation/  conversation workspace
  src/features/knowledge/     memory and knowledge workspace
  src/features/learning/      learning workspace
  src/features/characters/    character workspace
  src/features/studios/       studio directory
  src/features/settings/      interface and boundary settings
  src/lib/backend/       the honest backend status boundary
  src/lib/i18n/          English/Arabic translations and direction
  src/lib/settings/      local UI preferences only
  src/lib/theme/         light/dark/system appearance
  src-tauri/             Tauri 2 shell (no custom commands)
```

## UI acceptance

`ui/scripts/ui-acceptance.mjs` drives an already-running surface through the
Chrome DevTools Protocol. It adds no dependency and starts no server; the Windows
workflow starts React Web with Microsoft Edge and React Desktop with WebView2,
then runs it against each endpoint. WebView2 needs the test-only
`src-tauri/tauri.acceptance.conf.json` overlay: Wry sets
`AdditionalBrowserArguments` itself, so the `WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS`
environment variable is ignored. The production `tauri.conf.json` is unchanged.

It opens all seven workspaces by their own navigation labels, asserts each
design-system root and its content, opens all seven again in Arabic, and checks
light, dark, and system themes. It fails on any JavaScript exception or
`console.error`. It never reads a token, an owner record, or the Local API.

```bash
node ui/scripts/ui-acceptance.mjs --port 9222 --surface web
node ui/scripts/ui-acceptance.mjs --port 9223 --surface desktop
```

## Accessibility scope

The foundation implements semantic landmarks, a skip link, keyboard-operable
Radix dialogs/menus/selects, visible focus rings, logical start/end spacing for
RTL, mixed-text isolation, live status regions, and reduced-motion CSS. Filter
controls use `aria-pressed` and report their result count in a polite live
region. Dialogs cap their height to the viewport and scroll inside themselves on
short screens. The mobile navigation carries language, preferences, and about so
those controls remain reachable when the header condenses. It does not claim
WCAG conformance.
