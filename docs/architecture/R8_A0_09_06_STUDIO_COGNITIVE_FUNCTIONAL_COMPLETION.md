# R8-A0.09.06 — Studio & Cognitive Functional Completion

**Status:** implemented and verified on this checkout.
**Scope:** make the existing Studios and the Cognitive/Knowledge surfaces perform
real work through the project's own services. No second AI, no duplicate model
manager, no new knowledge store, no Browser Bridge route, no Local API change,
and no change to D-07 or D-C.

The React design-system task named in the same delivery brief
(**R8-A0.03-F**) was already completed and verified in
`docs/ui/R8_A0_03_F_DESIGN_SYSTEM_COMPLETION.md`: all seven React workspaces
share the page/header/section/card scaffolds in English and Arabic RTL. This
report therefore records the *functional* half that was still missing.

## 1. What was missing

The services existed, but four real operations did not reach a user:

| Gap | Measured symptom |
| --- | --- |
| Romance model readiness | A character could be assigned a model, but the Studio never said whether that model was installed, ready, or loaded; load/test/unload had no control. |
| Doc's Studio grounded answer | `ChatService.docs_assistant_answer` returned only the answer text, dropping the citations; the service's own grounded path was never called; there was no summary action. |
| Presentation integration | The integration workflow only created and re-read a `DISCUSSION` project. It never built a deck, approved it, or exported a file. |
| Cognitive knowledge surface | The graph's concepts, typed relations, causal paths, and a cited answer were reachable from tests and CLIs, but not from the Cognitive window; the integration suite did not exercise them. |

## 2. What was added

### 2.1 Romance Studio — real model readiness

- `gui/romance.py`'s `RomanceStudioService` gained `model_health(key)`,
  `load_model`, `test_model`, and `unload_model`. Each delegates to the existing
  `CompanionModelRouter` → `ModelManager`; no second runtime is built.
- `gui/romance_dialog.py` now shows the chosen model's live state beside the
  model menu and provides **Load**, **Test**, **Unload**, and **Check** controls.
  A missing model reports the router's own `hint` (the real next step), not a
  success.
- `cli/romance.py` gained `python -m cli romance model
  [--check|--load|--test|--unload] [--key KEY] [--json]`, driving the same
  service.

### 2.2 Doc's Studio — grounded answers and summaries

- `gui/docs_studio.py` gained `grounded_available`, `ask_grounded(key, question)`
  and `summarize(key)`, plus `GROUNDED_HEADER` and `SUMMARY_HEADER`. The
  grounded answer is the project's own assistant; the summary is the local
  vision model's reading. The two headers keep them distinguishable.
- `gui/docs_dialog.py` gained **Summarise the document** and **Ask the project's
  sources (cited)** buttons, enabled only while a document is open. The
  grounded answer's provenance names the project sources rather than the vision
  model.
- `gui/service.py`'s `ChatService.docs_assistant_answer` now renders the whole
  Jarvis turn through `ai.chat.format_turn` when the turn is a real routed turn,
  so the grounded path carries its **citations** and graph blocks. A lightweight
  stand-in turn keeps the plain-answer fallback.

### 2.3 Presentation Studio — build, approve, export

`core/application_integration.py`'s `studio.presentation` workflow now:

1. parses a two-day schedule;
2. drafts numbered slides from the schedule with supplied text (no model needed);
3. approves every slide and the content;
4. exports a real `.pptx` (python-pptx when installed, the stdlib writer
   otherwise) into a temporary folder;
5. verifies the file exists before reporting `ready`.

The user's data folder is untouched, and the measured run produced **4 slides**
from **2 topics** with the `pptx` engine.

### 2.4 Cognitive — concepts, relations, causes, connections, cited answers

`gui/cognition.py`'s `CognitiveService` gained:

- `concepts(query, limit)` → `ConceptRow` (label, aliases, relation count,
  average confidence);
- `concept(label)` → an `OperationReport` with the concept's typed relations;
- `relations(label, limit)` → `RelationRow` (direction + confidence);
- `causal(source, target, max_depth)` → the strongest **directed** causal chain
  from the graph's closed causal relation set;
- `connection(source, target, max_hops)` → the shortest typed chain, with each
  step's walked direction;
- `grounded_answer(question)` → the project's own cited answer through an
  injected `ask` callback.

