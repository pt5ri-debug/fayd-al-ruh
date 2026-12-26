# R7-A0.01 — Integrated Backend Readiness & Frontend Contract Foundation

**Status:** contract foundation implemented; **no React-to-Python connection was implemented in this batch**.
**Superseded in part:** R7-A0.02 connected `health.check`, and R7-A0.03 added
`health.ready`, `app.info`, and `app.features`; the capability map, D-07
boundary, and every other statement here still apply. See
[`R7_A0_02_HEALTH_CHECK_INTEGRATION.md`](R7_A0_02_HEALTH_CHECK_INTEGRATION.md)
and
[`R7_A0_03_READ_ONLY_CAPABILITIES.md`](R7_A0_03_READ_ONLY_CAPABILITIES.md).
**Baseline:** `main` @ `faeaa42` (PR #396 merged).
**Date:** 2026-12-25.
**D-07:** **DESIGN PROPOSED — ACCEPTANCE PENDING.** Independent review is still required.

This batch measures the real Python capabilities, defines a narrow versioned
desktop contract, and ships shared frontend contract/capability primitives. It
does not add an IPC command, an HTTP client, a token store in React, an owner
resolver, a schema migration, or a new memory behavior.

Verification rule used throughout: **a UI screen is not evidence that a backend
operation exists.** Every row below names the real Python entry point, or says
`none`.

---

## 1. Baseline and method

Measured on a clean checkout after fetching `origin/main`:

| Check | Result |
|---|---|
| `origin/main` | `faeaa42` — `feat(ui): deliver and launch the built React workspace (R6-A0.48) (#396)` |
| Working tree | clean before this batch |
| Python local API | loopback-only, bearer-token authenticated, explicit lifecycle |
| React application | delivered static workspace, deliberately not connected to Python |
| Desktop bridge | **not implemented**; no approved Tauri IPC command |
| D-07 owner mapping | **not accepted**; no profile-to-owner resolver |
| Database schemas | unchanged; no migration |
| `data/romance/romance.db` and backups | untouched |

Sources inspected: `api/*.py`, `core/memory_api.py`, `core/memory_*.py`,
`core/learning_*.py`, `core/character_*.py`, `core/cognitive_controller.py`,
`core/learning_isolation.py`, `storage/sqlite_store.py`, `gui/*.py` services,
`ui/src/**`, `contracts/**`, and the Phase 4A/4B/D-07 decision documents.

---

## 2. Current backend capability inventory

### 2.1 The implemented HTTP surface

The only HTTP API is the Phase 4A loopback service. Its route table is
`api/router.py:30-43`; handlers are in `api/server.py:488-715`.

| Method | Path | Handler | Auth | Real behavior |
|---|---|---|---|---|
| `GET` | `/health` | `_handle_health` (`api/server.py:488`) | No | Service metadata only. |
| `GET` | `/ready` | `_handle_ready` (`api/server.py:499`) | No | Confirms the server's own session can read its store. |
| `GET` | `/v1/characters` | `_handle_characters` (`api/server.py:526`) | Yes | Identity metadata (`owner`, `mouth`, `name`, `role`, `private`); no memory content. |
| `GET` | `/v1/audit` | `_handle_audit` (`api/server.py:543`) | Yes | Bounded (1–200) actor-scoped audit events; private details redacted. |
| `POST` | `/v1/memory/recall` | `_handle_recall` (`api/server.py:562`) | Yes | `MemoryQuery.v1` → `MemorySearchResult.v1`. |
| `POST` | `/v1/memory/search` | same handler | Yes | Alias of recall. |
| `POST` | `/v1/memory/remember` | `_handle_remember` (`api/server.py:570`) | Yes | Full record or documented minimal create payload. |
| `POST` | `/v1/memory/promote` | `_handle_promote` (`api/server.py:696`) | Yes | Governed promotion request. |
| `GET` | `/v1/memory/{record_id}` | `_handle_get_record` (`api/server.py:642`) | Yes | One record; no caller-chosen owner path. |
| `PATCH` | `/v1/memory/{record_id}` | `_handle_update_record` (`api/server.py:651`) | Yes | Correction as a new record. |
| `DELETE` | `/v1/memory/{record_id}` | `_handle_archive_record` (`api/server.py:683`) | Yes | Archive (soft delete). |

The HTTP layer delegates every memory operation to `MemorySession`
(`core/memory_api.py:425`). The session actor is fixed server-side
(`core/memory_api.py:444-495`); `_authorize` (`:572`) and `_require_own`
(`:586`) call `core.learning_isolation.decide` before storage. The owner policy
is `core/learning_isolation.py:129-242`; Natasha is private at `:86`, and every
store path is resolved through `core/storage_registry.StorageRegistry`.

### 2.2 Python services that exist but have no HTTP/HTTP-equivalent operation

These are real, tested Python services. They are **local application services**,
not remote capabilities:

| Area | Real entry point | What it does | Remote availability |
|---|---|---|---|
| Conversation | `gui.service.ChatService` (`gui/service.py:118`), `ask` (`:798`) | Builds/invokes the grounded/jarvis/character session. | None |
| Conversation state | `ChatService.list_sessions` (`:818`), `saved_session_summaries` (`:822`) | Local session history. | None |
| Home dashboard | `gui.dashboard.build_dashboard` | Reads values from injected services. | None |
| Memory management | `core.memory_management.MemoryManager` (`:113`), `PersonalityMemoryRegistry` (`:553`) | Inspect/correct/supersede/archive/backup. | Only the subset exposed by the local API |
| Long-term memory | `core.long_term_memory.LongTermMemory` (`:198`) | Episodic/semantic/procedural durable memory. | Through `MemorySession` only |
| Memory retrieval | `core.memory_retrieval.MemoryRetriever` (`:192`) | Explainable ranked retrieval. | Through recall |
| Character memory view | `core.character_memory_view.CharacterMemoryView` (`:226`) | Read-only memory view over character stores. | None |
| Character learning | `gui.character_manager.CharacterManagerService` (`:112`) | Config, memory, learning, sharing. | None |
| Learning | `core.learning_coordinator.LearningCoordinator` (`:120`), `gui.training_center.TrainingCenterService` (`:124`) | Governed knowledge/experience/feedback/pattern learning, datasets, jobs. | None |
| Settings | `gui.settings_hub.SETTINGS_ENTRIES` (`:39`) | Authoritative global setting catalogue. | None |
| Local API lifecycle | `api.lifecycle.ApiLifecycleManager` (`:139`), `start`/`stop` (`:289`/`:356`) | Explicit local API start/stop/token rotation. | Local process only |
| Code Studio | `gui.code_studio.CodeStudioService` (`:118`) | Git worktrees, agent, checks, merge gate. | None |
| Presentation Studio | `gui.presentation.PresentationService` (`:473`) | Outline/slides/approval/export. | None |
| Doc's Studio | `gui.docs_studio.DocsStudioService` (`:120`) | Local vision-model document reading. | None |
| Scene Studio | `gui.scene3d.SceneStudioService` (`:175`) | Local 3D scene/render. | None |
| Romance Studio | `gui.romance.RomanceStudioService` (`:236`) | Companion Studio over its own DB. | None; private/owner-sensitive |
| Workplace | `gui.workplace.WorkplaceService` (`:328`) | Institutional records and reports. | None |
| KB Manager | `gui.kb_manager.KnowledgeBaseManagerService` (`:140`) | Per-character knowledge corpus. | None |

---

## 3. Workspace capability map

Classification vocabulary is exactly the task's four values. `Owner` means the
request/operation depends on a target memory owner; `Gate` names the approval
that is still required.

### Home

| Capability | Real entry point | Classification | R/W | Actor / owner | Gate |
|---|---|---|---|---|---|
| Service health | `GET /health`; `api/server.py:488` | `SAFE_TO_INTEGRATE` | Read | none / none | none |
| Readiness probe | `GET /ready`; `api/server.py:499` | `CONTRACT_READY_APPROVAL_REQUIRED` | Read | none / server-resolved | desktop IPC |
| Dashboard summary | `gui/dashboard.build_dashboard`; no HTTP operation | `NOT_IMPLEMENTED` | Read | none / none | none |

The readiness probe is not called "safe" because it opens the server's session
and reports its state; exposing that through a desktop bridge is part of the
bridge approval, even though it returns no memory content.

### Conversation

| Capability | Real entry point | Classification | R/W | Actor / owner | Gate |
|---|---|---|---|---|---|
| Ask / send a message | `gui.service.ChatService.ask` (`gui/service.py:798`); no HTTP operation | `NOT_IMPLEMENTED` | Write | actor required / not owner-scoped in UI | none |
| Session history | `ChatService.list_sessions` (`:818`); no HTTP operation | `NOT_IMPLEMENTED` | Read | actor required / owner-scoped in stores | none |
| Model / web status | `ChatService` model and web methods (`:558-691`); no HTTP operation | `NOT_IMPLEMENTED` | Read | actor not required for the UI status | none |

There is no conversation endpoint. A React composer must remain disabled; it
must not simulate an answer.

### Memory and Knowledge

| Capability | Real entry point | Classification | R/W | Actor / owner | Gate |
|---|---|---|---|---|---|
| Identity metadata | `GET /v1/characters`; `api/server.py:526` | `CONTRACT_READY_APPROVAL_REQUIRED` | Read | actor required / not owner-scoped | desktop IPC |
| Recall | `POST /v1/memory/recall`; `api/server.py:562`; `MemorySession.recall_contract` (`core/memory_api.py:1005`) | `BLOCKED_BY_D07` | Read | actor required / owner-scoped | D-07 |
| Remember | `POST /v1/memory/remember`; `MemorySession.remember_contract` (`:809`) | `BLOCKED_BY_D07` | Write | actor required / own store only | D-07 |
| Audit | `GET /v1/audit`; `api/server.py:543` | `BLOCKED_BY_D07` | Read | actor required / owner-scoped | D-07 |
| Knowledge-base search | `core.knowledge_index.KnowledgeTextIndex`; no HTTP operation | `NOT_IMPLEMENTED` | Read | none / corpus-specific | none |

The previous UI copy said “no read-only memory API exists”. That was inaccurate:
the local API **does** have read operations. The blocker is the unapproved
desktop bridge plus D-07 owner mapping, not the absence of a Python API.

### Learning

| Capability | Real entry point | Classification | R/W | Actor / owner | Gate |
|---|---|---|---|---|---|
| Review / approve / correct examples | `TrainingCenterService` (`:124`), `approve` (`:630`), `reject` (`:635`) | `NOT_IMPLEMENTED` | Write | actor required / owner-scoped | none |
| Training run | `TrainingCenterService.start_job` (`:685`) and `core.training_center.jobs` | `NOT_IMPLEMENTED` | Write | actor required / owner-scoped | none |
| Evaluation / history | `TrainingCenterService.evaluate_run` (`:696`), `history_lines` (`:743`) | `NOT_IMPLEMENTED` | Read | actor required / owner-scoped | none |

### Characters

| Capability | Real entry point | Classification | R/W | Actor / owner | Gate |
|---|---|---|---|---|---|
| Identity list | `GET /v1/characters`; `api/server.py:526` | `CONTRACT_READY_APPROVAL_REQUIRED` | Read | actor required / not owner-scoped | desktop IPC |
| Character configuration | `CharacterManagerService.apply` (`gui/character_manager.py:248`); no HTTP operation | `BLOCKED_BY_D07` | Write | actor required / owner-scoped | D-07 |
| Character memory / exchanges | `CharacterManagerService.records` (`:413`), `stats` (`:406`); no HTTP operation | `BLOCKED_BY_D07` | Read | actor required / owner-scoped | D-07 |

### Studios

| Capability | Real entry point | Classification | R/W | Actor / owner | Gate |
|---|---|---|---|---|---|
| Code Studio | `gui.code_studio.CodeStudioService` (`:118`) | `NOT_IMPLEMENTED` | Write | none / project workspace | none |
| Presentation Studio | `gui.presentation.PresentationService` (`:473`) | `NOT_IMPLEMENTED` | Write | none / project only | none |
| Doc's Studio | `gui.docs_studio.DocsStudioService` (`:120`) | `NOT_IMPLEMENTED` | Write | none / document only | none |
| Scene Studio | `gui.scene3d.SceneStudioService` (`:175`) | `NOT_IMPLEMENTED` | Write | none / scene only | none |
| Training Studio | `gui.training_center.TrainingCenterService` (`:124`) | `NOT_IMPLEMENTED` | Write | actor / owner-scoped | none |
| Workplace | `gui.workplace.WorkplaceService` (`:328`) | `NOT_IMPLEMENTED` | Write | none / workplace DB | none |
| Romance & Companion | `gui.romance.RomanceStudioService` (`:236`) | `BLOCKED_BY_D07` | Write | actor / owner-scoped | D-07 |
| Per-character knowledge corpus | `gui.kb_manager.KnowledgeBaseManagerService` (`:140`) | `BLOCKED_BY_D07` | Write | actor / owner-scoped | D-07 |

Romance is blocked by more than one boundary: the companion memory is private,
and the Studio owns `data/romance/romance.db`. That database was not opened,
copied, or migrated in this batch.

### Settings

| Capability | Real entry point | Classification | R/W | Actor / owner | Gate |
|---|---|---|---|---|---|
| Local API status | `ApiLifecycleManager.status`; `gui.api.LocalApiService.status` (`:32`) | `CONTRACT_READY_APPROVAL_REQUIRED` | Read | none / none | desktop IPC |
| Start / stop | `ApiLifecycleManager.start` (`:289`) / `stop` (`:356`) | `CONTRACT_READY_APPROVAL_REQUIRED` | Write | none / none | desktop IPC |
| Token provision / rotate | `ApiLifecycleManager.provision_token`/`rotate_token` (`:464`) | `CONTRACT_READY_APPROVAL_REQUIRED` | Write | none / none | token boundary |
| Python application preferences | `gui.settings_hub` catalogue (`:39`); no HTTP operation | `NOT_IMPLEMENTED` | Write | none / none | none |

The React UI may continue to store its own language/theme/direction preferences
locally. Those are **not** Python settings and must not be reported as such.

---

## 4. Versioned integration contract

### 4.1 Where it lives

- Frontend types, closed operation ids, timeout limits, validation, and stable
  error categories: `ui/src/lib/backend/contract.ts`.
- Measured capability map: `ui/src/lib/backend/capabilities.ts`.
- Reusable status UI: `ui/src/components/capability-status.tsx`.

This batch adds **no** transport module. There is no fetch, WebSocket, Tauri
invoke, or Python bridge call.

### 4.2 Request envelope

```
DesktopOperationRequest.v1
{
  "contract_version": "1.0",
  "operation": "memory.recall",
  "request_id": "8e4d...",           // correlation id, 8..128 chars
  "timeout_ms": 8000,                 // integer, operation-bounded
  "payload": { ... }                  // operation-specific object
}
```

Rules enforced by `validateOperationRequest`:

- exact top-level fields only; unknown fields are rejected;
- exact contract version `1.0`;
- closed `OperationId`; no generic `invoke`/`python.call`;
- bounded correlation id;
- integer timeout within the operation's own maximum;
- JSON-object payload;
- payload size bounded at **1,048,576 bytes** (matching
  `ApiConfig.max_body_bytes`, `api/config.py:11`);
- no credential/token field at any depth;
- no `owner`, `owner_id`, `target_owner`, or `actor` at any depth. Owner
  identity must be resolved server-side from a trusted profile, never selected
  by the frontend. This is the D-07 boundary.

### 4.3 Response envelope

```
DesktopOperationResponse.v1 (success)
{
  "contract_version": "1.0",
  "operation": "memory.recall",
  "request_id": "8e4d...",
  "ok": true,
  "result": { ... }
}

DesktopOperationResponse.v1 (failure)
{
  "contract_version": "1.0",
  "operation": "memory.recall",
  "request_id": "8e4d...",
  "ok": false,
  "error": {
    "category": "unavailable",
    "code": "NOT_CONNECTED",
    "message": "No approved desktop-to-Python bridge is connected in this build.",
    "retryable": false
  }
}
```

`validateOperationResponse` checks the version, operation, correlation id,
success shape, failure shape, stable category, stable code, bounded message, and
matching request/response operation and id.

### 4.4 Stable error categories

Only four categories are consumed by the UI:

| Category | Meaning |
|---|---|
| `unavailable` | The service or approved bridge is unavailable; nothing was attempted. |
| `unauthorized` | Authentication or ownership refused the operation. |
| `invalid` | The request, operation id, version, or payload is invalid. |
| `failed` | A valid operation was attempted and failed (including conflict, timeout, cancellation). |

HTTP status mapping (`errorCategoryForHttpStatus`): `401`/`403` → unauthorized;
`400`/`404`/`405`/`422` → invalid; `429`/`502`/`503`/`504` → unavailable;
everything else → failed. A real implementation must preserve the Python API's
safe error envelope (`api/response.py:29-61`) and never forward a stack trace,
token, path, or memory content.

### 4.5 Timeouts and cancellation

Each operation carries an explicit default and maximum timeout in
`OPERATION_SPECS`. Reads may be cancelled while in flight (`cancellable: true`);
mutating operations are not cancellable after dispatch, because cancelling a
write would make the outcome ambiguous. A cancellation before dispatch becomes
`CANCELLED` (`failed`, retryable). A timeout becomes `TIMEOUT` (`failed`).

The contract deliberately does **not** define a cancellation HTTP endpoint. A
future bridge returns cancellation as an operation error; it must not claim that
a possibly-committed write was rolled back.

### 4.6 Operation id table

| Id | Transport | Real Python implementation |
|---|---|---|
| `health.check` | HTTP | `GET /health` |
| `health.ready` | HTTP | `GET /ready` |
| `characters.list` | HTTP | `GET /v1/characters` |
| `memory.recall` | HTTP | `POST /v1/memory/recall` |
| `memory.remember` | HTTP | `POST /v1/memory/remember` |
| `memory.read` | HTTP | `GET /v1/memory/{record_id}` |
| `memory.correct` | HTTP | `PATCH /v1/memory/{record_id}` |
| `memory.archive` | HTTP | `DELETE /v1/memory/{record_id}` |
| `memory.promote` | HTTP | `POST /v1/memory/promote` |
| `audit.list` | HTTP | `GET /v1/audit` |
| `localApi.status` | local process | `ApiLifecycleManager.status` |
| `localApi.start` | local process | `ApiLifecycleManager.start` |
| `localApi.stop` | local process | `ApiLifecycleManager.stop` |
| `localApi.token.provision` | local process | `ApiLifecycleManager.provision_token` |
| `localApi.token.rotate` | local process | `ApiLifecycleManager.rotate_token` |

The `local-process` operations describe the existing manager, not a new Tauri
command. No such command exists in the application.

### 4.7 Explicitly unsupported by this contract

- arbitrary Python method names or dotted paths;
- shell commands, SQL strings, or model prompts as operations;
- a caller-selected memory owner or actor;
- a bearer token in a request, URL, local storage, log, or React state;
- an implicit fallback owner, "current user", or guessed profile;
- a generic "execute" command;
- a success response for a screen that has no backend operation.

---

## 5. Safe frontend improvements delivered

| Improvement | File |
|---|---|
| Typed request/response envelopes, operation ids, timeouts, stable errors, validation, correlation ids | `ui/src/lib/backend/contract.ts` |
| Measured seven-workspace capability map and classifications | `ui/src/lib/backend/capabilities.ts` |
| One reusable capability-status panel and overview | `ui/src/components/capability-status.tsx` |
| Home shows the real readiness summary instead of a vague disconnected card only | `ui/src/features/home/home-workspace.tsx` |
| Settings shows the full capability map and the no-connection note | `ui/src/features/settings/settings-workspace.tsx` |
| Corrected memory copy: the local API has read operations; the bridge/owner mapping is the actual blocker | `ui/src/lib/i18n/translations.ts` |
| Corrected character copy: identity metadata exists; configuration editing depends on D-07 | `ui/src/lib/i18n/translations.ts` |
| Corrected next-step copy: D-07 acceptance and independent security review, not "define a contract" | `ui/src/lib/i18n/translations.ts` |
| Contract validation tests | `ui/src/lib/backend/contract.test.ts` |
| Capability map tests | `ui/src/lib/backend/capabilities.test.ts` |
| UI status tests | `ui/src/components/capability-status.test.tsx` |

The existing shared state components (`LoadingState`, `EmptyState`,
`ErrorState`, `UnavailableState` in `ui/src/components/ui/states.tsx`) remain
the one presentation vocabulary. The new panel uses them conceptually but does
not fake a loading or success state: it has nothing to load until a bridge is
approved.

---

## 6. Existing memory architecture and data flow (measured)

### 6.1 Stores

| Store | Module / class | Durable | Owner policy |
|---|---|---|---|
| Working memory | `core.long_term_memory.WorkingMemoryStore` (`:114`) | No (runtime) | Session actor |
| Episodic / semantic / procedural | `core.memory_db.MemoryDatabase` (`:143`) via `LongTermMemory` (`:198`) | Yes, SQLite | `StorageRegistry` / owner path |
| Character facts/exchanges | `core.character_learning.CharacterLearning` (`:539`) | Yes, JSON | `learning_isolation` |
| Character learning records | `core.character_learning_store.CharacterLearningStore` (`:271`) | Yes, JSONL | Owner-only store |
| Read-only character memory view | `core.character_memory_view.CharacterMemoryView` (`:226`) | Read-only view | Owner policy before path |
| Character corpus | `core.character_knowledge.CharacterKnowledge` (`:162`) | Yes, sharded JSONL + FTS | Per-character folder |
| Governance audit | `core.learning_audit.LearningAudit` | Append-only | Actor/owner recorded |
| Legacy companion/Hakeem/Romance | `core.memory_api.LegacyStoreAdapter` (`:69`) | Existing files | Read-only; self-only |
| Generic JSON key/value | `storage/sqlite_store.SqliteStore` | Yes | Namespaced; **not** a memory owner store |
| Workplace / Romance / ingest | domain-specific SQLite/JSON | Yes | Their own modules; unchanged |

### 6.2 Flow

```
capture -> validate -> authorize -> persist -> index -> retrieve
        -> consolidate -> correct (new record) -> archive (soft delete)
        -> decay/retention -> backup/restore
```

- **Capture**: `MemorySession.remember` / `remember_contract`
  (`core/memory_api.py:809`).
- **Validation**: `core/memory_contracts.validate_record` and the strict HTTP
  validators (`api/request_validation.py`).
- **Authorize**: `MemorySession._authorize` (`:572`) and `_require_own`
  (`:586`); writes only to the actor's own store.
- **Persist**: `MemoryDatabase` (`core/memory_db.py:143`), transactional.
- **Retrieve**: `MemoryRetriever` (`core/memory_retrieval.py:192`).
- **Consolidate**: `core/memory_consolidator.MemoryConsolidator`.
- **Correct**: a new record supersedes the old one; the original is preserved.
- **Archive**: soft delete; no hard-delete endpoint.
- **Decay**: `core.memory_decay` / character fact decay; explicit.
- **Backup/restore**: `MemoryDatabase.backup/restore` and
  `MaintenanceService` (`gui/maintenance.py:164`); a corrupt backup is refused.

### 6.3 Isolation

`core.learning_isolation.py:129-242` is the one policy. It forbids
persona-to-persona reads and Natasha's memory to the main model; the main model
may read the six shareable characters. The local API binds one actor at startup
(`api/config.py:43-67`, `api/server.py:148-220`) and never accepts an actor from
the request. D-07 is the missing **trusted profile → owner** mapping; no UI may
guess it.

---

## 7. Duplicate and overlapping responsibilities

| Area | Modules | Finding | Action |
|---|---|---|---|
| Path resolution | `core.storage_registry.StorageRegistry`, `core.learning_isolation.store_dir`, `MemoryStoreRegistry` | Three layers, but the registry is the authoritative resolver and the others delegate. | Keep. No new resolver. |
| Character memory | `CharacterLearning` (facts/exchanges), `CharacterLearningStore` (provenance records), `CharacterMemoryView` (read view) | Different records and purposes, not three copies of one store. | Keep; document the boundary. |
| Memory durability | `MemoryDatabase`, `LongTermMemory`, `PersonalityMemoryRegistry` | Layers over one SQLite file per owner; `MemorySession` is the mutation boundary. | Keep; no schema change. |
| Legacy conversations | `companion.db`, `hakeem.db`, `romance.db` via `LegacyStoreAdapter` | Read-only adapters; no migration. | Keep read-only. Never opened in this batch. |
| Generic JSON store | `storage/sqlite_store.SqliteStore` | Used by ingest registries, not memory ownership. | Keep; do not reuse as a memory store. |
| Domain databases | `core/workplace`, `core/romance`, ingest | Separate domain data, not memory. | Keep separate. |

No duplicate owner policy was found: `core.learning_isolation.decide` is the one
decision function, and `MemorySession` is the one mutation boundary the HTTP
layer uses.

---

## 8. Risks and threat analysis

| Risk | Evidence | Mitigation in this batch | Residual |
|---|---|---|---|
| Token enters React or a URL | `api/authentication.py:88-247`; token file is owner-only | No token type, transport, storage, or URL in the contract; validation rejects credential fields | Future bridge must keep the token in Rust/OS boundary |
| Caller selects an owner | `MemorySession` rejects a non-actor owner | Request validator rejects `owner`/`actor`; capability map marks memory writes D-07 | D-07 must define trusted mapping |
| Generic invocation | No such command exists | Closed `OperationId` set; no generic id; `isOperationId` refuses unknown | Future bridge must reject unknown commands before dispatch |
| Oversized payload | Local API body cap 1 MiB | Same bound in `contract.ts`; validation before send | Future bridge must enforce it again server-side |
| Error leakage | `api/response.py` returns safe envelope | Contract categories/codes are stable and bounded; no traceback field | Future bridge must not add raw exceptions |
| Spoofed success | No backend operation for most screens | Capability map says `NOT_IMPLEMENTED`; no success helper used by UI | A future transport must validate responses with `validateOperationResponse` |
| CSRF / non-loopback origin | `api/server.py:373-410` rejects non-loopback Host/Origin/forwarded headers | No CORS, no browser direct call; contract says desktop IPC only | Future bridge must preserve loopback checks |
| Cancellation of a write | Ambiguous commit | Mutating operations are `cancellable: false`; cancellation is before dispatch only | Future bridge must not claim rollback |
| Private memory leak | Natasha private policy | No API call is made; D-07 blocked; no owner inference | Independent review remains mandatory |

---

## 9. Tests and acceptance criteria

Change-scoped tests added:

- `ui/src/lib/backend/contract.test.ts` — closed operation ids, spec completeness,
  request validation, version/operation/id/timeout rejection, credential and
  implicit-identity rejection, payload bound, response validation, error
  categories, and no-secret assertion.
- `ui/src/lib/backend/capabilities.test.ts` — all seven workspaces, stable ids,
  operation-to-spec resolution, measured classifications, safe/owner rules,
  counts, and ranking.
- `ui/src/components/capability-status.test.tsx` — reusable panel, D-07 status,
  no connected/success claim, unavailable operation presentation, overview.

Required checks for this batch:

```
cd ui
npm run lint
npm run typecheck
npm test -- --run
npm run build
```

No Python test is required because no Python file is changed. The full Python
suite is intentionally not run locally; CI/branch protection remains the
authority for unrelated Python behavior.

Acceptance criteria:

- [x] Current `origin/main` and PR #396 verified.
- [x] Seven workspaces mapped against real Python call sites.
- [x] Every capability classified with one of the four required values.
- [x] Versioned envelopes, explicit operation ids, stable errors, timeouts,
      correlation ids, payload bounds, and cancellation semantics defined.
- [x] No token/credential field accepted in the frontend request contract.
- [x] No owner/actor selection accepted in the frontend request contract.
- [x] Capability status is one reusable representation.
- [x] Misleading memory/character/next-step copy corrected.
- [x] Contract and UI tests added.
- [x] No IPC/API connection, schema migration, owner resolver, or D-07 behavior
      implemented.
- [x] Tkinter and the Python core preserved.

---

## 10. Intentionally blocked by D-07

Every row below is **blocked by D-07** and must not be implemented before D-07 is
accepted and independently reviewed:

- any owner-scoped memory read or write exposed to the desktop;
- character configuration and character memory;
- audit views whose scope depends on the actor's profile;
- Romance & Companion memory and the `data/romance/romance.db` boundary;
- per-character knowledge-corpus writes;
- any promotion path that could copy a persona's memory into the main model;
- owner-bound React sessions or implicit "current user" selection.

`CONTRACT_READY_APPROVAL_REQUIRED` is not a weaker D-07. It means the Python
operation exists and its internal authorization is established, but exposing it
still needs the desktop bridge review. `SAFE_TO_INTEGRATE` is used only for
`health.check`, which carries no actor, owner, or memory content.

---

## 11. Multi-language boundary (no implementation)

- **Python:** remains the sole memory, owner, learning, and domain authority.
  `MemorySession` and `core.learning_isolation` are not replaced.
- **Rust:** may later host the token boundary and a narrow IPC proxy. It must not
  duplicate owner rules; it forwards only explicit operation ids to Python.
- **TypeScript:** may call only the documented local operation contract. It must
  not open SQLite, read the token file, or implement a second memory policy.
- **SQLite:** remains the authoritative persistent store. No schema or migration
  change in this batch.
- **Kotlin:** future client of the same versioned operation ids; no Android work
  here.
- **No C++, Go, or additional language** is introduced.

---

## 12. File-by-file roadmap

### Delivered in this batch

| File | Change |
|---|---|
| `ui/src/lib/backend/contract.ts` | New typed versioned contract, operation table, validation, errors. |
| `ui/src/lib/backend/capabilities.ts` | New seven-workspace measured capability map. |
| `ui/src/components/capability-status.tsx` | New reusable status panel and overview. |
| `ui/src/features/home/home-workspace.tsx` | Readiness summary card. |
| `ui/src/features/settings/settings-workspace.tsx` | Full capability map section. |
| `ui/src/lib/i18n/translations.ts` | Bilingual capability labels; corrected blocker copy. |
| `ui/src/lib/backend/contract.test.ts` | Contract tests. |
| `ui/src/lib/backend/capabilities.test.ts` | Capability map tests. |
| `ui/src/components/capability-status.test.tsx` | Status UI tests. |
| `docs/architecture/R7_A0_01_BACKEND_INTEGRATION_FOUNDATION.md` | This report. |
| `docs/architecture/README.md` | Index entry. |

### Next integrated implementation batch (not authorized by this one)

1. **D-07 contract and independent review** — define the trusted
   profile-to-owner mapping; prove no caller owner is accepted.
2. **Desktop bridge contract review** — approve the exact operation subset and
   the Rust token boundary.
3. **Rust IPC proxy** — allow-list only the approved operation ids; hold the
   bearer token outside React; enforce timeout/cancellation and payload bounds.
4. **Python bridge adapter** — map the approved ids to existing
   `LocalApiServer`/`compatible memory session` operations; no new memory
   semantics.
5. **First read-only vertical slice** — likely `health.check`,
   `characters.list`, and a D-07-approved memory read; no writes.
6. **Conformance tests** — Python schema fixtures, TypeScript validation, Rust
   allow-list tests, and negative controls for owner selection/token exposure.
7. **Only then** write operations and Studio actions.

---

## 13. Final status

`R7-A0.01: BACKEND INTEGRATION FOUNDATION READY`

React is **not connected** to the Python backend in this batch. The capability
map, versioned contract, validation, and UI status foundation are ready for the
D-07 review and the approved bridge work.
