# R6-A0.17 — Decision Identifier Policy

## 1. Namespaces

| Prefix | Meaning | Owner |
|---|---|---|
| `DA-xx` | Category A design approval decisions | R6-A0.17 owner package |
| `DC-xx` | Category B conditional design decisions | R6-A0.17 owner package |
| `DO-xx` | Category C open/deferred owner decisions | R6-A0.17 owner package |
| `Q-xx` | Original architecture questions | R6-A0.13–A0.16 |
| `B-xx` | Technical/security/implementation blockers | R6-A0.15–A0.17 |
| `P-xx` | Previously approved platform decisions | Owner authority |
| `D-Ax` | Previously approved security/identity decisions | Owner authority |
| `N-01` | Service-account fallback | Owner authority |
| `Dxx` | Previously approved API/security contract decisions | Phase 1A/3M |

## 2. Rules

1. An identifier is never reused across namespaces.
2. `B-01` is not a decision ID.
3. `DA`, `DC`, `DO` do not replace `Q`; they map to it.
4. A `DA` approval is L1 design only.
5. A `DC` conditional approval is design only, subject to evidence and later owner confirmation.
6. A `DO` closure requires evidence and independent acceptance where applicable.
7. `B-xx` status is independent of any owner acknowledgment.
8. Historical IDs remain historical; no renumbering.

## 2A. DA-01 approval provenance

- **DA-01:** **APPROVED — L1 DESIGN ONLY** (owner decision recorded 2026-12-18).
- **Approved subject:** architectural separation of the seven identities: OS User Identity, Application Principal, UI Transport/Service Actor, Memory Owner, `fayd-admin`, Natasha Companion Service Identity, and Broker Service Identity.
- **Unresolved:** app-profile-to-memory-owner mapping remains `OPEN — REQUIRES A DOCUMENTED, VERIFIED CONTRACT AND INDEPENDENT REVIEW`.
- **No effect at the time of the DA-01 record:** DA-02–DA-09, DC-01–DC-07, DO-01–DO-09, B-01–B-20, and R6-A0.7 were unchanged; DA-02 and DA-03 are now separately recorded in 2B and 2C.

## 2B. DA-02 approval provenance

- **DA-02:** **APPROVED — L1 DESIGN ONLY** (owner decision recorded 2026-12-18).
- **Approved subject:** Q-01 actor/owner separation: `ui` is a transport/service actor, not a memory owner; the Gateway must not trust a client-supplied `owner`; ownership must come from a trusted server-side application-profile-to-memory-owner mapping contract.
- **Unresolved:** app-profile-to-memory-owner mapping remains `OPEN — REQUIRES A DOCUMENTED, VERIFIED CONTRACT AND INDEPENDENT REVIEW`.
- **DA-01:** remains approved; DA-02 does not supersede it.
- **At the time of the DA-02 record:** DA-03–DA-09, DC-01–DC-07, DO-01–DO-09, B-01–B-20, and R6-A0.7 were unchanged; DA-03 is now separately recorded in 2C.

## 2C. DA-03 approval provenance

- **DA-03:** **APPROVED — L1 DESIGN ONLY** (owner decision recorded 2026-12-18).
- **Approved subject:** Q-04 initial restricted regular UI allowlist, with the operation-specific restrictions recorded in the owner approval package and authorization boundaries.
- **Deferred and not approved:** `memory.search_own`, `memory.read_own`.
- **Natasha Relay:** remains the separate five-operation boundary; not merged into the regular UI allowlist.
- **Unresolved:** app-profile-to-memory-owner mapping remains `OPEN — REQUIRES A DOCUMENTED, VERIFIED CONTRACT AND INDEPENDENT REVIEW`.
- **DA-01/DA-02:** remain approved; DA-03 does not supersede either and does not resolve the mapping.
- **At the time of the DA-03 record:** DA-04–DA-09, DC-01–DC-07, DO-01–DO-09, B-01–B-20, and R6-A0.7 were unchanged; DA-04 is now separately recorded in 2D.

