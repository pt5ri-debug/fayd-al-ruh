# R8-A0.10.01 — Interactive conversation through the authenticated Python engine

Status: **implemented and verified** (2026-12-30).

## What changed

The React conversation workspace is no longer a read-only canvas. It now talks
to the real Python conversation engine through a same-origin, authenticated
route, so a user can type a question, read the grounded answer with its
citations, ask a follow-up that keeps the conversation context, and choose the
character that answers the next turn.

The work is deliberately additive. It does not change the D-07 decision, the
Local API, the Tauri shell, the read-only bridge, or any owner-scoped memory,
learning, character-configuration, or Romance operation.

### Backend

- `api/interactive_chat.py` is the interactive runtime:
  - six exact operations: `chat.new_session`, `chat.send_message`,
    `chat.get_session`, `chat.list_sessions`, `characters.list_available`,
    `characters.select`;
  - a server-side session token held only in an **HttpOnly** cookie, never in
    React state, local storage, session storage, a URL, or a log;
  - one fixed owner for the whole session (`fayd_al_ruh`); no owner, actor, or
    credential is accepted in a payload;
  - private characters are listed as unavailable and refused with
    `PRIVATE_CHARACTER` **before** any store or service is built;
  - a reply carries the real `ChatService` history, the answer's citations, the
    answer model, and the provenance line.
- `api/desktop_routes.py` registers the six route constants and
  `INTERACTIVE_ROUTES`.
- `core/desktop_ui.py` serves the routes on the same server as the existing
  read-only bridge:
  - POST only; a bounded 4 KB JSON body;
  - same-origin `Origin` required, loopback `Host` required;
  - the cookie is `HttpOnly`, `SameSite=Strict`, `Path=/api/`, bounded by
    `Max-Age`;
  - a preview (`static_only=True`) still answers every interactive route with
    `404`, so viewing the bundle never opens a conversation path;
  - `ui_status()` reports the interactive surface, its six operations, its
    routes, its authentication policy, and that it is state-changing.
- `conversation.status` now reports message submission and history as
  `available` through the authenticated session. The boundaries still state
  that no token enters React and no owner is selected.

### Frontend

- `ui/src/lib/backend/interactive-chat.ts` is the same-origin client. It
  validates every response against the documented shape, refuses an empty or
  over-long draft before a request, reports an outage as `unavailable`, and
  never invents an answer.
- `ui/src/features/conversation/conversation-workspace.tsx` is the live
  workspace: character list and filters, composer, transcript with citations,
  follow-up support, character switching, a private-character notice, an
  outage notice that restores the draft, and a transcript that follows the
  newest turn.
- English and Arabic copy was added for the live surface and corrected where
  the old copy still described submission and history as blocked by D-07.

## Verification

- `python -m pytest -q tests/test_interactive_chat.py` — **8 passed**.
  - a real end-to-end HTTP session: open, send, follow-up (4 messages),
    `chat.get_session`, `characters.list_available`, private character
    (`403 PRIVATE_CHARACTER`), no cookie (`401 SESSION_REQUIRED`), wrong origin
    (`403`), wrong method (`405`);
  - a preview server (`static_only=True`) answers the route with `404`;
  - the runtime keeps context, changes the answering character, refuses a
    private character before building a service, and reports an unreachable
    engine (`503`) and a failed answer (`500`) honestly.
- `python -m pytest -q tests/test_desktop_workspaces.py tests/test_desktop_ui.py`
  — **40 passed**.
- `python -m pytest -q` (full suite) — **8978 passed, 560 skipped** in 47m39s;
  skips are the no-display Tk window tests and the optional engines.
- `python -m mypy` — **Success: no issues found in 1296 source files**;
  `python -m ruff check .` — clean.
- `python -m evaluation` — **PASS**, `overall` 0.9918 unchanged.
- `npm run typecheck`, `npm run lint` (0 errors), `npm test` — **221 passed**,
  including the transport tests (7) and the live workspace tests (5).
- `npm run build` — production bundle built.
- Real-browser seven-workspace acceptance (`node ui/scripts/ui-acceptance.mjs --port 9222 --surface web`) — **ok: true**, all seven English and seven Arabic workspaces, RTL/LTR, light/dark/system themes, `errors: []`.
- Browser check on `http://127.0.0.1:12000/#/conversation`:
  - typed `What is porosity?` and received the real grounded answer with four
    citations;
  - asked a follow-up and received a second grounded answer in the same
    conversation;
  - switched to Arabic: the workspace mirrored to RTL, the navigation and the
    composer translated, and the existing transcript stayed readable;
  - the only cookie is `FAYD_INTERACTIVE_SESSION` with `HttpOnly` and
    `SameSite=Strict`; local storage held only the theme, locale, and workspace
    preferences.

## Boundaries preserved

- D-07 remains `DESIGN PROPOSED — ACCEPTANCE PENDING`; the Local API remains
  unauthorized.
- The interactive surface is single-owner and loopback-only. It is not a
  general owner-scoped API: no owner is selectable, no memory or learning
  record is exposed, and no character configuration is edited.
- No token is written into React state, storage, a URL, or a log.
- The read-only bridge and its twelve operations are unchanged.
- The preview remains a viewing surface only.

## Next steps

- D-07 remains the gate for any further owner-scoped capability (memory,
  learning, character configuration, Romance).
- A real Tauri shell bridge is still not authorized and not wired.
