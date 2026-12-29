# D-07 Owner Edition — Independent Review Package

**Prepared for a genuinely independent identity/authorization reviewer**
**Status:** `OWNER EDITION GOVERNANCE DECISIONS APPROVED — INDEPENDENT REVIEW PERFORMED (INSUFFICIENT EVIDENCE)`
**Owner approval:** the six proposals (A.1–A.6) and both clarifications (A.4, A.7) were
approved by the project owner on 2026-12-29 — see
[`docs/architecture/PHASE_3M_16F_D07_OWNER_EDITION_APPROVAL.md`](docs/architecture/PHASE_3M_16F_D07_OWNER_EDITION_APPROVAL.md).
Approval is **design-only** and is not D-07 acceptance.
**D-07 status:** `DESIGN PROPOSED — ACCEPTANCE PENDING` (unchanged)
**Date:** 2026-12-29

> **This package carries no reviewer name, signature, or approval** — none is fabricated.
> The package is a *request for review*, not a review. The reviewer's appointment is recorded
> separately by the project owner in
> [`docs/architecture/D07_OWNER_CERTIFICATION_OF_REVIEWER_APPOINTMENT.md`](docs/architecture/D07_OWNER_CERTIFICATION_OF_REVIEWER_APPOINTMENT.md);
> the review's verdict is `INSUFFICIENT EVIDENCE`.

---

## 0. Independence requirements (read first)

The reviewer appointment criteria, eligibility rules, 21 required answers, evidence
acceptance levels, and the six deliverables are recorded in
[`docs/architecture/D07_INDEPENDENT_SECURITY_REVIEW_APPOINTMENT_PACKAGE.md`](docs/architecture/D07_INDEPENDENT_SECURITY_REVIEW_APPOINTMENT_PACKAGE.md)
(`PREPARED — REVIEWER NOT YET APPOINTED`). This package and that one are handed to the
same reviewer; neither substitutes for the other.

The reviewer **must not** be:

