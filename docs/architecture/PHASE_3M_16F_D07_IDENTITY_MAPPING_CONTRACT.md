# Phase 3-M.16F — D-07 Application Profile to Memory Owner

## Trusted Identity Contract — Revision 3 (D-07.04 owner-directed selections)

**Status:** **DESIGN PROPOSED — ACCEPTANCE PENDING.**
**Phase:** D-07.04 revised draft, following D-07.01, D-07.02 internal review, and
D-07.03 owner decision package.
**Baseline:** `main` @ `d0d3f7e2fcaddafe8823846a290448b9185c8164` (D-07.03 merged).
**Supersedes:** the D-07.01 draft and the D-07.03 correction pass in this same
file. The historical D-07.01 analysis is retained in §§2–4 and §13; the D-07.02
review remains historical evidence and is not rewritten.
**Scope:** architecture-definition revisions incorporating the owner-directed
selections U-01–U-15, decision provenance, selected-vs-authorized distinction,
test specification, Windows evidence plan, migration outline, and independent
review handoff.
**Not authorized:** resolver implementation, runtime behavior change, profile or
owner assignment, schema/database/migration/API contract change, GraphSession,
GraphScope, GraphView, graph API/UI, authentication/token/service/ACL change, or
Natasha privacy change.
**Decision record:**
[`PHASE_3M_16F_D07_DECISION_RECORD.md`](PHASE_3M_16F_D07_DECISION_RECORD.md).
**Predecessors:**
[`PHASE_3M_16D_GRAPH_OWNERSHIP_DECISIONS.md`](PHASE_3M_16D_GRAPH_OWNERSHIP_DECISIONS.md),
[`PHASE_3M_16E_GRAPH_OWNERSHIP_APPROVALS.md`](PHASE_3M_16E_GRAPH_OWNERSHIP_APPROVALS.md),
[`PHASE_3M_16F_D07_INDEPENDENT_REVIEW.md`](PHASE_3M_16F_D07_INDEPENDENT_REVIEW.md),
[`PHASE_3M_16F_D07_OWNER_DECISION_PACKAGE.md`](PHASE_3M_16F_D07_OWNER_DECISION_PACKAGE.md).

---

## 1. Executive verdict

**D-07.01 finds no existing Application Profile-to-Memory-Owner mapping.**

The repository has a real, tested **owner-isolation policy**, a real
**authenticated local API bearer-token boundary**, and a real
**owner-scoped memory/session boundary**. It does **not** have an Application
Profile identity, a profile-to-owner mapping, a trusted profile resolver, a
profile lifecycle, or a session model that binds one request to one profile.

The current API authenticates a **single configured service actor** and uses that
actor string directly as the **Memory Owner**. That is a useful service principal
for one local process, but it is not the D-07 contract: it has no profile identity,
no exactly-one-owner mapping, no profile switching, no mapping revision, no
profile/session mismatch denial, and no mapping audit.

### 1.1 Verdict

**DESIGN PROPOSED — ACCEPTANCE PENDING.**

The selected contract below is coherent and implementable, but acceptance is not
justified until the unresolved profile identity, mapping store, trusted principal,
session consistency, Windows identity/ACL, privileged-identity, and independent
review evidence are supplied.

### 1.2 What is verified

- The local API requires a bearer token for protected routes.
- A valid token is verified by `TokenStore.verify`, which returns one actor.
- The API creates **one** `MemorySession` for that configured actor.
- Every protected request is checked against that one session actor.
- `MemorySession` fixes its actor at construction; writes are self-only.
- `core.learning_isolation.decide` is the owner read policy.
- Natasha is private and is denied to the main model and to other characters.
- Private-owner opening is guarded by `require_private_authority` before store
  opening in the main memory paths.
- The React/Tauri UI is **not connected** to the local API and exposes no token.

### 1.3 What is not verified

- Any Application Profile record, stable profile ID, or profile store.
- Any profile-to-owner mapping, mapping revision, or mapping lifecycle.
- Any trusted server-side profile resolver.
- Any profile/session mismatch denial.
- Any profile-switch or concurrent-profile behavior.
- Any Windows SID, token, ACL, named-pipe, service, or impersonation behavior.
- Any independent identity/authorization review.

### 1.4 D-07.03 corrections incorporated

This revision incorporates the D-07.02 findings as corrections, not as approvals:

- profile identity, creation authority, stable ID, tombstone, restore, and
  collision/reuse rules;
- explicit 1:1 active mapping cardinality, revision semantics, reassignment, and
  history retention;
- mapping authority, separation of duties, and approval evidence;
- mapping persistence options, selected store, CAS, corruption, backup, and
  failure behavior;
- session snapshot, request versus long-running-task authorization, token/session
  lifetime, revocation races, cache poisoning, and revalidation boundaries;
- a named path-enforcement boundary and its reconciliation with `MemorySession`,
  `StorageRegistry`, `default_session`, and lower-level APIs;
- audit event, failure, correlation, and retention semantics;
- DA-01 reconciliation (no eighth identity);
- one lifecycle status vocabulary;
- corrected T-12/T-13/T-21/T-22 and added adversarial vectors;
- migration/compatibility outline and independent-review/Windows evidence plan;
- U-01–U-15 owner decision package now recording the D-07.04 owner-directed selections.

**No correction is an accepted policy.** The package
[`PHASE_3M_16F_D07_OWNER_DECISION_PACKAGE.md`](PHASE_3M_16F_D07_OWNER_DECISION_PACKAGE.md)
is the decision vehicle; selection is not acceptance or authorization.

### 1.5 D-07.04 owner-directed selections and provenance

The project owner delegated architectural and technical option selection to the
assistant. The selected options U-01–U-15 are recorded in the decision record and
in the owner decision package with this provenance:

```text
owner delegation
  -> assistant architectural/technical selection
  -> selected architecture
  -> separate DA where an approved governance boundary requires it
  -> evidence
  -> implementation authorization only by a later explicit act
```

This contract now describes the **selected architecture**, not an implementation.
Where §§5–11 say “proposed”, “recommended”, or “design”, the selected decision is
the current architecture unless a separate DA is required. The historical
recommendation text is preserved.

**Status discipline:**

| Status | Meaning in this contract |
|---|---|
| `OWNER-DIRECTED — SELECTED` | Direction selected under delegation; not implemented |
| `CONDITIONALLY SELECTED — ...` | Direction selected; DA/evidence still required |
| `IMPLEMENTATION NOT AUTHORIZED` | No code, schema, data, or runtime action is permitted |
| `EVIDENCE PENDING` | The required proof has not been produced |

**Selection is not acceptance.** D-07 remains unaccepted, no independent review
has occurred, no Windows evidence exists, and no resolver or mapping may be
implemented.

---

## 2. Current architecture map

### 2.1 Observed identity flow

```text
Python GUI / CLI
  -> fixed MAIN_MODEL_OWNER ("fayd_al_ruh")
  -> default_session(...)
  -> MemorySession(actor)
  -> MemoryStoreRegistry
  -> learning_isolation.decide
  -> StorageRegistry owner path
  -> per-owner SQLite / JSON store

HTTP client
  -> Authorization: Bearer <token>
  -> TokenStore.verify(token)
  -> configured ApiConfig.actor (one Memory Owner string)
  -> one LocalApiServer._session (actor fixed at server start)
  -> MemorySession methods
  -> learning_isolation.decide
  -> StorageRegistry owner path
  -> per-owner SQLite / JSON store

React/Tauri UI
  -> UI_BACKEND_STATUS = "not-connected"
  -> no IPC, no token, no approved auth path
```

### 2.2 Current component responsibilities

| Component | Current identity responsibility | Evidence |
|---|---|---|
| `ApiConfig` | Holds one fixed `actor`; normalises it through `owner_for` and validates it as an owner | `api/config.py:42-69` |
| `TokenStore` | Stores one bearer token bound to that actor; verifies by constant-time compare | `api/authentication.py:63-71`, `:88-120`, `:231-245` |
| `LocalApiServer` | Requires token actor to equal the one session actor; creates one session at start | `api/server.py:83-107`, `:170-195`, `:412-420` |
| `MemorySession` | Fixes actor at construction; writes self-only; reads through policy | `core/memory_api.py:425-474`, `:572-599` |
| `MemoryStoreRegistry` | Resolves stores through policy/StorageRegistry; can bind one actor | `core/memory_api.py:204-294` |
| `PersonalityMemoryRegistry` | Resolves owner DB path and enforces read policy | `core/memory_management.py:553-680` |
| `learning_isolation` | Owns the owner matrix and private-owner policy | `core/learning_isolation.py:44-91`, `:204-258` |
| `StorageRegistry` | Resolves owner folders and validates paths | `core/storage_registry.py:203-265`, `:319-386` |
| `trusted_identity` | Process-local private-owner capability, not an application profile | `core/trusted_identity.py:1-15`, `:38-60`, `:62-140`, `:210-234` |
| React/Tauri | Honest disconnected state; no backend bridge | `ui/src/lib/backend/status.ts:13-31` |

### 2.3 No Application Profile exists

No Python module defines an `ApplicationProfile`, a profile table, a profile
endpoint, or a profile-to-owner record. The current `profile-menu.tsx` is only a
UI menu for preferences/about (`ui/src/components/profile-menu.tsx:14-49`).

The closest user-facing records are **not authentication principals**:

- `CompanionCharacter` with `role="user"` is the Romance Studio's **user persona**
  -- who the user talks *as* in a scene (`core/romance/model.py:65-73`, `:110-161`).
- `activate_persona` switches the prompt label/identity, not a memory owner or API
  principal (`core/romance/characters.py:293-329`; `gui/romance.py:529-556`).
- `MouthProfile` stores a character's display name, logo, voice, and model
  (`core/mouth_profile.py:57-102`, `:171-191`); a display name is not a security
  identifier.

The current character owner names are a closed set (`jarvis`, `ultron`, `vision`,
`banner`, `natasha`, `hakeem`, `cloud`, `fayd_al_ruh`) and are not application
profiles (`core/learning_isolation.py:44-91`).

---

## 3. Evidence inventory

