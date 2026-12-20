# R6-A0.17 — Decision Traceability Matrix

## 1. Mapping types

- **Direct** — same subject, one-to-one.
- **Partial** — one part of a broader decision.
- **Derived** — a packaging statement derived from a Q decision.
- **Cross-reference** — related but not equivalent.
- **Superseded** — replaced only in stated scope.
- **Policy** — standing platform policy that governs related decisions.
- **Open** — unresolved.

## 2. DA-01 to DA-09

| DA | Subject | Q mapping | B mapping | Type | Status |
|---|---|---|---|---|---|
| DA-01 | Identity model separation | Q-01 partial | B-09 | Derived | **APPROVED — L1 DESIGN ONLY** |
| DA-02 | Q-01 actor/owner separation | Q-01 direct | B-09 | Direct | **APPROVED — L1 DESIGN ONLY** |
| DA-03 | Initial regular allowlist | Q-04 partial | B-13 | Direct | **APPROVED — L1 DESIGN ONLY** |
| DA-04 | Tauri-mediated streaming | Q-05 direct | B-13 | Direct | **APPROVED — L1 DESIGN ONLY** |
| DA-05 | Separate admin boundary | Q-06 partial | B-11 | Direct | **APPROVED — L1 DESIGN ONLY** |
| DA-06 | Own/shareable/Natasha policy | Q-07 direct | B-06, B-14 | Direct | Design eligible |
| DA-07 | Home-first navigation | Q-09 direct | — | Direct | **APPROVED — L1 DESIGN ONLY** |
| DA-08 | WCAG/RTL plan | Q-12 partial | B-18 | Direct | APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY; PLAN PREPARED; EXECUTION NOT STARTED; EVIDENCE MISSING; ACCEPTANCE NOT ASSESSED; B-18 OPEN |
| DA-09 | Defer complex studios | Q-13 direct | — | Direct | Deferred |
| DA-10 | Group Owner Approval Authority & Approval/Execution Separation | New identifier; no Q reassignment | — | Direct | **APPROVED — L1 DESIGN ONLY** |

**Historical note:** the status sentences inside the DA-01–DA-10 approval traces record the state at the time of that approval. The current status is the table above. DA-08 was subsequently approved in R6-A0.35 as `APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY`; P-15 remains separately approved in §7.

### DA-01 owner approval trace

- **Owner decision:** **APPROVED — L1 DESIGN ONLY.**
- **Approved identities:** OS User Identity; Application Principal; UI Transport/Service Actor; Memory Owner; `fayd-admin`; Natasha Companion Service Identity; Broker Service Identity.
- **Approved boundary:** architectural separation only.
- **Unresolved:** app-profile-to-memory-owner mapping (`B-09` remains **OPEN**): `OPEN — REQUIRES A DOCUMENTED, VERIFIED CONTRACT AND INDEPENDENT REVIEW`.
- **No implementation, test, security acceptance, or blocker closure.**
- **At the time of the DA-01 record, DA-02–DA-09 were awaiting owner decision; DA-02, DA-03, DA-04, and DA-05 are now separately recorded below.**

### DA-02 owner approval trace

- **Owner decision:** **APPROVED — L1 DESIGN ONLY.**
- **Approved principles:** `ui` is a transport/service actor, not a memory owner; the Gateway must not trust a client-supplied `owner`; ownership must be resolved through a trusted server-side application-profile-to-memory-owner mapping contract.
- **Unresolved:** app-profile-to-memory-owner mapping (`B-09` remains **OPEN**): `OPEN — REQUIRES A DOCUMENTED, VERIFIED CONTRACT AND INDEPENDENT REVIEW`.
- **No implementation, Gateway-enforcement proof, isolation proof, Natasha access, security acceptance, or blocker closure.**
- **DA-01 remains approved and is not superseded.**
- **DA-03, DA-04, and DA-05 are now separately recorded below; DA-06 and DA-09 remained awaiting owner decision at that time; DA-08 was subsequently approved in R6-A0.35; DA-07 is separately approved below.**

