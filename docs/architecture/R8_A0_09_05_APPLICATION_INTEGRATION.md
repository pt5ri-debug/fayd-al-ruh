# R8-A0.09.05 — Full Application Functional Integration

**Status:** implemented and verified on this checkout.
**Scope:** compose the existing Python core, AI services, character system,
studios, cognitive/knowledge services, conversation/memory/learning services, and
the three UI surfaces into one **verified** application path, without re-opening
the approved architecture, changing D-07, enabling the Local API, or adding a
Browser Bridge operation.

## 1. What was missing

The services existed and were individually tested, but there was no one place
that answered *which of them are actually wired together* and could run a real
workflow across their boundaries. The Maintenance window had diagnostics for the
machine and the stores, but no application-level integration check; the CLI had
no equivalent command.

## 2. What was added

| Piece | Where | Purpose |
| --- | --- | --- |
| `ApplicationIntegrationService` | `core/application_integration.py:262` | Read-only composition of the real services, plus eight executable workflows. |
| Service checks | `core/application_integration.py:370` | Python core, conversation, characters, memory, learning, models, studios, knowledge, three surfaces, Browser Bridge, and D-07 governance. |
| Workflow runner | `core/application_integration.py:412` | Runs each workflow independently; one failure is reported, never hidden. |
| CLI twin | `cli/integration.py:105` | `python -m cli integration status\|services\|workflows\|verify\|matrix\|run\|characters\|context\|ask\|docs\|presentation\|models\|privacy\|surfaces`. |
| Maintenance window section | `gui/maintenance_dialog.py:177` | *Application integration* buttons in the existing Maintenance window. |
| Maintenance service seam | `gui/maintenance.py:913` | The window and the CLI drive the same engine. |
| Data-root consistency | `gui/app.py:3889`, `gui/app.py:3903`, `gui/service.py` | The cognition, character, per-mouth, and model-manager windows, and the service's own Studios/imports, use the live session's data folder rather than the process default. |
| Character selection | `gui/service.py:530`, `gui/character_dialog.py`, `ai/chat.py` | `ChatService.use_character` bridges owner and mouth keys; the Characters window gained *Talk in the chat*, and the CLI gained `--character`. |
| Per-character context | `ai/chat.py:305`, `gui/service.py:750` | `ModelSwitcher` swaps the authorized Memory + Learning context to the active character's own owner; Natasha yields an unavailable context, never another owner's records. |

The engine is deliberately a **composition**, not a second implementation:
it calls `build_default_assistant`, `CharacterRegistry`,
`ConversationContextService`, `ModelManager`, `UnifiedLauncher`,
`DocsStudioService`, and `PresentationService`.

## 3. Service evidence

Measured with `python -m cli integration verify --json` on this checkout. The
machine-readable capture is
[`R8_A0_09_05_INTEGRATION_EVIDENCE.json`](R8_A0_09_05_INTEGRATION_EVIDENCE.json).

| Service | State | Evidence |
| --- | --- | --- |
| Python core | ready | `core.version.__version__ = 2.3.0` |
| Conversation and grounded answers | ready | the assistant's own `describe()` |
| Character system | ready | 8 owners: 7 shareable, 1 private |
| Long-term memory | ready | the main model's memory database is present |
| Learning coordinator | ready | the main model's learning store is present |
| Model catalog and routing | ready | 5 of 38 distinct catalog models present on disk |
| Studios | ready | at least one studio runtime is available here |
| Knowledge base | degraded | no bulk knowledge base; the seeded corpus still answers |
| Three independent interfaces | degraded | 1 of 3 can start on this headless host; 0 report readiness evidence |
| React Web Browser Bridge | ready | 12 approved same-origin routes; 1 excluded route |
| D-07 owner authorization | deferred | D-07 remains `DESIGN PROPOSED — ACCEPTANCE PENDING` |

`degraded` is an honest limitation (a missing optional runtime or an empty bulk
corpus), not a failed integration; `blocked` is reserved for a boundary break.

## 4. Workflow evidence

| Workflow | State | What really ran |
| --- | --- | --- |
| `characters.catalog` | ready | Read all 8 owner names from `CharacterRegistry`. |
| `conversation.context` | ready | Built a `ConversationContext` through `ConversationContextService`; reported 0 memory items and 0 learning items on this data folder, and the D-07-deferred Natasha recall. |
| `conversation.answer` | ready | Asked the real grounded assistant *What is porosity?*; returned 4 citations. |
| `studio.docs` | ready | Opened `README.md` through `DocsStudioService` and read 134,668 characters. |
| `studio.presentation` | ready | Created and re-read a temporary Presentation Studio project (`DISCUSSION`); nothing was written to the user's data folder. |
| `models.routing` | ready | `ModelManager.select_for_task("chat")` selected the project's trained checkpoint. |
| `privacy.boundaries` | ready | `KnowledgeSharing.can_read("natasha")` is false; the private owner is refused before any store is opened. |
| `surfaces.independent` | ready | The launcher reported Tkinter, React Web, and React Desktop independently. |

The overall verdict is `ok: true` and `blocked: false`; the two degraded service
checks are named above rather than hidden.