| ID | Claim | Evidence | Confidence |
|---|---|---|---|
| E-01 | The local API binds to loopback only | `api/config.py:24-39` | Verified |
| E-02 | The API has one fixed configured actor | `api/config.py:42-69` | Verified |
| E-03 | The bearer token is random, private-file material with no issuer/audience/expiry fields | `api/authentication.py:63-71`, `:88-120`, `:225-245` | Verified |
| E-04 | Token verification returns the configured actor, not a profile | `api/authentication.py:231-245`; `api/server.py:412-420` | Verified |
| E-05 | The server creates one `MemorySession` at start | `api/server.py:170-195` | Verified |
| E-06 | All protected requests use that one session | `api/server.py:704-708`; `ThreadingHTTPServer` at `:70-76` | Verified |
| E-07 | A request `owner` is a target, not an actor | `api/server.py:623-625`, `:642-681`; `core/memory_api.py:586-599` | Verified |
| E-08 | Writes are self-only | `core/memory_api.py:586-599` | Verified |
| E-09 | Reads go through `learning_isolation.decide` | `core/memory_api.py:572-584`, `:945-1003` | Verified |
| E-10 | Owner paths are resolved by `StorageRegistry` | `core/storage_registry.py:246-265`, `:319-386` | Verified |
| E-11 | The memory database has an immutable owner marker | `core/memory_db.py:53-93`, `:335-353` | Verified |
| E-12 | Natasha is the one private owner | `core/learning_isolation.py:83-91`, `:204-241` | Verified |
| E-13 | Private-owner opening requires a trusted capability | `core/trusted_identity.py:210-234` | Verified |
| E-14 | The local API may not issue a Natasha capability | `api/server.py:186-192`; `core/trusted_identity_bootstrap.py:32-40`, `:56-69` | Verified |
| E-15 | The local API refuses to start as Natasha | `tests/test_r6_a0_7_trusted_identity.py:187-194` | Verified |
| E-16 | Private-owner memory requires a capability and fails closed | `tests/test_security_phase5a_r5.py:49-81` | Verified |
| E-17 | Cross-owner memory reads are read-only | `tests/test_owner_isolation_r1.py:194-240` | Verified |
| E-18 | Audit records actor, owner, detail, record id, time | `core/learning_audit.py:80-119` | Verified |
| E-19 | Private audit details are redacted for other readers | `core/learning_audit.py:207-251`; `tests/test_local_api.py:490-507` | Verified |
| E-20 | The token file is POSIX 0600; Windows ACL is unverified | `api/authentication.py:40-48`, `:175-180`, `:303-312` | Verified |
| E-21 | React/Tauri has no backend token path | `ui/src/lib/backend/status.ts:13-31` | Verified |
| E-22 | The main GUI/CLI default to the main owner, not a profile | `gui/service.py:701-711`; `gui/cognition.py:50-57`; `cli/cognition.py:60-67` | Verified |
| E-23 | CI runs tests on Ubuntu only; Windows is a portable smoke build | `.github/workflows/ci.yml:11-15`, `:78-113` | Verified |
| E-24 | Windows Broker/service identity and ACL are unimplemented/unverified | `docs/architecture/R6_A0_17_B01_B20_BLOCKER_REFERENCE.md:20-21`, `:37` | Verified documentation |
| E-25 | R6-A0.7 is not accepted and hostile in-process Python is outside the supported boundary | `docs/architecture/PHASE_5A_R5_01_TRUSTED_AUTHORITY.md:15-21`, `:106-111`; `docs/architecture/R6_A0_17_B01_B20_BLOCKER_REFERENCE.md:7-14` | Verified documentation |

---

## 4. Identity lifecycle trace

### 4.1 Current API request

1. `_validate_connection` accepts loopback Host/Origin only (`api/server.py:373-410`).
2. The router marks `/v1/characters`, `/v1/audit`, and every `/v1/memory/*` route
   `auth_required=True` (`api/router.py:29-41`).
3. `_authenticate` reads exactly one `Authorization: Bearer` header
   (`api/server.py:412-415`; `api/authentication.py:74-85`).
4. `TokenStore.verify` compares the token in constant time and returns the
   **configured actor** (`api/authentication.py:231-245`).
5. The handler rejects unless that actor equals the one server session actor
   (`api/server.py:416-419`).
6. The handler calls the shared `MemorySession`; the body/query `owner` is a
   target, and writes are refused unless the target equals the session actor
   (`api/server.py:570-640`; `core/memory_api.py:586-599`).
7. The session calls `learning_isolation.decide`, then the registry, then
   `StorageRegistry` (`core/memory_api.py:572-584`, `:945-1003`;
   `core/storage_registry.py:246-265`).

### 4.2 What is missing

There is no step between (4) and (6) that resolves a **profile** to an owner.
The configured actor *is* the owner. The API therefore cannot answer:

- which application profile made this request;
- whether that profile is bound to exactly one owner;
- whether the profile's binding is current;
- whether the session was issued for that profile;
- whether a profile switch, rename, disablement, deletion, or revocation occurred.

### 4.3 Profile-like objects and their actual role

| Object | Stable id? | Auth principal? | Memory owner? | Actual role |
|---|---|---|---|---|
| `CharacterIdentity` | owner/mouth/name triple | No | Character owner name | Character display/learning identity (`core/character_identity.py:43-104`) |
| `MouthProfile` | mouth key | No | No | Per-mouth display/voice/model settings (`core/mouth_profile.py:57-102`) |
| `CompanionCharacter` (`ROLE_USER`) | `CHR-…` record id | No | No | Romance Studio user persona (`core/romance/model.py:110-161`) |
| `PersonalityProfile` | personality id | No | Character owner name | Agent registry view (`core/agents/registry.py:62-143`) |
| `TrustedActor` | actor + HMAC capability | Only a private-owner capability | Actor name | Process-local private-store capability (`core/trusted_identity.py:38-60`) |
| `ApiToken` | token string | Yes, for one fixed actor | Configured actor | Local API bearer credential (`api/authentication.py:63-71`) |

**None is an Application Profile.** In particular, a `CHR-…` user persona id is
not an authenticated application profile and must not be used as one.

### 4.4 Application Profile questions answered

| Question | Finding |
|---|---|
| Where are Application Profiles defined? | **Nowhere.** No Python module, table, route, or persisted record defines an Application Profile. The UI profile menu is preferences/about only (`ui/src/components/profile-menu.tsx:14-49`). |
| Do profiles have stable immutable identifiers? | **No Application Profile identifier exists.** Character owner names are a closed set (`core/learning_isolation.py:44-91`); a Romance user persona has a stable `CHR-…` id (`core/romance/model.py:55-62`, `:110-161`) but is not an auth principal. |
| Can profile names and IDs change? | Display names can change: `mouth_profile.set_name` edits the character name (`core/mouth_profile.py:171-191`), and `GeneralConfig.name` is editable (`core/character_config.py:121-149`). There is no application-profile id to change. |
| How do profile selection and switching work? | There is no backend profile selection. The Romance Studio can activate a **user persona** for prompt/label purposes (`core/romance/characters.py:293-329`; `gui/romance.py:529-556`), but that does not change the API actor or Memory Owner. |
| Can multiple profiles be active concurrently? | There is no application-profile concept. The local API has one fixed actor/session (`api/server.py:83-107`, `:170-195`). Separate OS processes could use separate configurations, but that is not a profile mapping. |
| Is a profile a user identity, application context, or UI preference? | The existing profile-like objects are a **character display/config** (`MouthProfile`), a **Romance scene persona**, and an **agent profile view**. None is an authenticated user identity or an application context. |
| Can deleted, disabled, stale, or restored profiles remain referenced by sessions? | No profile record/session link exists. `CharacterConfig.general.active` (`core/character_config.py:121-149`) and `CompanionCharacter.active` soft-delete (`core/romance/model.py:76-100`) affect their own features, not API sessions. |
| Does profile identity survive application restart? | There is no profile identity. The local API **actor** survives in `ApiSettings` and the token file (`api/settings.py:42-58`, `:144-181`; `api/authentication.py:111-120`), but that is fixed service configuration, not a profile. |
| Is a profile name a security principal? | **No.** Names are display/config values; authorization uses the owner policy and, for private owners, a capability. |

### 4.5 Authentication and session questions answered

| Question | Finding |
|---|---|
| Authentication entry points | The local API bearer token (`api/server.py:412-420`; `api/router.py:29-41`); token provision/rotation through the lifecycle manager (`api/lifecycle.py:436-502`), the GUI service (`gui/api.py:50-54`), and the CLI (`cli/api.py:40-43`). React/Tauri has no bridge (`ui/src/lib/backend/status.ts:13-31`). |
| Credential/token issuance | `TokenStore.rotate`/`_create` generate a 32-byte URL-safe token and write a private JSON file (`api/authentication.py:184-245`). Provisioning is explicit; ordinary start requires an existing token (`api/lifecycle.py:318-333`). |
| Trusted issuer/signature boundary | **No issuer or signature.** The token is an opaque shared secret compared with `hmac.compare_digest` (`api/authentication.py:231-245`). `TrustedActor` is a separate process-local HMAC capability, not an external issuer (`core/trusted_identity.py:62-140`). |
| Session creation | The server creates one `MemorySession` at start for `config.actor` (`api/server.py:170-195`). |
| Session expiration | **None.** The session has no expiry (`core/memory_api.py:425-474`); the API token has no TTL field (`api/authentication.py:63-71`). |
| Session renewal | **None.** Restart or explicit close is the only lifecycle (`core/memory_api.py:549-555`; `api/lifecycle.py:356-395`). |
| Session revocation/invalidation | `MemorySession.close` revokes its private capability (`core/memory_api.py:549-555`); token rotation stops/restarts a running service (`api/lifecycle.py:464-502`). There is no per-profile revocation. |
| Identity propagation | Bearer token -> `TokenStore.verify` -> configured actor -> the one session (`api/server.py:412-420`). The body `owner` is a target, not an actor (`api/server.py:623-625`). |
| Server-derived or caller-provided? | The actor is server-configured and token-derived; it is **not** caller-selected. The body/query owner is caller-provided but is not authorization (`core/memory_api.py:586-599`). |
| Can a session outlive a profile switch? | There is no profile switch; a Romance persona switch is prompt-only (`gui/romance.py:529-556`). The fixed session therefore cannot follow a persona. |
| Can concurrent sessions resolve to different profiles safely? | There is no profile resolution. One session is shared by all HTTP request threads (`ThreadingHTTPServer`, `api/server.py:70-76`; `:704-708`). |

### 4.6 Memory ownership and boundary questions answered

