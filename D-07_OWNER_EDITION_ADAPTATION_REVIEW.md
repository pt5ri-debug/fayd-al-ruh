# D-07 — Owner Edition Adaptation Review

**Single-Owner Architecture Adaptation for Fayd Al-Ruh Owner Edition**
**Type:** design and documentation review only · **2026-12-29**

| Field | Value |
| --- | --- |
| Repository | `pt5ri-debug/fayd-al-ruh` @ `c848f80` (`main`, clean tree) |
| Governance baseline | D-07.04 Revision 3 (`PHASE_3M_16F_D07_IDENTITY_MAPPING_CONTRACT.md`), decision record `PHASE_3M_16F_D07_DECISION_RECORD.md` |
| D-07 status today | **`DESIGN PROPOSED — ACCEPTANCE PENDING`** (unchanged by this document) |
| Implementation | **none** — no resolver, mapping, schema, migration, permission, service, or Natasha change |
| Independent review package | [`D-07_OWNER_EDITION_INDEPENDENT_REVIEW_PACKAGE.md`](D-07_OWNER_EDITION_INDEPENDENT_REVIEW_PACKAGE.md) |
| Owner approval record | [`docs/architecture/PHASE_3M_16F_D07_OWNER_EDITION_APPROVAL.md`](docs/architecture/PHASE_3M_16F_D07_OWNER_EDITION_APPROVAL.md) — the six proposals and both clarifications are **approved Owner Edition governance** (design only) |
| Final status of this review | **`OWNER EDITION GOVERNANCE DECISIONS APPROVED — INDEPENDENT REVIEW PERFORMED (INSUFFICIENT EVIDENCE)`** (progression: `ADAPTATION PROPOSED` → `PROPOSALS RECORDED` → `DECISIONS APPROVED` → `INDEPENDENT REVIEW PERFORMED`; §12 records it) |

> This document **does not** accept, implement, or validate D-07. It proposes a scoped
> adaptation of the *already selected* architecture to a single-owner product, and records
> the evidence that is still missing. The proposals in Appendix A are **approved Owner
> Edition governance** (design only) as of 2026-12-29; D-07 itself is unchanged.

---

## 1. Executive decision

Fayd Al-Ruh Owner Edition is a **single-owner application**: one local user, no
registration, no login, no invitation, no account switching. That removes the
*multi-tenant* motive for D-07 — but **not** the need for trusted identity resolution
and authorization, because the application still has to answer four questions on every
owner-sensitive operation:

1. **Who is acting?** — an OS-bounded process, not a UI field.
2. **Which Memory Owner partition is this operation allowed to touch?** — a server-side
   authorization decision, not a request parameter.
3. **Is that authorization current?** — a versioned, revocable record, not a stale cache.
4. **Is this Natasha?** — never, by construction.

Three findings drive the proposal.

**Finding 1 — one owner is a property of the *principal*, not of the *mapping* count.**
The application has **eight internal Memory Owners** (`jarvis`, `ultron`, `vision`,
`banner`, `natasha`, `hakeem`, `cloud`, `fayd_al_ruh`) and a session binds to **one at a
time** (`core/learning_isolation.py:81`; `MemorySession(actor)`). Therefore U-02's
"strict 1:1 profile ↔ owner" cannot be carried over unchanged: with one application
profile it would authorize exactly one of the eight partitions and break the character
architecture. The Owner Edition mapping is **1:1 from profile to an authorized owner
*scope*** (a versioned, server-derived set), with the per-operation owner selected
*inside* that scope by the trusted runtime — never by the UI.