## 2D. DA-04 approval provenance

- **DA-04:** **APPROVED — L1 DESIGN ONLY** (owner decision recorded; approval date not stated in the owner message).
- **Approved subject:** Q-05 Tauri-mediated streaming architecture: Tauri is the exclusive Streaming transport between React and the Python Gateway; React receives no Gateway Token or privileged credentials; each Stream is associated with an authenticated identity, a specific request, and a specific session; authorization is trusted-side; session isolation prevents cross-user/cross-session delivery; cancellation is bound to the original authorized request; reconnection requires fresh authorization; ordinary UI Streaming is separated from administrative and Broker operations.
- **Approved flow:** React UI -> restricted Tauri IPC commands/events -> Tauri Rust Shell -> authenticated controlled sidecar communication -> Python Gateway/Sidecar.
- **Open/UNVERIFIED:** Tauri IPC authentication; trusted caller identity; correlation; cross-user/cross-session isolation; cancellation authorization; reconnection/subscription lifecycle; sidecar restart; buffering/backpressure/message-size limits; safe errors/resource cleanup; Windows implementation/verification; independent security review/acceptance.
- **No numeric decisions:** no authentication protocol, token lifetime, buffer size, timeout, or numeric performance budget is selected.
- **Unresolved:** app-profile-to-memory-owner mapping remains `OPEN — REQUIRES A DOCUMENTED, VERIFIED CONTRACT AND INDEPENDENT REVIEW`.
- **DA-01/DA-02/DA-03:** remain approved; DA-04 does not supersede them, does not resolve the mapping, and does not expand the DA-03 allowlist.
- **B-13:** remains **UNREVIEWED**; DA-04 does not close or reduce B-13 or any R6-A0.7 finding.
- **No effect at that time:** DA-06, DA-08–DA-09, DC-01–DC-07, DO-01–DO-09, and B-01–B-20 were unchanged; DA-08 was subsequently approved in 2I; DA-05 is recorded in 2E; DA-10 is recorded in 2F; DA-07 is recorded in 2G.

## 2E. DA-05 approval provenance

- **DA-05:** **APPROVED — L1 DESIGN ONLY** (owner decision recorded; approval date not stated in the integration task).
- **Approval basis:** explicit owner approval of the DA-05 proposal and authorization of documentation integration; no separate verbatim owner quotation was supplied.
- **Identity separation:** `fayd-admin` remains a protected administrative identity and is not interchangeable with OS user, Application Principal, `ui`, Memory Owner, Natasha Companion identity, or Broker identity; no identity automatically inherits another identity's authority.
- **Approved subject:** Q-06 separate administrative IPC and identity boundary: administrative IPC is logically and security-wise separate from the ordinary UI Gateway; distinct administrative identity/authentication boundary; ordinary UI credentials/tokens/capabilities do not authorize administrative operations; ordinary `ui` cannot access the administrative boundary; `/v1/admin` on the ordinary listener is not sufficient separation; no generic Broker/OS proxy.
- **Command restrictions:** fixed explicitly approved allowlist; per-command authorization; least privilege/deny-by-default; high-risk confirmation/reauthentication subject to separately verified design; protected audit events; sanitized outputs/errors; prohibit `admin.invoke`, generic Broker/arbitrary IPC forwarding, arbitrary OS command execution, and unrestricted filesystem/database/service-management access.
- **No finalized command list:** DA-05 does not approve an administrative command list.
- **No source-code implementation:** DA-05 does not authorize source-code, React/Tauri, Broker/Companion, Windows service, authentication implementation, runtime enablement, security acceptance, production acceptance, blocker closure, or data/schema/database/runtime change.
- **Open/UNVERIFIED:** exact administrative authentication; OS-backed authentication/Windows verification; reauthentication/expiry; session lifecycle; credential/token handling; recovery/revocation; process/IPC separation; OS identity enforcement; administrative access restrictions; handle/credential-reuse resistance; per-command authorization; audit integrity; reauthentication behavior; failure/recovery; finalized command allowlist.
- **No numeric decisions:** no authentication method, token lifetime, timeout, or numeric security parameter is approved.
- **Windows:** not implemented or verified on Windows; Linux-only checks are not proof.
- **B-11:** remains **OPEN**; B-13 **UNREVIEWED**; B-15 **UNVERIFIED**; R6-A0.7 remains **NOT ACCEPTED**.
- **DA-01/DA-02/DA-03/DA-04:** remain approved; mapping remains OPEN; DA-03 allowlist unchanged; `memory.search_own`/`memory.read_own` deferred; Natasha Relay five operations unchanged; DA-04 streaming authentication/implementation details OPEN.
- **No effect:** DA-06 and DA-09 remain unchanged; DC-01–DC-07, DO-01–DO-09, and B-01–B-20 are unchanged; DA-07 is recorded in 2G; DA-08 is recorded in 2I; P-15 is recorded in 2H.