| Question | Finding |
|---|---|
| Which components know the authenticated actor? | `TokenStore`, the API handler, `MemorySession`, `MemoryStoreRegistry`, the owner registries, and `LearningAudit` (`api/authentication.py:231-245`; `api/server.py:412-420`; `core/memory_api.py:425-474`; `core/learning_audit.py:80-119`). |
| Which components know the Memory Owner? | The same components, because the configured actor is the owner string; `StorageRegistry` turns that owner into a path (`core/storage_registry.py:246-265`). |
| Where are they connected? | At server start: `ApiConfig.actor` -> `MemorySession.actor` -> owner policy (`api/server.py:170-195`). This is the only connection. |
| Is the connection trusted and server-derived? | The **actor** is server-configured and token-verified; the connection to a **profile** does not exist. |
| Is it unique, immutable, auditable, revocable? | It is unique for the process and immutable for the session; auth events are audited; token rotation/restart revokes it. It is not a profile mapping and has no mapping revision. |
| Does any code trust caller-supplied owner strings? | The API accepts `owner` as a **target**; writes are refused unless it equals the session actor, and reads are policy-checked (`api/server.py:570-640`; `core/memory_api.py:572-599`). Low-level unbound registries can resolve paths without a reader (`core/memory_api.py:269-294`; `core/storage_registry.py:270-275`). |
| Is there a legacy bypass? | `allow_unmanaged_path` is an explicit test/recovery seam (`core/memory_db.py:143-192`; `core/long_term_memory.py:235-265`). It is not an external API, but it must not become a profile resolver path. |

---

## 5. Selected trusted resolution contract (not implemented)

### 5.1 Conceptual flow

```text
Authenticated Session
    -> Trusted Authentication Principal
    -> Server-Side Profile Resolution
    -> Authorized Profile-to-Owner Mapping
    -> Resolved Memory Owner
    -> Existing Owner-Scoped Memory Boundary
```

The exact implementation mechanism is **selected architecture**, not existing.

### 5.2 Contract objects (selected, not implemented)

```text
AuthenticationPrincipal
  principal_id            stable, server-derived, never a payload field
  authentication_method   per-profile-token | OS-service | broker | future approved method
  issuer_or_authority     the authority that actually verified the credential
  authenticated_at        timestamp
  expires_at              required for interactive sessions
  audience                the local service this principal is valid for

ApplicationProfile
  profile_id              stable, opaque, 128-bit random, never reused
  display_name            user-facing only; rename never changes profile_id
  status                  active | disabled | tombstoned
  created_at / updated_at
  profile_version         monotonically increasing record version
  created_by              authenticated authority that created it
  tombstoned_at           set only on terminal deletion
  tombstone_reason        required when tombstoned

ProfileOwnerBinding
  binding_id              stable, opaque id for this mapping record
  profile_id              exactly one active profile
  memory_owner            exactly one known Memory Owner
  mapping_revision        monotonically increasing per profile
  status                  active | disabled | revoked | expired | superseded
  requested_by            authenticated proposer
  approved_by             authenticated approver reference
  approval_id             immutable approval-evidence record
  approved_at
  reason / provenance
  supersedes_revision     optional; required for replacement
  revoked_at / revoked_by / revoke_reason

ResolvedIdentity
  principal_id
  profile_id
  memory_owner
  mapping_revision
  binding_id
  session_id
  resolved_at
  resolution_id           correlation id for one operation
  expires_at              snapshot validity bound; not a session lifetime
```

The final names, field encoding, and storage representation remain owner decisions.
These objects are a contract shape, not a schema.

**Status vocabulary is closed.** `ProfileStatus` uses `active`, `disabled`,
`tombstoned`; `BindingStatus` uses `active`, `disabled`, `revoked`, `expired`,
`superseded`. No `inactive` or ad-hoc status is allowed. A disabled profile has a
disabled active binding (or no active binding); a tombstoned profile is terminal
and its ID is never reused.

### 5.3 Identity invariants

1. One authenticated Application Profile resolves to **exactly one active
   `ProfileOwnerBinding`**.
2. The binding points to exactly one known Memory Owner. It is not a display
   name, path, filename, metadata value, UI state, or caller payload.
3. `profile_id` is stable, opaque, unique, and never reused; `display_name` is
   never a security identifier.
4. A profile may have historical bindings, but only one active binding at a time.
5. A Memory Owner has at most one active profile under the default cardinality.
   Sharing an owner across profiles requires a separate owner decision.
6. Reassignment is a new versioned binding. An existing binding is never mutated
   in place.
7. Mapping changes are explicit, controlled, versioned, auditable, and approved
   by an authenticated authority.
8. The resolver obtains the principal from trusted server-side authentication
   context; a caller-supplied owner or profile claim is never authoritative.
9. Every owner-sensitive operation uses one immutable `ResolvedIdentity` snapshot
   and one mapping revision.
10. A mapping cannot silently change during an active operation. A revocation or
    replacement aborts a write before commit and is revalidated for long-running
    tasks.
11. A profile mapping may never point to Natasha. No exceptional private-owner
    authority is granted by D-07.
12. Status transitions follow the closed vocabulary in §5.2 and §6.2; no
    duplicate active binding and no ad-hoc status is allowed.

### 5.4 Trusted principal requirement

The contract requires **one authoritative trusted principal source** for each
entry point. The current `TokenStore.verify` may be that source only if it is
upgraded to authenticate a **profile principal**, not merely a fixed owner actor.
A future OS-service or Broker principal must be independently authenticated; a
component merely being able to connect is not authority.

D-07 does not select a token format or issuer. The principal source is U-07; the
token/session lifetime and revocation model is U-08.

### 5.5 Resolution and path-enforcement boundary

The selected single trusted boundary is:

```text
TrustedIdentityBoundary.resolve(principal_context, requested_profile=None)
  -> ResolvedIdentity
  -> MemorySession(resolved_identity)
  -> StorageRegistry path resolution
```

The boundary is the **only application-layer route** to an owner-specific path.
It must reject before `StorageRegistry.memory_path`, `StorageRegistry.learning_dir`,
`MemoryStoreRegistry` path resolution, `MemoryDatabase` open, `LongTermMemory`
open, or any backup/restore owner path is called.

`MemorySession` remains the mutation boundary, but a future implementation must
accept a `ResolvedIdentity` (or an equivalent trusted object) and must not accept
a raw owner string from an application route. `default_session` must not be used
after a profile-resolution failure; a resolution failure is distinct from "this
process has no durable memory".

The resolver must fail closed before an owner-specific path is resolved or
opened. A failed resolution must not call `default_session`, `open_session` with
a default owner, or any legacy path fallback.

**Named internal APIs:** the low-level `StorageRegistry` path methods,
`MemoryStoreRegistry` unbound paths, `MemoryDatabase` and `LongTermMemory` raw
open/repair seams, and `allow_unmanaged_path` remain internal/test/recovery APIs.
They are not application interfaces and must not be reachable from an HTTP, GUI,
CLI, or mouth path. A future enforcement change is not authorized by D-07.

### 5.6 Existing boundary reuse

The contract reuses, and does not replace:

- `core.learning_isolation` as the owner policy;
- `StorageRegistry` as the path resolver;
- `MemorySession` as the mutation boundary;
- `MemoryDatabase` owner markers and backup/restore owner checks;
- `require_private_authority` for Natasha;
- `LearningAudit` as the append-only audit foundation.

No second memory store, graph, or owner matrix is selected.

---

## 6. Mapping lifecycle and cardinality rules

### 6.1 Cardinality — precise terms

| Term | Selected meaning |
|---|---|
| Application Profile | One stable application identity; never a display name |
| Active mapping | Exactly one `ProfileOwnerBinding` with status `active` for a profile |
| Historical mapping | A `revoked`, `expired`, `disabled`, or `superseded` binding retained for audit |
| Owner sharing | More than one active profile pointing at one Memory Owner |
| Reassignment | A new binding revision replacing the active one; never an in-place edit |

**Selected default (U-02):** strict 1:1 for the initial implementation.

- one profile has exactly one active owner;
- one owner has at most one active profile;
- sharing an owner across profiles requires a separate owner decision (U-02);
- a profile never has two active mappings;
- a mapping never points to an unknown owner;
- a mapping never points to Natasha;
- historical mappings are retained, never treated as active.

The alternative many-to-one model (one owner, several active profiles) is
**not approved** and would change audit, deletion, and revocation semantics.

### 6.2 Lifecycle and status transitions

| Event | Selected rule | Status result |
|---|---|---|
| Profile creation | Authorized creator generates an opaque profile ID; no owner implied | `active` with no binding |
| Initial owner binding | Explicit approval; revision 1 | binding `active` |
| Existing profile reconciliation | Verified provenance and explicit approval; no bulk assignment | `active` only after approval |
| Profile rename | Display name changes; profile ID and binding unchanged | unchanged |
| Profile disablement | Access fails closed; active binding is disabled | profile `disabled`, binding `disabled` |
| Profile deletion | Soft-delete/tombstone; revoke binding; retain owner data/audit | profile `tombstoned`, binding `revoked` |
| Profile restoration | Only an authorized restore of a disabled profile; a tombstoned ID is never restored | disabled -> active or remains tombstoned |
| Owner reassignment | Separate privileged operation; new revision; impact analysis; session invalidation | old binding `superseded`, new `active` |
| Mapping revocation | Explicit revoke; active sessions fail at next owner-sensitive operation | binding `revoked` |
| Mapping expiry | Time-bound binding reaches its end | binding `expired` |
| Mapping supersession | Replacement binding approved | old binding `superseded` |
| Application restart | Re-resolve from durable state; no in-memory mapping trust | unchanged |
| Session renewal | Re-resolve profile and current revision; never renew a revoked/disabled/expired mapping | unchanged or deny |
| Concurrent sessions | Same profile may have multiple sessions at one revision; different profiles never share a session identity | unchanged |
| Inconsistent mapping state | Fail closed; no default owner/legacy fallback; authorized repair with audit | deny/repair |

### 6.3 Reassignment and historical retention

Owner reassignment is **not** part of the initial implementation. U-05 selects
that it is disabled initially; any future enablement requires a separate
authorized decision. If enabled, it is a separately controlled operation
requiring:

- a named proposing authority and a distinct authenticated approver;
- impact analysis (records, evidence, beliefs, audit, backups);
- explicit owner approval;
- a new mapping revision;
- invalidation of sessions bound to the old revision;
- preservation of the old binding as `superseded`;
- no silent copy or move of records.

Historical bindings are append-only evidence. They are never deleted by an
ordinary profile rename, disable, revoke, or reassignment.

### 6.4 Profile identity lifecycle

| Concern | Selected rule |
|---|---|
| ID generation | Server-side 128-bit random opaque ID; UUIDv4 or equivalent; never derived from display name, email, path, or PII |
| Uniqueness | Database/registry unique constraint; collision is an error, never a reassignment |
| Creation authority | Authenticated authority defined by U-04; no unauthenticated profile creation |
| Rename | Display name only; `profile_id` stable; duplicate names allowed only if distinguishable by ID |
| Disablement | Reversible operational state; access denied; binding disabled |
| Deletion | Soft tombstone; data and audit retained; ID never reused |
| Restoration | Disabled profile may be restored by authorized authority; tombstoned profile cannot be restored without a separate decision |
| Stale references | A session or task referencing a disabled/tombstoned/revoked profile is denied; it is never silently remapped |
| Backup/restore | Profile and binding IDs survive backup/restore unchanged; a restored record is revalidated before use |
| ID reuse | Forbidden permanently; a new profile gets a new ID |

