# Phase 5A — Storage Registry & Path Security

**Status:** Implemented and verified in the working tree.
**Scope:** Phase 5A only. No data migration, no schema change, no database move,
no training change, and no owner-policy change.
**Authority:** Phase 3-M owner decisions D01–D10, Phase 1A decisions D11–D18,
Phase 4A/4B API contracts, and the existing `core/learning_isolation.py` privacy
matrix.

This report records what the current implementation does, not an intended future
design. It distinguishes verified source findings from deferred work.

---

## 1. Baseline and constraints

- The implementation starts from merged `main` at
  `0d98f8aeb473ad77294a3bc0919397b06257bfde` (Phase 4B merged).
- Existing layouts are preserved exactly:
  - durable memory: `data/memory/<owner>/memory.sqlite3`;
  - owner learning: `data/learning/fayd_al_ruh/...`;
  - character learning records: `data/characters/learning`;
  - character knowledge: `data/characters/<owner>/knowledge_base`;
  - legacy databases: `data/companion.db`, `data/hakeem.db`,
    `data/romance/romance.db`;
  - Workplace: `data/workplace/workplace.db`.
- No database is moved, renamed, deleted, recreated, or migrated.
- D06 encryption remains deferred: files and backups are protected by the
  operating system's permissions only.

---

## 2. Current memory architecture map

| Layer | Location | Owner of the rule |
|---|---|---|
| Working memory | in-process `WorkingMemoryStore` | `core/long_term_memory.py` |
| Episodic / semantic / procedural | SQLite per owner | `core/memory_db.py` + `core/long_term_memory.py` |
| Durable memory path | `data/memory/<owner>/memory.sqlite3` | `StorageRegistry` and `PersonalityMemoryRegistry` |
| Character facts/exchanges | JSON through `JsonStore` | `core/character_learning.py` |
| Append-only character records | `records.jsonl` under the owner's learning folder | `core/character_learning_store.py` |
| Durable learning events | SQLite per owner | `core/learning_store.py` |
| Learning audit | `data/learning/fayd_al_ruh/audit/learning-audit.jsonl` | `core/learning_audit.py` |
| Legacy conversation databases | companion / Hakeem / Romance | `core/memory_api.py` adapters |
| Knowledge graph / ontology / evidence / beliefs | in-process cognitive core | `core/ontology.py`, `core/evidence.py`, `core/belief_revision.py` |

The semantic memory category **references** the Phase-1 graph; it does not create
a second graph.

---

## 3. Current data flow

1. **Capture** — a memory is captured through `LongTermMemory.capture`; working
   memory is runtime-only and is not persisted by default.
2. **Validation** — `MemoryRecord` validates content, kind, confidence, and
   provenance; `core/memory_contracts.py` validates API payloads.
3. **Persistence** — `MemoryDatabase.save`/`save_many` writes a row and its
   search terms in one transaction. `LearningStore` writes events in one
   transaction. Character learning writes an atomically replaced JSON document.
4. **Retrieval** — `MemoryRetriever` ranks candidates; `MemorySession` applies
   `core.learning_isolation.decide` **before** opening a store.
5. **Consolidation** — working items above the importance threshold are promoted
   to episodic records; corrections create a new record and mark the old one
   superseded.
6. **Correction** — never an in-place mutation of the original record.
7. **Archiving** — an archived record remains readable with
   `include_archived=True`; nothing is deleted by retention.
8. **Decay** — `core.memory_decay` is read-only unless an explicit prune is
   requested.
9. **Backup / restore** — SQLite's online backup API writes a consistent copy;
   restore integrity-checks the candidate before replacing anything and keeps a
   `.pre-restore` safety copy.

---

## 4. Owner and permission matrix

The matrix is unchanged from `core/learning_isolation.decide`:

| Reader | Own store | Shareable character | Natasha | Main model |
|---|---|---|---|---|
| Character | read/write | denied | denied | denied |
| Natasha | read/write | denied | read/write | denied |
| Main Fayd Al-Ruh model | read/write | read | **denied** | read/write |

- A write is allowed only to the actor's own store.
- A cross-owner read is policy-checked before a path is resolved.
- A permitted cross-owner read is a `ReadOnlyMemory` facade; it cannot write or
  reinforce the source owner's counters.
- Natasha is refused before any path is resolved and before a record is read.
- Promotion remains explicit, evidence-bearing, and never auto-verifying.

---

## 5. Registry design

`core/storage_registry.py` is the one policy above `core/paths.py`.

### 5.1 Approved path interfaces

