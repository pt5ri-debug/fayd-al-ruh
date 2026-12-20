# R6-A0.17 — Q-01 to Q-15 Status Register

## 1. Status rules

`DESIGN APPROVED (L1)` is design direction only. `CONDITIONAL (L1)` is design direction subject to evidence and later owner confirmation. `OPEN`, `DEFERRED`, and `NOT ACCEPTED` have their ordinary meanings. For accessibility, `Plan only` is replaced by independent Decision/Plan/Execution/Evidence/Acceptance/Blocker dimensions.

## Q-01 — Identity, actor, memory owner

- **Status:** DA-01 and DA-02 **APPROVED — L1 DESIGN ONLY**; app-profile mapping **OPEN**.
- **Mappings:** DA-01, DA-02, DC-02, DO-08; B-09.
- **DA-01 approved identities:** OS User Identity, Application Principal, UI Transport/Service Actor, Memory Owner, `fayd-admin`, Natasha Companion Service Identity, Broker Service Identity.
- **DA-02 approved principles:** `ui` is a transport/service actor, not a memory owner; the Gateway must not trust a client-supplied `owner`; ownership must be resolved through a trusted server-side application-profile-to-memory-owner mapping contract.
- **Preserved:** OS user, application principal, `ui` transport actor, memory owner, `fayd-admin` distinct.
- **Source-verified:** `MemorySession.actor` fixed; `ui` not a memory owner; `fayd_al_ruh` main owner; `decide` shareable; Natasha private.
- **Open:** app-profile→`fayd_al_ruh` mapping: `OPEN — REQUIRES A DOCUMENTED, VERIFIED CONTRACT AND INDEPENDENT REVIEW`.
- **Q-01 caveat:** approval of DA-01 and DA-02 is **not** approval of the app-profile mapping, Gateway enforcement, or isolation.
- **No implementation, test, security acceptance, Natasha access, or blocker closure.**

## Q-02 — Session token lifetime

- **Status:** OPEN.
- **Mappings:** DO-01; B-12.
- **Preserved:** 256-bit per-launch direction; 8h not approved.
- **Open:** max age, idle, renewal, rotation.
- **No numeric approval.**

## Q-03 — Sidecar handshake and process identity

- **Status:** CONDITIONAL (L1).
- **Mappings:** DC-01; B-10.
- **Preserved:** handle allowlist, first-instance pipe, DACL, remote reject, client identity, per-request binding, restart invalidation, backoff.
- **Open:** TOCTOU architectural risk; Windows verification.
- **No implementation.**

## Q-04 — Regular Gateway allowlist

- **Status:** DA-03 **APPROVED — L1 DESIGN ONLY** for the initial restricted subset.
- **Mappings:** DA-03, DC-03; B-13.
- **Approved initial operations:** `app.get_status`, `app.get_version`, `app.get_capabilities`; `chat.new_session`, `chat.send_message`, `chat.get_session`, `chat.list_sessions`, `chat.cancel`; `characters.list_available`, `characters.get_profile`, `characters.select`; `memory.get_workspace_status`; `learning.get_status`, `learning.list_available`, `knowledge.list_available`, `knowledge.search`; `automation.list_own`, `automation.get_status`; `monitoring.get_own_status`, `monitoring.get_service_health`; `settings.get_preferences`, `settings.update_preferences`.
- **Deferred and not approved:** `memory.search_own`, `memory.read_own`.
- **Preserved:** no admin/private; own authorized sessions and automation only; approved knowledge sources only; sanitized service health; presentation-only preference updates; no Broker proxy.
- **Open:** Tauri command surface, per-command authorization, positive/negative endpoint tests.
- **No expansion.**

## Q-05 — Streaming

- **Status:** DA-04 **APPROVED — L1 DESIGN ONLY**.
- **Mappings:** DA-04, DC-05; B-13.
- **Approved architecture:** Tauri is the exclusive Streaming transport between React and the Python Gateway; React must never receive or access the Gateway Token or privileged credentials.
- **Preserved:** every Stream associated with an authenticated identity, a specific request, and a specific session; trusted-side authorization; cross-user/cross-session isolation; cancellation must be bound to the original authorized request; reconnection requires fresh authorization; complete separation from administrative and Broker operations; no token in React/URL/log; bounded backpressure; one terminal.
- **Authentication:** Tauri IPC authentication mechanism remains **OPEN**.
- **Open/UNVERIFIED:** Tauri IPC authentication mechanism; trusted caller identity; stream/session/request correlation; cross-user/cross-session isolation; cancellation authorization; reconnection authorization and subscription lifecycle; sidecar disconnection/restart; buffering/backpressure/message-size limits; safe error handling/resource cleanup; Windows implementation/verification; independent security review/acceptance.
- **No numeric decisions:** no authentication protocol, token lifetime, buffer size, timeout, or numeric performance budget is selected.
- **B-13:** remains **UNREVIEWED**.
- **DA-03 relationship:** DA-04 does not expand the DA-03 regular UI allowlist; `memory.search_own` and `memory.read_own` remain deferred.
- **No implementation; no authorization to modify project files; no authentication-mechanism approval; no blocker closure; no security acceptance; no production acceptance.**

