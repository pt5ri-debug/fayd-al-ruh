# D-07 — Windows Security Evidence Assessment (W-01 to W-10)

**Document classification:** Security evidence / read-only assessment record
**Assessment status (as delivered):** **`COMPLETED — EVIDENCE COLLECTION AND STATIC REVIEW`**
**Disposition recorded by the project:** **`COMPLETED WITH LIMITATIONS`** — **not** `PASSED`,
**not** `SECURITY VERIFIED`, **not** D-07 acceptance.
**D-07 status:** **`DESIGN PROPOSED — ACCEPTANCE PENDING`** (unchanged)
**Project governance status:** `OWNER EDITION GOVERNANCE DECISIONS APPROVED — INDEPENDENT REVIEW PERFORMED (INSUFFICIENT EVIDENCE)`
**Date recorded:** 2026-12-29 · **Baseline:** `main` @ `3ebe0ee`

> **What this document is.** The Windows evidence assessment as it was delivered to the
> project, preserved verbatim in Part A, followed by a reconciliation the project added
> (Part B) and the resulting register impact (Part C).
>
> **What it is not.** It is not a pass, not a certification, not an independent review, and
> not an authorization to implement the deferred components. Windows acceptance for D-07
> remains **open**: the contract's W-01–W-03 require tests against the *token file* on the
> *target owner account*, and neither was exercised.

---

## Provenance and context (read before Part A)

| Field | Value |
| --- | --- |
| Produced by | a read-only PowerShell + static-source assessment on a Windows host |
| Execution context | a **Codex sandbox** environment (its own accounts, group, and pipe) — **not** the Owner Edition target account |
| Delivered | 2026-12-29, by the project owner, for filing |
| Modifications | none to the project: no files, permissions, accounts, services, pipes, databases, or system configuration were changed by the assessment |
| Delivered text coverage | §1–§4, with detailed findings for **W-01 … W-08**. The delivered text ends inside W-08; **W-09 and W-10 have no detailed findings in it** (the summary table records `Not Verified` / `Not Testable`) |
| Formatting note | blank-line spacing normalised for this record; **wording unchanged** |

**Context caveat that changes how the evidence may be used.** The session inspected was a
sandbox identity on a development host. Evidence about *that* identity and *that* ACL
describes the sandbox, not the owner's machine and not the application's own process token.
It is therefore **initial, contextual evidence** — never a substitute for W-01–W-03 run as
the contract specifies.

---

# Part A — The assessment as delivered

## 1. Executive Summary

This report consolidates the available evidence collected for Windows verification
requirements W-01 through W-10.

The assessment was conducted through read-only PowerShell commands and static source-code
inspection in the local Fayd Al-Ruh repository.

No project files, Windows permissions, accounts, services, named pipes, databases, or system
configurations were modified during this assessment.

The results establish partial evidence of the current Windows user identity and filesystem
access configuration. However, several requirements cannot be verified because the
corresponding Fayd Al-Ruh runtime components have not been implemented or were not found in
the inspected environment.

**Overall conclusion:**

The available evidence does not establish a complete, operational, Windows-enforced D-07
trusted owner-mapping boundary.

D-07 remains a mandatory prerequisite for enabling Configuration, Memory, Exchanges, and the
related Local API capabilities.

This report does not constitute final D-07 acceptance or authorization to implement the
deferred runtime components.

## 2. Assessment Methodology

The assessment used:

- Windows PowerShell identity inspection.
- Windows access-control and ACL inspection.
- Local group and account membership inspection.
- Windows service inventory and service configuration inspection.
- Named Pipe inventory.
- Process-owner inspection.
- Static source-code searches using `git grep`.
- Git working-tree status verification.

The assessment was limited to the evidence available in the inspected Windows environment and
repository checkout.

No destructive tests, permission modifications, account changes, service creation, database
operations, or revocation-race simulations were performed.

## 3. Consolidated Results

| ID | Verification Area | Result |
|---|---|---|
| W-01 | Windows SID / Process Identity | Verified — Initial |
| W-02 | Windows Token / Group Identity | Verified — Initial |
| W-03 | Filesystem ACL / Sandbox Access | Partially Verified |
| W-04 | Project Service Identity / Logon | Not Verified |
| W-05 | Named Pipe DACL | Not Verified |
| W-06 | Impersonation Boundary | Not Verifiable |
| W-07 | Service-to-Service Authorization | Not Verifiable |
| W-08 | Failure / Recovery | Not Verified |
| W-09 | Audit Integrity | Not Verified |
| W-10 | Revocation Race | Not Testable |

