# R6-A0.17 — Change and Source Provenance

## 1. Purpose

Record the documentation-only corrections and integration. No source code, tests, schemas, configuration, dependencies, database, services, or Git state changed.

## 2. Source documents

### R6-A0.16

Available at `/tmp/fayd-al-ruh-r6-a0.16/` — 13 Markdown documents plus `SHA256SUMS`/`CHECKSUM_VERIFICATION.txt`.

Primary inputs:

- `R6_A0_16_EXECUTIVE_REVIEW.md`
- `DECISION_GOVERNANCE_MATRIX.md`
- `Q01_Q15_FINAL_STATUS_REGISTER.md`
- `B01_B20_RECLASSIFIED_BLOCKER_REGISTER.md`
- `R6_A0_7_SECURITY_ACCEPTANCE_CLOSURE_PLAN.md`
- `IMPLEMENTATION_AUTHORIZATION_GATE.md`
- `SECURITY_ACCEPTANCE_AND_PRODUCTION_RELEASE_GATES.md`
- `OWNER_APPROVAL_PACKAGE.md`
- `OWNER_DECISION_RESPONSE_TEMPLATE.md`
- `EVIDENCE_AND_TRACEABILITY_MATRIX.md`
- `SOURCE_AVAILABILITY_AND_LIMITATIONS.md`
- `FINAL_CONSISTENCY_AUDIT.md`
- `BASELINE_AND_FINAL_STATE_VERIFICATION.md`

### R6-A0.15 and R6-A0.14

R6-A0.15 available at `/tmp/fayd-al-ruh-r6-a0.15/`. R6-A0.14 available at `/tmp/fayd-al-ruh-r6-a0.14/`.

### R6-A0.13

Absent. No file recreated; only previously supplied text referenced.

## 3. Repository evidence

Directly inspected:

- `core/trusted_identity.py`
- `core/trusted_identity_bootstrap.py`
- `core/memory_api.py`
- `core/learning_isolation.py`
- `tests/test_r6_a0_7_trusted_identity.py`
- gate modules using `trusted_test_issuer`
- `docs/architecture/PHASE_5A_R5_01_TRUSTED_AUTHORITY.md`
- `docs/architecture/PHASE_5A_R5_SECURITY_CLOSURE.md`
- `docs/architecture/README.md`

## 4. Corrections made

1. Nine `DA` items replace the ambiguous nine-item Category A list.
2. `DA-01`/`DA-02` explicitly derive from Q-01; the nine-item count is explained against the seven design-eligible Q decisions.
3. `DC-01`–`DC-07` replace prior `B-01`–`B-07` conditional labels, avoiding collision with technical blockers.
4. `DO-01`–`DO-09` replace prior `C-01`–`C-10` and separate owner decisions from blockers.
5. Response template uses `DA`/`DC`/`DO`, blank responses, and separate blocker acknowledgment.
6. Traceability maps every namespace.
7. R6-A0.7 remains NOT ACCEPTED; no merge is treated as acceptance.
8. Historical reports are preserved; no historical rewrite.

## 4A. R6-A0.18 — DA-01 owner approval

**Source of change:** explicit owner decision, 2026-12-18.

- **Decision:** DA-01 — Identity Model Separation.
- **Owner decision:** **APPROVED — L1 DESIGN ONLY.**
- **Approved scope:** architectural separation of OS User Identity, Application Principal, UI Transport/Service Actor, Memory Owner, `fayd-admin`, Natasha Companion Service Identity, and Broker Service Identity.
- **App-profile-to-memory-owner mapping:** remains `OPEN — REQUIRES A DOCUMENTED, VERIFIED CONTRACT AND INDEPENDENT REVIEW`.
- **Not authorized:** implementation; identity-separation tests; security acceptance; production release; administrative authentication implementation; Broker or Natasha Companion implementation; Windows service-account configuration; VSA approval; N-01 fallback implementation; blocker closure.
- **Distinction:** owner approval is not implementation evidence and not independent security acceptance.
- **At the time of the DA-01 record:** DA-02–DA-09 were unchanged; DA-02 is now recorded in 4B and DA-03 in 4C. DC-01–DC-07, DO-01–DO-09, B-01–B-20, and R6-A0.7 remain unchanged.