- `StorageRegistry.memory_path(owner)` — exact durable memory database.
- `StorageRegistry.learning_dir(owner)` — exact owner learning folder.
- `StorageRegistry.learning_path(owner, filename)` — exact owner learning DB.
- `StorageRegistry.character_learning_root()` — the existing character JSON root.
- `StorageRegistry.character_knowledge_dir(owner)` — the owner's knowledge bank.
- `StorageRegistry.learning_audit_dir()` — the existing audit folder.
- `StorageRegistry.legacy_path(name)` — a registered legacy database.
- `StorageRegistry.validate_path(path, root=...)` — general containment check.
- `StorageRegistry.temporary_path(directory)` — a contained temporary sibling.
- `StorageRegistry.validate_windows_path(path, root)` — platform-independent
  Windows drive/UNC validation.

`store_dir` and `store_dir_for` in `core/learning_isolation.py` remain approved
compatibility interfaces, but they now **delegate to the registry**:
`StorageRegistry.owner_root(CATEGORY_LEARNING, owner)` owns the
`data/learning/fayd_al_ruh/...` layout, and the legacy functions return
`StorageRegistry.learning_dir(owner)`. There is one resolver, so the registry and
the legacy interface cannot drift.

### 5.2 Initialization

`StorageRegistry.__init__` creates **no** directory and opens **no** file.
`ensure_root(category)` is the explicit creation call. `MemoryDatabase` remains
responsible for creating a database's parent when it actually opens the store.

### 5.3 Owner resolution

An owner is resolved through `core.learning_isolation.owner_for` and validated by
`assert_owner` before a path is built. An unknown owner is refused; Natasha's
privacy is not changed.

---

## 6. Path-security rules

`StorageRegistry.validate_path` applies these rules:

1. A relative path is resolved against the approved root, never against the
   process's current directory.
2. Both root and candidate are resolved with `Path.resolve(strict=False)` before
   containment is checked.
3. Containment uses `Path.relative_to`, not a string prefix; a sibling such as
   `memory/jarvis2` cannot pass as `memory/jarvis`.
4. `..` components are refused before resolution, even if they would resolve
   inside the root.
5. A NUL byte, an empty path, or a reserved component is refused.
6. A Windows drive/UNC path on POSIX is refused; Windows paths are handled by
   `PureWindowsPath` + `ntpath` in `validate_windows_path`.
7. An existing symlink that resolves outside the approved root is refused.
8. A path outside the approved root fails closed with `StoragePathError`.
9. A database path must be the exact approved file, not merely under the root.
10. A backup/export may deliberately leave the data root, but its components are
    still validated; a memory backup may not target another owner's memory
    folder.

### Windows notes

- Windows containment is case-insensitive and drive-aware. The implementation
  uses `PureWindowsPath` and `ntpath.commonpath`, not POSIX string logic.
- UNC shares are compared by their `\\server\share` drive component.
- POSIX permission bits are not treated as a Windows security equivalent.
  Encryption at rest remains deferred under D06.

---

## 7. Registry bypasses closed

| Finding | Evidence (current source) | Change | Risk |
|---|---|---|---|
| Caller-supplied `MemoryDatabase` path | `core/memory_db.py` `MemoryDatabase.__init__` | owner-aware constructor; exact registry path; record owner check | High |
| `PersonalityMemoryRegistry._db_path` assembled a path itself | `core/memory_management.py` `_db_path` | delegates to `StorageRegistry.memory_path` | High |
| `MemoryStoreRegistry.legacy(path=...)` accepted any path | `core/memory_api.py` `MemoryStoreRegistry.legacy` | accepts only the registered legacy path; direct test adapters remain explicit | High |
| Learning store path was caller-supplied in the coordinator | `core/learning_coordinator.py` `_base_dir` / `LearningStore` | registry-validated exact owner path | Medium |
| Character learning root could be any root | `core/character_learning.py` `__init__` | default uses registry; explicit test root remains explicit | Medium |
| Character knowledge root was assembled separately | `core/character_knowledge.py` `__init__` | default uses registry owner path | Medium |
| Audit root was assembled separately | `core/learning_audit.py` `__init__` | default uses registry audit folder | Medium |
| Legacy defaults assembled in three places | `companion/config.py`, `hakeem/config.py`, `core/romance/storage.py` | all use explicit `LEGACY_STORES` mappings | Medium |
| Workplace default path assembled separately | `gui/workplace.py` `WorkplaceService.__init__` | default uses registry category root | Low |

