# R6-A0.17 — Authorization Boundaries

## 1. Three levels

| Level | Meaning | Does not mean |
|---|---|---|
| L1 Design Approval | architecture/principles/boundaries | implementation, security acceptance, release |
| L2 Implementation Authorization | specific scoped file work | security acceptance, release |
| L3 Security Acceptance | independent evidence after implementation | implementation permission |

## 2. L1 — Design approval

Eligible for L1 approval:

- DA-01–DA-09 design statements. DA-01, DA-02, DA-03, DA-04, DA-05, DA-06, DA-07, DA-08, and DA-09 are approved; DA-06 is approved at L1 policy only, DA-09 at L1 scope only, and DA-08 at L1 design / accessibility governance plan only (plan prepared; execution not started; evidence missing; acceptance not assessed; B-18 open). DA-10 is separately approved below. P-15 is separately approved as platform governance.
- Conditional design direction DC-01–DC-07.
- Open/deferred DO-01–DO-09 status.

Does not approve:

- code or tests;
- security controls;
- blockers;
- production;
- Tkinter retirement;
- Git operations.

## 2A. DA-01 — seven identity boundaries (approved, L1 design only)

The owner approved the architectural separation of seven identities:

1. **OS User Identity** — Windows operating-system user identity.
2. **Application Principal** — application-level principal representing the application actor.
3. **UI Transport/Service Actor** — technical `ui` actor for UI-to-Gateway communication.
4. **Memory Owner** — owner of memory data; never determined from an untrusted client-supplied value.
5. **`fayd-admin`** — distinct, protected administrative identity.
6. **Natasha Companion Service Identity** — distinct from application principal, UI actor, Broker identity, and `fayd-admin`.
7. **Broker Service Identity** — distinct from application principal, UI actor, Natasha Companion Service identity, and `fayd-admin`.

**Architectural boundary vs runtime enforcement:** these are design boundaries. DA-01 does **not** establish that any separation is implemented, configured, tested, or independently accepted.

**Explicit exclusions:** no implementation; no administrative authentication implementation; no Broker or Natasha Companion implementation; no Windows service account configuration; no VSA compatibility/deployment; no N-01 fallback implementation; no blocker closure.

**App-profile-to-memory-owner mapping:** remains `OPEN — REQUIRES A DOCUMENTED, VERIFIED CONTRACT AND INDEPENDENT REVIEW`.

**Preserved restrictions:** Natasha Relay remains limited to the five approved operations; administrative authority remains separate; Broker authority remains protected.

The five Natasha Relay operations are exactly:

- `natasha.chat`
- `natasha.new_session`
- `natasha.current_session`
- `natasha.status`
- `natasha.cancel`

No expansion of these operations is authorized by DA-01, DA-02, DA-03, DA-04, or DA-05.

## 2B. DA-02 — actor/owner separation (approved, L1 design only)

- The technical `ui` actor is a **transport/service actor**, not a memory owner.
- The Gateway must **not** trust a client-supplied `owner` value.
- Memory ownership must be resolved through a trusted **server-side** application-profile-to-memory-owner mapping contract.
- The mapping contract remains `OPEN — REQUIRES A DOCUMENTED, VERIFIED CONTRACT AND INDEPENDENT REVIEW`.
- The approval grants **no** access to Natasha-private memory and **no** new runtime permission or privilege.

**Design principle vs runtime enforcement:** DA-02 is a design principle. It does **not** establish that Gateway enforcement exists or works, nor cache/index/database/storage/backup/restore isolation.

**Explicit exclusions:** no implementation; no mapping approval; no Natasha ownership/sharing change; no Broker/Companion implementation; no security acceptance; no blocker closure; no production release.

**DA-01 relationship:** DA-01 remains approved; DA-02 does not supersede it. Both remain separately traceable.

## 2C. DA-03 — initial restricted regular UI allowlist (approved, L1 design only)

**Owner decision:** **APPROVED — L1 DESIGN ONLY.**

**Owner approval wording (verbatim):**

> أوافق على DA-03 بصيغته الحالية، وأسمح بدمجه وثائقيًا في المشروع.

**Owner choices recorded:** own authorized conversation history only; approved knowledge sources only; read-only automation only.

The approved initial allowlist is exactly:

- **Application:** `app.get_status`, `app.get_version`, `app.get_capabilities`
- **Chat/conversation:** `chat.new_session`, `chat.send_message`, `chat.get_session`, `chat.list_sessions`, `chat.cancel`
- **Characters:** `characters.list_available`, `characters.get_profile`, `characters.select`
- **Memory:** `memory.get_workspace_status`
- **Learning/knowledge:** `learning.get_status`, `learning.list_available`, `knowledge.list_available`, `knowledge.search`
- **Automation:** `automation.list_own`, `automation.get_status`
- **Monitoring:** `monitoring.get_own_status`, `monitoring.get_service_health`
- **Preferences:** `settings.get_preferences`, `settings.update_preferences`

No expansion beyond this list is approved.

Operation-specific restrictions:

- `chat.list_sessions` returns only the authenticated user's own authorized sessions; it never exposes another user's sessions through client-supplied identifiers or owner values; authorization is enforced server-side.
- `characters.*` exposes only characters available to the authenticated application context; selection grants no additional permission.
- `knowledge.search` searches approved/authorized sources only, enforces source-level authorization server-side, and is not permission to private memory or unrestricted filesystem content.
- `automation.list_own` and `automation.get_status` are strictly read-only and expose only the authenticated user's own authorized automation information.
- `monitoring.get_service_health` returns sanitized, non-sensitive service health only; no secrets, credentials, private paths, internal tokens, or privileged diagnostics.
- `settings.update_preferences` is limited to ordinary presentation preferences such as language, theme, and display; it cannot modify authentication, identity, roles, permissions, service configuration, security policy, or administrative settings.

**Deferred and not approved:** `memory.search_own`, `memory.read_own`. They remain unavailable until the app-profile-to-memory-owner mapping is documented as a verified contract, its identity/authorization behavior is independently reviewed, and the owner separately approves the relevant design and implementation scope. No memory write, update, delete, promotion, reset, raw-memory, or private-memory operation is approved.

**Natasha Relay:** the exact five operations remain a separate restricted interface and are not merged into the regular UI allowlist. DA-03 does not change Natasha's service identity or authorize additional access.

**Prohibited operation classes:** `admin.*`; generic `broker.*` or Broker proxying; `ipc.forward`; `ipc.invoke_any`; `system.execute`; `system.shell`; direct SQL/database access; general filesystem read/write; `identity.assume`; `owner.set`; client-controlled actor/owner/role assignment; Natasha-private memory; permission grants/modifications; service start/stop or privileged service management; backup creation/restoration or administrative backup access; security-policy modification; privileged audit export or unrestricted diagnostics; arbitrary IPC forwarding or arbitrary command execution. This list is not permission to implement equivalent operations under different names.

**Mandatory contract constraints for every approved operation:**

1. Fixed, explicitly registered operation name.
2. Explicit, bounded input/output schema.
3. Reject unknown fields.
4. Validate types, lengths, sizes, and permitted values.
5. Authenticate the actual caller through the trusted application/service boundary.
6. Enforce authorization server-side for every request.
7. Never trust client-supplied actor, owner, role, or permission claims.
8. Apply rate, payload-size, and resource limits.
9. Apply audit requirements appropriate to the operation and its sensitivity.
10. Include positive and negative authorization tests in future implementation planning.
11. Keep administrative operations outside the regular UI Gateway.
12. Never expose the privileged Gateway token to React or browser-side application code.

These are design requirements, not evidence that the controls exist or have passed verification.

**Design approval vs runtime:** DA-03 does not implement any operation, change runtime behavior, establish Gateway enforcement, close a blocker, or grant security acceptance. The app-profile-to-memory-owner mapping remains `OPEN — REQUIRES A DOCUMENTED, VERIFIED CONTRACT AND INDEPENDENT REVIEW`. DA-03 does not close or reduce any R6-A0.7 security finding.

**DA-01/DA-02 relationship:** both remain approved and are not superseded. DA-03 does not resolve the mapping.

## 2D. DA-04 — Tauri-only streaming boundary (approved, L1 design only)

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

Approved architectural requirements:

- Tauri is the exclusive Streaming transport between React and the Python Gateway.
- React must never receive or access the Gateway Token or privileged credentials.
- Every Stream must be associated with an authenticated identity, a specific request, and a specific session.
- Authorization must be enforced on the trusted side, not inferred from client-supplied identifiers or claims.
- Session isolation must prevent cross-user and cross-session event delivery.
- Cancellation must be bound to the original authorized request.
- Reconnection requires fresh authorization checks; an old subscription must not be restored blindly.
- Ordinary UI Streaming must remain separate from administrative and Broker operations.