Documents updated for this record: owner approval package, owner response template, traceability matrix, identifier policy, Q status register, authorization boundaries, and this provenance document. `docs/architecture/README.md` was updated to note DA-01 approval.

## 4B. R6-A0.19 — DA-02 owner approval

**Source of change:** explicit owner decision, 2026-12-18.

- **Decision:** DA-02 — Q-01 Actor/Owner Separation Principle.
- **Owner decision:** **APPROVED — L1 DESIGN ONLY.**
- **Approved principles:** `ui` is a transport/service actor, not a memory owner; the Gateway must not trust a client-supplied `owner`; memory ownership must be resolved through a trusted server-side application-profile-to-memory-owner mapping contract.
- **Mapping status:** `OPEN — REQUIRES A DOCUMENTED, VERIFIED CONTRACT AND INDEPENDENT REVIEW`.
- **Not authorized:** implementation; mapping approval; Gateway-enforcement claim; cache/index/database/storage/backup/restore isolation claim; Natasha-private access; Natasha ownership/sharing change; Broker or Companion implementation; security acceptance; blocker closure; production release; new runtime privilege.
- **Distinction:** owner approval is not implementation evidence and not independent security acceptance.
- **DA-01:** remains **APPROVED — L1 DESIGN ONLY**; DA-02 does not supersede it.
- **At the time of the DA-02 record:** DA-03–DA-09 were unchanged; DA-03 is now separately recorded in 4C. DC-01–DC-07, DO-01–DO-09, B-01–B-20, and R6-A0.7 remain unchanged.

Documents updated for this record: owner approval package, owner response template, traceability matrix, identifier policy, Q status register, authorization boundaries, and this provenance document. `docs/architecture/README.md` was updated to note DA-02 approval.

## 4C. R6-A0.21 — DA-03 owner approval

**Source of change:** explicit owner decision, 2026-12-18.

- **Decision:** DA-03 — Q-04 initial restricted regular UI allowlist.
- **Owner decision:** **APPROVED — L1 DESIGN ONLY.**
- **Owner approval wording (verbatim):** «أوافق على DA-03 بصيغته الحالية، وأسمح بدمجه وثائقيًا في المشروع.»
- **Approved scope:** the initial restricted regular UI allowlist recorded in the owner approval package and authorization boundaries.
- **Deferred and not approved:** `memory.search_own`, `memory.read_own`.
- **Natasha Relay:** remains the separate five-operation boundary; not merged into the regular UI allowlist.
- **Mapping status:** `OPEN — REQUIRES A DOCUMENTED, VERIFIED CONTRACT AND INDEPENDENT REVIEW`.
- **Not authorized:** implementation; runtime change; Gateway-enforcement claim; security acceptance; blocker closure; production release; memory search/read; Natasha-private access; permission expansion; closure or reduction of any R6-A0.7 finding.
- **Distinction:** owner approval is not implementation evidence and not independent security acceptance.
- **DA-01/DA-02:** remain **APPROVED — L1 DESIGN ONLY**; DA-03 does not supersede either and does not resolve the mapping.
- **At the time of the DA-03 record:** DA-04–DA-09 were unchanged; DA-04 is now separately recorded in 4D. DC-01–DC-07, DO-01–DO-09, B-01–B-20, and R6-A0.7 remain unchanged.

Documents updated for this record: owner approval package, owner response template, traceability matrix, identifier policy, Q status register, authorization boundaries, and this provenance document. `docs/architecture/README.md` was updated to note DA-03 approval.

## 4D. R6-A0.22 — DA-04 owner approval

**Source of change:** explicit owner decision; the owner message does not state an approval date.

