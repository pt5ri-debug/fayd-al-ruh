# R6-A0.17 — Corrected Owner Approval Package

## 1. Purpose

Present **design-level** owner decisions. Approval is Level 1 (design) only. It does not authorize implementation, security acceptance, production release, or Git operations.

## 2. Package structure and count correction

R6-A0.16 counted seven Q decisions as design-eligible. This package uses **nine individually approvable design statements** (`DA-01`–`DA-09`).

The difference is transparent:

- `DA-01` and `DA-02` separately express the identity-model separation and the Q-01 actor/owner principle.
- `DA-03`–`DA-08` map to Q-04, Q-05, Q-06, Q-07, Q-09, and Q-12.
- `DA-09` records the Q-13 deferral as a scope decision.

Nine DA statements are **not** nine new Q approvals and **not** nine implementation approvals.

`DA-10` is an additional, separately approved governance decision outside the original nine-statement `DA-01`–`DA-09` package. It is not a Q reassignment and does not alter `DA-06`/Q-07.

### Current owner decision status

| Decision | Status |
|---|---|
| DA-01 | **APPROVED — L1 DESIGN ONLY** |
| DA-02 | **APPROVED — L1 DESIGN ONLY** |
| DA-03 | **APPROVED — L1 DESIGN ONLY** |
| DA-04 | **APPROVED — L1 DESIGN ONLY** |
| DA-05 | **APPROVED — L1 DESIGN ONLY** |
| DA-06 | **APPROVED — L1 POLICY ONLY** (M.16E, 2026-12-24) |
| DA-09 | **APPROVED — L1 SCOPE ONLY** (M.16E, 2026-12-24) |
| DA-07 | **APPROVED — L1 DESIGN ONLY** |
| DA-08 | **APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY**; PLAN PREPARED; EXECUTION NOT STARTED; EVIDENCE MISSING; ACCEPTANCE NOT ASSESSED; B-18 OPEN |
| DA-10 | **APPROVED — L1 DESIGN ONLY** |
| P-15 | **APPROVED — L1 DESIGN / POLICY ONLY** |
| DC-01–DC-06 | Unchanged conditional status |
| DC-07 | EXECUTION NOT STARTED; EVIDENCE MISSING; ACCEPTANCE NOT ASSESSED |
| DO-01–DO-09 | Unchanged open/deferred status |
| B-01–B-20 | Unchanged individual blocker statuses |

## 3. Category A — Design decisions eligible for explicit approval

### DA-01 — Identity model separation

**Owner decision:** **APPROVED — L1 DESIGN ONLY.**

**Approved architectural separation:** seven distinct identities:

1. **OS User Identity** — the Windows operating-system user identity.
2. **Application Principal** — the application-level principal representing the application actor.
3. **UI Transport/Service Actor** — the technical `ui` actor used for UI-to-Gateway communication.
4. **Memory Owner** — the owner of memory data; memory ownership must not be determined from an untrusted client-supplied value.
5. **`fayd-admin`** — a distinct, protected administrative identity.
6. **Natasha Companion Service Identity** — a dedicated identity distinct from the ordinary application principal, UI actor, Broker identity, and `fayd-admin`.
7. **Broker Service Identity** — a dedicated identity distinct from the ordinary application principal, UI actor, Natasha Companion Service identity, and `fayd-admin`.

**Scope:** L1 architectural/design approval only.

**Explicit limitations:**

- Does not authorize implementation.
- Does not establish that any identity separation has been implemented or tested.
- Does not constitute security acceptance.
- Does not authorize production release.
- Does not authorize administrative authentication implementation.
- Does not authorize Broker or Natasha Companion implementation.
- Does not approve any Windows service account configuration.
- Does not approve Virtual Service Account compatibility or deployment.
- Does not approve the N-01 fallback account implementation.
- Does not close any security blocker.

**App-profile-to-memory-owner mapping:** remains

`OPEN — REQUIRES A DOCUMENTED, VERIFIED CONTRACT AND INDEPENDENT REVIEW`

DA-01 does **not** approve that mapping. No mapping is inferred or invented.

### DA-02 — Q-01 actor/owner separation principle

**Owner decision:** **APPROVED — L1 DESIGN ONLY.**

**Approved architectural principles:**

1. The technical `ui` actor is a transport/service actor, not a memory owner.
2. The Gateway must not trust a client-supplied `owner` value.
3. Memory ownership must be resolved through a trusted server-side application-profile-to-memory-owner mapping contract.
4. The mapping contract remains OPEN until documented, independently reviewed, and explicitly approved through its required process.
5. This approval grants no access to Natasha-private memory.
6. This approval does not grant any new runtime permission or privilege.

**Scope:** L1 architectural/design approval only. DA-02 does not supersede DA-01; both remain separately traceable.

**Explicit limitations:**

