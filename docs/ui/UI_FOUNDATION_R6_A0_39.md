# R6-A0.39 — UI Foundation Implementation Report

> **Correction (R6-A0.40).** This report originally stated that no Python module,
> test, or Tkinter window was modified and that no Python behavior changed. That
> was inaccurate: R6-A0.39 also changed 18 non-UI files, including one behavioral
> Python change in `gui/character_evaluation.py` (removed in R6-A0.40) and five
> test files (two behavioral, three import-order/spacing). See §14 for the
> corrected scope. The original wording is quoted there
> for historical traceability rather than silently rewritten.

## 1. Scope

This phase adds the new desktop UI foundation **inside the existing Fayd Al-Ruh
repository**. It does not replace the Tkinter interface, the Python application,
the memory architecture, or any existing domain service.

The foundation is intentionally honest about integration: the Python local API
exists, but no approved desktop bridge exists yet. The Home screen therefore
reports **Not connected** and names the exact blockers.

No database migration, model download, or training run was performed. The
original sentence also claimed no Python behavior change; that claim was
inaccurate. See §14 for the corrected scope.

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
The R6-A0.39 author recorded the browser/Vite build as verified; R6-A0.40 did not
re-run it.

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

> **R6-A0.40 note.** The results above are the R6-A0.39 author's recorded
> results. R6-A0.40 did not re-run the UI suite, the browser inspection, or the
> audit. The R6-A0.40 verification record covers only the narrow F-01/F-02/F-18
> work.

The production UI was also served from `ui/dist` and inspected in the browser in
English LTR, Arabic RTL, light appearance, dark appearance, the preferences
dialog, and the integration-status dialog. Those observations remain the
R6-A0.39 author's record, not a new R6-A0.40 verification.

## 11. Files added or changed

Added:

- `ui/` application and Tauri scaffold.
- `ui/README.md`.
- `docs/ui/UI_FOUNDATION_R6_A0_39.md`.
- `.gitignore` entries for UI dependencies and build output.

Changed:

- `.gitignore`.
- `README.md` (short pointer to the UI foundation).

The original report stated: “No Python module, test, database schema, migration,
model artifact, or Tkinter window was modified.” That sentence was inaccurate.
The actual R6-A0.39 change set contains 18 non-UI files, including Python
modules, tests, and one Tkinter import-order change. See §14 for the exact list.
No database schema migration or model artifact change was made.

## 12. Known limitations

- Python integration is intentionally not connected.
- Tauri native compilation is not verified here.
- Only the Home workspace is implemented; other navigation entries are planned
  and disabled.
- UI preferences use webview-local storage. The Python settings bridge is a
  future integration item.
- No screenshot-based visual regression suite yet.
- No end-to-end desktop test yet.

## 13. Implementation status against the approved decisions

DA-03 (regular UI operation allowlist), DA-04 (Tauri-mediated streaming boundary),
DA-05 (independent administrative IPC and identity separation), and DA-08
(accessibility governance) are approved at L1 design. This report does not
re-open them and does not claim they are implemented.

1. DA-03: implement the Rust command layer and the Python-side contract tests
   only within the approved allowlist.
2. DA-04: implement the Tauri-mediated streaming boundary; no generic IPC.
3. DA-05: keep administrative IPC and identity separate from the regular UI.
4. DA-08: follow the accessibility governance plan; conformance is not claimed.
5. Continue screen-by-screen migration only after parity and accessibility gates
   are defined.

## 14. Correction to the R6-A0.39 scope statement (R6-A0.40)

### 14.1 Original statement (retained for historical traceability)

The original R6-A0.39 report said:

> No Python module, test, database schema, migration, model artifact, or Tkinter
> window was modified.

and:

> No database migration, model download, training run, or Python behavior change
> was performed.

The first sentence was inaccurate. The second was partly inaccurate: there was
no database migration, model download, or training run, but there **was** one
behavioral Python change in `gui/character_evaluation.py` (the private-owner
capability self-mint, removed in R6-A0.40).

### 14.2 Actual R6-A0.39 change set

The R6-A0.39 branch contains **91 files**, **+9,810/−26**: **73** under `ui/` and
**18** outside it. The 18 non-UI files are:

| File | R6-A0.39 change | Classification |
|---|---|---|
| `.gitignore` | UI dependency/build-output entries | UI foundation support |
| `README.md` | Short pointer to `ui/` | UI foundation support |
| `docs/ui/UI_FOUNDATION_R6_A0_39.md` | This report | UI foundation support |
| `ai/characters.py` | One type annotation for the optional learning layer | Incidental typing |
| `api/server.py` | Import order | Incidental lint/import |
| `core/character_memory_gate.py` | Import order | Incidental lint/import |
| `core/long_term_memory.py` | Import order | Incidental lint/import |
| `core/memory_backup.py` | Import order | Incidental lint/import |
| `core/trusted_identity.py` | Formatting of the HMAC payload | Incidental formatting |
| `core/trusted_identity_bootstrap.py` | `typing.Iterable` → `collections.abc.Iterable` | Incidental typing |
| `gui/character_dialog.py` | Import order (Tkinter window file) | Incidental lint/import |
| `gui/character_evaluation.py` | Private-owner capability self-mint | **Behavioral**, removed in R6-A0.40 |
| `gui/kb_manager.py` | Import order and `TrustedActor` type import | Incidental typing/import |
| `tests/test_character_knowledge.py` | Two CLI tests switched from Natasha to Jarvis | Test adaptation |
| `tests/test_character_seeding.py` | Explicit test authority for Natasha seeding | Test correction |
| `tests/test_r6_a0_7_trusted_identity.py` | Import spacing | Incidental lint/import |
| `tests/test_security_phase5a_r4.py` | Import spacing | Incidental lint/import |
| `tests/test_security_phase5a_r5.py` | Import order | Incidental lint/import |

The UI foundation itself is the 73 files under `ui/` plus the three UI support
files above.

### 14.3 What this report does not claim

- The UI is **not** integrated with Python; no Tauri-to-Python bridge exists.
- No Windows-native security control has been verified.
- No Tauri production package or installer has been verified.
- No accessibility conformance has been verified.
- No end-to-end desktop/Python integration test has been run.
- The R6-A0.39 UI test/build/audit results are historical author records; they
  were not re-run for R6-A0.40.

### 14.4 Verification basis

The scope above is derived from the repository history, not from the original
report:

```text
git diff --name-only 4211b0f..78df41e   # 91 files
git diff --shortstat 4211b0f..78df41e   # 91 files changed, 9810 insertions(+), 26 deletions(-)
git diff --name-only 4211b0f..78df41e | grep -v '^ui/' | wc -l   # 18
```

The R6-A0.40 implementation and verification record is separate; this document
only corrects the historical R6-A0.39 scope statement.