## 5. Tests and gates

New tests: `tests/test_application_integration.py` (18 tests) cover:

- the service key set and the read-only status path (no memory store created);
- the D-07 governance row being `deferred` and not a failure;
- the real character registry (8 owners);
- a real grounded answer with citations;
- the memory/learning context creating and reporting both sources;
- Doc's Studio reading a real document;
- the Presentation Studio temporary project;
- the private-owner refusal;
- the three independent surfaces;
- the full `verify()` report and its JSON shape;
- the CLI `verify`, single-workflow, and matrix commands;
- the Maintenance service seam;
- a real Presentation Studio build/export and a real knowledge import through
  `ChatService`, both written under the service's own data root.

Commands run on this checkout:

```text
python -m pytest -q tests/test_application_integration.py tests/test_maintenance.py
# 47 passed

python -m ruff check core/application_integration.py cli/integration.py \
  gui/maintenance.py gui/maintenance_dialog.py tests/test_application_integration.py
# All checks passed

python -m mypy core/application_integration.py cli/integration.py \
  gui/maintenance.py gui/maintenance_dialog.py tests/test_application_integration.py
# Success: no issues found

python -m mypy
# Success: no issues found in 1291 source files

python -m pytest -q
# 8942 passed, 558 skipped in 2837.96s (0:47:17)
# (the skips are the Tk window tests: this container has no display)

python -m evaluation
# PASS; overall 0.9918 -> 0.9918 (+0.0000)
```

## 6. Boundaries preserved

- **D-07** is still `DESIGN PROPOSED — ACCEPTANCE PENDING`; the integration
  reports it as `deferred` and does not open a private owner.
- **D-C** is still enforced: `knowledge.search` is not a Browser Bridge route;
  the service check verifies **12** approved routes and names the excluded one.
- **The Local API** is not enabled, started, or provisioned by this work.
- **No Browser Bridge operation was added, removed, or re-authorized.**
- **No database schema, migration, token, or Windows setting changed.**
- **No private memory content or owner record is included in the report**; it
  carries states, counts, and public names only.
- `status()` writes nothing. `verify()` lets the context workflow create the
  main model's own memory and learning stores under the configured data root --
  exactly what a real conversation does -- and the Presentation workflow writes
  only to a temporary folder that is removed immediately. No private owner is
  opened and no memory content is written by the check itself.

## 7. Limitations, stated plainly

- The real **Tauri/React Desktop** window cannot be launched in this Linux
  container (no Rust toolchain and no `webkit2gtk`); the three-surface check
  reports the surfaces' own states rather than pretending a native window exists.
- The **bulk knowledge base** is not present here, so that service is `degraded`;
  the seeded corpus still answers with citations.
- The **React Web** bridge is verified by its route table and its existing read
  models; this task did not add a route or change its authorization.

## 8. Character selection and authorized context

A character could be discovered and edited but could not be made the one
answering the conversation, because the Characters window/CLI speak **owner**
keys (`jarvis`, `fayd_al_ruh`) while the chat speaks **mouth** keys (`sources`,
`model`). This batch closes that gap:

- `ChatService.use_character(key)` resolves either vocabulary through
  `core.character_identity.identity_for` and activates the matching mouth.
- The Characters window gained **Talk in the chat** (through a callback supplied
  by the main window); the CLI gained `python -m ai.chat --character <key>`.
- `ModelSwitcher` accepts a `context_service_factory`; when a character becomes
  active, its **own** authorized Memory + Learning context is built under the
  service's data root. A private character (Natasha) yields an unavailable
  context rather than another owner's records.
- `ChatReply` carries the memory/learning context and a short `context_note()`,
  so the window can show that a turn really used an authorized source.
- The service's Presentation/knowledge/image/Doc's/authoring-model folders and
  the main window's per-mouth, Character Manager, Cognitive, and Model Manager
  services now share the service's data root.

The UI-specific note is [`docs/ui/R8_A0_09_05_FUNCTIONAL_INTEGRATION.md`](../ui/R8_A0_09_05_FUNCTIONAL_INTEGRATION.md).

## 9. الخلاصة بالعربية

أُضيف مسار تحقّق واحد للتطبيق كاملًا: `python -m cli integration verify`، وزر
*Application integration* داخل نافذة الصيانة. يفحص الخدمات الحقيقية (النواة،
المحادثة، الشخصيات، الذاكرة، التعلّم، النماذج، الاستوديوهات، المعرفة، الأسطح
الثلاثة، جسر المتصفح، وحوكمة D-07)، ثم ينفّذ مهامًا حقيقية: إجابة موثّقة، سياق
ذاكرة وتعلّم، قراءة مستند في Doc's Studio، مشروع عرض مؤقت، توجيه النموذج، رفض
الذاكرة الخاصة، واستقلال الأسطح الثلاثة. النتيجة على هذا الفرع: `ok: true`،
و`blocked: false`، مع ذكر القيود الصريحة (قاعدة معرفة غير مبنية، وسطحان لا
يعملان على هذا المضيف عديم العرض). لم تتغيّر حدود D-07 أو D-C أو Local API، ولم
تُضف أي عملية إلى جسر المتصفح.
