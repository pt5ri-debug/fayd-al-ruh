# Phase 3-M.16F — D-07.02 Review of the Trusted Identity Mapping Contract

## Second-Pass Internal Review, Not an Independent Review

**Review verdict:** **`REVIEW INSUFFICIENT — INDEPENDENT EVIDENCE REQUIRED`**
**D-07 status:** **`DESIGN PROPOSED — ACCEPTANCE PENDING`**
**Review date:** 2026-12-18 (session clock); baseline merge dated 2026-12-24.
**Baseline:** `main` @ `d6f0e93af429bd54baafb5f7a2a57582afa15fb1`.
**Scope:** documentation review and decision-readiness assessment only.
**Not authorized:** implementation, runtime change, profile/owner assignment,
schema/database/migration/API change, resolver, graph ownership, Natasha change.

---

## 1. Executive verdict

The D-07.01 contract is a **useful and largely coherent design proposal**, and it
correctly identifies the central defect: the repository has no Application Profile
and no profile-to-owner mapping. Its strongest parts are the principal/profile/owner
separation, the private-owner preservation rules, the fail-closed matrix, and the
adversarial test catalogue.

It is **not ready for owner acceptance** for three reasons:

1. **Reviewer independence is absent.** This review was performed by the same
   OpenHands agent that authored D-07.01. It is a second-pass internal review, not
   an independent identity/authorization review. The M.16E requirement for
   independent review is therefore **not satisfied**.
2. **Material design questions remain open.** Profile identity, mapping authority,
   mapping-store persistence, cardinality, session snapshot semantics, audit
   failure behavior, and Windows identity evidence are not defined precisely
   enough to implement or accept.
3. **Several contract statements need correction before owner decision.** The
   "exactly one owner" rule is ambiguous between one active mapping, one immutable
   lifetime binding, and versioned reassignment. "Exceptional private-owner
   authority" is presented alongside DA-01's seven identities without clarifying
   whether it is an identity or a scoped authority. T-12/T-13 blur "path untouched"
   with "no commit after a path was opened". T-21 assumes an exception that does
   not exist.

The contract is **sound enough to continue as a design**, but it is **not accepted**
and not implementation-ready.

---

## 2. Reviewer identity and independence statement

| Item | Finding |
|---|---|
| Reviewer designation | OpenHands agent, same agent that authored D-07.01 |
| Independent of original author? | **No** |
| Separate reviewer or independent review agent available? | **No** |
| Review type | **Second-pass internal review** |
| Satisfies M.16E independent-review requirement? | **No** |
| External human approval claimed? | **No** |
| Fabricated reviewer identity? | **No** |

This document deliberately does **not** call itself an independent review in the
acceptance sense. The requested filename is retained for repository continuity, but
the reviewer-independence requirement remains open.

**Limitations:**

- No independent human or external security reviewer.
- No Windows 11 host, VM, service account, SID, ACL, named-pipe, or impersonation
  test environment.
- No production operational evidence.
- No profile, mapping, resolver, or schema exists to inspect.
- No private content was accessed or tested.
- No application tests were added or executed in this phase.

---

## 3. Scope and limitations

### 3.1 In scope

- Internal consistency of D-07.01.
- Compatibility with the actual memory/API/owner architecture.
- Consistency with M.16E, M.16D, DA-01/DA-02, DA-06, and the R6 authorization
  boundaries.
- Precision sufficient for a future implementation design.
- Identity-confusion, unauthorized-owner, stale-session, revocation-race, and
  private-owner safety.
- Adequacy of the Linux/Windows evidence plan.
- Review of all 14 findings and 22 test vectors.
- Review of all 15 unresolved decisions in D-07.01 §15.

### 3.2 Out of scope

- Broad security audit.
- Graph ownership implementation.
- New authentication mechanism selection.
- New database/schema design approval.
- Natasha implementation or private-content testing.
- Production readiness or security acceptance.

---

## 4. Documents and source evidence reviewed

### 4.1 Decision and contract documents

- `docs/architecture/PHASE_3M_16F_D07_IDENTITY_MAPPING_CONTRACT.md`
- `docs/architecture/PHASE_3M_16E_GRAPH_OWNERSHIP_APPROVALS.md`
- `docs/architecture/PHASE_3M_16D_GRAPH_OWNERSHIP_DECISIONS.md`
- `docs/architecture/PHASE_3M_16D_OWNER_DECISION_SUMMARY.md`
- `docs/architecture/R6_A0_17_AUTHORIZATION_BOUNDARIES.md`
- `docs/architecture/R6_A0_17_OWNER_APPROVAL_PACKAGE.md`

### 4.2 Source and test evidence spot-checked

- `api/authentication.py` — token issuance, actor binding, verification.
- `api/config.py` — fixed actor configuration.
- `api/server.py` — one session, bearer authentication, target owner handling.
- `api/lifecycle.py` — token provision/rotation and start behavior.
- `api/router.py` — protected routes.
- `core/memory_api.py` — `MemorySession`, `open_session`, self-only writes,
  policy-before-read.