Approved logical flow:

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

Boundary requirements:

- **React may** submit approved chat requests, receive authorized Streaming events, request cancellation of its own authorized request, and display safe error/connection status.
- **React must not** connect directly to the protected Python Gateway, receive or store Gateway Tokens, receive privileged credentials, invoke arbitrary IPC operations, choose or impersonate the actor or Memory Owner, subscribe to arbitrary sessions/requests, or access administrative/Broker operations through Streaming.
- **Tauri** must expose only registered/allowlisted commands, mediate authorized events, keep privileged tokens outside React/browser JavaScript, enforce request/session correlation, reject unknown/unauthorized operations, prevent cross-session delivery, handle cancellation/termination safely, and avoid generic IPC forwarding.
- **Python Gateway** must authenticate the trusted caller, enforce authorization on every request/subscription, validate request/session ownership from trusted server-side context, produce events only for the authorized request/session, reject unauthorized cancellation/subscription attempts, and return sanitized errors.

Mandatory security categories for any future implementation:

- **Authentication:** Tauri IPC authentication remains OPEN; caller identity must come from a trusted mechanism; client-supplied actor/owner/role/session/request identifiers are not proof; separate review and owner approval are required.
- **Stream isolation:** bind every Stream to authenticated caller, authorized application context, request, session, and validated authorization decision; prevent cross-user/cross-session delivery, arbitrary subscription, stale subscription reuse, and post-cancellation leakage.
- **Cancellation:** target only the original authorized request; no cross-user/session cancellation; handle repeated/late cancellation safely; never bypass authorization.
- **Reconnection:** require renewed authorization; never restore an old subscription solely from a retained identifier; validate current identity, context, session, and request; fail safely for expired/invalid requests.
- **Error handling/buffering:** sanitize React-visible errors; expose no tokens, credentials, private paths, or privileged diagnostics; specify buffering/message-size limits before implementation; prevent unbounded consumption; release resources on termination.
- **Administrative separation:** no administrative Streaming endpoint, generic Broker proxy, or arbitrary IPC forwarding is approved; administrative operations remain outside the ordinary UI Gateway/Streaming boundary.

**Open design and verification items:** Tauri IPC authentication; trusted caller identity; stream/session/request correlation; cross-user/cross-session isolation; cancellation authorization; reconnection authorization and subscription lifecycle; sidecar disconnection/restart; buffering/backpressure/message-size limits; safe error handling/resource cleanup; Windows implementation/verification; independent security review/acceptance.

These are design requirements, not evidence of implementation or verification. No authentication protocol, token lifetime, buffer size, timeout, or numeric performance budget is selected by DA-04. Any such choice requires a separately documented and justified decision.

**Explicit limitations:** L1 design only; no implementation; no authorization to modify project files; no authentication-mechanism approval; no blocker closure; no security acceptance; no production acceptance; no Windows verification claim. Windows verification and independent security review/acceptance remain UNVERIFIED.

**B-13 relationship:** B-13 remains **UNREVIEWED**. DA-04 does not close, reduce, or accept B-13 or any R6-A0.7 finding.

**DA-01/DA-02/DA-03 relationship:** all remain approved and are not superseded. DA-04 does not expand the DA-03 regular UI allowlist.

## 2E. DA-05 — separate administrative IPC and identity boundary (approved, L1 design only)

**Owner decision:** **APPROVED — L1 DESIGN ONLY.**

**Approval basis:** explicit owner approval of the DA-05 proposal and authorization of documentation integration; no separate verbatim quotation or approval date was supplied.

**Identity separation:** the seven identities remain independent; no identity automatically inherits another identity's authority; `fayd-admin` remains a protected administrative identity and is not interchangeable with OS user, Application Principal, `ui`, Memory Owner, Natasha Companion identity, or Broker identity.

**Separate administrative IPC:**

