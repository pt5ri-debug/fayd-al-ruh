# Phase 5A-R5 — Preflight Baseline

**Status:** In progress; uncommitted remediation.
**Scope:** Phase 5A-R1-R5 security boundary and data-integrity remediation.
**Branch:** `phase-5a-security-remediation`
**Checkpoint HEAD:** `96bef6e17487bd479b6a245a812e6d786b461ba1`

## 1. Repository state at start

The working tree was already dirty with the uncommitted Phase 5A-R1-R4
implementation. It was not cleaned, reset, checked out, or otherwise rewritten.

- Branch: `phase-5a-security-remediation`
- HEAD: `96bef6e17487bd479b6a245a812e6d786b461ba1`
- Staged files: none
- Unstaged files: 25 modified
- Untracked files: `tests/test_security_phase5a_r4.py`
- `git diff --stat`: 25 files, 1722 insertions, 360 deletions
- `git diff --check`: clean

The modified files present at the start were:

```
ai/ollama_client.py
api/server.py
cli/autonomy.py
cli/characters.py
cli/learning.py
cli/maintenance.py
core/agents/memory_access.py
core/character_learning.py
core/character_learning_store.py
core/character_memory_view.py
core/knowledge_base.py
core/knowledge_sharing.py
core/learning_coordinator.py
core/learning_store.py
core/long_term_memory.py
core/memory_api.py
core/memory_db.py
core/memory_gate.py
core/storage_registry.py
core/web_source.py
gui/maintenance.py
ml/training/datasets.py
tests/test_long_term_memory.py
tests/test_owner_isolation_r1.py
tests/test_storage_registry.py
```

Untracked: `tests/test_security_phase5a_r4.py`.

## 2. Known audit findings entering R5

The independent R1-R4 audit reported these material findings:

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

## 3. Environment and tools

- Python: `3.13.15`
- OS: Linux x86_64
- `pytest`: unavailable
- `numpy`: unavailable
- `ruff`: unavailable
- `mypy`: unavailable
- `xvfb-run`: unavailable
- `tkinter`: importable; no display

No dependency was installed. No network access was used. No production or
protected database was opened. The two preservation directories were confirmed
to exist by `test -d` only; their contents were not opened, read, hashed, or
modified.

## 4. Safety restrictions for this execution

- Do not commit, push, merge, switch branches, rebase, amend, or rewrite history.
- Do not touch `data/romance/romance.db` or either preservation directory.
- Do not run migrations, training, model downloads, or dependency installation.
- Use only temporary synthetic stores for security tests.
- Do not weaken Natasha's private-owner policy or D01-D18.
- Do not delete or overwrite pre-existing user changes.

## 5. Baseline integrity

The final Git inventory will be compared with this baseline. Any change beyond
the intended R5 implementation files must be reported, not hidden.
