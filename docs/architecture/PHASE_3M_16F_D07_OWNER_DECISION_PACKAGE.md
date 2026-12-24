# Phase 3-M.16F — D-07 Owner Decision Package

## U-01–U-15: Application Profile, Mapping, Authority, and Evidence

**Status:** **OWNER-DIRECTED SELECTIONS RECORDED — CONDITIONAL ITEMS REMAIN — IMPLEMENTATION NOT AUTHORIZED.**
**D-07 status:** **DESIGN PROPOSED — ACCEPTANCE PENDING.**
**Phase:** D-07.04 owner-directed decision record.
**Baseline:** `main` @ `d0d3f7e2fcaddafe8823846a290448b9185c8164` (D-07.03 merged).
**Decision record:**
[`PHASE_3M_16F_D07_DECISION_RECORD.md`](PHASE_3M_16F_D07_DECISION_RECORD.md).
**Contract under decision:**
[`PHASE_3M_16F_D07_IDENTITY_MAPPING_CONTRACT.md`](PHASE_3M_16F_D07_IDENTITY_MAPPING_CONTRACT.md).
**Historical review:**
[`PHASE_3M_16F_D07_INDEPENDENT_REVIEW.md`](PHASE_3M_16F_D07_INDEPENDENT_REVIEW.md)
— an internal second-pass review, **not** an independent review.
**Scope:** documentation and architecture definition only.
**Not authorized:** runtime code, tests, profiles, mappings, resolver, GraphSession,
GraphScope, GraphView, graph API, authentication/token, ACL/SID/service/Named
Pipe, schema, database, migration, production data, Natasha private data, or
`data/romance/romance.db` changes.

---

## 1. Purpose and use

This package preserves the D-07.03 recommendations and records the D-07.04
owner-directed architectural selection. Every decision keeps its original
U-01–U-15 identifier and scope.

### 1.1 Decision authority and provenance

The project owner delegated architectural and technical option selection to the
assistant for this project. The selections below are therefore recorded as:

```text
owner delegation
  -> assistant architectural and technical selection
  -> selected architecture
  -> separate DA where an approved governance boundary requires it
  -> implementation authorization only by a later explicit act
```

This is **not** a claim that the owner personally reviewed every technical
detail. It is also **not** implementation authorization, security acceptance, or
D-07 acceptance.

### 1.2 Status model

| Status | Meaning |
|---|---|
| `OWNER-DIRECTED — SELECTED` | Architecture selected under the owner's delegation |
| `CONDITIONALLY SELECTED — DA APPROVAL REQUIRED` | Direction selected; effectiveness requires a separate DA decision |
| `CONDITIONALLY SELECTED — EXISTING DA AND MIGRATION AUTHORIZATION REQUIRED` | Direction selected; D-05/D-09 and migration authorization still required |
| `CONDITIONALLY SELECTED — DA APPROVAL AND WINDOWS EVIDENCE REQUIRED` | Direction selected; DA and Windows evidence required |
| `CONDITIONALLY SELECTED — DA RETENTION GOVERNANCE REQUIRED` | Direction selected; retention governance required |
| `OWNER-DIRECTED — DENY SELECTED` | Explicit deny selected; any future exception needs a separate DA |
| `IMPLEMENTATION NOT AUTHORIZED` | No implementation permission is implied |
| `EVIDENCE PENDING` | Required evidence has not yet been produced |

### 1.3 Rules

1. Selections are recorded in
   [`PHASE_3M_16F_D07_DECISION_RECORD.md`](PHASE_3M_16F_D07_DECISION_RECORD.md)
   with provenance, dependencies, evidence, and implementation status.
2. A selected architecture is not an effective authorization.
3. A decision that requires a change to D-01–D-09 or DA-01–DA-10 requires a
   separate DA proposal; the approved decision is not rewritten here.
4. Selection of one U-decision does not accept the whole contract.
5. D-07 remains unaccepted until the contract, independent review, and platform
   evidence are complete.
6. No implementation may begin from this package or the decision record.

---

## 2. Decision summary

| ID | Decision | Selected option | Status | Separate DA / dependency |
|---|---|---|---|---|
| U-01 | Application Profile definition | Local Application Profile in the OS user context, separate from principal/owner/persona/transport | `OWNER-DIRECTED — SELECTED` | None for this model |
| U-02 | Cardinality | Strict 1:1; no owner sharing; no reassignment in initial scope | `OWNER-DIRECTED — SELECTED` | Separate architecture decision for any departure |
| U-03 | Stable profile ID | Server-generated 128-bit opaque random; no reuse; tombstone | `OWNER-DIRECTED — SELECTED` | None |
| U-04 | Mapping authority | `fayd-admin` proposes; distinct Owner/Group approves; immutable ApprovalRecord; no self-approval | `CONDITIONALLY SELECTED — DA APPROVAL REQUIRED` | DA for `fayd-admin` authority/authentication; bootstrap exception |
| U-05 | Owner reassignment | Disabled initially; future privileged workflow with new revision/rollback | `OWNER-DIRECTED — SELECTED` | Separate DA if enabled |
| U-06 | Mapping persistence | Versioned SQLite in approved data root; atomic/CAS/corruption-deny/backup | `OWNER-DIRECTED — SELECTED` | Schema/migration authorization separate |
| U-07 | Trusted principal | OS/Broker-backed target; bearer secret not long-term multi-profile boundary | `CONDITIONALLY SELECTED — DA APPROVAL REQUIRED` | OS/Broker/service identities; Windows evidence |
| U-08 | Token/session lifetime | Session 8 h absolute / 30 min idle; token 30 d; rotation/revocation/revalidation | `OWNER-DIRECTED — SELECTED` | B-12; implementation evidence pending |
| U-09 | Concurrent sessions | Immutable snapshot + revision/token/revocation generations; revalidate before writes | `OWNER-DIRECTED — SELECTED` | None |
| U-10 | Deletion/retention/backup | Soft tombstone; no ID reuse; separate retention scopes; integrity-preserving backup | `OWNER-DIRECTED — SELECTED` | Retention periods pending governance |
| U-11 | Legacy migration | No auto-attribution; quarantine; no bulk migration; D-05/D-09 exactly | `CONDITIONALLY SELECTED — EXISTING DA AND MIGRATION AUTHORIZATION REQUIRED` | D-05/D-09 and transition authorization |
| U-12 | Windows identity/ACL | SID + explicit ACL + service identities + Pipe DACL + negative tests | `CONDITIONALLY SELECTED — DA APPROVAL AND WINDOWS EVIDENCE REQUIRED` | B-02/B-03/B-19; W-01–W-10 |
| U-13 | `fayd-admin` authentication | Separate admin auth + re-auth + audit + no implicit elevation | `CONDITIONALLY SELECTED — DA APPROVAL REQUIRED` | B-11 and governance |
| U-14 | Exceptional private-owner authority | **DENY**; no eighth identity; future restricted capability only by DA | `OWNER-DIRECTED — DENY SELECTED` | Separate DA for any future exception |
| U-15 | Security audit | Separate append-only audit; correlation; allow fails closed; deny returns with alert | `CONDITIONALLY SELECTED — DA RETENTION GOVERNANCE REQUIRED` | B-15 and retention governance |