- Administrative IPC must be logically and security-wise separate from the ordinary UI Gateway channel.
- It must have a distinct administrative identity and authentication boundary.
- Ordinary UI credentials, tokens, and capabilities must not authorize administrative operations.
- The ordinary `ui` actor must not access the administrative IPC boundary.
- Adding `/v1/admin` to the ordinary UI Gateway listener is not sufficient security separation.
- The administrative channel must not become a generic proxy to Broker or operating-system functionality.
- No specific IPC protocol or authentication mechanism is selected or approved.

**Administrative command restrictions:**

- Fixed, explicitly approved command allowlist.
- Per-command authorization decision.
- Least privilege and deny-by-default.
- High-risk operations require additional confirmation and/or reauthentication, subject to a separately verified design.
- Audit events protected against unauthorized alteration and deletion.
- Sanitized outputs and errors.
- Prohibit `admin.invoke`, generic Broker/arbitrary IPC forwarding, arbitrary OS command execution, and unrestricted filesystem/database/service-management access.
- No finalized administrative command list is approved by DA-05.

**Authentication and reauthentication remain OPEN:** exact administrative authentication mechanism; OS-backed authentication and Windows verification; reauthentication/expiry; administrative session lifecycle; credential/token handling; recovery/revocation.

No authentication method, token lifetime, timeout, or numeric security parameter is approved.

**Windows verification:** not implemented or verified on Windows. Future evidence must verify process/IPC separation, OS identity enforcement, administrative channel access restrictions, resistance to unauthorized handle/credential reuse, per-command authorization, audit integrity, reauthentication behavior, and failure/recovery behavior. Linux-only checks are not proof of Windows security.

**Explicit limitations:** L1 design only; no source-code, React/Tauri, Broker/Companion, Windows service, authentication implementation, runtime enablement, security acceptance, production acceptance, blocker closure, or data/schema/database/runtime change. Windows verification and independent security review/acceptance remain UNVERIFIED.

**Open/UNVERIFIED:** exact administrative authentication; OS-backed authentication/Windows; reauthentication/expiry; session lifecycle; credential/token handling; recovery/revocation; process/IPC separation; OS identity enforcement; administrative access restrictions; handle/credential-reuse resistance; per-command authorization; audit integrity; reauthentication behavior; failure/recovery; finalized command allowlist.

**B-11 relationship:** B-11 remains **OPEN**. B-13 remains **UNREVIEWED**; B-15 remains **UNVERIFIED**. DA-05 does not close, reduce, or accept any blocker or any R6-A0.7 finding. R6-A0.7 remains **NOT ACCEPTED**.

**DA-01/DA-02/DA-03/DA-04 relationship:** all remain approved and are not superseded. DA-05 does not resolve the app-profile-to-memory-owner mapping, does not expand the DA-03 allowlist, and does not alter the DA-04 streaming boundary. DA-04 streaming authentication and implementation details remain OPEN.

**DA-06:** **APPROVED — L1 POLICY ONLY** under the owner's M.16E delegation (2026-12-24); runtime enforcement and isolation evidence remain unverified. **DA-09:** **APPROVED — L1 SCOPE ONLY** under the same delegation; per-studio design remains deferred. **DA-08:** **APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY**; plan prepared; execution not started; evidence missing; acceptance not assessed; B-18 open. DA-07 is separately approved below; DA-10 is separately approved and does not alter DA-06/Q-07; P-15 is separately approved below.

## 2F. DA-10 — Group Owner Approval Authority & Approval/Execution Separation (approved, L1 design only)

**Owner decision:** **APPROVED — L1 DESIGN ONLY.**

**Approval provenance:** the owner explicitly approved the Group Owner approval principle and explicitly approved Option B, allocating the new identifier DA-10. Approval date not specified; no approval date invented.

**Approved authority:** the Group Owner has final approval authority for strategic decisions, budgets, expenses, and appointments formally referred to the Group Owner, within applicable group policies and the formally defined approval workflow. This does not extend to every operational, technical, security, or system-administration action.

**Approval/execution separation:**

- Owner Approval is distinct from Authorized Execution.
- Group Owner approval does not itself execute an operation.
- Execution remains with the appropriately authorized responsible personnel or service.
- The executor independently satisfies applicable authorization and validation requirements.
- An approval record is not an execution credential.
- Owner approval does not grant unrestricted filesystem, database, Broker, operating-system, service-management, or security-administration privileges.

**Mandatory security and audit controls:** least privilege; deny-by-default authorization; required authentication and reauthentication; applicable independent approvals; separation of duties; protected audit records; audit integrity; evidence preservation; DA-05 administrative IPC separation. No owner approval may suppress, erase, or rewrite the audit trail.