- Does not authorize implementation.
- Does not approve or close the app-profile-to-memory-owner mapping.
- Does not establish that Gateway enforcement exists or works.
- Does not establish cache, index, database, storage, backup, or restore isolation.
- Does not authorize access to Natasha-private memory.
- Does not authorize changes to Natasha's private ownership or sharing policy.
- Does not authorize Broker or Companion implementation.
- Does not constitute security acceptance.
- Does not close any security blocker.
- Does not authorize production release.

**App-profile-to-memory-owner mapping:** remains

`OPEN — REQUIRES A DOCUMENTED, VERIFIED CONTRACT AND INDEPENDENT REVIEW`

No mapping algorithm is selected, inferred, or approved.

### DA-03 — Q-04 initial restricted regular UI allowlist

**Owner decision:** **APPROVED — L1 DESIGN ONLY.**

**Owner approval wording (verbatim):**

> أوافق على DA-03 بصيغته الحالية، وأسمح بدمجه وثائقيًا في المشروع.

**Approved scope:** the initial restricted regular UI command allowlist below. This is design approval only; it does not implement any operation.

**Owner choices recorded:** own authorized conversation history only; approved knowledge sources only; read-only automation only.

#### A. Application status and capabilities

- `app.get_status`
- `app.get_version`
- `app.get_capabilities`

#### B. Chat and conversation management

- `chat.new_session`
- `chat.send_message`
- `chat.get_session`
- `chat.list_sessions`
- `chat.cancel`

`chat.list_sessions` must return only the authenticated user's own authorized sessions. It must never expose another user's sessions through client-supplied identifiers or owner values, and authorization must be enforced on the trusted server side.

#### C. Characters

- `characters.list_available`
- `characters.get_profile`
- `characters.select`

Only characters available to the authenticated application context may be exposed. Character selection must not grant additional permissions.

#### D. Memory

- `memory.get_workspace_status`

The following operations remain deferred and are **not** included in the approved initial allowlist:

- `memory.search_own`
- `memory.read_own`

They remain unavailable until all of the following occur:

1. The app-profile-to-memory-owner mapping is documented as a verified contract.
2. Its identity and authorization behavior is independently reviewed.
3. The owner separately approves the relevant design and any subsequent implementation scope.

No memory write, update, delete, promotion, reset, raw-memory, or private-memory operation is approved by DA-03.

#### E. Learning and knowledge

- `learning.get_status`
- `learning.list_available`
- `knowledge.list_available`
- `knowledge.search`

`knowledge.search` must search approved and authorized knowledge sources only, enforce source-level authorization on the trusted server side, and must not be interpreted as permission to access private memory or unrestricted filesystem content.

#### F. Automation

- `automation.list_own`
- `automation.get_status`

Both operations are strictly read-only and must expose only the authenticated user's own authorized automation information. No automation creation, modification, deletion, execution, scheduling, or administrative control is approved.

#### G. Monitoring

- `monitoring.get_own_status`
- `monitoring.get_service_health`

`monitoring.get_service_health` may return sanitized, non-sensitive service-health information only. It must not disclose secrets, credentials, private paths, internal tokens, or privileged diagnostic data.

#### H. Preferences

- `settings.get_preferences`
- `settings.update_preferences`

`settings.update_preferences` is limited to ordinary presentation preferences such as language, theme, and display preferences. It must not modify authentication, identity, roles, permissions, service configuration, security policy, or administrative settings.

#### Natasha Relay — separate unchanged boundary

The exact five previously approved Natasha Relay operations remain separate:

- `natasha.chat`
- `natasha.new_session`
- `natasha.current_session`
- `natasha.status`
- `natasha.cancel`

Natasha Relay is not merged into the regular UI allowlist. No general Natasha history, raw memory, learning, audit, reset, delete, promotion, owner, backup, restore, path, arbitrary Broker, or database operation is added. DA-03 does not change Natasha's service identity or authorize additional access.

#### Explicitly prohibited operation classes

The following remain outside the regular UI boundary:

- `admin.*`
- Generic `broker.*` access or Broker proxying
- `ipc.forward`
- `ipc.invoke_any`
- `system.execute`
- `system.shell`
- Direct SQL or database access
- General filesystem read/write access
- `identity.assume`
- `owner.set`
- Client-controlled actor, owner, or role assignment
- Natasha-private memory access
- Permission grants or permission modifications
- Service start/stop or privileged service management
- Backup creation, restoration, or administrative backup access
- Security-policy modification
- Privileged audit export or unrestricted diagnostic access
- Arbitrary IPC forwarding or arbitrary command execution

This list is not permission to implement equivalent operations under different names.

#### Mandatory authorization and contract constraints

For every approved regular UI operation:

1. Use a fixed, explicitly registered operation name.
2. Define an explicit, bounded input and output schema.
3. Reject unknown fields.
4. Validate input types, lengths, sizes, and permitted values.
5. Authenticate the actual caller through the trusted application/service boundary.
6. Enforce authorization server-side for every request.
7. Never trust client-supplied actor, owner, role, or permission claims.
8. Apply appropriate rate, payload-size, and resource limits.
9. Apply audit requirements appropriate to the operation and its sensitivity.
10. Include positive and negative authorization test requirements in future implementation planning.
11. Keep administrative operations outside the regular UI Gateway.
12. Never expose the privileged Gateway token to React or browser-side application code.