- `core/learning_isolation.py` — owner matrix, private owner, decision policy.
- `core/trusted_identity.py` — private-owner capability.
- `core/trusted_identity_bootstrap.py` — approved bootstrap services.
- `core/storage_registry.py` — owner path resolution.
- `core/memory_management.py` — owner memory registry.
- `core/memory_db.py`, `core/long_term_memory.py` — owner marker and raw seam.
- `core/learning_audit.py` — audit event shape and redaction.
- `core/character_identity.py`, `core/character_config.py`,
  `core/mouth_profile.py` — profile-like objects that are not auth principals.
- `core/romance/model.py`, `core/romance/characters.py`, `gui/romance.py` —
  user persona is prompt-only.
- `ui/src/lib/backend/status.ts` — React/Tauri disconnected.
- `.github/workflows/ci.yml` — Linux test matrix and Windows portable smoke.
- `tests/test_local_api.py`, `tests/test_r6_a0_7_trusted_identity.py`,
  `tests/test_security_phase5a_r5.py`, `tests/test_owner_isolation_r1.py` —
  current owner/auth evidence.

---

## 5. Contract consistency assessment

### 5.1 Strengths

- Correctly separates Authentication Principal, Application Profile, Memory Owner,
  UI actor, service identities, and administrative authority conceptually.
- Correctly states that the current fixed actor is not a profile mapping.
- Preserves `learning_isolation`, `StorageRegistry`, `MemorySession`,
  `MemoryDatabase` owner markers, and `require_private_authority`.
- Forbids fallback to `fayd_al_ruh`, a default owner, caller-supplied owner, or a
  legacy ownerless store.
- Defines a fail-closed matrix and a substantial adversarial test catalogue.
- Preserves Natasha's application-level privacy and explicitly refuses to invent
  an exceptional authority.

### 5.2 Internal ambiguities

| ID | Ambiguity | Why it matters | Required correction |
|---|---|---|---|
| C-01 | "Exactly one Memory Owner" vs "one active mapping" vs "versioned reassignment" | The contract can be read as immutable lifetime binding or as replaceable active mapping | Define: one **active mapping** per profile; reassignment creates a new revision; old revision remains history; no in-place mutation |
| C-02 | "One active profile per owner" is a default, not a rule | Multiple profiles may share one owner if a later decision allows it; current contract does not define the uniqueness constraint | Owner decision required; if default is retained, specify a uniqueness constraint and audit rule |
| C-03 | `ProfileOwnerBinding.status` has `active/revoked/superseded`, but lifecycle says disablement makes the mapping "inactive/revoked" | `inactive` is not a defined status | Add `disabled`/`inactive` or define disablement as revocation with a distinct reason |
| C-04 | `ApplicationProfile.status` has `active/disabled/deleted`, but restoration is not defined | A restored profile may be a stale reference; deletion/restore semantics are missing | Define restore, tombstone, and stale-reference behavior |
| C-05 | `mapping_revision` is monotonic but no uniqueness or generation rule is defined | Concurrent updates can produce duplicate or skipped revisions | Define atomic revision generation and uniqueness constraints |
| C-06 | "Mapping cannot silently change during an active operation" but only a pre-commit recheck is proposed | Reads, long operations, background tasks, and caches can still use a stale snapshot | Define the operation snapshot boundary and its limitations |
| C-07 | Audit failure "must be visible" but not necessarily fail closed | A security decision could succeed without its audit trail | Decide whether audit failure blocks owner-sensitive operations; define the policy |
| C-08 | T-21 assumes an exceptional service identity may allow access | No such exception is approved; the test's expected result is conditional | Split into "no exception -> deny" and "approved exception -> scoped allow" only with evidence |

### 5.3 Precision assessment

The contract is **conceptually precise** about the five-stage flow and the
forbidden fallbacks. It is **not yet implementation-precise** about:

- profile ID creation and lifetime;
- mapping authority and approval;
- mapping store transaction/CAS semantics;
- session snapshot and background-task behavior;
- the one enforcement point for path resolution;
- audit failure and retention;
- Windows identity/ACL tests.

These are design gaps, not evidence that the proposal is wrong.

---

## 6. Authentication principal assessment

### 6.1 What exists

- `ApiToken` carries only `actor` and `token` (`api/authentication.py:63-71`).
- `TokenStore.verify` returns the configured actor after a constant-time compare
  (`api/authentication.py:231-245`).
- `ApiConfig.actor` is fixed and validated as an owner (`api/config.py:42-69`).
- The server creates one `MemorySession` for that actor (`api/server.py:170-195`).
- The handler requires the token actor to equal the one session actor
  (`api/server.py:412-420`).
- There is no issuer, audience, TTL, or profile claim.

### 6.2 Compatibility with the proposed principal

The current token boundary is **technically compatible with becoming a principal
source**, but only after a conceptual change:

- the token must identify a stable principal/profile binding, not an owner;
- the API configuration must not use the principal as the owner;
- the server must resolve the profile per request/session, not at startup;
- the session must bind the resolved identity and mapping revision.

The contract says this correctly in §5.4, but it does not define the token/principal
model. It leaves the choice among a per-profile token, an OS-service principal, a
Broker-issued principal, or a combination to §15.

### 6.3 Alternatives and consequences (not selected)

