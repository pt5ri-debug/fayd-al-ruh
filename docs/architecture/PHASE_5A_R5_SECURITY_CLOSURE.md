# Phase 5A-R5 — Security Closure Summary

**Branch:** `phase-5a-security-remediation`
**Checkpoint HEAD:** `96bef6e17487bd479b6a245a812e6d786b461ba1`
**Scope:** remaining Phase 5A security closure and independent re-audit evidence.
**No commit, push, merge, rebase, reset, checkout, or restore was performed.**

## 1. Verdict

The R5 findings are closed for the **supported threat model** (untrusted
clients/input). Hostile Python code already inside the interpreter is an explicit
residual limitation, not a claimed closure. The local API, trusted authority,
audit privacy, Natasha knowledge privacy, and unified backup paths have direct
tests.

## 2. Prior critical finding

| Prior finding | Status | Evidence |
|---|---|---|
| Direct in-process identity bypass: private owner `natasha` reachable without a trusted capability via `PersonalityM...` (truncated in the supplied audit) | **Closed for the supported boundary** | `core/trusted_identity.py` issuer enforcement; `require_private_authority` before path/store opening; 25 R5 tests; all affected suites green. |

The supplied text was truncated at `PersonalityM...`; the exact original identifier
is not reproduced here. The class of defect -- a private-owner path reachable from
an owner string or a caller-created capability -- is covered by the new issuer and
capability tests.

## 3. Findings and dispositions

| ID | Finding | Disposition | Report |
|---|---|---|---|
| R5-01 | `issue_trusted_actor("natasha")` minted without an issuer | Fixed: issuer required | 01 |
| R5-02 | Caller-created `TrustedAuthority`/`TrustedIssuer` could mint | Fixed: process-local authority/issuer verification | 01 |
| R5-03 | Capability not actor-bound | Fixed: HMAC actor binding + guard comparison | 01 |
| R5-04 | Header/query/body actor spoofing | Verified/covered by tests | 02 |
| R5-05 | Token for one actor could be used as another | Verified: token actor must equal session actor | 02 |
| R5-06 | Direct `MemorySession.audit_events()` bypassed API privacy | Fixed: one `visible_events` policy | 03 |
| R5-07 | Audit pagination could expose hidden private events | Fixed: filter before window | 03 |
| R5-08 | Denied cross-owner access not consistently auditable | Session denials logged; store-level constructors fail closed | 03 |
| R5-09 | Natasha character knowledge corpus reachable by path | Fixed: capability + `assert_read` before path | 04 |
| R5-10 | Natasha knowledge could enter training/export/backup | Verified: training excludes; backup excludes corpus | 04/05 |
| R5-11 | Cross-store backup omitted character facts/exchanges | Fixed: unified manifest includes them | 05 |
| R5-12 | No coordinated restore validation/rollback | Fixed: verify-all, stage-all, replace, rollback | 05 |
| R5-13 | Mixed-owner backup possible | Fixed: manifest/component owner check | 05 |
| R5-14 | Interrupted backup could damage prior backup | Fixed/tested: new directory only; failure removes it | 05 |
| R5-15 | JSONL partial tail could crash or be hidden | Reported as data loss, complete records preserved | 05 |

## 4. What is not claimed

1. **Hostile in-process Python** is not contained. It can call the trusted issuer
   or read `data/`. A process boundary is required; not implemented here.
2. **Atomic cross-store snapshot** is not claimed. The manifest records
   `atomic=False` and the snapshot window.
3. **Real-data restore** was not run. Tests use synthetic temporary roots only.
4. **ruff/mypy** were not available in this environment; `compileall` and pytest
   were run. Exact tool availability is recorded in report 06.

## 5. Re-audit instructions

1. Read reports 01-06.
2. Run `python -m pytest -q tests/test_security_phase5a_r5.py`.
3. Run `python -m pytest -q tests/test_local_api.py tests/test_memory_api.py tests/test_character_knowledge.py tests/test_kb_manager.py`.
4. Run `python -m evaluation`.
5. Verify no commit/push/merge was performed; the working tree remains dirty by
   design for the independent auditor.
