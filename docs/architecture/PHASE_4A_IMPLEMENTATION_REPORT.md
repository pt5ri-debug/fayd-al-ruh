# Phase 4A — Implementation Report and Acceptance Checklist

**Phase:** 4A — Local API Integration & Security Foundation
**Status:** Implemented and validated; see §9 for the final results.
**Initial revision:** `097ae03` (Phase 3-M merge on `main`, clean tree).
**Implementation date:** 2026-12-18.

---

## 1. Initial repository state

- Branch: `main`.
- HEAD: `097ae03` (`Phase 3-M: unified governed memory API and isolation hardening (#357)`).
- Working tree: clean before Phase 4A.
- Existing Unified Memory API: `core/memory_api.py` (`MemorySession`,
  `MemoryStoreRegistry`, `open_session`, `LegacyStoreAdapter`).
- Existing isolation: `core/learning_isolation.py` (unchanged).
- Existing promotion gate: `core/memory_promotion.py` (unchanged).
- Existing contracts: ten v1 JSON Schemas and OpenAPI 3.1.0.
- Existing tests: Phase 3-M green (8231 passed / 551 skipped at completion).

---

## 2. What Phase 4A adds

| Area | Delivered |
|---|---|
| HTTP server | `api/server.py` — stdlib `http.server`, loopback only, explicit start/stop. |
| Routing | `api/router.py` — static and dynamic routes; no wildcard dispatch. |
| Configuration | `api/config.py` — literal loopback validation, bounded body/response/time. |
| Authentication | `api/authentication.py` — `secrets` token, private file, constant-time compare, actor binding. |
| Request validation | `api/request_validation.py` — strict JSON, duplicate-key rejection, contract version, query bounds. |
| Response envelopes | `api/response.py` — `Error.v1` envelope, safe messages, no-store/nosniff headers. |
| Memory boundary | Every operation delegates to `MemorySession`; no direct storage import. |
| Audit | `api_auth`, `api_lifecycle`, `api_error` kinds added to the existing audit vocabulary. |
| Contracts | OpenAPI updated to Phase 4A; ten-contract registry unchanged. |
| Tests | `tests/test_local_api.py` — 29 tests. |
| Docs | `docs/architecture/PHASE_4A_LOCAL_API.md` and this report. |

---

## 3. Endpoint implementation status

| Endpoint | Status | Notes |
|---|---|---|
| `GET /health` | Implemented | Public; service metadata only. |
| `GET /ready` | Implemented | Public; checks the session's own store. |
| `POST /v1/memory/recall` | Implemented | `MemorySession.recall_contract`. |
| `POST /v1/memory/search` | Implemented | Alias of recall. |
| `POST /v1/memory/remember` | Implemented | Full `MemoryRecord.v1` or minimal create payload. |
| `POST /v1/memory/promote` | Implemented | `MemorySession.promote_contract`; existing gate. |
| `GET /v1/memory/{record_id}` | Implemented | Optional `?owner=` target. |
| `PATCH /v1/memory/{record_id}` | Implemented | Superseding correction; original kept. |
| `DELETE /v1/memory/{record_id}` | Implemented | Archive (soft delete). |
| `GET /v1/characters` | Implemented | Identity metadata only. |
| `GET /v1/audit` | Implemented | Bounded operational metadata. |

Not implemented: promotion inspection, hard delete, file upload/download,
arbitrary SQL, shell/Python execution, filesystem browsing, TLS, CORS.

---

## 4. Authentication and security evidence

- The token is generated with `secrets.token_urlsafe(32)`.
- On POSIX the token file is created `0600` and its directory `0700`; the test
  `test_token_file_is_owner_only_and_never_returned` asserts the mode.
- The token is never logged; `test_a_bad_token_is_not_written_to_the_log`
  captures the logger and asserts the rejected token is absent.
- The token is never returned by an endpoint; the health test serialises the
  response and asserts no token/path.
- The token maps to one actor; `test_actor_bound_token_is_the_token_owner` proves
  a Vision token can write only Vision's own store.
- Missing/invalid tokens receive a generic `401`; no owner or record is named.
- `Host`, `Origin`, `Forwarded`, `X-Forwarded-For`, and `X-Real-IP` are checked
  at the boundary; `test_host_origin_and_forwarded_headers_are_rejected` proves
  the refusal.
- `OPTIONS` is `405`; no CORS headers are emitted
  (`test_health_sends_no_cors_or_wildcard_origin`).
