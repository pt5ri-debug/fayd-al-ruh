# Phase 3-M — Unified Memory API: Implementation Report

**Status:** Implemented, tests green.
**Date:** 2026-12-18
**Authority:** `docs/architecture/PHASE_3M_OWNER_DECISIONS.md` (D01–D10) and
`docs/architecture/PHASE_1A_OWNER_DECISIONS.md` (D11–D18).
**Constraint honoured:** no data was moved, no schema was changed, no new
mandatory dependency was added, and the existing Natasha-private policy was
preserved.

This report records what the implementation actually does. It distinguishes
**verified facts** (read from the source and exercised by the tests) from
**deferred work** (named with the phase that owns it).

> **Phase 3-M.09 follow-up:** character-learning write outcomes and
> `LearningPipeline` submission idempotency are documented in
> [`PHASE_3M_09_PERSISTENCE_IDEMPOTENCY.md`](PHASE_3M_09_PERSISTENCE_IDEMPOTENCY.md).
> The default write behaviour remains non-fatal; the new outcomes make a failed
> durable write visible without changing existing return values.

---

## 1. What was added

| File | Role |
|---|---|
| `core/memory_api.py` | The one governed entry point: `open_session`, `default_session`, `MemorySession`, `MemoryStoreRegistry`, `LegacyStoreAdapter`. |
| `core/memory_contracts.py` | Standard-library validation and payload builders for the v1 contracts. |
| `core/memory_promotion.py` | The one cross-owner promotion gate (`authorize_promotion`, `promote_memory_records`, `PromotionOutcome`). |
| `tests/test_memory_api.py` | 18 tests over the API, isolation, contracts, promotion, audit, legacy adapters, and the coordinator bridge. |

## 2. What was wired

| Surface | Change |
|---|---|
| `core/cognitive_controller.py` | Optional `memory_session`; `long_term_memory` links to it; `remember`/`recall` go through it. A controller without one behaves as before. |
| `gui/service.py` | One asking controller per service, built with `default_session(MAIN_MODEL_OWNER)`. |
| `gui/cognition.py` | Lazy controller built with the main model's session. |
| `cli/cognition.py` | Controller built with the main model's session. |
| `cli/analogy.py` | Deliberately **not** wired: a read-only analogy command performs no memory operation and therefore creates no database. |
| `core/learning_coordinator.py` | `learn_from` delegates to `promote_memory_records` instead of a second promotion implementation. |
| `core/knowledge_sharing.py` | Uses the same promotion gate and audits every share. |
| `core/character_memory_view.py` | Reader-bound: a denied view reports an empty view, never another owner's facts. |
| `core/character_learning.py` | Rejects unknown owners; merges a second writer's facts/exchanges before trimming. |
| `core/memory_management.py` | Per-owner database path; `owner_memory` and `manager_for` require a reader and apply the policy before any path is resolved. |
| `core/memory_db.py` | Access counters are overlaid from indexed columns; `touch` no longer does a read/write per record. |
| `core/memory_retrieval.py` | The query is embedded once and only candidates are scored. |
| `storage/json_store.py` | Each save writes a unique temporary file before the atomic replace. |

## 3. Public API

```python
from core.memory_api import open_session, default_session

session = open_session("jarvis", data_root=None, audit=None)
record = session.remember("...", kind="semantic", source="document", ...)
report = session.recall("porosity", limit=5)
session.correct(record.record_id, "...")
session.verify(record.record_id)
session.archive(record.record_id)
session.promote({"source_owner": "vision", "record_ids": [...], "evidence": ["doc:1"]})
```

`MemorySession` also exposes the contract-shaped methods
`remember_contract`, `recall_contract`, `promote_contract`, and `forget`.
`MemoryStoreRegistry` is the one resolver:

- `memory_path(owner)` / `db_path(owner)` — per-owner database path.
- `owner_memory(owner, reader=...)` — policy-checked read.
- `read_memory(reader, owner)` — policy-checked read.
- `manager_for(owner, reader=...)` — **self-only** management surface.
- `learning_store(owner)` / `learning_path(owner)` — the character's learning record.
- `legacy_store(name)` / `legacy_names()` — read-only adapters.

## 4. Ownership and permission matrix

| Reader | Own | Shareable character | Natasha | Main model |
|---|---|---|---|---|
| Jarvis / Ultron / Vision / Banner / Hakeem / Cloud | read/write | denied | denied | denied |
| Natasha | read/write | denied | read/write | denied |
| Fayd Al-Ruh (main) | read/write | read | **denied** | read/write |