- **Decision:** DA-04 — Q-05 Tauri-mediated streaming architecture.
- **Owner decision:** **APPROVED — L1 DESIGN ONLY.**
- **Owner approval wording (verbatim):** «أوافق على DA-04 وفق التصميم المعماري المقترح، مع اعتماد Tauri كقناة Streaming الوحيدة بين React وPython Gateway. أعتمد منع وصول React إلى Gateway Token أو أي صلاحيات مميزة، وربط كل Stream بطلب وجلسة وهوية مصادق عليها، وفرض التفويض على الجانب الموثوق، مع عزل الجلسات والتحقق من صلاحية إعادة الاتصال والإلغاء. كما أعتمد الفصل التام بين Streaming العادي والعمليات الإدارية وعمليات Broker. هذه موافقة تصميمية من المستوى L1 فقط، ولا تمنح إذنًا بالتنفيذ أو تعديل ملفات المشروع أو اعتماد آلية المصادقة أو إغلاق أي عائق أمني. تظل تفاصيل المصادقة، وعزل الجلسات، وإعادة الاتصال، والتعامل مع الأخطاء، والاختبارات الأمنية واختبارات Windows مفتوحة للمراجعة والاعتماد المستقل.»
- **Approved architecture:** Tauri is the exclusive Streaming transport between React and the Python Gateway; React receives no Gateway Token or privileged credentials; each Stream is associated with an authenticated identity, a specific request, and a specific session; authorization is trusted-side; session isolation prevents cross-user/cross-session delivery; cancellation is bound to the original authorized request; reconnection requires fresh authorization; ordinary UI Streaming is separated from administrative and Broker operations.
- **Approved flow:** React UI -> restricted Tauri IPC commands/events -> Tauri Rust Shell -> authenticated controlled sidecar communication -> Python Gateway/Sidecar.
- **Open/UNVERIFIED:** Tauri IPC authentication; trusted caller identity; correlation; cross-user/cross-session isolation; cancellation authorization; reconnection/subscription lifecycle; sidecar restart; buffering/backpressure/message-size limits; safe errors/resource cleanup; Windows implementation/verification; independent security review/acceptance.
- **No numeric decisions:** no authentication protocol, token lifetime, buffer size, timeout, or numeric performance budget is selected.
- **Not authorized:** implementation; project-file modification; authentication-mechanism approval; blocker closure; security acceptance; production acceptance; Windows verification claim.
- **Distinction:** owner approval is not implementation evidence and not independent security acceptance.
- **DA-01/DA-02/DA-03:** remain **APPROVED — L1 DESIGN ONLY**; DA-04 does not supersede them, does not resolve the mapping, and does not expand the DA-03 allowlist.
- **B-13:** remains **UNREVIEWED**; DA-04 does not close or reduce B-13 or any R6-A0.7 finding.
- **Other decisions:** DA-06, DA-08–DA-09, DC-01–DC-07, DO-01–DO-09, and B-01–B-20 remain unchanged; DA-05 is recorded in 4E; DA-10 is recorded in 4F; DA-07 is recorded in 4G.

Documents updated for this record: owner approval package, owner response template, traceability matrix, identifier policy, Q status register, authorization boundaries, and this provenance document. `docs/architecture/README.md` was updated to note DA-04 approval.

## 4E. R6-A0.23 — DA-05 owner approval

**Source of change:** explicit owner approval of the DA-05 proposal and authorization of documentation integration; the owner message does not state an approval date.

- **Decision:** DA-05 — Q-06 separate administrative IPC and identity boundary.
- **Owner decision:** **APPROVED — L1 DESIGN ONLY.**
- **Approval basis:** explicit owner approval and documentation-integration authorization; no separate verbatim quotation was supplied.
- **Identity separation:** seven independent identities; no automatic inheritance; `fayd-admin` remains a protected administrative identity and is not interchangeable with OS user, Application Principal, `ui`, Memory Owner, Natasha Companion identity, or Broker identity.
- **Separate administrative IPC:** logically and security-wise separate from the ordinary UI Gateway; distinct administrative identity/authentication boundary; ordinary UI credentials/tokens/capabilities do not authorize administrative operations; ordinary `ui` cannot access it; `/v1/admin` on the ordinary listener is not sufficient separation; no generic Broker/OS proxy.
- **Command restrictions:** fixed explicitly approved allowlist; per-command authorization; least privilege/deny-by-default; high-risk confirmation/reauthentication subject to separately verified design; protected audit events; sanitized outputs/errors; prohibit `admin.invoke`, generic Broker/arbitrary IPC forwarding, arbitrary OS command execution, and unrestricted filesystem/database/service-management access.
- **No finalized command list:** DA-05 does not approve an administrative command list.
- **Open/UNVERIFIED:** exact administrative authentication; OS-backed authentication/Windows; reauthentication/expiry; session lifecycle; credential/token handling; recovery/revocation; process/IPC separation; OS identity enforcement; administrative access restrictions; handle/credential-reuse resistance; per-command authorization; audit integrity; reauthentication behavior; failure/recovery; finalized command allowlist.
- **No numeric decisions:** no authentication method, token lifetime, timeout, or numeric security parameter is approved.
- **Windows:** not implemented or verified on Windows; Linux-only checks are not proof.
- **No source-code implementation:** DA-05 does not authorize source-code, React/Tauri, Broker/Companion, Windows service, authentication implementation, runtime enablement, security acceptance, production acceptance, blocker closure, or data/schema/database/runtime change.
- **B-11:** remains **OPEN**; B-13 **UNREVIEWED**; B-15 **UNVERIFIED**; R6-A0.7 remains **NOT ACCEPTED**.
- **DA-01/DA-02/DA-03/DA-04:** remain **APPROVED — L1 DESIGN ONLY**; mapping remains OPEN; DA-03 allowlist unchanged; `memory.search_own`/`memory.read_own` deferred; Natasha Relay five operations unchanged; DA-04 streaming authentication/implementation details OPEN.
- **Other decisions:** DA-06, DA-08–DA-09, DC-01–DC-07, DO-01–DO-09, and B-01–B-20 remain unchanged; DA-07 is recorded in 4G.