## 2F. DA-10 — Group Owner Approval Authority & Approval/Execution Separation — approval provenance

- **DA-10:** **APPROVED — L1 DESIGN ONLY** (owner decision recorded; approval date not specified).
- **Approval provenance:** the owner explicitly approved the Group Owner approval principle and explicitly approved Option B, allocating the new identifier DA-10. No approval date was invented.
- **Approved authority:** Group Owner final approval authority for strategic decisions, budgets, expenses, and appointments formally referred to the Group Owner, within applicable group policies and the formally defined approval workflow. It does not extend to every operational, technical, security, or system-administration action.
- **Approval/execution separation:** Owner Approval is distinct from Authorized Execution; Group Owner approval does not execute; execution remains with authorized responsible personnel or service; the executor independently satisfies authorization and validation; an approval record is not an execution credential; no unrestricted filesystem, database, Broker, OS, service-management, or security-administration privileges.
- **Mandatory controls:** least privilege; deny-by-default; required authentication/reauthentication; applicable independent approvals; separation of duties; protected audit records; audit integrity; evidence preservation; DA-05 administrative IPC separation. No owner approval may suppress, erase, or rewrite the audit trail.
- **Open/PROPOSED:** complete administrative RBAC/permission matrix; detailed command-level administrative allowlists; financial approval thresholds/spending limits; appointment categories/routing; two-person or multi-person approval requirements; conflict-of-interest procedures; emergency/exception procedures; temporary delegation/revocation; administrative privilege/session duration; audit retention/evidence requirements; risk-based reauthentication rules; Windows-specific enforcement/verification; final role permissions for System Administrator, Security Administrator, Operations Administrator, Department Manager, and Finance Approver.
- **Proposed only:** categories A–E and role names remain design proposals; no finalized authorization model or final role permissions are approved.
- **No invented parameters:** no financial thresholds, spending limits, appointment categories, delegation rules, numeric security parameters, or technical mechanisms are approved.
- **DA-06 relationship:** DA-06 remains the existing Q-07 own/shareable/Natasha-private decision. DA-10 does not alter Q-07, DC-06, B-06, or B-14.
- **DA-01/DA-02/DA-03/DA-04/DA-05:** remain approved; mapping remains OPEN; DA-03 allowlist unchanged; memory search/read deferred; Natasha Relay five operations unchanged; DA-04 streaming authentication/implementation details OPEN; DA-05 administrative IPC and authentication boundaries mandatory, with authentication and Windows verification OPEN.
- **DA-08:** **APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY**; plan prepared; execution not started; evidence missing; acceptance not assessed; B-18 open. **DA-09:** remains awaiting owner decision. DA-07 is separately approved and recorded in 2G; P-15 is separately approved and recorded in 2H.
- **No source-code implementation:** DA-10 does not authorize source-code, React/Tauri, Broker/Companion, Windows service, authentication implementation, runtime enablement, security acceptance, production acceptance, blocker closure, or data/schema/database/runtime change.
- **Blocker relationship:** B-01 NOT ACCEPTED; B-06/B-14 UNVERIFIED; B-08 POLICY; B-11 OPEN; B-13 UNREVIEWED; B-15 UNVERIFIED; R6-A0.7 NOT ACCEPTED.
- **No effect:** DA-06 and DA-09 remain unchanged; DC-01–DC-07, DO-01–DO-09, and B-01–B-20 are unchanged; DA-07 is recorded in 2G; DA-08 is recorded in 2I; P-15 is recorded in 2H.