**Open/PROPOSED details:** complete administrative RBAC/permission matrix; detailed command-level administrative allowlists; financial approval thresholds and spending limits; appointment categories and routing; two-person or multi-person approval requirements; conflict-of-interest procedures; emergency and exception procedures; temporary delegation and revocation; administrative privilege and session duration; audit retention periods and evidence requirements; risk-based reauthentication rules; Windows-specific enforcement and verification; final role permissions for System Administrator, Security Administrator, Operations Administrator, Department Manager, and Finance Approver.

Categories A–E and role names remain design proposals only. No finalized authorization model, numeric threshold, spending limit, or technical mechanism is approved.

**DA-06 relationship:** DA-06 remains the existing Q-07 own/shareable/Natasha-private decision and is **APPROVED — L1 POLICY ONLY**; DA-10 does not alter Q-07, DC-06, B-06, or B-14.

**DA-01/DA-02/DA-03/DA-04/DA-05:** remain approved and are not superseded. The app-profile-to-memory-owner mapping remains OPEN; the DA-03 allowlist is unchanged; `memory.search_own` and `memory.read_own` remain deferred; Natasha Relay remains the five approved operations; DA-04 streaming authentication and implementation details remain OPEN; DA-05 administrative IPC and authentication boundaries remain mandatory, with authentication and Windows verification OPEN.

**DA-09:** **APPROVED — L1 SCOPE ONLY** under the owner's M.16E delegation (2026-12-24); per-studio design remains deferred. DA-08 is approved at L1 plan level only; P-15 is approved separately below.

**Explicit limitations:** L1 design only. No source-code, React/Tauri, Broker/Companion, Windows service, authentication implementation, runtime enablement, security acceptance, production acceptance, blocker closure, or data/schema/database/runtime change. Windows verification and independent security review/acceptance remain UNVERIFIED.

**Blocker relationship:** B-01 NOT ACCEPTED; B-06/B-14 UNVERIFIED; B-08 POLICY; B-11 OPEN; B-13 UNREVIEWED; B-15 UNVERIFIED; R6-A0.7 NOT ACCEPTED.

## 2G. DA-07 — Q-09 Home-first navigation (approved, L1 design only)

**Owner decision:** **APPROVED — L1 DESIGN ONLY.**

**Approved option:** **Option B — Approve with specified design amendments.**

**Approval provenance:** explicit owner approval of DA-07 under Option B, consolidating B-1 through B-9. Approval date not specified; no approval date invented.

**Q-09 status:** Q-09 retains `DESIGN APPROVED (L1)`, interpreted as design direction only; it is not retroactively reinterpreted as DA-07 owner approval.

**Nine DA-07 amendments (local DA-07 labels; not B-series security blockers):**

- **B-1 — Home-first Entry:** post-authentication Home; Home limited to the authenticated application profile’s available functions/sections; displayed navigation consistent with trusted authorization results.
- **B-2 — Authorized Navigation Areas:** navigation organized around authorized work areas; no implied permissions; no role/hierarchy/permission assignment inferred from labels or visibility.
- **B-3 — Visibility Is Not Authorization:** hiding is not authorization; displaying does not grant permission; visibility and operation authorization are separate; an administrative entry is a non-authorizing pointer only.
- **B-4 — Trusted Backend Enforcement:** every protected operation authorized by the trusted backend; unauthorized requests rejected even if manually constructed or invoked outside the visible UI; client-side restrictions never substitute for backend authorization.
- **B-5 — Reject Untrusted Client Claims:** client-supplied actor/role/owner/permission claims are not authorization evidence; authorization derives from trusted server-side identity and authorization context; DA-01/DA-02 boundaries preserved; app-profile-to-memory-owner mapping remains OPEN.
- **B-6 — Administrative Separation:** DA-05 separate administrative IPC and identity boundary preserved; no generic administrative invocation, Broker proxy, or administrative credentials in regular UI navigation; visible Administration is a non-authorizing pointer; no administrative command allowlist.
- **B-7 — Profile and Identity Boundaries:** navigation derives from trusted server-side authorization results; no invented role names/hierarchies/permission assignments; no Group Owner/System Administrator bypass of DA-05; DA-03 allowlist unchanged; no Natasha-private memory access or identity-boundary change.
- **B-8 — Accessibility and Localization:** Arabic RTL and English LTR; keyboard navigation and focus management as design requirements; accessibility/localization obligations preserved; no WCAG conformance or accessibility acceptance claim; DA-07 distinct from DA-08/DC-07 and P-13.
- **B-9 — Navigation Lifecycle and Failure Handling:** design requirements for direct URL/deep-link access, unauthorized navigation requests, stale permissions after profile/session changes, session expiration/reauthentication, cross-profile navigation, and safe error handling without sensitive disclosure; no tests or runtime behavior claimed.

