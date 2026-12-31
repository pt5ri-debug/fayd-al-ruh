# R8-A0.06 — Windows Verification Evidence

The real acceptance runs on a GitHub-hosted `windows-latest` runner in
`.github/workflows/react-desktop-windows.yml`. It is not replaced by Linux or
Xvfb: the native window, the WebView2 shell, and Tkinter are exercised on
Windows.

## Environment

- Runner: `windows-latest` (the workflow prints the real OS version).
- Python: 3.12, with `requirements.txt` installed.
- Node: 22, with `npm ci` and `npm run tauri:build -- --no-bundle`.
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
$env:WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS = "--remote-debugging-port=9223"
Start-Process <built app>
node ui/scripts/ui-acceptance.mjs --port 9223 --surface desktop
```

## Recorded result

The evidence is the workflow run attached to the R8-A0.06 pull request. The
final run result is recorded here after CI completes:

- Workflow run: **PENDING**
- `three_surface_acceptance`: **PENDING**
- `native_window_acceptance`: **PENDING**
- React Web UI acceptance: **PENDING**
- React Desktop UI acceptance: **PENDING**

## Required evidence fields

The final record will include:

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
- Native window: resize, minimize, restore, maximize, restore, focus, close,
  exit code.
- Every item that could not be measured, recorded as **NOT VERIFIED**.

## Known limitations

- Keyboard/Tab traversal inside the WebView2 is **NOT VERIFIED**; there is no
  approved in-app automation channel. Native focus is measured.
- The acceptance uses the built app. `npm run tauri:dev` remains a developer
  fallback; its child process tree is not part of the managed proof.
- The Windows runner is a hosted VM, not a physical desktop. It opens real
  windows and a real WebView2, but it is not a substitute for a user's own
  hardware.