## Q-06 — Administrative authority

- **Status:** DA-05 **APPROVED — L1 DESIGN ONLY**; authentication OPEN.
- **Mappings:** DA-05, DC-04, DO-07; B-11.
- **Identity separation:** seven identities remain independent; no automatic inheritance; `fayd-admin` remains a protected administrative identity and is not interchangeable with OS user, Application Principal, `ui`, Memory Owner, Natasha Companion identity, or Broker identity.
- **Separate administrative IPC:** logically and security-wise separate from ordinary UI Gateway; distinct administrative identity/authentication boundary; ordinary UI credentials/tokens/capabilities do not authorize administrative operations; ordinary `ui` cannot access it; `/v1/admin` on the ordinary listener is not sufficient separation; no generic Broker/OS proxy.
- **Command restrictions:** fixed explicitly approved allowlist; per-command authorization; least privilege/deny-by-default; high-risk confirmation/reauthentication subject to separately verified design; protected audit events; sanitized outputs/errors; prohibit `admin.invoke`, generic Broker/arbitrary IPC forwarding, arbitrary OS command execution, and unrestricted filesystem/database/service-management access.
- **No finalized command list:** DA-05 does not approve an administrative command list.
- **Authentication:** exact administrative authentication mechanism remains **OPEN**.
- **Open/UNVERIFIED:** OS-backed authentication and Windows verification; reauthentication/expiry; session lifecycle; credential/token handling; recovery/revocation; process/IPC separation; OS identity enforcement; administrative access restrictions; handle/credential-reuse resistance; per-command authorization; audit integrity; reauthentication behavior; failure/recovery; finalized command allowlist.
- **No numeric decisions:** no authentication method, token lifetime, timeout, or numeric security parameter is approved.
- **Windows:** not implemented or verified on Windows; Linux-only checks are not proof.
- **B-11:** remains **OPEN**; B-13 **UNREVIEWED**; B-15 **UNVERIFIED**; R6-A0.7 remains **NOT ACCEPTED**.
- **DA-01/DA-02/DA-03/DA-04:** remain approved; mapping remains OPEN; DA-03 allowlist unchanged; `memory.search_own`/`memory.read_own` deferred; Natasha Relay five operations unchanged; DA-04 streaming authentication/implementation details OPEN.
- **No source-code implementation.**
- **DC/DO:** DC-01–DC-07 and DO-01–DO-09 remain unchanged.

## Q-07 — Memory ownership/privacy

- **Status:** DESIGN APPROVED (L1).
- **Mappings:** DA-06, DC-06; B-06, B-14, B-15.
- **Preserved:** own-memory by authenticated owner; shareable policy; Natasha denied; promotion privileged.
- **Open:** app-profile mapping; cache/index/audit isolation tests.
- **No implementation or isolation claim.**

## Q-08 — Automation

- **Status:** DEFERRED.
- **Mappings:** DO-02.
- **Preserved:** future explicit scope/authz/sandbox/audit/cancel.
- **No implementation.**

## Q-09 — Navigation

- **Status:** DESIGN APPROVED (L1).
- **Mappings:** DA-07.
- **Order:** Home, Chat, Characters, Memory, Learning, Knowledge, Automation, Monitoring, Settings, Administration.
- **Administration is separate authority.**
- **DA-07:** separately **APPROVED — L1 DESIGN ONLY** under Option B; the Q-09 status above is preserved and is not retroactively reinterpreted as DA-07 owner approval.

## Q-10 — Tkinter parity

- **Status:** OPEN.
- **Mappings:** DO-03; B-17.
- **Required:** complete window/dialog/action/background/error/settings/keyboard/accessibility/RTL/LTR/workflow/security inventory.
- **No retirement or parity claim.**

## Q-11 — Performance

- **Status:** OPEN.
- **Mappings:** DO-04; B-16.
- **Required:** reference hardware, startup/UI/IPC/stream/search, P50/P95/P99, samples, methodology.
- **No measured claim.**

## Q-12 — Accessibility/localization