## 4. Detailed Findings

### W-01 — Windows SID / Process Identity

**Status: VERIFIED — INITIAL**

Evidence collected:

- The current PowerShell session was associated with the expected local Windows user account.
- `WindowsIdentity` reported an authenticated identity.
- The session reported NTLM as its authentication type.
- The impersonation level was `None`.

Assessment:

The evidence confirms the identity of the inspected Windows session.

It does not establish the identity or security boundary of a future Fayd Al-Ruh service, nor
does it prove that the application consistently derives its trusted owner from the Windows
identity.

**Limitation:** Initial session evidence only.

### W-02 — Windows Token / Group Identity

**Status: VERIFIED — INITIAL**

Evidence collected using `whoami /all`:

- The current session's group membership was inspected.
- Administrators-related groups appeared with `Deny only` attributes.
- The session reported Medium Mandatory Level.
- No membership in `CodexSandboxUsers` was observed for the current user.

Assessment:

The evidence establishes the observed Windows token and group attributes for the current
session.

It does not establish the authorization behavior of a dedicated Fayd Al-Ruh service or prove
that only an approved service identity can access future application credentials.

**Limitation:** No project-specific service token or token ACL was verified.

### W-03 — Filesystem ACL / Sandbox Access

**Status: PARTIALLY VERIFIED**

Inspected locations:

- Project root.
- `data`
- `data\learning`
- `data\characters`
- `config`

Observed ACL characteristics:

- The inspected locations were owned by the current Windows user.
- Inheritance was enabled.
- SYSTEM and Administrators had Full Control.
- The current user had Full Control.
- `CodexSandboxUsers` had inherited Read and Execute permissions, including propagation to
  child files and directories.

The `CodexSandboxUsers` group contained:

- `CodexSandboxOffline`
- `CodexSandboxOnline`

Both accounts were enabled and members of the Sandbox group.

A process-owner inventory did not identify active processes running under either account at
the time of inspection.

Assessment:

Sandbox accounts have inherited Read and Execute access to the inspected project and data
locations.

The observed ACL entries did not establish direct Write access for these accounts through the
displayed Sandbox ACE.

However, the absence of an active process at inspection time does not prove that these
accounts are never used.

**Required follow-up:**

- Determine whether this access is necessary for the intended execution environment.
- Establish the effective access of the relevant service identities when implemented.
- Verify the required positive and negative access-control tests.

No account or ACL changes were performed.

### W-04 — Project Service Identity / Logon Restrictions

**Status: NOT VERIFIED — NO PROJECT SERVICE FOUND**

A Windows service inventory was performed using Fayd, Natasha, and Broker-related search
terms.

The results included Windows system services such as:

- BrokerInfrastructure
- DevQueryBroker
- DispBrokerDesktopSvc
- MapsBroker
- NcbService
- TimeBrokerSvc
- TokenBroker

These are Windows services and were not identified as Fayd Al-Ruh project services.

No identifiable Fayd Al-Ruh, Natasha Companion, or project Broker service was found in the
inspected inventory.

Assessment:

The project service identity, service logon account, and Interactive Logon restrictions
cannot currently be verified.

The Windows `BrokerInfrastructure` service must not be confused with the project's planned
Broker service.

**Limitation:** No project service was available for verification.

No service was created or modified.

### W-05 — Named Pipe DACL

**STATUS: NOT VERIFIED — PROJECT COMPONENT NOT FOUND**

A Named Pipe inventory was performed.

No pipe matching the project-related Fayd, Natasha, Broker, or Memory identifiers was found.

The inventory included Windows and application-related pipes, including an OpenAI Codex
Sandbox pipe.

The presence of that pipe does not establish that it belongs to Fayd Al-Ruh.

Assessment:

There is no project-specific Named Pipe available for DACL inspection.

The following requirements therefore remain unverified:

- Authorized local client access.
- Unauthorized local client rejection.
- Remote client rejection.
- Correct service-to-client security boundary.

No Named Pipe was created.

### W-06 — Impersonation Boundary

**STATUS: NOT VERIFIABLE — PROJECT RUNTIME NOT FOUND**

The process inventory identified generic Windows or application processes, including:

- RuntimeBroker.exe
- PSExpressBroker.exe