---

## 3. Detailed decisions

### U-01 — What is an Application Profile?

**Selected option (D-07.04):** A locally scoped Application Profile associated with the operating-system user context, conceptually separate from Application Principal, OS User Identity, Memory Owner, Character/Persona, and UI Transport/Service Actor.
**Decision status:** `OWNER-DIRECTED — SELECTED`
**Decision provenance:** owner delegation -> assistant architectural/technical selection (D-07.04); not a claim of personal owner review of every technical detail.
**Evidence status:** `EVIDENCE PENDING` — Architecture selected; profile implementation and identity-boundary evidence pending.
**Implementation authorization:** `IMPLEMENTATION NOT AUTHORIZED`.


**Question:** Is an Application Profile the OS user, a local application account,
a named workspace inside one OS user, or an external identity?

**Why it matters:** The profile is the object that will own a mapping. If it is
the OS user, application personas cannot be separated. If it is only a display
name, it is not an identity. The wrong choice changes isolation, migration, and
the meaning of a session.

**Options:**

| Option | Meaning | Strength | Weakness |
|---|---|---|---|
| A | OS user is the profile | Strong OS boundary; simple | One profile per OS account; personas share data; no app-level switching |
| B | Local application profile under one OS user | Multiple profiles; stable IDs; fits local-first desktop | Same-OS-user processes remain outside the boundary |
| C | OS service account per profile | Strong process boundary | Heavy operational cost; one account per profile |
| D | External identity provider | Central control | Network dependency; conflicts with local-first default |

**Recommendation:** **Option B.** An Application Profile is a local application
identity inside one OS user. The OS user remains the outer boundary; the profile is
the application authorization subject. The UI actor is not the profile.

**Security and operational consequences:** B supports several local personas and
separate owner partitions without requiring several OS accounts. It does **not**
protect against a hostile process running as the same OS user; that is the
documented threat-model limit. C would be stronger but is a separate deployment
model.

**Dependencies:** DA-01 OS User Identity; DA-02 (owner scopes); the existing
fixed-actor API.

**Blocks D-07 acceptance:** **Yes.**

**Separate DA decision required:** No for B. Yes if the owner chooses A or C and
changes the identity model.

**Selection record:** D-07.04 owner-directed selection; see `PHASE_3M_16F_D07_DECISION_RECORD.md`.

---

### U-02 — Profile-to-owner cardinality

**Selected option (D-07.04):** Strict 1:1 cardinality for the initial supported scope: one active owner mapping per profile, at most one active profile per owner, no owner sharing, and no reassignment. Any future departure needs a separate architecture decision.
**Decision status:** `OWNER-DIRECTED — SELECTED`
**Decision provenance:** owner delegation -> assistant architectural/technical selection (D-07.04); not a claim of personal owner review of every technical detail.
**Evidence status:** `EVIDENCE PENDING` — Architecture selected; mapping/cardinality implementation evidence pending.
**Implementation authorization:** `IMPLEMENTATION NOT AUTHORIZED`.


**Question:** May one profile have more than one active owner? May one owner have
more than one active profile?

**Why it matters:** Cardinality determines whether a mapping is unique, how
revocation works, and whether data deletion can be scoped. Ambiguity here was
D-07.02 finding X-02.

**Options:**

| Option | Model | Consequence |
|---|---|---|
| A | Strict 1:1 | One active profile ↔ one active owner; simplest audit/revocation |
| B | One owner, several active profiles | Shared data; deletion/revocation ambiguity; needs a separate policy |
| C | One profile, several active owners | Rejected: no single owner for the data path |
| D | Historical only many-to-one | Old profiles retained but inactive; active remains 1:1 |

**Recommendation:** **Option A for the initial implementation.** Historical
bindings may exist, but only one is active. Owner sharing is not approved.

**Security and operational consequences:** A makes “exactly one owner” testable
and prevents accidental cross-profile data exposure. B would require a separate
data-sharing, deletion, and audit model. C cannot satisfy the path boundary.

**Dependencies:** U-01, U-06, D-06 retention.

**Blocks D-07 acceptance:** **Yes.**

**Separate DA decision required:** Yes if B is chosen.

**Selection record:** D-07.04 owner-directed selection; see `PHASE_3M_16F_D07_DECISION_RECORD.md`.

---

### U-03 — Stable profile identifier