**Scope:** L1 design only; no implementation, source-code changes, security verification, production acceptance, or blocker closure.

**Dependencies:** DA-01, DA-02, DA-03, and DA-05 remain mandatory and are not superseded. DA-08/DC-07 remain separate. P-15 is a separate approved platform governance decision. R6-A0.7 remains **NOT ACCEPTED**.

## 2H. P-15 — Platform Accessibility and Localization Governance (approved, L1 design/policy only)

**Owner decision:** **APPROVED — L1 DESIGN / POLICY ONLY.**

**Approval provenance:** explicit owner approval of P-15 as a new independent decision. Approval date not specified; no approval date invented.

**P-13 relationship:** P-13 remains a historical cross-reference only; original text and provenance were not recovered. P-15 is not recovered P-13 and does not reinterpret P-13.

**Identifier validation:** P-15 was unused in the current working tree and the 17 locally available commits. The shallow clone prevents a claim of global identifier uniqueness; P-15 is recorded with that disclosed registration limitation.

**Scope:** all project UI platforms — React + Tauri, Tkinter, and any future browser-based UI formally added to project scope. Each platform has a separate acceptance profile and evidence set; evidence is not cross-credited.

**Key requirements:** WCAG 2.2 A/AA for browser-based interfaces where applicable; documented desktop-equivalent assessment for Tkinter; Arabic RTL and English LTR; mandatory N/A workflow; multi-dimensional status model; risk-based AT coverage with human review; independent Arabic/RTL reviewer; structured evidence governance; fail-closed interim residual-risk policy; separation of execution and acceptance; regression policy.

**No execution or acceptance:** DC-07 remains `EXECUTION NOT STARTED`; evidence `MISSING`; acceptance `NOT ASSESSED`; B-18 `OPEN`.

**Explicit limitations:** L1 design/policy only. No source-code, React/Tauri, Tkinter code, test execution, accessibility acceptance, WCAG conformance, Windows verification, B-18 closure, or data/schema/database/runtime change.

**Canonical policy document:** `R6_A0_32_P15_ACCESSIBILITY_GOVERNANCE.md`.

## 3. L2 — Implementation authorization

Future authorization must identify:

- scope and decision IDs;
- exact files/components;
- permitted/prohibited changes;
- tests;
- preservation/rollback;
- Git permission (none by default);
- excluded data/subsystems;
- expiry/stop conditions.

No L2 is granted by R6-A0.17.

## 4. L3 — Security acceptance

Requires:

- independent evidence;
- executed tests;
- Windows evidence where applicable;
- R6-A0.7 closure;
- no open critical blocker;
- independent reviewer sign-off.

No L3 is granted.

## 5. Conditional approval meaning

`APPROVE CONDITIONALLY` means **conditional design approval only**, subject to listed evidence and subsequent owner confirmation. It does not authorize implementation, close a blocker, grant security acceptance, or authorize release.

## 6. Repository boundary

R6-A0.17 authorizes documentation-only changes:

- eight new Markdown files in `docs/architecture/`;
- one index update in `docs/architecture/README.md`.

It does not authorize source, tests, schemas, config, dependencies, database, services, or Git.

R6-A0.32 adds two documentation-only files for P-15 and DA-08 reconciliation; it does not change the R6-A0.17 authorization boundary.

## 7. Status

**BOUNDARIES DEFINED; DA-01, DA-02, DA-03, DA-04, DA-05, DA-07, AND DA-10 APPROVED — L1 DESIGN ONLY; P-15 APPROVED — L1 DESIGN / POLICY ONLY; DA-08 APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY; DC-07 NOT STARTED; B-18 OPEN; NO IMPLEMENTATION AUTHORIZED.**
