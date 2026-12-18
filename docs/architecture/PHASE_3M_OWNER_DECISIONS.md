# Phase 3-M — Unified Memory: Owner Decision Register (Approved)

**Status:** Approved by the owner; recorded for implementation.
**Recorded:** 2026-12-18
**Repository baseline:** `main` @ `56d168b` (shallow clone)
**Working tree at recording:** clean (no source, database, or configuration change)
**Authority:** this register is the authoritative decision record for Phase 3-M.
It is grounded in the repository-grounded audit *Fayd Al-Ruh — Phase 3 Execution
Preparation* (the F-01…F-16 findings re-verified against `56d168b`).

> **Scope of this document.** It records decisions and their verification only.
> It does **not** implement Phase 1 or any later phase, does not modify any
> database or user data, and does not run a migration. No test, benchmark,
> build, install, commit, or push was performed while producing it.

---

## 1. Approved decisions

| ID | Decision | Approved choice |
|---|---|---|
| D01 | Physical storage layout | **Registry-over-legacy** (one registry resolves existing paths; no data move in Phase 3-M) |
| D02 | Local API transport | **Python standard-library `http.server`** (no new dependency) |
| D03 | TypeScript interface | **Local browser UI**, with **Tkinter retained as the default application** |
| D04 | Companion / Hakeem / Romance databases | **Keep existing databases; integrate through adapters** |
| D05 | Privacy policy | **Preserve the existing Natasha-private policy unchanged** (owner matrix unchanged) |
| D06 | Export / backup encryption | **Defer implementation; document the risks** |
| D07 | Rust adoption | **Require ≥2× measured improvement with identical results and a working Python fallback** |
| D08 | Phase naming | **Phase 3-M — Unified Memory** |
| D09 | Migration compatibility | **One release of dual-read before cutover** |
| D10 | Dependencies | **No new mandatory base dependencies** |

---

## 2. Verification of each decision against the current repository

Every decision was checked against source at `56d168b`. Tags: **[V]** verified,
**[D]** documented, **[A]** assumption, **[R]** recommendation.

### D01 — Registry-over-legacy · **[V]**
- The isolation policy already exposes the one resolver pair:
  `core/learning_isolation.py:167-200` (`store_dir`, `store_dir_for`).
- The legacy roots exist and remain valid:
  `core/paths.py:341-354` (`data/characters/learning`),
  `core/paths.py:508-517` (`data/memory/<owner>`),
  `core/paths.py:520-541` (`data/learning/fayd_al_ruh/...`).
- **Conflict to close in Phase 3-M:** `PersonalityMemoryRegistry._db_path`
  (`core/memory_management.py:354-363`) computes `memory_root_dir()/owner`
  directly, while its own docstring (`:338`) and `core/paths.py:508-517` say the
  path is resolved through `store_dir`. The registry must become the single
  resolver and must read both layouts (legacy + canonical) without moving data.
- **No data move is required by this decision.** Phase 5 owns any consolidation.

### D02 — Standard-library `http.server` · **[V]**
- `http.server` imports successfully and `ThreadingHTTPServer` is available in
  the inspected interpreter (Python 3.13.15; project requires ≥3.12).
- There is **no** HTTP framework in the project today:
  `pyproject.toml` and every `requirements*.txt` contain no
  `fastapi`/`flask`/`uvicorn`/`starlette`/`aiohttp`/`tornado` (grep hits = 0).
- **Constraint:** `http.server` is not a hardened server. The Phase 2B/4
  service must bind `127.0.0.1` only, reject non-loopback `Host`/`Origin`, and
  require a per-process bearer token. Phase 1 remains documentation-only
  (OpenAPI), with **no** runtime server.

### D03 — Local browser UI, Tkinter default · **[V]**
- Tkinter is the current GUI: `gui/app.py:28` (`import tkinter as tk`),
  `gui/__main__.py`, and the CLI entry `cli/__main__.py:204` (`"gui": run_gui`)
  → `cli/menu.py:144-148` (`run_gui` imports `gui.app.main`).
