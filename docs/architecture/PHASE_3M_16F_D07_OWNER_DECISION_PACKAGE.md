# Phase 3-M.16F — D-07 Owner Decision Package

## U-01–U-15: Application Profile, Mapping, Authority, and Evidence

**Status:** **DECISIONS PENDING — NOT APPROVED.**
**D-07 status:** **DESIGN PROPOSED — ACCEPTANCE PENDING.**
**Phase:** D-07.03 owner decision package.
**Baseline:** `main` @ `d2a508f0fa3f5cf02648b96adf79e1edc51c763d` (D-07.02 merged).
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

This package turns the D-07.02 findings into explicit owner decisions. It does
**not** approve them. Every decision keeps its original U-01–U-15 identifier and
scope.

Rules:

1. An owner decision is valid only when the `Owner approval` field is changed
   from `PENDING` to `APPROVED`/`REJECTED` with an approver, date, and rationale.
2. A recommendation is not policy.
3. A decision that contradicts D-01–D-09 or DA-01–DA-10 requires a separate DA
   decision; the approved decision is not rewritten here.
4. Approval of one U-decision does not approve the whole contract.
5. D-07 remains unaccepted until the contract, the blocking decisions, the
   independent review, and the platform evidence are complete.
6. No implementation may begin from this package alone.

---

## 2. Decision summary

| ID | Decision | Recommendation | Blocks D-07? | Separate DA? | Owner approval |
|---|---|---|---|---|---|
| U-01 | Application Profile definition | Local application profile under one OS user | Yes | No, unless OS-boundary model changes | `PENDING` |
| U-02 | Profile-to-owner cardinality | Strict 1:1 initial model; no owner sharing | Yes | Yes if sharing is approved | `PENDING` |
| U-03 | Stable profile ID | 128-bit server-generated opaque ID; never reused | Yes | No | `PENDING` |
| U-04 | Mapping authority and separation of duties | `fayd-admin` proposes; distinct owner/approver approves | Yes | Yes for `fayd-admin` authority | `PENDING` |
| U-05 | Owner reassignment | Defer; if enabled, privileged and impact-assessed | Yes for scope | Yes | `PENDING` |
| U-06 | Mapping persistence | Versioned SQLite in the existing data root | Yes | No; schema approval is separate | `PENDING` |
| U-07 | Trusted principal source | Per-profile local token initially; service identity later | Yes | Yes for service identities | `PENDING` |
| U-08 | Token and session lifetime | 8 h absolute / 30 min idle session; 30 d token | Yes | B-12 | `PENDING` |
| U-09 | Concurrent sessions | Per-operation snapshot, CAS, background revalidation | Yes | No | `PENDING` |
| U-10 | Deletion, retention, backup | Soft tombstone; retain data/audit; never reuse ID | Yes | Retention decision | `PENDING` |
| U-11 | Migration from fixed actor | No auto-assignment; legacy mode until explicit mapping | Yes | D-05/D-09 | `PENDING` |
| U-12 | Windows identity and ACL | SID/ACL authoritative; service account and pipe DACL | Yes for Windows | B-02/B-03/B-19 | `PENDING` |
| U-13 | `fayd-admin` authentication | Separate admin credential and re-authentication | Yes | B-11 | `PENDING` |
| U-14 | Exceptional private-owner authority | None in D-07; future scoped capability only | Yes | Yes | `PENDING` |
| U-15 | Audit correlation and retention | Append-only security audit; explicit retention | Yes | B-15 | `PENDING` |

---

## 3. Detailed decisions

### U-01 — What is an Application Profile?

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

**Owner approval:** `PENDING`

---

### U-02 — Profile-to-owner cardinality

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

**Owner approval:** `PENDING`

---

### U-03 — Stable profile identifier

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

**Owner approval:** `PENDING`

---

### U-04 — Mapping authority and separation of duties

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

**Owner approval:** `PENDING`

---

### U-05 — Owner reassignment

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

**Owner approval:** `PENDING`

---

### U-06 — Mapping persistence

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

**Owner approval:** `PENDING`

---

### U-07 — Trusted principal source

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