**Selected option (D-07.04):** Server-generated opaque random 128-bit identifier; no reuse; stable across valid backup/restore; tombstone rather than hard deletion; stale references fail closed.
**Decision status:** `OWNER-DIRECTED — SELECTED`
**Decision provenance:** owner delegation -> assistant architectural/technical selection (D-07.04); not a claim of personal owner review of every technical detail.
**Evidence status:** `EVIDENCE PENDING` — Architecture selected; profile lifecycle implementation evidence pending.
**Implementation authorization:** `IMPLEMENTATION NOT AUTHORIZED`.


**Question:** What is the stable profile ID, and how is it generated without PII
or display-name dependence?

**Why it matters:** A display name can change; an email can be reassigned; a path
can be moved. An ID that changes or is reused breaks audit and can attach old data
to a new person.

**Options:**

| Option | ID | Strength | Weakness |
|---|---|---|---|
| A | UUIDv4/128-bit random | Opaque, local, no PII, easy uniqueness | Random, not sortable |
| B | ULID | Sortable, opaque | Timestamp leakage; extra library/format |
| C | Hash of email/name | Deterministic | PII-derived; collision/reuse; privacy leak |
| D | Monotonic integer | Simple | Guessable; reuse risk; enumeration |

**Recommendation:** **Option A.** Server-generated 128-bit random opaque ID,
stored as text/binary with a unique constraint. It is never derived from a display
name, email, path, or OS SID. A new profile gets a new ID; a tombstoned ID is never
reused.

**Security and operational consequences:** Opaque IDs avoid PII leakage and
enumeration. They are not human-readable, so UI must use the display name while
keeping the ID internal. A collision is a hard error, never a merge.

**Dependencies:** U-01, U-06, U-10.

**Blocks D-07 acceptance:** **Yes.**

**Separate DA decision required:** No.

**Selection record:** D-07.04 owner-directed selection; see `PHASE_3M_16F_D07_DECISION_RECORD.md`.

---

### U-04 — Mapping authority and separation of duties

**Selected option (D-07.04):** Separation of proposal and approval: `fayd-admin` may propose; a distinct authorized Owner/Group authority must approve; self-approval denied; immutable ApprovalRecord binds profile, owner, binding, revision, principal, authority, timestamp, and correlation id. Single-user bootstrap is explicit, auditable, and no implicit privilege escalation.
**Decision status:** `CONDITIONALLY SELECTED — DA APPROVAL REQUIRED`
**Decision provenance:** owner delegation -> assistant architectural/technical selection (D-07.04); not a claim of personal owner review of every technical detail.
**Evidence status:** `EVIDENCE PENDING` — Architecture selected; `fayd-admin` authority/authentication and bootstrap governance need DA approval and evidence.
**Implementation authorization:** `IMPLEMENTATION NOT AUTHORIZED`.


**Question:** Who may propose, approve, modify, revoke, and restore a mapping?
What counts as authenticated approval?

**Why it matters:** A free-form `approved_by` string is not proof. If the same
actor can propose and approve, separation of duties does not exist. If any
authenticated service can approve, a service credential becomes administrative
authority.

**Options:**

| Option | Proposer | Approver | Strength | Weakness |
|---|---|---|---|---|
| A | `fayd-admin` | Same `fayd-admin` | Simple | No separation |
| B | `fayd-admin` | Distinct owner/group authority | Real separation | Two principals needed |
| C | Profile owner | Profile owner | Local convenience | Self-approval |
| D | Any authenticated service | Any authenticated service | No | Rejected: authority confusion |

**Recommendation:** **Option B**, with an explicit local single-user bootstrap
rule. `fayd-admin` proposes; a distinct authenticated owner/group authority
approves. `approved_by` is a reference to an immutable `ApprovalRecord`, not a
name. Self-approval and approval by an expired/unauthorized role are rejected.

**Security and operational consequences:** B prevents a single compromised
admin credential from silently binding a profile to an owner. On a local
single-user install, two human principals may not exist; that case must be an
explicit, audited bootstrap exception approved by the owner, not a silent bypass.

**Dependencies:** U-07, U-13, DA-10 approval authority, DA-01.

**Blocks D-07 acceptance:** **Yes.**

**Separate DA decision required:** Yes for `fayd-admin` authority and any
single-user bootstrap exception.

**Selection record:** D-07.04 owner-directed selection; see `PHASE_3M_16F_D07_DECISION_RECORD.md`.

---

### U-05 — Owner reassignment

**Selected option (D-07.04):** Reassignment disabled in the initial scope; no implicit reassignment; any future reassignment needs a privileged separately authorized workflow with impact analysis, approval, new revision, session invalidation, audit correlation, and rollback design.
**Decision status:** `OWNER-DIRECTED — SELECTED`
**Decision provenance:** owner delegation -> assistant architectural/technical selection (D-07.04); not a claim of personal owner review of every technical detail.
**Evidence status:** `EVIDENCE PENDING` — Architecture selected; reassignment is out of initial scope, so no implementation evidence is required for it now.
**Implementation authorization:** `IMPLEMENTATION NOT AUTHORIZED`.


**Question:** Is owner reassignment allowed? If yes, who may do it and what
happens to existing sessions and data?

**Why it matters:** Reassignment can move a profile from one owner partition to
another. A naive implementation silently copies or exposes data. D-07.02 required
a versioned operation and rollback.

**Options:**

| Option | Model | Consequence |
|---|---|---|
| A | Defer; not in initial scope | No reassignment risk; simplest acceptance |
| B | Admin-only reassignment | Fast but no owner consent |
| C | Admin + owner approval + impact analysis | Controlled; heavier process |
| D | Automatic reassignment | Rejected: silent data exposure |

**Recommendation:** **Option A initially.** If reassignment is later enabled,
use **Option C**: new binding revision, owner approval, impact analysis, session
invalidation, old binding `superseded`, no data copy, and rollback evidence.

**Security and operational consequences:** Deferring keeps the first
implementation small and auditable. Enabling C later requires a migration and
recovery plan. Reassignment must never mutate the old binding in place.