`LongTermMemory` only supplies an owner to `MemoryDatabase` when it was built
with a registry; the public owner stores always supply one. A direct
`MemoryDatabase(..., owner=...)` call is always validated against the default
registry, so there is no unflagged path bypass. `LearningStore` follows the same
rule: a managed construction validates the exact owner path through the registry,
while `allow_unmanaged_path=True` is the explicit isolated test/legacy-recovery
seam.

---

## 8. Legacy compatibility

`LEGACY_STORES` records each legacy store's name, owner, title, relative
location, and existing environment override:

| Name | Owner | Location | Override |
|---|---|---|---|
| `companion` | `natasha` | `data/companion.db` | `FAYD_NATASHA_DB` |
| `hakeem` | `hakeem` | `data/hakeem.db` | `FAYD_HAKEEM_DB` |
| `romance` | `fayd_al_ruh` | `data/romance/romance.db` | — |

- No file is moved.
- The adapters stay read-only (`mode=ro`, `PRAGMA query_only=ON`) and
  self-owner-only.
- An environment override is an explicit registered location, not an arbitrary
  caller path.
- A synthetic test database is built by constructing `LegacyStoreAdapter`
  directly with the test's temporary path; the registry-controlled surface does
  not accept an unregistered path.

---

## 9. Duplicate and overlapping storage responsibilities

These are **existing** responsibilities; Phase 5A does not merge them:

- `core/character_learning.py` (JSON facts/exchanges) and
  `core/character_learning_store.py` (append-only records) both describe a
  character's learning. They are complementary views, not duplicates to merge in
  this phase.
- `core/memory_db.py` (durable memory) and `core/learning_store.py` (learning
  events) are separate databases by design.
- `data/characters/learning` and `data/learning/fayd_al_ruh/characters/<owner>`
  are different stores with different formats and retention rules.
- `data/knowledge_base` is a bulk reference corpus, never a governed belief store.
- Companion, Hakeem, and Romance databases remain their own adapters under D04.

A future consolidation is explicitly deferred to Phase 5C.

---

## 10. Tests

`tests/test_storage_registry.py` covers:

- canonical memory, learning, character, and audit paths;
- side-effect-free registry construction;
- unknown category/owner refusal;
- explicit legacy mappings and environment override;
- exact owner database path enforcement;
- foreign-record refusal;
- parent traversal, absolute escape, invalid components, symlink escape;
- Windows drive/UNC validation;
- temporary-path containment;
- unregistered legacy adapter path refusal;
- working registered legacy adapter;
- Natasha privacy and shareable main-model reads;
- memory backup cannot target another owner;
- auxiliary path traversal.

Focused memory/character/learning/legacy tests: **812 passed**. Full suite:
**8313 passed, 555 skipped** (skips are GUI/display tests with no display).
`ruff check .` passed; `mypy` passed on **1234 source files**; the evaluation
gate passed at **overall 0.9918** with no regression; contract validation passed
**4/4**. The full suite was run without `xvfb-run` because Xvfb is not installed
in this environment; the GUI tests skipped cleanly rather than failing.

---

## 11. Remaining limitations

- D06 encryption at rest remains deferred.
- Generic `JsonStore` and `SqliteStore` still accept an explicit root for
  non-owner application state (themes, preferences, training state). They are
  path-safe against namespace/key traversal, but their root is chosen by the
  caller. Owner-scoped stores that use them are routed through the registry.
- `WorkplaceService(db_path=...)`, `CompanionConfig(db_path=...)`,
  `HakeemConfig(db_path=...)`, and `CompanionStorageService(root=...)` remain
  explicit test/adapter seams. Their production defaults use the registry.
- A cross-process file lock for two processes writing one character JSON file is
  still a Phase 5 item; the existing merge-before-trim behaviour is preserved.
- Legacy environment overrides are explicitly registered but can point outside
  the data root; this is intentional backward compatibility and is documented.
- No database migration, schema change, or data movement is performed.

---

## 12. Deferred work

- **Phase 5B** — API/application integration for the registry and any additional
  local service surface.
- **Phase 5C** — dual-read migration ledger, consolidation of overlapping
  character/learning stores, and any actual move of legacy data.
- **Phase 5D** — QA, recovery, performance, and encryption-at-rest decisions.

Phase 5A does not begin any of these.

---

## 13. Acceptance

Phase 5A is acceptable when:

1. every managed owner store resolves through the registry;
2. a caller cannot point a managed memory/learning store at another owner's
   database;
3. path traversal, absolute escape, invalid components, symlink escape, and
   Windows drive/UNC violations fail closed;
4. legacy databases remain readable at their existing locations;
5. Natasha's privacy matrix is unchanged;
6. the focused and full verification gates pass with no regression.