- No Electron, Tauri, `package.json`, `tsconfig.json`, or `*.tsx` exists
  (count = 0).
- **Constraint:** the future browser UI is opt-in and must never replace
  `python -m gui`. Packaging currently excludes any `ui/` or `contracts/`
  folder (`pyproject.toml:30-34`; `fayd-al-ruh.spec:20-40`), so Phase 2B/4 will
  need a build-config change — not part of this phase.

### D04 — Adapters for companion / Hakeem / Romance · **[V]**
- The companion database exposes a usable adapter surface:
  `companion/database.py:245-316` (`query`, `query_one`, `execute`, `backup`,
  `restore`).
- Hakeem reuses `CompanionDatabase` (`hakeem/hakeem_agent.py:35,112-115`) with
  its own file (`hakeem/config.py:55-66`, `data/hakeem.db`).
- Romance resolves its own file: `core/romance/storage.py:84-90`
  (`romance.db`, `core/paths.py:368-370`).
- **Conflict to close:** these stores are outside `core/learning_isolation`
  today (F-06; only `core/romance/model.py` mentions the policy, in a
  docstring). The adapters must call the policy **before** opening a store, so
  Natasha's companion memory is not readable by another owner through the
  adapter. No schema change is required.

### D05 — Preserve the Natasha-private matrix · **[V]**
- `core/learning_isolation.py:84` `PRIVATE_OWNERS = {natasha}`;
  `:87-89` `SHAREABLE_OWNERS` = the other six; `:203-240` `decide` enforces the
  matrix.
- **Conflict to close:** the matrix is bypassed by
  `core/character_memory_view.py:355-374` (self-authorised view),
  `core/memory_management.py:365-399` (unguarded `owner_memory`/`manager_for`),
  and the out-of-policy databases (D04). Phase 3-M closes these **without**
  changing the matrix.

### D06 — Encryption deferred · **[V]**
- No encryption dependency exists (`cryptography`/`fernet`/`pycryptodome` hits
  = 0 in `pyproject.toml`, `requirements*.txt`, `core/`, `companion/`).
- Backups are plaintext: `core/memory_db.py:603-654` (SQLite online backup),
  `gui/maintenance.py:214-250` (raw file copy).
- **Accepted risk (documented):** local memory, exports, and backups are
  protected by OS file permissions only. This must be recorded in the security
  assessment and revisited before any sync/cloud feature.

### D07 — Rust ≥2× gate · **[V]**
- No Rust exists (0 `Cargo.toml`/`*.rs`). The current implementations are pure
  Python: `core/memory_retrieval.py:101` (`weighted`), `:372-397`
  (`_semantic_scores`), `:399-411` (`_recency`, `_frequency`).
- **Constraint:** Rust stays an optional extra. It must not enter
  `pyproject.toml` `dependencies` or `requirements.txt`, must not touch SQLite,
  ownership, policy, audit, or promotion, and must ship a Python fallback with
  identical results.

### D08 — Phase 3-M naming · **[V]**
- `docs/architecture/PHASE_3_IMPLEMENTATION_REPORT.md` already exists and covers
  **cognitive and experience-based learning** (see
  `docs/architecture/README.md:66-71`). Using “Phase 3-M — Unified Memory”
  avoids the collision.

### D09 — One release of dual-read · **[V]**
- No migration engine exists today. Legacy paths (D01) and validated backup /
  restore (`core/memory_db.py:603-654`) are the building blocks. Phase 5 will
  add a ledger and a dual-read flag; Phase 3-M must not move data.

### D10 — No new mandatory base dependencies · **[V]**
- Declared base runtime dependencies: `pyproject.toml` `dependencies =
  ["numpy>=2.0", "requests>=2.31"]`.
- CI installs `requirements.txt`, which adds `pypdf`, `python-pptx`, `pytest`,
  `ruff`, `mypy` for CI coverage; those are test/CI dependencies, not new
  runtime requirements.
- **Constraint for Phase 1:** contract validation must be implemented with the
  standard library (a small validator), or use an **optional** dev/test
  dependency — never a new mandatory base dependency. A `jsonschema` extra may
  be added only with explicit approval.
