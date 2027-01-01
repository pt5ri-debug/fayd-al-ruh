# R8-A0.09.04 — Memory, Learning & Conversation Integration

Status: **implemented on a feature branch; D-07 remains deferred**.

## Purpose

R8-A0.09.03 completed the Python core functionality. This phase integrates the
three systems that already existed but did not meet in one execution path:

- `core.conversation` — the visible, bounded conversation history;
- `core.memory_api.MemorySession` — authorized, audited, owner-scoped durable
  memory;
- `core.learning_coordinator.LearningCoordinator` — governed procedures,
  lessons, feedback, and learning events.

No new memory store, learning store, model provider, or routing layer was added.
The integration is a read-first view over the existing services.

## Execution path

```
user input
  -> Conversation (the caller's own transcript)
  -> ConversationContextService.build()
       -> MemorySession.readable_owners()
       -> MemorySession.recall(owner=..., touch=False)   # authorized, read-only
       -> LearningCoordinator's own durable procedures/lessons/feedback
  -> GroundedAssistant.ask(context=...)                  # explicit model context
     or a temporary CONTEXT turn for a mouth that reads one
  -> answer
  -> explicit feedback: LearningCoordinator.record_feedback(...)
  -> explicit "remember": MemorySession.remember(...)
```

`ConversationContextService.build()` never writes. A user message is never
stored automatically; `remember_explicit()` and `record_feedback()` are the only
writes and are called only from explicit user controls.

## What changed

- `core/conversation_context.py` (new): `ConversationContextService`,
  `ConversationContext`, `MemoryContextItem`, `LearningContextItem`, and
  `ContextWriteReport`. Memory and learning are independent optional sources;
  empty, unavailable, and failed are distinct states. Errors carry a type only,
  never memory content or a private path.
- `core/memory_api.py`: `MemorySession.readable_owners()` exposes the owners the
  actor may read. It delegates to `core.learning_isolation`; the main model
  therefore sees its own store plus the shareable characters, never Natasha.
- `core/assistant.py`: `GroundedAssistant.ask(..., context="")` adds the
  authorized context to the model request, after the cited evidence and before
  the conversation transcript.
- `core/jarvis.py`: `JarvisMode` optionally builds the context before each answer
  and carries the actual memory/learning lines on `JarvisTurn`. A mouth that
  accepts `context` receives it directly; a mouth that reads a `CONTEXT` turn
  receives a temporary one that is removed after the answer. Explicit feedback is
  mirrored to the learning coordinator; an explicit "remember" falls back to the
  authorized memory session when the assistant has no character memory.
- `ai/jarvis.py`: `build_session(..., context_integration=True)` wires the main
  model's `MemorySession` and `LearningCoordinator` by default. A read-only data
  folder leaves the conversation working with an honest unavailable context.
- `ai/chat.py`: the machine-readable turn payload exposes the context lines and
  the content-free context status.

## Isolation and security

- Memory reads use `MemorySession.recall(..., touch=False)`; the policy runs
  before a store is opened.
- A character sees only its own memory; the main model sees its own plus the
  shareable characters. Natasha is not in `readable_owners()` for the main model.
- The Natasha recall is reported as a deferred operation, not attempted:

  `memory.recall(owner='natasha') deferred: D-07 owner authorization is not implemented or bypassed`

- `system_shared` is represented as read-only and is not an owner; no write path
  can resolve it.
- The integration never opens `data/romance/romance.db`, never changes D-07, and
  never changes the Local API boundary.
- `ConversationContext.describe()` and `to_primitive()` carry counts and state,
  not memory content. `_safe_error()` keeps exception messages content-free.

## D-07

D-07 remains **deferred**. This phase does not implement owner authorization,
does not make the Local API available, and does not reinterpret D-07. The only
D-07-dependent operation in this integration is the private-owner memory read,
which is reported as deferred.

## Tests

`tests/test_conversation_context.py` (15 tests) covers:

- authorized memory + learning context in one turn;
- empty memory distinguished from unavailable memory;
- learning unavailable while memory still works;
- both sources unavailable and reported separately;
- Natasha deferred and never opened;
- explicit memory write is idempotent and not automatic;
- explicit feedback success/failure and idempotence;
- a failed memory read reports a type only, not a path or content;
- `system_shared` is read-only and not an owner;
- context reaches a model request;
- context reaches an assistant that accepts it and a mouth that reads a
  `CONTEXT` turn;
- the conversation still answers when the context source is unavailable;
- `build_session` wires context by default and can turn it off.

Run:

```bash
python -m pytest -q tests/test_conversation_context.py
python -m pytest -q tests/test_memory_api.py tests/test_grounded_assistant.py \
  tests/test_jarvis.py tests/test_chat.py tests/test_learning_phase3.py \
  tests/test_learning_cli.py
python -m ruff check core/conversation_context.py core/memory_api.py \
  core/assistant.py core/jarvis.py ai/jarvis.py ai/chat.py \
  tests/test_conversation_context.py
python -m mypy
```