These were running under the current Windows user and were not identified as Fayd Al-Ruh
project processes.

Assessment:

No project runtime or service process was available to verify the impersonation boundary.

The current PowerShell session identity does not establish that the future application service
cannot impersonate a more privileged identity or increase privileges across service boundaries.

**Limitation:** Project-specific impersonation tests cannot be conducted until the relevant
runtime exists.

### W-07 — Service-to-Service Authorization

**STATUS: NOT VERIFIABLE — REQUIRED AUTHORIZATION COMPONENTS NOT IMPLEMENTED / VERIFIED**

Static repository inspection identified references to:

- `blocked_by_d07`
- `owner_scoped`
- `health_owner_scoped`
- `owner_scope`
- `owner_resolver`

Relevant locations included:

- `api/desktop_workspaces.py`
- `core/desktop_ui.py`
- `core/memory_reference_validation.py`
- `ui/src/lib/backend/workspace-read-models.ts`

The inspected code includes read-model and validation references, as well as restrictions
associated with D-07.

However, no verified implementation of the following was established:

- Trusted `ProfileOwnerScope`.
- Application Profile to Memory Owner resolver.
- Trusted service-to-service authorization based on the approved scope.
- Runtime enforcement of the approved owner mapping.

Assessment:

The presence of owner-scoped fields or UI read-model checks does not establish an
authorization boundary.

The UI must not be treated as the authority for selecting or establishing a Memory Owner.

**Limitation:** The required authorization runtime is not available for Windows verification.

### W-08 — Failure / Recovery

**STATUS: NOT VERIFIED**

A focused static review covered three source files.

#### A. `gui/kb_manager.py`

The `KbManager` constructor initializes its selected owner using:

`self._selected = self._default_owner()`

The default selection is the first available character, identified in the source comment as
Jarvis. If no characters are available, the method returns `"jarvis"`.

This establishes the presence of a default selection in the Knowledge Base Manager.

It does not independently establish whether this selection reaches an actual memory read/write
path or bypasses an authorization boundary.

The behavior requires separate tracing before any security conclusion can be made.

#### B. `core/trusted_identity.py`

The source contains a process-local Trusted Capability mechanism.

Observed functionality includes:

- Trusted Actor issuance.
- Capability verification.
- Expiration checking.
- Revocation using a process-local revoked-nonce set.
- Private-owner access enforcement through `require_private_authority`.

The private-owner protection is relevant to Natasha access.

However, this mechanism does not establish:

- Application Profile to Memory Owner binding.
- ProfileOwnerScope revocation.
- Persistent revocation across process restarts.
- Prevention of stale owner mappings.

This mechanism must not be treated as the D-07 owner-mapping implementation.

#### C. `core/memory_reference_validation.py`

The source implements reference validation for memory records.

Observed failure conditions include:

- `graph_resolver_unavailable`
- `resolver_failed`
- `invalid_resolver_result`
- Invalid references.
- Unresolved references.

In STRICT mode, invalid or unresolved references cause rejection. Unavailable references cause
rejection when `fail_closed_unavailable=True`.

The source documentation explicitly distinguishes reference validation from authorization
decisions.

Therefore, this component validates memory-reference quality and availability; it does not
establish trusted owner authorization.

#### W-08 Conclusion

Existing failure-handling and validation mechanisms provide useful protections within their
respective scopes.

They do not prove that D-07 owner resolution fails closed when:

- The Application Profile is unknown.
- The owner mapping is ambiguous.
- The mapping is stale.
- The mapping is revoked.
- The trusted owner resolver is unavailable.

*[Delivered text ends here. W-09 (audit integrity) and W-10 (revocation race) have no detailed
findings in the delivered assessment; the summary table records them `Not Verified` and
`Not Testable` respectively.]*

---

# Part B — Reconciliation and verification (added by the project, not part of the assessment)

Everything below this line was written by the project while filing the assessment. It is
**not** part of the assessment and must not be quoted as the assessor's conclusion.

## B.1 Numbering reconciliation — the assessment's W-02/W-03 are not the contract's W-02/W-03

The contract's Windows matrix (`PHASE_3M_16F_D07_IDENTITY_MAPPING_CONTRACT.md` §14.2) defines
each W-ID by *object and test*, not by theme. Two rows diverge materially:

| Contract ID | Contract's object / required test | What the assessment actually covered | Verdict |
| --- | --- | --- | --- |
| W-01 | SID + process identity, **elevation** | the session's identity, auth type, impersonation level (assessment W-01) plus group/elevation attributes (assessment W-02) | **PARTIALLY MET — initial, sandbox context** |
| W-02 | **Token-file ACL, positive** (the bearer-token file is readable by the intended owner and no one else) | token/group membership of the *session* — the token **file was never inspected** | **NOT MET** (different object) |
| W-03 | **Token-file ACL, negative** (a standard user is *denied*) | inherited ACLs on `data`, `data\learning`, `data\characters`, `config`; no deny test performed | **NOT MET**, and see **F-1** |
| W-04 | service identity / logon | no project service exists | **NOT MET** (consistent with the approved A.5 deferral) |
| W-05 | Named Pipe DACL | no project pipe exists | **NOT MET** (deferred with the Broker) |
| W-06 | impersonation boundary | no project runtime exists | **NOT MET** |
| W-07 | service-to-service authorization | static references only | **NOT MET** |
| W-08 | failure / recovery | static review of three modules | **NOT MET** as evidence; findings recorded (F-2, F-3) |
| W-09 | audit + event integrity | no detailed finding delivered | **NOT MET** |
| W-10 | revocation + session race | not testable (no runtime) | **NOT MET** |

**Consequence.** The assessment cannot be entered against contract W-02 or W-03. Its W-01
observation is useful *initial* evidence for the identity half of W-01 only.

## B.2 Verified code facts (checked at `3ebe0ee`)

Every code citation in the assessment was re-checked in this checkout. **All of them are
accurate**; none was overstated:

| Claim | Verified |
| --- | --- |
| `gui/kb_manager.py` selects a default owner, falling back to `"jarvis"` | **confirmed** — `gui/kb_manager.py:184-187` (`self._characters[0].owner if self._characters else "jarvis"`), assigned at `:164` |
| `core/trusted_identity.py` is a process-local capability with nonce, expiry, revocation set, and `require_private_authority` | **confirmed** — `TrustedAuthority` with `_revoked: set[str]`, nonce/expiry verification, `require_private_authority` |
| `core/memory_reference_validation.py` validates references, not authorization; STRICT rejects; `fail_closed_unavailable` defaults true | **confirmed** — `MODE_STRICT`, `fail_closed_unavailable: bool = True` |
| `blocked_by_d07` / `owner_scoped` / `owner_scope` / `owner_resolver` appear in the four cited files | **confirmed** — e.g. `api/desktop_workspaces.py:392,419,663,713`; `core/desktop_ui.py:910` (`owner_scoped_connected = False`); `core/memory_reference_validation.py:466,478,503`; `ui/src/lib/backend/workspace-read-models.ts:112,128` |

## B.3 Findings

### F-1 — Inherited read access for the sandbox accounts reaches the folders that hold private data (latent exposure)

**What the assessment observed.** `CodexSandboxUsers` (`CodexSandboxOffline`, `CodexSandboxOnline`)
holds **inherited Read and Execute** on `data`, `data\learning`, `data\characters`, and `config`,
with propagation to child files.

**Why it matters here.** Those are precisely the folders that hold the project's private state:

| Folder | What lives there | Why read access matters |
| --- | --- | --- |
| `data/local_api/` | the Local API **bearer token** (`api/config.py:87-91`; `core/paths.py:695-702`) | the token authenticates as the single configured actor — reading it is reading that actor's authority |
| `data/characters/` | each character's own knowledge corpus and learning records | includes **Natasha's** private material (N-2/N-10) |
| `data/learning/` | per-owner learning stores | owner-separated by policy, not by filesystem |
| `config/` | shipped character configuration | configuration is not authority, but it is not public either |

**Severity.** *Latent and material*: no token exists until the Local API is provisioned (it is
not, and must not be), and no sandbox process was observed at inspection time. If the API is
ever provisioned on a host in this ACL state, a sandbox account could read the token and the
private stores. That is exactly the residual risk U-07 records (same-machine processes), now
with a concrete path.

**What this does *not* prove.** It does not show that a sandbox account *did* read anything,
that the target owner machine has the same ACLs, or that the application's own token file
inherits the same ACE. It also does not show write access — the assessment saw Read and
Execute only.

**Options for the reviewer/owner (not implemented, not authorized):** an explicit ACE on
`data/local_api` that removes the sandbox SIDs; provisioning the API only under a dedicated
account; or storing the token outside the project tree under a restrictive per-user location.
Each is a design change that needs its own decision.