The matrix is `core.learning_isolation.decide`; the API never re-implements it.
`manager_for` is stricter than `read_memory`: a management surface includes
writes, so it is granted only to the owner. The main model can read a
shareable character's memory but cannot manage it.

## 5. Contracts

`core/memory_contracts.py` validates the ten v1 contracts with the standard
library only (D10). `record_payload`, `query_payload`, `access_payload`,
`promotion_payload`, `promotion_result_payload`, and `search_result_payload`
are the builders; `validate_record`, `validate_query`, `validate_access`,
`validate_promotion`, and `validate_promotion_result` are the validators.

The audit `kind` is a string, not an enum, so the new memory kinds are additive:

`learned`, `status`, `reset`, `shared`, `denied`, `memory_access`,
`memory_mutation`, `memory_search`, `memory_promotion`. Phase 4A adds the
operational `api_auth`, `api_lifecycle`, and `api_error` kinds; they carry no
memory content or bearer token.

## 6. Promotion rules

`authorize_promotion(reader, source_owner)` refuses:

- a private source (Natasha) before any path is resolved;
- a source that is not shareable;
- a self-promotion (a store promoting itself);
- an unknown owner.

`promote_memory_records` then:

1. reads the source through `registry.read_memory` (policy-checked);
2. reads only trusted records (provisional or verified);
3. refuses records with no evidence;
4. copies knowledge, entities, relations, and evidence ids;
5. records `shared_knowledge_only`, `source_record`, `source_character`,
   `source_owner`, and the promotion reason in metadata;
6. starts the copy `provisional` (never auto-verified);
7. skips an already-promoted record (idempotent);
8. leaves the source untouched.

`KnowledgeSharing.learn_from` and `LearningCoordinator.learn_from` both call
this gate, so the two surfaces cannot disagree.

## 7. Audit

`LearningAudit` now records `memory_access`, `memory_mutation`,
`memory_search`, and `memory_promotion` beside the existing kinds. A denied
cross-owner read is recorded with the actor and the target owner. An unknown
owner is audited before the refusal is re-raised.

## 8. Finding status (F-01 … F-16)