- Request bodies are bounded and must be `application/json`; duplicate JSON keys,
  `NaN`/`Infinity`, unsupported contract versions, and oversized bodies are
  refused.
- `test_the_http_layer_imports_no_storage_module` parses every `api/*.py` with
  `ast` and asserts no import of `sqlite3`, `core.memory_db`,
  `core.long_term_memory`, `core.memory_management`,
  `core.character_learning_store`, `storage.json_store`, or
  `storage.sqlite_store`.

---

## 5. Isolation and Natasha evidence

- `MemorySession` is constructed with the authenticated actor; the payload owner
  is only a target.
- `test_a_client_cannot_choose_the_actor` proves a main-model token cannot write
  Vision's store and that an unknown `actor` field is refused.
- `test_main_model_reads_a_shareable_character_and_natasha_is_private` proves the
  main model can read a trusted Vision record and is refused Natasha before any
  Natasha memory directory exists.
- `test_denied_cross_character_write_is_refused_before_storage` proves a denied
  write does not create the target's memory directory.
- `test_promotion_uses_the_existing_gate` proves promotion is explicit,
  evidence-bearing, idempotent, and refuses Natasha.
- No change was made to `core/learning_isolation.py` or
  `core/memory_promotion.py`.

---

## 6. Audit evidence

- `test_audit_records_operations_without_content` creates a record with a unique
  sentence, reads `/v1/audit`, and asserts the sentence is absent from the
  serialised events.
- The same test asserts `memory_mutation` and `api_auth` are present.
- Auth failures are audited with `actor="anonymous"` and a fixed detail; the
  token is never included.
- Audit reads are bounded (`limit` 1..200) and go through the existing
  `LearningAudit`.

---

## 7. Offline evidence

- `test_offline_mode_allows_loopback` sets `FAYD_OFFLINE=1`, installs the guard,
  starts the local server, and reads `/health`; the request succeeds because the
  guard permits loopback and the API opens no external connection.
- The guard is uninstalled in the test's `finally` block.

---

## 8. Contract and OpenAPI changes

- The ten v1 JSON Schema files remain the registry; no new schema file was added.
- `contracts/openapi/v1/openapi.json` now reports Phase 4A, `x-implemented: true`,
  `x-status: implemented`, and documents every implemented operation.
- `/health`, `/ready`, `PATCH`, and `DELETE` were added.
- `GET /v1/memory/{record_id}` gained the optional `owner` query parameter.
- `remember` accepts the full `MemoryRecord.v1` or the documented minimal create
  payload.
- The audit-event schema description lists the new operational kinds.
- `tools/validate_contracts.py` now enforces the Phase 4A OpenAPI flags.
- `tests/test_memory_contracts.py` was updated for the Phase 4A flags; the
  ten-contract registry assertion is unchanged.

---

## 9. Validation commands and results

```bash
python -m pytest -q tests/test_local_api.py
python -m pytest -q tests/test_memory_contracts.py tests/test_memory_api.py
python tools/validate_contracts.py
python -m ruff check .
python -m mypy
python -m evaluation
python -m pytest -q
```

- `tests/test_local_api.py`: **29 passed** (26 original + 3 audit-scope/redaction tests).
- `tests/test_memory_contracts.py tests/test_memory_api.py`: **36 passed**.
- `tests/test_packaging.py tests/test_memory_contracts.py tests/test_memory_api.py tests/test_local_api.py`: **72 passed**.
- `tools/validate_contracts.py`: **4/4 PASS**.
- `ruff check .`: clean.
- `mypy`: **Success: no issues found in 1224 source files**.
- `python -m evaluation`: **PASS**, all metrics `ok`, `overall` unchanged at **0.9918**.
- Full-suite run: **8260 passed, 551 skipped, 0 failed, 0 errors** in
  **2842.93 s (47:22)**. The two previously observed order-sensitive character
  tests passed in this clean run; see §11 for the investigation.

---

## 10. Acceptance checklist

- [x] Loopback-only bind and non-loopback refusal.
- [x] Bearer authentication with a server-side actor.
- [x] No actor or session accepted from the payload.
- [x] Memory operations through `MemorySession` only.
- [x] Existing isolation policy unchanged.
- [x] Natasha private and refused before path resolution.
- [x] Main-model shareable reads.
- [x] Promotion through the existing evidence gate.
- [x] No direct SQLite/JSON-store/memory-manager access in the HTTP layer.
- [x] Strict request validation and size bounds.
- [x] Host/Origin/forwarded-header checks.
- [x] No CORS.
- [x] Audit of auth, lifecycle, errors, and memory operations.
- [x] `GET /v1/audit` is authenticated, actor-scoped, bounded, and redacts a private owner's record id/detail.
- [x] No token in responses, logs, or audit.
- [x] Offline operation with loopback.
- [x] OpenAPI updated and validated.
- [x] Backward compatibility: no Phase 3-M API removal or signature change.
- [x] Phase 4A tests, ruff, mypy, and evaluation.
- [x] Full-suite run: 8260 passed / 551 skipped / 0 failed / 0 errors.