| Alternative | Advantage | Cost/risk |
|---|---|---|
| Per-profile bearer token | Minimal change to current token file model; each token binds one profile | Many token files; rotation/revocation per profile; shared-secret risk remains |
| OS-service principal | Uses Windows SID/token; stronger OS boundary | Windows-only; service configuration and impersonation evidence required |
| Broker-issued capability | Central authority; revocation and audience can be explicit | Broker unimplemented; new process boundary; B-02/B-20 |
| External identity provider | Standard issuer/audience/signature | Network/identity dependency; conflicts with local-first operation unless local IdP |
| Combined service + profile claim | One service token plus a trusted profile resolution | Profile claim must be server-derived; cannot be caller-supplied |

No alternative is approved by this review.

### 6.4 Principal finding

**The contract correctly identifies the need, but the current single-token,
single-actor arrangement cannot support multiple profiles.** A future design must
choose a principal source and prove that it cannot be substituted by a payload,
profile label, or local setting.

---

## 7. Profile identity assessment

### 7.1 Strengths

- `profile_id` is proposed as stable, immutable, opaque, and independent of display
  name.
- Display-name changes are explicitly separated from identity.
- Profile creation, disablement, deletion, and restart are named.
- A profile is not allowed to be inferred from a path, filename, metadata, or UI
  state.

### 7.2 Gaps

| Question | Assessment |
|---|---|
| Who creates a profile? | Not defined; owner decision required |
| What generates `profile_id`? | Not defined; must not be display name, email, or path |
| Can a profile be restored? | Not defined; `deleted` is terminal in the current shape |
| What happens to stale references after deletion? | Not defined |
| Can a profile be rebound to another owner? | Only through reassignment, but the authority and impact analysis are undefined |
| Is one owner shared by multiple profiles? | Default says no, but the rule is not binding |
| How is a profile distinguished from a user persona? | D-07.01 says a Romance persona is not auth; this is correct and should be explicit in the contract object |

**Finding:** profile identity is directionally correct but not sufficiently precise
for an implementation design.

---

## 8. Mapping authority and lifecycle assessment

### 8.1 What the contract defines

- A `ProfileOwnerBinding` with one profile, one owner, a monotonic revision, status,
  approver, and provenance.
- Initial binding requires explicit approval.
- Rename does not change the mapping.
- Disablement/revocation fails closed.
- Deletion is soft and retains data/audit.
- Reassignment is separate, privileged, impact-analysed, versioned, and audited.

### 8.2 What is missing

- **Mapping authority:** who may create, approve, modify, revoke, or reassign.
- **Approval separation:** whether the requester and approver must differ.
- **Persistence:** no store, transaction, uniqueness constraint, or recovery model.
- **Atomicity:** no compare-and-swap or serializable transaction rule.
- **Revision generation:** no rule for concurrent updates.
- **Corruption/unavailability:** no explicit behavior beyond "fail closed".
- **Backup/restore:** no mapping backup or restore authority.
- **Migration/adoption:** no concrete D-05/D-09 sequencing.
- **Approval evidence:** no approval reference or separation-of-duties rule.

### 8.3 Viable storage alternatives (not selected)

| Alternative | Advantages | Disadvantages |
|---|---|---|
| Versioned SQLite table in the existing data store | Transactional; backup/restore can reuse SQLite; CAS via `WHERE revision=?`; auditable | Needs schema/migration; D-09 sequencing; backup scope must be defined |
| Signed JSON configuration file | Simple; inspectable; easy export | Weak concurrent update semantics; harder atomic multi-record audit; signature/key management |
| Dedicated mapping store under `StorageRegistry` | Clean separation; can have its own backup and integrity check | New storage category; more operational surface; must not become a second owner policy |

The review does **not** select a store. The owner must decide under §15.

### 8.4 Mapping authority finding

**The contract defines the shape of a mapping but not who is allowed to make it.**
Without a named authority and separation of duties, "approved_by" is only a string.
This blocks owner acceptance.

---

## 9. Session consistency and concurrency assessment

### 9.1 Contract strengths

- Requires session binding to principal, profile, mapping revision, and
  resolution id.
- Requires resolve-once, capture revision, recheck before durable commit.
- Requires abort/rollback on revocation or change.
- Requires invalidation/re-resolution of old sessions.
- Requires token rotation not to preserve old authority.

### 9.2 Insufficient areas

| Area | Problem | Required precision |
|---|---|---|
| Reads | No stable snapshot rule for a multi-read operation | Define whether a read operation uses one `ResolvedIdentity` snapshot for its whole lifetime, and its maximum lifetime |
| Background tasks | A task can outlive its initiating session | Require the task to carry the initiating identity and revalidate before each owner-sensitive step, or be cancelled |
| Caches | A resolver/index cache can retain an old mapping | Key by principal/profile/revision; invalidate on mapping events; no negative cache without short TTL |
| Token rotation | Contract says it must not preserve old authority; no mechanism | Define rotation invalidation and active-request behavior |
| Mapping store transaction | Revision recheck is not atomic with a memory write in a different store | State the limitation; use CAS + idempotency/outbox or accept bounded staleness explicitly |
| Revocation race | A write may already have opened a store when revocation occurs | Require no commit and rollback; distinguish path-opened from path-untouched |
| Session renewal | No renewal semantics | Define re-resolution and denial after revocation |
| Concurrent mapping update | No optimistic concurrency rule | Define `WHERE revision=?` or equivalent and a conflict response |