**Dependencies:** U-02, U-04, U-06, U-10.

**Blocks D-07 acceptance:** **Yes for scope clarity** (A removes it from the
initial scope).

**Separate DA decision required:** Yes if reassignment is enabled.

**Selection record:** D-07.04 owner-directed selection; see `PHASE_3M_16F_D07_DECISION_RECORD.md`.

---

### U-06 — Mapping persistence

**Selected option (D-07.04):** Versioned SQLite in the approved application data root, with atomic create/approve/revoke, CAS on mapping revision, no silent partial writes, corruption-denies, integrity-checked backup/restore, audit transaction/outbox, unavailable-denies, and read-only-denies-mutations.
**Decision status:** `OWNER-DIRECTED — SELECTED`
**Decision provenance:** owner delegation -> assistant architectural/technical selection (D-07.04); not a claim of personal owner review of every technical detail.
**Evidence status:** `EVIDENCE PENDING` — Architecture selected; schema, migration, store implementation, corruption, CAS, and backup evidence pending.
**Implementation authorization:** `IMPLEMENTATION NOT AUTHORIZED`.


**Question:** Where does the mapping live, and how are atomicity, revision
conflicts, corruption, backup, and audit consistency handled?

**Why it matters:** A mapping is an authorization fact. A JSON file without CAS
or recovery can lose an update or present a half-written binding. A second
database engine adds a failure domain.

**Options:**

| Option | Strength | Weakness |
|---|---|---|
| A Versioned SQLite table in existing data root | Transactional, CAS, backup, no new engine | Schema/migration discipline |
| B Append-only JSON/JSONL ledger | Simple, portable | Weak atomicity/CAS; corruption |
| C Signed config file | Portable, offline | No transactional CAS; key management |
| D External database/service | Strong concurrency | Network/daemon dependency |

**Recommendation:** **Option A.** A versioned SQLite table plus an append-only
history table in the existing application data root. It is a proposal subject to
separate schema approval. Required: atomic create/approve/revoke, CAS on
`mapping_revision`, no partial promotion, corruption denial, backup/restore
integrity check, audit co-transaction or outbox, and fail-closed unavailability.

**Security and operational consequences:** SQLite keeps the local-first model
and uses existing backup practices. It requires schema versioning and migration
discipline. A corrupt mapping must deny, never fall back to `fayd_al_ruh`.

**Dependencies:** U-03, U-04, U-09, U-15; existing `MemoryDatabase`/backup
patterns, not a second memory store.

**Blocks D-07 acceptance:** **Yes.**

**Separate DA decision required:** No for the storage family; schema approval is
separate.

**Selection record:** D-07.04 owner-directed selection; see `PHASE_3M_16F_D07_DECISION_RECORD.md`.

---

### U-07 — Trusted principal source

**Selected option (D-07.04):** OS/Broker-backed trusted identity as the target; a shared bearer secret is not a sufficient long-term multi-profile identity boundary. Any transitional local token needs explicit limitations, scope, lifecycle, revocation, and protection.
**Decision status:** `CONDITIONALLY SELECTED — DA APPROVAL REQUIRED`
**Decision provenance:** owner delegation -> assistant architectural/technical selection (D-07.04); not a claim of personal owner review of every technical detail.
**Evidence status:** `EVIDENCE PENDING` — Architecture selected; OS/Broker/service identities, token implementation, and Windows evidence require DA approval and execution.
**Implementation authorization:** `IMPLEMENTATION NOT AUTHORIZED`.


**Question:** Is the trusted principal a per-profile token, an OS service
principal, a Broker principal, or a combination?

**Why it matters:** The current API authenticates one fixed actor and uses it as
the owner. A profile resolver needs a principal that is not a caller-supplied
string and not the owner itself.

**Options:**

| Option | Principal | Strength | Weakness |
|---|---|---|---|
| A Per-profile local token | App principal | Fits current local API; revocable per profile | Shared-secret handling; same-user process risk |
| B OS service principal | OS identity | Stronger local boundary | Service deployment complexity |
| C Broker principal | Mediated authority | Centralizes policy | Broker unimplemented |
| D Combination | App + OS + Broker | Defense in depth | Most complex |

**Recommendation:** **Option D as the target, Option A for the first local
implementation.** Per-profile local token for the desktop app; OS service
principal for the Companion/Broker when those exist; Broker mediation later. A
token must identify a profile principal, not an owner.

**Security and operational consequences:** A is implementable but remains a
shared secret; Windows ACL/DPAPI and revocation are required. B/C give a stronger
process boundary but are not implemented. No option permits a caller-supplied
owner.

**Dependencies:** U-08, U-12, U-13, DA-01; B-01/B-12.

**Blocks D-07 acceptance:** **Yes.**

**Separate DA decision required:** Yes for OS service and Broker identities.

**Selection record:** D-07.04 owner-directed selection; see `PHASE_3M_16F_D07_DECISION_RECORD.md`.

---

### U-08 — Token and session lifetime

**Selected option (D-07.04):** Session maximum 8 hours; idle timeout 30 minutes; token maximum 30 days; rotation and revocation required; active requests and background tasks revalidate at defined boundaries; revocation prevents subsequent unauthorized writes.
**Decision status:** `OWNER-DIRECTED — SELECTED`
**Decision provenance:** owner delegation -> assistant architectural/technical selection (D-07.04); not a claim of personal owner review of every technical detail.
**Evidence status:** `EVIDENCE PENDING` — Policy targets selected; token/session implementation and security evidence pending (B-12).
**Implementation authorization:** `IMPLEMENTATION NOT AUTHORIZED`.


**Question:** What are the token/session lifetime, renewal, rotation, and
revocation rules?

**Why it matters:** A token valid until manual rotation and a session that closes
only explicitly cannot support revocation. A stolen token is replayable. B-12 is
OPEN.

**Options:**

