# R8-A0.04 — Unified Application Launcher & Runtime Integration

## 1. What this phase adds

One entry point that runs the project's three interfaces **side by side**, while
keeping each interface independent:

| Surface | Kind | Command | Independence |
| --- | --- | --- | --- |
| **Tkinter Desktop** | process | `python -m cli gui` | the original program, every function kept |
| **React Web** | local service | `python -m cli ui open --no-local-api` | the Desktop UI Bridge, served in-process by the launcher |
| **React Desktop** | process | `npm run tauri:dev` | the React + Tauri shell; its IPC bridge is still unapproved |

The launcher is **not** a new application, a new permission layer, or a
replacement for any interface. It owns lifecycle only.

## 2. The four governing decisions

1. **No interface depends on another.** Tkinter starts without React Web, React
   Web starts without Tauri, and the React Desktop shell starts without either.
2. **A failure is local.** A surface that cannot start is reported with its real
   next step; the others keep running. `start_all` calls each surface's own
   `start`, and each returns its own status.
3. **The launcher owns no Local API power.** It never enables, provisions,
   rotates, or authenticates the Local API. The web starter is called with
   `start_local_api=False` and `runtime=None`, so the bridge is served without a
   Local API runtime. The Local API window and its confirmations remain the only
   path.
4. **Only owned processes are stopped.** The launcher records the exact
   `Popen` handles it created (and the web session it started). `stop` looks up
   that record; it never scans by name, never signals a PID it did not spawn, and
   never calls `pkill`/`killall`.

## 3. Files

- `core/application_launcher.py` — the engine. `SURFACE_SPECS`,
  `UnifiedLauncher`, `Availability`, `SurfaceStatus`, `LauncherReport`,
  `launcher_status`; injectable `spawn`, `web_starter`, and availability probes.
- `cli/launcher.py` — the headless entry point:
  `python -m cli launcher status|surfaces|start|window`.
- `gui/launcher.py` — the Tk-free `LauncherService` the window and the CLI share.
- `gui/launcher_dialog.py` — the Unified Launcher window (three cards, Start/Stop
  per card, Start all / Stop all, honest status lines).
- `gui/actions.py` + `gui/app.py` — the sidebar **Unified Launcher** entry.
- `cli/menu.py` + `cli/__main__.py` — the menu entry and the `launcher` /
  `unified-launcher` commands.
- `tests/test_application_launcher.py` — 27 tests, including a real Tk + real
  React Web proof under a display.

## 4. Commands

```bash
python -m cli launcher status            # what can start here, and why not
python -m cli launcher surfaces          # the three interfaces and their commands
python -m cli launcher start             # start all three, then Ctrl+C to stop
python -m cli launcher start --surface tkinter --surface react-web
python -m cli launcher start --once      # start, report, stop only what it started
python -m cli launcher window            # the Unified Launcher window
```

In the main Tk window, the sidebar's **System** group carries **Unified
Launcher**; the window and the CLI drive the same `LauncherService`.

## 5. Evidence measured on this machine

Environment report (no display in the container, and no Rust toolchain):

```text
Fayd Al-Ruh — Unified Launcher
  principle: each interface is independent; one failure never stops another.
  Tkinter Desktop      unavailable  No display is set. Start a desktop session or run under xvfb-run.
  React Web            ready        The React bundle is ready at /workspace/project/fayd-al-ruh/ui/dist.
  React Desktop        unavailable  The Rust toolchain (cargo) is not installed.
  Local API: not started by this launcher, and never provisioned by it.
```

The real proof runs under `xvfb-run` and starts the **real** commands:

```text
$ xvfb-run -a python -m pytest -q tests/test_application_launcher.py
27 passed

$ xvfb-run -a python -m pytest -q tests/test_application_launcher.py \
      -k real_tkinter_and_react_web -v
tests/test_application_launcher.py . [100%]
1 passed
```

That test starts `python -m cli gui` as a child and the real Desktop UI Bridge
server, asserts both are running, stops the Tk child, asserts the web server is
**still** running, then stops the web server. The React Web test uses the real
bundle at `ui/dist`; a separate test uses a long-running child as a Tk stand-in
when no display is available.

The same thing end to end through the CLI:

```text
$ xvfb-run -a python -m cli launcher start --surface tkinter --surface react-web --once
Fayd Al-Ruh — Unified Launcher session
  Tkinter Desktop      running      Started by this launcher (pid 15364).
  React Web            running      Served by this launcher; the Local API was not started.
                       http://127.0.0.1:43279/#/home
  React Desktop        unavailable  The Rust toolchain (cargo) is not installed.
  stopped: react-web, tkinter
```

Both interfaces were up at once; the launcher then stopped exactly the two it
had started and left React Desktop alone.

The ownership rule is pinned separately: `stop` returns `False` and calls no
`terminate` for a process the launcher did not spawn, and an already-exited
process is not terminated.

## 6. What is deliberately not changed

- **Local API**: no code path, window, token, confirmation, or default was
  changed. The launcher cannot start it.
- **D-07 / owner-scoped capabilities**: untouched. The React Web bridge still
  exposes only the 12 read-only operations; the launcher does not add a route.
- **Tauri IPC**: still structural. React Desktop is reported as
  environment-dependent and its IPC bridge remains unapproved.
- **Existing servers**: the launcher does not stop any process it did not start,
  so a preview or another development server is left alone.
- **Python core, memory schema, DB, migrations**: untouched.

## 7. Honest limits

- Tkinter needs a display. The launcher reports that need instead of failing
  silently.
- The React Desktop surface needs `cargo` and the Tauri CLI. On a machine
  without them it is reported `unavailable` with that exact reason; the other two
  surfaces are unaffected.
- The web surface is served **by the launcher process** (a background thread), so
  it lives as long as the launcher. That is deliberate: the launcher owns it and
  can stop it without guessing.
- The launcher is a supervisor, not a daemon. There is no cross-process
  `stop <pid>` command, because a new process cannot prove it owns a PID, and
  guessing would violate the ownership rule.