These are approved architectural requirements, not evidence that the controls currently exist or have passed verification.

**Limitations:** no implementation; no runtime change; no security acceptance; no blocker closure; no evidence that Gateway enforcement exists or works; no approval of memory search/read; no Natasha-private access; no allowlist expansion; no permission expansion; no resolution of the app-profile-to-memory-owner mapping; no closure or reduction of any R6-A0.7 finding.

**Remaining verification:** Tauri command inventory, per-command authorization, positive and negative endpoint tests.

### DA-04 — Q-05 Tauri-mediated streaming architecture

**Owner decision:** **APPROVED — L1 DESIGN ONLY.**

**Owner approval wording (verbatim):**

> أوافق على DA-04 وفق التصميم المعماري المقترح، مع اعتماد Tauri كقناة Streaming الوحيدة بين React وPython Gateway.
>
> أعتمد منع وصول React إلى Gateway Token أو أي صلاحيات مميزة، وربط كل Stream بطلب وجلسة وهوية مصادق عليها، وفرض التفويض على الجانب الموثوق، مع عزل الجلسات والتحقق من صلاحية إعادة الاتصال والإلغاء.
>
> كما أعتمد الفصل التام بين Streaming العادي والعمليات الإدارية وعمليات Broker.
>
> هذه موافقة تصميمية من المستوى L1 فقط، ولا تمنح إذنًا بالتنفيذ أو تعديل ملفات المشروع أو اعتماد آلية المصادقة أو إغلاق أي عائق أمني.
>
> تظل تفاصيل المصادقة، وعزل الجلسات، وإعادة الاتصال، والتعامل مع الأخطاء، والاختبارات الأمنية واختبارات Windows مفتوحة للمراجعة والاعتماد المستقل.

**Approved architectural direction:**

1. Tauri is the exclusive Streaming transport between React and the Python Gateway.
2. React must never receive or access the Gateway Token or privileged credentials.
3. Every Stream must be associated with an authenticated identity, a specific request, and a specific session.
4. Authorization must be enforced on the trusted side, not inferred from client-supplied identifiers or claims.
5. Session isolation must prevent one user or session from receiving another user's Streaming events.
6. Cancellation must be bound to the original authorized request.
7. Reconnection requires fresh authorization checks; an old subscription must not be restored blindly.
8. Ordinary UI Streaming must remain separate from administrative and Broker operations.

**Approved logical flow:**

```text
React UI
    |
    | Restricted Tauri IPC commands and events
    v
Tauri Rust Shell
    |
    | Authenticated, controlled sidecar communication
    v
Python Gateway / Sidecar
```

#### React boundary

React may:

- Submit approved chat requests through defined Tauri commands.
- Receive authorized Streaming events through Tauri-mediated events.
- Request cancellation of its own authorized request.
- Display safe error and connection status information.

React must not:

- Connect directly to the protected Python Gateway.
- Receive or store Gateway Tokens.
- Receive privileged service credentials.
- Invoke arbitrary IPC operations.
- Choose or impersonate the authenticated actor or Memory Owner.
- Subscribe to arbitrary sessions or requests.
- Access administrative or Broker operations through Streaming.

#### Tauri boundary

Tauri is the controlled transport and mediation layer. Its responsibilities must include:

- Exposing only explicitly registered and allowlisted commands.
- Mediating authorized Streaming events between the trusted backend and React.
- Keeping privileged tokens outside React and browser-side JavaScript.
- Enforcing request/session correlation at the transport boundary.
- Rejecting unknown or unauthorized operations.
- Preventing cross-session event delivery.
- Handling cancellation and connection termination safely.
- Avoiding generic IPC forwarding or arbitrary command invocation.

These are design requirements. This document does not claim that these controls are implemented or verified.

#### Python Gateway boundary

The Python Gateway remains responsible for:

- Authenticating the trusted caller.
- Enforcing authorization on every request and subscription.
- Validating request and session ownership using trusted server-side context.
- Enforcing the approved application identity and actor boundaries.
- Producing Streaming events only for the authorized request/session.
- Rejecting unauthorized cancellation and subscription attempts.
- Returning sanitized errors without exposing credentials, private paths, or internal secrets.

The Gateway Token must not be passed to React.

#### Mandatory security requirements for any future implementation

**Authentication**

- Tauri IPC authentication mechanism remains OPEN.
- The actual caller identity must be established through a trusted mechanism.
- A client-supplied actor, owner, role, session ID, or request ID is not proof of authorization.
- The authentication design requires separate review and owner approval before implementation.

**Stream isolation**

Every Stream must be bound to:

- An authenticated caller.
- An authorized application context.
- A specific request.
- A specific session.
- A validated authorization decision.

The implementation must prevent:

- Cross-user event delivery.
- Cross-session event delivery.
- Subscription to arbitrary request identifiers.
- Reuse of an old subscription after authorization context changes.
- Event leakage after cancellation or session termination.

**Cancellation**

- Cancellation must target only the original authorized request.
- A client must not cancel another user's or session's request.
- Repeated or late cancellation must be handled safely.
- Cancellation must not bypass authorization.

**Reconnection**

- Reconnection must require renewed authorization.
- Old subscriptions must not be restored solely because a client retains an identifier.
- Reconnection must validate the current identity, application context, session, and request.
- Expired or invalid requests must fail safely.

**Error handling and buffering**

- Errors exposed to React must be sanitized.
- Tokens, credentials, private paths, and privileged diagnostics must not appear in client-visible errors.
- Buffering and message-size limits must be specified before implementation.
- Backpressure and disconnected-client behavior must not create unbounded resource consumption.
- Stream termination must release associated resources safely.

**Administrative separation**

- No administrative Streaming endpoint is approved by DA-04.
- No generic Broker proxy is approved.
- No arbitrary IPC forwarding is approved.
- Administrative operations remain outside the ordinary UI Gateway and Streaming boundary.
- Existing protected administrative identity and access requirements remain unchanged.

#### Open design and verification items

DA-04 does not resolve the following matters. They remain explicitly OPEN or UNVERIFIED:

1. Tauri IPC authentication mechanism.
2. Trusted caller identity establishment.
3. Stream/session/request correlation implementation.
4. Cross-user and cross-session isolation implementation.
5. Cancellation authorization implementation.
6. Reconnection authorization and subscription lifecycle.
7. Sidecar disconnection and restart behavior.
8. Buffering, backpressure, and message-size limits.
9. Safe error handling and resource cleanup.
10. Windows-specific implementation and verification.
11. Independent security review and acceptance.

No authentication protocol, token lifetime, buffer size, timeout, or numeric performance budget is selected by DA-04. Any such choice requires a separately documented and justified decision.

**Explicit limitations:**

- L1 design approval only.
- No implementation authorization.
- No authorization to modify project files.
- No approval of an authentication mechanism.
- No closure of any security blocker; B-13 remains **UNREVIEWED**.
- No security acceptance or production acceptance.
- No Windows verification claim.
- Windows verification remains UNVERIFIED.
- Independent security review and acceptance remain UNVERIFIED.

**Remaining verification:** token-leak, reconnect, cancellation, backpressure, session-isolation, administrative-boundary, sidecar-restart, and Windows tests.

**DA-01/DA-02/DA-03 relationship:** all remain **APPROVED — L1 DESIGN ONLY**; DA-04 does not supersede them, does not resolve the mapping, and does not expand the DA-03 regular UI allowlist.

### DA-05 — Q-06 separate administrative IPC and identity boundary

**Owner decision:** **APPROVED — L1 DESIGN ONLY.**

**Approval basis:** explicit owner approval of the DA-05 proposal and authorization of this documentation integration. No separate verbatim owner quotation or approval date was supplied in the integration task.

**Approved identity separation:**

- OS User Identity
- Application Principal
- UI Transport/Service Actor (`ui`)
- Memory Owner
- `fayd-admin`
- Natasha Companion Service Identity
- Broker Service Identity

No identity automatically inherits the authority or permissions of another identity. `fayd-admin` remains a protected administrative application identity and is not interchangeable with the OS user, Application Principal, `ui`, Memory Owner, Natasha Companion identity, or Broker identity.

**Approved separate administrative IPC boundary:**

- Administrative IPC must be logically and security-wise separate from the ordinary UI Gateway channel.
- Administrative IPC must have a distinct administrative identity and authentication boundary.
- Ordinary UI credentials, tokens, and capabilities must not authorize administrative operations.
- The ordinary `ui` actor must not access the administrative IPC boundary.
- Merely adding an `/v1/admin` route to the ordinary UI Gateway listener does not constitute sufficient security separation.
- The administrative channel must not become a generic proxy to Broker or operating-system functionality.

No specific IPC protocol or authentication mechanism is selected or approved by DA-05.

**Administrative command restrictions:**

- Administrative operations must use a fixed, explicitly approved command allowlist.
- Each administrative command must have its own authorization decision.
- Least privilege and deny-by-default behavior are mandatory.
- High-risk operations require an additional confirmation and/or reauthentication control, subject to a separately verified design.
- Administrative audit events must be protected against unauthorized alteration and deletion.
- Outputs and errors must be sanitized.
- Generic commands such as `admin.invoke` are prohibited.
- Generic Broker forwarding or arbitrary IPC forwarding is prohibited.
- Arbitrary operating-system command execution through the administrative UI is prohibited.
- Unrestricted filesystem, database, or service-management access is prohibited.