---

## 11. Final verification (test order, audit review, full suite)

### Test-order investigation

The two failures seen in an earlier interrupted run were investigated directly:

- `tests/test_character_engine.py::test_reload_character_voice_applies_with_no_override`
  and `tests/test_character_generation.py::test_two_characters_keep_independent_bodies`
  both pass in the combined character run.
- The three character suites together
  (`test_character_depth.py`, `test_character_engine.py`,
  `test_character_generation.py`) pass **129/129**.
- The **1,096 tests in collection order before and including
  `tests/test_character_engine.py`** pass (12 skipped).
- The final complete suite passes with **0 failures**.

No Phase 4A file touches `core/character_engine.py`,
`core/character_generation.py`, `core/character_registry.py`, or their tests.
`tests/test_local_api.py` is collected after the character tests, and importing
`api` has no character-registry side effect. The earlier failures were therefore
not reproducible in a clean full run and are recorded as an order-sensitive /
environmental flake, not as a Phase 4A defect. No assertion was weakened and no
test was skipped to obtain this result.

### Audit endpoint security review

`GET /v1/audit` was reviewed against the required safeguards:

- Authentication is mandatory (`auth_required=True`); no token returns `401`.
- The actor comes only from the server-side token binding; the request has no
  `actor` or `owner` selector.
- The query accepts only `limit` (`1..200`); `owner`, `actor`, `limit=0`, and
  `limit=201` are rejected with `400`.
- `MemorySession.audit_events` scopes a non-main actor to events it acted in or
  owns; the main model sees the events it is authorized to see.
- A private owner's `record_id` and `detail` are redacted before the response
  leaves the server; kind, actor, owner, and timestamp remain.
- Responses carry no token, secret, query text, or raw memory content.
- Pagination is bounded and the response passes through `max_response_bytes`.
- The HTTP layer imports no storage module; the AST guard test still passes.

Added regression tests: `test_audit_requires_authentication_and_rejects_unknown_filters`,
`test_audit_is_scoped_to_the_authenticated_actor`, and
`test_audit_redacts_a_private_owners_record_id_and_detail`. The forwarded-header
test now also covers `X-Forwarded-Host` and `X-Forwarded-Proto`.

### Fixes made during verification

- `api/server.py`: reject `X-Forwarded-Host` and `X-Forwarded-Proto` in addition
  to the existing forwarded headers.
- `api/server.py`: redact a private owner's audit `record_id` and `detail` for a
  different actor.
- `api/server.py`: do not write a body for `HEAD` (transport correctness).
- `tests/test_local_api.py`: 3 new audit tests and 2 additional forwarded-header
  assertions.

### Final validation

| Check | Result |
|---|---|
| `tests/test_local_api.py` | **29 passed** |
| Focused Phase 3-M/4A set | **72 passed** |
| `tools/validate_contracts.py` | **4/4 PASS** |
| `ruff check .` | **clean** |
| `mypy` | **Success: no issues found in 1224 source files** |
| `python -m evaluation` | **PASS**; `overall` 0.9918 unchanged |
| Full suite | **8260 passed / 551 skipped / 0 failed / 0 errors**, 2842.93 s |

### Remaining blockers

None for Phase 4A verification. The residual limitations in §12 remain
(TLS, OS keychain, CORS, encryption at rest, rate limiting, promotion inspection,
hard delete, and the design-only Rust/TypeScript/Kotlin boundaries).

---

## 12. Residual limitations and follow-ups

- No TLS; loopback only.
- No OS keychain; token file protected by filesystem permissions (Windows uses
  the profile ACL).
- No CORS; a browser UI on another origin needs a future approved policy.
- No encryption at rest (D06 still deferred).
- No rate limiter beyond body/response/time bounds.
- No promotion-inspection endpoint because no promotion receipt is persisted
  beyond the outcome and audit event.
- No hard delete; `DELETE` archives.
- Rust/TypeScript/Kotlin boundaries remain design-only in this phase.