| Option | Model | Consequence |
|---|---|---|
| A No expiry (current) | Simple | Unbounded replay |
| B Short session + long token | Practical | Token theft still matters |
| C Short token + refresh | Stronger | More moving parts |
| D OS-bound ephemeral credential | Strongest | Platform work |

**Recommendation:** **Option B/C hybrid:** session absolute 8 h, idle 30 min;
token 30 days with explicit rotation and revocation; no silent renewal after
revocation; clock-skew policy explicit. Exact values are owner-tunable.

**Security and operational consequences:** Limits replay and forces
re-authentication, at the cost of user friction. A stolen token remains valid
until revocation; per-profile revocation and secure storage are mandatory.

**Dependencies:** U-07, U-09, U-12; B-12.

**Blocks D-07 acceptance:** **Yes.**

**Separate DA decision required:** Yes (B-12).

**Selection record:** D-07.04 owner-directed selection; see `PHASE_3M_16F_D07_DECISION_RECORD.md`.

---

### U-09 — Concurrent sessions and consistency

**Selected option (D-07.04):** Immutable identity snapshot per session containing principal, profile, binding, mapping revision, resolution id, token generation, revocation generation, and expiry; revalidation before sensitive writes/commits; background tasks revalidate before each authorized stage; stale revisions rejected; revision-bound caches; profile switching cannot leave an old session silently authorized.
**Decision status:** `OWNER-DIRECTED — SELECTED`
**Decision provenance:** owner delegation -> assistant architectural/technical selection (D-07.04); not a claim of personal owner review of every technical detail.
**Evidence status:** `EVIDENCE PENDING` — Architecture selected; concurrency, cache, background-task, and revocation implementation evidence pending.
**Implementation authorization:** `IMPLEMENTATION NOT AUTHORIZED`.


**Question:** How are concurrent sessions, profile switches, background tasks,
and caches serialized?

**Why it matters:** A single global session cannot isolate profiles. A
per-request snapshot can still race a revocation. A background task can outlive
its session and write after revocation.

**Options:**

| Option | Model | Consequence |
|---|---|---|
| A Global session/lock | Current | No profile concurrency |
| B Per-operation snapshot + CAS | Recommended | Requires revision checks and revalidation |
| C Per-profile mutex | Simpler reasoning | Serializes users; still needs revocation |
| D No consistency control | Rejected | Stale writes/races |

**Recommendation:** **Option B.** Resolve once per operation, capture
`profile_id`/`binding_id`/`mapping_revision`, use CAS/transaction before commit,
revalidate background tasks before each stage, key caches by revision, and deny
stale/poisoned cache entries.

**Security and operational consequences:** B allows concurrent profiles without
a global lock and makes revocation observable. It requires careful transaction
boundaries and a documented “no durable commit after revocation” rule.

**Dependencies:** U-06, U-08.

**Blocks D-07 acceptance:** **Yes.**

**Separate DA decision required:** No.

**Selection record:** D-07.04 owner-directed selection; see `PHASE_3M_16F_D07_DECISION_RECORD.md`.

---

### U-10 — Deletion, retention, and backup

**Selected option (D-07.04):** Soft tombstone for profiles; no ID reuse; explicit lifecycle for binding revocation and historical records; mapping provenance preserved; separate retention rules for profile metadata, owner data, security audit, and backups; backup/restore preserves integrity and identity semantics. Retention periods must be defined before implementation.
**Decision status:** `OWNER-DIRECTED — SELECTED`
**Decision provenance:** owner delegation -> assistant architectural/technical selection (D-07.04); not a claim of personal owner review of every technical detail.
**Evidence status:** `EVIDENCE PENDING` — Architecture selected; retention periods and backup/restore implementation evidence pending.
**Implementation authorization:** `IMPLEMENTATION NOT AUTHORIZED`.


**Question:** What happens to a profile, its mapping, owner data, and backups on
disable/delete/restore?

**Why it matters:** Hard deletion can orphan audit and owner data; ID reuse can
reattach old records to a new profile; backup restoration can revive a revoked
mapping.

**Options:**

| Option | Model | Consequence |
|---|---|---|
| A Hard delete profile + data | Simple | Data loss; audit gap |
| B Soft tombstone; retain data/audit | Recommended | Storage retained; explicit retention |
| C Immediate purge | Privacy-friendly | Breaks audit/recovery; needs policy |
| D Reuse IDs after deletion | Rejected | Identity confusion |

**Recommendation:** **Option B.** Disable is reversible; delete is a tombstone;
mapping is revoked; owner data and audit are retained; ID is never reused; backup
restore revalidates status and revision. Retention period is a separate owner
decision (U-15 or D-06).

**Security and operational consequences:** B preserves evidence and prevents
identity confusion, at the cost of retained data. A/C require a separate privacy
and retention decision.

**Dependencies:** D-05/D-06/D-09, U-02, U-03.

**Blocks D-07 acceptance:** **Yes.**

**Separate DA decision required:** Yes for retention/purge policy.

**Selection record:** D-07.04 owner-directed selection; see `PHASE_3M_16F_D07_DECISION_RECORD.md`.

---

### U-11 — Migration from the existing fixed actor

**Selected option (D-07.04):** No automatic owner attribution; ownerless legacy records remain quarantined; no bulk migration; fixed-actor behavior must not silently become a multi-profile resolver; any explicit profile mapping transition is separately authorized and auditable; D-05/D-09 respected exactly.
**Decision status:** `CONDITIONALLY SELECTED — EXISTING DA AND MIGRATION AUTHORIZATION REQUIRED`
**Decision provenance:** owner delegation -> assistant architectural/technical selection (D-07.04); not a claim of personal owner review of every technical detail.
**Evidence status:** `EVIDENCE PENDING` — Architecture selected; D-05/D-09 and migration authorization/evidence required.
**Implementation authorization:** `IMPLEMENTATION NOT AUTHORIZED`.


