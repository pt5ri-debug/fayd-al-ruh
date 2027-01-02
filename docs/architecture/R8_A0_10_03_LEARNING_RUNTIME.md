# R8-A0.10.03 — Learning Runtime for React Web and React Desktop

## What changed

The React Learning workspace is no longer a read-only curriculum browser. It
now runs the project's **real** Python learning runtime from the same-origin
authenticated bridge:

| Operation | Route | What it does |
| --- | --- | --- |
| `learning.catalog` | `POST /api/learning/catalog` | reads the 48 authored courses and their exercise counts |
| `learning.lesson` | `POST /api/learning/lesson` | returns one course's objectives, relation content, corpus references, and exercises |
| `learning.start` | `POST /api/learning/start` | creates a durable activity session |
| `learning.answer` | `POST /api/learning/answer` | evaluates one answer deterministically and returns the explanation |
| `learning.progress` | `POST /api/learning/progress` | returns the durable sessions and their measured scores |
| `learning.resume` | `POST /api/learning/resume` | resumes an existing session at its next question |

Every route requires the HttpOnly interactive session cookie minted by
`chat.new_session`. The Learning workspace opens that session on demand, so a
fresh tab can start an activity without first visiting Conversation.

## The Python engine

`core/learning_runtime.py` is a thin composition over knowledge the project
already ships:

* **courses** are `core.curriculum_knowledge.CourseKnowledge` records;
* **objectives** are the course's own concepts;
* **content** is the course's own relation sentences plus any
  `core.petroleum_corpus` entry whose concepts overlap the course;
* **exercises** are generated from the course's own relations, and the correct
  option is the relation's target. Options are taken from the course's concepts
  and, when a target is not one of them, from the corpus entry's concepts.
* **answers** are evaluated by the same Python engine: a chosen option is
  compared with the relation target, the explanation names the relation, and
  the citation names the curriculum or corpus source.

Nothing is invented. A course with no relations cannot start an activity
(`NO_EXERCISES`), an unknown course/session/option is refused with a specific
code, and the payload never exposes `correct_option_id` to the client.

Progress is durable but bounded: one JSON document per session under the
git-ignored `data/learning_runtime/sessions` folder, written through
`storage.json_store.JsonStore`. There is no SQLite migration and no change to
the training or memory stores.

## React Web

`ui/src/lib/backend/interactive-chat.ts` gained the six typed operations, strict
response parsers, and one shared `ensureInteractiveSession()` bootstrap, so the
catalog and progress requests a fresh Learning workspace sends together mint one
session instead of racing to mint two. `ui/src/features/learning/learning-activity.tsx`
is the new workspace section:

* a course selector fed by the live catalog;
* **Open the lesson** (objectives, relations, corpus references);
* **Start the activity** (the first real question);
* one-choice answers, **Submit the answer**, and the evaluated explanation;
* a durable session list with **Resume**;
* English/Arabic labels from the existing translation catalogue.

The existing read-only curriculum browser remains unchanged. The workspace badge
now states that the learning runtime is connected; training jobs and
owner-scoped learning records remain outside React.

## React Desktop / Tauri 2

The desktop shell is a **native shell over the same Python-served workspace**.
No Tauri IPC command is registered, no `@tauri-apps/api` call is added, and the
Browser Bridge contract is unchanged.

* `ui/src-tauri/tauri.conf.json` loads `http://127.0.0.1:12000` as its
  production `frontendDist`.
* `ui/scripts/dev-with-runtime.mjs` starts the Python runtime (or reuses one
  already on the port) and then Vite; `npm run dev` is this one command.
* `ui/vite.config.ts` proxies `/api` to the runtime and presents the runtime's
  own origin to the same-origin guard, so the browser keeps one Vite origin and
  the HttpOnly cookie stays intact.
* The Windows workflow starts the same runtime on port 12000 before the native
  window proofs and stops only the process it started.

Because the Tauri window loads the identical React bundle from the identical
Python service, the cycle is the same one the browser acceptance exercises; there
is no second Learning implementation in Rust or TypeScript. This container has no
Rust toolchain, so the production Tauri bundle is not built here; the Windows
workflow remains the native build proof and starts the same runtime first.

The D-07 boundary is untouched: this is a loopback HTTP surface, not a Tauri IPC
bridge, and it exposes no owner selector, no memory record, and no raw corpus
search. D-C still closes `knowledge.search`.

## Verification

Real-browser acceptance (`node ui/scripts/ui-acceptance.mjs --port 9222 --surface web`)
against the built bundle and the real Python runtime completed:

```json
{
  "learning": {
    "present": true,
    "answers": 5,
    "completed": true,
    "sessions": true,
    "requests": {
      "catalog": true,
      "lesson": true,
      "start": true,
      "answer": true,
      "progress": true
    }
  },
  "errors": []
}
```

The same run verified all seven workspaces, Arabic RTL (`learning` text about 5.6–5.8k
characters and the activity's Arabic title `نشاط التعلّم` present), the return
to LTR, and light/dark/system themes with no console error. The CI workflow starts Edge
with a fresh profile, so the run begins in English; the harness waits for the
page the workflow opened instead of reloading it.

Python coverage:

* `tests/test_learning_runtime.py` — catalog counts, lesson references,
  correct/incorrect evaluation, durable progress across a new runtime instance,
  completion, refusals, the authenticated API, the full HTTP cycle, and the
  cookie requirement on every learning route.
* `tests/test_interactive_chat.py` — the status surface now names all thirteen
  interactive operations and still reports the Local API as disconnected.

UI coverage:

* `ui/src/features/workspace-workflows.test.tsx` — drives the real client
  parsers through catalog → lesson → start → answer → completion, and asserts
  every endpoint was called.
* `npm run typecheck`, `npm run lint`, `npm run build`, and `npm test` pass
  (`44` files and `225` tests).
* Full repository gate: `8989 passed, 560 skipped` in `48:28`; `ruff` and `mypy`
  pass; `python -m evaluation` is **PASS** with `overall` unchanged at `0.9918`.

## Boundaries kept

* No change to the Browser Bridge approved set or D-07.
* No Local API activation, token work, or Tauri IPC command.
* No raw corpus search; D-C remains in force.
* No model weight, training dataset, memory database, or owner record was
  opened or changed.
* The preview remains a viewing surface; every `/api/*` route is refused there.