- **Pre-existing observation (not caused by these decisions):**
  `requirements.txt` pins `requests==2.34.2` while `pyproject.toml` declares
  `requests>=2.31`. This mismatch predates Phase 3-M and is recorded for the
  dependency owner; it does not block Phase 1.

---

## 3. Authoritative audit baseline (re-verified at `56d168b`)

The following findings are the repository-grounded baseline Phase 3-M must
close. They were re-checked against the current source (not assumed).

| ID | Finding | Evidence (current source) |
|---|---|---|
| F-01 | Durable memory not wired into GUI/CLI; `remember()` no-op, `recall()` empty | `core/cognitive_controller.py:142,256-259,1213-1215,1259-1263`; `gui/cognition.py:54`; `cli/cognition.py:62` |
| F-02 | `CharacterMemoryView` self-authorises | `core/character_memory_view.py:132-133,355-374` (365); `gui/cognition.py:663-675` |
| F-03 | `owner_memory()` / `manager_for()` unguarded | `core/memory_management.py:365-372,396-399` |
| F-04 | Two competing `learn_from` implementations | `core/knowledge_sharing.py:162-245` vs `core/learning_coordinator.py:180-244` (201,203,222) |
| F-05 | Unscoped DB reads; retriever candidates unscoped | `core/memory_db.py:496,523,542,557`; `core/memory_retrieval.py:238-243` |
| F-06 | Companion/Hakeem/Romance DBs bypass the policy | `companion/config.py:50-61`; `hakeem/config.py:55-66`; `core/paths.py:368-370` |
| F-07 | Fragmented roots; `_db_path` contradicts documented `store_dir` | `core/memory_management.py:338,354-363`; `core/learning_coordinator.py:142-145`; `core/character_learning.py:482-485` |
| F-08 | Denied memory reads not audited | `core/memory_management.py:374-383` |
| F-09 | Concurrent writers can lose updates | `core/character_learning.py:519,583,704`; `storage/json_store.py:34-39` |
| F-10 | Memory mutations not audited | `core/memory_management.py:200,228,234,252,323` |
| F-11 | Sharing drops entities/relations/evidence | `core/learning_coordinator.py:205-225` |
| F-12 | `touch` N+1 writes; semantic re-embeds query | `core/memory_db.py:340-360`; `core/memory_retrieval.py:390` |
| F-13 | No versioned contracts | no `*.schema.json`/OpenAPI; `core/memory_record.py` `to_primitive` has no `contract_version` |
| F-14 | Learning rollback is event-level only | `core/learning_store.py:443-516` |
| F-15 | Contract footguns (`WORKING`+persist, `prune_faded` writes, deny-list privacy) | `core/long_term_memory.py:255-257`; `core/character_memory_view.py:290-296`; `core/learning_isolation.py:84` |
| F-16 | `CharacterLearning` accepts unknown owners | `core/character_learning.py:458-468` |

---

## 4. Updated dependency map

### 4.1 Runtime (unchanged, mandatory)
- `numpy>=2.0`, `requests>=2.31` (`pyproject.toml`). **D10 forbids additions.**

### 4.2 CI / test (already in `requirements.txt`)
- `pypdf`, `python-pptx`, `pytest`, `ruff`, `mypy` (plus the base runtime pins).
- No new CI dependency is required by Phase 1.

### 4.3 Proposed optional components (not installed, not mandatory)
- **Local API:** standard library `http.server` / `ThreadingHTTPServer` (D02).
- **Contracts:** JSON Schema Draft 2020-12 validated by a small stdlib
  validator; optional `jsonschema` only with approval (D10).
- **Rust:** `pyo3` / `maturin` / `criterion` — optional extra, build-time only,
  gated by D07; Python fallback mandatory.
- **TypeScript UI:** Node + bundler + test runner — build-time only, opt-in,
  never replaces Tkinter (D03).