**Finding 2 — the current implementation already satisfies the most important
single-owner invariants, and they should be kept, not redesigned.** The authenticated
actor is fixed server-side, spoofed `X-Actor`/`X-Owner`/`X-User` headers are ignored, a
body `owner` is a *target* rather than an *actor*, writes are self-only, is the private
owner is guarded by a capability, and the Local API refuses to start as Natasha
(`PHASE_5A_R5_02_LOCAL_API_ACTOR_BINDING.md`; contract §4.1, E-01–E-19). The gap is that
**the actor *is* the owner** — there is no profile layer at all (contract §2.3: "No
Application Profile exists").

**Finding 3 — several D-07.04 selections assume a second human and Windows services that
Owner Edition does not have.** U-04 (separation of duties: a distinct approver) has no
second person in a single-owner install; U-12's Named Pipe DACL and U-13's admin
authentication presuppose a Broker/Companion service and an administrative principal that
this edition does not ship. Those items must be **re-decided or explicitly descoped** —
not silently reinterpreted.

The proposal below keeps the trusted-boundary shape, keeps every fail-closed rule, keeps
Natasha's privacy as an independent invariant, and reduces the *surface* to what a
single-owner machine can actually enforce. Acceptance remains pending on six governance
items and on the Windows evidence that no Linux test can supply.

---

## 2. Existing D-07 baseline (Phase 1 audit)

### 2.1 The documents, and their exact status

| Document | Role | Status recorded in the document |
| --- | --- | --- |
| `PHASE_3M_16F_D07_IDENTITY_MAPPING_CONTRACT.md` | Contract, Revision 3 (D-07.04) | §1.1 `DESIGN PROPOSED — ACCEPTANCE PENDING` |
| `PHASE_3M_16F_D07_DECISION_RECORD.md` | Authoritative U-01–U-15 register | `ARCHITECTURE SELECTED — IMPLEMENTATION NOT AUTHORIZED`; `D-07: DESIGN PROPOSED — ACCEPTANCE PENDING` |
| `PHASE_3M_16F_D07_OWNER_DECISION_PACKAGE.md` | Historical question package (D-07.03) | historical; not erased |
| `PHASE_3M_16F_D07_INDEPENDENT_REVIEW.md` | D-07.02 **internal** second pass | `REVIEW INSUFFICIENT — INDEPENDENT EVIDENCE REQUIRED` |
| `PHASE_3M_16F_D07_INDEPENDENT_REVIEW_HANDOFF.md` | Handoff for a genuinely independent reviewer | `NO REVIEWER ENGAGED` |

**Independence statement:** the D-07.02 review was performed by the same agent that
authored D-07.01 (its own §2 says so). **No independent identity/authorization review has
occurred.** This review (D-07 Owner Edition) is likewise an internal review by an AI
agent; it cannot satisfy contract §16.1 item 4.

### 2.2 What is actually implemented (verified in code at `c848f80`)

| Component | Verified behaviour | Evidence |
| --- | --- | --- |
| Owner policy | eight owners; `PRIVATE_OWNERS = {"natasha"}`; shareable set is the other seven characters | `core/learning_isolation.py:46`, `:54`, `:81`, `:86`, `:89-90` |
| Local API actor | token → one configured actor; an injected session whose actor differs is refused | `api/server.py:95-96`, `:415-420` |
| Private capability mint | the API issues with `allowed_private_actors=()`, source `local-api-token` | `api/server.py:183-192` |
| UI transport | React is connected **only** to fixed read-only, owner-free routes | `ui/src/lib/backend/status.ts` (state `connected`, blockers `noIpc`/`noCors`/`tokenBoundary`/`noApprovedAuth`) |
| D-07 gating in the read models | owner-scoped operations are reported `blocked_by: "D-07"`, never simulated | `api/desktop_workspaces.py:21`, `:95` |
| Application Profile / resolver / binding | **no such object exists** | `grep -rn "ApplicationProfile\|ProfileOwnerBinding\|TrustedIdentityBoundary\|ResolvedIdentity" --include='*.py'` → **empty** |

### 2.3 What is explicitly *not* implemented

- `TrustedIdentityBoundary`, `ApplicationProfile`, `ProfileOwnerBinding`, `ResolvedIdentity`.
- Mapping store, revision, CAS, approval evidence, mapping audit events.
- Per-profile session binding, expiry, revocation list, profile switching.
- Windows SID/token/ACL/service/Named Pipe/impersonation behaviour (W-01–W-10: **not executed**).
- Broker, Companion service identity, `fayd-admin` authentication (B-02, B-03, B-11 open).
- Independent identity/authorization review.

### 2.4 Baseline drift that this review found (evidence, not opinion)

The contract's §2.1 flow map and evidence E-21 state that *"React/Tauri UI → UI_BACKEND_STATUS
= 'not-connected'"*. **That is stale as of `c848f80`:** R7-A0.03/R7-A0.04 connected the
shell to fixed, read-only, **owner-free** operations (`ui/src/lib/backend/status.ts` reports
`connected`; `api/desktop_workspaces.py` states "No operation here is owner-scoped").
This is *not* D-07 progress: no owner-scoped operation is reachable, and each one is
reported `blocked_by: "D-07"`. The drift matters because a reader could misread
"connected" as "D-07 satisfied". A correction is proposed in Appendix A (not applied).

### 2.5 D-07.02 and D-07.03 findings, as dispositioned

The contract §13.2 records fourteen findings (D07-G01…G14). None is closed — all are
"corrections selected for review, not accepted remediations". The Owner Edition proposal
interacts with them as follows:

| Finding | Owner Edition impact |
| --- | --- |
| D07-G01 (no profile identity) | **unchanged**: still the core gap |
| D07-G02 (actor is the owner) | **addressed by this proposal** (profile + scope; actor stops being the owner) |
| D07-G03 (raw owner accepted at the boundary) | **addressed** (owner derived from scope + runtime context; never from payload) |
| D07-G04 (one shared session, threads) | **reduced**: one profile means one principal, so no cross-profile race exists; the revision check remains |
| D07-G05 (no TTL/issuer/revocation) | **partially descoped**: OS session bounds the GUI; the HTTP token keeps rotation + revocation |
| D07-G06 (audit lacks mapping fields) | **kept** (scope revision + denials must be auditable) |
| D07-G07 (low-level path APIs) | **kept** (internal-only; no external route) |
| D07-G08 (private actor accepted at config) | **kept and strengthened** (a scope naming `natasha` is invalid) |
| D07-G09 (Windows ACL/SID/service) | **unchanged**: still absent |
| D07-G10 (privileged identities) | **descoped for the edition** (no Broker/admin in this build) with recorded residual risk |
| D07-G11 (profile lifecycle) | **simplified** (one profile; reset = tombstone + re-bootstrap) |
| D07-G12 (`default_session` fallback) | **kept** — configured default ≠ failure fallback |
| D07-G13 (shared bearer secret) | **kept as residual risk** (single OS user) |
| D07-G14 (no mapping/migration) | **unchanged**: no bulk migration, no auto-attribution |

---

## 3. Single-owner architecture proposal (Phase 2)

### 3.1 Principles (as required by the task)

| Principle | How the proposal satisfies it |
| --- | --- |
| Exactly one authorized application owner | one `ApplicationProfile` record, created once at bootstrap; `status=active`; no creation route afterwards |
| No user-management / account-switching subsystem | no profile list, no switcher, no create/delete/rename UI or API; the profile is a configuration-level singleton |
| Stable, trusted, local profile→owner binding | an opaque `profile_id` (128-bit, server-generated) plus a versioned `ProfileOwnerScope` record in the approved data root |
| UI cannot supply/select/override/impersonate an owner | the wire carries no owner authority; `owner`-shaped fields are treated as *routes*, validated against the scope, and refused for writes unless they equal the resolved owner |
| Owner resolution server-side / inside a trusted boundary | `TrustedIdentityBoundary.resolve()` runs in the Python service (in-process for GUI/CLI, in the HTTP handler for the Local API), before any path resolution |
| The `ui` actor is not a Memory Owner | the transport actor is a fixed label (`ui`), never in `OWNERS`; it is not accepted by `MemorySession` |
| Separation of OS identity / principal / UI actor / owner / `fayd-admin` / Broker / Natasha service | identities 1–7 preserved exactly (DA-01); Owner Edition populates only 1–4 and leaves 5–7 design-only |
| Unknown/ambiguous/stale/revoked/invalid → fail closed | the fail-closed table in §4.4 (kept from contract §7, extended for scope) |
| No implicit default-owner fallback | a resolution failure is a **deny**, distinct from "this process has no durable memory"; `default_session` is never a recovery path |
| Single-user deployment / UI visibility is not authorization | every owner-sensitive operation passes the boundary; visibility never substitutes for a grant |

### 3.2 The one substantive change: profile → **authorized scope**, not profile → single owner

```text
D-07.04 (multi-profile premise)        Owner Edition (single-owner premise)
---------------------------------      --------------------------------------
ApplicationProfile 1 ── 1:1 ──> Owner  ApplicationProfile (one) ── 1:1 ──> ProfileOwnerScope
                                                                           { shareable owners
                                                                             + main model owner }
                                                                           PERMANENTLY EXCLUDES natasha
                                                    │
                        per-operation owner  ──────►│  selected by the trusted runtime
                        (the mouth/character         (session intent), validated
                         the user is talking to)     against the scope + policy
```

**Why a scope and not a single owner.** The product's memory model *is* eight partitions —
one per answering mouth (`core/learning_isolation.py:81`). A single-owner mapping to one
partition would either (a) forbid the other seven, or (b) make the UI choose an owner,
which the task forbids. The scope resolves both: the *authorization* is one fixed,
server-side, versioned set; the *selection* inside it is a routing decision made by the
application for the session the user opened (main window → `fayd_al_ruh`; a mouth window →
that mouth's owner), and it can only ever be a member of the scope.

**What this deliberately does not do.** It does not let a request name an arbitrary owner
(rejected against the scope), does not add an identity (DA-01 still seven), does not create
a "profile per character", and does not make the scope mutable at runtime (a change is a
new versioned record + audit + re-resolution).

### 3.3 Contract objects for the Owner Edition (shape only, not a schema)

```text
ApplicationProfile            (exactly one row in this edition)
  profile_id                  128-bit opaque, server-generated, never reused
  display_name                user-facing only; never an identifier
  status                      active | disabled | tombstoned
  profile_version             monotonic
  created_at / created_by     bootstrap provenance

ProfileOwnerScope             (exactly one active row per profile)
  scope_id                    opaque
  profile_id                  1:1
  owners                      ordered, closed vocabulary, drawn ONLY from
                              SHAREABLE_OWNERS + MAIN_MODEL_OWNER
  scope_revision              monotonic (CAS)
  status                      active | disabled | superseded | revoked
  default_owner               the configured main-window owner (NOT a failure fallback)
  created_at / reason / provenance

ResolvedIdentity              (one per owner-sensitive operation)
  principal_id                OS-user-backed, server-derived
  profile_id / scope_id / scope_revision
  memory_owner                a member of owners[]
  resolution_id               correlation id
  resolved_at / expires_at    operation-bounded snapshot
```

`owners` is **derived**, not hand-typed: `SHAREABLE_OWNERS + (MAIN_MODEL_OWNER,)`. A stored
scope that contains `natasha`, an unknown owner, a duplicate, or an empty set is
**invalid** and must fail closed at load (see §4.4, invariant N-3).

### 3.4 What is intentionally absent from the Owner Edition

No registration, no login, no invitation, no account switching, no user list, no
user-administration screen, no per-user settings, no tenant id, no second profile, no
profile CRUD API. The profile is created once by the installer/first-run bootstrap and is
thereafter read-only configuration.

### 3.5 `ProfileOwnerScope` — precise trust model

```text
Authenticated OS Identity → Trusted Application Profile → Authorized ProfileOwnerScope → Runtime Session Owner
```

Nine requirements, each stated so that a reviewer can decide whether an implementation
satisfies it:

| # | Requirement | Where it is anchored |
| --- | --- | --- |
| S-1 | A profile maps to a **closed, versioned set** of authorized Memory Owners — never an open set, never a pattern, never "all" | `ProfileOwnerScope.owners`, `scope_revision` |
| S-2 | The scope is **derived** from the repository's authoritative definitions: `SHAREABLE_OWNERS + (MAIN_MODEL_OWNER,)` | `core/learning_isolation.py:81`, `:86`, `:89-90` |
| S-3 | `natasha` is **structurally excluded** — not filtered at request time but absent from the derivation, and a stored scope naming her is invalid | §5 N-2/N-3 |
| S-4 | Scope updates use **versioning + compare-and-swap**: a new revision, atomic, audited; no in-place edit; a lost CAS is a denial, never a retry-with-overwrite | `scope_revision`, `scope.revision_changed` |
| S-5 | The **active session owner** is established by trusted runtime/session context: the window or mouth the user opened, resolved inside the boundary | `ResolvedIdentity.memory_owner`, §4.1 |
| S-6 | **No** UI payload, request parameter, client state, or editable configuration can *grant or expand* owner authorization — they may only *name a route*, which is validated against the closed scope | §3.1, fail-closed row `scope.owner_not_authorized` |
| S-7 | A missing, unknown, ambiguous, stale, revoked, malformed, or out-of-scope identity or owner **fails closed before any path is resolved** | §4.4 matrix |
| S-8 | **No implicit default-owner fallback**: `default_owner` is a configured routing value for the main window, never a recovery path for a failed resolution | §4.4 "Forbidden fallbacks" |
| S-9 | Session owner selection must **not become a UI owner-selection mechanism**: there is no owner control, no owner list, no owner parameter in the contract; the only selection input is the session the user opened | §3.4, §4.2 |

**S-6 and S-9 are the same rule seen from two sides** and are the adaptation's central
security property: authority is derived (S-2), state is versioned (S-4), and the wire is
inert (S-6/S-9). A configuration file can therefore *break* authorization (by being
invalid → deny) but can never *widen* it beyond the derivation in S-2.

### 3.6 The eight terms, kept distinct

The single most common source of confusion in this area is treating two of these as one.
The Owner Edition keeps all eight apart, and no term may substitute for another:

| Term | What it is | What it is **not** | Where it lives |
| --- | --- | --- | --- |
| **OS User Identity** | the operating-system account the process runs as (Windows SID / POSIX UID); the outer boundary | not an application profile, not an owner | the OS |
| **Application Principal** | the verified application subject derived server-side from the OS identity or the API token | not a display name, not a payload field | `AuthenticationPrincipal` |
| **UI actor (`ui`)** | the transport label of the interface | **never a Memory Owner**; not in `OWNERS`; not accepted by `MemorySession` | the UI boundary |
| **Application Profile** | one stable, opaque identity for "the owner of this installation" | not an owner, not a persona, not a mouth | `ApplicationProfile` |
| **ProfileOwnerScope** | the closed, versioned set of owners the profile is *authorized to address* | not a selection, not a grant at request time | `ProfileOwnerScope` |
| **Runtime Session Owner** (active session owner) | the one owner a *particular* operation acts for, chosen inside the scope by trusted runtime context | not caller-supplied, not UI-selected, not a switch | `ResolvedIdentity.memory_owner` |
| **Memory Owner** | the storage partition and policy subject (`jarvis` … `fayd_al_ruh`) | not a profile, not a principal, not a path | `core/learning_isolation.py:81` |
| **Broker / Natasha Companion Service Identity** | dedicated service identities 6 and 7 of DA-01 | design-only here; not implemented; no new identity is created | DA-01 (unchanged) |

`fayd-admin` (identity 5) is likewise design-only in this edition and is addressed by the
U-13 proposal in Appendix A.

---

## 4. Identity and authorization flow (Phase 2, continued)

### 4.1 The chain

```text
OS user session  (identity 1: the only real boundary available on a laptop)
    │  process runs as that user; token file ACL-bound to that SID/UID
    ▼
Authenticated Session  (identity 2: the application principal)
    │  GUI/CLI: in-process principal = the OS user of this process
    │  Local API: bearer token (rotatable, revocable) bound to the profile
    ▼
TrustedIdentityBoundary.resolve(principal, session_intent)
    │  loads the ONE active profile + its active scope (CAS revision)
    │  validates: profile active, scope active, revision current, intent ∈ scope
    ▼
ResolvedIdentity  (profile_id, scope_revision, memory_owner, resolution_id)
    ▼
MemorySession(resolved_identity)  →  learning_isolation.decide  →  StorageRegistry path
```

### 4.2 Entry points and their principal source

| Entry point | Principal | Resolution site | Notes |
| --- | --- | --- | --- |
| Python GUI / CLI | the OS user of the process | in-process boundary | no token, no wire owner; the session intent is the window/mouth that issued the operation |
| Local API (`127.0.0.1`) | bearer token → profile | HTTP handler, before dispatch | token is a transport credential, not an identity; it names the profile, never an owner |
| React/Tauri UI | `ui` transport actor | never resolves an owner itself | read-only, owner-free routes only; owner-scoped routes stay `blocked_by: D-07` |
| Background task | initiating `ResolvedIdentity` | revalidated before every owner-sensitive stage | a task that cannot revalidate stops |

### 4.3 Invariants (kept from contract §5.3, restated for the scope model)

1. One profile, one **active scope**, one `default_owner`; a member list that is closed and derived.
2. A memory owner is never a display name, path, filename, metadata value, UI state, or payload field.
3. `profile_id`/`scope_id` are opaque and never reused; `display_name` is never a security identifier.
4. Every owner-sensitive operation uses one immutable `ResolvedIdentity` and one `scope_revision`.
5. A revocation or scope revision change aborts a write **before commit**; long-running tasks revalidate.
6. The principal comes from trusted server-side context; a caller-supplied owner/profile claim is never authoritative.
7. **A scope may never contain `natasha`** and no mapping may point at a private owner (invariant 11, unchanged).
8. Status vocabulary is closed: `active | disabled | tombstoned` (profile), `active | disabled | superseded | revoked` (scope).

### 4.4 Fail-closed matrix (extended from contract §7)

Denial happens **before** any owner-specific path is resolved or opened.

| Condition | Decision | Audit event | Path |
| --- | --- | --- | --- |
| Authentication absent/invalid | Deny | `auth.denied` | never opened |
| Principal unverifiable (not the OS user / bad token) | Deny | `auth.principal_denied` | never opened |
| No profile record (bootstrap incomplete) | Deny | `profile.missing` | never opened |
| Profile disabled / tombstoned | Deny | `profile.disabled` / `profile.tombstoned` | never opened |
| No active scope | Deny | `scope.missing` | never opened |
| Scope invalid (contains `natasha`, unknown owner, duplicate, empty) | Deny | `scope.invalid` | never opened |
| Scope revision stale (CAS mismatch) | Deny/abort | `scope.revision_changed` | no new path; open write rolls back |
| Requested owner ∉ scope | Deny | `scope.owner_not_authorized` | never opened |
| Session bound to another profile (token/profile mismatch) | Deny | `session.profile_mismatch` | never opened |
| Token revoked / rotated | Deny | `session.revoked` | never opened |
| Private owner reached by any route | Deny | `private.denied` | never opened |
| Scope store unavailable / corrupt | Deny | `resolver.unavailable` / `scope.corrupt` | never opened |

**Forbidden fallbacks (unchanged and extended):** `fayd_al_ruh`, `default_owner`, any
caller-provided owner, any legacy ownerless store, any filename/metadata-derived owner, or
"continue without memory" after a resolution failure. `default_owner` is a *configured
routing value* for the main window — it must never be reached by a failed resolution.

### 4.5 Concurrency in a single-owner process

One profile removes the multi-tenant race, but not all of them:

- the API is threaded (`ThreadingHTTPServer`), so **resolution must be per request**, not
  one shared mutable session actor;
- a scope revision is re-checked before a durable commit (CAS), so a reset/disable that
  lands mid-request cannot commit;
- sessions at the *same* revision may coexist; sessions at *different* revisions may not
  write.

---

## 5. Natasha privacy invariants (Phase 3)

Natasha's privacy is treated here as an **independent invariant**, not a D-07 restriction
that acceptance could lift.

| # | Invariant | How the Owner Edition enforces it |
| --- | --- | --- |
| N-1 | `PRIVATE_OWNERS={natasha}` unchanged | `core/learning_isolation.py:86` is not touched by this proposal |
| N-2 | Her memory/exchanges never reach the owner workspace | the authorized scope is derived from `SHAREABLE_OWNERS + MAIN_MODEL_OWNER`; `natasha` is structurally absent |
| N-3 | A stored scope naming `natasha` is invalid | validation rejects the record at load and denies (`scope.invalid`) — a hand-edited config cannot widen access |
| N-4 | D-07 acceptance grants no access | acceptance changes no capability and no scope; U-14's DENY stands |
| N-5 | No generic owner mapping may bypass her boundary | `require_private_authority` remains the only door; a profile mapping is not a capability |
| N-6 | Her identity/storage/access rules/service boundary are unchanged | no change to `core/learning_isolation.py`, her stores, or her service (which remains design-only) |

**Existing enforcement that already satisfies N-2/N-5 (application level):** `decide`
denies the main model and every other character; `require_private_authority` demands a
matching, unrevoked, unexpired capability; the Local API mints with
`allowed_private_actors=()`; starting the API as Natasha is refused; private audit details
are redacted (contract §11.1, E-12–E-19).

**Limitation, stated plainly:** this is Python composition, not an OS process boundary.
Hostile in-process code is outside the supported threat model (`PHASE_5A_R5_01`, §1), and
no Windows Companion service exists to provide a real boundary. The Owner Edition does not
claim otherwise.

### 5.1 The five statements a reviewer must be able to verify

Stated separately because each one can fail independently:

| # | Statement | Why it is separately testable |
| --- | --- | --- |
| N-7 | `natasha` is **never a valid member** of `ProfileOwnerScope` | the derivation (S-2) cannot produce her; adding her by hand is a validation error, not a policy preference |
| N-8 | Any scope containing `natasha` is **rejected during validation** | a stored/loaded scope is validated before use (`scope.invalid`), so the record itself is inadmissible |
| N-9 | **Editing a local configuration file cannot bypass this restriction** | the validator runs on load; a hand-edited file produces a denial, never an access — the same rule as configuration-cannot-widen (S-6) |
| N-10 | Owner Edition authorization **never exposes** Natasha's private memory or exchanges | her stores are reachable only through `require_private_authority`; a scope is not a capability and cannot mint one |
| N-11 | D-07 acceptance **does not grant access** to Natasha's private storage | acceptance changes no capability, no scope derivation, and no policy (U-14 DENY stands) |

**No Natasha identity, storage, service, or permission implementation is authorized by this
document or by the D-07 Owner Edition proposals.** Nothing in Appendix A touches her.

---

## 6. D-07.03 proposal reconciliation (Phase 2, required)

The task requires judging which D-07.03/04 details remain appropriate and which need
revision. Each item below is an **assessment**, and the disposition column is the
*proposal* — not a decision.

| Decision | D-07.04 selection | Owner Edition disposition | Reasoning |
| --- | --- | --- | --- |
| U-01 profile model | Local Application Profile, distinct from principal/owner/persona/transport | **KEEP** | the separation is exactly what prevents the current actor→owner collapse |
| U-02 strict 1:1 profile↔owner | 1:1, no sharing, no reassignment | **REVISE (governance)** | eight owners exist; 1:1 would authorize one partition or force the UI to choose → replaced by 1:1 profile→**scope** |
| U-03 opaque 128-bit id, no reuse, tombstone | selected | **KEEP** | display names are editable; an opaque id is the only stable key |
| U-04 `fayd-admin` proposes, distinct approver approves, no self-approval | conditional on DA | **REVISE / DESCOPE (governance)** | a single-owner install has no second human; propose bootstrap-time creation with an explicit recorded consent + impact statement instead of a second-approver workflow, and record the lost separation of duties as residual risk |
| U-05 reassignment disabled | selected | **KEEP (with simplification)** | reassignment has no meaning with one profile; a scope change is a versioned scope revision, not a reassignment |
| U-06 versioned SQLite store, atomic/CAS/corruption-deny/backup/audit outbox | selected | **KEEP the guarantees, REVISE the shape** | one profile + one scope is a single versioned document; the atomicity/CAS/backup/corruption rules are the load-bearing part, SQLite is an implementation detail |
| U-07 OS/Broker-backed trusted identity; bearer insufficient long-term | conditional on DA | **KEEP the target, REVISE the interim** | Owner Edition's real principal is the **OS user** of the process; the bearer token is a rotatable API transport bound to the profile; Broker deferred |
| U-08 8 h session / 30 min idle / 30 d token, rotation, revocation, revalidation | selected | **PARTIALLY REVISE (governance)** | keep rotation/revocation/revalidation; the 8 h/30 min timers are meaningful for the HTTP API but add no security to a GUI already bounded by the OS session — propose applying them to the API only |
| U-09 immutable snapshot; revision/token/revocation generations; revalidate before writes | selected | **KEEP** | this is what makes a late revocation safe; cheap under one profile |
| U-10 soft tombstone; no id reuse; separate retention scopes; integrity-preserving backup | selected | **KEEP**; retention periods still a governance decision | unchanged, and simpler with one profile |
| U-11 no auto-attribution; quarantine; no bulk migration; D-05/D-09 exactly | conditional | **KEEP** | legacy data must never be silently attributed to the single owner |
| U-12 Windows SID + ACL + service identities + Named Pipe DACL + negative tests | conditional on DA + Windows evidence | **SPLIT: KEEP SID/ACL, DESCOPE Named Pipe (governance)** | a Named Pipe DACL protects a Broker/Companion service that this edition does not ship; keeping it as a *future* requirement while descoping it *now* must be an explicit decision, not an omission |
| U-13 separate administrative authentication + re-auth + no implicit elevation | conditional on DA | **DESCOPE (governance)** with the "no implicit elevation" rule retained | there is no administrative principal in a single-owner build; inventing one would contradict the product |
| U-14 DENY exceptional Natasha authority; no eighth identity | deny selected | **KEEP — unchanged and non-negotiable** | her privacy is independent of D-07 |
| U-15 separate append-only security audit; allow fails closed; deny returns with alert | conditional on retention governance | **KEEP**; retention periods still a governance decision | the audit vocabulary must gain scope/revision/denial events |

**Numeric values that must not be accepted by default:** the 8 h/30 min/30 d trio (U-08)
and the "128-bit" id (U-03) are *reasonable* but are policy choices. 128 bits is fine; the
timers need an explicit Owner Edition decision, and "no numeric value is accepted merely
because D-07.03 proposed it" is recorded here.

### 6.2 U-04 — single-owner bootstrap: the residual risk, stated honestly

U-04 selected a four-eyes rule: `fayd-admin` proposes, a **distinct** Owner/Group approves,
no self-approval, and an immutable approval record. **A single-owner installation cannot
satisfy that rule**, and this review does not pretend otherwise.

- **A single human owner cannot provide independent human approval and execution.** The
  same person who runs the installer also owns the machine, the configuration, and the data
  directory. Any "approval" they give is self-approval by definition.
- **Bootstrap approval is therefore a constrained single-owner exception**, not equivalent
  to two-person separation of duties. It must never be described as such in a governance
  record, a UI string, or a release note.
- **Compensating safeguards**, each of which reduces but does not remove the risk:
  1. an **append-only audit record** created at bootstrap (`bootstrap.created`) carrying the
     derived scope, the consent statement, the build identifier, and a timestamp;
  2. **OS-level protection** of the profile/scope record and the data root (ACL to the
     owner's SID; POSIX 0600) so another local account cannot rewrite the scope;
  3. **explicit approval evidence**: the consent is recorded as data, and the exact scope
     that was authorized is reproducible from the audit record;
  4. **recoverability controls**: the scope is re-derivable from `SHAREABLE_OWNERS +
     MAIN_MODEL_OWNER`, a corrupt record denies rather than guesses, and a mis-bootstrap is
     recoverable by re-creating the record (new revision) with an audit trail.
- **The residual risk remains and must be accepted through the proper governance process.**
  Specifically: an owner who is determined to widen their own access can edit the
  application configuration as that same OS user; the boundary (S-6/N-9) guarantees the
  edit cannot *silently* succeed — the scope is validated against the derivation and a
  `natasha` or unknown owner is refused — but it cannot make a self-approval into a second
  opinion.
- **Audit logging alone does not eliminate the conflict of interest.** It makes a change
  *visible and attributable*; it does not make it *independently authorized*. Any statement
  that "audit makes it equivalent" is false and must not appear in the acceptance record.

What U-04-revised would still get right: no silent widening (validated derivation), no
invisible change (append-only audit), no unauditable state (the authorized scope is
recorded, not inferred), and no privilege escalation across identities (the bootstrap does
not create `fayd-admin`, does not mint a Natasha capability, and does not add an eighth
identity).

---

## 7. U-01–U-15 and RI-04 disposition (Phase 1.5, Phase 4 support)

### 7.1 U-01 – U-15

| ID | Today | After this proposal | Still needs |
| --- | --- | --- | --- |
| U-01 | selected | kept | — |
| U-02 | selected 1:1 | **amendment proposed** (scope) | DA (architecture departure from an approved selection) |
| U-03 | selected | kept | implementation evidence |
| U-04 | conditional (DA) | **amendment proposed** (bootstrap consent, no second approver) | DA |
| U-05 | selected | kept, simplified | — |
| U-06 | selected | kept (guarantees), shape revised | schema authorization (unchanged) |
| U-07 | conditional (DA) | OS-user-backed interim + token as transport | DA (identity source) |
| U-08 | selected | API-only timers | governance confirmation |
| U-09 | selected | kept | implementation evidence |
| U-10 | selected | kept | retention periods (governance) |
| U-11 | conditional | kept | D-05/D-09 sequencing (unchanged) |
| U-12 | conditional | SID/ACL kept; Named Pipe descoped | DA + Windows evidence |
| U-13 | conditional | descoped | DA (explicit descope) |
| U-14 | **DENY selected** | **unchanged** | — |
| U-15 | conditional | kept | retention governance + implementation |

### 7.2 RI-04 (recorded, not resolved by this review)

RI-04: the knowledge-learning path writes claims through `KnowledgeIntegrator.integrate(...)`
without an owner check on the graph itself, so a private persona can write shared graph
content (`core/knowledge_learning.py:143-170`, `:279-338`; M.15A, `docs/memory/PHASE_3M_15A_REFERENCE_VALIDATION.md:218-225`; reproduced in `PHASE_3M_16D_GRAPH_OWNERSHIP_DECISIONS.md:190-192`).

**Owner Edition impact:** none of the D-07 work closes RI-04. It is a *graph write-boundary*
gap (D-01/D-03 territory), and it is **out of scope** for this review. It stays open, and
it must not be reported as fixed because a profile boundary exists: a profile boundary
answers "which owner may act", not "which partition may this write reach".

---

## 8. W-01 – W-10 evidence matrix (Phase 4)

**A read-only Windows assessment has now been performed** and is filed at
`docs/architecture/D07_WINDOWS_SECURITY_EVIDENCE_ASSESSMENT_W01_W10.md`
(status `COMPLETED WITH LIMITATIONS`). It ran in a **sandbox** context, inspected the
*session* token rather than the token **file**, and executed no deny test — so it moves
W-01 to "initial" and leaves W-02/W-03 open (with finding F-1: inherited sandbox read access
on `data/…`). The CI test job is Ubuntu-only; the Windows job builds a portable bundle and
runs `paths`, `demo`, `selfcheck` — it does not run the identity/API tests (contract §14.1,
E-23). Linux/container results are **not** evidence of Windows security.

| ID | Objective | Evidence available today | Status |
| --- | --- | --- | --- |
| W-01 | SID + process identity, elevation | **initial Windows observation** (identity, auth type, impersonation level, elevation attributes) — from a *sandbox* session, not the app's own process (`docs/architecture/D07_WINDOWS_SECURITY_EVIDENCE_ASSESSMENT_W01_W10.md`) | **PARTIALLY VERIFIED (Windows, initial)** |
| W-02 | Token-file ACL positive | none — the assessment inspected the *session token*, not the token **file** | **MISSING** |
| W-03 | Token-file ACL negative | none — no deny test; the assessment recorded inherited sandbox read access on `data/…` (finding F-1) | **MISSING + F-1 exposure** |
| W-04 | Service identity / logon | none (no service implemented) | **MISSING** (and not applicable until a service exists) |
| W-05 | Named Pipe DACL | none (no Named Pipe implemented) | **MISSING** — becomes **NOT APPLICABLE** only if U-12's Pipe requirement is formally descoped for this edition |
| W-06 | Impersonation boundary | none | **MISSING** |
| W-07 | Service-to-service authorization | none (no Broker/Companion) | **MISSING** — same descope condition as W-05 |
| W-08 | Failure and recovery | Linux tests only; no default-owner fallback is asserted in code review | **PARTIALLY VERIFIED (Linux only)** |
| W-09 | Audit + event integrity | append-only audit exists (`core/learning_audit.py`), no Windows ACL/tamper test | **PARTIALLY VERIFIED (Linux only)** |
| W-10 | Revocation + session race | token rotation restarts the service (Linux tests); no Windows race test | **PARTIALLY VERIFIED (Linux only)** |

**Rule applied:** a row is not marked VERIFIED on the strength of a Linux run. W-08/W-09/W-10
are "PARTIALLY VERIFIED (Linux only)" and must not be read as Windows acceptance.

---

## 9. Acceptance criteria and outstanding blockers (Phase 4)

### 9.1 Matrix

| # | Criterion | Status | Evidence / why |
| --- | --- | --- | --- |
| 1 | OS identity verification | **PARTIALLY VERIFIED** | Linux: the process runs as the OS user and the token file is 0600 (E-20). The application does not *verify* the SID/UID, and Windows SID/ACL is unverified → W-01–W-03 MISSING |
| 2 | Trusted profile→owner resolution | **MISSING** | no profile, no resolver, no scope record exists (grep empty; contract §2.3) |
| 3 | UI-supplied owner forgery rejection | **PARTIALLY VERIFIED** | today: spoofed headers ignored, query actors rejected, body `owner` is a target and writes are self-only (`PHASE_5A_R5_02` §2–3; `api/server.py:415-420`). Under the scope model the equivalent tests do not exist yet |
| 4 | Unknown / ambiguous profile rejection | **MISSING** | no profile concept; the deny paths in §4.4 are specification only |
| 5 | Revocation and stale-session handling | **PARTIALLY VERIFIED** | token rotation/restart revokes (Linux tests); no per-profile revocation, no scope revision, no stale-session denial (D07-G05) |
| 6 | Concurrent-session behaviour | **PARTIALLY VERIFIED** | one shared `MemorySession` under `ThreadingHTTPServer` (E-05/E-06) — safe only because there is one actor; per-request resolution is unimplemented |
| 7 | Profile/owner switching attempts | **VERIFIED (current design)** | a Romance persona switch is prompt-only and does not change the actor (`gui/romance.py:529-556`; contract §4.4); an API body `owner` cannot switch the actor (`MemorySession._require_own`). Must be re-tested under the scope model |
| 8 | Service / Broker authorization boundaries | **PARTIALLY VERIFIED** | application-level capability boundary PASS for the supported threat model (`PHASE_5A_R5_01`); hostile in-process Python explicitly out of scope; Broker/Companion/`fayd-admin` **MISSING** (B-02, B-03, B-11) |
| 9 | Windows SID / ACL / Named Pipe | **MISSING** | W-01–W-10 not executed; no Windows identity test in CI |
| 10 | Natasha isolation (normal + exceptional) | **PARTIALLY VERIFIED** | normal: `decide` denies, capability guard, API cannot mint, API refuses to start as Natasha, audit redaction (verified, Linux). Exceptional: no OS service boundary exists; U-14 DENY stands. Adding a scope **strengthens** this (N-3) |

### 9.2 Evidence requiring an independent reviewer

Per contract §16.1 item 4, an independent reviewer must assess (and this review cannot):

1. that the scope model does not silently widen U-02 beyond an approved mapping rule;
2. that the bootstrapped profile creation (U-04 revision) does not create an
   unreviewed privilege path;
3. that `natasha`'s exclusion is structural rather than a runtime check that could regress;
4. that the fail-closed matrix is implemented **before** path resolution, not after;
5. the Windows evidence (W-01–W-10) once produced.

### 9.3 Outstanding blockers

| Blocker | Type | Blocks |
| --- | --- | --- |
| U-02 scope amendment | **decided** — approved 2026-12-29 (approval record §3.1) | — |
| U-04 bootstrap without a second approver | **decided** — approved, residual risk retained (§3.2) | — |
| U-07 interim principal = OS user, token as transport | **decided** — approved as architecture (§3.3); W-01–W-03 still owed | Windows claim |
| U-12 Named Pipe descope; U-13 admin descope | **decided** — approved (§3.5, §3.6) | — |
| U-08 timer scope (API-only) | **decided** — approved 2026-12-29 (approval record §3.4) | — |
| Windows SID/ACL evidence (W-01–W-03) | evidence | Windows acceptance |
| Independent identity/authorization review | evidence | D-07 acceptance |
| B-09 (app-profile mapping) | blocker register | release gate |
| U-10/U-15 retention periods | governance | audit implementation |
| RI-04 graph write boundary | separate design | unaffected, still open |

---

## 10. Recommended next steps

1. **Done — the six governance items are approved** (U-02, U-04, U-07, U-08 scope, U-12
   descope, U-13 descope) by the owner on 2026-12-29; see
   [`docs/architecture/PHASE_3M_16F_D07_OWNER_EDITION_APPROVAL.md`](docs/architecture/PHASE_3M_16F_D07_OWNER_EDITION_APPROVAL.md).
   Approval is design-only and authorizes no implementation.
2. **Done — the stale baseline statement** (UI "not-connected") is corrected by A.7.
3. **Commission an independent identity/authorization review** of the approved package
   (`D-07_OWNER_EDITION_INDEPENDENT_REVIEW_PACKAGE.md`).
4. **Only after review and Windows evidence**, authorize the implementation slice in this
   order: profile+scope record → boundary → fail-closed wiring → API per-request resolution →
   audit events → tests (T-01–T-40 subset relevant to one profile).
5. **Produce Windows evidence** (W-01–W-03 first) on a real Windows 11 host before any
   Windows claim.
6. **Leave RI-04, D-05 quarantine, D-09 staged compatibility, and Natasha untouched** —
   they are separate designs and separate authorizations.

**No implementation is authorized by this document.** No resolver, mapping, schema,
migration, permission, service, token, or Natasha change was made.

---

## 11. Confirmation of non-modification

| Constraint | Status |
| --- | --- |
| Governance records | **unmodified** — no D-07/D-0x/U-/W-/RI- text was edited; the only amendment is Appendix A, clearly marked *proposed, not applied* |
| Git repository | **unmodified** — no tracked file changed; no commit; this report is left **untracked** |
| Resolver / mapping / schema / migrations | **none created** |
| Runtime permissions / authorization | **unchanged** |
| Configuration / Memory / Exchanges features | **not enabled** |
| Local API / token provisioning | **not started, not provisioned** |
| Natasha / her storage / `data/romance/romance.db` | **untouched** (not opened for writing) |
| Secrets / tokens | **none printed or read into this report** |
| Paid AI calls / provider changes | **none** |
| Unrelated security work | **none** |

The only artifact of the *review* phase was this file, `D-07_OWNER_EDITION_ADAPTATION_REVIEW.md`,
at the repository root; it and the review package are committed together on the
`d07-owner-edition-governance` branch, and no code was touched.

---

## Appendix A — APPROVED GOVERNANCE AMENDMENTS (OWNER-DECIDED 2026-12-29)

> **Status: `APPROVED — OWNER EDITION GOVERNANCE (DESIGN ONLY)`.** The project owner
> explicitly approved A.1–A.7 on 2026-12-29 (recorded in
> [`docs/architecture/PHASE_3M_16F_D07_OWNER_EDITION_APPROVAL.md`](docs/architecture/PHASE_3M_16F_D07_OWNER_EDITION_APPROVAL.md)).
> No historical record was edited; every proposal remains traceable to its original
> U-decision ID. Approval is **design-only**: it does not accept D-07, does not replace the
> independent review, does not supply Windows evidence, and does not authorize
> implementation.
>
> **Classification vocabulary** (each proposal carries exactly one):
>
> | Classification | Meaning |
> | --- | --- |
> | `MODIFIES` | changes what the original decision selected |
> | `NARROWS` | keeps the decision but reduces the surface it applies to in this edition |
> | `EDITION-SPECIFIC EXCEPTION` | applies a constrained substitute that only this edition may use, with named residual risk |

### A.1 U-02 — `ProfileOwnerScope` replaces the single-owner mapping

| Field | Content |
| --- | --- |
| Original decision | U-02: strict 1:1 — one active owner per profile, one active profile per owner, no sharing, no reassignment initially (`PHASE_3M_16F_D07_DECISION_RECORD.md` §2) |
| Classification | **`MODIFIES`** |
| Status | `APPROVED — OWNER EDITION GOVERNANCE (DESIGN ONLY)` |
| Traceability | U-02 → Appendix A.1 → contract §6.1 |

**Proposal.** One `ApplicationProfile` maps **1:1 to one active `ProfileOwnerScope`** — a
closed, versioned set drawn only from `SHAREABLE_OWNERS + (MAIN_MODEL_OWNER,)` and
permanently excluding `natasha`. The per-operation `ResolvedIdentity.memory_owner` is
selected **inside** that scope by trusted runtime context (the window or mouth the user
opened); a request-supplied owner is validated against the scope and never trusted. A scope
change is a new revision with CAS + audit, never an in-place edit. Reassignment stays
disabled, and owner *sharing* remains prohibited because there is still exactly one profile.

**Rationale.** The application has eight Memory Owners (`core/learning_isolation.py:81`) and
a session binds to one at a time. Strict 1:1 as written would authorize a single partition
(b) and break the character architecture, or force the UI to choose an owner (forbidden by
S-6/S-9). The change preserves what U-02 was protecting — one profile, no sharing, no
reassignment, no ambiguous mapping — while making the authorized set explicit and derived.

**Implications.** The mapping record becomes a scope record (S-1…S-9, §3.5). The cardinality
invariant becomes "one active *scope* per profile"; the per-owner cardinality rule is
unchanged in spirit (a scope is a set, not a share). `default_owner` must be declared as a
routing value, never a fallback (S-8).

**Residual risk.** An implementation could treat the scope as a UI-populated list. That is
prevented by S-2 (derivation) and S-6 (configuration cannot widen), and must be tested
(T-10/T-11 equivalents plus an out-of-scope denial).

**Required evidence.** Derivation test (scope == `SHAREABLE_OWNERS + MAIN_MODEL_OWNER`);
`natasha`-in-scope rejection; out-of-scope owner denial with path untouched; CAS conflict
(T-25); stale revision (T-15).

### A.2 U-04 — single-owner bootstrap approval

| Field | Content |
| --- | --- |
| Original decision | U-04: `fayd-admin` proposes; a **distinct** Owner/Group approves; no self-approval; immutable `ApprovalRecord` bound to the exact profile/owner/binding/revision/principal/authority/time/correlation |
| Classification | **`EDITION-SPECIFIC EXCEPTION`** |
| Status | `APPROVED — OWNER EDITION GOVERNANCE (DESIGN ONLY)` |
| Traceability | U-04 → Appendix A.2 → §6.2 (residual risk) |

**Proposal.** Because a single-owner installation has no second human, the profile and its
scope are created once by an explicit **bootstrap** at installation/first run, recorded as
an immutable `bootstrap.created` audit record carrying the consent statement, the derived
scope, the build identifier, the operator, and a timestamp. The four-eyes workflow is not
applied in this edition. Any later scope change is a new audited revision, and the
`fayd-admin` identity remains unused and uncreated.

**Rationale.** Four-eyes requires two people; inventing a synthetic approver (a second
account, a signed file, or an automated "approver") would be theater, not separation of
duties. The honest options are "no D-07 mapping in this edition" or "a constrained
bootstrap with recorded residual risk"; the latter is proposed.

**Implications.** U-04's separation-of-duties property is **not** met by this edition. The
approval evidence becomes a self-declared consent record with full audit. If a second
principal is ever added, the four-eyes rule must be restored before that principal exists.

**Residual risk.** Documented in §6.2: self-approval by construction; audit makes changes
visible and attributable but **not** independently authorized; an owner determined to widen
access can edit configuration as the same OS user — the boundary guarantees the edit cannot
*silently* succeed (S-6/N-9) but cannot create a second opinion.

**Required evidence.** `bootstrap.created` audit record with the derived scope and consent;
recoverability test (corrupt scope → deny → re-bootstrap with new revision); a negative test
that a post-bootstrap hand-edit cannot widen the scope; T-32 (self-approval) re-expressed as
"a bootstrap cannot approve a later privileged change".

### A.3 U-07 — OS identity as the trust basis; token as transport

| Field | Content |
| --- | --- |
| Original decision | U-07: OS/Broker-backed trusted identity target; a bearer secret is insufficient long-term for multiple profiles; a transitional token must be explicitly scoped, limited, revocable, protected |
| Classification | **`MODIFIES`** (interim identity source) with the Broker element **`NARROWS`/deferred** |
| Status | `APPROVED — OWNER EDITION GOVERNANCE (DESIGN ONLY)` |
| Traceability | U-07 → Appendix A.3 → §4.1/§4.2 |

**Proposal.** The trusted local identity basis is the **authenticated OS identity** of the
process (Windows SID / POSIX UID) — the only boundary a single-owner desktop actually
enforces. The Local API bearer token is a **renewable, revocable transport credential bound
to the one profile**, not an independent identity: it names the profile, never an owner,
and it cannot outlive the profile/scope it references. The Broker remains the long-term
target and is deferred (U-12 partial deferral).

**Rationale.** With one profile there is no "multiple profiles" problem for the bearer
secret to solve, but there *is* a transport problem for the HTTP API. Treating the token as
transport removes the temptation to make it an identity, and puts the real authority where
it belongs: the OS account.

**Implications.** On Windows, this proposal is **conditional on W-01/W-02 evidence** — no
SID verification exists yet, so the OS-identity basis is *claimed*, not proven. On Linux the
basis is the process UID plus 0600 stores. Token rotation revokes at cutover; a token never
carries owner authority.

**Residual risk.** Same-OS-user processes can read the token (D07-G13, unchanged). On
Windows the ACL is unvalidated (`api/authentication.py:303-312` is a no-op). No DPAPI/
keychain storage in this edition.

**Required evidence.** W-01 (SID + elevation), W-02 (ACL positive), W-03 (ACL negative);
T-05 (untrusted issuer), T-27 (rotation during an active request), T-40 (same profile ID
from two OS users).

### A.4 U-08 — the session/token timers apply to Local API sessions only

| Field | Content |
| --- | --- |
| Original decision | U-08: session max 8 h, idle 30 min, token max 30 d; rotation/revocation; revalidation at boundaries; no write after revocation |
| Classification | **`NARROWS`** |
| Status | `APPROVED — OWNER EDITION GOVERNANCE (DESIGN ONLY)` |
| Traceability | U-08 → Appendix A.4 → contract §8.3 |

**Proposal.** The 8-hour absolute limit and the 30-minute idle limit apply to **Local API
sessions only**. The local desktop session (GUI/CLI) is **not** given an independent timer,
because it is already bounded by the OS user session: a locked or logged-out account ends
the process, and a timer inside the app adds friction without adding a boundary. Token
rotation, revocation, revalidation before writes, and "no write after revocation" are
retained everywhere.

**Rationale.** A timer is a mitigation for a credential that can be used *away* from the
user's session. A GUI process running as the OS user is not that. Applying 30-minute idle
expiry to a desktop would log the owner out of their own machine's application every half
hour for no security gain.

**Implications.** The fail-closed matrix keeps `session.expired` for API sessions; the
desktop path has no expiry event (it has resolution, revision, and revocation). A reviewer
must confirm that the desktop path still revalidates the scope revision before a durable
commit.

**Residual risk.** A desktop process left unlocked on an unattended machine keeps its
authority for as long as the OS session lives. That is the OS's own lock-screen policy, and
it is recorded here rather than papered over with an in-app timer.

**Required evidence.** API idle/absolute expiry tests (T-06); revision revalidation before
commit on the desktop path; T-07/T-12 (revocation, no write after revocation).

### A.5 U-12 — retain SID/ACL, defer the Named Pipe to the Broker phase

| Field | Content |
| --- | --- |
| Original decision | U-12: Windows verified SID, explicit ACL, dedicated service identities where approved, **Named Pipe DACL**, explicit local/remote behavior, impersonation boundaries, negative tests |
| Classification | **`NARROWS`** |
| Status | `APPROVED — OWNER EDITION GOVERNANCE (DESIGN ONLY)` |
| Traceability | U-12 → Appendix A.5 → contract §14.2 |

**Proposal.** **Keep** the Windows SID and explicit-ACL requirements for the token file and
the approved data root, and keep the impersonation-boundary and negative-test requirements
(W-01, W-02, W-03, W-06). **Defer** the Named Pipe DACL, the service-identity rows
(W-04/W-05/W-07) and their evidence to the **Broker phase**, because they protect a local
IPC service this edition does not ship. Deferral is a recorded decision, not an omission:
the items stay in W-01–W-10 and are re-activated with the Broker.

**Rationale.** A Named Pipe DACL on a pipe that does not exist cannot be tested or
violated. Keeping the requirement while shipping no service invites a "not applicable"
claim without a decision; deferring it explicitly keeps the register honest.

**Implications.** Windows acceptance for this edition rests on file/directory ACLs and SID
verification, and **not** on IPC isolation. No claim of service isolation may be made.
W-05/W-07 are `MISSING — DEFERRED (Broker phase)`, not `NOT APPLICABLE`.

**Residual risk.** If a Broker or Companion service is added before the deferral is lifted,
the edition would ship an IPC endpoint with no DACL requirement in force. The deferral must
therefore be time-boxed to "no local IPC service exists".

**Required evidence.** W-01–W-03, W-06 executed on Windows; a register entry recording the
deferral and its re-activation condition.

### A.6 U-13 — drop the administrative-principal concept from this edition

| Field | Content |
| --- | --- |
| Original decision | U-13: separate administrative authentication; re-authentication for sensitive actions; explicit scope; audit; no implicit elevation from UI visibility or ordinary identity |
| Classification | **`EDITION-SPECIFIC EXCEPTION`** |
| Status | `APPROVED — OWNER EDITION GOVERNANCE (DESIGN ONLY)` |
| Traceability | U-13 → Appendix A.6 → §7.1 |

**Proposal.** This edition **ships no administrative principal**: no `fayd-admin`
authentication, no admin re-authentication flow, and no administrative UI. The *rule* that
survives is the important one — **UI visibility is never authorization** — and it applies
unchanged to every owner-sensitive operation. The historical U-13 decision text is retained
verbatim in the register; nothing is deleted and no claim is made about future editions.

**Rationale.** A single owner is the administrator of their own machine; inventing a second
privileged principal inside a single-user app would create a privilege boundary with no
distinct human behind it — exactly the "identity that exists only to be bypassed" failure.
Dropping the concept is more honest than simulating it.

**Implications.** Privileged operations (profile reset, scope revision, backup/restore) run
as the owner principal, are audited, and require an explicit confirmation in the UI. A
future edition that adds a second principal must restore U-13 in full.

**Residual risk.** No re-authentication challenge protects a sensitive action against an
attacker who already has the unlocked session; that risk is the OS lock-screen policy's, and
it is recorded as accepted-by-default for this edition.

**Required evidence.** An audit record per privileged action; a negative test that hiding or
showing a control changes nothing (visibility-is-not-authorization); an explicit statement
in the acceptance record that no admin principal exists.

### A.7 Proposed clarification — the read-only UI baseline (`§2.4` correction)

| Field | Content |
| --- | --- |
| Original record | contract §2.1 flow map and E-21: *"React/Tauri UI → `UI_BACKEND_STATUS = "not-connected"`"* |
| Classification | **`EDITION-SPECIFIC CLARIFICATION`** (a correction of a stale observation, not a decision change) |
| Status | `APPROVED — OWNER EDITION GOVERNANCE (DESIGN ONLY)` |

**Proposed wording.**

> The React/Tauri UI is connected to a **limited set of fixed, read-only routes that do not
> establish owner authorization** (`R7-A0.03`, `R7-A0.04`; verified in
> `ui/src/lib/backend/status.ts` and `api/desktop_workspaces.py`). Every **owner-scoped**
> operation remains **blocked by D-07** and is reported `blocked_by: "D-07"`; none is
> simulated. **Read-only connectivity is not completion of D-07.** Configuration, Memory,
> and Exchanges remain **unavailable** until D-07 is accepted and implemented through
> separately authorized work.

**Why it matters.** "Connected" is now a true statement about six fixed read models and a
false statement about D-07. Leaving the old text in place creates a worse error than the
drift itself: a future reader could treat the new connectivity as progress toward D-07
acceptance.

**Preservation.** The original §2.1/E-21 text stays in the contract as historical record;
the clarification is additive and labelled edition-specific.

### A.8 Traceability matrix

Every proposal, its original record, and its status — the table a reviewer signs against:

| Proposal | Original ID | Original record (preserved, unedited) | Classification | Status | Blocks |
| --- | --- | --- | --- | --- | --- |
| A.1 | U-02 | decision record §2 (U-02 row) | `MODIFIES` | `APPROVED — OWNER EDITION GOVERNANCE (DESIGN ONLY)` | any resolver work |
| A.2 | U-04 | decision record §2 (U-04 row), §3 | `EDITION-SPECIFIC EXCEPTION` | `APPROVED — OWNER EDITION GOVERNANCE (DESIGN ONLY)` | profile/scope creation |
| A.3 | U-07 | decision record §2 (U-07 row) | `MODIFIES` (+ Broker `NARROWS`) | `APPROVED — OWNER EDITION GOVERNANCE (DESIGN ONLY)` | principal source |
| A.4 | U-08 | decision record §2 (U-08 row) | `NARROWS` | `APPROVED — OWNER EDITION GOVERNANCE (DESIGN ONLY)` | session model |
| A.5 | U-12 | decision record §2 (U-12 row); contract §14.2 | `NARROWS` | `APPROVED — OWNER EDITION GOVERNANCE (DESIGN ONLY)` | Windows scope |
| A.6 | U-13 | decision record §2 (U-13 row) | `EDITION-SPECIFIC EXCEPTION` | `APPROVED — OWNER EDITION GOVERNANCE (DESIGN ONLY)` | admin scope |
| A.7 | §2.1 / E-21 | contract §2.1, §3 E-21 | `EDITION-SPECIFIC CLARIFICATION` | `APPROVED — OWNER EDITION GOVERNANCE (DESIGN ONLY)` | — |

**Status discipline.** `APPROVED — OWNER EDITION GOVERNANCE (DESIGN ONLY)` means exactly
one thing: *the owner decided the adapted design for this edition*. It does **not** mean
D-07 is accepted, that the independent review happened, that Windows controls were verified,
or that implementation may start — and an implementation that relied on this status alone
would still be unauthorized.

### A.9 What these proposals explicitly do **not** change

- **U-01, U-03, U-05, U-06, U-09, U-10, U-11, U-14, U-15** — untouched by Appendix A.
- **U-14's DENY** and the seven DA-01 identities — unchanged; no eighth identity.
- **Natasha** — no identity, storage, service, or permission change (N-1…N-11).
- **D-01…D-09, DA-01…DA-10** — no reinterpretation.
- **D-07 status** — remains `DESIGN PROPOSED — ACCEPTANCE PENDING`.
- **RI-04** — still open, still a graph write-boundary problem, not solved by a profile
  boundary.
- **Any implementation** — none is authorized by approving a design.

---

## 12. Final status

```
OWNER EDITION GOVERNANCE DECISIONS APPROVED — INDEPENDENT REVIEW PERFORMED (INSUFFICIENT EVIDENCE)
```

**Progression recorded, not overwritten:**

| Phase | Status |
| --- | --- |
| D-07 adaptation review | `OWNER EDITION ADAPTATION PROPOSED — ACCEPTANCE PENDING` |
| Governance proposals recorded | `OWNER EDITION GOVERNANCE PROPOSALS RECORDED — INDEPENDENT REVIEW PENDING` |
| Owner approval (2026-12-29) | **`OWNER EDITION GOVERNANCE DECISIONS APPROVED — INDEPENDENT REVIEW PENDING`** |
| **Independent review performed (2026-12-29)** | **`OWNER EDITION GOVERNANCE DECISIONS APPROVED — INDEPENDENT REVIEW PERFORMED (INSUFFICIENT EVIDENCE)`** — verdict `INSUFFICIENT EVIDENCE`; appointment owner-certified |
| D-07 itself (unchanged) | **`DESIGN PROPOSED — ACCEPTANCE PENDING`** |

Six proposals (A.1–A.6) and one clarification (A.7) are **approved Owner Edition
governance (design only)**, each traceable to its original decision. The independent review
package is
[`D-07_OWNER_EDITION_INDEPENDENT_REVIEW_PACKAGE.md`](D-07_OWNER_EDITION_INDEPENDENT_REVIEW_PACKAGE.md);
the reviewer's appointment is owner-certified
([`docs/architecture/D07_OWNER_CERTIFICATION_OF_REVIEWER_APPOINTMENT.md`](docs/architecture/D07_OWNER_CERTIFICATION_OF_REVIEWER_APPOINTMENT.md)), the review's
verdict is `INSUFFICIENT EVIDENCE`, and no reviewer name, signature, or approval is
fabricated in this repository.

