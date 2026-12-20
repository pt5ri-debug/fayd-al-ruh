# Phase 5A-R5 — Remaining Work Preflight

**Status:** preflight complete; implementation in progress.
**Scope:** Phase 5A-R1-R5 remaining security closure and independent-audit preparation.
**Repository:** `/workspace/project/fayd-al-ruh`
**Branch:** `phase-5a-security-remediation`
**Checkpoint HEAD:** `96bef6e17487bd479b6a245a812e6d786b461ba1`
**Recorded:** 2026-12-18

## 1. Repository identity

| Check | Observed | Expected | Result |
|---|---|---|---|
| Repository path | `/workspace/project/fayd-al-ruh` | same | PASS |
| Branch | `phase-5a-security-remediation` | same | PASS |
| HEAD | `96bef6e17487bd479b6a245a812e6d786b461ba1` | same | PASS |
| Staged files | 0 | preserve | PASS |
| Unstaged modified files | 46 | preserve | PASS |
| Untracked files | 3 | preserve | PASS |
| `git diff --check` | clean | clean | PASS |

No commit, push, merge, rebase, reset, checkout, restore, or history rewrite was
performed during this preflight.

## 2. Complete initial Git inventory

### 2.1 Unstaged modified files (46)

```text
ai/characters.py
ai/ollama_client.py
api/server.py
cli/autonomy.py
cli/characters.py
cli/learning.py
cli/maintenance.py
core/agents/learning_scope.py
core/agents/memory_access.py
core/agents/system.py
core/character_identity_gate.py
core/character_isolation_gate.py
core/character_learning.py
core/character_learning_store.py
core/character_memory_gate.py
core/character_memory_view.py
core/character_seeding.py
core/knowledge_base.py
core/knowledge_sharing.py
core/learning_coordinator.py
core/learning_gate.py
core/learning_isolation.py
core/learning_pipeline.py
core/learning_store.py
core/long_term_memory.py
core/memory_api.py
core/memory_db.py
core/memory_gate.py
core/memory_management.py
core/storage_registry.py
core/web_source.py
gui/character_evaluation.py
gui/character_manager.py
gui/maintenance.py
ml/training/datasets.py
tests/test_agents_phase5.py
tests/test_character_knowledge.py
tests/test_character_learning.py
tests/test_character_seeding.py
tests/test_character_system.py
tests/test_learning_phase3.py
tests/test_local_api.py
tests/test_long_term_memory.py
tests/test_memory_api.py
tests/test_owner_isolation_r1.py
tests/test_storage_registry.py
```

### 2.2 Untracked files (3)

```text
core/trusted_identity.py
docs/architecture/PHASE_5A_R5_PREFLIGHT.md
tests/test_security_phase5a_r4.py
```

### 2.3 Diff summary at preflight

`46 files changed, 2241 insertions(+), 429 deletions(-)` (including the prior
preflight document). The working tree already contained the uncommitted
Phase 5A-R1-R4 remediation; it was not cleaned or discarded.

## 3. Existing remediation changes confirmed present

- `core/trusted_identity.py` exists and defines `TrustedActor`,
  `TrustedAuthority`, `issue_trusted_actor`, `verify_trusted_actor`, and
  `require_private_authority`.
- `core/memory_api.py` carries `MemorySession`/`MemoryStoreRegistry` authority
  enforcement.
- The private-owner constructors (`LongTermMemory`, `MemoryDatabase`,
  `LearningStore`, `CharacterLearning`, `CharacterLearningStore`,
  `LearningPipeline`, `LearningCoordinator`, `PersonalityMemoryRegistry`) carry
  `require_private_authority`.
- `api/server.py` mints a capability only after bearer-token verification.
- `tests/test_security_phase5a_r4.py` exists.

## 4. Preservation directories

The two preservation directories were checked by metadata only; their contents
were not opened, read, hashed, or modified.

```text
/workspace/project-preservation/fayd-al-ruh-phase-5a-20261219-191837
/workspace/project-preservation/fayd-al-ruh-phase-5a-20261219-191822
```

Metadata observed at preflight:

```text
fayd-al-ruh-phase-5a-20261219-191837  mtime=1797707917  size=4096
fayd-al-ruh-phase-5a-20261219-191822  mtime=1797707902  size=4096
```

`data/romance/romance.db` was not opened, read, modified, or inspected.

## 5. Test-data safety

Every new security/backup test in this phase uses `tmp_path`, a temporary
`FAYD_DATA_DIR`, or an explicitly supplied temporary data root. No test targets
real `data/`, `data/romance/romance.db`, or either preservation directory.

## 6. Tool availability

| Tool | Status |
|---|---|
| `pytest` | available (`pytest 9.2.0`) |
| `numpy` | available (verification environment only) |
| `requests` | available (verification environment only) |
| `ruff` | unavailable (`No module named ruff`) |
| `mypy` | unavailable (`No module named mypy`) |
| `xvfb-run` | unavailable; Tk window tests skip without a display |
| `python -m evaluation` | available |

No dependency was installed or changed during this preflight.

## 7. Known audit findings entering R5

The independent R1-R4 audit reported:

- **AUD-01 / CRITICAL:** caller-controlled actor/reader strings and reachable
  private registry/path references permit cross-owner and Natasha writes.
- **AUD-02 / CRITICAL:** `cli characters` mutating commands can write/delete
  character memory without an authenticated actor.
- **AUD-03 / HIGH:** `MaintenanceService` memory restore leaves stale WAL/SHM
  and can reintroduce records absent from the backup.
- **AUD-04 / HIGH:** `MaintenanceService` learning restore accepts a learned-item
  payload with no owner.
- **AUD-05 / HIGH:** failed `MemoryDatabase.restore`/`LearningStore.restore` can
  change the live store without automatic verified rollback.
- **AUD-06 / HIGH:** `CharacterLearning`/`CharacterLearningStore` accept a
  symlinked root and can write outside the approved root.
- **AUD-07 / HIGH:** `TokenStore` accepts symlinked/hard-linked token files.
- **AUD-08 / MEDIUM:** `MemorySession.actor` is mutable; audit queries can expose
  foreign record identifiers.
- **AUD-09 / MEDIUM:** `MemorySession.close()` does not invalidate retained
  writable references.
- **AUD-10 / HIGH:** `MaintenanceService` backup omits `CharacterLearning` JSON
  facts/exchanges.
- **AUD-11 / MEDIUM:** `CharacterLearningStore.append_many()` is not atomic and
  append failures are swallowed.
- **AUD-12 / MEDIUM:** `CharacterLearning._save()` swallows persistence failures.
- **AUD-13 / MEDIUM:** TOCTOU exposure between path validation and open/replace.
- **AUD-14 / MEDIUM:** Maintenance rollback uses `best_effort` and is not
  verified.
- **AUD-15 / LOW:** documentation overstates path/registry coverage.

## 8. Safety restrictions for this execution

- Stay on `phase-5a-security-remediation`.
- Do not commit, push, merge, rebase, reset, checkout, restore, or rewrite.
- Do not modify either preservation directory or `data/romance/romance.db`.
- Do not run migrations, training, model downloads, or dependency changes.
- Do not weaken D01-D18, `PRIVATE_OWNERS`, `SHAREABLE_OWNERS`, or the owner matrix.
- Use synthetic temporary roots for every new test.
- Do not claim acceptance; a separate read-only audit is still required.