No finalized administrative command list is approved by DA-05. That list requires a separate documented review and owner decision.

**Authentication and reauthentication remain OPEN:**

- Exact administrative authentication mechanism.
- OS-backed authentication method and its Windows verification.
- Reauthentication mechanism and expiry behavior.
- Administrative session lifecycle.
- Credential and token handling.
- Recovery and revocation behavior.

No authentication method, token lifetime, timeout, or numeric security parameter is approved by DA-05.

**Windows verification:**

The architecture is not implemented or verified on Windows. Future evidence must verify:

- Actual process and IPC separation.
- OS identity enforcement.
- Administrative channel access restrictions.
- Resistance to unauthorized handle or credential reuse.
- Per-command authorization.
- Audit integrity.
- Reauthentication behavior.
- Failure and recovery behavior.

Linux-only checks must not be presented as proof of Windows security.

**Explicit limitations:**

- L1 design approval only.
- No source-code implementation authorization.
- No React or Tauri implementation authorization.
- No Broker or Companion implementation authorization.
- No Windows service creation or configuration authorization.
- No authentication implementation authorization.
- No runtime enablement.
- No security acceptance or production acceptance.
- No closure of any security blocker.
- No change to data, schemas, databases, or existing runtime behavior.
- Windows verification remains UNVERIFIED.
- Independent security review and acceptance remain UNVERIFIED.

**Open/UNVERIFIED items:**

1. Exact administrative authentication mechanism.
2. OS-backed authentication method and Windows verification.
3. Reauthentication mechanism and expiry behavior.
4. Administrative session lifecycle.
5. Credential and token handling.
6. Recovery and revocation behavior.
7. Actual process and IPC separation on Windows.
8. OS identity enforcement on Windows.
9. Administrative channel access restrictions on Windows.
10. Resistance to unauthorized handle or credential reuse.
11. Per-command authorization implementation.
12. Audit integrity implementation.
13. Reauthentication behavior implementation.
14. Failure and recovery behavior.
15. Finalized administrative command allowlist.

**B-11 relationship:** B-11 remains **OPEN**. DA-05 does not approve an administrative authentication mechanism or close B-11. B-13 remains **UNREVIEWED**; B-15 remains **UNVERIFIED**. DA-05 does not close, reduce, or accept any blocker or any R6-A0.7 finding. R6-A0.7 remains **NOT ACCEPTED**.

**DA-01/DA-02/DA-03/DA-04 relationship:** all remain **APPROVED — L1 DESIGN ONLY**. DA-05 does not supersede them, does not resolve the app-profile-to-memory-owner mapping, does not expand the DA-03 allowlist, and does not alter the DA-04 streaming boundary. DA-04 streaming authentication and implementation details remain OPEN.

**DA-06:** **APPROVED — L1 POLICY ONLY** under the owner's M.16E delegation (2026-12-24); runtime enforcement and isolation evidence remain unverified. **DA-09:** **APPROVED — L1 SCOPE ONLY** under the same delegation; per-studio design remains deferred. DA-08 is **APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY** (plan prepared; execution not started; evidence missing; acceptance not assessed; B-18 open). DA-07 and DA-10 are separately approved below; P-15 is separately approved below. Neither alters DA-06/Q-07.

### DA-06 — Q-07 own/shareable access and Natasha-private denial policy

**Owner decision:** **APPROVED — L1 POLICY ONLY.**

**Approval provenance:** the owner's latest explicit delegation recorded in M.16E,
2026-12-24 (UTC). This is a subsequent approval, not a historical approval predating
this task.

**Approved policy direction:**

> "I approve the policy direction that own-memory access follows authenticated
> ownership, shareable-owner access follows explicit policy, Natasha-private memory
> remains denied to ordinary UI and shared-character actors, and promotion remains
> privileged."

**Preserved restrictions:**

- Own-memory access follows authenticated ownership.
- Shareable-owner access follows explicit policy and trusted authorization.
- Natasha-private memory remains denied to ordinary UI and shared-character actors.
- Promotion remains privileged and subject to its existing approval boundary.
- No implementation, isolation success, or security acceptance is implied.
- Gateway, cache, index, Companion, Broker, storage, backup, and restore isolation
  still require evidence.
- DA-10 does not supersede or alter DA-06/Q-07.

- **Scope:** L1 policy only.
- **Exclusions:** does not establish that implementation or isolation testing has
  succeeded; does not authorize code, schema, database, migration, UI, or runtime
  change; does not close a blocker or establish production readiness.
- **Remaining verification:** Gateway, cache, index, Companion, Broker, storage,
  backup, and restore isolation evidence; independent security acceptance remains
  absent.

### DA-07 — Q-09 Home-first navigation

**Owner decision:** **APPROVED — L1 DESIGN ONLY.**

**Approved option:** **Option B — Approve with specified design amendments.**

**Approval provenance:** explicit owner approval of DA-07 under Option B, consolidating the nine amendments below. Approval date not specified; no approval date was invented.