`gui/cognition_dialog.py` gained a **Knowledge (concepts, relations, causes)**
sidebar section with fields and catalogue-driven buttons for all six actions.
`gui/app.py` passes `ChatService.docs_assistant_answer` as the window's grounded
`ask`, so the window borrows the session's assistant instead of creating one.

`cli/cognition.py` gained `concepts`, `concept`, `relations`, `causal`,
`connect`, and `ask` (all `--json`), driving the same `CognitiveService`.
`core/cognition_catalog.py` gained the bilingual `knowledge` category and six
entries; the catalogue gate stays at **1.0000**, so every new button is
explained and every CLI string resolves.

### 2.5 Integration evidence

`core/application_integration.py` now runs **eleven** workflows, adding:

- `studio.docs.answer` — grounded answer with citations;
- `studio.romance.model` — real router health;
- `cognition.knowledge` — concept search, concept read, causal walk.

The batch and single-key paths share one `_workflow_runners()` table, so they
cannot drift.

## 3. Measured evidence

`python -m cli integration verify --json` on this checkout:

| Workflow | State | Evidence |
| --- | --- | --- |
| `characters.catalog` | ready | 8 owners |
| `conversation.context` | ready | 0 memory / 0 learning items on this folder |
| `conversation.answer` | ready | 4 citations |
| `studio.docs` | ready | `README.md`, 134,668 characters |
| `studio.docs.answer` | ready | 935 characters, citations present |
| `studio.presentation` | ready | 4 slides from 2 topics, `pptx` export written |
| `studio.romance.model` | ready | `fayd-llm: ready to load (fayd-inprocess)` |
| `cognition.knowledge` | ready | 3 concepts found; `porosity` has 11 relations; causal chain walked |
| `models.routing` | ready | selected the trained model for `chat` |
| `privacy.boundaries` | ready | Natasha refused before any store is opened |
| `surfaces.independent` | ready | Tkinter, React Web, React Desktop reported independently |

Overall: `ok: true`, `blocked: false`.

The React surface was re-verified rather than rebuilt, because **R8-A0.03-F**
already delivered the shared design system:

| Check | Result |
| --- | --- |
| `npm run test` | **42 files / 209 tests passed** (including the seven-workspace EN/AR design-system suite) |
| `npm run typecheck` | pass |
| `npm run lint` | **0 errors** (6 pre-existing fast-refresh warnings) |
| `npm run build` | pass |

## 4. Boundaries preserved

- **D-07** remains `DESIGN PROPOSED — ACCEPTANCE PENDING`.
- **D-C** still excludes `knowledge.search`; no route was added or removed.
- The **Local API** remains unauthorized and was not started.
- **No** Tauri IPC, token, schema, migration, database, or private-owner change.
- **No** second AI: every path drives `build_default_assistant`, the session's
  own `ChatService`, `CompanionModelRouter`, `ModelManager`,
  `DocsStudioService`, or `PresentationService`.
- The preview server was neither started nor stopped.

The React Studios and Cognitive workspaces remain **read-model** surfaces: the
supported operations they need (launch a studio, submit a turn, read memory
records) are owner-scoped and have no approved Browser Bridge route. They report
that boundary honestly rather than simulating success; closing it is a D-07
decision, not an implementation shortcut.

## 5. Tests

- `tests/test_romance_model_readiness.py` — service health/load/test/unload, the
  CLI, and the real Tk window (skipped without a display).
- `tests/test_docs_grounded.py` — grounded answer with citations, the no-
  assistant refusal, the unknown-document refusal, the blank-question refusal,
  and the summary header/prompt.
- `tests/test_cognition_knowledge.py` — English and Arabic concept search, blank
  search, typed relations and directions, causal chain, no-causal-path honesty,
  connection, unknown concepts, grounded answer, the CLI, and the real window.
- `tests/test_application_integration.py` — the three new workflows and the real
  presentation export.
- `tests/test_cognition_catalog.py` — the new bilingual entries and the
  catalogue gate.

Targeted run: **234 passed / 3 skipped** (the skips are the optional
`pypdfium2` extra and two display-only tests on this headless host). The full
suite then ran clean: **8,970 passed / 560 skipped** (the skips are display-only
windows and optional extras on this headless host). `ruff` clean; `mypy` clean
(1,294 files).