## 2G. DA-07 — Q-09 Home-first navigation — approval provenance

- **DA-07:** **APPROVED — L1 DESIGN ONLY** under **Option B — Approve with specified design amendments** (owner decision recorded; approval date not specified).
- **Approval provenance:** explicit owner approval of DA-07 under Option B, consolidating B-1 through B-9. No approval date was invented.
- **Q-09 status:** Q-09 retains `DESIGN APPROVED (L1)`, interpreted as design direction only; it is not retroactively reinterpreted as DA-07 owner approval.
- **Label note:** B-1 through B-9 are local DA-07 amendment labels, not B-series security blockers.
- **B-1 — Home-first Entry:** post-authentication Home; Home limited to the authenticated application profile’s available functions/sections; displayed navigation consistent with trusted authorization results.
- **B-2 — Authorized Navigation Areas:** navigation organized around authorized work areas; no implied permissions; no role/hierarchy/permission assignment inferred from labels or visibility.
- **B-3 — Visibility Is Not Authorization:** hiding is not authorization; displaying does not grant permission; visibility and operation authorization are separate; an administrative entry is a non-authorizing pointer only.
- **B-4 — Trusted Backend Enforcement:** every protected operation authorized by the trusted backend; unauthorized requests rejected even if manually constructed or invoked outside the visible UI; client-side restrictions never substitute for backend authorization.
- **B-5 — Reject Untrusted Client Claims:** client-supplied actor/role/owner/permission claims are not authorization evidence; authorization derives from trusted server-side identity and authorization context; DA-01/DA-02 boundaries preserved; app-profile-to-memory-owner mapping remains OPEN.
- **B-6 — Administrative Separation:** DA-05 separate administrative IPC and identity boundary preserved; no generic administrative invocation, Broker proxy, or administrative credentials in regular UI navigation; visible Administration is a non-authorizing pointer; no administrative command allowlist.
- **B-7 — Profile and Identity Boundaries:** navigation derives from trusted server-side authorization results; no invented role names/hierarchies/permission assignments; no Group Owner/System Administrator bypass of DA-05; DA-03 allowlist unchanged; no Natasha-private memory access or identity-boundary change.
- **B-8 — Accessibility and Localization:** Arabic RTL and English LTR; keyboard navigation and focus management as design requirements; accessibility/localization obligations preserved; no WCAG conformance or accessibility acceptance claim; DA-07 distinct from DA-08/DC-07 and P-13.
- **B-9 — Navigation Lifecycle and Failure Handling:** design requirements for direct URL/deep-link access, unauthorized navigation requests, stale permissions after profile/session changes, session expiration/reauthentication, cross-profile navigation, and safe error handling without sensitive disclosure; no tests or runtime behavior claimed.
- **Scope:** L1 design only; no implementation, source-code changes, security verification, production acceptance, or blocker closure.
- **Dependencies:** DA-01, DA-02, DA-03, and DA-05 remain mandatory; DA-08/DC-07 remain separate; R6-A0.7 remains NOT ACCEPTED.
- **No effect:** DA-06 and DA-09 remain unchanged; DC-01–DC-07, DO-01–DO-09, and B-01–B-20 are unchanged; DA-08 is recorded in 2I; P-15 is recorded in 2H.

## 2H. P-15 — Platform Accessibility and Localization Governance — approval provenance

