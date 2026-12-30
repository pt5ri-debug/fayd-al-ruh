# R8-A0.03-F — Design System Completion and Integration

**Status:** complete · **Branch:** `r8-a0-03-f-design-system-completion` ·
**Scope:** the seven React workspaces in `ui/src/features/*` ·
**Out of scope:** Python core, memory schema, database, migrations, D-07, the
Local API, the Tauri IPC bridge.

## 1. What this batch adds

R8-A0.03 established the shared layout and UI foundation. This batch completes it
by making every workspace build its page from the same primitives instead of
hand-written boxes, so spacing, borders, section headings, stat tiles, policy
lists, numbered loops, and selectable catalog tiles cannot drift again.

| Primitive | File | Purpose |
|-----------|------|---------|
| `WorkspaceSection` | `ui/src/components/layout/workspace-section.tsx` | The one section scaffold (`section` + `aria-label` + `SectionHeading`) |
| `InsetPanel` | `ui/src/components/layout/workspace-panels.tsx` | The muted inset surface, with five tones, an optional icon, and a title |
| `StatGrid` / `StatTile` | same | Measured figures: label, value, optional honest hint |
| `BoundaryList` | same | Policy / isolation / boundary lists as a real list |
| `NumberedSteps` | same | An ordered loop (capture → review → measure → consolidate) |
| `SelectableTile` | same | A pressed-state catalog tile (curriculum, future catalogs) |
| `SelectField` | `ui/src/components/ui/select-field.tsx` | The native select field look used by the toolbar |

Every primitive carries a stable `data-slot` attribute, and every workspace root
carries `data-workspace="<id>"`. The read-model card already carried
`data-read-model`; it now also exposes the shared `data-slot` convention, so the
design system can be audited in a DOM test rather than by reading class strings.

## 2. Integration across the seven workspaces

| Workspace | Root marker | Shared primitives now used |
|-----------|-------------|----------------------------|
| Home | `home` | `WorkspaceSection` (status, capabilities, shortcuts), `StatGrid`/`StatTile` (read-model summaries), `BoundaryList` (application boundaries) |
| Conversation | `conversation` | `WorkspaceSection` (boundaries), `BoundaryList`, shared `EmptyState` |
| Memory & knowledge | `memory` | `InsetPanel` (storage/knowledge/access, D-C exclusion note), `WorkspaceSection` (stores, isolation), `BoundaryList` |
| Learning | `learning` | `InsetPanel` (read-model tiles, boundary note), `WorkspaceSection` (capabilities, loop), `StatGrid`/`StatTile` (selected course), `SelectableTile` (course catalog), `NumberedSteps` (learning loop) |
| Characters | `characters` | `InsetPanel` (D-07 block), `WorkspaceSection` + `BoundaryList` (isolation rules) |
| Studios | `studios` | `WorkspaceSection` (catalogue), `InsetPanel` (launch boundary) |
| Settings | `settings` | `WorkspaceSection` (capability map); the Runtime and Preferences tabs keep their card layouts |

The catalogue and filter toolbars were **not** re-implemented: `WorkspaceToolbar`
still owns search, sort, and direction, and now draws its sort control through
`SelectField`.

## 3. Contrast and token corrections

The light theme's focus ring was `#b8860b` on `#f6f3ec` — **2.94:1**, below the
WCAG 3:1 non-text requirement for a focus indicator. The light `--input` border
was `#d8d0c0` — **1.38:1**, effectively invisible. The dark `--input` border was
`#2a3441` — **1.51:1** on the dark base.

| Token | Before | After | Contrast after |
|-------|--------|-------|----------------|
| light `--ring` | `#b8860b` (2.94:1) | `#a97a08` | **3.46:1** on base, 3.77:1 on card |
| light `--input` | `#d8d0c0` (1.38:1) | `#948a73` | **3.09:1** on base, 3.36:1 on card |
| dark `--input` | `#2a3441` (1.51:1) | `#5f7289` | **3.87:1** on base, 3.61:1 on card |

No accent, primary, foreground, or semantic colour changed, so the palette and
the contrast tests over body text and button labels are unaffected.

## 4. Verification evidence (run on this checkout)

| Check | Command | Result |
|-------|---------|--------|
| TypeScript | `cd ui && npm run typecheck` | pass |
| Lint | `cd ui && npm run lint` | 0 errors, 6 pre-existing fast-refresh warnings |
| UI tests | `cd ui && npm run test` | **41 files, 207 tests passed** |
| Production build | `cd ui && npm run build` | pass (`dist/` produced) |
| Python desktop UI + guard | `python -m pytest tests/test_desktop_ui.py tests/test_ui_components_guard.py -q` | **21 passed, 1 skipped** (Tk unavailable) |
| Python lint | `python -m ruff check .` | pass |

New tests pin the integration:

- `ui/src/app/App.design-system.test.tsx` — the Home root marker, a
  `WorkspaceSection` on every one of the seven workspaces, and the same
  scaffolding after switching to Arabic RTL.
- `ui/src/components/layout/workspace-panels.test.tsx` — every new primitive,
  including the pressed-state tile and the native select field.

## 5. Boundaries preserved

- **D-07 is unchanged.** No owner-scoped operation was exposed; the D-07 badge
  still marks blocked selections and read-model access.
- **D-C is unchanged.** `knowledge.search` remains excluded; the Memory workspace
  still renders the static D-C note and no search form.
- **Local API and the runtime bridge are unchanged.** No route, allowlist,
  validator, token, or Tauri command was added or altered.
- **No Python, schema, database, or migration file was touched.** This batch is
  UI source, translations, styles, tests, and documentation only.
- **The preview server was not started or stopped.** No process owned by another
  task was interrupted.
- **Arabic/English parity holds.** Every new key was added to both locales; the
  full key set remains 1:1 with no placeholder differences.

## 6. Gate for R8-A0.04

R8-A0.04 may start only when this evidence is green **and** the seven workspaces
still show no functional or security regression. The two new DOM tests plus the
existing `App.workspaces`, `App.owner`, `App.interactions`, and
`App.error-boundary` suites cover that condition on the real application shell.