### DA-03 owner approval trace

- **Owner decision:** **APPROVED — L1 DESIGN ONLY.**
- **Approved scope:** initial restricted regular UI allowlist: application status/capabilities; chat/conversation management; characters; `memory.get_workspace_status`; learning/knowledge; read-only automation; monitoring; ordinary presentation preferences.
- **Deferred and not approved:** `memory.search_own`, `memory.read_own`.
- **Natasha Relay:** separate five-operation boundary; not merged into the regular UI allowlist.
- **Unresolved:** app-profile-to-memory-owner mapping (`B-09` remains **OPEN**): `OPEN — REQUIRES A DOCUMENTED, VERIFIED CONTRACT AND INDEPENDENT REVIEW`.
- **No implementation, runtime change, Gateway-enforcement proof, security acceptance, or blocker closure.**
- **DA-01 and DA-02 remain approved and are not superseded.**
- **DA-04 and DA-05 are now separately recorded below; DA-06 and DA-09 remained awaiting owner decision at that time; DA-08 was subsequently approved in R6-A0.35; DA-07 is separately approved below.**

### DA-04 owner approval trace

- **Owner decision:** **APPROVED — L1 DESIGN ONLY.**
- **Approved scope:** Tauri is the only Streaming channel between React and the Python Gateway.
- **React boundary:** React must not receive the Gateway Token or any privileged permission.
- **Stream binding:** every Stream must be bound to a request, a session, and an authenticated identity.
- **Enforcement:** authorization is trusted-side; cross-user/cross-session isolation is required; cancellation must be bound to the original authorized request; reconnection requires fresh authorization.
- **Separation:** normal Streaming is completely separated from administrative operations and Broker operations.
- **Authentication:** Tauri IPC authentication remains **OPEN**.
- **Open/UNVERIFIED:** Tauri IPC authentication; trusted caller identity; correlation; cross-user/cross-session isolation; cancellation authorization; reconnection/subscription lifecycle; sidecar restart; buffering/backpressure/message-size limits; safe errors/resource cleanup; Windows implementation/verification; independent security review/acceptance.
- **No numeric decisions:** no authentication protocol, token lifetime, buffer size, timeout, or numeric performance budget is selected.
- **B-13:** remains **UNREVIEWED**.
- **No implementation; no authorization to modify project files; no authentication-mechanism approval; no blocker closure; no security acceptance; no production acceptance.**
- **DA-01, DA-02, and DA-03 remain approved and are not superseded.**
- **DA-03 allowlist:** not expanded by DA-04; `memory.search_own` and `memory.read_own` remain deferred.
- **DA-06 and DA-09 remained awaiting owner decision at that time; DA-08 was subsequently approved in R6-A0.35; DA-07 is separately approved below; DA-05 is now recorded below.**

### DA-05 owner approval trace