Documents updated for this record: owner approval package, owner response template, traceability matrix, identifier policy, Q status register, authorization boundaries, README, and this provenance document.

## 4F. R6-A0.25 — DA-10 owner approval

**Source of change:** explicit owner approval of the Group Owner approval principle and explicit approval of Option B, allocating the new identifier DA-10. The owner message does not specify an approval date.

- **Decision:** DA-10 — Group Owner Approval Authority & Approval/Execution Separation.
- **Owner decision:** **APPROVED — L1 DESIGN ONLY.**
- **Approval provenance:** Group Owner approval principle approved; Option B approved for the new identifier DA-10; approval date not specified; no approval date invented.
- **Approved authority:** Group Owner final approval authority for strategic decisions, budgets, expenses, and appointments formally referred to the Group Owner, within applicable group policies and the formally defined approval workflow. It does not extend to every operational, technical, security, or system-administration action.
- **Approval/execution separation:** Owner Approval is distinct from Authorized Execution; Group Owner approval does not execute; execution remains with authorized responsible personnel or service; the executor independently satisfies authorization and validation; an approval record is not an execution credential; no unrestricted filesystem, database, Broker, OS, service-management, or security-administration privileges.
- **Mandatory controls:** least privilege; deny-by-default; required authentication/reauthentication; applicable independent approvals; separation of duties; protected audit records; audit integrity; evidence preservation; DA-05 administrative IPC separation. No owner approval may suppress, erase, or rewrite the audit trail.
- **Open/PROPOSED:** complete administrative RBAC/permission matrix; detailed command-level administrative allowlists; financial approval thresholds/spending limits; appointment categories/routing; two-person or multi-person approval requirements; conflict-of-interest procedures; emergency/exception procedures; temporary delegation/revocation; administrative privilege/session duration; audit retention/evidence requirements; risk-based reauthentication rules; Windows-specific enforcement/verification; final role permissions for System Administrator, Security Administrator, Operations Administrator, Department Manager, and Finance Approver.
- **Proposed only:** categories A–E and role names remain design proposals; no finalized authorization model or final role permissions are approved.
- **No invented parameters:** no financial thresholds, spending limits, appointment categories, delegation rules, numeric security parameters, or technical mechanisms are approved.
- **DA-06 relationship:** DA-06 remains the existing Q-07 own/shareable/Natasha-private decision. DA-10 does not alter Q-07, DC-06, B-06, or B-14.
- **DA-01/DA-02/DA-03/DA-04/DA-05:** remain approved; mapping remains OPEN; DA-03 allowlist unchanged; memory search/read deferred; Natasha Relay five operations unchanged; DA-04 streaming authentication/implementation details OPEN; DA-05 administrative IPC and authentication boundaries mandatory, with authentication and Windows verification OPEN.
- **DA-08 at the time of 4F:** under review; plan prepared; execution not started; evidence missing; acceptance not assessed. **DA-09:** remains awaiting owner decision. DA-07 is separately approved and recorded in 4G; P-15 is separately approved and recorded in 4H. DA-08 was subsequently approved in 4K.
- **No source-code implementation:** DA-10 does not authorize source-code, React/Tauri, Broker/Companion, Windows service, authentication implementation, runtime enablement, security acceptance, production acceptance, blocker closure, or data/schema/database/runtime change.
- **Blocker relationship:** B-01 NOT ACCEPTED; B-06/B-14 UNVERIFIED; B-08 POLICY; B-11 OPEN; B-13 UNREVIEWED; B-15 UNVERIFIED; R6-A0.7 NOT ACCEPTED.
- **Other decisions:** DA-06 and DA-09 remain unchanged; DC-01–DC-07, DO-01–DO-09, and B-01–B-20 remain unchanged; DA-07 is recorded in 4G; DA-08 was subsequently approved in 4K; P-15 is recorded in 4H.