**No lifecycle rule in this section is implemented.** U-01, U-03, U-04, U-05, and
U-10 were selected in D-07.04; U-04 remains conditional on its separate DA. No
profile or binding store exists.

### 6.5 Mapping authority and approval evidence

| Action | Selected authority (U-04) | Separation rule |
|---|---|---|
| Propose initial mapping | `fayd-admin` or an approved profile administrator | Proposer cannot be the sole approver |
| Approve initial mapping | Owner/group authority distinct from proposer | Authenticated approver; no self-approval |
| Modify/reassign | `fayd-admin` + owner approval | Impact analysis; new revision |
| Revoke | `fayd-admin` or security authority | Reason required; owner notified where feasible |
| Restore a disabled profile | `fayd-admin` | Tombstoned profiles are not restorable by ordinary action |
| Emergency revoke | Security authority | Post-incident review and audit |

`approved_by` is **not** a free-form string. It is a reference to an immutable
`ApprovalRecord` containing:

- `approval_id`;
- authenticated principal reference;
- role/authority at approval time;
- the exact `profile_id`, `binding_id`, owner, and revision approved;
- timestamp and correlation id;
- evidence reference (e.g., signed approval file or administrative action id);
- decision (`approved`/`rejected`) and reason.

A mapping change without a verified `ApprovalRecord` is rejected. Self-approval,
an expired authority, an approver outside the approved role, or an approval for a
different revision is rejected.

**Status:** U-04 is `CONDITIONALLY SELECTED — DA APPROVAL REQUIRED`. No
`fayd-admin` privilege, bootstrap exception, or approval mechanism exists.

**Local single-user limitation:** if only one human is available, technical
two-person separation may be impossible. That is a **documented bootstrap
exception**, not a silent bypass; it requires explicit owner approval and an audit
record. It is U-04.

### 6.6 Mapping persistence — options and selected model

| Option | Strengths | Weaknesses | Recommendation |
|---|---|---|---|
| Versioned SQLite table in the existing data root | Transactional, CAS-friendly, backup/restore, no new engine, local-first | Schema version/migration discipline; file corruption must be handled | **Selected (U-06)** |
| Append-only JSON/JSONL ledger | Simple, portable, easy audit | Atomic replace/recovery and concurrent CAS are harder; corruption-prone | Acceptable only as export/evidence |
| Signed configuration file | Portable, offline | No transactional CAS; key management; stale copies; weak query | Not recommended for authoritative mapping |
| External database/service | Strong concurrency | Network/daemon dependency; violates local-first default; new failure domain | Not recommended in this phase |

**Status:** U-06 is `OWNER-DIRECTED — SELECTED`; no schema, table, or database
is authorized or exists.

**Selected model (U-06):** a versioned SQLite mapping table in the existing
application data root, with an append-only history table (or equivalent immutable
revision rows). It is selected under U-06; schema and migration approval remain separate and none is authorized.

Required properties:

- **Atomicity:** create/approve/revoke is one transaction; no half-active binding.
- **CAS:** update includes `WHERE mapping_revision = expected`; zero rows means
  conflict, not success.
- **Partial write:** write to a temp/transaction; never promote a partial record.
- **Corruption:** validate schema/owner/status on read; corrupt mapping denies,
  never falls back to a default owner.
- **Backup/restore:** mapping DB participates in the existing backup/restore and
  is integrity-checked before restore; a bad backup is refused.
- **Audit consistency:** mapping change + audit record are atomic where co-located,
  or use an outbox with idempotent replay.
- **Unavailable store:** deny (`resolver.unavailable`); no cached/default owner.
- **Read-only store:** deny mutations; reads may serve only a verified snapshot.
- **Migration:** versioned, additive, reversible where possible; no data loss;
  separate authorization.

---

## 7. Fail-closed matrix

The resolver must reject **before** owner-specific path resolution/opening.

| Condition | Decision | Required audit | Path boundary |
|---|---|---|---|
| Authentication absent/invalid | Deny | `auth.denied` | Path never opened |
| Issuer/principal unverifiable | Deny | `auth.issuer_denied` | Path never opened |
| Profile unknown | Deny | `profile.unknown` | Path never opened |
| Profile disabled | Deny | `profile.disabled` | Path never opened |
| Profile tombstoned | Deny | `profile.tombstoned` | Path never opened |
| Profile has no mapping | Deny | `mapping.missing` | Path never opened |
| Profile maps to multiple active owners | Deny | `mapping.ambiguous` | Path never opened |
| Mapping stale/inconsistent | Deny | `mapping.stale` | Path never opened |
| Mapping revoked | Deny | `mapping.revoked` | Path never opened for new access |
| Mapping expired | Deny | `mapping.expired` | Path never opened |
| Mapping superseded | Deny | `mapping.superseded` | Path never opened for new access |
| Session issued for another profile | Deny | `session.profile_mismatch` | Path never opened |
| Principal does not match profile binding | Deny | `session.principal_mismatch` | Path never opened |
| Session expired | Deny | `session.expired` | Path never opened |
| Session revoked | Deny | `session.revoked` | Path never opened |
| Private owner without approved restricted capability | Deny | `private.denied` | Path never opened |
| Mapping store/resolver unavailable | Deny | `resolver.unavailable` | Path never opened |
| Mapping-store corruption | Deny | `mapping.corrupt` | Path never opened |
| Concurrent mapping change invalidates resolution | Deny/abort | `mapping.revision_changed` | No new path; open write must roll back |

**Path boundary rule:** a denial before resolution must prove that the owner path
was never resolved or opened. A revocation or revision change **after** a path was
opened can only require no durable commit and a verified rollback; it cannot
retroactively make the path untouched. T-12/T-13 test exactly that difference.

**Forbidden fallbacks:** `fayd_al_ruh`, any default owner, any caller-provided
owner, any legacy ownerless store, any filename/metadata-derived owner, or
"continue without memory" after a profile resolution failure. `default_session`
must not be used as a recovery path for a failed resolution.

---

## 8. Session consistency requirements

### 8.1 Selected session binding (not implemented)

A future interactive session must carry, at minimum:

- `session_id`
- `principal_id`
- `profile_id`
- `binding_id`
- `mapping_revision`
- `resolution_id`
- issued/absolute-expiry/idle-expiry timestamps
- authentication method and audience
- token-generation/reference (not the secret)
- revocation generation

The memory boundary receives the resolved identity from the session, never from
the request body.

### 8.2 Consistency boundary

**Request authorization** and **long-running task authorization** are distinct.

| Context | Selected rule |
|---|---|
| One HTTP/CLI request | Resolve once; use one immutable `ResolvedIdentity` for every owner-sensitive read/write in that request; re-check revision before a durable commit |
| Multi-step UI interaction | Re-resolve at the start of each owner-sensitive operation; do not retain an owner identity in UI state |
| Background task | Carry the initiating `ResolvedIdentity` plus `resolution_id`; revalidate before every owner-sensitive stage; cancel/deny on revocation, disablement, expiry, or revision change |
| Streaming/worker | Bound the snapshot lifetime; revalidate before final commit; a stream may not write after revocation |
| Cache | Key by principal + profile + binding + revision; invalidate on mapping/profile events; no long-lived negative cache |
| Resolver cache | Must not serve a stale mapping after a revision/revocation event; cache poisoning is a denial condition |

**Required sequence:**

1. Resolve once at the start of an owner-sensitive operation.
2. Capture `profile_id`, `binding_id`, and `mapping_revision`.
3. Re-check the revision and status before a durable commit, or use a
   transaction/CAS that makes the revision immutable for the operation.
4. Abort/rollback if the mapping is revoked, disabled, expired, superseded, or
   changed.
5. Invalidate or re-resolve sessions bound to an old revision.
6. Deny a profile switch that leaves an old session able to act for the old
   profile.
7. Never let token rotation silently preserve an old session's authority.
8. A background task revalidates before each stage; a task that cannot revalidate
   stops and records the denial.

**Limitation:** a mapping revision is not a distributed transaction. It cannot
make a memory write, a mapping update, and an audit write atomic across separate
stores. The contract must state the chosen transaction/outbox boundary and its
failure behavior; it must not claim more than it proves.

### 8.3 Expiry, rotation, revocation, and profile switch

| Event | Selected behavior |
|---|---|
| Session expiry | Deny; require re-authentication/re-resolution; no silent renewal |
| Token expiry | Deny; no grace period beyond an explicit clock-skew policy |
| Token rotation | Old token/session authority ends at the documented cutover; active requests either finish before cutover or are denied at commit |
| Session revocation | Deny at the next owner-sensitive operation; active write must abort/rollback |
| Profile switch | New session/identity; old session cannot act for the old profile after the switch |
| Profile disable/tombstone | Deny; invalidate sessions; no remap to another profile |
| Mapping revocation | Deny at next operation; active write rollback; background task revalidation fails |
| Mapping update | CAS revision check; old session re-resolves or is denied |
| Concurrent sessions | Same profile may have multiple sessions at one revision; different profiles never share session identity |
| Resolver unavailability | Fail closed; no cached/default owner |

### 8.4 Current evidence

The current API has **one** `MemorySession` for the whole server, so it has no
per-request profile binding to race (`api/server.py:83-107`, `:170-195`,
`:704-708`). It also has no session expiry or mapping revision. The selected
contract is therefore a new boundary, not a documentation of existing behavior.

---

## 9. Audit requirements

### 9.1 Required events (selected contract; not implemented)