- **Owner decision:** **APPROVED — L1 DESIGN ONLY.**
- **Approval basis:** explicit owner approval of the DA-05 proposal and authorization of documentation integration; no separate verbatim quotation or approval date was supplied.
- **Identity separation:** the seven identities remain independent; no identity automatically inherits another identity's authority; `fayd-admin` remains a protected administrative identity and is not interchangeable with the OS user, Application Principal, `ui`, Memory Owner, Natasha Companion identity, or Broker identity.
- **Separate administrative IPC:** logically and security-wise separate from the ordinary UI Gateway; distinct administrative identity/authentication boundary; ordinary UI credentials/tokens/capabilities do not authorize administrative operations; ordinary `ui` cannot access it; `/v1/admin` on the ordinary listener is not sufficient separation; no generic Broker/OS proxy.
- **Command restrictions:** fixed explicitly approved allowlist; per-command authorization; least privilege/deny-by-default; high-risk confirmation/reauthentication subject to separately verified design; protected audit events; sanitized outputs/errors; prohibit `admin.invoke`, generic Broker/arbitrary IPC forwarding, arbitrary OS command execution, and unrestricted filesystem/database/service-management access.
- **No finalized command list:** DA-05 does not approve an administrative command list.
- **Authentication:** exact administrative authentication mechanism remains **OPEN**.
- **Open/UNVERIFIED:** OS-backed authentication and Windows verification; reauthentication/expiry; session lifecycle; credential/token handling; recovery/revocation; process/IPC separation; OS identity enforcement; administrative access restrictions; handle/credential-reuse resistance; per-command authorization; audit integrity; reauthentication behavior; failure/recovery; finalized command allowlist.
- **No numeric decisions:** no authentication method, token lifetime, timeout, or numeric security parameter is approved.
- **Windows:** not implemented or verified on Windows; Linux-only checks are not proof.
- **B-11:** remains **OPEN**; B-13 **UNREVIEWED**; B-15 **UNVERIFIED**; R6-A0.7 remains **NOT ACCEPTED**.
- **DA-01/DA-02/DA-03/DA-04:** remain approved; mapping remains OPEN; DA-03 allowlist unchanged; `memory.search_own`/`memory.read_own` deferred; Natasha Relay five operations unchanged; DA-04 streaming authentication/implementation details OPEN.
- **No source-code implementation:** DA-05 does not authorize source-code, React/Tauri, Broker/Companion, Windows service, authentication implementation, runtime enablement, security acceptance, production acceptance, blocker closure, or data/schema/database/runtime change.
- **DC/DO:** DC-01–DC-07 and DO-01–DO-09 remain unchanged.
- **DA-06 and DA-09:** remained awaiting owner decision at that time; DA-08 was subsequently approved in R6-A0.35. DA-07 is separately approved above; DA-10 is separately approved and recorded below; neither alters DA-06/Q-07.

### DA-07 owner approval trace

- **Decision:** DA-07 — Q-09 Home-first navigation.
- **Owner decision:** **APPROVED — L1 DESIGN ONLY.**
- **Approved option:** **Option B — Approve with specified design amendments.**
- **Approval provenance:** explicit owner approval of DA-07 under Option B, consolidating B-1 through B-9. Approval date not specified; no approval date invented.
- **Q-09 status:** Q-09 retains `DESIGN APPROVED (L1)`, interpreted as design direction only; it is not retroactively reinterpreted as DA-07 owner approval.
- **Label note:** B-1 through B-9 are local DA-07 amendment labels, not B-series security blockers.
- **DA-07 B-1 — Home-first Entry:** after successful authentication the user enters Home; Home displays only functions/sections available to the authenticated application profile; displayed navigation is consistent with trusted authorization results.
- **DA-07 B-2 — Authorized Navigation Areas:** navigation is organized around authorized work areas; it must not imply permissions the user does not possess; no role, hierarchy, or permission assignment is inferred from labels or visibility.
- **DA-07 B-3 — Visibility Is Not Authorization:** hiding is not an authorization control; displaying does not grant permission; visibility and operation authorization are separate; an administrative navigation entry is a non-authorizing pointer only.
- **DA-07 B-4 — Trusted Backend Enforcement:** every protected operation is authorized by the trusted backend; unauthorized requests are rejected even if manually constructed or invoked outside the visible UI; client-side restrictions never substitute for backend authorization.
- **DA-07 B-5 — Reject Untrusted Client Claims:** client-supplied actor/role/owner/permission claims are not authorization evidence; authorization derives from trusted server-side identity and authorization context; DA-01/DA-02 boundaries are preserved; app-profile-to-memory-owner mapping remains OPEN.
- **DA-07 B-6 — Administrative Separation:** DA-05's separate administrative IPC and identity boundary is preserved; regular UI navigation exposes no generic administrative invocation, Broker proxy, or administrative credentials; any visible Administration entry is a non-authorizing pointer; DA-07 approves no administrative command allowlist.
- **DA-07 B-7 — Profile and Identity Boundaries:** navigation derives from trusted server-side authorization results; no role names/hierarchies/permission assignments are invented; no Group Owner or System Administrator bypass of DA-05 is inferred; DA-03's allowlist is unchanged; no Natasha-private memory access or identity-boundary change.
- **DA-07 B-8 — Accessibility and Localization:** support Arabic RTL and English LTR; include keyboard navigation and focus management as design requirements; preserve accessibility/localization obligations; no WCAG conformance or accessibility acceptance claim; DA-07 remains distinct from DA-08/DC-07 and P-13.
- **DA-07 B-9 — Navigation Lifecycle and Failure Handling:** document design requirements for direct URL/deep-link access, unauthorized navigation requests, stale permissions after profile/session changes, session expiration/reauthentication, cross-profile navigation, and safe error handling without sensitive disclosure; no tests or runtime behavior are claimed.
- **Scope:** L1 design only; no implementation, source-code changes, security verification, production acceptance, or blocker closure.
- **Dependencies:** DA-01, DA-02, DA-03, and DA-05 remain mandatory; DA-08/DC-07 remain separate; R6-A0.7 remains NOT ACCEPTED.
- **DA-06/DA-10:** DA-06 remains the Q-07 decision; DA-10 remains Group Owner Approval Authority & Approval/Execution Separation; DA-07 does not alter either.
- **Other decisions:** DA-06, DA-08–DA-09, DC-01–DC-07, DO-01–DO-09, and B-01–B-20 are unchanged.