Documents updated for this record: owner approval package, owner response template, traceability matrix, identifier policy, Q status register, authorization boundaries, README, blocker cross-reference, and this provenance document.

## 4G. R6-A0.28 — DA-07 owner approval under Option B

**Source of change:** explicit owner approval of DA-07 — Q-09 Home-first navigation under Option B, with B-1 through B-9 consolidated as nine requirements. Approval date not specified; no approval date invented.

- **Decision:** DA-07 — Q-09 Home-first navigation.
- **Owner decision:** **APPROVED — L1 DESIGN ONLY.**
- **Approved option:** **Option B — Approve with specified design amendments.**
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
- **Dependencies:** DA-01, DA-02, DA-03, and DA-05 remain mandatory; DA-08/DC-07 remain separate; P-15 is a separate approved platform governance decision; R6-A0.7 remains NOT ACCEPTED.
- **Other decisions:** DA-06 and DA-09 remain unchanged; DC-01–DC-07, DO-01–DO-09, and B-01–B-20 remain unchanged; DA-08 was subsequently approved in 4K; P-15 is recorded in 4H.

Documents updated for this record: owner approval package, owner response template, traceability matrix, identifier policy, Q status register, authorization boundaries, README, blocker cross-reference, and this provenance document.

## 4H. R6-A0.32 — P-15 approval and DA-08 reconciliation

**Source of change:** explicit owner approval of P-15 — Platform Accessibility and Localization Governance, and a documentation-only reconciliation of DA-08 against AM-1 through AM-9. Approval date not specified; no approval date invented.

- **Decision:** P-15 — Platform Accessibility and Localization Governance.
- **Owner decision:** **APPROVED — L1 DESIGN / POLICY ONLY.**
- **P-13 relationship:** P-13 remains a historical cross-reference only; original text and provenance were not recovered. P-15 is a new decision, not recovered P-13.
- **Identifier validation:** P-15 was unused in the current working tree and the 17 locally available commits. The shallow clone prevents a claim of global identifier uniqueness; P-15 is recorded with that disclosed registration limitation.
- **Scope:** React + Tauri, Tkinter, and any future browser-based UI formally added to project scope; separate platform acceptance profiles and evidence.
- **DA-08 at the time of 4H:** reconciled against AM-1 through AM-9; not approved. Decision `UNDER REVIEW`; Plan `PLAN PREPARED`; Execution `NOT STARTED`; Evidence `MISSING`; Acceptance `NOT ASSESSED`; B-18 `OPEN`. DA-08 was subsequently approved in 4K.
- **DC-07:** `EXECUTION NOT STARTED`; evidence `MISSING`; acceptance `NOT ASSESSED`.
- **No implementation:** P-15 and DA-08 reconciliation do not authorize source code, tests, accessibility acceptance, WCAG conformance, Windows verification, or B-18 closure.
- **Documents updated:** owner approval package, owner response template, traceability matrix, identifier policy, Q status register, authorization boundaries, README, blocker cross-reference, and this provenance document. New: `R6_A0_32_P15_ACCESSIBILITY_GOVERNANCE.md` and `R6_A0_32_DA08_RECONCILIATION.md`.

## 4I. R6-A0.33 — DA-08 consistency correction and final readiness

**Source of change:** documentation-only correction of six consistency issues found in independent review of R6-A0.32. Approval date not specified; no approval date invented.