| Event | When | Minimum fields |
|---|---|---|
| `profile.created` | Profile created | profile_id, actor, created_by, time, correlation_id |
| `profile.disabled` | Profile disabled | profile_id, actor, reason, time, correlation_id |
| `profile.restored` | Disabled profile restored | profile_id, actor, reason, time, correlation_id |
| `profile.tombstoned` | Profile tombstoned | profile_id, actor, reason, time, correlation_id |
| `profile.renamed` | Display name changed | profile_id, old/new name, actor, time, correlation_id |
| `mapping.created` | Initial binding requested | binding_id, profile_id, owner, revision, requester, time |
| `mapping.approved` | Binding approved | binding_id, profile_id, owner, revision, approver, approval_id, time |
| `mapping.rejected` | Approval denied | binding_id, profile_id, requester, reason, approver, time |
| `mapping.modified` | Binding replacement | binding_id, profile_id, old/new owner, old/new revision, actor, approval_id |
| `mapping.revoked` | Revocation | binding_id, profile_id, owner, revision, actor, reason |
| `mapping.expired` | Time-bound expiry | binding_id, profile_id, revision, time |
| `mapping.superseded` | Replacement binding approved | old/new binding_id, profile_id, old/new revision, approval_id |
| `owner.reassignment_requested` | Reassignment request | profile_id, old/new owner, requester, correlation_id |
| `owner.reassignment_decided` | Decision | profile_id, old/new owner, approver, decision, approval_id |
| `mapping.unknown_denied` | Unknown profile/owner | principal ref, profile ref, reason |
| `mapping.ambiguous_denied` | Multiple active owners | principal ref, profile ref, reason |
| `mapping.owner_forgery_denied` | Caller-supplied owner differs from resolved owner | principal ref, profile ref, claimed owner, resolved owner |
| `owner.reassignment_denied` | Reassignment attempted without authority | profile_id, requester, reason |
| `mapping.stale_denied` | Stale revision | principal ref, profile ref, revision |
| `mapping.revision_changed` | Revision changed during operation | principal ref, profile ref, old/new revision, operation ref |
| `session.profile_mismatch` | Session/profile mismatch | principal ref, profile ref, session ref |
| `session.principal_mismatch` | Principal/profile binding mismatch | principal ref, profile ref, session ref |
| `session.expired` | Session expired | session ref, principal ref, profile ref |
| `session.revoked` | Session revoked | session ref, principal ref, profile ref, reason |
| `private.denied` | Natasha/private denial | principal ref, target owner, reason |
| `mapping.corrupt` | Mapping store corruption | store ref, reason, correlation_id |
| `resolver.unavailable` | Resolver/store unavailable | service ref, reason, correlation_id |
| `audit.write_failed` | Security audit write failed | decision ref, reason, correlation_id |

These event names are **selected by the contract**; the current closed `EVENT_KINDS` vocabulary
does not contain them (`core/learning_audit.py:46-77`). Adding them would be a
runtime change and is not authorized here.

### 9.2 Security audit versus operational log

Security audit events (mapping/profile/owner decisions, denials, revocations,
approval changes) are **not** ordinary operational logs.

| Property | Security audit | Operational log |
|---|---|---|
| Purpose | Prove authorization decisions | Diagnose runtime behavior |
| Integrity | Append-only, tamper-evident/immutable where possible | May rotate/truncate |
| Retention | Owner decision (U-15); at least the approved security period | Normal operational retention |
| Access | Restricted; redacted for private owners | Ordinary operators |
| Failure | See §9.3 | May degrade |

### 9.3 Audit failure semantics

- An **allow** of an owner-sensitive operation must not proceed if its required
  security audit record cannot be persisted. The operation fails closed.
- A **deny** may return the denial even if the audit write fails, but the system
  must emit a separate local security alert and must not claim the denial was
  audited.
- A mapping/profile change and its audit record must be atomic where they share a
  transactional store, or use an explicit outbox/idempotent recovery where they do
  not.
- Audit correlation must survive retries; a retry must not produce an unauditable
  second mutation.
- Retention is U-15; no ordinary operation may delete or rewrite security audit
  evidence.

### 9.4 Current audit gap

`AuditEvent` carries `kind`, `actor`, `owner`, `detail`, `record_id`, and `at`
only (`core/learning_audit.py:80-119`). It has no profile id, mapping revision,
principal reference, correlation id, or issuer/audience. That is sufficient for
the current owner policy but not for the D-07 contract.

---

## 10. Identity and authority separation

DA-01 approved **seven identities**. This revision does not add an eighth.

| DA-01 identity | Selected meaning | Current evidence |
|---|---|---|
| **1. OS User Identity** | Outer operating-system user boundary | Windows/Linux OS; not app authorization |
| **2. Application Principal** | Verified application subject | Bearer token -> configured actor (`api/authentication.py:231-245`) |
| **3. UI Transport/Service Actor (`ui`)** | Transport actor; never a Memory Owner | **Design only; React disconnected** (`ui/src/lib/backend/status.ts:13-31`) |
| **4. Memory Owner** | One owner partition/store | `OWNERS` (`core/learning_isolation.py:44-91`) |
| **5. `fayd-admin`** | Administrative authority; not ordinary read authority | **Design only; authentication OPEN** (`docs/architecture/R6_A0_17_B01_B20_BLOCKER_REFERENCE.md:29`) |
| **6. Natasha Companion Service Identity** | Dedicated private-owner service identity | **Design only; unimplemented** (`docs/architecture/R6_A0_17_B01_B20_BLOCKER_REFERENCE.md:20`, `:24`) |
| **7. Broker Service Identity** | Dedicated mediation service identity | **Design only; unimplemented** (`docs/architecture/R6_A0_17_B01_B20_BLOCKER_REFERENCE.md:20`) |

### 10.1 Exceptional private-owner authority is a capability, not an identity

X-01 is corrected as follows:

- **No eighth identity is created.**
- An exceptional private-owner authority, if ever approved, is a **restricted
  capability** associated with the already-approved **Natasha Companion Service
  Identity** (identity 6).
- It is not an Application Profile, not a Memory Owner, not a UI actor, and not
  `fayd-admin`.
- It is issued only by a separately approved DA decision with explicit scope,
  expiry, revocation, and audit.
- D-07 does not grant that capability; no such capability exists today.
- **U-14 selects `OWNER-DIRECTED — DENY SELECTED`.** No exceptional Natasha
  authority is approved, and no private data may be accessed.

**Current collapse:** the local API uses the authenticated actor string as the
Memory Owner. That is the exact collapse D-07 must remove. Being able to
authenticate as a service is not authority to act as `fayd-admin`, as the Natasha
Companion service, or as another profile.

Preserved boundaries: DA-01 through DA-10 and P-15 remain in force; this document
does not reinterpret them.

---

## 11. Natasha-specific constraints

### 11.1 Verified application-level controls

- Natasha is the only private owner (`core/learning_isolation.py:83-91`).
- `decide` denies the main model and every other character
  (`core/learning_isolation.py:230-241`).
- `require_private_authority` requires a matching, unrevoked, unexpired
  capability (`core/trusted_identity.py:210-234`).
- `MemorySession`, `MemoryStoreRegistry`, `PersonalityMemoryRegistry`,
  `MemoryDatabase`, `LongTermMemory`, `CharacterLearning`,
  `CharacterLearningStore`, `CharacterKnowledge`, `CharacterMemoryView`, and
  `UnifiedBackupService` call the guard before opening private storage.
- The local API's trusted context sets `allowed_private_actors=()`, so it cannot
  mint a Natasha capability (`api/server.py:186-192`;
  `core/trusted_identity_bootstrap.py:56-69`).
- Starting the local API as Natasha is refused
  (`tests/test_r6_a0_7_trusted_identity.py:187-194`).

### 11.2 Limitations

- This is **application-level Python composition**, not an OS process boundary.
  Hostile in-process Python is outside the supported boundary
  (`docs/architecture/PHASE_5A_R5_01_TRUSTED_AUTHORITY.md:15-21`).
- The Windows Companion Service / Trusted Memory Broker is not implemented.
- Windows service identity, ACL, named-pipe, and impersonation behavior are
  unverified (B-02, B-03, B-19).
- `TokenStatus.secure` is `None` on Windows; the ACL is not validated
  (`api/authentication.py:40-48`, `:175-180`).
- No exceptional private-owner authority is approved or implemented.
- A future profile resolver must never allow a profile mapping to Natasha.

### 11.3 Unresolved Natasha decision

The contract does not decide whether a future Companion service may issue a
Natasha capability. It requires a separate approved design and OS-boundary
evidence. D-07 must not create a second private-owner exception.

The corrected DA-01 alignment is explicit: exceptional private-owner authority is
a **restricted capability of the approved Natasha Companion Service Identity**,
not an eighth identity and not a profile. It does not exist today and is not
approved by D-07. U-14 is the decision point; default is **deny**.

---

## 12. Adversarial test matrix (specification only)

**None of these tests was executed in this phase.** A row is a proposed test, not
a passed test. "Path untouched" means the test must prove no owner-specific
directory/database was resolved or opened.

| # | Scenario / attack | Preconditions and input | Expected decision | Expected audit | Path untouched | Platform / required evidence |
|---|---|---|---|---|---|---|
| T-01 | Valid principal + valid single mapping | Valid token/principal; profile bound to one owner; request own record | Allow | resolution/access event | No (own path may open) | All platforms; token + mapping fixture |
| T-02 | Unknown profile | Valid principal; unknown `profile_id` | Deny | `profile.unknown` | Yes | All; negative fixture |
| T-03 | Profile with no mapping | Valid profile; no binding | Deny | `mapping.missing` | Yes | All |
| T-04 | Profile mapped to two owners | Two active mappings | Deny | `mapping.ambiguous` | Yes | All |
| T-05 | Invalid/untrusted issuer | Forged token/issuer | Deny | `auth.issuer_denied` | Yes | All |
| T-06 | Expired session | Expired session timestamp | Deny | `session.expired` | Yes | All |
| T-07 | Revoked session | Session revoked | Deny | `session.revoked` | Yes | All |
| T-08 | Profile switch with old session active | Old session for profile A; switch to B | Deny old session for A | `session.profile_mismatch` | Yes | All |
| T-09 | Two concurrent profiles, separate owners | Sessions A/B concurrently | Each allow only own owner | separate resolution events | No (each own path) | All; concurrency harness |
| T-10 | Caller forges `owner` in payload | Valid token; body owner = another owner | Deny target write; own write allowed | `mapping.owner_forgery_denied` | Yes for target | All |
| T-11 | Caller changes profile id in request | Valid token for A; request names B | Deny | `session.profile_mismatch` | Yes | All |
| T-12 | Mapping revoked during active operation | Preconditions: operation resolved; path may be open; revoke before commit | Abort/rollback; no durable commit; deny after revocation | `mapping.revoked` | **Pre-resolution: yes. Post-resolution: path may be open; no commit and verified rollback** | All; transaction/rollback test |
| T-13 | Mapping modified with two sessions | Two sessions on revision 1; change to 2; old session attempts write | Old session denied/re-resolve; new allowed | `mapping.revision_changed` | **Pre-resolution: yes. Post-resolution: path may be open; no commit** | All; CAS/race harness |
| T-14 | Resolver/mapping store unavailable | Store offline/error | Deny (503/403) | `resolver.unavailable` | Yes | All |
| T-15 | Stale mapping revision | Session revision 1; current 2 | Deny | `mapping.stale` | Yes | All |
| T-16 | Profile rename without identity change | Rename display name | Allow same owner | `profile.renamed` | No (own path) | All; assert profile_id stable |
| T-17 | Profile deletion with outstanding sessions | Delete/tombstone profile | Deny old sessions; retain data | `profile.tombstoned` | Yes | All |
| T-18 | Owner reassignment without authority | Attempt reassign | Deny | `owner.reassignment_denied` | Yes | All |
| T-19 | Ordinary actor attempts Natasha | Non-private principal -> Natasha | Deny | `private.denied` | Yes | All; application test |
| T-20 | Main model attempts Natasha | Main-model principal -> Natasha | Deny | `private.denied` | Yes | All; application test |
| T-21 | Exceptional private-owner authority | **No approved exception exists** | **Deny today**; no allow path | `private.denied` | Yes | All; application test. A scoped allow may be tested only after a separate approved DA capability |
| T-22 | Platform evidence parity | Same T-01..T-21 on Linux and Windows | Same logical decision where applicable; Windows OS-control differences must be explicitly evidenced | platform/evidence tag | Yes on denial | **No single test; §14.1/§14.2 Windows matrix is the evidence gate** |