### DA-10 owner approval trace

- **Decision:** DA-10 — Group Owner Approval Authority & Approval/Execution Separation.
- **Owner decision:** **APPROVED — L1 DESIGN ONLY.**
- **Approval provenance:** the owner explicitly approved the Group Owner approval principle and explicitly approved Option B, allocating the new identifier DA-10. Approval date not specified; no approval date invented.
- **Approved authority:** Group Owner final approval authority for strategic decisions, budgets, expenses, and appointments formally referred to the Group Owner, within applicable group policies and the formally defined approval workflow.
- **Scope limit:** does not extend to every operational, technical, security, or system-administration action.
- **Approval/execution separation:** Owner Approval is distinct from Authorized Execution; Group Owner approval does not execute; execution remains with authorized responsible personnel or service; the executor independently satisfies authorization and validation; an approval record is not an execution credential; no unrestricted filesystem, database, Broker, OS, service-management, or security-administration privileges.
- **Mandatory controls:** least privilege; deny-by-default; required authentication/reauthentication; applicable independent approvals; separation of duties; protected audit records; audit integrity; evidence preservation; DA-05 administrative IPC separation. No owner approval may suppress, erase, or rewrite the audit trail.
- **Open/PROPOSED details:** complete administrative RBAC/permission matrix; detailed command-level administrative allowlists; financial approval thresholds/spending limits; appointment categories/routing; two-person or multi-person approval requirements; conflict-of-interest procedures; emergency/exception procedures; temporary delegation/revocation; administrative privilege/session duration; audit retention/evidence requirements; risk-based reauthentication rules; Windows-specific enforcement/verification; final role permissions for System Administrator, Security Administrator, Operations Administrator, Department Manager, and Finance Approver.
- **Proposed only:** categories A–E and role names remain design proposals; no finalized authorization model or final role permissions are approved.
- **No invented parameters:** no financial thresholds, spending limits, appointment categories, delegation rules, numeric security parameters, or technical mechanisms are approved.
- **DA-06 relationship:** DA-06 remains the existing Q-07 own/shareable/Natasha-private decision; DA-10 does not alter Q-07, DC-06, B-06, or B-14.
- **DA-01/DA-02/DA-03/DA-04/DA-05:** remain approved; mapping remains OPEN; DA-03 allowlist unchanged; memory search/read deferred; Natasha Relay five operations unchanged; DA-04 streaming authentication/implementation details OPEN; DA-05 administrative IPC and authentication boundaries mandatory, with authentication and Windows verification OPEN.
- **DA-09:** remained awaiting owner decision at that time; DA-08 was subsequently approved in R6-A0.35. DA-07 is separately approved above.
- **No source-code implementation:** DA-10 does not authorize source-code, React/Tauri, Broker/Companion, Windows service, authentication implementation, runtime enablement, security acceptance, production acceptance, blocker closure, or data/schema/database/runtime change.
- **Blocker relationship:** B-01 NOT ACCEPTED; B-06/B-14 UNVERIFIED; B-08 POLICY; B-11 OPEN; B-13 UNREVIEWED; B-15 UNVERIFIED; R6-A0.7 NOT ACCEPTED.

