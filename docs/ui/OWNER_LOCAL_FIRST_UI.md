# Single-owner, local-first web UI

Status: implemented on `owner-local-first-ui`.
Scope: the React 19 + TypeScript + Tauri 2 desktop workspace in `ui/` and the
loopback launcher in `core/desktop_ui.py`. No Python AI core, memory schema,
database, or migration was touched.

## 1. Product model

Fayd Al-Ruh's web interface is a **single-owner application**: one owner, one
machine, no multi-tenancy.

| Requirement | State |
| --- | --- |
| One application owner | Yes — no tenant concept exists in the code |
| No user registration | Yes — no route, form, or operation |
| No user management | Yes — no user list or administration screen |
| No username entry | Yes — no input field exists |
| No login page or workflow | Yes — the shell renders the workspace on first paint |
| No access code or API token entry | Yes — no credential field exists |
| No profile switching | Yes — the former *profile* menu is now an application menu |

## 2. Audit

Method: read every file under `ui/src` (100 files) and the loopback runtime
(`core/desktop_ui.py`, `cli/desktop_ui.py`, `api/config.py`, `api/desktop_routes.py`,
`api/desktop_workspaces.py`), then searched for the vocabulary of multi-user
software:

```bash
grep -rniE "login|sign ?in|sign ?up|register|logout|invite|username|user ?code|access ?code|profile ?switch|switch user|account" ui/src
```

Result: **no match**. There was never a login screen, a registration form, a user
list, an invitation flow, or a credential field in this interface. The only
user-oriented residue was presentational:

1. `ui/src/components/profile-menu.tsx` — a dropdown with a **user avatar**
   (`UserRound`) and the labels *"Local owner"* / *"Open profile menu"*. It held no
   identity and switched nothing; it opened Preferences and About.
2. `nav.group.people` — the sidebar group heading **"People"** (English) wrapping
   the single *Characters* workspace. The Arabic label already read *"الشخصيات"*
   (Characters), so the English heading contradicted the content.
3. `header.profile` = *"Profile and preferences"*, and `settings.runtime.token` =
   *"Token"*, which read as a credential field although it renders a status
   (`valid` / `invalid` / `missing`) and never a value.

## 3. Flow map

| Flow | Decision | Where |
| --- | --- | --- |
| Login screen | **None existed** — nothing to remove | — |
| Registration / invitation | **None existed** | — |
| Username or access-code entry | **None existed** | — |
| User list / administration | **None existed** | — |
| Profile switching | **None existed**; the *affordance* is removed | `profile-menu.tsx` deleted |
| User avatar + "profile" menu | **Replaced** by an application menu (Preferences, About) | `app-menu.tsx` |
| "People" group heading | **Replaced** by "Characters" (matches the Arabic label) | `app/workspaces.ts`, `translations.ts` |
| "Profile and preferences" | **Replaced** by "Application menu" | `translations.ts` |
| "Token" row in Settings | **Retained, relabelled** "Local API token status" — a boolean status, never a value | `translations.ts` |
| Owner workspace (Home, Conversation, Memory and knowledge, Learning, Characters, Studios, Settings) | **Retained** — already the default route | `app/app-shell.tsx` |
| Arabic RTL / English LTR, Light/Dark/System, accessibility | **Retained** — verified in the browser | `lib/i18n`, `lib/theme`, `components/*` |

## 4. Interface changes

- `ui/src/components/app-menu.tsx` (new): the application menu. A sliders glyph
  (not a person), the title *Application*, the caption *Single owner · this
  machine*, and the two local entries (Preferences, About). No avatar, no name, no
  identity.
- `ui/src/components/profile-menu.tsx` (deleted).
- `ui/src/components/app-header.tsx`: renders `AppMenu`.
- `ui/src/components/main-nav.tsx`, `ui/src/features/home/home-workspace.tsx`:
  use the `menu.*` keys.
- `ui/src/app/workspaces.ts`: the group key `people` → `characters`, label
  `nav.group.characters`.
- `ui/src/lib/i18n/translations.ts`: `profile.*` → `menu.*` (English and Arabic),
  `header.profile` → `header.menu`, `nav.group.people` → `nav.group.characters`,
  `settings.runtime.token` clarified in both languages.
