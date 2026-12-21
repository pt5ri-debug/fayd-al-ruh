# R6-A0.39 — UI Foundation Implementation Report

## 1. Scope

This phase adds the new desktop UI foundation **inside the existing Fayd Al-Ruh
repository**. It does not replace the Tkinter interface, the Python application,
the memory architecture, or any existing domain service.

The foundation is intentionally honest about integration: the Python local API
exists, but no approved desktop bridge exists yet. The Home screen therefore
reports **Not connected** and names the exact blockers.

No database migration, model download, training run, or Python behavior change
was performed.

## 2. Implemented stack

| Layer | Choice |
| --- | --- |
| UI runtime | React 19.3 |
| Language | TypeScript 5.9, strict |
| Build tool | Vite 7.3 |
| Desktop shell | Tauri 2.13 scaffold |
| Styling | Tailwind CSS 4.3 |
| Primitives | Radix UI behind locally owned shadcn-style components |
| Icons | Lucide React |
| Tests | Vitest 5 + Testing Library + jsdom |
| Lint | ESLint 10 + typescript-eslint |

The UI lives in `ui/`. Tauri configuration lives in `ui/src-tauri/`.

## 3. Delivered application shell

- Responsive application shell with a sticky header, desktop sidebar, mobile
  navigation menu, main landmark, and footer status.
- Home-first navigation. The planned Knowledge, Learning, Companions, and Models
  workspaces are visible as disabled direction only; they do not pretend to be
  working screens.
- Skip link to the main content.
- Profile/preferences entry point.
- Preferences dialog with language and appearance selectors.
- About dialog with the build version and stack.
- Light, dark, and system appearance.
- English LTR and Arabic RTL, including document `lang`/`dir` updates and
  logical start/end spacing.
- Mixed-text isolation for identifiers and bilingual content.
- Notification region with live status semantics.
- Honest backend status card and integration dialog.

## 4. Design system

`ui/src/styles.css` defines the semantic token set for light and dark
appearances: background, foreground, card, popover, primary, secondary, muted,
accent, destructive, success, warning, info, border, input, ring, sidebar, gold,
radius, and font stacks.

The shared primitives are in `ui/src/components/ui/`:

- Button and icon button
- Input, textarea, and label
- Select
- Dialog, confirm dialog, and dialog footer/header
- Dropdown menu
- Tooltip
- Card and card sections
- Badge
- Separator
- Table
- Status indicator
- Loading, empty, error, and unavailable states
- Notification provider
- Skeleton

`ui/components.json` records the shadcn/ui conventions and aliases so future
components can be added consistently.

## 5. Language and direction

`ui/src/lib/i18n/translations.ts` contains the English and Arabic UI strings.
`ui/src/lib/i18n/i18n-provider.tsx` updates the document language and direction,
persists the locale locally, and exposes the translation function.

`ui/src/lib/i18n/direction.ts` provides:

- locale-to-direction mapping;
- Arabic/English script detection;
- mixed-direction detection;
- a fallback for neutral text such as numbers.

The UI uses Tailwind logical properties (`ms-`, `me-`, `ps-`, `pe-`, `start-`,
`end-`, `text-start`, `text-end`) rather than left/right assumptions.

## 6. Accessibility implementation

Implemented:

- semantic header, navigation, main, and footer landmarks;
- skip link;
- visible focus rings;
- Radix dialogs with focus containment, Escape close, and focus restoration;
- keyboard-operable menus and selects;
- labels for form controls;
- accessible names for icon-only buttons;
- live regions for notifications and loading states;
- reduced-motion CSS;
- Arabic RTL as a real document direction change.

This is an implementation scope, **not a WCAG conformance claim**.

## 7. Python integration boundary

The Python local API remains authoritative. The UI does not call it.

Current blockers:

1. No approved Tauri IPC command contract exists for Python operations.
2. The loopback Python API emits no CORS headers, so the browser preview cannot
   call it directly.
3. The bearer token is owner-only file material and must never be exposed to
   React.
4. No desktop authentication or IPC protocol has been approved.

The Tauri shell registers **no custom commands**. There is no generic `invoke`
surface. The CSP allows only the local app, Tauri IPC, and the Vite development
origin.

### Required next step

Before implementation, the owner must approve a narrow contract that:

- keeps the Python token inside the Rust process;
- validates every command argument;
- maps only the required operations;
- returns typed, versioned data;
- writes an audit record for privileged or state-changing calls;
- preserves the existing persona isolation and Natasha privacy policy.

## 8. Security boundaries preserved

- The UI never reads SQLite directly.
- The UI does not duplicate Python memory, ownership, or learning rules.
- Navigation visibility is not authorization.
- No administrative or memory-owner operation is exposed.
- No Natasha-private operation is exposed.
- No Python token is placed in React, `localStorage`, a URL, or a log.
- The desktop shell has no generic IPC proxy.

## 9. Tauri status

The Tauri 2 scaffold is present:

- `ui/src-tauri/Cargo.toml`
- `ui/src-tauri/build.rs`
- `ui/src-tauri/src/main.rs`
- `ui/src-tauri/src/lib.rs`
- `ui/src-tauri/tauri.conf.json`
- `ui/src-tauri/capabilities/default.json`
- generated PNG/ICO icons

The native build is **not verified in this environment**. `npm run tauri --
info` reports that `rustc`, `cargo`, `webkit2gtk-4.1`, and `rsvg2` are missing.
The browser/Vite build is verified.

## 10. Verification performed

From `ui/`:

```bash
npm run typecheck   # passed
npm run lint        # passed with 5 Fast Refresh warnings, 0 errors
npm test            # 9 files, 16 tests passed
npm run build       # passed; production bundle written to ui/dist
npm audit --omit=dev --audit-level=high  # 0 vulnerabilities
npm run tauri -- info                    # config recognised; native prerequisites missing
```

The Fast Refresh warnings come from files that intentionally export both a
component and its context/hook or variant helper. They do not fail lint.

The production UI was also served from `ui/dist` and inspected in the browser in
English LTR, Arabic RTL, light appearance, dark appearance, the preferences
dialog, and the integration-status dialog.

## 11. Files added or changed

Added:

- `ui/` application and Tauri scaffold.
- `ui/README.md`.
- `docs/ui/UI_FOUNDATION_R6_A0_39.md`.
- `.gitignore` entries for UI dependencies and build output.

Changed:

- `.gitignore`.
- `README.md` (short pointer to the UI foundation).

No Python module, test, database schema, migration, model artifact, or Tkinter
window was modified.

## 12. Known limitations

- Python integration is intentionally not connected.
- Tauri native compilation is not verified here.
- Only the Home workspace is implemented; other navigation entries are planned
  and disabled.
- UI preferences use webview-local storage. The Python settings bridge is a
  future integration item.
- No screenshot-based visual regression suite yet.
- No end-to-end desktop test yet.

## 13. Recommended next phase

1. Owner approves the narrow Tauri IPC contract and the Python endpoint set.
2. Implement the Rust command layer and the Python-side contract tests.
3. Add the first read-only integration (for example, application/version status)
   behind the approved contract.
4. Add end-to-end tests for the desktop shell and the Python bridge.
5. Continue screen-by-screen migration only after parity and accessibility
   gates are defined.
