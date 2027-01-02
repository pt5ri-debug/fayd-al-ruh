# R8-A0.10.04 — Windows Tauri development spawn repair

## Confirmed cause

`ui/scripts/dev-with-runtime.mjs` called

```js
spawn('npm.cmd', ['run', 'dev:vite'], { shell: false })
```

Node 24 on Windows does not execute a `.cmd` shim without a command shell, so
the spawn failed with `EINVAL`. Because the script had no `error` handler for
Vite, the exception ended the launcher and could leave the Python runtime it had
just started behind.

## Fix

- `ui/scripts/dev-runtime-process.mjs` is the one process-building rule:
  - use `process.execPath` with npm's own `npm_execpath` JavaScript CLI when
    npm supplies it (the normal `npm run dev` path);
  - fall back to `%ComSpec% /d /s /c "npm run dev:vite"` on Windows;
  - use `npm run dev:vite` directly on Linux and macOS.
  Commands are fixed strings; no caller input reaches a shell, and
  `shell: true` is never used.
- The launcher now owns only children it starts. A reused Python runtime is
  never killed; an owned runtime and Vite are stopped together.
- Vite 1420 is checked first, so a second accidental Vite is refused.
- Spawn errors, Vite exit, runtime exit, SIGINT, SIGTERM, and Windows SIGBREAK
  all run the same idempotent shutdown. Windows stops the process tree with
  `taskkill /T /F`; Linux and macOS signal the detached process group.
- `FAYD_UI_RUNTIME` and `stdio: inherit` are preserved, so Vite still reaches
  the loopback runtime and its logs remain visible.

## Tests

- `ui/scripts/dev-runtime-process.test.mjs` covers the Windows JS-CLI path, the
  `%ComSpec%` fallback, POSIX commands, Python selection, Windows tree
  termination, POSIX process-group termination, and the already-exited case.
- The Windows workflow now runs `npm run tauri:dev` with the acceptance
  overlay, proves the Python runtime on 12000, Vite on 1420, loads the React
  workspaces through the real WebView2 CDP, asserts no `spawn EINVAL`, tears the
  tree down, checks both ports close, and starts a second time to prove no
  orphan survived.
- Local Linux checks exercised `node scripts/dev-with-runtime.mjs` directly and
  through `npm run dev`: SIGINT closed both ports, a pre-existing runtime
  survived the launcher's exit, and an occupied Vite port exited 1 after
  stopping only the runtime it had started.

No Local API route, token setting, Tauri IPC, database, model, or Tkinter/React
Web surface was changed.