- **C-01:** AM-9 now records P-15 decisions as `OWNER DECISION RECORDED` and does not request reconfirmation.
- **C-02:** P-15 §8A added for keyboard and focus management; DA-08 AM-4 now points to §8A.
- **C-03:** criterion inventory recorded as `POLICY REQUIREMENT APPROVED — CRITERION INVENTORY NOT PREPARED`.
- **C-04:** P-15 §8B added as the accessibility coverage framework; DA-08 AM-6 points to it.
- **C-05:** `CONDITIONALLY ACCEPTED` guardrail added to P-15 §7A and the identifier policy.
- **C-06:** P-13 `APPROVED` qualified as historical cross-reference only; `ORIGINAL P-13 DECISION NOT RECOVERED` preserved.
- **Statuses at the time of 4I:** DA-08 `UNDER REVIEW`; plan `PLAN PREPARED`; execution `NOT STARTED`; evidence `MISSING`; acceptance `NOT ASSESSED`; DC-07 `EXECUTION NOT STARTED`; B-18 `OPEN`; R6-A0.7 `NOT ACCEPTED`. DA-08 was subsequently approved in 4K.
- **No implementation:** this correction does not approve DA-08, execute DC-07, accept accessibility, claim WCAG conformance, or close B-18.
- **Report:** `R6_A0_33_DA08_FINAL_READINESS_REPORT.md`.

## 4J. R6-A0.34 — DA-08 final consistency alignment

**Source of change:** documentation-only alignment recommended after R6-A0.33. No approval date invented.

- **Keyboard trap vs modal containment:** P-15 §8A now distinguishes an unintended keyboard trap from intentional modal focus containment.
- **Escape / skip navigation / route focus:** P-15 §8A now explicitly covers Escape behavior, skip navigation, and route/screen-change focus; DA-08 AM-4 points to those requirements.
- **Delegated vs deferred:** DA-08 AM-9 records that delegated P-15 governance decisions are approved, while AT combinations, the native Arabic reviewer, and the evidence retention period are deferred operational choices.
- **P-13:** the traceability row remains historical only; the qualification note states `APPROVED` is not a current decision status.
- **Statuses at the time of 4J:** P-15 approved; DA-08 `UNDER REVIEW`; DC-07 `EXECUTION NOT STARTED`; B-18 `OPEN`; R6-A0.7 `NOT ACCEPTED`. DA-08 was subsequently approved in 4K.
- **No Git operation:** no commit, merge, push, pull, reset, rebase, checkout, or branch operation was performed.
- **Report:** `R6_A0_34_DA08_FINAL_CONSISTENCY_ALIGNMENT.md`.

## 4K. R6-A0.35 — DA-08 approval integration

**Source of change:** explicit owner approval of DA-08 — Q-12 WCAG 2.2 AA and RTL/LTR acceptance plan. Approval date not specified; no approval date invented.

- **Decision ID:** DA-08.
- **Decision:** **APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY.**
- **Scope:** accessibility governance plan and design-level policy only.
- **Implementation authorization:** `NOT GRANTED`.
- **DC-07 execution authorization:** `NOT GRANTED`.
- **Platform conformance or acceptance:** `NOT ESTABLISHED`.
- **Owner-approved constraints:**
  1. DA-08 approval does not authorize starting DC-07.
  2. DA-08 approval does not establish accessibility conformance or actual acceptance of any platform.
  3. DC-07 remains `EXECUTION NOT STARTED`.
  4. B-18 remains `OPEN`.
  5. AT test combinations, qualified Arabic/RTL reviewers, and evidence-retention duration must be determined before the relevant execution stages specified in the governing documents.
  6. No failed mandatory criterion may be accepted. Missing evidence must never be treated as a successful result.
  7. P-13 must not be reinterpreted as a recovered decision. P-15 remains an independent decision.
- **P-13:** remains a historical cross-reference only; original not recovered.
- **P-15:** remains independent and **APPROVED — L1 DESIGN / POLICY ONLY**.
- **Deferred operational choices:** concrete AT tool/test combinations, the qualified independent Arabic/RTL reviewer, and evidence-retention duration remain deferred; they are not unapproved P-15 policy decisions.
- **Fail-closed rules retained:** failed mandatory criterion blocks acceptance; missing evidence is not a pass; unexecuted tests cannot be represented as successful; owner risk acceptance does not establish WCAG conformance; no implicit exception or conditional acceptance may bypass mandatory requirements.
- **Documents updated:** DA-08 reconciliation, P-15 governance, traceability matrix, Q status register, owner approval package, owner decision response template, authorization boundaries, decision identifier policy, blocker reference, README, historical-snapshot notes on R6-A0.33/R6-A0.34, and this provenance document.
- **Report:** `R6_A0_35_DA08_APPROVAL_INTEGRATION.md`.
- **No Git operation:** no commit, merge, push, pull, reset, rebase, checkout, or branch operation was performed.

