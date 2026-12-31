# R8-A0.06 — Three-Surface Concurrent Runtime

This phase turns the three interfaces from separately startable pieces into one
managed runtime. It does **not** merge them, does not make one depend on another,
and does not change the approved architecture.

## The three surfaces

| Surface | What it is | Command | Readiness evidence |
| --- | --- | --- | --- |
| **Tkinter Desktop** | The original, complete Tkinter program | `python -m cli gui` | A real top-level Tk window titled `Fayd Al-Ruh`, owned by the launched PID |
| **React Web** | The React workspace served by the Python Desktop UI Bridge | `python -m cli ui open --no-browser --no-local-api` | An HTTP `200 text/html` answer from the loopback URL |
| **React Desktop** | The React + Tauri 2 native shell | built app from `ui/src-tauri/target/release`, else `npm run tauri:dev` in `ui/` | A real native HWND owned by the launched process (or its child) |

A Vite server is **not** evidence of React Desktop. A process handle is **not**
evidence of a window. The launcher now exposes `ready` and `evidence` on every
surface, and `Start All` is judged by those fields, not by `state == running`.

## Lifecycle rules

- The launcher owns only the processes and the web server it started.
- `Stop` stops one surface; the other two are never touched.
- `Stop All` stops every owned surface, then verifies each recorded PID is gone
  and the web URL no longer answers.
- A second `Start All` reuses a running surface (same PID) instead of spawning a
  duplicate.
- A second `Stop All` is a safe no-op.
- Closing the launcher calls `shutdown()` and releases every owned surface.
- No name-based kill (`Stop-Process -Name python`, `pkill node`) is used.
- A failure in one surface is reported and does not stop a sibling.

## Readiness implementation

`core/application_launcher.py` gained:

- `SurfaceStatus.ready` and `SurfaceStatus.evidence`;
- `LauncherReport.ready`;
- `probe_web_ready(url)` — a real loopback HTTP GET that requires `200`,
  `text/html`, and an HTML body;
- `UnifiedLauncher.wait_for_ready(keys, timeout, poll_interval)`;
- `UnifiedLauncher.ready_keys()`;
- a `tkinter_window_probe` seam (Windows native by default) and a
  `web_health_probe` seam, so tests inject evidence without a display or a
  browser.

The Tkinter probe uses the project's existing native-window enumeration with
the title `Fayd Al-Ruh`. The React Desktop probe uses the same enumeration on
the launched process and its descendants. The web probe strips the SPA hash and
checks the served root document.

## Acceptance harness

`core/three_surface_acceptance.py` drives the real `UnifiedLauncher`:

1. `Start All`, wait for evidence on all three.
2. `Start All` again and assert the PIDs did not change.
3. For each surface: stop it, assert the other two are still ready, restart it,
   assert all three are ready again.
4. `Stop All`, verify recorded PIDs are gone and the web URL is unreachable.
5. `Stop All` again and assert it is a no-op.
6. Two complete start/stop cycles.
7. Start all, call `shutdown()`, and assert every surface is gone.

It is headless and read-only with respect to product data: no Local API start,
no token, no database, no memory record, no Tauri command, no IPC.

CLI:

```bash
python -m cli three-surface --timeout 180 --json
python -m core.three_surface_acceptance --timeout 180 --json
```

The real acceptance requires Windows. On another host the harness reports
`BLOCKED` (exit 3) rather than pretending a native window was proven.

## What was verified on this checkout

- `python -m pytest -q tests/test_application_launcher.py` — 28 passed,
  2 skipped (display-dependent window tests).
- `python -m pytest -q tests/test_three_surface_acceptance.py` — 10 passed.
- The real React Web surface answered `HTTP 200` and served the built HTML
  (`probe_web_ready` test).
- The real Chromium UI acceptance opened all seven workspaces, switched to
  Arabic RTL and back to LTR, and moved through light, dark, and system themes
  with zero JavaScript errors. See `R8_A0_06_UI_ACCEPTANCE_REPORT.md`.
- The Windows concurrent runtime is exercised by
  `.github/workflows/react-desktop-windows.yml`; run
  [52914018165](https://github.com/pt5ri-debug/fayd-al-ruh/actions/runs/52914018165)
  passed the job in 5m 5s with `three_surface_acceptance` `ok: true` — all three
  surfaces ready at once, independent stop/restart, and Stop All with no orphan.
  The full evidence is in `R8_A0_06_WINDOWS_VERIFICATION_EVIDENCE.md`.

## Boundaries

- Tauri commands and `invoke()`: unchanged (none added).
- `capabilities/default.json`: unchanged (`core:default` only).
- Browser Bridge: unchanged; `knowledge.search` remains excluded.
- Local API: unchanged; the launcher never enables, provisions, or
  authenticates it.
- D-07: unchanged and still mandatory.
- Natasha: no private memory, learning, or character data is read.
- Database/schema/migrations: untouched.
- `data/romance/romance.db`: never opened.
