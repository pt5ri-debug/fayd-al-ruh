# R8-A0.09.05 — Functional Integration (implementation first)

This batch makes existing project capabilities reachable from the surfaces that
already exist. It does **not** add a second service layer, change the Local API,
relax D-07, or move owner-scoped operations into the React bridge.

## What was wired

### 1. Character selection reaches the conversation

The Characters window and the Characters CLI speak **owner** keys (`jarvis`,
`fayd_al_ruh`); the chat speaks **mouth** keys (`sources`, `model`). Until this
batch a character could be discovered and edited but could not be made the one
answering the conversation.

* `ChatService.use_character(key)` resolves either vocabulary through
  `core.character_identity.identity_for` and activates the matching mouth.
* The Characters window gained **Talk in the chat**, calling that method through
  a callback supplied by the main window. The main window refreshes its model
  controls and reports which character will answer.
* `python -m ai.chat --character <owner-or-mouth>` does the same headless. An
  unknown key is refused with the list of real identities (exit `2`).
* The character's **own** authorized Memory + Learning context now follows the
  active mouth: `ModelSwitcher` accepts a `context_service_factory`, and
  `ChatService` supplies `ConversationContextService.for_owner(owner)` rooted at
  its own data folder. A private character yields an unavailable context, never
  another owner's records.

### 2. The service's studios share its data root

`ChatService(data_root=...)` now routes its dependent stores there as well:

* Presentation projects **and exports** (`<data>/presentations`);
* Knowledge Import and SQL Import (`<data>/knowledge_base`);
* image generation and editing (`<data>/images`);
* Doc's Studio model folder (`<data>/docs`) and the presentation model folder
  (`<data>/presentation`);
* the main window's per-mouth windows, Character Manager, Cognitive service, and
  Model Manager (they were still constructing on the global `data_dir()`).

This is what makes a headless integration test prove that a Studio really ran
without writing into the checkout or the user's real data folder.

### 3. Context is visible, not merely used

`ChatReply` carries `memory_context`, `learning_context`, and `context_status`.
`context_note()` renders one short line only when the turn really used a source
(or when one source was unavailable), and the window draws it under the answer.
An ordinary answer stays clean.

## Verification performed

```bash
python -m pytest -q tests/test_chat.py tests/test_gui.py tests/test_gui_design.py \
  tests/test_conversation_context.py tests/test_character_window.py tests/test_character_system.py
python -m ruff check ai/jarvis.py ai/chat.py gui/service.py gui/app.py gui/character_dialog.py
python -m mypy ai/jarvis.py ai/chat.py gui/service.py gui/app.py gui/character_dialog.py
```

* `python -m ai.chat --character jarvis --no-web "What is porosity?"` printed
  `Answering as Jarvis (jarvis / sources).` and a cited answer.
* `python -m ai.chat --character nobody hi` exited `2` with the real identities.
* A real Presentation Studio workflow through `ChatService` (build from a
  schedule → approve slides → approve content → export) wrote a `.pptx` under the
  service's own `presentations/` folder.
* A real `ChatService` on a temporary data root answered as Jarvis with
  `conversation context for jarvis` and no global-store write.

## Deliberately deferred

The React workspace cannot start a conversation, open a Studio, or submit a
character action: the browser bridge exposes **12 read-only, owner-free**
operations and no message-submission or owner-scoped operation. D-C excludes
`knowledge.search`, D-07 remains `DESIGN PROPOSED — ACCEPTANCE PENDING`, and the
Local API is **NOT AUTHORIZED**. Adding a write or owner-scoped route would
change the approved architecture, so it is reported here rather than done.

No Tauri IPC, no token provisioning, no Local API activation, no D-07 change, and
no change to Natasha's isolation or any security boundary was made.