- **Decision:** APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY.
- **Plan:** PLAN PREPARED.
- **Execution:** NOT STARTED.
- **Evidence:** MISSING.
- **Acceptance:** NOT ASSESSED.
- **Blocker:** B-18 OPEN.
- **Mappings:** DA-08, DC-07, P-15; B-18.
- **Implementation authorization:** NOT GRANTED.
- **DC-07 execution authorization:** NOT GRANTED.
- **Policy:** P-15 — Platform Accessibility and Localization Governance is **APPROVED — L1 DESIGN / POLICY ONLY**. P-13 remains a historical cross-reference; original not recovered. Any `APPROVED` status for P-13 refers only to the available historical cross-reference record.
- **Required:** keyboard, focus, SR, contrast, zoom, bidi, tables/forms, error announcements, native desktop behavior, platform-specific evidence, mandatory N/A workflow, AT review, Arabic/RTL review, evidence governance, fail-closed interim policy, separation of execution and acceptance, regression policy.
- **Criterion inventory:** `POLICY REQUIREMENT APPROVED — CRITERION INVENTORY NOT PREPARED`.
- **Conditional acceptance:** `CONDITIONALLY ACCEPTED` is not in effect for DA-08 or DC-07 and cannot bypass fail-closed acceptance.
- **Approval constraint:** DA-08 approval does not authorize DC-07, establish platform conformance, or establish platform acceptance. DC-07 remains `EXECUTION NOT STARTED`; B-18 remains `OPEN`.
- **No acceptance claim.**

## Q-13 — Complex studios

- **Status:** DEFERRED.
- **Mappings:** DA-09.
- **Scope:** Code, Presentation, Documents, Scene, Workplace, Romance.
- **No implementation or removal.**

## Q-14 — Windows environment

- **Status:** OPEN.
- **Mappings:** DO-05; B-19.
- **Required:** real Windows 11 host/VM; no local VM/ISO.
- **No Linux substitute.**

## Q-15 — Tkinter retirement

- **Status:** OPEN.
- **Mappings:** DO-06; B-17.
- **Required:** parity, tests, independent security review, rollback/recovery, no critical dependency, owner approval.
- **No retirement.**

## DA-10 — Group Owner Approval Authority & Approval/Execution Separation (new governance decision)

- **Status:** **APPROVED — L1 DESIGN ONLY.**
- **Identifier:** DA-10 — Group Owner Approval Authority & Approval/Execution Separation.
- **Mapping:** new identifier; it does not reassign Q-07 or alter DA-06/Q-07, DC-06, B-06, or B-14.
- **Approved authority:** Group Owner final approval authority for strategic decisions, budgets, expenses, and appointments formally referred to the Group Owner, within applicable group policies and the formally defined approval workflow.
- **Approval/execution separation:** Owner Approval is distinct from Authorized Execution; execution remains with authorized responsible personnel or service; an approval record is not an execution credential.
- **Mandatory controls:** least privilege; deny-by-default; authentication/reauthentication; independent approvals; separation of duties; protected audit records; audit integrity; DA-05 administrative IPC separation.
- **Open/PROPOSED:** complete administrative RBAC/permission matrix; command-level allowlists; financial thresholds; appointment categories/routing; two-person/multi-person approval; conflict-of-interest; emergency/exception; delegation/revocation; session/privilege duration; audit retention/evidence; risk-based reauthentication; Windows enforcement/verification; final role permissions.
- **No invented parameters:** no financial thresholds, spending limits, role permissions, numeric security parameters, or technical mechanisms are approved.
- **No implementation:** no source-code, runtime, security acceptance, production acceptance, or blocker closure.
- **Blockers:** B-01 NOT ACCEPTED; B-06/B-14 UNVERIFIED; B-08 POLICY; B-11 OPEN; B-13 UNREVIEWED; B-15 UNVERIFIED; R6-A0.7 NOT ACCEPTED.

## Summary

| Status | Q decisions |
|---|---|
| Design approved (L1) | Q-01 (DA-01 and DA-02 approved; mapping open), Q-04 (DA-03 approved; memory search/read deferred), Q-05 (DA-04 approved; Tauri-only streaming), Q-06 (DA-05 approved; admin auth open), Q-07, Q-09, Q-12 plan |
| Conditional | Q-03 |
| Open | Q-02, Q-10, Q-11, Q-14, Q-15 |
| Deferred | Q-08, Q-13 |

No Q decision authorizes implementation or security acceptance. DA-10 is separately approved and is not a Q decision; it does not alter Q-07. DA-07 is separately approved under Option B; Q-09 retains its historical design-direction status.
