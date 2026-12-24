# Phase 3-M.16F — D-07.04 Decision Record

## Owner-directed architecture selections U-01–U-15

**Status:** **ARCHITECTURE SELECTED — IMPLEMENTATION NOT AUTHORIZED.**
**D-07 status:** **DESIGN PROPOSED — ACCEPTANCE PENDING.**
**Phase:** D-07.04 decision record.
**Baseline:** `main` @ `d0d3f7e2fcaddafe8823846a290448b9185c8164` (D-07.03 merged).
**Contract:**
[`PHASE_3M_16F_D07_IDENTITY_MAPPING_CONTRACT.md`](PHASE_3M_16F_D07_IDENTITY_MAPPING_CONTRACT.md)
— Revision 3.
**Historical package:**
[`PHASE_3M_16F_D07_OWNER_DECISION_PACKAGE.md`](PHASE_3M_16F_D07_OWNER_DECISION_PACKAGE.md).
**Historical review:**
[`PHASE_3M_16F_D07_INDEPENDENT_REVIEW.md`](PHASE_3M_16F_D07_INDEPENDENT_REVIEW.md)
— internal, not independent.

**Scope:** documentation and architecture definition only.

**Not authorized:** resolver, `TrustedIdentityBoundary`, profiles, mappings,
`MemorySession`, `StorageRegistry`, `default_session`, graph APIs, ownership
behavior, authentication/tokens, Windows ACL/SID/service/Named Pipe, APIs,
schemas, databases, migrations, production data, Natasha private data,
`data/romance/romance.db`, backups, dependencies, models, training, VM/ISO.

---

## 1. Decision authority and provenance

The project owner delegated architectural and technical option selection to the
assistant for future project modifications and capability improvements. The
D-07.03 package presented options, recommendations, consequences, dependencies,
and evidence requirements. D-07.04 records the selection of those recommendations
as **owner-directed architecture** under that delegation.

```text
owner delegation
  -> assistant architectural/technical selection
  -> selected architecture
  -> separate DA where an approved governance boundary requires it
  -> evidence
  -> implementation authorization only by a later explicit act
```

This record does **not** claim that the owner personally reviewed every technical
detail. It does **not** convert selection into approval, implementation,
security acceptance, Windows validation, or D-07 acceptance.

**Distinct statuses used here:**

| Status | Meaning |
|---|---|
| `OWNER-DIRECTED — SELECTED` | Architectural direction selected under delegation |
| `CONDITIONALLY SELECTED — DA APPROVAL REQUIRED` | Selected, but ineffective until a separate DA approves |
| `CONDITIONALLY SELECTED — EXISTING DA AND MIGRATION AUTHORIZATION REQUIRED` | Selected, subject to D-05/D-09 and migration authorization |
| `CONDITIONALLY SELECTED — DA APPROVAL AND WINDOWS EVIDENCE REQUIRED` | Selected, subject to DA and Windows evidence |
| `CONDITIONALLY SELECTED — DA RETENTION GOVERNANCE REQUIRED` | Selected, subject to audit retention governance |
| `OWNER-DIRECTED — DENY SELECTED` | Explicit deny; future exception needs a separate DA |
| `IMPLEMENTATION NOT AUTHORIZED` | No code, schema, data, or runtime action is permitted |
| `EVIDENCE PENDING` | Required proof has not been produced |

---

## 2. Decision register

Provenance for every row: **owner delegation → assistant architectural/technical
selection (D-07.04)**. Implementation authorization for every row:
**`IMPLEMENTATION NOT AUTHORIZED`**.