- the author of D-07.01;
- the editor of the D-07.03/D-07.04 contract or decision record;
- the author of `D-07_OWNER_EDITION_ADAPTATION_REVIEW.md` (this package's companion);
- any AI agent that produced the architecture being reviewed.

If no independent human (or an independent reviewing body) is available, the review stays
`NOT PERFORMED`, exactly as the D-07.02 internal review recorded itself
(`REVIEW INSUFFICIENT — INDEPENDENT EVIDENCE REQUIRED`).

**Declared conflict of interest:** this package and its companion report were produced by
the same AI agent that performed every prior D-07 pass. **This is not an independent
review**, and nothing here may be cited as one.

---

## 1. Baseline and source references

| Item | Value |
| --- | --- |
| Repository | `pt5ri-debug/fayd-al-ruh` |
| Commit at preparation | `c848f80` (`main`) |
| Working tree | clean except the two deliverables (untracked at preparation) |
| Companion report | `D-07_OWNER_EDITION_ADAPTATION_REVIEW.md` — sha256 `7093ca07…fb561c` as delivered by the previous phase, **unchanged** when this phase began (verified by hash + mtime before editing) |
| Contract | `docs/architecture/PHASE_3M_16F_D07_IDENTITY_MAPPING_CONTRACT.md` (Revision 3) — **unmodified** |
| Decision register | `docs/architecture/PHASE_3M_16F_D07_DECISION_RECORD.md` (U-01–U-15) — **unmodified** |
| Historical package | `docs/architecture/PHASE_3M_16F_D07_OWNER_DECISION_PACKAGE.md` — **unmodified** |
| Internal review | `docs/architecture/PHASE_3M_16F_D07_INDEPENDENT_REVIEW.md` (second pass, **not** independent) — **unmodified** |
| Review handoff | `docs/architecture/PHASE_3M_16F_D07_INDEPENDENT_REVIEW_HANDOFF.md` — **unmodified** |
| Trusted authority | `docs/architecture/PHASE_5A_R5_01_TRUSTED_AUTHORITY.md` — **unmodified** |
| Actor binding | `docs/architecture/PHASE_5A_R5_02_LOCAL_API_ACTOR_BINDING.md` — **unmodified** |
| Blocker register | `docs/architecture/R6_A0_17_B01_B20_BLOCKER_REFERENCE.md` (B-09 mapping OPEN; B-11, B-12, B-15, B-19) — **unmodified** |
| Single-owner UI record | `docs/ui/OWNER_LOCAL_FIRST_UI.md` — **unmodified** |
| Read models | `docs/architecture/R7_A0_04_WORKSPACE_READ_MODELS.md` — **unmodified** |

**Verification method.** `git status --porcelain` showed no tracked modification; each
governance document was read at `c848f80`. Nothing in `docs/` was edited by this phase.

---

## 2. The six governance proposals (with traceability)

Full text in the companion report, Appendix A. Summary for the reviewer:

| # | Decision | Proposal (one line) | Classification | Status |
| --- | --- | --- | --- | --- |
| A.1 | **U-02** | `ProfileOwnerScope` (closed, versioned, derived) replaces profile→single-owner | `MODIFIES` | `APPROVED — OWNER EDITION GOVERNANCE (DESIGN ONLY)` |
| A.2 | **U-04** | single-owner bootstrap consent + audit instead of four-eyes | `EDITION-SPECIFIC EXCEPTION` | `APPROVED — OWNER EDITION GOVERNANCE (DESIGN ONLY)` |
| A.3 | **U-07** | OS identity is the trust basis; token is renewable/revocable transport | `MODIFIES` (+ Broker deferred) | `APPROVED — OWNER EDITION GOVERNANCE (DESIGN ONLY)` |
| A.4 | **U-08** | 8 h absolute / 30 min idle apply to Local API sessions only | `NARROWS` | `APPROVED — OWNER EDITION GOVERNANCE (DESIGN ONLY)` |
| A.5 | **U-12** | retain SID/ACL; defer Named Pipe to the Broker phase | `NARROWS` | `APPROVED — OWNER EDITION GOVERNANCE (DESIGN ONLY)` |
| A.6 | **U-13** | drop the administrative-principal concept from this edition | `EDITION-SPECIFIC EXCEPTION` | `APPROVED — OWNER EDITION GOVERNANCE (DESIGN ONLY)` |
| A.7 | §2.1 / E-21 | UI is connected to read-only, owner-free routes; owner-scoped work stays blocked | `EDITION-SPECIFIC CLARIFICATION` | `APPROVED — OWNER EDITION GOVERNANCE (DESIGN ONLY)` |

**Traceability chain (every proposal):**

```text
U-xx (original record, preserved verbatim)
  → Appendix A.x (proposal, classification, residual risk, required evidence)
  → contract section it touches
  → T-/W- evidence required
  → DA (owner decision) — MADE 2026-12-29 (Owner Edition governance approval)
  → independent technical review — PENDING
  → Windows evidence pilot (W-01..W-03) — PENDING
  → D-07 acceptance — NOT REACHED
  → implementation authorization — NOT GRANTED
```

**No approved item changes the original U-record.** The decision record, the contract, and
the historical package are unedited; the approval is a *separate, additive* record.

---

## 3. `ProfileOwnerScope` trust model (review target)

```text
Authenticated OS Identity → Trusted Application Profile → Authorized ProfileOwnerScope → Runtime Session Owner
```

| # | Requirement | How a reviewer verifies it |
| --- | --- | --- |
| S-1 | closed, versioned set — never open/pattern/"all" | the record type admits only an explicit member list; no wildcard in the schema |
| S-2 | derived from `SHAREABLE_OWNERS + (MAIN_MODEL_OWNER,)` | compare the derivation in code with `core/learning_isolation.py:81`, `:86`, `:89-90` |
| S-3 | `natasha` structurally excluded | the derivation cannot produce her; a stored scope naming her is rejected at load |
| S-4 | versioning + CAS on update | revision field, compare-and-swap, lost CAS = denial (T-25) |
| S-5 | active session owner from trusted runtime context | the resolver takes a *session intent*, never a request field |
| S-6 | no payload/params/client state/config may grant or expand authority | configuration can only invalidate (deny), never widen |
| S-7 | missing/unknown/ambiguous/stale/revoked/malformed/out-of-scope → fail closed before path | denial precedes `StorageRegistry`/`MemoryDatabase` opening |
| S-8 | no implicit default-owner fallback | `default_owner` is routing only; a failed resolution never reaches it |
| S-9 | selection must not become a UI owner-selection mechanism | no owner control, no owner list, no owner parameter on the wire |

**Terms the reviewer must keep apart** (no substitution allowed): OS User Identity ·
Application Principal · UI actor (`ui`) · Application Profile · ProfileOwnerScope ·
Runtime Session Owner · Memory Owner · Broker/Natasha Companion Service Identity.
`fayd-admin` is design-only in this edition (A.6).

**The reviewer should specifically attempt to falsify S-6/S-9**: if any path exists by which
an editable file, a request field, or a UI control can *add* an owner to the authorized set,
the model fails regardless of how the code is structured.

---

## 4. U-04 residual-risk statement (for acceptance)

- A single human owner **cannot** provide independent human approval and execution.
- Bootstrap approval is a **constrained single-owner exception**, *not* equivalent to
  two-person separation of duties.
- Compensating safeguards: append-only `bootstrap.created` audit; OS-level protection of the
  profile/scope record and data root; explicit recorded consent with the authorized scope
  reproducible from the audit; recoverability (re-derivable scope, corrupt → deny,
  re-bootstrap as a new audited revision).
- **Residual risk remains** and must be accepted through the governance process: an owner
  determined to widen their own access acts as the same OS user; the boundary ensures the
  attempt cannot *silently* succeed, but cannot supply a second opinion.
- **Audit logging alone does not eliminate the conflict of interest.** It makes a change
  visible and attributable; it does not make it independently authorized.

**A reviewer must reject** any acceptance text that describes the bootstrap as
"separation of duties", "four-eyes", or "independently approved".

---

## 5. Natasha privacy invariants (N-1 … N-11)

| # | Invariant |
| --- | --- |
| N-1 | `PRIVATE_OWNERS = {natasha}` unchanged (`core/learning_isolation.py:86`) |
| N-2 | her memory/exchanges never reach the owner workspace |
| N-3 | a stored scope naming `natasha` is invalid (`scope.invalid`) |
| N-4 | D-07 acceptance grants no access to her |
| N-5 | no generic owner mapping bypasses her capability boundary |
| N-6 | her identity, storage, access rules, and service boundary are unchanged |
| N-7 | `natasha` is never a valid member of `ProfileOwnerScope` |
| N-8 | any scope containing `natasha` is rejected **during validation** |
| N-9 | editing a local configuration file cannot bypass the restriction |
| N-10 | Owner Edition authorization never exposes her private memory or exchanges |
| N-11 | D-07 acceptance does not grant access to her private storage |

**Evidence that exists (application level, Linux):** `decide` denies the main model and
every other character; `require_private_authority` requires a matching unrevoked unexpired
capability; the Local API mints with `allowed_private_actors=()`; starting the API as
Natasha is refused; private audit details are redacted.

**Evidence that does not exist:** any OS-level boundary; any Windows Companion service; any
Broker. Hostile in-process Python is explicitly outside the supported model
(`PHASE_5A_R5_01` §1).

---

## 6. U-01 – U-15 disposition matrix

| ID | Original selection (preserved) | Owner Edition disposition | Proposal | Reviewer action |
| --- | --- | --- | --- | --- |
| U-01 | Profile distinct from principal/owner/persona/transport | KEEP | — | verify no term collapse (§3) |
| U-02 | strict 1:1 profile↔owner | **REVISE** | A.1 | decide whether scope satisfies U-02's intent |
| U-03 | 128-bit opaque id, no reuse, tombstone | KEEP | — | verify lifecycle |
| U-04 | fayd-admin proposes, distinct approver | **EXCEPTION** | A.2 | accept/reject §4 residual risk |
| U-05 | reassignment disabled initially | KEEP (simplified) | — | verify disabled path |
| U-06 | versioned store, CAS, corruption-deny, backup | KEEP guarantees / shape open | — | verify guarantees survive a single-row store |
| U-07 | OS/Broker-backed; bearer insufficient long-term | **REVISE interim** | A.3 | check OS-basis dependency on W-01/W-02 |
| U-08 | 8 h / 30 min / 30 d | **NARROW** to API | A.4 | confirm desktop revalidation remains |
| U-09 | immutable snapshot, revisions, revalidate | KEEP | — | verify commit-time check |
| U-10 | soft tombstone, retention scopes, backup | KEEP | — | retention periods still owed |
| U-11 | no auto-attribution, quarantine | KEEP | — | verify D-05/D-09 untouched |
| U-12 | SID+ACL+services+Named Pipe | **NARROW** (Pipe deferred) | A.5 | confirm deferral is time-boxed |
| U-13 | separate admin auth | **EXCEPTION** (dropped) | A.6 | confirm nothing privileged escapes audit |
| U-14 | **DENY** Natasha exception; no 8th identity | **KEEP — non-negotiable** | — | verify §5 |
| U-15 | separate append-only audit; allow fails closed | KEEP | — | retention governance owed |

---

## 7. RI-04 status (unchanged, unresolved)

**Finding.** The knowledge-learning path writes claims through
`KnowledgeIntegrator.integrate(...)` without an owner check on the graph, so a private
persona can write shared graph content (`core/knowledge_learning.py:143-170`, `:279-338`;
M.15A `docs/memory/PHASE_3M_15A_REFERENCE_VALIDATION.md:218-225`; reproduced at
`PHASE_3M_16D_GRAPH_OWNERSHIP_DECISIONS.md:190-192`).

| Question | Answer |
| --- | --- |
| Does D-07 (Owner Edition) close RI-04? | **No.** A profile boundary answers "which owner may act", not "which partition may this write reach". |
| Is it in scope for this review? | **No** — it is a D-01/D-03 graph write-boundary problem. |
| Status | **OPEN** (recorded, not resolved, not hidden) |

---

## 8. W-01 – W-10 evidence status

**A read-only Windows assessment has been performed** and is filed at
[`docs/architecture/D07_WINDOWS_SECURITY_EVIDENCE_ASSESSMENT_W01_W10.md`](docs/architecture/D07_WINDOWS_SECURITY_EVIDENCE_ASSESSMENT_W01_W10.md)
(`COMPLETED WITH LIMITATIONS`). It ran in a sandbox context, inspected the session token
rather than the token file, and performed no deny test — so W-01 is initial, W-02/W-03 stay
open, and one latent exposure is recorded (F-1: inherited sandbox read access on `data/…`,
which holds `data/local_api` and the characters' private stores). Linux/container results are
not Windows evidence (contract §14.1, T-22).

| ID | Objective | Status | Note |
| --- | --- | --- | --- |
| W-01 | SID + process identity, elevation | **PARTIALLY VERIFIED (Windows, initial)** | sandbox session only; not the app's own token — plan in §9 |
| W-02 | Token-file ACL positive | **MISSING** | the assessment inspected the session token, not the token **file** — plan in §9 |
| W-03 | Token-file ACL negative | **MISSING + F-1** | no deny test; inherited sandbox read access recorded — plan in §9 |
| W-04 | Service identity / logon | **MISSING** | no service exists (deferred with Broker) |
| W-05 | Named Pipe DACL | **MISSING — DEFERRED (Broker phase)** | not "not applicable"; see A.5 |
| W-06 | Impersonation boundary | **MISSING** | applicable once a service exists; file-ACL half applicable now |
| W-07 | Service-to-service authorization | **MISSING — DEFERRED (Broker phase)** | — |
| W-08 | Failure and recovery | **PARTIALLY VERIFIED (Linux only)** | no default-owner fallback asserted in code; no Windows run |
| W-09 | Audit + event integrity | **PARTIALLY VERIFIED (Linux only)** | append-only audit exists; no Windows ACL/tamper test |
| W-10 | Revocation + session race | **PARTIALLY VERIFIED (Linux only)** | token rotation tested; no Windows race test |

Legend: `VERIFIED` · `PARTIALLY VERIFIED (Linux only)` · `MISSING` · `MISSING — DEFERRED` ·
`NOT APPLICABLE — WITH JUSTIFICATION` (no row may use this last one without a recorded
decision).

---

## 9. Windows evidence plan — W-01, W-02, W-03 (first)

**Environment required.** Windows 11 (supported build), x64; one administrator account, one
**standard** local user, one dedicated service account (for later W-04); NTFS volume; no
network share; PowerShell 7 and `icacls`; a clean VM snapshot; recorded build identifier
(`OPENHANDS_BUILD_GIT_SHA` is irrelevant here — record the *application* build hash, not the
agent's).

**These are procedures, not results.** Any row marked "expected" is a *prediction* to be
confirmed or refuted on the host.

### W-01 — authenticated Windows identity

| Step | Command / procedure | Expected outcome | Failure condition |
| --- | --- | --- | --- |
| 1 | `whoami /user` | the SID of the intended account | different SID |
| 2 | `whoami /all` | groups as designed; **no** unexpected `S-1-5-32-544` (Administrators) **in the process token** when the app is meant to run unelevated | elevated token, or a service account in an interactive group |
| 3 | PowerShell: `[Security.Principal.WindowsIdentity]::GetCurrent() \| Select Name, User, IsSystem, ImpersonationLevel, IsAuthenticated` | `IsAuthenticated = True`, `IsSystem = False`, `ImpersonationLevel = None` for the process's own token | unauthenticated or impersonating token |
| 4 | `Get-Process -Id $PID \| Select Id, ProcessName, SessionId` and compare `SessionId` with the interactive session | same session id as the logged-on user | a service session (0) for a desktop run |
| 5 | Start the app, repeat steps 1–4 from a shell **inside** the app's launch context | identical SID/session | any drift between launch and running context |

**Evidence to retain:** full transcripts of each command, the VM snapshot id, the OS build,
the application build hash, the operator, and the timestamp.

**Why it matters:** A.3 makes the OS identity the trust basis. If W-01 does not establish
that the process token belongs to the intended account and is not elevated, the OS-identity
basis is unproven and the proposal must not be relied on.

### W-02 — Windows SID and ACL verification (positive)

| Step | Command / procedure | Expected outcome | Failure condition |
| --- | --- | --- | --- |
| 1 | Locate the token file the app uses (never print its contents) | path known | path unknown/unstable |
| 2 | `(Get-Acl <path>).Owner` | the intended account SID | another principal, or `BUILTIN\Administrators` as owner |
| 3 | `icacls <path>` | exactly the intended SID with `(R)` or `(F)`; `SYSTEM`/`Administrators` only if explicitly designed; **no** `Everyone`, `Users`, `Authenticated Users`, `INTERACTIVE` | any broad ACE |
| 4 | `icacls <path> /inheritance:r` verification (design check, not a change) | inheritance disabled or replaced by explicit ACEs | inherited broad ACE |
| 5 | Read the file **as the intended owner** (through the app, not by printing it) | success | failure for the intended owner (over-restriction is also a defect) |
| 6 | Same for the approved data root directory | owner-only access | broad access |

**Evidence to retain:** `icacls` output, `Get-Acl` output, a hash of the ACL listing, and a
statement that no token value was printed or captured.

**Note:** `api/authentication.py:303-312` deliberately does nothing on Windows ("the file
inherits the user's profile ACL"). W-02 is precisely the test that this inheritance is
restrictive enough — it is currently an *assumption*, not a verified control.

### W-03 — Windows ACL verification (negative)

| Step | Command / procedure | Expected outcome | Failure condition |
| --- | --- | --- | --- |
| 1 | Sign in as the **standard** local user in a second session | session established | — |
| 2 | `Get-Content <path> -TotalCount 1` (or `type`) | **Access denied**; no content | any byte disclosed |
| 3 | `icacls <path>` as the standard user | no allow ACE for that SID | an allow ACE present |
| 4 | Attempt the read through the app's own HTTP surface from that session (if the API is running) | `401`/`403`, generic message | any success or a message that reveals token shape |
| 5 | Optional: enable object-access auditing and check 4656/4663 | a denial event with the standard user's SID | no event (auditing not effective) |

**Failure semantics:** a single successful read invalidates the ACL claim for the whole
edition, regardless of how the other rows behave.

### Recording rules

- Evidence is retained with the review record and referenced from the D-07 acceptance
  record; it is **not committed** if it contains secrets or full paths that identify the
  machine beyond what is needed.
- Each row gets an explicit status: `PASS`, `FAIL`, or `NOT RUN`. "Partially" is not a status
  for a security control — a control either holds or it does not.
- W-04–W-07 are not executed until a service exists (A.5 deferral).

---

## 10. T-01 – T-40 status

**All forty are `NOT EXECUTED`.** They are specifications (`PHASE_3M_16F_D07_IDENTITY_MAPPING_CONTRACT.md`
§12, §12.2). The table records how each must be **re-expressed** for the single-owner scope
model before it can be executed.

| # | Scenario | Owner Edition re-expression | Status |
| --- | --- | --- | --- |
| T-01 | valid principal + one mapping | valid principal + owner ∈ scope | NOT EXECUTED |
| T-02 | unknown profile | unknown profile id | NOT EXECUTED |
| T-03 | profile with no mapping | profile with no active scope | NOT EXECUTED |
| T-04 | profile mapped to two owners | scope ambiguous (duplicate/conflicting member) | NOT EXECUTED |
| T-05 | invalid/untrusted issuer | applies as written | NOT EXECUTED |
| T-06 | expired session | **API sessions only** (A.4) | NOT EXECUTED |
| T-07 | revoked session | applies as written | NOT EXECUTED |
| T-08 | profile switch with old session | re-express: session re-bound to another owner (no second profile exists) | NOT EXECUTED |
| T-09 | two concurrent profiles, separate owners | re-express: two concurrent sessions, one profile, different owners in scope | NOT EXECUTED |
| T-10 | forged `owner` in payload | **central** — owner ∉ scope ⇒ deny, path untouched | NOT EXECUTED |
| T-11 | profile id changed in request | applies as written | NOT EXECUTED |
| T-12 | mapping revoked during operation | scope revoked mid-operation; no durable commit | NOT EXECUTED |
| T-13 | mapping modified with two sessions | scope revision changed; old session denied | NOT EXECUTED |
| T-14 | store unavailable | applies as written | NOT EXECUTED |
| T-15 | stale revision | applies as written | NOT EXECUTED |
| T-16 | rename without identity change | applies as written | NOT EXECUTED |
| T-17 | delete with outstanding sessions | applies as written | NOT EXECUTED |
| T-18 | reassignment without authority | applies (reassignment disabled) | NOT EXECUTED |
| T-19 | ordinary actor → Natasha | applies as written | NOT EXECUTED |
| T-20 | main model → Natasha | applies — critical in a single-owner install | NOT EXECUTED |
| T-21 | exceptional private authority | DENY today; no allow path exists | NOT EXECUTED |
| T-22 | platform parity | Windows gate (see §8) | NOT EXECUTED |
| T-23 | store corruption | applies as written | NOT EXECUTED |
| T-24 | partial write / atomic rename | applies as written | NOT EXECUTED |
| T-25 | CAS conflict | applies as written | NOT EXECUTED |
| T-26 | profile restored with old session | applies as written | NOT EXECUTED |
| T-27 | token rotation during a request | applies as written | NOT EXECUTED |
| T-28 | background task survives its session | applies as written | NOT EXECUTED |
| T-29 | resolver cache poisoning | applies as written | NOT EXECUTED |
| T-30 | audit failure on allow | applies — fail closed | NOT EXECUTED |
| T-31 | audit failure on deny | applies as written | NOT EXECUTED |
| T-32 | self-approval / unauthorized approver | re-express: a bootstrap cannot approve a later privileged change | NOT EXECUTED |
| T-33 | profile id collision | applies as written | NOT EXECUTED |
| T-34 | reassignment + rollback | N/A while reassignment is disabled (record the disabled path) | NOT EXECUTED |
| T-35 | revocation between background stages | applies as written | NOT EXECUTED |
| T-36 | audit correlation across a change | applies as written | NOT EXECUTED |
| T-37 | store read-only at startup | applies as written | NOT EXECUTED |
| T-38 | create for disabled/tombstoned profile | applies as written | NOT EXECUTED |
| T-39 | rename collision | applies as written | NOT EXECUTED |
| T-40 | same profile id from two OS users | **central** to A.3 — must deny without a shared-owner model | NOT EXECUTED |

---

## 11. Unresolved questions and acceptance blockers

### 11.1 Questions the owner has now answered (2026-12-29)

1. The scope (A.1) **is** the approved reading of U-02 for this edition — **APPROVED**.
2. The U-04 bootstrap (A.2) is approved **with** the residual risk recorded in §4 — **APPROVED**.
3. The OS identity is approved as the architectural trust basis (A.3) **while** W-01–W-03
   remain required evidence; the approval does not certify the control — **APPROVED**.
4. The API-only timers (A.4) are approved; no desktop idle timer is imposed — **APPROVED**.
5. The Named Pipe deferral (A.5) is approved, time-boxed to "no local IPC service exists" —
   **APPROVED**.
6. Dropping the admin principal (A.6) is approved, with privileged actions audited and
   confirmed — **APPROVED**.

**Remaining question for the reviewer (not for the owner):** whether the approved design,
as specified, can be implemented without weakening S-1…S-9 or N-1…N-11 — that is the
substance of the independent review.

### 11.2 Acceptance blockers

| Blocker | Type | Owner |
| --- | --- | --- |
| ~~A.1–A.6 owner decisions~~ | **closed** 2026-12-29 (approval record) | — |
| ~~A.4 / A.7 governance confirmation~~ | **closed** 2026-12-29 (approval record) | — |
| Windows W-01–W-03 evidence | evidence | operator on a Windows host |
| Independent identity/authorization review | evidence | an independent reviewer |
| B-09 (app-profile mapping) OPEN | blocker register | governance |
| U-10/U-15 retention periods | governance | project owner |
| RI-04 graph write boundary | separate design | out of scope here |

**D-07 cannot reach `ACCEPTED` while any of the above is open.** No partial credit is
claimed for documents.

---

## 12. Reviewer checklist

Mark each `PASS` / `FAIL` / `NOT ASSESSED`. A `FAIL` on any starred (`*`) item blocks
acceptance.

1. \* The six proposals are traceable to their U-IDs and none is marked accepted.
2. \* No historical record (D-0x, DA-0x, U-0x, contract text) was rewritten.
3. \* The scope is *derived* (S-2), not hand-maintained.
4. \* No path exists by which configuration, request, client state, or UI can *add* an owner
   (S-6/S-9). Attempt to falsify this.
5. \* `natasha` cannot enter the scope by any route, including a hand-edited file (N-7/N-8/N-9).
6. \* A failed resolution cannot reach `default_session`/`default_owner` (S-8).
7. \* Denials occur **before** any owner path is resolved or opened (S-7).
8. \* The U-04 acceptance text does not claim separation of duties or independent approval.
9. \* Unimplemented components are never described as existing functionality.
10. The eight identity terms are used consistently and never substituted (§3).
11. The single-owner claim is not used as an authorization argument anywhere.
12. RI-04 is recorded as open and not conflated with D-07.
13. W-01–W-03 are marked MISSING (not "verified"), and no Linux run is presented as Windows
    evidence.
14. T-01–T-40 are marked NOT EXECUTED, with the re-expressions sane.
15. The read-only UI connectivity is not presented as D-07 progress (A.7).
16. No reviewer identity, signature, or approval appears anywhere it was not actually given.

---

## 13. Non-modification confirmation

| Constraint | Status |
| --- | --- |
| Resolver / `ApplicationProfile` / `TrustedIdentityBoundary` / `ResolvedIdentity` | **not implemented** |
| Owner-mapping schema or database | **not created or modified** |
| Migrations / data movement | **none** |
| Runtime permissions / access-control behaviour | **unchanged** |
| Configuration / Memory / Exchanges | **not enabled** |
| Local API / token provisioning | **not started** |
| Natasha identity / storage / services | **untouched** |
| `data/romance/romance.db` | **not accessed for writing** |
| Dependencies / model downloads | **none** |
| Paid AI / provider changes | **none** |
| Application behaviour / UI code | **unchanged** |
| Governance records (`docs/`) | **unmodified** |

The only changes in this phase are the two documents
(`D-07_OWNER_EDITION_ADAPTATION_REVIEW.md` updated, this package created), committed
together on a feature branch.

---

## 14. Package status

```
OWNER EDITION GOVERNANCE DECISIONS APPROVED — INDEPENDENT REVIEW PERFORMED (INSUFFICIENT EVIDENCE)
```

**D-07 remains: `DESIGN PROPOSED — ACCEPTANCE PENDING`.**

Reviewed by the owner-certified independent reviewer: verdict **`INSUFFICIENT EVIDENCE`**
([`docs/architecture/D07_OWNER_CERTIFICATION_OF_REVIEWER_APPOINTMENT.md`](docs/architecture/D07_OWNER_CERTIFICATION_OF_REVIEWER_APPOINTMENT.md)).
Not accepted. Not implemented. Findings F-1…F-8 remain open.
