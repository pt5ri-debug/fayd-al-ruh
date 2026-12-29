# Phase 3-M.16F — D-07 Owner Edition Governance Approval

**Owner approval record for the six Owner Edition proposals and the two clarifications**

| Field | Value |
| --- | --- |
| Status | **`APPROVED — OWNER EDITION GOVERNANCE (DESIGN ONLY)`** |
| D-07 status | **`DESIGN PROPOSED — ACCEPTANCE PENDING`** — **not** accepted by this record |
| Approved on | 2026-12-29 |
| Authority | the project owner's explicit approval (quoted in §1) |
| Baseline | `main` @ `c848f80`; PR #407 (`d07-owner-edition-governance`) |
| Approved artefacts | `D-07_OWNER_EDITION_ADAPTATION_REVIEW.md` Appendix A (A.1–A.7); `D-07_OWNER_EDITION_INDEPENDENT_REVIEW_PACKAGE.md` |
| Implementation | **NOT AUTHORIZED** — no resolver, mapping, schema, migration, permission, service, token, or Natasha change |

> This record converts the *proposals* into *approved Owner Edition governance*. It does
> **not** accept D-07, does not perform the independent technical review, does not supply
> Windows security evidence, and does not authorize any implementation.

---

## 1. Authority and provenance

The project owner explicitly approved the six Owner Edition governance proposals and both
clarifications recorded in PR #407, naming each one:

| Item | Owner's approval wording |
| --- | --- |
| A.1 / U-02 | ProfileOwnerScope |
| A.2 / U-04 | Single-owner bootstrap exception with documented residual risk |
| A.3 / U-07 | Windows OS identity as the architectural trust basis |
| A.4 / U-08 | Session lifetime policy scoped to Local API |
| A.5 / U-12 | Retain SID/ACL; defer Named Pipe to Broker phase |
| A.6 / U-13 | Remove the administrative-principal concept from Owner Edition only |
| A.7 | Correct the UI baseline description to reflect limited read-only connectivity |

**Provenance chain:**

```text
owner delegation (D-07.04)
  -> assistant architectural selection (U-01..U-15)
  -> Owner Edition adaptation review (proposals A.1..A.7)
  -> explicit owner approval of A.1..A.7        <-- THIS RECORD
  -> independent technical review               <-- PENDING
  -> Windows security evidence (W-01..W-10)     <-- PENDING
  -> D-07 acceptance                            <-- NOT REACHED
  -> implementation authorization               <-- NOT GRANTED
```

This is the "separate DA" that U-02, U-04, U-07, U-12, and U-13 required for the Owner
Edition: it records the owner's own decision, not an assistant's selection.

---

## 2. Four statuses that must never be conflated

The whole point of this record is to keep four independent gates apart:

| Gate | Question | Status today | Who can close it |
| --- | --- | --- | --- |
| **1. Owner Edition governance approval** | did the owner approve the adapted design? | **`APPROVED — OWNER EDITION GOVERNANCE (DESIGN ONLY)`** | closed by this record |
| **2. Independent technical review** | did someone who did not author it find it sound? | **`PERFORMED — INSUFFICIENT EVIDENCE`** (performed, **not passed**, not accepted) | closed by the owner-certified reviewer — see [`D07_OWNER_CERTIFICATION_OF_REVIEWER_APPOINTMENT.md`](D07_OWNER_CERTIFICATION_OF_REVIEWER_APPOINTMENT.md); a *pass* needs evidence, not an appointment |
| **3. Windows security evidence** | do SID/ACL/token controls actually hold on Windows? | **`ABSENT`** (W-01–W-10 not executed) | an operator on a Windows host |
| **4. Final D-07 acceptance** | is D-07 accepted? | **`DESIGN PROPOSED — ACCEPTANCE PENDING`** | gates 2 + 3 + the contract's §16.1 conditions |

**Approval of the adaptation is not acceptance of D-07.** A reader who treats gate 1 as
gate 4 makes exactly the error this record exists to prevent. Likewise, an implementation
started after gate 1 alone would be unauthorized: the Owner Edition approval is a *design*
approval and carries `DESIGN ONLY` for that reason.

---

## 3. The seven approved items