### F-2 — A UI default owner selection exists in the Knowledge Base Manager (review question, not a bypass)

`KbManager._default_owner()` returns the first character's owner, else `"jarvis"`, and
`KbManager.characters()` offers "the seven characters and the project model" — **including
Natasha** — as selectable targets.

- It is **owner-scoped routing**, not authorization: the window fills the selected owner's own
  corpus folder, and it cannot widen a scope because no scope exists yet.
- It is nonetheless relevant to the approved model's **S-9** ("session owner selection must not
  become a UI owner-selection mechanism") and to **N-2** (Natasha's material must not reach the
  owner workspace). Whether the owner filling Natasha's *corpus* (as opposed to reading her
  *exchanges*) is acceptable is a **policy question for the reviewer**, not something this
  document decides.

### F-3 — `trusted_identity` and reference validation are not D-07, and must not be presented as it

Confirmed: `core/trusted_identity.py` is a process-local capability (Natasha's door), and
`core/memory_reference_validation.py` validates references. Neither binds a profile to an
owner, neither persists a revocation across restarts, and neither is the approved
`ProfileOwnerScope`. Any future summary that cites them as "D-07 implemented" is wrong.

## B.4 Register impact

| ID | Status before | Status after this evidence |
| --- | --- | --- |
| W-01 | MISSING | **PARTIALLY VERIFIED (Windows, initial, sandbox context)** — identity/elevation attributes observed; not the target owner account, not the app's own token |
| W-02 | MISSING | **NOT MET** — the token file was not inspected (the assessment covered a different object) |
| W-03 | MISSING | **NOT MET + F-1** — no deny test; inherited sandbox read access recorded as a latent exposure |
| W-04 | MISSING (deferred) | unchanged — no service exists (A.5) |
| W-05 | MISSING — DEFERRED (Broker) | unchanged — no pipe exists |
| W-06 | MISSING | unchanged — no runtime to test |
| W-07 | MISSING — DEFERRED (Broker) | unchanged — static references only |
| W-08 | PARTIALLY VERIFIED (Linux only) | unchanged as evidence; F-2/F-3 recorded |
| W-09 | PARTIALLY VERIFIED (Linux only) | unchanged — no finding delivered |
| W-10 | PARTIALLY VERIFIED (Linux only) | unchanged — not testable without a runtime |

**No Windows acceptance is claimed. W-02 and W-03 remain open and are the two that must be
executed next** — against the token file, on the target host, with the intended owner account
and a standard-user deny test.

## B.5 What would close W-01–W-03

1. **W-01 (target):** `whoami /user`, `whoami /all`, and `WindowsIdentity` captured from the
   *application's own* process on the owner account, showing an unelevated token and the
   expected SID — not from a sandbox shell.
2. **W-02 (token file, positive):** `Get-Acl`/`icacls` on `data/local_api/<token file>` showing
   the intended SID with access and **no** `Everyone`/`Users`/`Authenticated Users`/
   `INTERACTIVE`/sandbox ACE; the intended owner can read it, no one else can.
3. **W-03 (token file, negative):** a standard local user (and, on a host where it exists, a
   sandbox account) attempts to read it and is **denied**, with no byte disclosed; optionally
   an object-access audit event.

Evidence rules unchanged: `PASS`/`FAIL`/`NOT RUN` per row, retained with the review record,
never committed if it contains secrets.

---

# Part C — Status

```
WINDOWS EVIDENCE: COMPLETED WITH LIMITATIONS — NOT PASSED, NOT SECURITY VERIFIED
D-07: DESIGN PROPOSED — ACCEPTANCE PENDING
```

| Gate | Status |
| --- | --- |
| Owner Edition governance approval | **APPROVED** (2026-12-29) |
| Independent technical review | **PERFORMED — INSUFFICIENT EVIDENCE** (not passed) — [`D07_OWNER_CERTIFICATION_OF_REVIEWER_APPOINTMENT.md`](D07_OWNER_CERTIFICATION_OF_REVIEWER_APPOINTMENT.md) |
| Windows security evidence | **PARTIAL — initial identity observation; token-file ACL unverified; one latent exposure recorded (F-1)** |
| Final D-07 acceptance | **DESIGN PROPOSED — ACCEPTANCE PENDING** |

This record authorizes nothing. No file, permission, account, service, pipe, database, or
system configuration was changed to produce it, and none may be changed on its strength.