**Owner approval:** `PENDING`

---

### U-08 — Token and session lifetime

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

**Owner approval:** `PENDING`

---

### U-09 — Concurrent sessions and consistency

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

**Owner approval:** `PENDING`

---

### U-10 — Deletion, retention, and backup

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

**Owner approval:** `PENDING`

---

### U-11 — Migration from the existing fixed actor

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

**Owner approval:** `PENDING`

---

### U-12 — Windows identity and ACL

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

**Owner approval:** `PENDING`

---

### U-13 — `fayd-admin` authentication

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

**Owner approval:** `PENDING`

---

### U-14 — Exceptional private-owner authority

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

**Owner approval:** `PENDING`

---

### U-15 — Audit correlation and retention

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
separate local alert records the audit failure. Retention is an explicit owner
decision; proposed minimum is one year, not approved here.

**Security and operational consequences:** B creates real evidence but increases
storage and operational discipline. Best-effort audit is not acceptable for
owner-sensitive allows.

**Dependencies:** U-06, U-09; B-15.

**Blocks D-07 acceptance:** **Yes.**

**Separate DA decision required:** Yes (B-15/retention).

**Owner approval:** `PENDING`

---

## 4. Cross-decision model

If the recommendations are approved together, the model is:

```text
OS user (outer boundary)
  -> Application Profile (stable 128-bit ID)
  -> one active ProfileOwnerBinding (strict 1:1)
  -> Memory Owner (existing owner partition)
  -> MemorySession (resolved identity snapshot)
  -> StorageRegistry path
```

- Principal: per-profile local token initially; OS service/Broker later.
- Mapping store: versioned SQLite in the existing data root; CAS/history.
- Approval: `fayd-admin` proposes; distinct owner/group authority approves.
- Session: snapshot + revision; background tasks revalidate.
- Audit: append-only security audit; allow fails closed without it.
- Natasha: no profile mapping; no exceptional capability in D-07.
- Reassignment: deferred; if enabled, new revision and rollback evidence.
- Migration: no auto-assignment; D-05 quarantine; D-09 staged v1/v2.

This model is a **recommendation**, not an approved architecture.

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

A later decision may be approved earlier, but D-07 acceptance waits for all
blocking decisions.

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

- be a different person/agent from the D-07.01 author and D-07.03 editor;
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
| X-01 exceptional authority vs DA-01 | **Resolved in draft** as restricted capability, not an identity | Owner must confirm U-14; no grant exists |
| X-02 cardinality | **Resolved in draft** as strict 1:1 recommendation | U-02 pending |
| X-03 status vocabulary | **Resolved in draft** with closed statuses | Contract review pending |
| Independent review | **OPEN** | D-07.02 is internal only |
| Windows evidence | **ABSENT** | W-01–W-10 not executed |
| Mapping store | **NOT IMPLEMENTED** | U-06 approval/schema |
| Profile identity | **NOT IMPLEMENTED** | U-01/U-03 |
| Mapping authority | **NOT IMPLEMENTED** | U-04/U-13 |
| Session/revocation | **NOT IMPLEMENTED** | U-07/U-08/U-09 |
| Migration | **NOT EXECUTED** | U-11; separate authorization |
| Natasha exception | **NONE APPROVED** | U-14 default deny |

No approved decision D-01–D-09 or DA-01–DA-10 is changed here. If a
recommendation contradicts one, the contradiction is named and a separate DA
decision is required.

---

## 11. Approval record template

```text
Decision: U-XX
Decision owner:
Approver:
Approval date:
Rationale:
Options considered:
Selected option:
Residual risk:
Dependencies satisfied:
Separate DA required: yes/no
DA reference (if any):
```

Until this record exists, the decision is `PENDING`.

---

## 12. Final status

This package is decision-ready but not approved. No implementation, profile,
mapping, resolver, schema, database, migration, authentication, ACL, or Natasha
change is authorized. The next step is owner decisions U-01–U-15 and a genuinely
independent identity/authorization review.

**D-07: DESIGN PROPOSED — ACCEPTANCE PENDING.**
