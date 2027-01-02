# R8-A0.10.04 — Characters Runtime Integration

Status: implemented on `feat/characters-runtime-integration`.

## What this phase adds

The Characters workspace used to read only identity metadata. It now reads the
live state the project's own Python services already hold, and it can perform the
one explicit write the surface needs: teaching a character a durable fact.

Three authenticated interactive operations join the existing bridge:

| Operation | Route | Purpose |
| --- | --- | --- |
| `characters.runtime` | `POST /api/characters/runtime` | Eight owner rows, active conversation summary |
| `characters.detail` | `POST /api/characters/detail` | One character's configuration, memory, and learning |
| `characters.remember` | `POST /api/characters/remember` | Write one durable fact to a shareable character |

They are dispatched by `api/interactive_chat.py` and registered in
`api/desktop_routes.py` / `core/desktop_ui.py` on the same envelope, cookie, and
same-origin rules as Conversation, Memory, Knowledge, and Learning.

## Python is the source of truth

`gui/characters_runtime.py` is the live read model:

* it uses `gui.character_manager.CharacterManagerService` — the same service the
  Tkinter Characters window and `python -m cli characters` use;
* each row carries the character's real configuration, its model readiness
  (installed, missing, needs a key, private), its own memory counts, and its
  learning-record count;
* a detail read returns the configuration, the memory entries through
  `core.character_memory_view.CharacterMemoryView`, and the learning records
  through the manager's own store;
* a remember write goes through `CharacterManagerService.remember_fact`, so the
  live mouth reads the fact on its next answer;
* the conversation summary is read from the session's own `ChatService`, not
  fabricated in React.

Nothing is a placeholder: a missing model is reported as missing, a private
owner is reported as private, and an empty store is reported as empty.

## Isolation and authorization preserved

* The bridge remains owner-fixed server-side. No request field names an owner.
* `characters.detail` / `characters.remember` refuse Natasha **before** a memory
  or learning store is opened; her rows show `private` and no entries.
* Public character memory is read through the existing shareable-owner policy
  with the main model as reader. No caller-selected owner mapping is introduced.
* D-07 is unchanged; the Local API is not enabled, disabled, or re-scoped.
* D-C still excludes `knowledge.search`; its route remains unregistered and
  answers `404`.
* The Tkinter interface, the CLI, the character configuration files, and the
  Python learning/memory stores are untouched.

## React Web and React Desktop parity

Both surfaces render the same React application.

`ui/src/lib/backend/interactive-chat.ts` gained:

* the three operation ids and routes;
* strict result parsers for the runtime snapshot, detail, memory, learning,
  configuration, and counts (an unknown field, state, or malformed count is
  rejected);
* `loadCharactersRuntime`, `loadCharacterDetail`, and
  `rememberCharacterFact`, with the shared on-demand session bootstrap so a
  fresh Characters tab can read real state without visiting Conversation first.

`ui/src/features/characters/characters-workspace.tsx` now:

* reads the live runtime on mount;
* shows each character's readiness, model, memory facts, and learning records;
* selects a shareable character through `characters.select` and reports the
  active character;
* opens the Conversation workspace, or starts a new conversation, for the
  selected character;
* displays the character's memory and learning detail, with an explicit private
  refusal for Natasha;
* teaches a fact through `characters.remember` and shows the updated memory;
* keeps the read-only catalog as the identity/privacy frame, so the runtime
  never replaces the catalog's own source of truth.

All new copy has English and Arabic equivalents. The existing D-07 banner was
replaced by the accurate statement: public memory and learning are read through
the fixed server-side owner, while private records remain blocked.

## Verification

Python:

```text
python -m pytest -q tests/test_characters_runtime.py tests/test_interactive_chat.py
python -m pytest -q tests/test_desktop_ui.py tests/test_desktop_workspaces.py \
  tests/test_react_desktop.py tests/test_ui_components_guard.py \
  tests/test_character_memory_view_durable.py tests/test_learning_runtime.py
python -m ruff check gui/characters_runtime.py api/interactive_chat.py \
  api/desktop_routes.py core/desktop_ui.py tests/test_characters_runtime.py \
  tests/test_interactive_chat.py
python -m mypy gui/characters_runtime.py api/interactive_chat.py \
  api/desktop_routes.py core/desktop_ui.py
python -m evaluation
```

Frontend:

```text
cd ui
npm run typecheck
npm run lint
npm test -- --run
```

The real HTTP test proves the cookie is required, the eight rows are returned,
the detail carries memory/learning, the fact is written and read back, Natasha
is refused with `403 PRIVATE_CHARACTER`, and every new route answers `401`
without the session cookie. The frontend test selects a character, reads its
memory and learning, and teaches a new fact through the live fixture.

## Deliberately not changed

* No Local API activation, token provisioning, or permission change.
* No D-07 resolver or caller-selected owner mapping.
* No private-character memory or learning exposure.
* No Tauri IPC command; the native shell remains UI-only.
* No schema, migration, backup, or data-location change.
* No Tkinter, CLI, or character-configuration behavior change.