- **P-15:** **APPROVED — L1 DESIGN / POLICY ONLY** (owner decision; approval date not specified).
- **Approval provenance:** explicit owner approval of P-15 as a new independent decision. No approval date was invented.
- **P-13 relationship:** P-13 remains a historical cross-reference only; original text and provenance were not recovered. P-15 is not recovered P-13 and does not reinterpret P-13.
- **Identifier validation:** the current P-series ends at P-14. `P-15` and `P-16` were not found in the current working tree or the 17 locally available commits. The repository is a shallow clone; global identifier uniqueness across the complete history or an authoritative external registry cannot be verified. P-15 is recorded as an approved identifier with this disclosed registration limitation.
- **Scope:** React + Tauri, Tkinter, and any future browser-based UI formally added to project scope; separate platform acceptance profiles and evidence.
- **No execution or acceptance:** DC-07 remains `EXECUTION NOT STARTED`; evidence `MISSING`; acceptance `NOT ASSESSED`; B-18 `OPEN`.
- **No implementation:** P-15 does not authorize source code, tests, accessibility acceptance, WCAG conformance, or B-18 closure.
- **Canonical policy document:** `R6_A0_32_P15_ACCESSIBILITY_GOVERNANCE.md`.

## 3. D03 limited supersession

D03 is superseded **only** for UI direction:

- React + TypeScript + Tauri 2 is the approved primary UI direction.
- Tkinter remains transitional until functional parity and explicit owner approval for retirement.
- No other D03 scope is superseded.

## 4. Status vocabulary

- `APPROVED` — prior owner authority.
- `DESIGN APPROVED (L1)` — design direction only.
- `APPROVED — L1 DESIGN ONLY` — explicit owner approval of a named design statement; no implementation.
- `CONDITIONAL (L1)` — design direction subject to evidence and later owner confirmation.
- `OPEN` — no final decision.
- `DEFERRED` — not in current scope.
- `NOT ACCEPTED` — security/technical acceptance not granted.
- `UNVERIFIED` — no executed evidence.
- `UNIMPLEMENTED` — no code.
- `POLICY` — rule, not technical vulnerability.

### 4A. Multi-dimensional accessibility status model

For accessibility decisions, the following independent dimensions are used instead of ambiguous single-state descriptions such as `Plan only`:

- **Decision:** `PROPOSED`, `UNDER REVIEW`, `APPROVED`, `REJECTED`, `DEFERRED`.
- **Plan:** `NOT PREPARED`, `PLAN PREPARED`.
- **Execution:** `NOT STARTED`, `IN PROGRESS`, `COMPLETED`.
- **Evidence:** `MISSING`, `PARTIAL`, `COMPLETE`.
- **Acceptance:** `NOT ASSESSED`, `ACCEPTED`, `REJECTED`, `CONDITIONALLY ACCEPTED`.
- **Blocker:** `OPEN`, `RESOLVED`, `DEFERRED`.

`Plan only` is not an authorized status. For DA-08 it maps to Decision `APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY`, Plan `PLAN PREPARED`, Execution `NOT STARTED`, Evidence `MISSING`, Acceptance `NOT ASSESSED`, and B-18 `OPEN`.

`CONDITIONALLY ACCEPTED` is not currently in effect for DA-08 or DC-07. It cannot override a failed mandatory criterion, replace missing evidence, convert an unexecuted test into a pass, claim WCAG conformance, or bypass the fail-closed acceptance rules. Any future exception or conditional-acceptance mechanism requires a separately defined, reviewed, and approved governance policy.

## 5. Cross-reference rules

- A decision may map to multiple Q IDs only when explicitly stated.
- A blocker may be referenced by multiple decisions, but retains one primary register row.
- A design document may not close a `B-xx`.
- A test document may not close a `B-xx` without evidence.

## 6. Status

**POLICY DEFINED; P-15 APPROVED — L1 DESIGN / POLICY ONLY; DA-08 APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY; DC-07 NOT STARTED; B-18 OPEN; NO IMPLEMENTATION AUTHORIZED.**
