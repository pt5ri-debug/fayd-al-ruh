# Fayd Al-Ruh — Architecture Documentation Index (Phase 0)

**Version:** 2.3.0 · **Commit:** `9c0b8f5` · **Phase 0 completed:** 2026-11-02

This folder is the **Phase 0 engineering audit** of the Fayd Al-Ruh repository,
produced before any implementation work on the target Cognitive Intelligence
System. Every figure in these documents was **measured** on the checkout (source
inspection *and* execution), never copied from the README.

**Phase 0 made no change to source code, model weights, or personality learning
datasets.** The only additions are these documents.

---

## Start here

- **`PHASE_0_ENGINEERING_REPORT.md`** — the final engineering report: project
  status, capabilities, architecture, missing capabilities, weaknesses,
  hardware/offline/security assessments, the test baseline, the prioritized
  roadmap, and the exact first task for Phase 1.

## The nine required deliverables

| # | Document | Contents |
| ---: | --- | --- |
| 1 | `CURRENT_ARCHITECTURE.md` | What exists today, subsystem by subsystem, with measured figures |
| 2 | `TARGET_ARCHITECTURE.md` | The target design, mapped onto existing modules (extend, never replace) |
| 3 | `COMPONENT_INVENTORY.md` | Every module and its key API; the duplication analysis |
| 4 | `DEPENDENCY_MAP.md` | Every third-party and system dependency, classified |
| 5 | `TECHNICAL_GAPS.md` | 18 gaps (G-1…G-18) with evidence, priority, and fix |
| 6 | `IMPLEMENTATION_ROADMAP.md` | Nine phases with effort, risks, tests, acceptance criteria |
| 7 | `TEST_BASELINE.md` | The reproducible baseline and coverage analysis |
| 8 | `RESOURCE_ASSESSMENT.md` | Measured environment and target-machine guidance |
| 9 | `SECURITY_ASSESSMENT.md` | The security posture and eight findings |

---

## Baseline (all four gates green)

```
python -m ruff check .     All checks passed!
python -m mypy             Success: no issues found in 872 source files
python -m pytest -q        5824 passed, 15 skipped in 1812.23s   (under xvfb-run)
python -m evaluation       overall 0.987721, 55 metrics
```

## The headline findings

- The project is ≈ **80%** of the target already; **do not rebuild**.
- **Strongest:** the grounded answer path (retrieval + a fail-closed
  groundedness gate + a visible reasoning trace), the reasoning layer, Arabic
  support, and governance (deny-by-default permissions, human approval, audit,
  structural learning isolation).
- **Four P0 gaps:** no LoRA/PEFT controlled weight training; no event bus; memory
  not fully durable; offline operation not enforced/tested — plus the automated
  (human-gated) self-improvement loop.
- **The generative path is the weak link:** the in-project LLM (842,624 params,
  byte tokenizer) produces incoherent English (measured).
- **Hardware:** the target machine's GPUs (Radeon R7 M360, Intel HD 520) cannot
  be used; plan for CPU inference, one large model at a time on 16 GB.

## Delivered phases (post-Phase 0)

Each delivered phase has its own implementation report beside these documents:

- `PHASE_1_IMPLEMENTATION_REPORT.md` — cognitive core enhancement (events,
  resource governor, validation service, uncertainty).
- `PHASE_2_IMPLEMENTATION_REPORT.md` — long-term memory architecture.
- `PHASE_3_IMPLEMENTATION_REPORT.md` — cognitive and experience-based learning.
- `PHASE_6_IMPLEMENTATION_REPORT.md` — **controlled model-weight training**
  (`ml/training/`, `cli/train.py`; metric `training_accuracy` = 1.0000).
- [`PHASE_5A_STORAGE_REGISTRY.md`](PHASE_5A_STORAGE_REGISTRY.md) — **Phase 5A:
  Storage Registry & Path Security** (`core/storage_registry.py`; canonical
  owner paths, fail-closed path validation, legacy adapters; no data move).