**Question:** How are existing fixed-actor deployments moved to profiles without
auto-assigning owners?

**Why it matters:** The current API has one actor that is also the owner.
Auto-creating a profile and mapping from it would silently attribute legacy data
and violate D-05.

**Options:**

| Option | Model | Consequence |
|---|---|---|
| A Auto-create profile from actor | Convenient | Silent attribution; rejected |
| B Explicit profile creation + approval | Recommended | Manual but auditable |
| C Dual-run legacy + profile mode | Gradual | Complexity; must not cross owners |
| D Bulk migration | Fast | Data-loss/misattribution risk |

**Recommendation:** **Option B**, with **C only as a documented transition**:
legacy fixed-actor mode remains until an explicit profile and mapping are
approved; D-05 ownerless records remain quarantined; D-09 v1 read-only import;
no bulk migration.

**Security and operational consequences:** B is slower but preserves provenance.
C requires strict mode separation and tests to prevent the legacy actor from
reading profile data.

**Dependencies:** D-05, D-09, U-01, U-04, U-06.

**Blocks D-07 acceptance:** **Yes.**

**Separate DA decision required:** Yes (D-05/D-09 sequencing).

**Selection record:** D-07.04 owner-directed selection; see `PHASE_3M_16F_D07_DECISION_RECORD.md`.

---

### U-12 — Windows identity and ACL

**Selected option (D-07.04):** Target Windows model: verified OS SID, explicit ACL boundaries, dedicated service identities where approved, Named Pipe DACL, explicit local/remote client behavior, defined impersonation boundaries, and negative authorization tests. Linux success cannot establish Windows security.
**Decision status:** `CONDITIONALLY SELECTED — DA APPROVAL AND WINDOWS EVIDENCE REQUIRED`
**Decision provenance:** owner delegation -> assistant architectural/technical selection (D-07.04); not a claim of personal owner review of every technical detail.
**Evidence status:** `EVIDENCE PENDING` — Architecture selected; DA approval and W-01–W-10 Windows evidence required.
**Implementation authorization:** `IMPLEMENTATION NOT AUTHORIZED`.


**Question:** What Windows identity source and ACL model is authoritative?

**Why it matters:** `_chmod` is a no-op on Windows; the token file inherits the
profile ACL. Linux tests cannot prove Windows SID, service, Named Pipe, or
impersonation behavior.

**Options:**

| Option | Model | Consequence |
|---|---|---|
| A Application-only ACL | Current | Not enough for OS boundary |
| B SID + explicit token ACL | Recommended | Real Windows control; needs test evidence |
| C Service account + Named Pipe DACL | Recommended for services | Stronger; more setup |
| D Network/remote access | Rejected | Expands attack surface |

**Recommendation:** **Option B for the local app, plus C for services.** SID and
explicit ACL are authoritative for the OS boundary; the application principal
remains separate; Named Pipe DACL rejects remote clients; service-to-service
authorization is explicit. Windows evidence plan is §14.2 of the contract.

**Security and operational consequences:** B/C close the “inherit profile ACL”
gap but require Windows execution and evidence. No Linux result substitutes.

**Dependencies:** U-07, U-13; B-02/B-03/B-19.

**Blocks D-07 acceptance:** **Yes for Windows.**

**Separate DA decision required:** Yes (B-02/B-03/B-19).

**Selection record:** D-07.04 owner-directed selection; see `PHASE_3M_16F_D07_DECISION_RECORD.md`.

---

### U-13 — `fayd-admin` authentication

**Selected option (D-07.04):** Separate administrative authentication, re-authentication for sensitive administrative actions, explicit authorization scope, audit of administrative operations, and no implicit elevation from UI visibility or ordinary application identity.
**Decision status:** `CONDITIONALLY SELECTED — DA APPROVAL REQUIRED`
**Decision provenance:** owner delegation -> assistant architectural/technical selection (D-07.04); not a claim of personal owner review of every technical detail.
**Evidence status:** `EVIDENCE PENDING` — Architecture selected; B-11-compliant mechanism, DA approval, and security evidence required.
**Implementation authorization:** `IMPLEMENTATION NOT AUTHORIZED`.


**Question:** How is `fayd-admin` authenticated, and how is it separated from
ordinary application authority?

**Why it matters:** If an ordinary app token can act as `fayd-admin`, mapping
approval is not separated. If `fayd-admin` is only a label, it is not an identity.

**Options:**

| Option | Model | Consequence |
|---|---|---|
| A Reuse ordinary app token | Simple | Authority collapse |
| B Separate admin credential + re-auth | Recommended | Stronger; more UX |
| C OS administrator group | Strong local | Platform-specific |
| D No admin identity | Rejected | No approval authority |

**Recommendation:** **Option B**, optionally combined with C. Separate admin
credential, explicit re-authentication for mapping changes, no ordinary app token,
and every admin action audited. B-11 remains OPEN.

**Security and operational consequences:** B prevents a normal chat token from
approving mappings. It adds an admin credential to protect and a re-auth step.

**Dependencies:** U-04, U-07, U-12; B-11.

**Blocks D-07 acceptance:** **Yes.**

**Separate DA decision required:** Yes (B-11).

**Selection record:** D-07.04 owner-directed selection; see `PHASE_3M_16F_D07_DECISION_RECORD.md`.

---

### U-14 — Exceptional private-owner authority

**Selected option (D-07.04):** DENY — no exceptional Natasha authority is approved; preserve the seven DA-01 identities; no eighth identity. Any future exceptional authority must be a narrowly scoped Restricted Capability of an already approved identity, with a separate DA specifying scope, issuer, expiry, revocation, audit, and enforcement boundary.
**Decision status:** `OWNER-DIRECTED — DENY SELECTED`
**Decision provenance:** owner delegation -> assistant architectural/technical selection (D-07.04); not a claim of personal owner review of every technical detail.
**Evidence status:** `EVIDENCE PENDING` — Deny is selected; no exception evidence exists and no private data may be accessed.
**Implementation authorization:** `IMPLEMENTATION NOT AUTHORIZED`.