Original wording is preserved in `PHASE_3M_16F_D07_DECISION_RECORD.md` §2 (unmodified) and
in the contract Revision 3 (unmodified). What follows is the **approved Owner Edition
governance**, which replaces the *applicability* of the original option inside this edition.

### 3.1 U-02 — ProfileOwnerScope · `MODIFIES` · **APPROVED**

> One `ApplicationProfile` maps 1:1 to one active `ProfileOwnerScope`: a closed, versioned
> set of authorized Memory Owners, derived from `SHAREABLE_OWNERS + (MAIN_MODEL_OWNER,)`,
> permanently excluding `natasha`. The per-operation owner is established by trusted
> runtime/session context inside that scope; no payload, parameter, client state, or
> editable configuration may grant or expand it. Scope changes are new revisions with
> compare-and-swap and audit; reassignment stays disabled.

| Aspect | Record |
| --- | --- |
| Original U-02 (preserved) | strict 1:1 profile↔owner; no sharing; no reassignment |
| Residual risk | a scope implemented as an editable list would defeat the point — mitigated by derivation (S-2) and configuration-cannot-widen (S-6), and tested by T-10/T-11 equivalents |
| Evidence owed | derivation equality; out-of-scope denial with path untouched; CAS conflict (T-25); stale revision (T-15) |

### 3.2 U-04 — Single-owner bootstrap · `EDITION-SPECIFIC EXCEPTION` · **APPROVED**

> The profile and its scope are created once by an explicit bootstrap (installation/first
> run), recorded as an immutable `bootstrap.created` audit record carrying the consent
> statement, the derived scope, the build identifier, the operator, and a timestamp. The
> four-eyes workflow does not apply in this edition; `fayd-admin` is not created.

| Aspect | Record |
| --- | --- |
| Original U-04 (preserved) | `fayd-admin` proposes; a distinct Owner/Group approves; no self-approval; immutable ApprovalRecord |
| **Residual risk (retained, not reduced)** | a single owner **cannot** provide independent human approval; the bootstrap is **not** separation of duties; audit makes a change visible and attributable but **not** independently authorized; an owner determined to widen access acts as the same OS user (the boundary prevents a *silent* widening only) |
| Compensating safeguards | append-only `bootstrap.created` audit; OS protection of the scope record and data root; recorded consent with the authorized scope reproducible from audit; corrupt record denies; re-bootstrap is a new audited revision |
| Evidence owed | the audit record itself; post-bootstrap hand-edit cannot widen; recoverability; T-32 re-expressed as "a bootstrap cannot approve a later privileged change" |

### 3.3 U-07 — Windows OS identity as the architectural trust basis · `MODIFIES` · **APPROVED**

> The authenticated OS identity of the process (Windows SID / POSIX UID) is the trusted
> local identity basis. The Local API bearer token is a renewable, revocable **transport**
> credential bound to the one profile — never an independent identity and never an owner
> authority. The Broker remains a deferred long-term target.

| Aspect | Record |
| --- | --- |
| Original U-07 (preserved) | OS/Broker-backed target; bearer insufficient long-term; transitional token constrained |
| **Evidence condition** | the OS-identity basis is **approved as architecture, unverified as a control**: W-01–W-03 remain **required** and **not executed**. No Windows security verification may be claimed until they are. |
| Residual risk | same-OS-user processes can read the token (D07-G13); Windows ACL is unvalidated (`api/authentication.py:303-312` is a no-op); no DPAPI/keychain storage in this edition |
| Evidence owed | W-01, W-02, W-03; T-05, T-27, T-40 |

### 3.4 U-08 — Session lifetime scoped to Local API · `NARROWS` · **APPROVED**

> The 8-hour absolute and 30-minute idle limits apply to Local API sessions only. The local
> desktop session (GUI/CLI) carries no in-app timer because the OS session already bounds it.
> Rotation, revocation, revalidation before writes, and "no write after revocation" are
> retained everywhere.

| Aspect | Record |
| --- | --- |
| Original U-08 (preserved) | 8 h session / 30 min idle / 30 d token, rotation, revocation, revalidation |
| Residual risk | an unattended unlocked desktop keeps its authority for the life of the OS session — the OS lock-screen policy's responsibility, recorded rather than papered over |
| Evidence owed | API expiry (T-06); desktop revision revalidation before commit; T-07/T-12 |