- [`PHASE_5A_R1_OWNER_ISOLATION.md`](PHASE_5A_R1_OWNER_ISOLATION.md) — **Phase
  5A-R1: Owner Isolation Remediation** (read-only memory/learning facades,
  owner-validated learning backups, owner-only pruning; R1 only, not Phase 5A
  acceptance).

## Decision registers

- `PHASE_3M_OWNER_DECISIONS.md` — the **approved owner decisions (D01–D10)**
  for **Phase 3-M — Unified Memory**, their verification against the current
  source, the updated dependency map, the confirmed phase order, and the
  Phase 1 readiness assessment. Phase 3-M is named distinctly from the existing
  `PHASE_3_IMPLEMENTATION_REPORT.md` (cognitive and experience-based learning).
- [`PHASE_3M_16D_GRAPH_OWNERSHIP_DECISIONS.md`](PHASE_3M_16D_GRAPH_OWNERSHIP_DECISIONS.md)
  — **Phase 3-M.16D KnowledgeGraph ownership architecture decisions**: historical
  verified graph/ontology/carry ownership gaps, D-01–D-09 alternatives and
  recommended defaults, legacy quarantine/provenance rules, the profile-to-owner
  hard gate, dependency graph, staged roadmap, acceptance criteria, and traceability.
  **Historical analysis only; the subsequent M.16E approval is recorded separately.**
- [`PHASE_3M_16D_OWNER_DECISION_SUMMARY.md`](PHASE_3M_16D_OWNER_DECISION_SUMMARY.md)
  — the reconciled owner summary and dependency matrix for D-01–D-09, including
  the historical response form and the non-negotiable conditions.
- [`PHASE_3M_16E_GRAPH_OWNERSHIP_APPROVALS.md`](PHASE_3M_16E_GRAPH_OWNERSHIP_APPROVALS.md)
  — **Phase 3-M.16E canonical owner approval record**: D-01–D-09 **APPROVED — L1**,
  DA-06 **APPROVED — L1 POLICY ONLY**, DA-09 **APPROVED — L1 SCOPE ONLY**, D-07
  **HARD PREREQUISITE; MAPPING OPEN**, binding constraints, dependency matrix,
  staged roadmap, and explicit non-claims. **Documentation only; no implementation
  is authorized.**
- [`PHASE_3M_16F_D07_IDENTITY_MAPPING_CONTRACT.md`](PHASE_3M_16F_D07_IDENTITY_MAPPING_CONTRACT.md)
  — **Phase 3-M.16F D-07 revised trusted identity contract (D-07.04 Revision 3)**:
  selected profile identity/lifecycle, strict 1:1 mapping, authority and immutable
  approval evidence, versioned SQLite persistence, session/revocation consistency,
  named path boundary, audit failure semantics, DA-01 reconciliation, selected
  status vocabulary, T-01–T-40 test plan, W-01–W-10 Windows evidence plan,
  migration outline, and independent-review handoff. **Verdict:
  `D-07: DESIGN PROPOSED — ACCEPTANCE PENDING`; architecture selected, not
  implemented.**
- [`PHASE_3M_16F_D07_DECISION_RECORD.md`](PHASE_3M_16F_D07_DECISION_RECORD.md)
  — **Phase 3-M.16F D-07.04 authoritative decision record**: U-01–U-15 selected
  options, owner-delegation → assistant-selection provenance, statuses,
  dependencies, required evidence, implementation-authorization state, conditional
  DA requirements, and independent-review handoff. **IMPLEMENTATION NOT AUTHORIZED.**
- [`PHASE_3M_16F_D07_INDEPENDENT_REVIEW_HANDOFF.md`](PHASE_3M_16F_D07_INDEPENDENT_REVIEW_HANDOFF.md)
  — **Phase 3-M.16F D-07.05 independent-review handoff**: independence
  determination, executive review brief, U-01–U-15 decision matrix, contract
  checklist, T-01–T-40 and W-01–W-10 review, findings template, and acceptance
  gate. **Independent review not completed; handoff ready; implementation not
  authorized.**
