# R8-A0.05 — React Desktop Runtime Readiness & Native Integration

Status: implementation complete; the Windows-native acceptance gate is the
`React Desktop (Windows native)` workflow, which builds and opens the real app
on a `windows-latest` runner.

## What was wrong before this phase

The repository was inspected first. The Tauri shell itself was structurally
sound — `ui/src-tauri/tauri.conf.json` already used `beforeDevCommand`/`devUrl`,
the capability file exposed only `core:default`, and `lib.rs` registered no
custom commands — but the runtime path around it had four real defects:

1. **The launcher started Tauri from the wrong folder.** `SURFACE_SPECS` ran
   `npm run tauri:dev` with the repository root as `cwd`, while `package.json`
   lives in `ui/`. The command could not find the script.
2. **Availability was a guess.** It checked only `cargo` and a Tauri binary. It
   did not check Node, npm, `node_modules`, the Tauri CLI, the Microsoft C++
   Build Tools, WebView2, or the Tauri build wiring.
3. **Vite readiness was conflated with window readiness.** A listening port
   1420 says the frontend dev server is up; it says nothing about a native
   window.
4. **There was no native proof at all.** `npm run tauri:build` succeeding was
   the only evidence, and that is a build, not a window.

## The design

### Readiness: `core/react_desktop.py`

`check_readiness(root, refresh=False)` measures every prerequisite and returns a
`Readiness` with a `Check` per item:

| Check | Required | Next step when absent |
| --- | --- | --- |
| Operating system | yes (informational) | — |
| Node.js | yes | nodejs.org |
| npm | yes | Node.js includes npm |
| `ui/node_modules` | yes | `npm ci` in `ui/` |
| Rust `cargo` | yes | rustup.rs |
| Rust `rustc` | yes | rustup.rs |
| Tauri CLI | yes | `npm ci` (dev dependency) |
| Microsoft C++ Build Tools | Windows only | Visual Studio Build Tools, Desktop development with C++ |
| WebView2 Runtime | Windows only | Microsoft WebView2 Runtime |
| Tauri config | yes | the report names the exact invalid field |
| Vite port 1420 | no | reported, explicitly *not* a window |
| Built app | no | `python -m cli react-desktop build` |

The Windows probes are read-only: `vswhere.exe` for the C++ toolset and the
`EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}` registry key (plus
the installed `EdgeWebView\Application` folder) for WebView2. Nothing is
installed or downloaded. The config check verifies the exact pair the shell
needs: `beforeDevCommand = npm run dev`, `devUrl = http://localhost:1420`,
`beforeBuildCommand`, `frontendDist`, and a main-window title.

`Readiness.describe()` prints a line per check, the Vite line with the words
*"this is not the Tauri window"*, the built-app state, and the real next steps.

### Native proof: `core/desktop_native.py`

This module answers the only question that matters for acceptance: *did a native
window open and close?*

- `iter_windows()` enumerates visible top-level windows through `EnumWindows`.
- `find_window_for_process(pid)` matches the window belonging to the app **or a
  descendant**, because `npm run tauri:dev` is the launcher's process while the
  HWND belongs to the Rust app below it.
- `launch_and_prove(exe)` starts the built executable, waits for a window whose
  title contains `Fayd Al-Ruh`, sends `WM_CLOSE`, waits for the window to
  disappear, and waits for the process exit.
- `NativeWindowProof.ok` is true only when **opened, closed, and exit code 0**.
  A timeout stops the app and reports the failure; it does not leave a process
  behind.

Off Windows the module returns an honest "only available on Windows" proof and
the CLI exits `3`; it never claims a native proof ran.

### Launcher integration: `core/application_launcher.py`

- `SurfaceSpec.working_dir` is new; React Desktop runs `npm run tauri:dev` with
  `cwd = <root>/ui`.
- Windows npm is a `.cmd` shim, so the command is `cmd /c <npm.cmd> run ...`.
- `react_desktop_availability()` now returns the measured readiness. A missing
  prerequisite is named with its next step; a ready machine is told that the
  IPC bridge is still unapproved.