### 4.4 Internal dependency direction (must be preserved)
`core/learning_isolation.py` and `core/paths.py` are leaves.
`memory_record → memory_db → long_term_memory → memory_retrieval` is the
storage chain. The Phase 3-M registry/API sits **above** that chain and
**below** every surface; nothing may call the storage chain directly afterwards.

---

## 5. Confirmed phase execution order

```
Phase 0  (audit + this register)                    ✅ complete
   │
   ▼
Phase 1  Contracts (JSON Schema v1 + OpenAPI v1)    next
   │
   ├──────────────► Phase 2A  Rust (optional; D07 gate)
   ├──────────────► Phase 2B  TypeScript browser UI (optional; D03)
   └──────────────► Phase 3-M Python Unified Memory API (critical path)
                              │
                              ▼
                     Phase 4  Integration (2A/2B + 3-M)
                              │
                              ▼
                     Phase 5  Dual-read migration (D01/D04/D09)
                              │
                              ▼
                     Phase 6  QA, security, offline, recovery, performance
```

Rules: Phase 1 precedes 2A/2B/3-M. Phase 4 requires the relevant 2A/2B output
and 3-M. Phase 5 requires 3-M. Phase 6 requires 4 and 5. Phase 3-M is the
critical path; 2A/2B must not delay it. Each phase stops for owner review.

---

## 6. Unresolved conflicts and open risks

| # | Item | Type | Resolution path |
|---|---|---|---|
| 1 | `_db_path` bypasses `store_dir` (F-07) while docs claim otherwise | Doc/code inconsistency | Phase 3-M registry becomes the single resolver; read legacy + canonical |
| 2 | `CharacterMemoryView` / `manager_for` bypass the matrix (F-02/F-03) | Security conflict with D05 | Phase 3-M reader-bound API + isolation gate |
| 3 | Companion/Hakeem/Romance stores outside the policy (F-06) | Security conflict with D04/D05 | Adapters call `decide()` before opening; no schema change |
| 4 | `requirements.txt` (`requests==2.34.2`) vs `pyproject.toml` (`requests>=2.31`) | Pre-existing dependency inconsistency | Recorded; not blocking; owner/dependency review |
| 5 | `http.server` is not hardened | Security constraint for D02 | Loopback bind, Host/Origin checks, bearer token, no remote access |
| 6 | Packaging excludes future `ui/` and `contracts/` | Build constraint | Phase 2B/4 build-config change (not this phase) |
| 7 | Encryption deferred (D06) | Accepted risk | Document in security assessment; revisit before sync/cloud |
| 8 | No Rust/TS toolchain in CI | Build constraint | Optional jobs in Phase 2A/2B; base CI unchanged |
| 9 | `docs/architecture/README.md` records an older baseline (2.3.0, 55 metrics) | Historical doc drift | Left intact; this register records the current baseline |

---

## 7. Phase 1 readiness assessment

**Status: READY.**

| Prerequisite | Status |
|---|---|
| Phase 0 audit complete and re-verified | ✅ |
| Owner decisions D01–D10 approved and recorded | ✅ this document |
| No new mandatory base dependency required | ✅ stdlib validation |
| No runtime server required in Phase 1 | ✅ OpenAPI is documentation-only |
| Contract scope defined (10 contracts) | ✅ COMMAND 01 |
| Baseline reproducible | ✅ `56d168b`, clean tree, 462 test files / 8,527 tests |
| Evaluation reference | ✅ `evaluation/baseline.json` `overall = 0.991814`; 79 metrics (recorded, not re-run) |

**Phase 1 will not:** move data, change `memory_db`/`learning_store`, run a
server, add Rust/TS, or add a mandatory dependency.

**Phase 1 output will be submitted for owner review before Phase 3-M consumes
it.** The contract field sets (especially which fields are public vs private in
`CharacterIdentity.v1` and the memory payloads) are the reviewable artifact of
Phase 1, not a precondition to start it.

---

## 8. Change control

- This document is the only change made for this task.
- No memory database, user data, migration, commit, or push was performed.
- Phase 1 must not start until the owner authorizes it.