**Question:** Is any exceptional authority for Natasha approved? If so, under
which identity and scope?

**Why it matters:** Natasha's memory must remain private. An “exception” can
become a second identity or a profile mapping, which would violate DA-01 and
Natasha's protections.

**Options:**

| Option | Model | Consequence |
|---|---|---|
| A None | Default deny | Safest; Companion service cannot read Natasha |
| B Permanent broad exception | Convenient | Rejected: violates privacy |
| C Scoped capability of the Natasha Companion Service Identity | Future option | Requires separate DA, expiry, audit |
| D Profile mapping to Natasha | Rejected | Cross-owner exposure |

**Recommendation:** **Option A for D-07.** No exceptional authority is granted.
If ever needed, use **Option C** only: a restricted capability of the approved
Natasha Companion Service Identity, issued by a separate DA, scoped, expiring,
revocable, audited, and never a profile mapping.

**Security and operational consequences:** A preserves the current fail-closed
behavior. C is a future high-risk decision; it cannot be inferred from an
authenticated service connection.

**Dependencies:** DA-01, DA-05/DA-10, U-07, U-12; no approved exception exists.

**Blocks D-07 acceptance:** **Yes** (the decision must be explicit).

**Separate DA decision required:** Yes.

**Selection record:** D-07.04 owner-directed selection; see `PHASE_3M_16F_D07_DECISION_RECORD.md`.

---

### U-15 — Audit correlation and retention

**Selected option (D-07.04):** Security Audit separate from Operational Logs; correlation ids across profile/mapping/request/background-task events; append-only evidence; integrity/provenance requirements; atomic transaction or idempotent outbox; Allow fails closed without audit persistence; Deny still returns with local security alert and audit-gap evidence. Retention duration remains governance-dependent.
**Decision status:** `CONDITIONALLY SELECTED — DA RETENTION GOVERNANCE REQUIRED`
**Decision provenance:** owner delegation -> assistant architectural/technical selection (D-07.04); not a claim of personal owner review of every technical detail.
**Evidence status:** `EVIDENCE PENDING` — Architecture selected; audit implementation and retention governance evidence pending (B-15).
**Implementation authorization:** `IMPLEMENTATION NOT AUTHORIZED`.


**Question:** How are mapping/profile/denial events correlated and retained, and
may an operation proceed if audit cannot be written?

**Why it matters:** D-07.02 found the current audit has no profile, revision,
principal, or correlation fields. A mapping change without audit is not
accountable.

**Options:**

| Option | Model | Consequence |
|---|---|---|
| A Ordinary operational log | Simple | Not tamper-evident; weak retention |
| B Separate append-only security audit | Recommended | Strong evidence; storage/retention work |
| C No audit on deny | Rejected | Blind spot |
| D Best-effort audit | Rejected | Allow can proceed unaudited |

**Recommendation:** **Option B.** Separate append-only security audit with
profile ID, binding ID, revision, principal, correlation ID, decision, and reason.
An **allow** fails closed if audit cannot be persisted; a **deny** returns but a
separate local alert records the audit failure. Retention duration remains subject
to the applicable governance decision; no period is selected here.

**Security and operational consequences:** B creates real evidence but increases
storage and operational discipline. Best-effort audit is not acceptable for
owner-sensitive allows.

**Dependencies:** U-06, U-09; B-15.

**Blocks D-07 acceptance:** **Yes.**

**Separate DA decision required:** Yes (B-15/retention).

**Selection record:** D-07.04 owner-directed selection; see `PHASE_3M_16F_D07_DECISION_RECORD.md`.

---

## 4. Cross-decision model

The selected decisions form this architecture (not implemented):

```text
OS user (outer boundary)
  -> Application Profile (stable 128-bit ID)
  -> one active ProfileOwnerBinding (strict 1:1)
  -> Memory Owner (existing owner partition)
  -> MemorySession (resolved identity snapshot)
  -> StorageRegistry path
```

- Principal: OS/Broker-backed target; any transitional local token has explicit limits, scope, lifecycle, revocation, and protection.
- Mapping store: versioned SQLite in the existing data root; CAS/history.
- Approval: `fayd-admin` proposes; distinct owner/group authority approves.
- Session: snapshot + revision; background tasks revalidate.
- Audit: append-only security audit; allow fails closed without it.
- Natasha: no profile mapping; no exceptional capability in D-07.
- Reassignment: deferred; if enabled, new revision and rollback evidence.
- Migration: no auto-assignment; D-05 quarantine; D-09 staged v1/v2.

This model is the **selected architecture**, not an implementation or an effective authorization. Conditional decisions remain conditional.

---

## 5. Decision sequencing

| Order | Decision | Why first |
|---|---|---|
| 1 | U-01 | Defines the profile subject |
| 2 | U-02 | Defines cardinality |
| 3 | U-03 | Defines stable identity |
| 4 | U-04/U-13 | Defines who may approve |
| 5 | U-06 | Defines the persistence boundary |
| 6 | U-07/U-08 | Defines the principal/session |
| 7 | U-09 | Defines consistency |
| 8 | U-10/U-11 | Defines lifecycle/migration |
| 9 | U-12 | Defines Windows evidence |
| 10 | U-14/U-15 | Defines private authority and audit |

All fifteen decisions are selected. This order now sequences evidence and
implementation; conditional DAs must resolve before their decisions become
effective and before any implementation can be authorized.

---

## 6. Migration and compatibility

This section is an outline; no migration was performed.

### 6.1 Existing data

- Owner-scoped memory/learning data remains where it is.
- Legacy ownerless records remain quarantined per D-05.
- No profile is inferred from an owner, path, display name, or OS user.
- No owner is inferred from a profile.

### 6.2 Future records