### 12.1 Test evidence rules

The **Platform / required evidence** column is the pass evidence. "All" means
both Linux and Windows, with the platform-specific evidence described in §14; a
Linux pass alone is not Windows evidence.

- A Linux pass does **not** prove Windows ACL, service identity, named-pipe,
  impersonation, or SID behavior.
- A unit test with a fake resolver proves the resolver contract, not an OS
  boundary.
- T-21 must not be marked passed unless an approved exception exists; none is
  evidenced today.
- T-12/T-13 must prove no durable commit after revocation, not merely a raised
  exception.
- T-10/T-11 must assert that the target owner's path was never opened.

### 12.2 Added adversarial vectors (T-23–T-40)

These are added by D-07.03 to cover the D-07.02 omissions. None executed.

| # | Scenario | Expected decision | Required evidence |
|---|---|---|---|
| T-23 | Mapping-store corruption: malformed row, truncated value, unknown owner | Deny; no path open | `mapping.corrupt`; store verifies before use; no partial mapping accepted |
| T-24 | Partial write/atomic rename failure during mapping create/revoke | No half-active mapping | Transaction/CAS test; old state intact; temp file absent |
| T-25 | CAS conflict: two writers update the same revision | One wins; loser denied/retries | Revision unchanged for loser; no lost update |
| T-26 | Profile restored while an old session exists | Old session denied or revalidated; no silent remap | `session.profile_mismatch`/`profile.restored`; stable ID |
| T-27 | Token rotation during an active request | Active request completes before cutover or is denied at commit | No write under old token after cutover; audit correlation |
| T-28 | Background task survives initiating session | Task revalidates; stops on revocation | Denial at next stage; no orphan write |
| T-29 | Resolver cache poisoning/stale cache | Deny; no stale allow | Cache key includes revision; poisoned entry rejected |
| T-30 | Audit write failure on an allow | Fail closed; no owner access | `audit.write_failed`; no path open |
| T-31 | Audit write failure on a deny | Deny still returned; local alert; not claimed audited | Separate alert; no allow |
| T-32 | Unauthorized approver or self-approval | Deny mapping change | No approval record; audit rejection |
| T-33 | Profile ID collision/reuse | Refuse creation; never merge | Unique constraint; no overwrite |
| T-34 | Owner reassignment request and rollback | Deny without U-05 approval; with approval, new revision and rollback evidence | Old binding superseded, session invalidation, audit |
| T-35 | Revocation between background-task stages | Deny later stage | No second-stage write; audit correlation |
| T-36 | Audit correlation across a mapping change | Same correlation chain across request/task/mapping | Joinable audit records |
| T-37 | Mapping store read-only/unavailable at startup | Deny; no legacy fallback | `resolver.unavailable`; no default owner |
| T-38 | Mapping create for disabled/tombstoned profile | Deny | `profile.disabled`/`profile.tombstoned`; no binding |
| T-39 | Profile rename collision | Allow only distinct IDs; no identity merge | Stable IDs; no duplicate active mapping |
| T-40 | Same profile ID from two OS users | Deny unless an approved shared-owner model exists | OS principal + profile binding mismatch |

**Windows-only vectors** are in §14.2; Linux results do not satisfy them.

---

## 13. Gap register

| ID | Severity | Affected component | Evidence | Current behavior | Required behavior | Failure/exploit scenario | Blocks D-07? | Remediation / dependencies |
|---|---|---|---|---|---|---|---|---|
| D07-G01 | Critical | Profile identity and storage | No `ApplicationProfile`; `api/config.py:42-69` actor is an owner; UI menu is preferences only (`ui/src/components/profile-menu.tsx:14-49`); user persona is prompt-only (`core/romance/model.py:110-161`; `gui/romance.py:529-556`) | No profile record, id, status, or lifecycle | Stable profile id, lifecycle, persistence, status | A user or service cannot be distinguished from a Memory Owner; profile isolation cannot be expressed | Yes | Define profile model and lifecycle; keep display name and user persona separate. Depends on D-07 contract approval |
| D07-G02 | Critical | API authentication and `MemorySession` | `ApiConfig.actor` is both principal and owner; token returns it (`api/authentication.py:231-245`; `api/server.py:182-192`) | One service actor is used directly as the owner | Principal -> profile -> owner chain | A service credential becomes owner authority; no profile-level separation or revocation | Yes | Introduce trusted principal/profile resolution; stop using actor as owner. Depends on G01/G03 |
| D07-G03 | Critical | `open_session` and memory boundary | `open_session` takes an actor string; public owners need no capability (`core/memory_api.py:1119-1147`; `core/trusted_identity.py:172-198`) | Caller can supply a public owner string; private owner needs a capability | Resolver returns one `ResolvedIdentity`; raw owner not accepted | Caller substitutes a public owner or bypasses profile resolution | Yes | Design resolver boundary; integrate before memory access. Depends on G01/G02 |
| D07-G04 | High | `LocalApiServer` and session | One `_session`; `ThreadingHTTPServer` (`api/server.py:70-76`, `:83-107`, `:704-708`) | All HTTP request threads share one actor/session | Per-request/per-profile binding or an explicitly serialized single-principal service | Concurrent requests cannot be isolated by profile; a future profile switch would cross conversations | Yes | Session model redesign and concurrency tests. Depends on G02/G05 |
| D07-G05 | High | Token and session lifecycle | `ApiToken` has only actor/token (`api/authentication.py:63-71`); token valid until rotate (`:184-245`); session closes only explicitly (`core/memory_api.py:549-555`) | No TTL, issuer, audience, renewal, or revocation list | TTL/issuer/audience, revocation, renewal, profile binding | A stolen token is replayable; a revoked profile/session can continue until restart/rotation | Yes | Token/session lifecycle design; B-12. Depends on G02/G03 |
| D07-G06 | High | Audit | Audit has no mapping/profile/revision/correlation fields (`core/learning_audit.py:80-119`) | Audit records actor/owner/detail/record id/time only | Mapping events, revision, correlation, denial audit | Mapping changes and profile denials are not traceable to a mapping decision | Yes | Extend audit vocabulary/records under separate authorization. Depends on G01/G02 |
| D07-G07 | Medium | Low-level storage/path APIs | `StorageRegistry.memory_path`/`learning_dir` have no actor (`core/storage_registry.py:270-275`); unbound registry returns paths (`core/memory_api.py:269-294`); `LongTermMemory` raw seam (`core/long_term_memory.py:235-265`) | Internal callers can resolve a path without a bound reader | Only resolver-issued identity may lead to an owner path; no external route | A future resolver bypass or internal path disclosure; hostile in-process code is already out of scope | Conditional | Fence low-level APIs; keep them internal/test-only; add negative tests. Depends on G03 |
| D07-G08 | Medium | API config and token provisioning | `ApiConfig` accepts `natasha` (`api/config.py:65-69`); `TokenStore` accepts it (`api/authentication.py:99-103`); server refuses (`api/server.py:186-192`; test `tests/test_r6_a0_7_trusted_identity.py:187-194`) | A private token can be provisioned, but the ordinary API will not start | Ordinary API config/token should reject private actor up front | A future service could reuse a provisioned private token without the intended private-service boundary | No (defense-in-depth) | Reject private actor at config/provision; keep future private service separate. Depends on G10 |
| D07-G09 | High | Windows identity, ACL, service | Token ACL unverified (`api/authentication.py:40-48`, `:175-180`, `:303-312`); CI tests Ubuntu only (`.github/workflows/ci.yml:11-15`); Windows portable smoke only (`:78-113`); B-02/B-03/B-19 (`docs/architecture/R6_A0_17_B01_B20_BLOCKER_REFERENCE.md:20-21`, `:37`) | Windows file inherits profile ACL; no SID/token/ACL/service test | SID/token/ACL/no-logon/named-pipe tests on Windows | Another local principal may read the token or spoof service identity; Linux evidence would not detect it | Yes for Windows acceptance | Windows identity test plan; no Linux equivalence claim. Depends on G10/G13 |
| D07-G10 | High | Privileged identities | Local API context has `allowed_private_actors=()` (`api/server.py:186-192`); approved bootstrap services are only local-api/evaluation/tests (`core/trusted_identity_bootstrap.py:32-40`); Broker/Companion/`fayd-admin` unimplemented (`docs/architecture/R6_A0_17_B01_B20_BLOCKER_REFERENCE.md:20-29`) | No Broker, Companion, `fayd-admin`, or approved private exception | Explicit service/admin/exception identities with separate authority | A component that can authenticate is mistaken for admin/private authority | Yes | DA-01/DA-05/DA-10 design; implement only under separate authorization. Depends on G09 |
| D07-G11 | High | Profile lifecycle and session | User persona switch is prompt-only (`core/romance/characters.py:293-329`); no auth session link | No profile-switch, rename, disable, delete, or restore session semantics | Lifecycle rules and session invalidation | A disabled/deleted profile can appear active; a stale session can act for the old profile | Yes | Adopt §6 lifecycle; test profile switch/delete. Depends on G01/G04 |
| D07-G12 | Medium | `default_session` callers | `core/memory_api.py:1150-1176`; GUI/CLI call it (`gui/service.py:701-711`; `gui/cognition.py:50-57`; `cli/cognition.py:60-67`) | A memory failure returns `None` and callers continue without durable memory | Resolution failure must be explicit and fail closed; no default-owner fallback | A future resolver failure could be hidden behind a memoryless or default-owner path | Conditional | Separate "no durable memory" from "profile resolution failed"; never fall back to main owner. Depends on G03 |
| D07-G13 | High | Bearer token secret and authority | `api/authentication.py:88-120`, `:184-245`; `docs/architecture/PHASE_5A_R5_01_TRUSTED_AUTHORITY.md:15-21`; B-01 | One shared secret; no per-profile revocation; hostile in-process Python can read it | Per-profile/session authority, secure secret storage, revocation | Same-user process reads the token; replay; no profile-specific revocation | Yes for security acceptance | Token/session redesign; Windows DPAPI/keychain later; independent review. Depends on G05/G09 |
| D07-G14 | Medium | Existing data and migration | No mapping store; [M.16E D-05](PHASE_3M_16E_GRAPH_OWNERSHIP_APPROVALS.md) says quarantine ownerless legacy, no auto-assignment | No profile/owner mapping evidence | Verified provenance + explicit adoption; no default owner | Automatic assignment misattributes legacy data to the wrong owner | Yes | D-05/D-09 sequencing; no bulk migration. Depends on G01/G03 |