- `UnifiedLauncher` takes an injectable `window_probe`. For React Desktop it
  reports:
  - `state=running, native_window=true, window_title=Fayd Al-Ruh` when the
    native window is open;
  - `state=running, native_window=false` and *"the dev process is running but
    no native window is open yet"* while Vite/Tauri are still starting.
  This is the separation the phase exists for: the dev process and the native
  window are two different facts.

### Entry points

```bash
python -m cli react-desktop status          # every prerequisite, with next steps
python -m cli react-desktop check           # exit 0 only when development is ready
python -m cli react-desktop config          # verify beforeDevCommand/devUrl
python -m cli react-desktop artifact        # where the built app is
python -m cli react-desktop dev             # npm run tauri:dev in ui/
python -m cli react-desktop build           # npm run tauri:build -- --no-bundle
python -m cli react-desktop smoke           # open the app, prove the window, close it
```

Aliases: `python -m cli desktop-runtime`. The Tkinter sidebar gains **React
Desktop readiness** and the text menu gains the same entry. The Unified Launcher
window shows the measured detail on the React Desktop card.

## Windows acceptance gate

`.github/workflows/react-desktop-windows.yml` runs on `windows-latest` and does
the complete native test, not a build-only check:

1. install Node 22, Python 3.12, stable Rust, and cache Cargo;
2. `npm ci`, `npm run typecheck`, `npm test`;
3. `npm run tauri:build -- --no-bundle` (no installer tooling needed);
4. assert `ui/src-tauri/target/release/fayd-ui.exe` exists;
5. `python -m core.react_desktop check --json` on the real runner (this checks
   the actual MSVC toolset and WebView2 registration);
6. `python -m core.desktop_native --exe ... --timeout 120 --json` — launches the
   app, waits for the real HWND, closes it with `WM_CLOSE`, and requires exit 0.

The job is the acceptance gate. A Linux run cannot substitute for it, and the
workflow is deliberately not satisfied by `npm run tauri:build` alone.

### Windows acceptance result

Run [`52855678589`](https://github.com/pt5ri-debug/fayd-al-ruh/actions/runs/52855678589)
completed successfully on `windows-latest` at commit `00d1930`:

- readiness: `missing: []`, `ready_for_dev: true`, `ready_for_build: true`,
  `native_proof_supported: true`, platform `Windows 2025Server`;
- direct proof: `opened: true`, `closed: true`, `exit_code: 0`, window
  `class_name: "Tauri Window"`, `title: "Fayd Al-Ruh"`, `visible: true`
  (HWND 327804, pid 1616);
- launcher-managed proof: `started: true`, `native_window: true`,
  `window_title: "Fayd Al-Ruh"`, `stopped: true`, `ok: true` — the launcher
  started the built app, saw the real window through its own probe, and stopped
  only the process it started.

The first Windows run (`52854675746`) also passed the build and direct native
proof; the launcher-managed step was added in the second run.

## Security and architecture boundaries

Unchanged and deliberately so:

- `ui/src-tauri/src/lib.rs` registers **no custom commands**; there is no
  generic `invoke` surface.
- `capabilities/default.json` still grants only `core:default`.
- The CSP still permits only `self`, `ipc:`, `asset:`, and the Vite dev origin.
- The launcher never starts, enables, or provisions the **Local API**; it never
  creates a token.
- D-07 remains `DESIGN PROPOSED — ACCEPTANCE PENDING`.
- No Python core, memory schema, database, or migration was changed.
- The native proof closes only the process it started; the launcher stops only
  its own `Popen` handles.

## Verification on this machine (Linux)

- `python -m pytest -q tests/test_react_desktop.py tests/test_application_launcher.py`
  — 41 passed, 2 skipped (the two window tests need a display).
- `python -m cli react-desktop status` — honest Linux report: Node, npm, UI
  dependencies, and Tauri CLI present; Rust missing; MSVC/WebView2 not
  applicable; Vite not listening; app not built.
- `python -m core.desktop_native --exe /bin/true` — exit 3, "requires Windows".
- `python -m cli react-desktop check` — exit 4, naming rustup.rs as the next step.

The Windows-native result is recorded in the PR once the workflow completes.