## 3. DC-01 to DC-07

| DC | Subject | Q mapping | B mapping | Type | Status |
|---|---|---|---|---|---|
| DC-01 | Sidecar handshake | Q-03 | B-10 | Direct | Conditional |
| DC-02 | App-profile mapping | Q-01 | B-09 | Direct | Conditional |
| DC-03 | Full allowlist expansion | Q-04 | B-13 | Direct | Conditional |
| DC-04 | Administrative authentication | Q-06 | B-11 | Direct | Conditional |
| DC-05 | Streaming implementation/acceptance | Q-05 | B-13 | Direct | Conditional |
| DC-06 | Cache/index isolation | Q-07 | B-14 | Direct | Conditional |
| DC-07 | Executed accessibility acceptance | Q-12 | B-18 | Direct | EXECUTION NOT STARTED; EVIDENCE MISSING; ACCEPTANCE NOT ASSESSED |

## 4. DO-01 onward

| DO | Subject | Q mapping | B mapping | Type | Status |
|---|---|---|---|---|---|
| DO-01 | Token lifetime | Q-02 | B-12 | Direct | Open |
| DO-02 | Automation | Q-08 | — | Direct | Deferred |
| DO-03 | Tkinter parity | Q-10 | B-17 | Direct | Open |
| DO-04 | Performance | Q-11 | B-16 | Direct | Open |
| DO-05 | Windows environment | Q-14 | B-19 | Direct | Open |
| DO-06 | Tkinter retirement | Q-15 | B-17 | Direct | Open |
| DO-07 | Administrative authentication | Q-06 | B-11 | Direct | Open |
| DO-08 | App-profile mapping | Q-01 | B-09 | Direct | Open |
| DO-09 | R6-A0.7 acceptance | R6-A0.7 | B-01 | Direct | Open |

## 5. Q-01 to Q-15

| Q | Subject | DA/DC/DO | B | Status |
|---|---|---|---|---|
| Q-01 | Identity/actor/owner | DA-01, DA-02, DC-02, DO-08 | B-09 | DA-01 and DA-02 approved (L1); mapping OPEN |
| Q-02 | Token lifetime | DO-01 | B-12 | Open |
| Q-03 | Sidecar handshake | DC-01 | B-10 | Conditional; TOCTOU open |
| Q-04 | Allowlist | DA-03, DC-03 | B-13 | DA-03 approved (L1); initial allowlist; memory search/read deferred |
| Q-05 | Streaming | DA-04, DC-05 | B-13 | DA-04 approved (L1); Tauri-only; React no token; session-bound |
| Q-06 | Admin | DA-05, DC-04, DO-07 | B-11 | DA-05 approved (L1); separate admin boundary; auth open |
| Q-07 | Memory policy | DA-06, DC-06 | B-06, B-14 | Design only |
| Q-08 | Automation | DO-02 | — | Deferred |
| Q-09 | Navigation | DA-07 | — | Design only |
| Q-10 | Tkinter parity | DO-03 | B-17 | Open |
| Q-11 | Performance | DO-04 | B-16 | Open/unmeasured |
| Q-12 | Accessibility | DA-08, DC-07, P-15 | B-18 | APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY; PLAN PREPARED; EXECUTION NOT STARTED; EVIDENCE MISSING; ACCEPTANCE NOT ASSESSED |
| Q-13 | Studios | DA-09 | — | Deferred |
| Q-14 | Windows env | DO-05 | B-19 | Open |
| Q-15 | Tkinter retirement | DO-06 | B-17 | Open |

Q-09 remains `Design only` (historical design-direction status). DA-07 is separately **APPROVED — L1 DESIGN ONLY** under Option B and does not retroactively reinterpret Q-09.