### 3.5 U-12 — SID/ACL retained; Named Pipe deferred · `NARROWS` · **APPROVED**

> Windows SID and explicit ACLs for the token file and the approved data root are required,
> together with the impersonation-boundary and negative-test requirements. The Named Pipe
> DACL, service-identity rows, and service-to-service authorization are deferred to the
> Broker phase. W-05/W-07 are `MISSING — DEFERRED (Broker phase)`, never "not applicable"
> without a recorded decision.

| Aspect | Record |
| --- | --- |
| Original U-12 (preserved) | SID + ACL + service identities + Named Pipe DACL + negative tests |
| Deferral condition | time-boxed to "no local IPC service exists"; re-activated with the Broker |
| Residual risk | if a Broker ships before the deferral is lifted, an IPC endpoint would exist with no DACL requirement in force |
| Evidence owed | W-01–W-03, W-06 on Windows; a register entry for the deferral |

### 3.6 U-13 — Administrative principal removed from this edition · `EDITION-SPECIFIC EXCEPTION` · **APPROVED**

> This edition ships no `fayd-admin` authentication, no admin re-authentication, and no
> administrative UI. The surviving rule is **UI visibility is never authorization**, applied
> to every owner-sensitive operation. Privileged actions run as the owner principal, are
> audited, and require explicit confirmation. Nothing is claimed about future editions.

| Aspect | Record |
| --- | --- |
| Original U-13 (preserved) | separate admin authentication; re-auth for sensitive actions; explicit scope; audit; no implicit elevation |
| Residual risk | no re-authentication challenge protects a sensitive action inside an unlocked session (accepted for this edition as an OS-policy consequence) |
| Evidence owed | an audit record per privileged action; a visibility-is-not-authorization negative test; an explicit "no admin principal exists" statement in any acceptance record |

### 3.7 A.7 — Read-only UI baseline clarification · **APPROVED**

> The React/Tauri UI is connected to a limited set of fixed, read-only routes that do not
> establish owner authorization (`R7-A0.03`, `R7-A0.04`). Every owner-scoped operation
> remains blocked by D-07 and is reported `blocked_by: "D-07"`; none is simulated. Read-only
> connectivity is **not** completion of D-07. Configuration, Memory, and Exchanges remain
> unavailable until D-07 is accepted and implemented through separately authorized work.

**Note.** This corrects a stale observation in contract §2.1/E-21; the original text is
preserved there as history. The clarification changes no decision and grants nothing.

### 3.8 Decisions this approval does **not** touch

Recorded here so a reviewer sees the full U-01–U-15 disposition in one place. Every row
below keeps its D-07.04 status verbatim; this record neither amends nor reinterprets it.

| ID | Original selection (D-07.04, preserved) | Status after this record |
| --- | --- | --- |
| U-01 | Local Application Profile distinct from principal/owner/persona/transport | `OWNER-DIRECTED — SELECTED` (unchanged) |
| U-03 | 128-bit opaque id, no reuse, tombstone, stale references fail closed | `OWNER-DIRECTED — SELECTED` (unchanged) |
| U-05 | Reassignment disabled in initial scope | `OWNER-DIRECTED — SELECTED` (unchanged) |
| U-06 | Versioned store, atomic/CAS, corruption denies, integrity-checked backup | `OWNER-DIRECTED — SELECTED` (unchanged) |
| U-09 | Immutable `ResolvedIdentity` snapshot, revisions, revalidation before writes | `OWNER-DIRECTED — SELECTED` (unchanged) |
| U-10 | Soft tombstone, no id reuse, separate retention scopes | `OWNER-DIRECTED — SELECTED` (unchanged; retention periods still owed) |
| U-11 | No auto-attribution, ownerless quarantine, no bulk migration | `CONDITIONALLY SELECTED — EXISTING DA AND MIGRATION AUTHORIZATION REQUIRED` (unchanged) |
| U-14 | **DENY** exceptional Natasha authority; seven DA-01 identities; no eighth | `OWNER-DIRECTED — DENY SELECTED` (unchanged, non-negotiable) |
| U-15 | Separate append-only security audit; allow fails closed | `CONDITIONALLY SELECTED — DA RETENTION GOVERNANCE REQUIRED` (unchanged) |