| ID | Selected option | Status | Dependencies | Evidence required |
|---|---|---|---|---|
| U-01 | Local Application Profile in the OS user context; distinct from principal, OS user, owner, persona, and transport | `OWNER-DIRECTED — SELECTED` | DA-01 separation; profile model | Profile record/lifecycle test evidence; no inference from name/email/path/owner |
| U-02 | Strict 1:1: one active owner per profile, one active profile per owner, no sharing, no reassignment initially | `OWNER-DIRECTED — SELECTED` | U-01, U-06; separate architecture decision for departure | Cardinality, concurrent-create, and no-sharing tests |
| U-03 | Server-generated 128-bit opaque random ID; no reuse; stable across backup/restore; tombstone; stale references fail closed | `OWNER-DIRECTED — SELECTED` | U-01, U-06, U-10 | Collision/uniqueness, restore, tombstone, stale-reference tests |
| U-04 | `fayd-admin` proposes; distinct Owner/Group approves; no self-approval; immutable ApprovalRecord bound to exact profile/owner/binding/revision/principal/authority/time/correlation | `CONDITIONALLY SELECTED — DA APPROVAL REQUIRED` | `fayd-admin` authority/authentication; single-user bootstrap; DA | ApprovalRecord, separation-of-duties, self-approval, bootstrap, corruption tests |
| U-05 | Reassignment disabled in initial scope; future privileged workflow with impact analysis, approval, new revision, session invalidation, audit, rollback | `OWNER-DIRECTED — SELECTED` | U-02, U-04; separate DA if enabled | Disabled-path test; future workflow not implemented |
| U-06 | Versioned SQLite in approved data root; atomic create/approve/revoke; CAS; no partial writes; corruption denies; integrity-checked backup/restore; audit transaction/outbox; unavailable/read-only deny | `OWNER-DIRECTED — SELECTED` | U-03/U-04/U-09/U-15; schema authorization separate | Atomicity, CAS conflict, partial-write, corruption, backup/restore, unavailable-store tests |
| U-07 | OS/Broker-backed trusted identity target; bearer secret insufficient long-term for multiple profiles; transitional token explicitly scoped/limited/revocable/protected | `CONDITIONALLY SELECTED — DA APPROVAL REQUIRED` | OS/Broker/service identities; B-12; Windows evidence | Principal binding, token limitations, revocation, service identity, Windows evidence |
| U-08 | Session max 8 h, idle 30 min, token max 30 d; rotation/revocation; revalidation at boundaries; no write after revocation | `OWNER-DIRECTED — SELECTED` | U-07/U-09; B-12 | Expiry, idle, rotation, revocation, request/background revalidation tests |
| U-09 | Immutable snapshot: principal, profile, binding, revision, resolution id, token generation, revocation generation, expiry; revalidate before writes; stale revision rejected; revision-bound cache; no silently authorized old session | `OWNER-DIRECTED — SELECTED` | U-06/U-08 | Snapshot, stale revision, cache poisoning, switch, background-stage tests |
| U-10 | Soft tombstone; no ID reuse; explicit binding/history lifecycle; preserve mapping provenance; separate retention scopes; integrity-preserving backup/restore; retention periods defined before implementation | `OWNER-DIRECTED — SELECTED` | D-06/D-09; retention governance | Tombstone, no-reuse, restore, provenance, retention-scope tests; retention periods pending |
| U-11 | No automatic owner attribution; ownerless legacy quarantined; no bulk migration; fixed actor does not silently become multi-profile resolver; explicit transition separately authorized; D-05/D-09 exactly | `CONDITIONALLY SELECTED — EXISTING DA AND MIGRATION AUTHORIZATION REQUIRED` | D-05, D-09, transition authorization | Migration dry-run, quarantine preservation, no-auto-assignment, legacy-mode separation |
| U-12 | Windows target: verified SID, explicit ACL, dedicated service identities where approved, Named Pipe DACL, explicit local/remote behavior, impersonation boundaries, negative tests | `CONDITIONALLY SELECTED — DA APPROVAL AND WINDOWS EVIDENCE REQUIRED` | B-02/B-03/B-19; W-01–W-10 | Windows SID/ACL/service/Pipe/impersonation/negative tests; Linux is insufficient |
| U-13 | Separate administrative authentication; re-auth for sensitive actions; explicit scope; audit; no implicit elevation from UI visibility or ordinary identity | `CONDITIONALLY SELECTED — DA APPROVAL REQUIRED` | B-11; governance | Admin auth, re-auth, scope, elevation-negative, audit tests |
| U-14 | **DENY** exceptional Natasha authority; preserve seven DA-01 identities; no eighth identity; future exception only as narrowly scoped Restricted Capability of an approved identity by separate DA | `OWNER-DIRECTED — DENY SELECTED` | DA-01; separate DA for any future exception | Deny tests; no private-data access; no profile mapping to Natasha; no new identity |
| U-15 | Security Audit separate from Operational Logs; correlation ids; append-only; integrity/provenance; atomic/outbox; Allow fails closed without audit persistence; Deny returns with local alert and audit-gap evidence; retention governance | `CONDITIONALLY SELECTED — DA RETENTION GOVERNANCE REQUIRED` | U-06/U-09; B-15; retention governance | Audit-failure allow/deny, correlation, tamper, ordering, retention tests |

---

## 3. Conditional decisions and separate DA requirements

| Decision | Why conditional | Separate action required |
|---|---|---|
| `U-04` | `fayd-admin` authority/authentication and single-user bootstrap touch approved governance | New DA proposal; no approved DA record is changed |
| `U-07` | OS/Broker/service identities and Windows trust are not approved/implemented | New DA proposal for identities; B-12; Windows evidence |
| `U-11` | Legacy migration and D-05/D-09 sequencing are governed | D-05/D-09 authorization and a separately authorized transition |
| `U-12` | Windows SID/ACL/service/Named Pipe and B-02/B-03/B-19 are open | DA approval plus W-01–W-10 evidence |
| `U-13` | `fayd-admin` authentication and B-11 are open | DA approval and a B-11-compliant mechanism |
| `U-15` | Audit retention and B-15 are governed | Retention DA and audit implementation evidence |

**No approved D-01–D-09 or DA-01–DA-10 decision is modified by this record.** If a
selected U-decision requires a change, the change is a separate DA proposal and
must not be written into the approved record retroactively.

Additional future conditions:

- U-02: any departure from strict 1:1 needs a separate architecture decision.
- U-05: enabling reassignment needs a separate DA and rollback design.
- U-14: any future exception needs a separate DA; none exists.
- U-08 and U-10 carry `EVIDENCE PENDING` policy/implementation details.
- U-12 is not a Windows security claim.