**Decision subject:** Home-first navigation with mandatory authorization separation. The approved navigation order is Home, Chat, Characters, Memory, Learning, Knowledge, Automation, Monitoring, Settings, Administration.

**Q-09 status:** Q-09 retains its existing `DESIGN APPROVED (L1)` status, interpreted under the Decision Identifier Policy as **design direction only**. It is not retroactively reinterpreted as explicit owner approval of DA-07.

**Nine consolidated DA-07 amendments (local DA-07 labels; these are not global B-series security blockers):**

#### DA-07 B-1 — Home-first Entry

- After successful authentication, the user enters the Home workspace.
- Home displays only functions and sections available to the authenticated application profile.
- The displayed navigation must be consistent with trusted authorization results.

#### DA-07 B-2 — Authorized Navigation Areas

- Organize navigation around the user's authorized work areas.
- Navigation must not imply permissions the user does not possess.
- No role, organizational hierarchy, or permission assignment may be inferred from navigation labels or visibility.

#### DA-07 B-3 — Visibility Is Not Authorization

- Hiding a menu item is not an authorization control.
- Displaying a menu item does not grant permission.
- Navigation visibility and operation authorization are separate concerns.
- An administrative navigation entry, if displayed, is only a non-authorizing pointer.

#### DA-07 B-4 — Trusted Backend Enforcement

- Every protected operation must be authorized by the trusted backend.
- Unauthorized requests must be rejected even if manually constructed or invoked outside the visible UI.
- Client-side navigation restrictions must never substitute for backend authorization.

#### DA-07 B-5 — Reject Untrusted Client Claims

- Do not trust client-supplied actor, role, owner, or permission claims as authorization evidence.
- Authorization decisions must derive from trusted server-side identity and authorization context.
- Preserve DA-01 and DA-02 identity and ownership boundaries.
- App-profile-to-memory-owner mapping remains OPEN.

#### DA-07 B-6 — Administrative Separation

- Preserve DA-05's separate administrative IPC and identity boundary.
- Regular UI navigation must not expose generic administrative invocation, generic Broker proxy, or administrative credentials.
- Any visible Administration entry is a non-authorizing pointer only.
- DA-07 does not approve an administrative command allowlist.
- Administrative access remains subject to DA-05 and its separately approved controls.

#### DA-07 B-7 — Profile and Identity Boundaries

- Navigation is derived from trusted server-side authorization results.
- Do not invent role names, hierarchies, or permission assignments.
- Do not infer that Group Owner or System Administrator automatically bypasses DA-05.
- Do not alter DA-03's approved regular UI allowlist.
- Do not grant access to Natasha-private memory or change existing identity boundaries.

#### DA-07 B-8 — Accessibility and Localization

- Support Arabic RTL and English LTR.
- Include keyboard navigation and appropriate focus management in the design requirements.
- Preserve relevant accessibility and localization obligations.
- Do not claim WCAG conformance or accessibility acceptance based on this documentation integration.
- Preserve the distinction between DA-07 and DA-08/DC-07, the historical P-13 cross-reference, and the separate P-15 platform governance decision.

#### DA-07 B-9 — Navigation Lifecycle and Failure Handling

Document design requirements for:

- Direct URL and deep-link access.
- Unauthorized navigation requests.
- Stale permissions after profile or session changes.
- Session expiration and reauthentication.
- Cross-profile navigation.
- Safe error handling without disclosure of sensitive information.

These remain design requirements and future verification topics. No tests or runtime behavior are claimed as implemented or verified.

**Approval scope:** L1 design approval only. DA-07 approves the Home-first navigation design and the nine amendments above. It does not authorize implementation, source-code changes, security verification, production acceptance, or blocker closure.

**Exclusions:** no implementation; no source-code changes; no security verification; no production acceptance; no B-series blocker closure/downgrade/reclassification; no role or permission assignment; no administrative command allowlist; no authentication mechanism, token lifetime, session timeout, or numeric security parameter; no app-profile-to-memory-owner mapping approval; no Natasha-private memory access change; no change to DA-03's allowlist; no change to DA-05's administrative boundary; no retroactive reinterpretation of Q-09.

**Dependencies:** DA-01, DA-02, DA-03, and DA-05 remain mandatory and are not superseded. DA-08 is approved at L1 plan level only; DC-07 remains a separate execution activity. P-13 remains a historical cross-reference; P-15 is a separate approved platform governance decision. R6-A0.7 remains **NOT ACCEPTED**.

### P-15 — Platform Accessibility and Localization Governance

**Owner decision:** **APPROVED — L1 DESIGN / POLICY ONLY.**

**Approval provenance:** explicit owner approval of P-15 as a new independent decision. Approval date not specified; no approval date invented.

**Identifier validation:** the current P-series ends at P-14. `P-15` and `P-16` were not found in the current working tree or the 17 locally available commits. The repository is a shallow clone; global identifier uniqueness across the complete history or an authoritative external registry cannot be verified. P-15 is recorded as an approved identifier with that disclosed registration limitation.