- [`PHASE_3M_16F_D07_OWNER_DECISION_PACKAGE.md`](PHASE_3M_16F_D07_OWNER_DECISION_PACKAGE.md)
  — **Phase 3-M.16F D-07 owner decision package**: historical U-01–U-15 questions,
  options, recommendations, consequences, dependencies, separate DA requirements,
  and D-07.04 owner-directed selections; migration/compatibility outline; corrected
  test additions; Windows evidence plan; independent-review requirements.
  **Selected architecture; no implementation.**
- [`PHASE_3M_16F_D07_INDEPENDENT_REVIEW.md`](PHASE_3M_16F_D07_INDEPENDENT_REVIEW.md)
  — **Phase 3-M.16F D-07.02 second-pass internal review**: contract consistency,
  principal/profile/owner separation, mapping authority, session races, fail-closed
  boundary, Natasha privacy, audit, Linux/Windows evidence, all 14 findings, all 22
  test vectors, and all 15 §15 decisions. **Not an independent review; verdict
  `REVIEW INSUFFICIENT — INDEPENDENT EVIDENCE REQUIRED`; D-07 remains unaccepted.**
- [`PHASE_3M_16F_D07_OWNER_EDITION_APPROVAL.md`](PHASE_3M_16F_D07_OWNER_EDITION_APPROVAL.md)
  — **Phase 3-M.16F D-07 Owner Edition governance approval**: the owner's explicit
  approval (2026-12-29) of U-02 `ProfileOwnerScope`, U-04 single-owner bootstrap with
  its retained residual risk, U-07 OS identity as the architectural trust basis, U-08
  API-scoped session timers, U-12 SID/ACL retained with the Named Pipe deferred to the
  Broker phase, U-13 administrative principal removed from this edition, and the
  read-only UI baseline clarification. Four gates kept distinct (governance approval /
  independent review / Windows evidence / D-07 acceptance). **Approval is design-only:
  `OWNER EDITION GOVERNANCE DECISIONS APPROVED — INDEPENDENT REVIEW PERFORMED
  (INSUFFICIENT EVIDENCE)`; D-07 remains `DESIGN PROPOSED — ACCEPTANCE PENDING`;
  implementation not authorized.**
