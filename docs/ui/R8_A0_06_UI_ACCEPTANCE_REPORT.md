# R8-A0.06 — UI Acceptance Report

This report separates what was measured in a real browser from what was measured
on the Windows runner and what was not verified.

## Seven workspaces (real Chromium, React Web)

Command:

```bash
python -m cli ui open --no-browser --no-local-api --port 8765
chromium --headless=new --no-sandbox --disable-gpu \
  --remote-debugging-port=9222 --user-data-dir=/tmp/fayd-chromium-profile \
  http://127.0.0.1:8765/#/home
node ui/scripts/ui-acceptance.mjs --port 9222 --surface web
```

Measured result (`ok: true`, zero JavaScript errors):

| Workspace | Root present | Sections | Text length |
| --- | --- | ---: | ---: |
| Home | yes | 3 | 5643 |
| Conversation | yes | 1 | 2221 |
| Memory and knowledge | yes | 2 | 2871 |
| Learning | yes | 2 | 6291 |
| Characters | yes | 1 | 2542 |
| Studios | yes | 1 | 2187 |
| Settings | yes | 1 (Capabilities tab) | 10978 |

Every workspace was reached by its own navigation button (Home by the opening
route), its design-system root `[data-workspace="…"]` appeared, and its content
was non-empty. Settings was opened on its **Capabilities** tab so its shared
section scaffold was exercised, exactly as the design-system test does.

The harness also records `scrollWidth == clientWidth` for every workspace
(765 px in the headless viewport), so no horizontal overflow was observed.

## Language and direction

| Check | Result |
| --- | --- |
| English | `dir="ltr"`, `lang="en"` |
| العربية | `dir="rtl"`, `lang="ar"` |
| Switch back to English | `dir="ltr"` |
| Navigation / page layout | mirrored by the shared `dir` attribute |
| Mixed text / numbers | rendered by the same DOM; no console exception |
| Inputs / fields | same layout pass; no horizontal overflow measured |

The switch used the header's **العربية** / **EN** controls, not a reload. After
the switch, every one of the seven workspaces was opened again by its Arabic
navigation label, and each Arabic root rendered real content:

| Arabic workspace | Label | Text length |
| --- | --- | ---: |
| Home | الرئيسية | 4634 |
| Conversation | المحادثة | 1736 |
| Memory and knowledge | الذاكرة والمعرفة | 2550 |
| Learning | التعلّم | 5456 |
| Characters | الشخصيات | 2140 |
| Studios | الاستوديوهات | 1844 |
| Settings | الإعدادات | 995 |

The Arabic run was a real DOM assertion, not a CSS-only check.

## Themes

| Theme | Measured |
| --- | --- |
| Light | `theme=light`, `colorScheme=light`, `dark=false` |
| Dark | `theme=dark`, `colorScheme=dark`, `dark=true` |
| System | `theme=system`, resolved to the headless machine's light preference (`colorScheme=light`, `dark=false`) |
| Toggle | the header control flipped `html.dark` in one click |
| Stale paint | no stuck section was observed; the theme provider updates the root class and `color-scheme` together |

## Interactions

- Seven navigation buttons were clicked; each workspace's root appeared.
- The Settings **Capabilities** tab was clicked and its shared section rendered.
- The language switch was clicked twice (Arabic, then English).
- The theme toggle was clicked once; light/dark/system were then set explicitly
  through the app's own saved preference and a reload.
- No `Runtime.exceptionThrown` and no `console.error` was recorded in any of
  these interactions.

## Native window (Windows)

The native behaviour is measured separately by
`python -m core.native_window_acceptance --exe <built app> --json`:
opened, resized, minimized, restored, maximized, restored from maximize, and
closed with `WM_CLOSE` and exit code 0. The actual Windows result is recorded in
`R8_A0_06_WINDOWS_VERIFICATION_EVIDENCE.md` (job **PASS**, 5m 5s).

**Keyboard/Tab traversal is `NOT VERIFIED`**: the project has no approved in-app
automation channel, and a keystroke was not observed. **Native focus is also
`NOT VERIFIED`** on the hosted runner because it has no interactive foreground;
the attempt and the reason are recorded rather than counted as a pass.

## React Desktop DOM

The same acceptance script runs against the WebView2 DevTools endpoint on the
Windows job. Wry sets its own `AdditionalBrowserArguments`, so the environment
variable is ignored; the job builds with the test-only overlay
`ui/src-tauri/tauri.acceptance.conf.json`, which adds
`--remote-debugging-port=9223`, `--remote-allow-origins=*`, and a separate
WebView2 data directory. The production `tauri.conf.json` is unchanged; this is
a test-build capability only, adding no Tauri command, no `invoke()`, and no
application IPC.

Measured result on run
[52914018165](https://github.com/pt5ri-debug/fayd-al-ruh/actions/runs/52914018165):
**PASS** (`ok: true`), all seven workspaces in English and Arabic, `dir=rtl`
then `ltr`, light/dark/system themes, and `errors: []`. A runner without the
overlay records `NOT VERIFIED` rather than inferring from React Web.

## Quality gates

- `npm run typecheck`: pass.
- `npm run lint`: 0 errors (6 pre-existing Fast Refresh warnings).
- `npm test`: pass (the UI quality gate).
- `npm run build`: pass (see the Windows build step and local build evidence).
- `python -m pytest -q tests/test_application_launcher.py`: 28 passed,
  2 skipped (display-dependent).
- `python -m pytest -q tests/test_three_surface_acceptance.py`: 10 passed.
- `python -m pytest -q tests/test_native_window_acceptance.py`: 4 passed.

## Issues found and handled

1. A process-only status could claim React Web was ready while its server was
   not answering. The launcher now requires a real HTTP `200` and an HTML body.
2. Tkinter had no readiness evidence at all. It now requires the real
   `Fayd Al-Ruh` window; a process with no window is `running (not ready)`.
3. React Desktop already had an HWND probe; it is now part of the same
   `ready`/`evidence` contract as the other two.
4. Settings exposes its shared sections only after its tab is selected; the UI
   acceptance selects **Capabilities** before asserting the section count.