**P-13 relationship:** P-13 remains a historical cross-reference only. Its original decision text and provenance were not recovered. P-15 is not recovered P-13, does not claim historical equivalence, and does not reinterpret P-13.

**Scope:** platform accessibility and localization governance for all project UI platforms: React + Tauri, Tkinter, and any future browser-based UI formally added to project scope. Each platform has a separate acceptance profile and evidence set; evidence is not cross-credited.

**Key requirements:** WCAG 2.2 A/AA for browser-based interfaces where applicable; documented desktop-equivalent assessment for Tkinter; Arabic RTL and English LTR; no claim that navigation alignment alone proves RTL support; mandatory N/A workflow; multi-dimensional status model; risk-based assistive-technology coverage with human review; independent Arabic/RTL reviewer; structured evidence governance; fail-closed interim residual-risk policy; separation of execution and acceptance; regression policy.

**Canonical policy document:** [`R6_A0_32_P15_ACCESSIBILITY_GOVERNANCE.md`](R6_A0_32_P15_ACCESSIBILITY_GOVERNANCE.md).

**Exclusions:** no implementation; no test execution; no WCAG conformance; no accessibility acceptance; no Windows verification; no B-18 closure; no change to DA-01/DA-02/DA-03/DA-04/DA-05/DA-06/DA-07/DA-10.

### DA-08 — Q-12 WCAG 2.2 AA and RTL/LTR acceptance plan

**Status:** **APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY**; Plan `PLAN PREPARED`; Execution `NOT STARTED`; Evidence `MISSING`; Acceptance `NOT ASSESSED`; B-18 `OPEN`; Implementation authorization `NOT GRANTED`; DC-07 execution authorization `NOT GRANTED`.

**Reconciliation:** DA-08 is reconciled against AM-1 through AM-9 and P-15. The plan adopts the requirement to prepare and classify the full WCAG 2.2 A/AA inventory; the criterion inventory itself is `POLICY REQUIREMENT APPROVED — CRITERION INVENTORY NOT PREPARED`. The plan also adopts the mandatory N/A workflow, platform-specific RTL/LTR evidence, keyboard and focus requirements (P-15 §8A), the accessibility coverage framework (P-15 §8B), risk-based AT review, layered evidence, fail-closed failure rules, the `CONDITIONALLY ACCEPTED` guardrail (P-15 §7A), separation from P-15/DC-07/B-18, and the owner-policy decision boundaries. See [`R6_A0_32_DA08_RECONCILIATION.md`](R6_A0_32_DA08_RECONCILIATION.md).

**P-15 status:** `OWNER DECISION RECORDED`. P-15 and its approved platform scope were not part of the DA-08 approval request and must not be requested again.

**Owner approval record:** DA-08 is **APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY**. The approval is subject to all seven owner constraints below.

1. DA-08 approval does not authorize starting DC-07.
2. DA-08 approval does not establish accessibility conformance or actual acceptance of any platform.
3. DC-07 remains `EXECUTION NOT STARTED`.
4. B-18 remains `OPEN`.
5. AT test combinations, qualified Arabic/RTL reviewers, and evidence-retention duration must be determined before the relevant execution stages specified in the governing documents.
6. No failed mandatory criterion may be accepted. Missing evidence must never be treated as a successful result.
7. P-13 must not be reinterpreted as a recovered decision. P-15 remains an independent decision.

- **Scope:** L1 plan.
- **Exclusions:** no accessibility acceptance is claimed; no implementation authorization; no DC-07 execution authorization; no platform conformance or platform acceptance established.
- **Remaining verification:** executed evidence, native review, and the designated DC-07 acceptance authority.

### DA-09 — Q-13 deferral of complex studios

**Owner decision:** **APPROVED — L1 SCOPE ONLY.**

**Approval provenance:** the owner's latest explicit delegation recorded in M.16E,
2026-12-24 (UTC). This is a subsequent approval, not a historical approval predating
this task.

**Approved deferral applies to:** Code, Presentation, Documents, Scene, Workplace,
and Romance.

**Preserved restrictions:**

- Deferral does not authorize removal of existing functionality.
- Deferral does not authorize implementation of those studios.
- Each studio requires its own design when scheduled.
- Existing project capabilities and data must be preserved.
- DA-09 is not a code-change authorization.

- **Scope:** L1 scope only.
- **Exclusions:** does not authorize removal of existing functionality; does not
  authorize implementation of those studios; does not authorize code, schema,
  database, migration, UI, or runtime change; does not close a blocker.
- **Remaining verification:** per-studio design when scheduled; separate L2 and L3
  remain required.

### DA-10 — Group Owner Approval Authority & Approval/Execution Separation

**Owner decision:** **APPROVED — L1 DESIGN ONLY.**

