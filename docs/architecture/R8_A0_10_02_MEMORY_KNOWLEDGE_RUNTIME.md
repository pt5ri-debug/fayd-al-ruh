# R8-A0.10.02 — Memory & Knowledge runtime integration

## Result

The React **Memory & Knowledge** workspace now answers a real knowledge question
through the authenticated, same-origin Python engine. The answer is a cited
conversation turn produced by the project's own grounded assistant, and the
workspace shows:

- the answer body;
- the model and provenance line;
- the citations;
- the graph relations the answer used;
- stored contradictions, derived reasoning, and the reasoning trace when present;
- the confidence value and its note.

The question runs in a **temporary conversation** (`JarvisMode.handle_in_isolation`),
so asking a knowledge question never appends a turn to the user's chat and never
changes the Conversation workspace's transcript or context.

## Boundary

| Item | Value |
| --- | --- |
| Route | `POST /api/knowledge/ask` |
| Operation | `knowledge.ask` |
| Authentication | HttpOnly `FAYD_INTERACTIVE_SESSION` cookie, same-origin only |
| Owner | fixed server-side; no owner, actor, model, or path field exists |
| Private owners | refused before a service or store is opened |
| Raw corpus search | **still closed** by the owner decision D-C |
| Local API | unchanged; not required, not enabled, no token in React |
| D-07 | unchanged |

`knowledge.ask` is deliberately **not** `knowledge.search`. It returns no
passage, chunk, file path, database row, memory record, or private record. It
returns the grounded assistant's answer, its public citations, and the graph
lines the answer already carries. The owner decision D-C (R7-A0.09) keeps the
raw shared-corpus search excluded, and the route table still answers
`/api/knowledge/search` with `404`.

## Engine path

1. `ui/src/features/knowledge/memory-workspace.tsx` submits the question through
   `askKnowledge()` in `ui/src/lib/backend/interactive-chat.ts`.
2. `core/desktop_ui.DesktopUiServer` accepts only the fixed
   `INTERACTIVE_ROUTES` table and dispatches to `knowledge_ask_response`.
3. `api/interactive_chat.InteractiveChatRuntime.ask_knowledge` validates the
   session, the question, and the length, then calls the existing
   `gui.service.ChatService.ask_knowledge`.
4. `ChatService` uses `ai.chat.ModelSwitcher.temporary_sources()` to put the
   grounded assistant in force for exactly this question, and
   `JarvisMode.handle_in_isolation` answers in a temporary conversation before
   restoring the previous conversation, reasoning trace, and context error.
5. The reply is converted by `ChatReply` → `_reply_payload`, which adds the
   answer body, relations, conflicts, derived lines, confidence, and trace.

No second model, retrieval store, knowledge index, or owner database is opened
for this path.

## UI

- The Memory & Knowledge workspace gained a **Grounded knowledge answer**
  section with a question box and an explicit note that this is a cited answer,
  not a raw corpus search.
- The previous D-C note remains, with corrected wording: the raw shared-corpus
  search stays closed while the grounded answer is available.
- Arabic and English strings are complete (`memory.ask.*`).
- The unavailable/unreachable path is honest: the workspace reports the real
  error and never invents an answer.

## Verification

- `tests/test_interactive_chat.py` — runtime answer, citations, no chat
  pollution, HTTP round trip, D-C `404`, and the seven-operation status.
- `ui/src/lib/backend/interactive-chat.test.ts` — fixed route, exact payload,
  strict parsing, empty-question refusal.
- `ui/src/features/workspace-workflows.test.tsx` — the live answer renders its
  body, sources, relation, and confidence; the raw search remains absent.
- `python -m pytest` — **8979 passed, 560 skipped** (the skips are display-only
  tests; this container has no Xvfb, and CI runs them under `xvfb-run`).
- `python -m ruff check .` — clean; `python -m mypy` — clean (1296 files);
  `python -m evaluation` — PASS, `overall` 0.9918 unchanged.
- Frontend: `npm run typecheck`, `npm run build`, and `npm run test` (224 tests).
- Browser verification on the built bundle served by
  `python -m cli ui open --no-browser --no-local-api --port 12005`
  (`FAYD_DATA_DIR` isolated): the Conversation workspace created the
  authenticated session, the Memory workspace asked a real question, and the
  rendered answer carried four citations (including the Arabic prose source),
  the graph relations, `Confidence 0.85`, and the reasoning trace. An Arabic
  question in the Arabic/RTL interface returned an Arabic body and the Arabic
  provenance label (`موديل الإجابة`), and `/api/knowledge/search` remained
  absent.

## Limitation

The native Tauri shell still exposes no Python IPC bridge (`ui/src-tauri/src/lib.rs`
registers no command, and D-07 is not approved). The browser workspace served by
`python -m cli ui` is the surface on which the live memory/knowledge path is
verified. The Tauri shell remains UI-only and reports that honestly; enabling it
would require the D-07 bridge decision and a security review, which this task
does not change.
