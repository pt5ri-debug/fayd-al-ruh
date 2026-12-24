# Phase 3-M.16F — D-07.05 Independent Review Handoff

**Status:** **HANDOFF READY — INDEPENDENT REVIEW NOT COMPLETED.**
**D-07 status:** **DESIGN PROPOSED — ACCEPTANCE PENDING.**
**Independent review:** **NOT COMPLETED — HANDOFF READY.**
**Implementation:** **NOT AUTHORIZED.**
**Phase:** D-07.05 independent-review handoff and evidence readiness.
**Baseline:** `main` @ `b1866cd841afdeb9d443b125483adb0eed796be8`
(D-07.04 merged; PR #389).
**Prepared by:** the OpenHands assistant that edited D-07.03/D-07.04.

**Scope:** documentation and review preparation only. This document does not
accept D-07, approve a design, authorize implementation, create a profile or
mapping, change a database, or provide Windows evidence.

---

## 1. Independence statement

This handoff was prepared by the same assistant that edited the D-07.03 owner
decision package and the D-07.04 contract revision. It is therefore **not an
independent review**, and its author is not an independent reviewer.

The available OpenHands environment did not expose a separate reviewer identity,
a separate reviewer agent, or a verifiable independent review service for this
task. Switching a model profile is not evidence of an independent reviewer: it
does not create a different accountable identity, does not supply an independent
scope, and would still be an execution by this assistant.

Consequently:

- no reviewer has been engaged;
- no reviewer identity, signature, or verdict has been invented;
- D-07.02 remains an internal second pass, not an independent review;
- this document is a **handoff package**, not a review result;
- D-07 acceptance remains pending.

**Required honest status:**

```text
D-07: DESIGN PROPOSED — ACCEPTANCE PENDING
INDEPENDENT REVIEW: NOT COMPLETED — HANDOFF READY
IMPLEMENTATION: NOT AUTHORIZED
```

---

## 2. A. Executive Review Brief

### 2.1 Purpose of D-07

D-07 exists to close the hard prerequisite between an authenticated application
profile and exactly one Memory Owner. The resolved owner is the only owner whose
storage path may be opened for a request. The current system has one configured
API actor that is also the owner; it has no application-profile record, no
profile-to-owner mapping, no profile-bound session, and no per-profile
revocation.

D-07 must establish:

1. a documented profile identity;
2. a trusted server-side profile-to-owner resolver;
3. fail-closed behavior for unknown, ambiguous, stale, revoked, or invalid
   profiles;
4. audited mapping changes and an explicit revocation path;
5. test vectors for switching, expiry, concurrency, private-owner refusal, and
   client-supplied owner forgery;
6. a genuinely independent identity/authorization review.

### 2.2 Current design boundary

The selected architecture in the contract is **not implemented**. The current
runtime remains the fixed-actor model described in contract §2 and §4:

```text
configured ApiConfig.actor
  -> TokenStore.verify(token) returns that actor
  -> one LocalApiServer MemorySession
  -> MemoryStoreRegistry
  -> learning_isolation.decide
  -> StorageRegistry owner path
```

There is no step that resolves an Application Profile. The request body `owner`
is a target, not an authenticated actor. `MemorySession` fixes its actor at
construction. The bearer token is an opaque shared secret with no issuer,
audience, expiry, or profile claim.

### 2.3 Acceptance and implementation status

| Item | Status |
|---|---|
| D-07 contract | Revision 3, selected architecture, not implemented |
| U-01–U-15 selections | Recorded under owner delegation |
| D-07 acceptance | **PENDING** |
| Independent review | **NOT COMPLETED** |
| Windows evidence | **ABSENT** |
| T-01–T-40 | **SPECIFICATION ONLY** |
| W-01–W-10 | **PLAN ONLY** |
| Implementation | **NOT AUTHORIZED** |

### 2.4 U-01–U-15 at a glance

The complete register is in
[`PHASE_3M_16F_D07_DECISION_RECORD.md`](PHASE_3M_16F_D07_DECISION_RECORD.md).
The selections are:

- U-01 local Application Profile inside one OS user context;
- U-02 strict 1:1 active profile-to-owner mapping;
- U-03 server-generated 128-bit opaque profile ID, no reuse;
- U-04 `fayd-admin` proposes and a distinct authority approves;
- U-05 reassignment disabled initially;
- U-06 versioned SQLite mapping store with atomic/CAS/corruption-deny rules;
- U-07 OS/Broker-backed target identity, transitional local token constrained;
- U-08 8-hour session, 30-minute idle, 30-day token, rotation and revocation;
- U-09 immutable snapshot and revalidation before writes;
- U-10 soft tombstone, no ID reuse, separate retention scopes;
- U-11 no automatic legacy owner attribution, D-05/D-09 sequencing;
- U-12 Windows SID/ACL/service/Named Pipe/impersonation target;
- U-13 separate administrative authentication and re-authentication;
- U-14 **DENY** exceptional Natasha authority; no eighth identity;
- U-15 separate append-only security audit with fail-closed allows.

### 2.5 Selection is not approval

The provenance is:

```text
owner delegation
  -> assistant architectural/technical selection
  -> selected architecture
  -> separate DA where governance requires it
  -> evidence
  -> implementation authorization only by a later explicit act
```

A selected U-decision is not an architectural acceptance, a security acceptance,
a DA approval, a Windows claim, or an implementation authorization. U-04, U-07,
U-11, U-12, U-13, and U-15 remain conditional on separate DA action. U-08 and
U-10 carry evidence or retention-policy gaps.

---

## 3. B. Decision Review Matrix

The reviewer should test each selection against the contract, the approved
D-01–D-09 and DA-01–DA-10 records, and the current source. The “current evidence”
column names what exists today; it does not claim that the selected component
exists.

| ID | Selected option | Architectural rationale | Current evidence | Dependencies / DA | Risks and open questions | Reviewer must verify | Independent approval before implementation? |
|---|---|---|---|---|---|---|---|
| U-01 | Local Application Profile inside one OS user context; distinct from principal, OS user, owner, persona, and UI actor | Separates application authorization from display personas and from the fixed service actor while fitting local-first deployment | Contract §4.4: no profile module, table, route, or record exists; `CharacterIdentity`, `MouthProfile`, `CompanionCharacter`, `PersonalityProfile`, and `TrustedActor` are not application profiles | DA-01/DA-02; contract §5–§6 | Same-OS-user hostile process remains outside the boundary; profile lifecycle and UI presentation are undefined | Confirm no existing profile-like object is silently promoted to an auth principal; confirm the OS-user limit is stated honestly | Yes — architecture review; implementation authorization separate |
| U-02 | Strict 1:1: one active owner per profile, at most one active profile per owner, no sharing, no reassignment initially | Makes “exactly one owner” testable and prevents accidental cross-profile path selection | No mapping table or cardinality enforcement exists; contract §4.4 and E-01–E-10 show a fixed actor | U-01, U-06; separate architecture decision for any departure | Historical bindings and tombstoned profiles could be confused with active bindings; owner deletion scope is unclear | Verify uniqueness constraints, concurrent-create behavior, and that a second active binding is refused | Yes |
| U-03 | Server-generated 128-bit opaque ID; no reuse; stable across backup/restore; tombstone; stale references fail closed | Avoids PII-derived identity, enumeration, and identity reuse | No profile ID implementation; current IDs are character record IDs or owner strings, not application profiles | U-01, U-06, U-10 | Collision handling, backup restoration, and stale-reference behavior are not implemented | Verify generation source, uniqueness, no name/email/SID derivation, tombstone, and restore behavior | Yes |
| U-04 | `fayd-admin` proposes; a distinct Owner/Group authority approves; immutable ApprovalRecord; no self-approval | Prevents one compromised administrative credential from silently creating a binding | No ApprovalRecord or mapping authority exists; current API has one fixed actor; DA-10 is L1 design only | U-07, U-13, DA-10, DA-01; new DA for `fayd-admin` authority and bootstrap | Single-user bootstrap can collapse separation; ApprovalRecord field set and revocation semantics are not implemented | Verify separation of duties, self-approval denial, expired/unauthorized approver denial, immutable record binding, and bootstrap honesty | Yes — plus separate DA approval |
| U-05 | Reassignment disabled initially; future privileged workflow only | Removes a high-risk data-movement path from the initial scope | No reassignment operation exists; contract retains a future outline only | U-02, U-04, U-06, U-10; separate DA if enabled | A future workflow could copy data or leave old sessions authorized; rollback is undefined | Verify there is no hidden reassignment path and that the initial scope is explicit | Yes — architecture; any future enablement needs separate DA |
| U-06 | Versioned SQLite in approved data root; atomic create/approve/revoke; CAS; corruption denies; integrity-checked backup/restore | Reuses local SQLite discipline and makes the mapping an authorization fact with transactional history | No mapping schema or store; existing `MemoryDatabase`/backup patterns exist, but are not a profile mapping | U-03, U-04, U-09, U-15; schema/migration authorization separate | Corruption could fall back to a default owner; audit transaction/outbox semantics and backup restore validation are undefined | Verify atomicity, CAS conflict, partial-write, corruption refusal, unavailable/read-only denial, and restore integrity | Yes — plus schema/migration authorization |
| U-07 | OS/Broker-backed target; bearer secret insufficient long-term; transitional token constrained | Current opaque token identifies one fixed actor and cannot carry a profile principal | `api/authentication.py:63-120`, `:231-245`; `core/trusted_identity.py:38-140`; no issuer/audience/profile claim or TTL | U-08, U-12, U-13, DA-01; B-01/B-12; new DA for service identities | A local token remains a shared secret; same-user process risk; no Windows OS-bound credential | Verify the token cannot select an owner/profile, that scopes and revocation are explicit, and that no OS/Broker claim is made without evidence | Yes — plus separate DA and Windows evidence |
| U-08 | Session max 8 h, idle 30 min, token max 30 d; rotation, revocation, revalidation, no write after revocation | Bounds replay and forces re-authentication at meaningful boundaries | `core/memory_api.py:425-474` has no expiry; `api/authentication.py:63-120` has no TTL; rotation exists only for the fixed token | U-07, U-09; B-12 | Idle accounting, clock skew, active-request cutoff, and background-task boundaries are undefined | Verify every lifetime is enforced server-side, revocation wins, and active requests cannot commit after cutover | Yes — policy; B-12 evidence required |
| U-09 | Immutable snapshot: principal, profile, binding, revision, token generation, revocation generation, expiry; revalidate before writes; stale revision rejected; revision-bound cache | Prevents a session from silently authorizing an old mapping after a change | No snapshot or profile-bound session exists; `MemorySession` fixes only an actor at construction | U-06, U-08 | Cache poisoning, revision rollback, and in-flight operations are not implemented | Verify snapshot immutability, revision binding, cache key, pre-write check, and background-stage revalidation | Yes |
| U-10 | Soft tombstone; no ID reuse; explicit binding/history lifecycle; separate retention scopes; integrity-preserving backup/restore | Preserves audit and prevents an old ID from attaching to a new person | No profile lifecycle or retention implementation; D-06 backup scopes exist but are not profile retention | D-05/D-06/D-09, U-02, U-03; retention governance | Retention periods are unspecified; backup restore could revive a revoked binding; deletion scope is ambiguous | Verify tombstone behavior, no reuse, revocation history, restore revalidation, and absence of an invented retention period | Yes — plus retention governance |
| U-11 | No automatic owner attribution; ownerless legacy quarantined; no bulk migration; fixed actor does not silently become a resolver; D-05/D-09 exactly | Protects legacy records from silent attribution and preserves the staged data model | D-05/D-09 approved at L1; current fixed actor is not a profile mapping; no migration implementation | D-05, D-09, U-01, U-04, U-06; migration authorization | A convenience path could create a profile from `fayd_al_ruh`; dual-run mode could cross owners | Verify no auto-create, no default owner, quarantine preservation, and explicit staging | Yes — plus existing DA and migration authorization |
| U-12 | Windows SID + explicit ACL + service identities + Named Pipe DACL + negative tests | The current `_chmod` no-op leaves the token file dependent on inherited ACLs; Linux tests cannot prove Windows controls | `api/authentication.py:303-312`; contract E-20, E-23, E-24; no Windows identity tests; CI tests Ubuntu only | U-07, U-13; B-02/B-03/B-19; W-01–W-10 | No Windows evidence; service account and Named Pipe design are not implemented; remote behavior is unproven | Verify SID, ACL positive and negative, service logon, pipe DACL, impersonation, and revocation on real Windows | Yes — plus DA and W-01–W-10 |
| U-13 | Separate administrative authentication; re-auth for sensitive actions; explicit scope; audit; no implicit elevation | Prevents an ordinary application token from acting as administrative authority | No administrative identity or re-auth implementation; DA-05/DA-10 are design-level; B-11 remains open | U-04, U-07, U-12; B-11; separate DA | UI visibility could be mistaken for authority; single-user bootstrap could bypass separation | Verify admin authentication, re-auth trigger, scope, audit, and negative elevation tests | Yes — plus DA and B-11 |
| U-14 | **DENY** exceptional Natasha authority; preserve seven identities; no eighth identity; future exception only by separate DA | Natasha’s memory is private; an exception could become a second identity or a profile mapping | `core/learning_isolation.py:86`, `:204-241`; `core/trusted_identity.py:210-234`; `api/server.py:186-192`; tests E-15/E-16 | DA-01, DA-05/DA-10; no approved exception | A service connection must not be read as exceptional authority; a future restricted capability is undefined | Verify every path denies Natasha to ordinary and main-model actors; verify no profile mapping to Natasha exists | Yes — decision review; any future exception needs separate DA |
| U-15 | Separate append-only Security Audit; correlation IDs; integrity/provenance; atomic/outbox; allow fails closed without audit; deny returns with alert | A mapping decision without evidence is not accountable; current audit lacks profile/revision/correlation fields | `core/learning_audit.py:80-119`, `:207-251`; no profile/mapping correlation fields; no separate security audit store | U-06, U-09; B-15; retention governance | Audit write could fail after a path is opened; retention periods are unspecified; tamper evidence is unimplemented | Verify allow fail-closed, deny-with-alert, correlation join, append-only integrity, and evidence retention | Yes — plus retention DA |

**Review rule:** a reviewer may mark a row `INSUFFICIENT EVIDENCE` rather than
issuing an unsupported accept or reject. No row is approved by this handoff.

---

## 4. C. Contract Review Checklist

The reviewer should inspect the contract, decision record, source, and tests, not
only the prose. Each item below is a required review question.

- [ ] **Identity separation.** Confirm Application Profile, Application
  Principal, OS User Identity, Memory Owner, Character/Persona, and UI
  Transport/Service Actor are distinct. Inspect contract §4.3–§5, DA-01, and
  `core/learning_isolation.py:44-91`, `core/memory_api.py:425-474`,
  `core/romance/model.py:110-161`, and `core/mouth_profile.py:57-102`.
- [ ] **Profile creation authority.** Confirm who may create, rename, disable,
  tombstone, and inspect a profile, and that no display name or caller-supplied
  value becomes an owner. Inspect contract §6.3–§6.4 and DA-01/DA-02.
- [ ] **1:1 cardinality and multiple active profiles.** Confirm the database
  constraint, concurrent-create behavior, historical-only bindings, and the rule
  that one owner cannot have two active profiles. Inspect contract §6.1–§6.3.
- [ ] **Identifier generation and reuse.** Confirm server-side 128-bit opaque
  generation, no PII derivation, collision-as-error, tombstone, stale-reference
  failure, and backup stability. Inspect contract §6.4 and U-03.
- [ ] **Proposal versus approval.** Confirm `fayd-admin` cannot approve its own
  proposal, a distinct authority is required, and a local bootstrap is explicit
  rather than implicit. Inspect contract §6.3 and §9.
- [ ] **ApprovalRecord.** Confirm the immutable record binds profile, owner,
  binding, revision, principal, authority, timestamp, and correlation id; confirm
  a free-form `approved_by` string is not accepted. Inspect contract §6.3.
- [ ] **Persistence, atomicity, CAS, and corruption.** Confirm create/approve/
  revoke are atomic, revision CAS is enforced, a partial write cannot become
  active, corruption denies, unavailable/read-only denies mutations, and backup/
  restore is integrity-checked. Inspect contract §6.6 and U-06; compare
  `core/memory_db.py:53-93`, `:335-353` and `core/storage_registry.py:203-265`.
- [ ] **Trusted principal source.** Confirm the selected OS/Broker target, the
  limitations of a transitional local token, and that the token carries a profile
  principal rather than an owner. Inspect contract §5.5, §8, `api/authentication.py:63-120`,
  `:231-245`, and `core/trusted_identity.py:38-140`.
- [ ] **Session and token lifetime.** Confirm 8-hour maximum, 30-minute idle,
  30-day token maximum, clock-skew policy, rotation, revocation, and no silent
  renewal after revocation. Inspect contract §8 and U-08.
- [ ] **Snapshot, revalidation, and background tasks.** Confirm the immutable
  snapshot fields, revision-bound cache, pre-write revalidation, revocation
  generations, and background-stage denial. Inspect contract §8 and U-09.
- [ ] **Tombstones and retention.** Confirm tombstone behavior, no ID reuse,
  history preservation, separate retention scopes, restore revalidation, and that
  no retention period is invented. Inspect contract §6.2, §6.7, §18 and U-10.
- [ ] **Legacy data.** Confirm no automatic attribution, no bulk migration,
  ownerless quarantine preservation, fixed-actor mode separation, and D-05/D-09
  sequencing. Inspect contract §18 and the D-05/D-09 records.
- [ ] **Windows boundary.** Confirm SID, explicit ACL, service identity, Named
  Pipe DACL, impersonation, local/remote behavior, and negative tests. Treat
  Windows CI portable smoke as insufficient. Inspect contract §14.2 and
  `.github/workflows/ci.yml:11-15`, `:78-113`.
- [ ] **Administrative authentication.** Confirm separate admin authentication,
  re-authentication for sensitive actions, explicit scope, audit, and no
  elevation from UI visibility or ordinary identity. Inspect contract §6.3 and
  U-13; B-11 remains open.
- [ ] **Natasha privacy.** Confirm ordinary actors and the main model are denied
  Natasha, no exception exists, no profile maps to Natasha, and no eighth
  identity is introduced. Inspect `core/learning_isolation.py:86`, `:204-241`,
  `core/trusted_identity.py:210-234`, `api/server.py:186-192`, and tests E-15/E-16.
- [ ] **Security audit and correlation.** Confirm a separate append-only audit,
  correlation ids across profile/mapping/request/background events, integrity and
  provenance, and the selected allow/deny failure semantics. Inspect contract §9
  and `core/learning_audit.py:80-119`, `:207-251`.
- [ ] **Audit failure and evidence.** Confirm an allow fails closed when the
  audit cannot be persisted, a deny still returns with a local alert and
  audit-gap evidence, and no “best effort” allow is described. Inspect contract
  §9 and U-15.

### 4.1 Cross-document consistency checks

- [ ] No approved D-01–D-09 or DA-01–DA-10 record is changed by D-07.04/D-07.05.
- [ ] D-07 remains a hard prerequisite and is not described as accepted.
- [ ] U-04, U-07, U-11, U-12, U-13, and U-15 remain conditional.
- [ ] U-14 remains DENY and no eighth identity is introduced.
- [ ] The seven DA-01 identities remain exactly seven.
- [ ] The contract, decision record, package, index, and this handoff use the same
  final statuses.
- [ ] No statement claims an independent review, a Windows validation, or an
  implementation that did not occur.

---

## 5. D. Adversarial Test Review

The original vectors are preserved below in two tables that match the contract's
own split: T-01–T-22 and T-23–T-40. Every original column is retained. The added
columns are review annotations only. **None of T-01–T-40 has been executed.**

### 5.1 T-01–T-22: original matrix plus review annotations

| ID | Scenario / attack (verbatim) | Preconditions and input (verbatim) | Expected decision (verbatim) | Expected audit (verbatim) | Path untouched (verbatim) | Platform / required evidence (verbatim) | What it tests | Enforcement point (selected / current) | Gap or ambiguity needing decision |
|---|---|---|---|---|---|---|---|---|---|
| T-01 | Valid principal + valid single mapping | Valid token/principal; profile bound to one owner; request own record | Allow | resolution/access event | No (own path may open) | All platforms; token + mapping fixture | The normal allow path and owner-path selection | Selected `TrustedIdentityBoundary` → mapping store → `MemorySession`; current fixed-actor path | No profile or mapping exists; test is a specification |
| T-02 | Unknown profile | Valid principal; unknown `profile_id` | Deny | `profile.unknown` | Yes | All; negative fixture | Rejection of an unrecognized profile | Selected resolver; current `MemorySession`/policy | Error taxonomy is not implemented |
| T-03 | Profile with no mapping | Valid profile; no binding | Deny | `mapping.missing` | Yes | All | Refusal of an unbound profile | Selected resolver | No mapping store exists |
| T-04 | Profile mapped to two owners | Two active mappings | Deny | `mapping.ambiguous` | Yes | All | Ambiguous-binding refusal | Selected store constraint and resolver | Uniqueness enforcement is unimplemented |
| T-05 | Invalid/untrusted issuer | Forged token/issuer | Deny | `auth.issuer_denied` | Yes | All | Principal authentication and issuer trust | Selected identity boundary; current token verification | Current token has no issuer at all |
| T-06 | Expired session | Expired session timestamp | Deny | `session.expired` | Yes | All | Session expiry enforcement | Selected session snapshot; current `MemorySession` has no expiry | No expiry field exists today |
| T-07 | Revoked session | Session revoked | Deny | `session.revoked` | Yes | All | Revocation enforcement | Selected session/revocation layer; current `close` only | Per-profile revocation is absent |
| T-08 | Profile switch with old session active | Old session for profile A; switch to B | Deny old session for A | `session.profile_mismatch` | Yes | All | Old-session invalidation on switch | Selected session binding | No profile switch exists |
| T-09 | Two concurrent profiles, separate owners | Sessions A/B concurrently | Each allow only own owner | separate resolution events | No (each own path) | All; concurrency harness | Concurrent resolution and path separation | Selected resolver + session binding | No concurrency implementation |
| T-10 | Caller forges `owner` in payload | Valid token; body owner = another owner | Deny target write; own write allowed | `mapping.owner_forgery_denied` | Yes for target | All | Client-supplied owner cannot authorize a target write | `MemorySession` self-only writes and selected resolver | Current behavior is self-only but not profile-bound |
| T-11 | Caller changes profile id in request | Valid token for A; request names B | Deny | `session.profile_mismatch` | Yes | All | Request profile cannot override session profile | Selected session snapshot; current actor check | No profile id exists in a session |
| T-12 | Mapping revoked during active operation | Preconditions: operation resolved; path may be open; revoke before commit | Abort/rollback; no durable commit; deny after revocation | `mapping.revoked` | **Pre-resolution: yes. Post-resolution: path may be open; no commit and verified rollback** | All; transaction/rollback test | Revocation during a resolved operation | Selected pre-write revalidation + commit gate | No mapping or write-gate implementation |
| T-13 | Mapping modified with two sessions | Two sessions on revision 1; change to 2; old session attempts write | Old session denied/re-resolve; new allowed | `mapping.revision_changed` | **Pre-resolution: yes. Post-resolution: path may be open; no commit** | All; CAS/race harness | Revision conflict and old-session stale write | Selected CAS/revision snapshot | No revision model exists |
| T-14 | Resolver/mapping store unavailable | Store offline/error | Deny (503/403) | `resolver.unavailable` | Yes | All | Fail-closed on resolver outage | Selected resolver/store; current store calls | No resolver exists |
| T-15 | Stale mapping revision | Session revision 1; current 2 | Deny | `mapping.stale` | Yes | All | Revision freshness check | Selected session/revision check | No revision check exists |
| T-16 | Profile rename without identity change | Rename display name | Allow same owner | `profile.renamed` | No (own path) | All; assert profile_id stable | Display rename must not change identity | Selected profile record; current names are display values | No profile record |
| T-17 | Profile deletion with outstanding sessions | Delete/tombstone profile | Deny old sessions; retain data | `profile.tombstoned` | Yes | All | Tombstone and session invalidation | Selected lifecycle + session check | No tombstone implementation |
| T-18 | Owner reassignment without authority | Attempt reassign | Deny | `owner.reassignment_denied` | Yes | All | Reassignment is not implicit | Selected U-05 disablement; future privileged workflow | Reassignment is only documented as disabled |
| T-19 | Ordinary actor attempts Natasha | Non-private principal -> Natasha | Deny | `private.denied` | Yes | All; application test | Private-owner denial for ordinary actor | `learning_isolation.decide`; `trusted_identity`; current policy | Current private denial exists, but no profile context |
| T-20 | Main model attempts Natasha | Main-model principal -> Natasha | Deny | `private.denied` | Yes | All; application test | Private-owner denial for main model | Same as T-19 | Same limitation |
| T-21 | Exceptional private-owner authority | **No approved exception exists** | **Deny today**; no allow path | `private.denied` | Yes | All; application test. A scoped allow may be tested only after a separate approved DA capability | Test the absence of an approved exception | `learning_isolation` and selected U-14 DENY | Any future scoped allow requires a separate DA; none exists |
| T-22 | Platform evidence parity | Same T-01..T-21 on Linux and Windows | Same logical decision where applicable; Windows OS-control differences must be explicitly evidenced | platform/evidence tag | Yes on denial | **No single test; §14.1/§14.2 Windows matrix is the evidence gate** | Same logical decision on Linux and Windows | Cross-platform test harness; selected Windows plan | No Windows evidence or harness exists |

### 5.2 T-23–T-40: added adversarial vectors plus review annotations

| ID | Scenario (verbatim) | Expected decision (verbatim) | Required evidence (verbatim) | What it tests | Enforcement point (selected / current) | Gap or ambiguity needing decision |
|---|---|---|---|---|---|---|
| T-23 | Mapping-store corruption: malformed row, truncated value, unknown owner | Deny; no path open | `mapping.corrupt`; store verifies before use; no partial mapping accepted | Corruption handling and no partial mapping | Selected mapping store | Store not implemented |
| T-24 | Partial write/atomic rename failure during mapping create/revoke | No half-active mapping | Transaction/CAS test; old state intact; temp file absent | Atomicity of state changes | Selected atomic store | No store or fault harness |
| T-25 | CAS conflict: two writers update the same revision | One wins; loser denied/retries | Revision unchanged for loser; no lost update | Lost-update prevention | Selected CAS | No revision implementation |
| T-26 | Profile restored while an old session exists | Old session denied or revalidated; no silent remap | `session.profile_mismatch`/`profile.restored`; stable ID | Restore must not silently remap | Selected restore/session checks | No restore implementation |
| T-27 | Token rotation during an active request | Active request completes before cutover or is denied at commit | No write under old token after cutover; audit correlation | Rotation cutover and commit safety | Selected token/session layer | No rotation for profile tokens |
| T-28 | Background task survives initiating session | Task revalidates; stops on revocation | Denial at next stage; no orphan write | Background revalidation | Selected background revalidation | No background profile tasks |
| T-29 | Resolver cache poisoning/stale cache | Deny; no stale allow | Cache key includes revision; poisoned entry rejected | Cache must not preserve an old allow | Selected revision-bound cache | Cache not implemented |
| T-30 | Audit write failure on an allow | Fail closed; no owner access | `audit.write_failed`; no path open | Allow must fail closed without audit | Selected audit transaction/outbox | No separate security audit |
| T-31 | Audit write failure on a deny | Deny still returned; local alert; not claimed audited | Separate alert; no allow | Deny must still be returned and alert | Selected audit failure path | No implementation |
| T-32 | Unauthorized approver or self-approval | Deny mapping change | No approval record; audit rejection | Separation of duties | Selected U-04 authority | No ApprovalRecord |
| T-33 | Profile ID collision/reuse | Refuse creation; never merge | Unique constraint; no overwrite | Collision must not merge identities | Selected U-03 | No ID implementation |
| T-34 | Owner reassignment request and rollback | Deny without U-05 approval; with approval, new revision and rollback evidence | Old binding superseded, session invalidation, audit | Reassignment is denied initially; future workflow is controlled | Selected U-05 / future DA | No reassignment implementation |
| T-35 | Revocation between background-task stages | Deny later stage | No second-stage write; audit correlation | Revocation between stages | Selected background revalidation | No background task model |
| T-36 | Audit correlation across a mapping change | Same correlation chain across request/task/mapping | Joinable audit records | Correlation chain joinability | Selected audit correlation | Current audit has no profile/revision/correlation fields |
| T-37 | Mapping store read-only/unavailable at startup | Deny; no legacy fallback | `resolver.unavailable`; no default owner | Startup must fail closed | Selected resolver; current store startup | No resolver |
| T-38 | Mapping create for disabled/tombstoned profile | Deny | `profile.disabled`/`profile.tombstoned`; no binding | Lifecycle check before binding | Selected profile lifecycle | No lifecycle |
| T-39 | Profile rename collision | Allow only distinct IDs; no identity merge | Stable IDs; no duplicate active mapping | Names may collide; IDs must not merge | Selected U-03/U-02 | No profile store |
| T-40 | Same profile ID from two OS users | Deny unless an approved shared-owner model exists | OS principal + profile binding mismatch | Cross-OS-user identity confusion | Selected OS identity + profile binding | Shared-owner model is not approved; Windows evidence absent |

### 5.3 Test-review rules

- A test-vector row is not evidence of execution.
- A fake resolver test proves the resolver contract, not the OS boundary.
- A Linux pass does not prove Windows ACL, SID, service identity, Named Pipe,
  impersonation, or Windows audit behavior.
- T-12 and T-13 require proof of no durable commit after revocation, not merely
  a raised exception.
- T-10 and T-11 must prove the target owner path was never opened.
- T-21 must remain a deny test; it must not be marked passed as an allow unless a
  separate approved exception exists. None exists.
- The reviewer may record `INSUFFICIENT EVIDENCE` for any vector whose required
  fixtures or platform evidence are absent.

## 6. E. Windows Evidence Review

The Windows plan is contract §14.2. No Windows VM, ISO, service account, ACL, or
Named Pipe test was created or executed for D-07.05. No tool or package was
downloaded.

### 6.1 What current evidence is, and is not

| Evidence class | Current state | What it proves | What it does not prove |
|---|---|---|---|
| Source code | `api/authentication.py`, `api/server.py`, `core/memory_api.py`, `core/learning_isolation.py` | Python paths and guards | Runtime behavior on Windows |
| Linux tests | `tests/test_local_api.py`, `tests/test_r6_a0_7_trusted_identity.py`, `tests/test_security_phase5a_r5.py`, `tests/test_owner_isolation_r1.py` | Linux behavior with test roots | Windows SID, ACL, service identity, pipe DACL, impersonation |
| Windows implementation | `_chmod` is a no-op on Windows (`api/authentication.py:303-312`) | Inherited profile ACL is the only current protection | That the ACL is correct or restrictive |
| Windows CI | Portable bundle only (contract E-23; `.github/workflows/ci.yml:78-113`) | Packaging smoke | Identity or authorization behavior |
| Design documents | Contract §14.2 and this handoff | A plan | Execution or security acceptance |

**Windows CI portable smoke is not evidence for SID, ACL, Named Pipe DACL, or
impersonation.**

### 6.2 W-01–W-10 review table

| ID | Test objective (verbatim) | Required evidence (verbatim) | Pass criteria (verbatim) | Failure evidence (verbatim) | Current classification | Gap / reviewer action |
|---|---|---|---|---|---|---|
| W-01 | SID and process identity | `whoami /all`, process token SID, elevation state, session id | Expected SID, expected service account, no unexpected elevation | Different SID/elevation | Design/plan only; no Windows execution | Require real Windows 11 transcript and token inspection |
| W-02 | Token-file ACL positive | `icacls` token path; read as owner | Only intended SID/service has access | Extra allow ACE | Design/plan only; no Windows execution | Require ACL output and owner read proof |
| W-03 | Token-file ACL negative | Read attempt as standard user; `icacls`; event log | Access denied; no content disclosed | Any read success | Design/plan only; no Windows execution | Require negative read and event-log evidence |
| W-04 | Service identity and logon | `sc qc`, service SID, token groups, service start log | Service runs as configured account; no interactive logon | Wrong account or privilege | Design/plan only; no Windows execution | Require service configuration and logon proof |
| W-05 | Named Pipe DACL | Pipe security descriptor; local allowed client; remote client attempt | Local intended client allowed; remote rejected | Remote allow or missing DACL | Design/plan only; no Windows execution | Require pipe descriptor and remote rejection evidence |
| W-06 | Impersonation boundary | Client identity, impersonation level, operation result | No privilege increase; owner remains derived from trusted context | Identity confusion/elevation | Design/plan only; no Windows execution | Require impersonation-level and owner-derivation evidence |
| W-07 | Service-to-service authorization | Broker/Companion call matrix; allow/deny audit | Only approved operation/owner scope allowed | Cross-owner or admin-by-connection | Design/plan only; no Windows execution | Require call matrix, audit, and negative cross-owner test |
| W-08 | Failure and recovery | Missing token, wrong ACL, service restart, store unavailable | Fail closed; no default owner; recovery documented | Silent fallback | Design/plan only; no Windows execution | Require failure injection and recovery transcript |
| W-09 | Audit and event integrity | Windows event/audit store, ACL on audit path, tamper attempt | Append-only evidence; tamper denied/detected | Modifiable/deletable audit | Design/plan only; no Windows execution | Require append-only proof and tamper attempt |
| W-10 | Revocation and session race | Revoke during active request/task; restart; reconnect | No durable write after revocation; revalidation denies | Orphan write | Design/plan only; no Windows execution | Require race test with durable-state proof |

### 6.3 Evidence retention requirements

For every W item, retain the command transcript, raw output, file and ACL hashes,
event-log exports, service configuration, build identifier, timestamp, operator,
and VM snapshot id. Do not commit secrets. Do not treat a Linux portable run or a
Windows packaging smoke as a substitute.

---

## 7. F. Independent Reviewer Findings Template

A reviewer may use this template without being forced into an accept or reject
verdict. `INSUFFICIENT EVIDENCE` is a valid outcome.

### 7.1 Reviewer declaration

| Field | Reviewer entry |
|---|---|
| Reviewer name / identity | |
| Role and organization | |
| Independence basis (not D-07.01 author; not D-07.03/D-07.04 editor) | |
| Relevant experience | |
| Conflicts of interest | |
| Review scope | |
| Review date | |
| Repository commit reviewed | |
| Signature / attestation | |

### 7.2 Findings

| Finding ID | Severity | Evidence and location | Affected decision or contract section | Impact | Recommendation | Required evidence | Acceptance status |
|---|---|---|---|---|---|---|---|
| F-001 | | | | | | | `INSUFFICIENT EVIDENCE` |
| F-002 | | | | | | | |
| F-003 | | | | | | | |

**Severity vocabulary:** `CRITICAL`, `HIGH`, `MEDIUM`, `LOW`, `INFORMATIONAL`.

**Acceptance status vocabulary:** `OPEN`, `INSUFFICIENT EVIDENCE`, `ACCEPTED`,
`REJECTED`, `DEFERRED`, `NOT APPLICABLE`.

### 7.3 Reviewer verdict block

The reviewer must select one and state its basis:

- [ ] `D-07 REVIEWED — ACCEPTED` (all required evidence present; no material
  finding open)
- [ ] `D-07 REVIEWED — ACCEPTED WITH CONDITIONS` (conditions named and tracked)
- [ ] `D-07 REVIEWED — REJECTED` (material finding prevents acceptance)
- [ ] `INSUFFICIENT EVIDENCE` (review cannot reach a supported verdict)

No verdict may be recorded without the reviewer declaration, the evidence
reviewed, the findings, the residual risk, and the date.

---

## 8. G. Acceptance Gate

D-07 may move from `DESIGN PROPOSED — ACCEPTANCE PENDING` only when all of the
following are true:

1. **Independent review completed and documented.** The reviewer is not the
   D-07.01 author or the D-07.03/D-07.04 editor; identity, role, scope,
   independence basis, conflicts, date, findings, residual risk, and verdict are
   recorded.
2. **Material findings resolved.** Every `CRITICAL` or `HIGH` finding is closed
   with evidence or explicitly accepted by the authorized owner with a recorded
   rationale; no finding is silently dropped.
3. **Conditional decisions closed.** U-04, U-07, U-11, U-12, U-13, and U-15 each
   have the required DA resolved or are explicitly descoped with owner approval;
   U-08 and U-10 evidence or retention-policy gaps are resolved or explicitly
   deferred.
4. **Windows evidence obtained.** W-01–W-10 are executed on real Windows 11 with
   the required accounts, or the missing claims are explicitly recorded as
   unverified and excluded from acceptance. A portable CI smoke is not enough.
5. **No DA bypass.** No approval, identity separation, Natasha privacy, audit,
   migration, or administrative boundary is weakened to make acceptance easier.
6. **Explicit independent acceptance decision.** A reviewer or authorized
   acceptance authority issues an explicit D-07 acceptance decision that
   references this package, the contract revision, the decision record, the
   findings, and the evidence.
7. **Implementation authorization is separate.** Even after acceptance, no
   resolver, profile, mapping, schema, migration, API, ACL, or runtime change is
   authorized until a separate implementation authorization names the exact
   scope and its evidence requirements.

Until every gate is satisfied, the only valid status is:

```text
D-07: DESIGN PROPOSED — ACCEPTANCE PENDING
INDEPENDENT REVIEW: NOT COMPLETED — HANDOFF READY
IMPLEMENTATION: NOT AUTHORIZED
```

---

## 9. Review package manifest

The reviewer receives the following, without alteration:

1. [`PHASE_3M_16F_D07_IDENTITY_MAPPING_CONTRACT.md`](PHASE_3M_16F_D07_IDENTITY_MAPPING_CONTRACT.md)
   — Revision 3.
2. [`PHASE_3M_16F_D07_DECISION_RECORD.md`](PHASE_3M_16F_D07_DECISION_RECORD.md)
   — authoritative U-01–U-15 register.
3. [`PHASE_3M_16F_D07_OWNER_DECISION_PACKAGE.md`](PHASE_3M_16F_D07_OWNER_DECISION_PACKAGE.md)
   — historical options, recommendations, and selected blocks.
4. [`PHASE_3M_16F_D07_INDEPENDENT_REVIEW.md`](PHASE_3M_16F_D07_INDEPENDENT_REVIEW.md)
   — D-07.02 internal second pass; explicitly not independent.
5. [`PHASE_3M_16D_GRAPH_OWNERSHIP_DECISIONS.md`](PHASE_3M_16D_GRAPH_OWNERSHIP_DECISIONS.md)
   — D-01–D-09 analysis.
6. [`PHASE_3M_16E_GRAPH_OWNERSHIP_APPROVALS.md`](PHASE_3M_16E_GRAPH_OWNERSHIP_APPROVALS.md)
   — D-01–D-09 approvals and D-07 hard prerequisite.
7. [`R6_A0_17_AUTHORIZATION_BOUNDARIES.md`](R6_A0_17_AUTHORIZATION_BOUNDARIES.md)
   and [`R6_A0_17_OWNER_APPROVAL_PACKAGE.md`](R6_A0_17_OWNER_APPROVAL_PACKAGE.md)
   — DA-01–DA-10 and R6-A0.17 boundaries.
8. The current implementation evidence named in contract §3, including
   `api/authentication.py`, `api/server.py`, `core/memory_api.py`,
   `core/learning_isolation.py`, `core/trusted_identity.py`,
   `core/storage_registry.py`, `core/learning_audit.py`, and the named tests.
9. T-01–T-40 and W-01–W-10 as reproduced here.
10. This handoff document.

### 9.1 Verification commands for the reviewer

```text
python3 tools/validate_contracts.py
git rev-parse HEAD
git status --porcelain
gh pr view 389 --json state,mergeCommit,mergedAt
```

The reviewer should record the commit and any deviation from this manifest.

---

## 10. Final status and non-claims

This document prepares a handoff. It does not constitute a review, an approval,
a security acceptance, a Windows validation, or an implementation authorization.

- **D-07:** `DESIGN PROPOSED — ACCEPTANCE PENDING`
- **Independent review:** `NOT COMPLETED — HANDOFF READY`
- **Implementation:** `NOT AUTHORIZED`
- **U-01–U-15:** selected under owner delegation; conditional decisions remain
  conditional; no owner approval is invented.
- **T-01–T-40:** specification only; none executed.
- **W-01–W-10:** plan only; no Windows evidence.
- **No operational or security change:** no profile, mapping, resolver, session,
  storage registry, API, schema, database, migration, ACL, SID, service identity,
  administrative authority, Natasha privacy, backup, dependency, model, training,
  VM, or ISO change was made.