---

## 4. Reconciled approved decisions (unchanged)

| Approved record | Reconciliation |
|---|---|
| D-01 | Hybrid owner-scoped graphs and separate read-only `system_shared` preserved |
| D-02 | Isolated Projection preserved |
| D-03 | Restricted `system_shared` persona relation preserved |
| D-04 | Explicit Copy with Provenance preserved |
| D-05 | Ownerless legacy quarantine preserved; U-11 forbids auto-attribution |
| D-06 | Separate backup/export scopes preserved; U-10 retention scopes remain separate |
| D-07 | Remains a hard prerequisite; **not accepted** |
| D-08 | Staged authorization preserved |
| D-09 | Staged v2 write / v1 read-only import preserved |
| DA-01 | Seven identities preserved; **no eighth**; U-14 denies exception |
| DA-02 | Server-derived ownership preserved |
| DA-06/DA-09 | Existing scope boundaries preserved; no widening by this record |

No implementation evidence is claimed for any of the above.

Other approved DA records are outside D-07's scope and are not modified:
**DA-03** (Q-04 initial restricted regular UI allowlist), **DA-04** (Q-05
Tauri-mediated streaming), **DA-05** (Q-06 separate administrative IPC and
identity boundary), **DA-07** (Q-09 home-first navigation), and **DA-08**
(accessibility governance). DA-01, DA-02, DA-06, DA-09, and DA-10 are the
D-07-relevant records reconciled above.

---

## 5. Contract changes in Revision 3

The contract was revised from D-07.03 Revision 2 to D-07.04 Revision 3:

1. Header baseline and revision updated; decision-record link added.
2. §1.5 records owner delegation and assistant selection provenance; selection is
   explicitly not acceptance or authorization.
3. §5 selected-contract terminology replaces proposal/recommendation wording.
4. §6 records selected identity, tombstone, 1:1, authority, persistence, and
   reassignment rules; U-04/U-06 statuses are visible.
5. §8 keeps the session snapshot, generation, revalidation, revocation, and cache
   rules; U-08/U-09 are selected but unimplemented.
6. §9 keeps security-audit separation, correlation, allow/deny failure rules;
   U-15 remains conditional on retention governance.
7. §10 preserves DA-01's seven identities and U-14's DENY.
8. §14 keeps the Linux/Windows evidence separation and W-01–W-10 plan.
9. §15 is the selected-decision table with statuses and conditional dependencies.
10. §16 distinguishes selected architecture from implementation/accepted evidence.
11. §17 requires the conditional DAs and evidence before any implementation.
12. §18 preserves the non-executing migration/compatibility outline.
13. §19 is the independent-review handoff.
14. §20 links the decision record.
15. T-01–T-40 and W-01–W-10 are retained.

**No unimplemented component is described as existing functionality.**

---

## 6. Independent review handoff

A genuine independent reviewer must not be the author of D-07.01 or the editor of
D-07.03/D-07.04. The reviewer receives:

- the revised contract;
- this decision record and U-01–U-15 provenance;
- the historical package and internal review;
- D-01–D-09 and DA-01–DA-10 without alteration;
- existing implementation evidence named in contract §3;
- T-01–T-40 and W-01–W-10;
- remaining limitations: same-OS-user threat, shared bearer secret, local
  single-user separation of duties, non-connected UI, no Windows evidence.

The reviewer must check contract consistency, principal/profile/owner separation,
mapping authority, persistence/CAS/backup, session/revocation, path enforcement,
audit, DA-01/Natasha privacy, test adequacy, Windows evidence or explicit deferral,
and whether any selection silently changed an approved D/DA record.

**No reviewer has been engaged or fabricated. No independent review has occurred.**

---

## 7. Windows and test evidence still required

- W-01–W-10: **not executed**.
- T-01–T-40: **specification only**.
- No Windows SID/ACL/service/Named Pipe/impersonation evidence.
- No mapping-store, profile, resolver, or session implementation evidence.
- No retention-period decision for U-10/U-15.
- No admin authentication evidence for U-04/U-13.
- No independent review evidence.

Linux test success does not establish Windows security.

---

## 8. Non-authorization confirmation

This phase did not:

- implement `TrustedIdentityBoundary`, a resolver, profiles, or mappings;
- change `MemorySession`, `StorageRegistry`, `default_session`, graph APIs, or
  ownership behavior;
- change authentication, tokens, ACL, SID, service, or Named Pipe;
- change APIs or schemas;
- create databases or migrations;
- access production data or Natasha private data;
- modify `data/romance/romance.db` or backup archives;
- install dependencies, download models, run training, or create a VM/ISO.

**Selection is architecture only. No implementation authorization is implied.**

---

## 9. Final status

The owner-directed selections are recorded and the contract is revised for
independent review. Conditional decisions remain conditional; evidence remains
pending; D-07 is not accepted.

**D-07: DESIGN PROPOSED — ACCEPTANCE PENDING.**