### 9.3 Consistency boundary recommendation

The review recommends, as a design direction only:

- one immutable `ResolvedIdentity` snapshot per owner-sensitive operation;
- all reads/writes in that operation use the snapshot;
- writes perform a revision CAS immediately before commit;
- a failed CAS aborts the operation and writes no durable record;
- background tasks must revalidate before each owner-sensitive step;
- a mapping revision alone is **not** a distributed transaction and cannot make
  two stores atomic; the contract must state that limitation.

This recommendation does not approve implementation.

---

## 10. Fail-closed and path-boundary assessment

### 10.1 Contract strengths

The fail-closed matrix covers all required conditions and forbids every unsafe
fallback named in the task:

- `fayd_al_ruh`;
- default owner;
- caller-supplied owner;
- filename-derived owner;
- metadata-derived owner;
- legacy ownerless store;
- "continue without memory" after profile resolution failure.

### 10.2 Enforcement gaps

The contract says the resolver must reject before path resolution/opening, but it
does not define the single enforcement point. Current code still has:

- `MemorySession`/`open_session` accepting an actor string
  (`core/memory_api.py:1119-1147`);
- unbound `MemoryStoreRegistry` path resolution (`core/memory_api.py:269-294`);
- direct `StorageRegistry.memory_path`/`learning_dir` without an actor
  (`core/storage_registry.py:270-275`);
- `LongTermMemory`/`MemoryDatabase` low-level seams
  (`core/long_term_memory.py:235-265`; `core/memory_db.py:143-192`);
- `default_session` returning `None` and callers continuing without durable memory
  (`core/memory_api.py:1150-1176`; `gui/service.py:701-711`).

**Finding:** the fail-closed matrix is correct as policy, but the contract does not
yet prove that every application path is forced through it. The future design must
name one chokepoint and fence the low-level path resolvers.

### 10.3 Path-boundary finding

The contract's "before path resolution" requirement is not testable until it names
the exact function that must reject and proves no application route can call
`StorageRegistry`, `MemoryDatabase`, or an unbound registry directly.

---

## 11. Natasha privacy assessment

### 11.1 Verified strengths

- `PRIVATE_OWNERS = {"natasha"}` (`core/learning_isolation.py:86`).
- `decide` denies the main model and other characters
  (`core/learning_isolation.py:204-241`).
- `require_private_authority` requires a matching, unrevoked, unexpired capability
  (`core/trusted_identity.py:210-234`).
- The local API cannot issue a Natasha capability (`api/server.py:186-192`).
- Starting the local API as Natasha is refused
  (`tests/test_r6_a0_7_trusted_identity.py:187-194`).
- Private audit details are redacted for other readers
  (`core/learning_audit.py:207-251`).

### 11.2 Limitations

- Application-level Python composition, not an OS process boundary.
- Hostile in-process Python is outside the supported boundary.
- Windows ACL/service identity is unverified.
- No Companion Service, Broker, or `fayd-admin` implementation.
- No approved exceptional private-owner authority.
- The contract's "Exceptional private-owner authority" row is not one of DA-01's
  seven identities; it must be classified as an authority scope or require a DA
  amendment.

### 11.3 Assessment

The contract **preserves** Natasha's application-level protections and correctly
refuses to invent an exception. It does not provide OS-level proof, and it must
clarify the authority/identity distinction before acceptance.

---

## 12. Audit and observability assessment

### 12.1 Strengths

- Proposed events cover creation, approval, modification, revocation,
  reassignment, unknown/ambiguous/stale denial, session mismatch, private denial,
  and resolver failure.
- Requires actor, profile reference, owner reference, mapping revision, timestamp,
  correlation id, and reason.
- Forbids credentials, tokens, private content, and raw payloads.
- Preserves append-only and private-owner redaction.

### 12.2 Gaps

| Gap | Assessment |
|---|---|
| Security audit vs operational log | Not distinguished; mapping/identity denials are security events and need different retention/integrity from ordinary logs |
| Audit failure behavior | "Visible" is not enough; decide whether an owner-sensitive operation fails when the audit cannot be written |
| Approval reference | `approved_by` is present, but no approval-record id or separation-of-duties rule |
| Profile restore | No `profile.restored` event |
| Mapping approval denial | No `mapping.approval_denied` event |
| Mapping-store corruption | No `mapping.corrupt` event distinct from unavailable |
| Retention | No retention/immutability requirement for security events |
| Correlation | Required in text, but the current `AuditEvent` has no correlation field |

### 12.3 Audit finding

The event vocabulary is a good draft, but the contract is not auditable enough for
acceptance until the security-audit store, failure semantics, approval reference,
and retention are defined.

---

## 13. Windows/Linux evidence assessment

### 13.1 Current evidence

- CI tests run on Ubuntu 3.12 and 3.13 (`.github/workflows/ci.yml:11-15`).
- Windows CI builds a portable bundle and runs `paths`, `demo`, and `selfcheck`
  only (`:78-113`).
- Token ACL is unverified on Windows; `TokenStatus.secure` is `None`
  (`api/authentication.py:40-48`, `:175-180`, `:303-312`).