- [`D07_WINDOWS_SECURITY_EVIDENCE_ASSESSMENT_W01_W10.md`](D07_WINDOWS_SECURITY_EVIDENCE_ASSESSMENT_W01_W10.md)
  — **D-07 Windows security evidence (W-01–W-10), filed as delivered**: the read-only
  PowerShell + static-source assessment, preserved verbatim, with the project's
  reconciliation. Status **`COMPLETED WITH LIMITATIONS`** — *not* passed, *not* security
  verified. W-01 is initial (sandbox session, not the app's own token); **W-02/W-03 remain
  open** because the token *file* was never inspected and no deny test was run; finding F-1
  records inherited sandbox read access on `data/…` (which holds `data/local_api` and the
  characters' private stores). D-07 remains `DESIGN PROPOSED — ACCEPTANCE PENDING`.
- [`D07_INDEPENDENT_SECURITY_REVIEW_APPOINTMENT_PACKAGE.md`](D07_INDEPENDENT_SECURITY_REVIEW_APPOINTMENT_PACKAGE.md)
  — **D-07 independent security review appointment package**: reviewer independence and
  eligibility, the six review areas (U-01–U-15, the ProfileOwnerScope contract, T-01–T-40,
  W-01–W-10, findings F-1–F-3, privacy/failure behaviour), 21 questions the reviewer must
  answer, evidence acceptance criteria and quality levels, execution boundaries, and the six
  required deliverables. Delivered `PREPARED — REVIEWER NOT YET APPOINTED`; the appointment
  is now **owner-certified** (see the certification entry above). D-07 remains
  `DESIGN PROPOSED — ACCEPTANCE PENDING`; implementation not authorized.
- [`D07_OWNER_CERTIFICATION_OF_REVIEWER_APPOINTMENT.md](D07_OWNER_CERTIFICATION_OF_REVIEWER_APPOINTMENT.md)
  — **D-07 owner certification of the independent reviewer appointment**: the project
  owner's statement that they personally verified the human reviewer's identity,
  qualifications, methodology, independence, conflict-of-interest disclosures, and compliance
  with the appointment package, and that the **appointment requirement is closed**. Keeps the
  two acts apart — the reviewer's name, capacity, declaration reference, and signature are
  **`NOT SUPPLIED`** here, never fabricated. Preserves the assessment's verdict
  **`INSUFFICIENT EVIDENCE`**, leaves **F-1 … F-8 open**, and does **not** accept D-07:
  still `DESIGN PROPOSED — ACCEPTANCE PENDING`, implementation not authorized.
- [`../memory/CONTRACTS_V1.md`](../memory/CONTRACTS_V1.md) — the **Phase 1
  contract foundation**: the authoritative ten-contract inventory, JSON Schema
  Draft 2020-12 files, the Phase 4A OpenAPI 3.1 document, versioning and error
  conventions, security/privacy notes, and validation instructions. Contracts
  only; the Phase 4A local API lives in `api/`.
- [`../memory/PHASE_3M_IMPLEMENTATION.md`](../memory/PHASE_3M_IMPLEMENTATION.md)
  — the **Phase 3-M unified memory API implementation report**: the one
  `MemorySession`/`MemoryStoreRegistry` entry point, the self-only management
  rule, the one promotion gate, the audit kinds, the F-01…F-16 status, and the
  residual Phase 5 items.
- [`PHASE_4A_LOCAL_API.md`](PHASE_4A_LOCAL_API.md) — the **Phase 4A local API**:
  loopback-only `http.server`, bearer authentication, strict request validation,
  the implemented memory endpoints, authorization through `MemorySession`, audit,
  error mappings, and future TypeScript/Rust/Kotlin integration points.
- [`PHASE_4A_IMPLEMENTATION_REPORT.md`](PHASE_4A_IMPLEMENTATION_REPORT.md) — the
  Phase 4A implementation report and acceptance checklist.
- [`PHASE_4B_APPLICATION_INTEGRATION.md`](PHASE_4B_APPLICATION_INTEGRATION.md) —
  the **Phase 4B application integration**: the explicit API lifecycle manager,
  validated non-secret configuration, GUI and CLI operational surfaces, token
  provisioning/rotation, POSIX/Windows behavior, recovery, and troubleshooting.
- [`PHASE_4B_IMPLEMENTATION_REPORT.md`](PHASE_4B_IMPLEMENTATION_REPORT.md) — the
  Phase 4B implementation report, measured test results, and acceptance
  checklist.
- [`R7_A0_01_BACKEND_INTEGRATION_FOUNDATION.md`](R7_A0_01_BACKEND_INTEGRATION_FOUNDATION.md)
  — the **R7-A0.01 frontend/backend readiness foundation**: the measured
  seven-workspace capability map, the versioned desktop request/response
  contract, stable error categories, the D-07-blocked set, and the shared
  frontend status primitives. That batch implemented **no** IPC/HTTP connection,
  owner resolver, schema change, or D-07 behavior.
- [`R7_A0_02_HEALTH_CHECK_INTEGRATION.md`](R7_A0_02_HEALTH_CHECK_INTEGRATION.md)
  — the **R7-A0.02 first safe vertical slice**: one same-origin
  `POST /api/health` facade forwards only `health.check` to the loopback Local
  API `GET /health`. No token reaches React, no owner is accepted, no memory is
  read, and every owner-scoped operation remains gated by D-07.
- [`R7_A0_03_READ_ONLY_CAPABILITIES.md`](R7_A0_03_READ_ONLY_CAPABILITIES.md)
  — the **R7-A0.03 four-operation read-only set** (`health.check`,
  `health.ready`, `app.info`, `app.features`) and the gate it named for any
  further operation (D-07 plus a specific security review).
- [`R7_A0_04_WORKSPACE_READ_MODELS.md`](R7_A0_04_WORKSPACE_READ_MODELS.md) — the
  **R7-A0.04 seven workspace read models** (`home.status`, `conversation.status`,
  `memory.status`, `learning.status`, `characters.catalog`, `studios.status`,
  `settings.status`): owner-free configuration and architecture state, never a
  token, path, owner record, or memory content.
- [`R7_A0_05_BROWSER_RUNTIME_INTEGRATION.md`](R7_A0_05_BROWSER_RUNTIME_INTEGRATION.md)
  — the **R7-A0.05 browser runtime**: a named runtime layer, the closed
  thirteen-operation allowlist with its withheld set, and the two serving modes
  (`open` = data-capable loopback, `preview` = viewing surface whose bridge
  routes are refused by design).
- [`R7_A0_06_BROWSER_BRIDGE_OPERATION_CONTRACT_RECONCILIATION.md`](R7_A0_06_BROWSER_BRIDGE_OPERATION_CONTRACT_RECONCILIATION.md)
  — the **R7-A0.06 reconciliation** of the thirteen exposed operations against
  the approved decisions: every operation is `IMPLEMENTED — AUTHORIZATION NOT
  ESTABLISHED`, `knowledge.search` additionally conflicts with the DA-03
  source-authorization restriction, and the 4 → 13 expansion is traced
  explicitly. Documentation only; it accepts no operation and changes no code.
- [`R7_A0_07_BROWSER_BRIDGE_AUTHORIZATION_BOUNDARY_PROPOSAL.md`](R7_A0_07_BROWSER_BRIDGE_AUTHORIZATION_BOUNDARY_PROPOSAL.md)
  — the **R7-A0.07 authorization boundary proposal**: the six open questions
  answered as proposals, a per-operation disposition for all thirteen (11 public
  metadata / 1 identity / 1 content), the `knowledge.search` public-source
  restriction, the six-layer authorization architecture (with the explicit
  statement that loopback, `Host`/`Origin`, payload caps, and
  `credentials: 'omit'` do **not** authenticate a caller), the UI compatibility
  plan, and the six owner decisions still required. Grants nothing.
- [`R7_A0_08_BROWSER_BRIDGE_OWNER_AUTHORIZATION_DECISIONS.md`](R7_A0_08_BROWSER_BRIDGE_OWNER_AUTHORIZATION_DECISIONS.md)
  — the **R7-A0.08 decision record**: the `DA-11` register check (`UNUSED — NOT
  ALLOCATED`; an identifier is allocated *by* owner approval, per DA-10's
  precedent), the six decisions D-A … D-F prepared field-by-field, the dependency
  matrix, and the procedure for recording a decision once the owner supplies it.
  Its §0 records the **first** decision the owner took — **D-C `APPROVED`**
  (R7-A0.09): `knowledge.search` is `NOT AUTHORIZED — EXCLUDED FROM BROWSER BRIDGE
  AUTHORIZED OPERATIONS`, at L1 governance only, with no implementation, filter,
  authentication, or UI change authorized. Its **§0.3** records the **second** —
  **D-D `APPROVED`** (R7-A0.12, **Option B**), quoted verbatim: the bridge may keep
  the workspace catalog and the general privacy-policy indicators and must not
  publish the unnecessary derived owner counts or a machine-readable private-owner
  classification, with the owner accepting that the *existence* of a private owner
  stays inferable. **D-A, D-B, D-E, and D-F remain `PENDING OWNER DECISION`**;
  `DA-11` remains unallocated.
  Its **§0.1** records **R7-A0.10**, the D-C **runtime enforcement**
  (`COMPLETED`, under a separate L2 authorization): `knowledge.search` is removed
  from the bridge route table and the runtime allowlist — **twelve** operations
  remain connected — the handler is deleted, the interface offers no search
  workflow, and the bridge answers **404** for the path. No source filter, no
  authentication change, no Local API work, and no other operation was touched;
  D-07 stays `DESIGN PROPOSED — ACCEPTANCE PENDING` and the Local API stays
  **NOT AUTHORIZED**.
- [`R7_A0_11_DD_PRIVACY_METADATA_DECISION.md`](R7_A0_11_DD_PRIVACY_METADATA_DECISION.md)
  — the **R7-A0.11 D-D decision package**: the baseline re-verified on `cabf378`
  (twelve operations, `knowledge.search` still excluded, D-D then still pending), the
  **measured** output of every remaining operation, and a field-by-field analysis of
  what discloses a private Memory Owner — **D-D.1 direct** (`characters.catalog`'s
  per-row `scope: "private"`, `learning.status.privacy.private_owners`,
  `home.status.summaries.characters.private`) and **D-D.2 indirect**
  (`shareable_owners`, both `private_owner_excluded` flags, and the decisive
  arithmetic `8 − 6 − 1 = 1` that reproduces the count even after the count fields are
  removed). It sets out **Option A** (no existence, classification, or count
  disclosure), **Option B** (non-identifying exclusion indicators only — no names,
  classifications, or counts; **recommended**), and **Option C** (publish under a
  written policy), compares security, privacy, usefulness, and implementation cost,
  and states the boundaries: **D-D approval alone does not authorize
  `characters.catalog`**, D-B stays independently pending, and D-07 is untouched.
  Documentation and analysis only — no code, route, allowlist, validator, React, or
  contract change. Its **§0.1** now records the owner's decision: **D-D `APPROVED`**
  (R7-A0.12) — **Option B**, chosen exactly as specified in §5.2/§5.5, with the
  residual (existence stays inferable) accepted in writing and **no implementation
  authorized**: `characters.catalog` stays **NOT AUTHORIZED** because D-B is still
  pending, and every removal in the table remains a *future* act under its own L2
  record.
- [`R8_A0_09_04_MEMORY_LEARNING_CONVERSATION_INTEGRATION.md`](R8_A0_09_04_MEMORY_LEARNING_CONVERSATION_INTEGRATION.md)
  — **R8-A0.09.04**: the Memory + Learning + Conversation execution path. It
  records the new `ConversationContextService` read view over
  `MemorySession`/`LearningCoordinator`, the explicit-only writes, the
  `GroundedAssistant`/`JarvisMode` wiring, the `system_shared` read-only rule,
  the exact D-07-deferred private-memory operation, and the focused tests.
- [`R8_A0_09_06_STUDIO_COGNITIVE_FUNCTIONAL_COMPLETION.md`](R8_A0_09_06_STUDIO_COGNITIVE_FUNCTIONAL_COMPLETION.md)
  — **R8-A0.09.06**: the Studios and Cognitive/Knowledge surfaces do real work
  (Romance model readiness, Doc's grounded answers and summaries, Presentation
  build/approve/export, and a graph knowledge surface), with eleven integration
  workflows and no D-07, D-C, Local API, or Browser Bridge change.
- [`R8_A0_09_05_APPLICATION_INTEGRATION.md`](R8_A0_09_05_APPLICATION_INTEGRATION.md)
  — **R8-A0.09.05**: the full application functional integration. It records the
  `ApplicationIntegrationService` (11 service checks and 8 real
  workflows), the `python -m cli integration` twin, the Maintenance window
  section, the data-root consistency fix, the measured service/workflow matrix,
  and the explicit boundaries (D-07 deferred, D-C enforced, Local API untouched,
  no Browser Bridge operation added). Its machine-readable capture is
  [`R8_A0_09_05_INTEGRATION_EVIDENCE.json`](R8_A0_09_05_INTEGRATION_EVIDENCE.json).
- [`R8_A0_10_01_INTERACTIVE_CONVERSATION.md`](R8_A0_10_01_INTERACTIVE_CONVERSATION.md)
  — **R8-A0.10.01**: the live, authenticated conversation path. Six exact
  interactive operations run against the real Python `ChatService`; a server-side
  HttpOnly cookie, a same-origin `Origin` check, and a fixed single owner replace
  the former read-only canvas. The React workspace now sends a question, shows
  the grounded answer with citations, keeps a follow-up's context, and switches
  the answering character. D-07, the Local API, the twelve read-only operations,
  and the preview's `404` refusal are unchanged.
- [`R8_A0_10_02_MEMORY_KNOWLEDGE_RUNTIME.md`](R8_A0_10_02_MEMORY_KNOWLEDGE_RUNTIME.md)
  — **R8-A0.10.02**: the live Memory & Knowledge answer. A seventh interactive
  operation, `knowledge.ask`, runs a question through the same authenticated
  HttpOnly session, the same fixed owner, and the project's own grounded
  assistant in a temporary conversation. The answer returns its body, citations,
  graph relations, contradictions, derived reasoning, confidence, and trace.
  D-C keeps the raw `knowledge.search` route closed (`404`); D-07, the Local API,
  and the twelve read-only operations are unchanged.
- `PHASE_1A_OWNER_DECISIONS.md` — the **approved Phase 1A decisions (D11–D18)**:
  `AccessDecision.action`, `AuditEvent.kind`, `MemoryPromotionResult`,
  `MemoryQuery.owner`, `contract_version` placement, packaging deferral, the
  stdlib validator, and the HTTP error mapping implemented in Phase 4A. It also records the
  binding contract compatibility rules and the mandatory Phase 3-M security
  requirements. Documentation only; no schema or runtime change.

## R6-A0.17 governance package

The corrected, current owner-review package is documentation-only. It separates design approval (L1), implementation authorization (L2), and independent security acceptance (L3). It does not authorize implementation or production release.

**Owner decisions recorded 2026-12-18:** DA-01 — Identity Model Separation, DA-02 — Q-01 Actor/Owner Separation, and DA-03 — Q-04 Initial Restricted Regular UI Allowlist are **APPROVED — L1 DESIGN ONLY**.

**DA-04 — Q-05 Tauri-Mediated Streaming:** **APPROVED — L1 DESIGN ONLY** (approval date not stated).

**DA-05 — Q-06 separate administrative IPC and identity boundary:** **APPROVED — L1 DESIGN ONLY** (approval date not stated).

**DA-07 — Q-09 Home-first navigation:** **APPROVED — L1 DESIGN ONLY** under Option B (approval date not stated).

**DA-10 — Group Owner Approval Authority & Approval/Execution Separation:** **APPROVED — L1 DESIGN ONLY** (approval date not stated).

The app-profile-to-memory-owner mapping remains `OPEN — REQUIRES A DOCUMENTED, VERIFIED CONTRACT AND INDEPENDENT REVIEW`. **DA-06 is APPROVED — L1 POLICY ONLY** and **DA-09 is APPROVED — L1 SCOPE ONLY** under the owner's M.16E delegation (2026-12-24); runtime enforcement and isolation evidence remain unverified, and per-studio design remains deferred. DA-08 is **APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY**: plan prepared; execution not started; evidence missing; acceptance not assessed; B-18 open; implementation and DC-07 execution not authorized. P-15 — Platform Accessibility and Localization Governance is **APPROVED — L1 DESIGN / POLICY ONLY**; P-13 remains a historical cross-reference. DA-07 and DA-10 are separately approved; DA-10 does not alter DA-06/Q-07. DC-01–DC-07 and DO-01–DO-09 remain unchanged.

- [`R6_A0_17_OWNER_APPROVAL_PACKAGE.md`](R6_A0_17_OWNER_APPROVAL_PACKAGE.md) — corrected `DA-01`–`DA-10` design decisions.
- [`R6_A0_17_OWNER_DECISION_RESPONSE_TEMPLATE.md`](R6_A0_17_OWNER_DECISION_RESPONSE_TEMPLATE.md) — individually selectable owner response template.
- [`R6_A0_17_DECISION_IDENTIFIER_POLICY.md`](R6_A0_17_DECISION_IDENTIFIER_POLICY.md) — `DA`/`DC`/`DO`/`Q`/`B`/`P`/`D` namespaces.
- [`R6_A0_17_DECISION_TRACEABILITY_MATRIX.md`](R6_A0_17_DECISION_TRACEABILITY_MATRIX.md) — decision, question, and blocker mapping.
- [`R6_A0_17_Q01_Q15_STATUS_REGISTER.md`](R6_A0_17_Q01_Q15_STATUS_REGISTER.md) — current Q-01–Q-15 status.
- [`R6_A0_17_B01_B20_BLOCKER_REFERENCE.md`](R6_A0_17_B01_B20_BLOCKER_REFERENCE.md) — B-01–B-20 reference; none closed.
- [`R6_A0_17_AUTHORIZATION_BOUNDARIES.md`](R6_A0_17_AUTHORIZATION_BOUNDARIES.md) — L1/L2/L3 boundaries.
- [`R6_A0_17_CHANGE_AND_SOURCE_PROVENANCE.md`](R6_A0_17_CHANGE_AND_SOURCE_PROVENANCE.md) — corrections, source availability, and repository integration.
- [`R6_A0_32_P15_ACCESSIBILITY_GOVERNANCE.md`](R6_A0_32_P15_ACCESSIBILITY_GOVERNANCE.md) — P-15 platform accessibility and localization governance.
- [`R6_A0_32_DA08_RECONCILIATION.md`](R6_A0_32_DA08_RECONCILIATION.md) — DA-08 reconciliation against AM-1 through AM-9.
- [`R6_A0_33_DA08_FINAL_READINESS_REPORT.md`](R6_A0_33_DA08_FINAL_READINESS_REPORT.md) — DA-08 consistency corrections C-01 through C-06 and final owner-decision readiness.
- [`R6_A0_34_DA08_FINAL_CONSISTENCY_ALIGNMENT.md`](R6_A0_34_DA08_FINAL_CONSISTENCY_ALIGNMENT.md) — final DA-08 wording alignment for keyboard traps, modal containment, Escape, skip navigation, route focus, and delegated decisions.
- [`R6_A0_35_DA08_APPROVAL_INTEGRATION.md`](R6_A0_35_DA08_APPROVAL_INTEGRATION.md) — owner approval of DA-08 at L1 design / accessibility governance plan only, with all seven constraints.
- [`R6_A0_36_ACCESSIBILITY_EXECUTION_READINESS_PLAN.md`](R6_A0_36_ACCESSIBILITY_EXECUTION_READINESS_PLAN.md) — planning-only accessibility execution readiness, AT matrices, reviewer qualifications, evidence retention, RACI, and DC-07 entry criteria. No execution or conformance claim.
- [`R6_A0_37_GAP_CLOSURE_AND_DECISION_PLAN.md`](R6_A0_37_GAP_CLOSURE_AND_DECISION_PLAN.md) — closure plan for the 13 R6-A0.36 gaps, the partial item, and the open decision; owner/approval mapping, AT source selection, reviewer criteria, retention proposal, and React/Tauri presence review. No execution.
- [`R6_A0_38_OWNER_DECISIONS_AND_READINESS_GOVERNANCE.md`](R6_A0_38_OWNER_DECISIONS_AND_READINESS_GOVERNANCE.md) — six pending owner decisions on retention, reviewer selection, acceptance authority, DC-07 gates, G-04/G-05 preparation, and gap-closure protocol. No approval, execution, or conformance claim.

**R6-A0.7 remains NOT ACCEPTED.** Historical R6-A0.7–R6-A0.16 reports are preserved and were not rewritten.

## First task for Phase 1

> Implement `core/event_bus.py` and publish the controller's lifecycle events
> through it. See `IMPLEMENTATION_ROADMAP.md` § "Recommended first task".