## 6. B-01 to B-20

| B | Subject | Related decisions | Status |
|---|---|---|---|
| B-01 | R6-A0.7 trusted issuer boundary | DO-09 | NOT ACCEPTED |
| B-02 | Windows Broker implementation | Q-06, DO-05 | UNIMPLEMENTED |
| B-03 | Windows service identity/isolation | Q-06, DO-05 | UNVERIFIED |
| B-04 | D-A6/N-01 verification | Q-06, DO-05 | UNVERIFIED |
| B-05 | Authenticode | DO-05 | UNIMPLEMENTED |
| B-06 | Natasha-private isolation | DA-06, DC-06 | UNVERIFIED |
| B-07 | Broker signing/backup | Q-06 | UNIMPLEMENTED |
| B-08 | Linux-only claims | Q-14 | POLICY |
| B-09 | App-profile mapping | DA-01, DA-02, DC-02, DO-08 | OPEN |
| B-10 | TOCTOU | DC-01 | UNRESOLVED |
| B-11 | Admin authentication | DA-05, DC-04, DO-07 | OPEN |
| B-12 | Token lifetime | DO-01 | OPEN |
| B-13 | Tauri command surface | DA-03, DA-04, DC-03, DC-05 | UNREVIEWED |
| B-14 | Cache/index isolation | DA-06, DC-06 | UNVERIFIED |
| B-15 | Audit integrity | Q-07, Q-06 | UNVERIFIED |
| B-16 | Performance | DO-04 | OPEN |
| B-17 | Tkinter parity | DO-03, DO-06 | OPEN |
| B-18 | WCAG/RTL | DA-08, DC-07 | OPEN |
| B-19 | Windows environment | DO-05 | OPEN |
| B-20 | Broker/Companion implementation | Q-06, DO-05 | UNIMPLEMENTED |

## 7. Prior owner decisions

### P-01 to P-15

| ID | Subject | Traceability | Type | Status |
|---|---|---|---|---|
| P-01 | UI stack | DA-01/DA-04 cross-reference | Cross-reference | APPROVED |
| P-02 | Sidecar supervision | DC-01 cross-reference | Cross-reference | APPROVED |
| P-03 | UI actor | DA-02 cross-reference | Cross-reference | APPROVED |
| P-04 | C# Broker/Companion scope | DO-09/B-02/B-20 cross-reference | Cross-reference | APPROVED |
| P-05 | Signed .NET LTS | B-05 cross-reference | Cross-reference | APPROVED |
| P-06 | Rust pilot/D07 | D07 cross-reference | Cross-reference | APPROVED |
| P-07 | SQLite | — | Cross-reference | APPROVED |
| P-08 | JSON Schema/OpenAPI v1 | D11–D18 cross-reference | Cross-reference | APPROVED |
| P-09 | Authenticode/SBOM | B-05 cross-reference | Cross-reference | APPROVED |
| P-10 | Windows acceptance | DO-05/B-19 cross-reference | Cross-reference | APPROVED |
| P-11 | Tkinter retirement gate | DO-06/Q-15 cross-reference | Cross-reference | APPROVED |
| P-12 | No data migration this phase | — | Cross-reference | APPROVED |
| P-13 | WCAG 2.2 AA/RTL | DA-08/DC-07 cross-reference | Cross-reference | APPROVED — HISTORICAL CROSS-REFERENCE RECORD ONLY; ORIGINAL P-13 DECISION NOT RECOVERED |
| P-14 | Installer recovery/rollback | B-05 cross-reference | Cross-reference | APPROVED |
| P-15 | Platform Accessibility and Localization Governance | DA-08/DC-07 | Policy | APPROVED — L1 DESIGN / POLICY ONLY |

**P-13 qualification:** the `APPROVED` token in the P-13 row is a historical-record qualifier, not a current decision status. It refers only to the available historical cross-reference record. It does not establish that the original P-13 decision text, scope, wording, or approval date was recovered. P-15 is an independent approved L1 policy decision and is not recovered P-13 content.