- B-02, B-03, and B-19 remain unimplemented/unverified
  (`docs/architecture/R6_A0_17_B01_B20_BLOCKER_REFERENCE.md:20-21`, `:37`).

### 13.2 Assessment

The contract correctly says Linux does not prove Windows. Its platform plan is not
yet adequate for acceptance because T-22 is a single generic classification row.
It needs a concrete Windows matrix covering:

- token file ACL and cross-user read denial;
- SID/token identity;
- service account/no-logon behavior;
- named-pipe DACL and remote reject;
- impersonation/client identity;
- restart and revocation;
- ACL failure reporting;
- evidence capture and review.

No Windows VM, ISO, or dependency installation is authorized in this phase.

---

## 14. D07-G01 through D07-G14 review matrix

| ID | Evidence supported? | Severity appropriate? | Blocks D-07? | Contract response | Classification | Review disposition |
|---|---|---|---|---|---|---|
| D07-G01 | Yes — no `ApplicationProfile`; only profile-like non-auth objects | Critical | Yes | Defines profile object but no model/creation | Design gap | **Correction required**: define profile identity model |
| D07-G02 | Yes — `ApiConfig.actor` is both principal and owner | Critical | Yes | Defines principal/profile/owner chain | Design gap | **Correction required**: bind token to profile principal, not owner |
| D07-G03 | Yes — `open_session` accepts actor string; public owners need no capability | Critical | Yes | Defines resolver and `ResolvedIdentity` | Design gap | **Correction required**: name the enforcement point and reject raw owner |
| D07-G04 | Yes — one `_session` shared by `ThreadingHTTPServer` | High | Yes | Defines per-session binding | Design gap | **Correction required**: per-request/per-profile session or explicit serialization |
| D07-G05 | Yes — no TTL/issuer/audience; token valid until rotation | High | Yes | Defines session fields, not token lifecycle | Design gap | **Correction required**: token/session TTL, renewal, revocation |
| D07-G06 | Yes — audit has no profile/revision/correlation | High | Yes | Defines proposed events | Design gap | **Correction required**: audit schema, security/ops split, failure behavior |
| D07-G07 | Yes — unbound path resolvers and raw seams | Medium | Conditional | Says resolver before path; no fence | Design gap | **Correction required**: one path chokepoint; fence low-level APIs |
| D07-G08 | Yes — `ApiConfig`/`TokenStore` accept Natasha; server refuses | Medium | No (defense-in-depth) | Not addressed | Documentation/policy gap | **Correction recommended**: reject private actor at config/provision |
| D07-G09 | Yes — Windows ACL/service evidence absent | High | Yes for Windows | Generic platform plan | Evidence gap | **Correction required**: concrete Windows test matrix |
| D07-G10 | Yes — Broker/Companion/`fayd-admin` unimplemented | High | Yes | Authority separation table | Design/evidence gap | **Correction required**: authority model; no eighth identity |
| D07-G11 | Yes — no profile-switch/rename/delete session semantics | High | Yes | Lifecycle table; no restore | Design gap | **Correction required**: restore/stale refs/session invalidation |
| D07-G12 | Yes — `default_session` returns `None` | Medium | Conditional | Forbids fallback; no wiring | Design gap | **Correction required**: fail closed; no default-owner continuation |
| D07-G13 | Yes — one shared secret; no per-profile revocation | High | Yes for security acceptance | Token/session fields only | Design/evidence gap | **Correction required**: secret storage, per-profile revocation, review |
| D07-G14 | Yes — no mapping; D-05 quarantine applies | Medium | Yes | References D-05; no plan | Policy/evidence gap | **Correction required**: migration/adoption plan |

### 14.1 Severity review

No finding is downgraded. D07-G08 is correctly non-blocking for D-07 but should be
fixed for defense-in-depth. D07-G07 is correctly conditional because the supported
threat model excludes hostile in-process Python, but it becomes blocking if a
future application path exposes a raw owner/path API.

### 14.2 Overlap review

- D07-G02 and D07-G03 are distinct: one is conceptual collapse; the other is the
  missing resolver.
- D07-G04 and D07-G05 are distinct: one is session topology; the other is lifecycle.
- D07-G06 and D07-G11 overlap on lifecycle audit, but G06 is audit infrastructure
  and G11 is profile/session behavior.
- D07-G09, G10, and G13 overlap on Windows/service/secret evidence but are not
  duplicates.

### 14.3 Remediation-direction assessment

| ID | Is the D-07.01 remediation technically sound? | What it still needs |
|---|---|---|
| G01 | Yes — define a profile record separate from display name | Creation authority, ID generation, restore/tombstone |
| G02 | Yes — stop using the service actor as owner | A concrete principal source and profile binding |
| G03 | Yes — introduce a trusted resolver | A named enforcement point and raw-owner rejection |
| G04 | Yes — redesign session topology | Per-request/per-profile binding and concurrency tests |
| G05 | Yes — add TTL/issuer/audience/revocation | A token/session protocol and rotation semantics |
| G06 | Yes — extend audit | Security-audit store, correlation, retention, failure policy |
| G07 | Yes — fence low-level path APIs | A single path chokepoint and negative tests |
| G08 | Yes — reject private actor earlier | Config/provision change under separate authorization |
| G09 | Yes — add Windows evidence | A concrete SID/ACL/service/pipe test matrix |
| G10 | Yes — separate privileged identities | DA amendment or scoped-authority classification |
| G11 | Yes — define lifecycle/session invalidation | Restore, stale references, revocation propagation |
| G12 | Yes — fail closed instead of `default_session` fallback | Wiring at every application entry point |
| G13 | Yes — reduce shared-secret authority | Secret storage, per-profile revocation, independent review |
| G14 | Yes — quarantine/adopt with provenance | D-05/D-09 migration and adoption plan |

