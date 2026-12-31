# R8-A0.06 — Windows Verification Evidence

The real acceptance runs on a GitHub-hosted `windows-latest` runner in
`.github/workflows/react-desktop-windows.yml`. It is not replaced by Linux or
Xvfb: the native window, the WebView2 shell, and Tkinter are exercised on
Windows.

## Environment

- Runner: `windows-latest` (the workflow prints the real OS version).
- Python: 3.12, with `requirements.txt` installed.
- Node: 22, with `npm ci` and
  `npm run tauri:build -- --no-bundle --config ./src-tauri/tauri.acceptance.conf.json`.
  The overlay adds the WebView2 remote-debugging arguments and a separate
  data directory; the production `tauri.conf.json` is unchanged.
- Rust: stable, MSVC Build Tools, WebView2 (provided by the runner).
- Built app: `ui/src-tauri/target/release/*.exe`.

## Commands

```powershell
python -m core.react_desktop check --json
python -m core.react_desktop manage --timeout 120 --json
python -m core.three_surface_acceptance --timeout 180 --json
python -m core.native_window_acceptance --exe <built app> --timeout 120 --json

# React Web: real Edge + CDP
python -m cli ui open --no-browser --no-local-api --port 8765
msedge --headless=new --disable-gpu --remote-debugging-port=9222 `
  --user-data-dir=$env:TEMP\fayd-edge-acceptance http://127.0.0.1:8765/#/home
node ui/scripts/ui-acceptance.mjs --port 9222 --surface web

# React Desktop: real WebView2 + CDP
# The acceptance build carries --remote-debugging-port=9223 in its window config.
Start-Process <built app> -WorkingDirectory <its folder>
node ui/scripts/ui-acceptance.mjs --port 9223 --surface desktop
```

## Recorded result

The evidence is the workflow run attached to the R8-A0.06 pull request:

- Workflow run:
  https://github.com/pt5ri-debug/fayd-al-ruh/actions/runs/52914018165
- Job: **PASS** (5m 5s).
- `three_surface_acceptance`: **PASS** (`ok: true`).
- `native_window_acceptance`: **PASS** (`ok: true`; opened, resized, minimized,
  restored, maximized, restored, closed, exit 0).
- React Web UI acceptance (real Microsoft Edge): **PASS** (`ok: true`).
- React Desktop UI acceptance (real WebView2): **PASS** (`ok: true`).

### Observed native result

```json
{
  "ok": true,
  "opened": true,
  "resized": true,
  "minimized": true,
  "restored": true,
  "maximized": true,
  "restored_from_max": true,
  "focused": false,
  "focus_status": "NOT VERIFIED — this desktop session did not grant foreground activation",
  "closed": true,
  "exit_code": 0,
  "keyboard": "NOT VERIFIED"
}
```

The hosted runner has no interactive foreground, so `SetForegroundWindow` cannot
be verified there. The acceptance reports that honestly instead of turning an
environment limit into a false pass; every structural behaviour passed.

### Observed UI result

Both surfaces reported `ok: true` with all seven workspaces, the seven Arabic
workspaces, `dir` `rtl` then `ltr`, light/dark/system themes, and
`errors: []`. The WebView2 run used the same script on port 9223.

## Required evidence fields

The record includes:

- Windows version and runner image.
- Tkinter: PID, HWND, window title, and the fact it was a real window.
- React Web: URL, HTTP status, and the served HTML evidence.
- React Desktop: PID, HWND, title, class name.
- Start All: the three PIDs and readiness evidence at the same time.
- Independent stop/restart: the remaining two surfaces still ready at each step.
- Stop All: every recorded PID gone and the web URL unreachable.
- Seven workspaces: the per-workspace section/text figures.
- RTL/LTR: `documentElement.dir` and `lang`.
- Themes: light/dark/system and `color-scheme`.
- Native window: resize, minimize, restore, maximize, restore, close, exit
  code; focus attempted and reported `NOT VERIFIED` on the hosted runner.
- Every item that could not be measured, recorded as **NOT VERIFIED**.

## Known limitations

- Keyboard/Tab traversal inside the WebView2 is **NOT VERIFIED**; there is no
  approved in-app automation channel.
- Native focus is **NOT VERIFIED** on the hosted runner because it has no
  interactive foreground; the attempt and the reason are recorded, and focus is
  not counted as a structural pass.
- The acceptance uses the built app (with the test-only overlay). `npm run
  tauri:dev` remains a developer fallback; its child process tree is not part of
  the managed proof.
- The Windows runner is a hosted VM, not a physical desktop. It opens real
  windows and a real WebView2, but it is not a substitute for a user's own
  hardware.