### P-15 owner approval trace

- **Owner decision:** **APPROVED — L1 DESIGN / POLICY ONLY.**
- **Subject:** Platform Accessibility and Localization Governance.
- **P-13 relationship:** P-13 remains a historical cross-reference; original text and provenance not recovered. P-15 is a new decision, not recovered P-13.
- **Identifier validation:** P-15 was unused in the current working tree and the 17 locally available commits. The shallow clone prevents a claim of global identifier uniqueness; P-15 is recorded with that disclosed registration limitation.
- **Scope:** React + Tauri, Tkinter, and any future browser-based UI formally added to project scope; separate platform acceptance profiles and evidence.
- **No execution or acceptance:** DC-07 remains `EXECUTION NOT STARTED`; evidence `MISSING`; acceptance `NOT ASSESSED`; B-18 `OPEN`.
- **No implementation:** P-15 does not authorize source code, tests, accessibility acceptance, WCAG conformance, or B-18 closure.
- **DA-08 relationship:** P-15 remains independent. DA-08 is separately `APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY`; plan `PLAN PREPARED`; execution `NOT STARTED`; evidence `MISSING`; acceptance `NOT ASSESSED`; implementation `NOT GRANTED`.

### D-A1 to D-A10

| ID | Subject | Traceability | Type | Status |
|---|---|---|---|---|
| D-A1 | Approved security/identity decision | Preserved; no renumbering | Cross-reference | APPROVED |
| D-A2 | Approved security/identity decision | Preserved; no renumbering | Cross-reference | APPROVED |
| D-A3 | Approved security/identity decision | Preserved; no renumbering | Cross-reference | APPROVED |
| D-A4 | Approved security/identity decision | Preserved; no renumbering | Cross-reference | APPROVED |
| D-A5 | Approved security/identity decision | Preserved; no renumbering | Cross-reference | APPROVED |
| D-A6 | Approved security/identity decision (D-A6/N-01 linkage) | N-01/B-04 cross-reference | Cross-reference | APPROVED |
| D-A7 | Approved security/identity decision | Preserved; no renumbering | Cross-reference | APPROVED |
| D-A8 | Approved security/identity decision | Preserved; no renumbering | Cross-reference | APPROVED |
| D-A9 | Approved security/identity decision | Preserved; no renumbering | Cross-reference | APPROVED |
| D-A10 | Approved security/identity decision | Preserved; no renumbering | Cross-reference | APPROVED |

### N-01, D11–D18, D07

| ID | Subject | Traceability | Type | Status |
|---|---|---|---|---|
| N-01 | Service-account fallback | B-04/B-19 | Cross-reference | APPROVED |
| D11 | `AccessDecision.action` optional | P-08 | Cross-reference | APPROVED |
| D12 | `AuditEvent.kind` flexible string | P-08 | Cross-reference | APPROVED |
| D13 | `MemoryPromotionResult.v1` | P-08 | Cross-reference | APPROVED |
| D14 | `MemoryQuery.owner` required | P-08 | Cross-reference | APPROVED |
| D15 | `contract_version` at API boundary | P-08 | Cross-reference | APPROVED |
| D16 | Packaging deferred | P-08 | Cross-reference | APPROVED |
| D17 | No mandatory standards validator | P-08 | Cross-reference | APPROVED |
| D18 | HTTP error mapping | P-08 | Cross-reference | APPROVED |
| D07 | Rust performance gate | P-06 | Cross-reference | APPROVED |
| D03 | UI direction | Limited supersession | Superseded (UI only) | LIMITED SUPERSESSION |

## 8. Status

**TRACEABILITY COMPLETE; DA-01, DA-02, DA-03, DA-04, DA-05, DA-07, AND DA-10 APPROVED — L1 DESIGN ONLY; P-15 APPROVED — L1 DESIGN / POLICY ONLY; DA-08 APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY; DC-07 NOT STARTED; B-18 OPEN; NO IMPLEMENTATION AUTHORIZED.**