---

## 15. Review of all 22 test vectors

**None of these tests was executed.** The table assesses whether each proposed test
is precise enough to execute in a future authorized phase.

| # | Preconditions precise? | Expected decision clear? | Audit defined? | Path proof adequate? | Concurrency testable? | Platform correct? | Review disposition |
|---|---|---|---|---|---|---|---|
| T-01 | Mostly | Yes | Partial | Own path may open | No | Yes | Add explicit audit event and mapping revision |
| T-02 | Yes | Yes | Yes | Yes | No | Yes | Accept as proposed |
| T-03 | Yes | Yes | Yes | Yes | No | Yes | Accept as proposed |
| T-04 | Yes | Yes | Yes | Yes | No | Yes | Add uniqueness-constraint setup |
| T-05 | Partial — "untrusted issuer" undefined | Yes | Yes | Yes | No | Yes | Define forged token/issuer fixture |
| T-06 | Partial — no session TTL exists | Yes | Yes | Yes | No | Yes | Test is blocked until TTL design exists |
| T-07 | Partial — no revocation list exists | Yes | Yes | Yes | No | Yes | Test is blocked until revocation design exists |
| T-08 | Partial — no profile switch exists | Yes | Yes | Yes | Yes | Yes | Define session lifecycle and switch action |
| T-09 | Partial — no concurrent profile model | Yes | Partial | Own path only | Yes | Yes | Add barrier/ordering and audit correlation |
| T-10 | Yes | Yes | Yes | Yes | No | Yes | Accept; assert target path untouched |
| T-11 | Yes | Yes | Yes | Yes | No | Yes | Accept |
| T-12 | Partial — "active operation" undefined | Yes | Yes | **Ambiguous** | Yes | Yes | Split pre-resolution denial vs post-resolution rollback; path may be open |
| T-13 | Partial — no mapping update protocol | Yes | Yes | **Ambiguous** | Yes | Yes | Define CAS/conflict and old/new session behavior |
| T-14 | Yes | Yes | Yes | Yes | No | Yes | Add mapping-store corruption separately |
| T-15 | Yes | Yes | Yes | Yes | No | Yes | Accept |
| T-16 | Yes | Yes | Yes | Own path | No | Yes | Add profile_id stability assertion |
| T-17 | Yes | Yes | Yes | Yes | No | Yes | Add restore/stale-reference follow-up |
| T-18 | Yes | Yes | Yes | Yes | No | Yes | Add approval separation test |
| T-19 | Yes | Yes | Yes | Yes | No | Yes | Accept |
| T-20 | Yes | Yes | Yes | Yes | No | Yes | Accept |
| T-21 | **No** — no exception exists | Conditional | Conditional | Conditional | No | Windows/Broker | Split into no-exception deny and approved-exception scoped allow |
| T-22 | Partial | Partial | No | No | No | Yes | Replace with concrete Linux/Windows matrix |

### 15.1 Test-vector findings

- T-12/T-13 must distinguish "no path was ever opened" from "a path was opened but
  no durable commit occurred". The current "path untouched" column is ambiguous.
- T-21 must not be a conditional allow when no exception is approved. It should be
  a **deny** test today, with a separate future test if an exception is approved.
- T-22 is not a test; it is a platform classification instruction. It needs a
  concrete Windows test matrix.
- T-06/T-07 are not executable until session TTL/revocation exists.
- T-08/T-09 are not executable until profile switching/concurrency semantics exist.

---

## 16. Missing high-value test cases

The following should be added before implementation acceptance:

1. Mapping-store corruption (valid SQLite but malformed mapping row).
2. Mapping-store partial write/atomic rename failure.
3. Two concurrent mapping updates at the same revision (CAS conflict).
4. Mapping creation for a disabled/deleted profile.
5. Profile restoration with a stale session.
6. Token rotation during an active request.
7. Background task outliving its initiating session.
8. Resolver cache poisoning/stale cache after revocation.
9. Audit write failure during an allow/deny decision.
10. Unauthorized mapping approver (separation of duties).
11. Profile ID collision/reuse attempt.
12. Mapping store read-only/unavailable at startup and at commit.
13. Two OS users/processes with the same profile ID.
14. Windows ACL negative test (another local principal cannot read token).
15. Named-pipe remote reject/DACL test, if the Broker path is implemented.
16. Owner reassignment impact/rollback test.
17. Profile rename collision/display-name duplicate test.
18. Mapping creation while a profile session is active.
19. Revocation while a background task is between steps.
20. Audit correlation across a mapping change and the denied request.

---

## 17. §15 unresolved-decision analysis

The review preserves the original numbering and adds review-local IDs.