**Approval provenance:** the owner explicitly approved the Group Owner approval principle and explicitly approved Option B, allocating the new identifier DA-10. The approval date is not specified; no approval date was invented.

**Approved Group Owner authority:** the Group Owner has final approval authority for:

- Strategic decisions formally referred to the Group Owner.
- Budgets formally referred for owner approval.
- Expenses formally referred for owner approval.
- Appointments formally referred for owner approval.

This authority is exercised within applicable group policies and the formally defined approval workflow. It does not automatically extend to every operational, technical, security, or system-administration action.

**Approval and execution separation:**

- Owner Approval is distinct from Authorized Execution.
- Group Owner approval does not itself execute an operation.
- Actual execution remains with the appropriately authorized responsible personnel or service.
- The executor must independently satisfy applicable authorization and validation requirements.
- An approval record is not an execution credential.
- Owner approval does not grant unrestricted filesystem, database, Broker, operating-system, service-management, or security-administration privileges.

**Mandatory security and audit controls:** the Group Owner cannot bypass or waive least privilege, deny-by-default authorization, required authentication and reauthentication, applicable independent approvals, separation of duties, protected audit records, audit integrity, evidence preservation, or the DA-05 administrative IPC separation. No owner approval may suppress, erase, or rewrite the audit trail.

**Open/PROPOSED details — not approved by DA-10:**

1. Complete administrative RBAC/permission matrix.
2. Detailed command-level administrative allowlists.
3. Financial approval thresholds and spending limits.
4. Appointment categories and routing.
5. Two-person or multi-person approval requirements.
6. Conflict-of-interest procedures.
7. Emergency and exception procedures.
8. Temporary delegation and revocation.
9. Administrative privilege and session duration.
10. Audit retention periods and evidence requirements.
11. Risk-based reauthentication rules.
12. Windows-specific enforcement and verification.
13. Final role permissions for System Administrator, Security Administrator, Operations Administrator, Department Manager, and Finance Approver.

The previously discussed categories A–E (read, review, approve, execute, security/identity administration) and role names remain design proposals only. DA-10 does not approve a finalized authorization model or final role permissions.

**No invented parameters:** DA-10 does not establish financial thresholds, spending limits, appointment categories, delegation rules, numeric security parameters, or technical mechanisms.

**DA-06 relationship:** DA-06 remains the existing `Q-07 own/shareable access and Natasha-private denial policy` decision. DA-10 does not rename, replace, duplicate, or reassign DA-06; it does not alter Q-07, DC-06, B-06, or B-14.

**DA-01/DA-02/DA-03/DA-04/DA-05 relationship:** all remain **APPROVED — L1 DESIGN ONLY** and are not superseded. The app-profile-to-memory-owner mapping remains OPEN; the DA-03 allowlist is unchanged; `memory.search_own` and `memory.read_own` remain deferred; Natasha Relay remains the five approved operations; DA-04 streaming authentication and implementation details remain OPEN; DA-05 administrative IPC and authentication boundaries remain mandatory, with authentication and Windows verification OPEN.

**DA-09:** **APPROVED — L1 SCOPE ONLY** under the owner's M.16E delegation (2026-12-24); per-studio design remains deferred. DA-08 is approved at L1 plan level only; P-15 is approved separately above.

**Explicit limitations:** L1 design approval only. DA-10 does not authorize source-code implementation, React/Tauri implementation, Broker/Companion implementation, Windows service creation or configuration, authentication implementation, runtime enablement, security acceptance, production acceptance, blocker closure, or any change to data, schemas, databases, or existing runtime behavior. Windows verification and independent security review/acceptance remain UNVERIFIED.

**Blocker relationship:** DA-10 does not change any blocker status. B-01 remains **NOT ACCEPTED**; B-06 and B-14 remain **UNVERIFIED**; B-08 remains **POLICY**; B-11 remains **OPEN**; B-13 remains **UNREVIEWED**; B-15 remains **UNVERIFIED**; R6-A0.7 remains **NOT ACCEPTED**.

## 4. Approval limits

Approving any DA item:

- approves design direction only;
- does not authorize code;
- does not close a blocker;
- does not accept security;
- does not authorize production;
- does not authorize Tkinter retirement;
- does not authorize Git operations.

## 5. Status

**DA-01, DA-02, DA-03, DA-04, DA-05, DA-07, AND DA-10 APPROVED — L1 DESIGN ONLY. DA-06 APPROVED — L1 POLICY ONLY (M.16E, 2026-12-24); RUNTIME ENFORCEMENT AND ISOLATION EVIDENCE REMAIN UNVERIFIED. DA-09 APPROVED — L1 SCOPE ONLY (M.16E, 2026-12-24); PER-STUDIO DESIGN REMAINS DEFERRED. P-15 APPROVED — L1 DESIGN / POLICY ONLY. DA-08 APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY; EXECUTION NOT STARTED; EVIDENCE MISSING; ACCEPTANCE NOT ASSESSED; B-18 OPEN.**