- Profile records: new, stable ID, explicit creation, no backfill.
- Mapping records: new, versioned, approved, append-only history.
- Audit records: new security events with correlation IDs.

### 6.3 Legacy compatibility

- Fixed-actor mode remains a legacy single-owner mode until explicit mapping.
- D-09 v1 data is read-only import; v2 writes; no bulk migration.
- A legacy deployment does not gain a profile automatically.
- A profile deployment does not read legacy ownerless data automatically.

### 6.4 Future migration (separate authorization)

A future migration must define backup, dry-run, conflict handling, rollback,
owner approval, audit, and post-migration verification. None of that is
authorized here.

---

## 7. Test-plan additions

The contract preserves T-01–T-22 and adds T-23–T-40. The added vectors cover:

- mapping-store corruption and partial writes;
- CAS conflicts and lost updates;
- profile restoration with stale sessions;
- token rotation during active requests;
- background tasks surviving their initiating session;
- resolver cache poisoning and stale cache;
- audit write failure during allow and deny;
- unauthorized approver and self-approval;
- profile ID collision/reuse;
- owner reassignment and rollback;
- revocation between background-task stages;
- audit correlation across mapping changes.

No test has been executed. Linux results do not satisfy Windows-only controls.

---

## 8. Windows evidence plan

Required: Windows 11 x64, administrator + standard user + service account, NTFS,
local loopback only, PowerShell 7 and `icacls`, clean VM snapshot, build hash.

| ID | Objective | Pass evidence |
|---|---|---|
| W-01 | SID/process identity | `whoami /all`, token SID, elevation state |
| W-02 | Token ACL positive | `icacls`; only intended SID/service |
| W-03 | Token ACL negative | Standard user read denied |
| W-04 | Service identity/logon | `sc qc`, service token, no interactive logon |
| W-05 | Named Pipe DACL | Local allowed; remote rejected |
| W-06 | Impersonation boundary | No privilege increase; trusted owner |
| W-07 | Service-to-service authorization | Only approved scope |
| W-08 | Failure/recovery | Missing token/ACL/store fails closed |
| W-09 | Audit integrity | Append-only; tamper denied/detected |
| W-10 | Revocation race | No write after revocation |

Evidence retention: command transcripts, raw outputs, ACL/file hashes, event-log
exports, service configuration, build hash, timestamp, operator, VM snapshot id.
No Windows claim is accepted until this is executed.

---

## 9. Independent review requirements

D-07.02 was an internal second-pass review by the same agent that authored
D-07.01. It is **not independent** and does not satisfy the M.16E requirement.

A genuine independent reviewer must:

- be a different person/agent from the D-07.01 author and the D-07.03/D-07.04
  editor;
- have identity/authorization/local-security experience;
- inspect code, tests, and documents;
- declare conflicts of interest;
- review the corrected contract, U-01–U-15, test plan, migration outline, and
  Windows evidence;
- sign a verdict with scope, date, findings, and residual risk.

Until then, D-07 remains unaccepted.

---

## 10. Remaining contradictions and blockers

| ID | Status | Blocker |
|---|---|---|
| X-01 exceptional authority vs DA-01 | **Selected: DENY** (U-14); no eighth identity | No exception approved; future exception needs separate DA |
| X-02 cardinality | **Selected: strict 1:1** (U-02) | Implementation evidence only |
| X-03 status vocabulary | **Resolved in revision 3** with closed statuses | Contract review pending |
| U-04 admin authority | **Conditional** | DA approval and `fayd-admin`/bootstrap governance |
| U-07 principal | **Conditional** | DA approval for OS/Broker/service identities |
| U-08 token/session | **Selected; evidence pending** | B-12 implementation/security evidence |
| U-10 retention | **Selected; evidence pending** | Retention periods must be defined by governance |
| U-11 migration | **Conditional** | D-05/D-09 and separate transition authorization |
| U-12 Windows | **Conditional** | DA approval plus W-01–W-10 evidence |
| U-13 admin authentication | **Conditional** | B-11-compliant mechanism and DA |
| U-15 audit retention | **Conditional** | B-15 audit/retention governance |
| Independent review | **OPEN** | D-07.02 is internal only |
| Windows evidence | **ABSENT** | W-01–W-10 not executed |
| Mapping store | **NOT IMPLEMENTED** | U-06 selected; schema/migration not authorized |
| Profile identity | **NOT IMPLEMENTED** | U-01/U-03 selected; implementation not authorized |
| Session/revocation | **NOT IMPLEMENTED** | U-07/U-08/U-09 selected/conditional; implementation not authorized |
| Migration | **NOT EXECUTED** | U-11 conditional; separate authorization |
| Natasha exception | **NONE APPROVED** | U-14 selected DENY |

No approved decision D-01–D-09 or DA-01–DA-10 is changed here. Where a selected
U-decision requires a change to an approved governance record, a separate DA
proposal is required and the approved record is not rewritten.

---

## 11. Decision-record entry template

The D-07.04 decision record is the authoritative register. A future change to a
selected decision must add an entry; it must not rewrite history.

```text
Decision: U-XX
Selected option:
Decision provenance: owner delegation -> assistant architectural selection
Decision status:
Dependencies:
Evidence required:
Evidence reference:
Implementation authorization: IMPLEMENTATION NOT AUTHORIZED
Separate DA required: yes/no
DA reference (if any):
Change reason:
```

Until a separate DA, evidence, and implementation authorization exist, a
conditional decision remains conditional and nothing is implemented.

---

## 12. Final status

The owner-directed selections are recorded, but the architecture is **not
implemented, accepted, or security-validated**. No implementation, profile,
mapping, resolver, schema, database, migration, authentication, ACL, or Natasha
change is authorized. The next step is independent review of the revised
contract and decision record; conditional decisions still need their separate DA
and evidence.

**D-07: DESIGN PROPOSED — ACCEPTANCE PENDING.**