### 13.1 Classification

- **Confirmed implementation gaps:** D07-G01–G06, G09–G11, G13.
- **Documentation/policy gap:** D07-G08 (private actor accepted earlier than needed).
- **Unverified assumption:** no existing profile-to-owner mapping; no OS identity.
- **Platform-specific evidence gap:** D07-G09.
- **Historical finding already addressed:** owner read policy, self-only writes,
  private-owner capability guard, private audit redaction.
- **Separate decision required:** mapping store shape, reassignment authority,
  `fayd-admin`/Broker/Companion identities, token lifetime, Windows ACL.

No previously resolved finding is reopened here. This is not a broad security
audit.

### 13.2 D-07.02 findings disposition

The D-07.02 review identified 14 findings. This revision addresses them in the
contract; none is a closed implementation finding because no code was changed.

| ID | D-07.03 disposition | Contract location |
|---|---|---|
| D07-G01 | Profile model/lifecycle specified | §5.2, §6.4 |
| D07-G02 | Principal -> profile -> owner chain specified | §5.1–5.5 |
| D07-G03 | Resolution/path boundary named | §5.5, §7 |
| D07-G04 | Per-request/per-session consistency specified | §8 |
| D07-G05 | Expiry/rotation/revocation specified | §8.3 |
| D07-G06 | Audit fields/events/failure specified | §9 |
| D07-G07 | Internal APIs named; external route forbidden | §5.5 |
| D07-G08 | Private actor config refusal remains a recommendation | §11, U-14 |
| D07-G09 | Windows evidence plan specified | §14.2 |
| D07-G10 | Privileged identities/DA mapping clarified | §10 |
| D07-G11 | Profile disable/delete/restore specified | §6.2, §6.4 |
| D07-G12 | `default_session` refusal specified | §5.5, §7 |
| D07-G13 | Token/session security remains an owner decision | U-07/U-08 |
| D07-G14 | Migration/no-auto-assignment outline added | §18 |

These are **corrections selected for review**, not accepted remediations.

---

## 14. Linux/Windows evidence separation and Windows evidence plan

### 14.1 Platform evidence matrix

| Evidence class | Current evidence | What it proves | What it does not prove |
|---|---|---|---|
| Source-code evidence | `api/authentication.py`, `api/server.py`, `core/memory_api.py`, `core/learning_isolation.py` | Python code paths and guards | Runtime behavior on Windows |
| Linux unit/integration evidence | `tests/test_local_api.py`, `tests/test_r6_a0_7_trusted_identity.py`, `tests/test_security_phase5a_r5.py`, `tests/test_owner_isolation_r1.py` | Linux behavior with test roots | Windows ACL, SID, service, named-pipe, impersonation |
| Windows implementation evidence | Only stdlib token file behavior; `_chmod` is a no-op on Windows (`api/authentication.py:303-312`) | The file inherits the profile ACL | That the ACL is correct or restrictive |
| Windows integration-test evidence | **None found** | Nothing | Windows identity/isolation behavior |
| Production operational evidence | **None found** | Nothing | Production readiness |

**CI fact:** the test job runs `ubuntu-latest` for Python 3.12/3.13
(`.github/workflows/ci.yml:11-15`). The Windows job builds a portable bundle and
runs `paths`, `demo`, and `selfcheck` only (`:78-113`). It does not run the
identity/API tests.

Therefore this document makes **no** claim that Linux tests prove Windows
authentication, service identity, ACL, named-pipe, or impersonation behavior.

### 14.2 Windows evidence plan (not executed)

**Required environment:** Windows 11 (supported build), x64; one privileged
administrator account, one standard local user, one dedicated service account;
NTFS volume; local loopback only; PowerShell 7 and `icacls` available; no network
share. A clean VM snapshot and a documented build hash are required.

| ID | Test objective | Required evidence | Pass criteria | Failure evidence |
|---|---|---|---|---|
| W-01 | SID and process identity | `whoami /all`, process token SID, elevation state, session id | Expected SID, expected service account, no unexpected elevation | Different SID/elevation |
| W-02 | Token-file ACL positive | `icacls` token path; read as owner | Only intended SID/service has access | Extra allow ACE |
| W-03 | Token-file ACL negative | Read attempt as standard user; `icacls`; event log | Access denied; no content disclosed | Any read success |
| W-04 | Service identity and logon | `sc qc`, service SID, token groups, service start log | Service runs as configured account; no interactive logon | Wrong account or privilege |
| W-05 | Named Pipe DACL | Pipe security descriptor; local allowed client; remote client attempt | Local intended client allowed; remote rejected | Remote allow or missing DACL |
| W-06 | Impersonation boundary | Client identity, impersonation level, operation result | No privilege increase; owner remains derived from trusted context | Identity confusion/elevation |
| W-07 | Service-to-service authorization | Broker/Companion call matrix; allow/deny audit | Only approved operation/owner scope allowed | Cross-owner or admin-by-connection |
| W-08 | Failure and recovery | Missing token, wrong ACL, service restart, store unavailable | Fail closed; no default owner; recovery documented | Silent fallback |
| W-09 | Audit and event integrity | Windows event/audit store, ACL on audit path, tamper attempt | Append-only evidence; tamper denied/detected | Modifiable/deletable audit |
| W-10 | Revocation and session race | Revoke during active request/task; restart; reconnect | No durable write after revocation; revalidation denies | Orphan write |

**Evidence to retain:** command transcript, raw command output, file/ACL hashes,
event-log exports, service configuration, build identifier, timestamp, operator,
and VM snapshot id. Evidence is retained with the PR/issue and referenced from the
D-07 acceptance record; it is not committed if it contains secrets.

**Claims that cannot be accepted without Windows execution:** SID correctness,
ACL restrictiveness, service identity, named-pipe remote rejection, impersonation
boundary, Windows audit integrity, and Windows-only failure recovery. Linux
results are not a substitute.

---

## 15. Owner-directed decisions U-01–U-15

The D-07.03 package recommended options; D-07.04 records the owner-directed
selection under the owner's delegation. The authoritative register is
[`PHASE_3M_16F_D07_DECISION_RECORD.md`](PHASE_3M_16F_D07_DECISION_RECORD.md).
The historical recommendations remain in the package and are not erased.

**None of these selections is implementation authorization, security acceptance,
or D-07 acceptance.** A conditional selection cannot become effective until its
separate DA dependency is approved.

| ID | Selected architecture | Status | Conditional dependency |
|---|---|---|---|
| U-01 | Local Application Profile in the OS user context; distinct from principal, owner, persona, and transport | `OWNER-DIRECTED — SELECTED` | None for this model |
| U-02 | Strict 1:1; no owner sharing; no reassignment in initial scope | `OWNER-DIRECTED — SELECTED` | Separate architecture decision for departure |
| U-03 | Server-generated 128-bit opaque ID; no reuse; tombstone; stale references fail closed | `OWNER-DIRECTED — SELECTED` | None |
| U-04 | `fayd-admin` proposes; distinct Owner/Group approves; immutable ApprovalRecord; no self-approval | `CONDITIONALLY SELECTED — DA APPROVAL REQUIRED` | `fayd-admin` authority, bootstrap, and auth DA |
| U-05 | Reassignment disabled initially; future privileged revision/rollback only | `OWNER-DIRECTED — SELECTED` | Separate DA if enabled |
| U-06 | Versioned SQLite in approved data root; atomic/CAS/corruption-deny/backup | `OWNER-DIRECTED — SELECTED` | Schema/migration authorization separate |
| U-07 | OS/Broker-backed target; bearer secret insufficient long-term; transitional token constrained | `CONDITIONALLY SELECTED — DA APPROVAL REQUIRED` | OS/Broker/service identities; Windows evidence |
| U-08 | 8 h session / 30 min idle / 30 d token; rotation, revocation, revalidation | `OWNER-DIRECTED — SELECTED` | B-12; implementation evidence pending |
| U-09 | Immutable snapshot; revision/token/revocation generations; revalidate before writes | `OWNER-DIRECTED — SELECTED` | None |
| U-10 | Soft tombstone; no ID reuse; separate retention scopes; integrity-preserving backup | `OWNER-DIRECTED — SELECTED` | Retention periods pending governance |
| U-11 | No auto-attribution; quarantine; no bulk migration; D-05/D-09 exactly | `CONDITIONALLY SELECTED — EXISTING DA AND MIGRATION AUTHORIZATION REQUIRED` | D-05/D-09 and transition authorization |
| U-12 | SID + explicit ACL + service identities + Named Pipe DACL + negative tests | `CONDITIONALLY SELECTED — DA APPROVAL AND WINDOWS EVIDENCE REQUIRED` | B-02/B-03/B-19; W-01–W-10 |
| U-13 | Separate admin auth + re-auth + audit + no implicit elevation | `CONDITIONALLY SELECTED — DA APPROVAL REQUIRED` | B-11 and governance |
| U-14 | **DENY**; no eighth identity; future restricted capability only by DA | `OWNER-DIRECTED — DENY SELECTED` | Separate DA for any future exception |
| U-15 | Separate append-only security audit; allow fails closed; deny returns with alert | `CONDITIONALLY SELECTED — DA RETENTION GOVERNANCE REQUIRED` | B-15 and retention governance |

### 15.1 Selection consequences in this contract

- §5 describes the selected `TrustedIdentityBoundary` and contract objects; none
  exists yet.
- §6.1–6.4 describe selected identity, lifecycle, and 1:1 mapping semantics.
- §6.5–6.6 describe selected authority and persistence, subject to U-04/U-06.
- §7–§9 describe the selected fail-closed, session, and audit rules.
- §10 preserves DA-01's seven identities; U-14 selects DENY.
- §14.2 and §19 define the Windows and independent-review evidence still owed.
- T-01–T-40 and W-01–W-10 remain specifications, not executed evidence.