| ID | Status | Evidence |
|---|---|---|
| F-01 | **Closed** | `CognitiveController` has `memory_session`; GUI/CLI cognition build it. `remember`/`recall` are no longer no-ops. |
| F-02 | **Closed** | `CharacterMemoryView(reader=...)` calls `decide`; a denied view returns empty stats/entries. |
| F-03 | **Closed** | `owner_memory` and `manager_for` require a reader; `manager_for` is self-only; policy runs before path resolution; a cross-owner read returns a `ReadOnlyMemory` facade, so the read path cannot write another owner's store. |
| F-04 | **Closed** | Both `learn_from` implementations call `core.memory_promotion`. |
| F-05 | **Partially closed** | The retriever is candidate-scoped and the API resolves only owner paths. A caller that constructs `MemoryDatabase` directly can still point it at any file; making the database itself own its owner is a Phase 5 hardening. |
| F-06 | **Closed for the API** | `LegacyStoreAdapter` opens read-only and authorizes before opening. Companion/Hakeem stay self-only; Romance belongs to the main model. |
| F-07 | **Closed** | `PersonalityMemoryRegistry._db_path` is the one resolver; `MemoryStoreRegistry` delegates to it. No data was moved. |
| F-08 | **Closed** | `MemorySession._authorize`, `_require_own`, and `__post_init__` log denials. |
| F-09 | **Partially closed** | `CharacterLearning` merges before trimming; `JsonStore` uses a unique temporary file. A cross-process lock (two processes writing one character's file at the same instant) remains a Phase 5 item. |
| F-10 | **Closed** | `MemorySession` logs every mutation; `LearningAudit` has the new kinds. |
| F-11 | **Closed** | Promotion copies entities, relations, and evidence ids; the source is preserved. |
| F-12 | **Closed** | `touch` is one `executemany`; counters are overlaid on read; the query is embedded once and only candidates are scored. |
| F-13 | **Closed** | `contracts/json-schema/v1/*.schema.json`, `contracts/openapi/v1/openapi.json`, and `core/memory_contracts.py`. |
| F-14 | **Deferred** | `LearningStore.rollback` remains event-level (marks events, does not restore a prior record state). Phase 5/6 owns record-level rollback; the API does not pretend otherwise. |
| F-15 | **Closed / preserved** | `WORKING` never persists; `prune_faded` is read-only by default; the deny-list privacy policy is preserved unchanged (D05). |
| F-16 | **Closed** | `CharacterLearning` and `CharacterMemoryView` reject unknown owners. |

## 9. Backward compatibility

- No existing public method was removed.
- `CognitiveController()` with no arguments behaves exactly as before.
- `MemoryStoreRegistry.owner_memory` / `manager_for` gained a **required
  keyword** `reader`; this is the security fix, and all in-repo call sites and
  tests were updated. External callers must pass the reader they act as.
- The legacy databases keep their paths and schemas; the adapters are read-only.
- No schema migration ran. No database file was created by the test suite; the
  tests use temporary roots.

## 10. Security and privacy

- **Natasha** is refused before a path is resolved, in both the API and the
  promotion gate.
- **Cross-character** reads and writes are refused; management is self-only.
  A permitted cross-owner read is a `ReadOnlyMemory` facade whose `touch` is a
  no-op, so it cannot even bump the other owner's access count.
- **The main model** reads shareable characters but cannot promote Natasha.
- **The audit trail** records access, mutation, search, promotion, and denial.
- **Promotion** never auto-verifies and never drops provenance.
- **Legacy adapters** open `mode=ro` with `PRAGMA query_only=ON`; they never run
  a migration or a write.
- **Encryption** remains deferred (D06): local files and backups are protected
  by OS permissions only. This is an accepted risk, not a hidden one.
- **The HTTP service** is not implemented in this phase (D02); the OpenAPI
  document is documentation-only.

## 11. Multi-language boundaries (design only)

| Language | Boundary |
|---|---|
| Python | Owns orchestration, domain rules, authorization, promotion, and audit. Existing APIs stay compatible. |
| Rust | Optional indexing/search/parallelism only; may not own policy or bypass Python authorization; requires ≥2× measured improvement with identical results and a Python fallback (D07). |
| TypeScript | Local browser UI only, through the documented local API; never opens SQLite directly and never re-implements memory rules (D03). |
| SQL / SQLite | Authoritative persistent storage; transaction safety, schema versioning, backup, and recovery are preserved. |
| Kotlin | Future Android client; consumes the same versioned contracts; no implementation in this phase. |

No C++, Go, or additional language is introduced.

## 12. Migration and recovery

- **No data move** (D01/D09). The registry reads the existing paths.
- A future Phase 5 adds a dual-read flag and a migration ledger; Phase 3-M only
  establishes the resolver and the API above the storage chain.
- `core.memory_db.MemoryDatabase.backup` / `restore` remain the validated
  backup path; a corrupt backup is refused before a good database is replaced.
- `core.character_learning` reads a legacy mouth-key file once, so an upgrade
  keeps what a character already knew.

## 13. Tests

```bash
python -m pytest -q \
  tests/test_memory_api.py tests/test_memory_contracts.py \
  tests/test_long_term_memory.py tests/test_character_learning.py \
  tests/test_character_system.py tests/test_character_identity.py \
  tests/test_learning_phase3.py tests/test_learning_cli.py \
  tests/test_agents_phase5.py tests/test_agents_cli_phase5.py \
  tests/test_memory.py tests/test_memory_retriever.py
```

Result: **485 passed** on the focused suite; the new API file contributes 18
tests. The full suite is **8231 passed / 551 skipped**; `python -m ruff check`
is clean; `python -m mypy` reports no issue in **1216** source files;
`python -m evaluation` is **PASS** (`overall` unchanged at **0.9918**).

## 14. Residual risks and next steps

1. **F-05** — `MemoryDatabase` still accepts a caller-supplied path. Phase 5
   should make the database own its owner and refuse a record whose `owner`
   does not match.
2. **F-09** — two *processes* writing one character's JSON at the same instant
   can still lose the later merge. Phase 5 should add a bounded cross-process
   lock around `CharacterLearning._save`.
3. **F-14** — learning rollback is event-level, not record-level. Phase 5/6
   should add compensating snapshots; the API does not claim record-level
   rollback today.
4. **D06** — exports and backups are unencrypted. Revisit before any sync or
   cloud feature.
5. **D02** — no local HTTP service is running. The OpenAPI contract is ready
   for Phase 2B/4.