- `ui/src/app/App.owner.test.tsx` (new): pins the product model — no textbox, no
  password input, no sign-in/register/username/access-code affordance, an
  application menu rather than a profile, and a *Characters* group rather than
  *People*.

## 5. Identity and security boundaries (unchanged)

| Rule | Evidence |
| --- | --- |
| Never expose service tokens to React | `ui/src/lib/backend/workspace-read-models.ts` parses only `token_provisioned` / `token_valid` booleans and rejects any extra field; the built bundle was scanned for credential-shaped strings — none found |
| No credentials in URLs, browser storage, or logs | The React side performs no authenticated request; `grep -rn "Authorization" ui/src` matches one prose string (*"Navigation is not authorization."*) |
| No generic IPC or unrestricted Python access | Thirteen fixed same-origin operations in `api/desktop_routes.py`; the preview refuses every `/api/*` route with `404` |
| Client cannot choose its memory owner | No read model accepts an owner; `owner_selected: false` and `owner_scoped_reads: "blocked_by_d07"` are literal response fields |
| Natasha private-memory isolation | Untouched — no owner-scoped operation is reachable from React |
| Broker / administrative boundaries | Untouched |
| OS-level protection of owner data | Untouched — the Local API still requires its token file and a loopback `Host` header |
| Hiding a UI element is not authorization | The removed menu granted nothing; every capability gate lives in Python |
| D-07 remains the acceptance gate | No owner-scoped capability was added |

## 6. Local-first runtime

| Service | Default bind | Enforcement |
| --- | --- | --- |
| Local API (`api/config.py`) | `127.0.0.1` | rejects any non-loopback literal IP |
| Desktop launcher (`core/desktop_ui.py`) | `127.0.0.1` (`DEFAULT_HOST`) | `DesktopUiServer` raises on a non-loopback host unless `static_only` |
| Preview (`PREVIEW_HOST`) | **`127.0.0.1`** (was `0.0.0.0`) | a container passes `--host 0.0.0.0` explicitly; `ui_status()["preview"]["opt_in_host"]` names the opt-in |

The preview stays a development/preview facility: it serves the built bundle, never
starts the Local API, and refuses every bridge route, so it is not the production
security model.

## 7. Verification

| Check | Result |
| --- | --- |
| `npm run typecheck` | pass |
| `npm run lint` | 0 errors (6 pre-existing `react-refresh` warnings) |
| `npm test` | 28 files, **112 tests** pass (3 new owner tests) |
| `npm run build` | pass |
| `pytest tests/test_desktop_ui.py … test_local_api_lifecycle.py` | **136 passed** |
| `ruff` + `mypy` on changed Python | clean |
| Browser, English | Home opens directly; groups Workspace / Knowledge / **Characters** / System; application menu shows *Application · Single owner · this machine* |
| Browser, Arabic | full RTL mirror (sidebar on the right, right-aligned text), group *الشخصيات*, toast *تم تحديث اللغة* |
| Credential scan of `ui/dist` | no token, key, or `Bearer` value; only status field names and prose |

## 8. Unresolved items and blockers

1. **D-07 is still open.** No owner-scoped capability (message submission, memory
   records, character configuration, Romance, owner settings) is reachable from
   React, and this change does not add one. The screens continue to state that
   honestly.
2. **"Projects and tasks" has no workspace.** The requested owner workspace list
   includes projects and tasks; the Workplace module owns that data, and it is
   owner-scoped, so exposing it would require an approved desktop contract and a
   resolved D-07. Adding a screen that fabricates project data would violate the
   project's no-fabrication rule, so it was **not** added. *System status* is
   covered by Home's status card and the Integration status dialog.
3. **The preview reports "Python health: invalid response"** by design: the preview
   refuses the bridge. Live read models require the loopback launcher on the owner's
   machine.
4. **Tkinter remains the default interface** until functional parity and the
   owner's explicit approval, as `footer.note` states.

## 9. Rollback

The change is presentational plus one default constant; revert the commit to restore
the previous menu, labels, and preview default. No data, schema, or migration is
involved.