| Review ID | Original §15 | Why unresolved | Type | Dependencies | Consequence | Recommendation | Owner approval? |
|---|---|---|---|---|---|---|---|
| U-01 | 1. What is an Application Profile? | No profile model exists | Policy/architecture | DA-01/DA-02; UI/Gateway design | Identity scope and privacy model cannot be fixed | Decide whether profile = OS user, workspace, local account, or named profile | Yes |
| U-02 | 2. Multiple active owners per profile? | Contract default is not a decision | Policy | U-01; mapping cardinality | Shared ownership complicates deletion/audit | Keep one active owner per profile; decide whether owner may have multiple profiles | Yes |
| U-03 | 3. Stable profile identifier | No generator/issuer | Architecture/implementation | U-01; profile store | Reuse/collision and stale references | Use opaque random ID; never display name/PII/path | Yes |
| U-04 | 4. Who may create/approve/modify/revoke/reassign? | No authority defined | Policy/governance | DA-01/DA-05/DA-10; `fayd-admin` | `approved_by` is only a string | Define roles, separation of duties, approval record | Yes |
| U-05 | 5. Is reassignment allowed? | Contract proposes separate operation, not decision | Policy | U-02/U-04; D-04/D-05 | Silent reassignment could misattribute data | Defer reassignment; if allowed, new revision + impact analysis + audit | Yes |
| U-06 | 6. Where does the mapping live? | No store selected | Architecture | D-09; StorageRegistry; backup | No atomicity/recovery model | Evaluate SQLite table vs signed file vs dedicated store; do not implement now | Yes |
| U-07 | 7. Trusted principal source | No issuer/audience/TTL | Architecture/security | U-01; B-01/B-03/B-12 | Cannot bind profile to principal | Choose per-profile token, OS service, Broker, or combination; document consequences | Yes |
| U-08 | 8. Token/session lifetime | No TTL/revocation | Policy/security | U-07; B-12 | Replay and stale-session risk | Define TTL, renewal, revocation, rotation behavior | Yes |
| U-09 | 9. Concurrent profiles/sessions | No serialization model | Architecture | U-04/U-08 | Profile switch and revocation races | Define per-operation snapshot, CAS, background-task revalidation | Yes |
| U-10 | 10. Profile deletion and retained data/backups | No deletion/restore policy | Policy | D-05/D-06; backup | Stale references and data-retention ambiguity | Soft-delete profile; retain owner data; define restore/tombstone | Yes |
| U-11 | 11. Migration from fixed actor | No migration plan | Policy/evidence | D-05/D-09; G14 | Automatic assignment could misattribute legacy data | No auto-assignment; quarantine; explicit adoption with provenance | Yes |
| U-12 | 12. Windows identity/ACL model | No Windows evidence | Evidence/architecture | B-02/B-03/B-19 | Linux-only claims are unsafe | Define SID/token/ACL/service test plan | Yes |
| U-13 | 13. `fayd-admin` authentication | B-11 OPEN | Policy/architecture | DA-05/DA-10 | Admin authority cannot be separated | Decide mechanism separately; no implementation here | Yes |
| U-14 | 14. Exceptional private-owner authority | None approved; not one of DA-01's seven | Policy/security | DA-01/DA-06; B-06 | Could become an eighth identity or a bypass | Classify as scoped authority or require DA amendment; default deny | Yes |
| U-15 | 15. Mapping audit correlation/retention | B-15 UNVERIFIED | Architecture/evidence | U-06/U-08; audit store | Cannot prove mapping decisions | Define security-audit store, correlation, retention, failure behavior | Yes |

**No unresolved decision is silently converted into an approval.**

---

## 18. Contradictions with M.16E or existing DA decisions

### 18.1 No contradiction with M.16E's D-07 gate

M.16E records D-07 as `APPROVED — HARD PREREQUISITE; MAPPING OPEN` and requires a
documented contract, trusted resolver, fail-closed behavior, audited changes,
test vectors, and independent review
(`docs/architecture/PHASE_3M_16E_GRAPH_OWNERSHIP_APPROVALS.md:228-257`). D-07.01
is consistent with that gate. It does **not** claim D-07 is accepted.

### 18.2 Contradiction X-01 — exceptional authority vs DA-01's seven identities

DA-01 approved exactly seven identities:

1. OS User Identity
2. Application Principal
3. UI Transport/Service Actor
4. Memory Owner
5. `fayd-admin`
6. Natasha Companion Service Identity
7. Broker Service Identity

D-07.01 §10 adds an eighth row, **"Exceptional private-owner authority"**, in an
"Identity and authority separation" table. That may be intended as an authority
scope, not an identity, but the table does not say so. This is a material
classification ambiguity.

**Minimum decision required:** either

- classify exceptional private-owner authority as a scoped grant attached to one of
  the seven approved identities, or
- record a separate DA amendment approving an eighth identity.

No implementation may assume an eighth identity.

### 18.3 Internal contradiction X-02 — cardinality

D-07.01 says:

- "exactly one Memory Owner" per authenticated profile;
- `profile_id -> exactly one active memory_owner`;
- `memory_owner` may be bound to more than one profile if a later decision allows;
- default "one active profile per owner".

These are compatible only if the contract explicitly distinguishes:

- one **active mapping** per profile;
- at most one **active profile** per owner by default;
- versioned reassignment, not mutation;
- historical mappings retained.

The contract does not state this precisely.

### 18.4 Minor inconsistency X-03 — status vocabulary

`ProfileOwnerBinding.status` is `active|revoked|superseded`; lifecycle says
disablement makes the mapping "inactive/revoked". `inactive` is undefined. Add a
status or define disablement as revocation with a reason.

---

## 19. Required contract corrections

The review requires the following before owner acceptance:

1. **Define profile identity:** stable ID generation, creation authority, status,
   deletion, restore, tombstone, stale-reference behavior.
2. **Define cardinality:** one active mapping per profile; at most one active
   profile per owner by default; reassignment creates a new revision; no in-place
   mutation.
3. **Define mapping authority:** who creates/approves/modifies/revokes/reassigns;
   separation of duties; approval record.
4. **Define mapping persistence:** store alternative, uniqueness constraints,
   atomic revision generation, CAS, corruption, recovery, backup, retention.
5. **Define the session snapshot:** one `ResolvedIdentity` per owner-sensitive
   operation; background-task revalidation; cache keying; token rotation; revocation
   race behavior.
6. **Name the single path-boundary chokepoint:** raw owner rejected; all
   `StorageRegistry`/`MemoryDatabase`/unbound registry access fenced; no
   `default_session` fallback after resolution failure.
7. **Define audit semantics:** security vs operational events; approval reference;
   correlation; retention; audit-write failure behavior.
8. **Correct T-12/T-13:** distinguish "path never opened" from "path opened but no
   commit"; require rollback evidence.
9. **Correct T-21:** expected deny today; conditional scoped allow only after an
   approved exception.
10. **Replace T-22 with a concrete Windows/Linux matrix** including SID, ACL,
    service, named-pipe, impersonation, and no-logon evidence.
11. **Add missing tests** from §16, especially mapping-store corruption, CAS
    conflict, background-task revocation, audit failure, and token rotation.
12. **Resolve the eighth-identity ambiguity** with DA-01 or an explicit DA
    amendment.
13. **Add profile restore/stale-reference semantics** and a `profile.restored`
    audit event.
14. **Add the D-05/D-09 migration/adoption plan** with no automatic owner
    assignment.

---

## 20. D-07 acceptance checklist

| Requirement | Review status | Basis |
|---|---|---|
| One authoritative trusted principal source | **PARTIAL** | `TokenStore` verifies one actor; no profile principal |
| Explicit profile identity contract | **ABSENT** | No `ApplicationProfile`; model not defined |
| Exactly-one-owner mapping semantics | **ABSENT** | No mapping; cardinality ambiguous |
| Trusted server-side resolution boundary | **PARTIAL** | Contract proposes it; no enforcement point |
| Defined mapping lifecycle and revocation | **PARTIAL** | Lifecycle table exists; authority/store/restore missing |
| Fail-closed before path resolution | **PARTIAL** | Matrix exists; low-level path seams remain |
| Session consistency and race handling | **PARTIAL** | Snapshot/CAS proposed; reads/background/cache undefined |
| Complete audit requirements | **PARTIAL** | Event draft exists; security audit/failure/retention missing |
| Natasha private-owner denial | **PARTIAL** | Application-level verified; OS boundary absent |
| Explicit privileged-identity separation | **DESIGN ONLY** | DA-01/DA-05/DA-10; no Broker/Companion/admin implementation |
| Adversarial test coverage | **PROPOSED ONLY** | 22 vectors; none executed; T-12/T-13/T-21/T-22 need correction |
| Platform-specific evidence plan | **INSUFFICIENT** | Linux CI only; Windows portable smoke only |
| Independent identity/authorization review | **NOT SATISFIED** | Same agent; second-pass internal review only |

### 20.1 Acceptance conclusion

**D-07 is not accepted.** The contract is a valid proposal, but the checklist has
too many partial/absent items and the independent-review requirement is unmet.

---

## 21. Final verdict and exact next step

### 21.1 Verdict

**`REVIEW INSUFFICIENT — INDEPENDENT EVIDENCE REQUIRED`**

Reasons:

1. Reviewer independence is absent.
2. Windows identity/ACL/service evidence is absent.
3. Profile identity, mapping authority, mapping persistence, session snapshot,
   audit failure, and migration decisions remain unresolved.
4. T-12/T-13/T-21/T-22 need correction before they can support acceptance.

### 21.2 Is owner decision now appropriate?

The owner may decide the **policy questions** in §15 (U-01 through U-15), but an
owner decision to **accept D-07** or authorize implementation is not appropriate
yet.

### 21.3 Exact next step

1. Correct the contract findings in §19.
2. Resolve the owner policy decisions in §15.
3. Obtain a genuinely independent identity/authorization reviewer.
4. Produce the Windows evidence plan and execute it in an authorized environment.
5. Re-review the corrected contract.
6. Only then consider `DESIGN READY FOR INDEPENDENT IDENTITY/AUTHORIZATION REVIEW`.

D-07 remains unaccepted. No profile-to-owner resolver or graph ownership implementation is authorized. The next step depends on the review verdict and the documented owner decisions.