So the complete disposition after this record is: **seven items approved for the Owner
Edition** (U-02, U-04, U-07, U-08, U-12, U-13 plus clarification A.7), **nine items
unchanged**, and **not one** of the fifteen decisions or the clarification losing its
historical wording.

---

## 4. Approved design constraints (binding on any future implementation)

The approved `ProfileOwnerScope` design retains all of the following. An implementation that
drops any of them is not the approved design, regardless of what it is called:

1. **Closed, versioned authorization scope** — an explicit member list under a monotonic revision.
2. **Derivation** from the authoritative `SHAREABLE_OWNERS + MAIN_MODEL_OWNER` definitions.
3. **Structural exclusion of Natasha** — absent from the derivation, rejected at validation.
4. **Versioning and CAS** — no in-place edit; a lost compare-and-swap is a denial.
5. **Runtime-trusted active session owner** — from session context, not from the request.
6. **No owner authorization from UI, payload, client state, or editable configuration** — those may
   only invalidate (deny), never widen.
7. **Fail closed** for missing, unknown, ambiguous, stale, revoked, malformed, or out-of-scope
   values, before any owner path is resolved.
8. **No implicit default-owner fallback** — `default_owner` is routing for the main window
   and is unreachable after a failed resolution.

Corresponding invariants: S-1…S-9 (`D-07_OWNER_EDITION_ADAPTATION_REVIEW.md` §3.5) and
N-1…N-11 (§5). Natasha's privacy remains an independent invariant, not a D-07 side effect.

---

## 5. What this approval does not do

| Not done | Why it matters |
| --- | --- |
| It does not accept D-07 | `DESIGN PROPOSED — ACCEPTANCE PENDING` stands; the contract's §16.1 conditions are unmet |
| It is not an independent review | the reviewer must not be the author; none has been engaged |
| It is not Windows evidence | W-01–W-10 remain unexecuted; no SID/ACL claim is made |
| It does not authorize implementation | `IMPLEMENTATION NOT AUTHORIZED` applies to every approved item |
| It does not create identities | DA-01's seven stand; no `fayd-admin`, Broker, or Companion service exists |
| It does not touch Natasha | no identity, storage, service, or permission change |
| It does not rewrite history | U-01–U-15, the contract, and the package are unedited; this record is additive |

---

## 6. Implementation prerequisites that remain

Even with the Owner Edition approval in force, no work may start until:

1. the **independent technical review** is performed **and accepted** — it has been performed (owner-certified reviewer) but its verdict is `INSUFFICIENT EVIDENCE`, so this condition is **not** met;
2. **W-01–W-03** (at minimum) are executed on a Windows host with evidence recorded — an
   initial read-only assessment exists
   (`docs/architecture/D07_WINDOWS_SECURITY_EVIDENCE_ASSESSMENT_W01_W10.md`,
   `COMPLETED WITH LIMITATIONS`) and it **does not close them**: the token *file* was not
   inspected and no deny test was run;
3. the **retention periods** for U-10/U-15 are decided;
4. **B-09** (app-profile mapping) is closed in the blocker register;
5. the implementation slice itself is **separately authorized** (the order proposed in the
   adaptation review §10: profile+scope record → boundary → fail-closed wiring → per-request
   resolution → audit events → the T-01–T-40 subset relevant to one profile).

RI-04 (graph write boundary) remains **open** and out of scope; it is not closed by any of
the above.

---

## 7. Non-implementation confirmation

This record changed documentation only. No resolver, `ApplicationProfile`,
`TrustedIdentityBoundary`, or `ResolvedIdentity` was implemented; no schema, database, or
migration was created; no permission or access-control behaviour changed; Configuration,
Memory, and Exchanges remain disabled; no Local API was started and no token was
provisioned; Natasha's identity, storage, and services are untouched;
`data/romance/romance.db` was not accessed for writing; no dependency or model was added.

---

## 8. Status

```
OWNER EDITION GOVERNANCE DECISIONS APPROVED — INDEPENDENT REVIEW PERFORMED (INSUFFICIENT EVIDENCE)
```

**D-07: `DESIGN PROPOSED — ACCEPTANCE PENDING`** (unchanged).

Next: the independent technical review of the package
(`D-07_OWNER_EDITION_INDEPENDENT_REVIEW_PACKAGE.md`), then W-01–W-03 evidence. No
implementation begins before both.