## 4L. R6-A0.36 — accessibility execution readiness planning

**Source of change:** documentation-only planning for DA-08 execution readiness. No approval date invented.

- **Artifact:** `R6_A0_36_ACCESSIBILITY_EXECUTION_READINESS_PLAN.md`.
- **Scope:** separate AT readiness matrices for React + TypeScript + Tauri 2, Tkinter, and future browser UI; AT selection framework; independent Arabic/RTL reviewer qualification; evidence retention and protection; RACI; DC-07 entry checklist; fail-closed rules; open decisions.
- **Status:** `READINESS PLAN PREPARED — EXECUTION NOT AUTHORIZED`; overall readiness `NOT READY FOR DC-07 EXECUTION`.
- **Verified baseline:** branch `main`; HEAD `0ed02383f1676906327fa7bd6979b89a3a0ed20b`; working tree clean at start.
- **Verified repository facts:** Python/Tkinter UI exists; no React/Tauri implementation found in this checkout; no AT/accessibility-tree evidence; B-18 `OPEN`; DC-07 `EXECUTION NOT STARTED`.
- **Unresolved:** exact OS/webview/Tk/browser/AT versions; AT combinations; Arabic/RTL reviewer; acceptance authority; evidence-retention period; residual-risk policy; regression thresholds; evidence storage; test environment and data rules; defect severity details.
- **Retention:** `RETENTION PERIOD — PROPOSED, OWNER APPROVAL REQUIRED BEFORE EVIDENCE COLLECTION`; no duration invented.
- **No change to approved scope:** DA-08 remains `APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY`; P-15 remains `APPROVED — L1 DESIGN / POLICY ONLY`; P-13 remains historical; B-18 remains `OPEN`.
- **No execution:** no tests, AT checks, implementation, tool installs, VM/ISO creation, or accessibility acceptance.
- **No Git operation:** no commit, merge, push, pull, reset, rebase, checkout, or branch operation was performed.

## 4M. R6-A0.37 — DC-07 gap closure and decision planning

**Source of change:** documentation-only review and planning for the R6-A0.36 readiness gaps. No approval date invented.

- **Artifact:** `R6_A0_37_GAP_CLOSURE_AND_DECISION_PLAN.md`.
- **Scope:** closure register for the 13 `NOT MET` items, the 1 `PARTIAL` item, and the 1 `REVIEWED — OPEN` decision; requirement traceability; functional owners and approval authorities; pre-DC-07 versus pre-platform-acceptance gates; AT source register; Arabic/RTL and independent reviewer criteria; evidence-retention proposal; React/Tauri presence review.
- **React/Tauri finding:** `REACT/TAURI PRESENCE — NOT PROVEN`. No React, TypeScript, Tauri, or Rust application files were found in the current tree or any available local/remote ref. The shallow clone is a disclosed limitation; current presence is not proven.
- **Retention proposal:** 3 years for operational evidence and 5 years for final acceptance/exception/independence records, after the stated events; `PROPOSED — OWNER APPROVAL REQUIRED BEFORE EVIDENCE COLLECTION`. This is an operational proposal, not a legal conclusion.
- **Reviewer selection:** practical scoring rubrics proposed; no individual nominated or identified.
- **Status:** `GAP-CLOSURE PLAN PREPARED — DC-07 NOT READY — EXECUTION NOT AUTHORIZED`.
- **No change to approved scope:** DA-08 remains `APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY`; P-15 remains `APPROVED — L1 DESIGN / POLICY ONLY`; P-13 remains historical; B-18 remains `OPEN`.
- **No execution:** no tests, AT checks, implementation, tool installs, VM/ISO creation, or accessibility acceptance.
- **No Git operation:** no commit, merge, push, pull, reset, rebase, checkout, or branch operation was performed.

## 4N. R6-A0.38 — owner decisions and readiness governance

**Source of change:** documentation-only owner decision and readiness governance package. No approval date invented.