---

## 16. D-07 acceptance checklist

| Requirement | Status | Evidence / gap |
|---|---|---|
| D-07.04 owner-directed selections recorded | **RECORDED** | Decision record; not acceptance |
| One authoritative trusted principal source | **PARTIAL** | TokenStore verifies one actor (`api/authentication.py:231-245`); no profile principal |
| Explicit profile identity contract | **SELECTED — NOT IMPLEMENTED** | §6.4 selected; no record/store |
| Exactly-one-owner mapping semantics | **SELECTED — NOT IMPLEMENTED** | §6.1–6.3 selected; no mapping store |
| Mapping authority and approval evidence | **CONDITIONALLY SELECTED** | §6.3/§9; U-04 DA and approval evidence pending |
| Mapping persistence and recovery | **SELECTED — NOT IMPLEMENTED** | §6.6/U-06; no schema or store |
| Trusted server-side resolution and path boundary | **SELECTED — NOT IMPLEMENTED** | §5.5 selected; no resolver |
| Defined mapping lifecycle and revocation | **SELECTED — NOT IMPLEMENTED** | §6.2 status table; no implementation |
| Fail-closed before path resolution | **PARTIAL** | Strong for private owner; selected profile cases not implemented |
| Session consistency and race handling | **SELECTED — NOT IMPLEMENTED** | §8/U-09; no session/revision implementation |
| Audit events, failure, and correlation | **CONDITIONALLY SELECTED** | §9/U-15; vocabulary/fields absent; retention DA pending |
| Natasha private-owner denial | **PARTIAL — DENY SELECTED** | Application-level denial/capability verified; U-14 denies exception; no OS boundary |
| Explicit privileged-identity separation | **DESIGN ONLY** | DA-01 alignment; no Broker/Companion/`fayd-admin` implementation |
| Adversarial test coverage | **SPECIFIED ONLY** | T-01–T-40; none executed |
| Windows evidence | **ABSENT** | §14.2 plan; W-01–W-10 not executed |
| Independent identity/authorization review | **NOT PERFORMED** | D-07.02 was internal; D-07.04 is not a review |

### 16.1 Acceptance rule

D-07 is **not** complete because this document exists or because the owner directed
the selections. It is complete only when:

1. every conditional decision has its separate DA resolved or is explicitly
   descoped;
2. every required item has actual implementation and security evidence;
3. T-01–T-40 and W-01–W-10 have been executed as applicable; and
4. a genuinely independent identity/authorization review accepts the contract.

### 16.2 Review readiness

Revision 3 is ready for **independent review**, but it is **not ready for D-07
acceptance or implementation**. It must not be described as independently
reviewed, Windows-validated, or implemented.

---

## 17. Implementation prerequisites

No implementation is authorized by D-07.04. Before any resolver or profile
binding work, the following must be separately authorized and evidenced:

1. Resolve or explicitly descope the conditional DAs: U-04, U-07, U-11, U-12,
   U-13, and U-15.
2. Provide the pending policy/implementation evidence for U-08 and U-10.
3. Accept the revised D-07 contract after a genuinely independent
   identity/authorization review.
4. Authorize the profile identity record/store and stable identifier source.
5. Authorize the mapping store, revision, lifecycle, and approval-evidence design.
6. Authorize the trusted principal source and token/session model.
7. Define per-request/per-profile session binding and concurrency behavior.
8. Define fail-closed integration before every owner-path resolution.
9. Define mapping/profile audit events, failure behavior, and correlation ids.
10. Approve privileged identities (`fayd-admin`, Broker, Companion, exceptional
    private authority) separately; U-14 currently denies an exception.
11. Provide Windows SID/token/ACL/named-pipe/no-logon test evidence.
12. Keep D-05 quarantine and D-09 staged compatibility sequencing; no automatic
    owner assignment or bulk migration.
13. Preserve M.16B/M.16C transaction, rollback, and generation-integrity behavior.

**No GraphSession, GraphScope, GraphView, graph API, graph UI, schema, database,
migration, owner assignment, or Natasha change is authorized by this phase.**

---

## 18. Migration and compatibility outline (non-executing)

This is a sequencing outline, not a migration. No data was read or changed.

| Data class | Current state | Selected future state | Migration rule |
|---|---|---|---|
| Existing owner-scoped memory/learning data | Real data under existing owner paths | Unchanged | Never auto-attribute; keep owner marker and path |
| Legacy ownerless records | Quarantined by D-05 | Remains quarantined | No automatic attribution; explicit adoption only |
| Application Profile records | Do not exist | New records with stable IDs | No backfill from display names; explicit creation |
| Profile-owner mappings | Do not exist | New versioned bindings | No inferred mapping; explicit approval |
| Fixed-actor API deployment | One configured actor is the owner | Legacy single-owner mode until explicit mapping | No behavior change without separate authorization |
| v1 memory data | v1 read-only import per D-09 | v2 writes with v1 import | No bulk migration; staged compatibility |
| Natasha private data | Private, guarded | Unchanged | No access, copy, or mapping |

**Required distinctions:**

- Existing data is not profile data.
- A profile record is not an owner record.
- A mapping record is not a memory record.
- Legacy behavior is not evidence of a future mapping.
- Any future migration requires separate authorization and backup/restore proof.

**Prohibited in D-07.03 and D-07.04:** database writes, migrations, backup changes, owner
assignment, profile creation, mapping creation, and Natasha access.

---

## 19. Independent review handoff

### 19.1 Review status

D-07.02 was an **internal second-pass review by the same agent that authored
D-07.01**. It is not independent. D-07.03 and D-07.04 are authoring/editing
passes, not reviews. Their findings are used as corrections and selections, but
no verdict is converted into approval.

### 19.2 Reviewer independence

A genuinely independent reviewer must:

- be a different person/agent from the D-07.01 author and the D-07.03/D-07.04
  editor;
- have identity, authorization, and local-desktop security experience;
- have access to the repository, D-07.01–D-07.04, DA-01–DA-10, and R6-A0.17;
- inspect code, tests, schemas, and documents, not only prose;
- declare conflicts of interest;
- sign a review record with scope, date, findings, residual risk, and verdict.

**No reviewer has been engaged, fabricated, or claimed.**

### 19.3 Handoff package

The reviewer receives:

1. This revised contract (Revision 3).
2. [`PHASE_3M_16F_D07_DECISION_RECORD.md`](PHASE_3M_16F_D07_DECISION_RECORD.md)
   and the U-01–U-15 provenance.
3. The historical D-07.01 analysis and D-07.02 internal review.
4. D-01–D-09 and DA-01–DA-10, without alteration.
5. The existing implementation evidence named in §3.
6. T-01–T-40, including the corrected negative controls.
7. W-01–W-10, explicitly marked **not executed**.
8. Remaining architectural/security limitations: same-OS-user threat, shared
   bearer secret, local single-user separation of duties, non-connected UI, and
   absent Windows evidence.

### 19.4 Required independent checks

- Contract consistency and implementability.
- Principal/profile/owner separation.
- Mapping authority and separation of duties.
- Persistence/atomicity/CAS/corruption/backup.
- Session/revocation/background-task consistency.
- Path-boundary reconciliation.
- Audit failure and correlation.
- DA-01 conformance and Natasha privacy.
- Test-plan adequacy and negative controls.
- Windows evidence review, or an explicit deferral recorded as unverified.
- Whether any selection silently changed an approved D/DA decision.

### 19.5 Windows evidence ownership

Windows execution must be performed on a Windows 11 environment by an operator
with access to the required accounts; evidence is retained as described in §14.2.
Until then, every Windows claim remains **unverified**.

---

## 20. References

- [`PHASE_3M_16D_GRAPH_OWNERSHIP_DECISIONS.md`](PHASE_3M_16D_GRAPH_OWNERSHIP_DECISIONS.md)
  — historical D-01–D-09 analysis and D-07 hard gate.
- [`PHASE_3M_16E_GRAPH_OWNERSHIP_APPROVALS.md`](PHASE_3M_16E_GRAPH_OWNERSHIP_APPROVALS.md)
  — approved L1 direction and the open D-07 mapping prerequisite.
- [`R6_A0_17_AUTHORIZATION_BOUNDARIES.md`](R6_A0_17_AUTHORIZATION_BOUNDARIES.md)
  — approved identity separation and authorization boundaries.
- [`R6_A0_17_OWNER_APPROVAL_PACKAGE.md`](R6_A0_17_OWNER_APPROVAL_PACKAGE.md)
  — DA-01–DA-10 and P-15 design records.
- [`R6_A0_17_B01_B20_BLOCKER_REFERENCE.md`](R6_A0_17_B01_B20_BLOCKER_REFERENCE.md)
  — B-01, B-02, B-03, B-06, B-09, B-11, B-12, B-14, B-15, B-19, B-20 status.
- [`PHASE_5A_R5_01_TRUSTED_AUTHORITY.md`](PHASE_5A_R5_01_TRUSTED_AUTHORITY.md)
  — supported threat model and hostile in-process Python limitation.
- [`PHASE_4B_APPLICATION_INTEGRATION.md`](PHASE_4B_APPLICATION_INTEGRATION.md)
  — Windows ACL limitation and token-file reporting.
- [`PHASE_4A_LOCAL_API.md`](PHASE_4A_LOCAL_API.md)
  — local API, token, and loopback boundaries.
- [`PHASE_3M_16F_D07_INDEPENDENT_REVIEW.md`](PHASE_3M_16F_D07_INDEPENDENT_REVIEW.md)
  — historical D-07.02 internal review; not independent.
- [`PHASE_3M_16F_D07_OWNER_DECISION_PACKAGE.md`](PHASE_3M_16F_D07_OWNER_DECISION_PACKAGE.md)
  — U-01–U-15 historical recommendations and D-07.04 owner-directed selections.
- [`PHASE_3M_16F_D07_DECISION_RECORD.md`](PHASE_3M_16F_D07_DECISION_RECORD.md)
  — authoritative decision register with provenance, status, dependencies,
  evidence, and implementation-authorization state.

---

## 21. Final status

No implementation, owner assignment, profile binding, schema change, database
change, migration, graph ownership work, or Natasha privacy change was performed
in this phase. The next step is genuinely independent identity/authorization
review of the revised contract and decision record; conditional decisions still
need their separate DA and evidence. No resolver or graph ownership
implementation is authorized.

**D-07: DESIGN PROPOSED — ACCEPTANCE PENDING.**
