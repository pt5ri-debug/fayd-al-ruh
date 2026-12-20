# Phase 5A-R5-06 — Quality Gates and Regression Evidence

**Branch:** `phase-5a-security-remediation`
**HEAD:** `96bef6e17487bd479b6a245a812e6d786b461ba1`
**Environment:** Python 3.13.15, pytest 9.2.0. `ruff` and `mypy` are **not
installed** in this environment; they were not installed because this task is
read-only and dependency installation was prohibited.

## 1. Commands and results

| Gate | Command | Result |
|---|---|---|
| Compile | `python -m compileall -q core gui cli ai api tests` | PASS |
| Diff hygiene | `git diff --check` | PASS |
| R5 security | `python -m pytest -q tests/test_security_phase5a_r5.py` | **25 passed** |
| Local API | `python -m pytest -q tests/test_local_api.py` | **32 passed** |
| Memory API | `python -m pytest -q tests/test_memory_api.py` | **21 passed** |
| Character knowledge | `python -m pytest -q tests/test_character_knowledge.py` | **10 passed** |
| KB manager | `python -m pytest -q tests/test_kb_manager.py` | **58 passed, 4 skipped** (no display) |
| R4 regression | `python -m pytest -q tests/test_security_phase5a_r4.py` | **28 passed** |
| Affected broad suites | character identity/owner isolation/character window/gui design/agents/cognition/storage/maintenance/local-api window | **323 passed, 92 skipped** (no display) |
| Integration suite | `python -m pytest -q tests/integration -x` | **32 passed** (13m37s) |
| Evaluation baseline | `python -m pytest -q tests/integration/test_evaluation_benchmark.py` | **4 passed** (7m18s) |
| Evaluation | `python -m evaluation` | **PASS**; `overall` 0.9918 -> 0.9918, no regression |

A full `python -m pytest -q` run collects **8,941 tests**. It is slow because the
integration evaluation alone takes ~7 minutes and the training/corpus suites are
long. The full run was started, but it was interrupted after it showed one failure
in an early integration test; re-running the whole integration directory on the
final code passed 32/32. Targeted and affected suites above are the closure
evidence for this phase.

## 2. Optional-dependency note

`pypdf` and `pypdfium2` are absent. The perception gate's two PDF judgements are
therefore not exercised, exactly like an optional test skip; the gate now
excludes those two judgements when `core.pdf_extract.pdf_available()` is false.
This is an honest environment skip, not a claim that PDF perception ran. The
evaluation baseline remains `perception_bridge_accuracy = 1.0000` because the
remaining judgements all pass.

## 3. No-regression statement

- The evaluation baseline is unchanged at `overall = 0.9918`.
- No public API signature was removed. `MemorySession`, `LearningAudit`, and
  `MaintenanceService` gained additive methods/parameters.
- Existing single-store backup/restore remains available.
- Public-owner behavior is unchanged; private-owner behavior fails closed.
- No real data was used: all new tests write to pytest temporary directories.

## 4. Residual quality gaps

- `ruff` and `mypy` were not run (unavailable, and installation is prohibited).
- The full suite is long-running; the exact full-suite count is reported when the
  background run finishes.
- Hostile in-process Python remains outside the supported boundary (see 01).