- **Artifact:** `R6_A0_38_OWNER_DECISIONS_AND_READINESS_GOVERNANCE.md`.
- **Scope:** six independent owner decisions (OD-38-01 through OD-38-06), current readiness state, evidence requirements, responsibility boundaries, DC-07 entry gate, platform-specific preparation, outstanding questions, and a blank owner response template.
- **Decision status:** all six decisions are `PENDING OWNER DECISION`; no option is recorded as approved and no approval field is pre-filled.
- **Retention:** the R6-A0.37 periods remain `PROPOSED — NOT APPROVED`; no legal compliance claim is made.
- **Reviewer rubrics:** remain proposals; no individual is nominated or identified.
- **Acceptance authority:** no person is named or implied to be appointed.
- **G-15:** treated as a mandatory pre-DC-07 appointment condition in this package, consistent with the DC-07 entry gate; this is a governance clarification, not a gap closure.
- **React/Tauri:** `PRESENCE — NOT PROVEN`; the profile remains planning-only.
- **Status:** `OWNER DECISION PACKAGE PREPARED — OWNER APPROVAL PENDING — DC-07 NOT READY — EXECUTION NOT AUTHORIZED`.
- **No change to approved scope:** DA-08 remains `APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY`; P-15 remains `APPROVED — L1 DESIGN / POLICY ONLY`; P-13 remains historical; B-18 remains `OPEN`.
- **No execution:** no tests, AT checks, implementation, tool installs, VM/ISO creation, or accessibility acceptance.
- **No Git operation:** no commit, merge, push, pull, reset, rebase, checkout, or branch operation was performed.

## 5. Repository integration

Destination: `docs/architecture/` (existing architecture/governance convention).

New files:

- `R6_A0_17_OWNER_APPROVAL_PACKAGE.md`
- `R6_A0_17_OWNER_DECISION_RESPONSE_TEMPLATE.md`
- `R6_A0_17_DECISION_IDENTIFIER_POLICY.md`
- `R6_A0_17_DECISION_TRACEABILITY_MATRIX.md`
- `R6_A0_17_Q01_Q15_STATUS_REGISTER.md`
- `R6_A0_17_B01_B20_BLOCKER_REFERENCE.md`
- `R6_A0_17_AUTHORIZATION_BOUNDARIES.md`
- `R6_A0_17_CHANGE_AND_SOURCE_PROVENANCE.md`

Modified existing file:

- `docs/architecture/README.md` — add R6-A0.17 governance-package links. Historical content preserved.

### 5A. R6-A0.32 integration files

New files:

- `R6_A0_32_P15_ACCESSIBILITY_GOVERNANCE.md`
- `R6_A0_32_DA08_RECONCILIATION.md`

Modified existing files:

- `R6_A0_17_OWNER_APPROVAL_PACKAGE.md`
- `R6_A0_17_OWNER_DECISION_RESPONSE_TEMPLATE.md`
- `R6_A0_17_DECISION_TRACEABILITY_MATRIX.md`
- `R6_A0_17_DECISION_IDENTIFIER_POLICY.md`
- `R6_A0_17_Q01_Q15_STATUS_REGISTER.md`
- `R6_A0_17_AUTHORIZATION_BOUNDARIES.md`
- `R6_A0_17_B01_B20_BLOCKER_REFERENCE.md`
- `docs/architecture/README.md`
- this provenance document.

Historical reports are preserved. `R6_A0_33_DA08_FINAL_READINESS_REPORT.md` and `R6_A0_34_DA08_FINAL_CONSISTENCY_ALIGNMENT.md` carry a historical-snapshot note added in R6-A0.35; their original findings and status-at-the-time statements are not rewritten.

## 6. Status

**DOCUMENTATION-ONLY; DA-01, DA-02, DA-03, DA-04, DA-05, DA-07, AND DA-10 APPROVED — L1 DESIGN ONLY; P-15 APPROVED — L1 DESIGN / POLICY ONLY; DA-08 APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY; R6-A0.36 READINESS PLAN PREPARED; R6-A0.37 GAP-CLOSURE PLAN PREPARED; R6-A0.38 OWNER DECISION PACKAGE PREPARED — OWNER APPROVAL PENDING; DC-07 NOT READY; REACT/TAURI PRESENCE NOT PROVEN; DC-07 NOT STARTED; B-18 OPEN; NO IMPLEMENTATION; NO ACCESSIBILITY EXECUTION.**
