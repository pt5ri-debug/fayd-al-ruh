# R6-A0.32 — DA-08 Amendment Reconciliation

## 1. Purpose

Reconcile the DA-08 accessibility acceptance plan with AM-1 through AM-9 and the approved P-15 platform governance decision.

**Owner decision recorded:** **DA-08 — APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY.**

This document remains the reconciliation record. It does not authorize implementation, DC-07 execution, platform conformance, or platform acceptance.

## 2. Status

| Dimension | Status |
|---|---|
| Decision | `APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY` |
| Plan | `PLAN PREPARED` |
| Execution | `NOT STARTED` |
| Evidence | `MISSING` |
| Acceptance | `NOT ASSESSED` |
| Blocker B-18 | `OPEN` |

DC-07 is `EXECUTION NOT STARTED`; evidence is `MISSING`; acceptance is `NOT ASSESSED`.

**Status vocabulary used in this document:**

| Item | Status |
|---|---|
| P-15 | `OWNER DECISION RECORDED` |
| DA-08 | `APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY` |
| AM-1 through AM-9 | `DOCUMENTATION RECONCILED` |
| DA-08 plan | `PLAN PREPARED` |
| DA-08 execution | `EXECUTION NOT STARTED` |
| DA-08 evidence | `EVIDENCE MISSING` |
| DA-08 acceptance | `NOT ASSESSED` |
| DC-07 | `EXECUTION NOT STARTED` |
| B-18 | `OPEN` |

`OWNER DECISION RECORDED` applies to P-15 and DA-08. `DOCUMENTATION RECONCILED` applies to AM-1 through AM-9. DA-08 approval is L1 design/accessibility governance plan only; it does not mean execution, evidence, conformance, or acceptance.

## 3. AM-1 — Criterion-level scope

**Policy requirement:** DA-08 adopts the requirement to prepare and classify the full WCAG 2.2 Level A and AA criterion inventory. Every criterion must eventually be classified `Applicable`, `Applicability analysis required`, or `Not applicable with justification`. AAA criteria are outside the AA target unless separately adopted.

**Criterion inventory status:** `POLICY REQUIREMENT APPROVED — CRITERION INVENTORY NOT PREPARED`.

The criterion-level inventory itself is future work. No criterion classifications, test results, evidence, or pass/fail statuses have been created or claimed.

**P-15 link:** P-15 §4 and §5.

**Status:** `DOCUMENTATION RECONCILED`; inventory not prepared; no execution or acceptance claim.

## 4. AM-2 — Applicability and N/A

**Reconciled requirement:** Every criterion receives an applicability decision. N/A requires criterion ID, platform/version, technical rationale, evidence, reviewer, approval authority, approval date, reassessment trigger, and audit trail. Missing evidence is not N/A.

**P-15 link:** P-15 §5 and §6.

**Status:** `DOCUMENTATION RECONCILED`; N/A records are missing.

## 5. AM-3 — RTL/LTR

**Reconciled requirement:** Arabic RTL and English LTR are required for every platform. Each platform has separate evidence. A language switch must not change identity, ownership, session state, or authorization. Navigation alignment alone is not proof of RTL support.

**P-15 link:** P-15 §3, §4, §9.

**Status:** `DOCUMENTATION RECONCILED`; no RTL/LTR evidence exists.

## 6. AM-4 — Keyboard accessibility

**Reconciled requirement:** Complete keyboard operation, logical focus order, visible focus, no unintended keyboard traps, intentional modal focus containment, dialog focus entry/restoration, Escape behavior, menus/composite widgets, skip navigation where applicable, route/screen-change focus, and RTL/LTR consistency. The distinction between a keyboard trap and modal focus containment is defined in P-15 §8A: containment is temporary, keyboard-navigable, closable, and restores focus; an unintended trap is prohibited.

**P-15 link:** P-15 §8A — Keyboard and focus management.

**Status:** `DOCUMENTATION RECONCILED`; no keyboard or focus evidence exists.

## 7. AM-5 — Assistive technology review

**Reconciled requirement:** Risk-based AT coverage with mandatory human review. Screen-reader, keyboard-only, zoom/magnification, contrast, and other applicable modes. Tool names, versions, configurations, platform versions, and environments recorded before DC-07 execution. Exact combinations selected before DC-07 execution.

**P-15 link:** P-15 §8.

**Status:** `DOCUMENTATION RECONCILED`; no AT evidence exists.

## 8. AM-6 — Layered evidence

**Reconciled requirement:** Static inspection, automated checks, browser interaction where applicable, keyboard-only testing, screen-reader/AT review, Arabic native-language review, English review, responsive/zoom/reflow testing, and regression testing. Evidence contains platform/version, OS, tool/version/configuration, steps, results, artifacts, executor/reviewer, dates, remediation, and retest.

**Coverage framework:** P-15 §8B — Accessibility coverage framework. Coverage must be defined and evidenced separately for React/Tauri, Tkinter, and any future browser-based UI.

**P-15 link:** P-15 §8B and §10.

**Status:** `DOCUMENTATION RECONCILED`; evidence is missing.

## 9. AM-7 — Failures and acceptance

**Reconciled requirement:** Fail-closed interim policy. A mandatory criterion failure blocks acceptance. Missing evidence is not a pass. No implicit exceptions. No conditional acceptance based only on a future remediation plan. Residual risk requires a separate documented policy and approval. Risk acceptance is not WCAG conformance. `CONDITIONALLY ACCEPTED` is not currently in effect for DA-08 or DC-07 and cannot bypass these rules.

**P-15 link:** P-15 §7A, §11, and §12.

**Status:** `DOCUMENTATION RECONCILED`; no acceptance decision exists.

## 10. AM-8 — Separation of P-15, P-13, DA-07, DA-08, DC-07, and B-18

**Reconciled requirement:**

- P-13 remains a historical cross-reference; original not recovered. Any `APPROVED` status for P-13 in the traceability matrix refers only to the available historical cross-reference record and does not establish the original text, scope, wording, or approval date.
- P-15 is a new approved platform governance decision; it is not recovered P-13 content.
- DA-07 remains independently approved with B-1 through B-9 unchanged.
- DA-08 is the acceptance plan, now **APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY**.
- DC-07 is executed acceptance, not started.
- B-18 remains OPEN.

No decision closes another. P-15 remains independent. DA-08 approval does not close B-18. DC-07 cannot be complete from a plan.

**P-15 link:** P-15 §1 and §14.

**Status:** `DOCUMENTATION RECONCILED`; separation preserved.

## 11. AM-9 — Owner policy selections and deferral boundaries

**Owner decisions already recorded in P-15:**

- P-15 is approved as an independent decision; P-13 remains historical and unrecovered.
- P-15 applies to all project UI platforms, with separate platform acceptance and evidence.
- WCAG 2.2 Level A and AA apply to browser UI.
- Desktop platforms require separate desktop accessibility assessment.
- The Tkinter criterion-mapping matrix is required.
- The mandatory N/A governance requirements are approved.
- The multi-dimensional status model is approved.
- The remaining detailed P-15 governance selections are approved as delegated decisions within the P-15 governance process, and the fail-closed principles are approved.

These are `OWNER DECISION RECORDED`. They must not be requested again as if they were undecided.

**Delegated decisions vs deferred operational choices:** the delegated P-15 governance decisions are approved. The three operational choices below — AT combinations, native Arabic reviewer, and evidence retention period — are deferred operational choices, not unapproved P-15 policy decisions.

**Documentation status:** AM-1 through AM-9 are `DOCUMENTATION RECONCILED` in this document.

**Not yet decided by the owner:**

- DC-07 execution authorization. DC-07 remains `EXECUTION NOT STARTED`.
- Any implementation authorization. Implementation remains `NOT GRANTED`.

**Deferred operational choices (not unapproved P-15 decisions):**

- AT combinations.
- Native Arabic reviewer.
- Evidence retention period.

**Must be decided before DC-07 acceptance:**

- Residual-risk policy.
- DC-07 acceptance authority.
- Regression threshold.

**P-15 link:** P-15 §2–§13.

**Status:** `DOCUMENTATION RECONCILED`; P-15 decisions recorded; DA-08 approved at L1 plan level only; DC-07 not started.

## 12. DA-08 readiness

DA-08 is **APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY**.

**Already recorded — no reconfirmation requested:** P-15 and its approved platform scope, WCAG 2.2 A/AA browser target, separate desktop assessment, Tkinter mapping requirement, N/A governance, multi-dimensional status model, approved delegated P-15 governance decisions, and fail-closed principles. The three operational choices listed below are deferred, not unapproved P-15 decisions.

**Owner decision recorded:** DA-08 is approved as the accessibility governance plan at L1 design level only. DC-07 execution authorization is not granted.

**May be deferred to before DC-07 execution:**

- AT combinations.
- Native Arabic reviewer.
- Evidence retention period.

**Must be decided before DC-07 acceptance:**

- Residual-risk policy.
- DC-07 acceptance authority.
- Regression threshold.

## 13. What this reconciliation does not do

- It does not authorize implementation.
- It does not request reconfirmation of P-15 or its approved scope.
- It does not execute DC-07.
- It does not accept accessibility.
- It does not claim WCAG conformance.
- It does not close B-18.
- It does not change DA-01/DA-02/DA-03/DA-04/DA-05/DA-06/DA-07/DA-10.
- It does not change any B-series blocker.

## 14. Owner approval constraints

DA-08 is approved subject to all seven owner constraints:

1. DA-08 approval does not authorize starting DC-07.
2. DA-08 approval does not establish accessibility conformance or actual acceptance of any platform.
3. DC-07 remains `EXECUTION NOT STARTED`.
4. B-18 remains `OPEN`.
5. AT test combinations, qualified Arabic/RTL reviewers, and evidence-retention duration must be determined before the relevant execution stages specified in the governing documents.
6. No failed mandatory criterion may be accepted. Missing evidence must never be treated as a successful result.
7. P-13 must not be reinterpreted as a recovered decision. P-15 remains an independent decision.

## 15. Status

**P-15 OWNER DECISION RECORDED. DA-08 APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY. AM-1 THROUGH AM-9 DOCUMENTATION RECONCILED. PLAN PREPARED; EXECUTION NOT STARTED; EVIDENCE MISSING; ACCEPTANCE NOT ASSESSED; B-18 OPEN. IMPLEMENTATION NOT GRANTED. DC-07 NOT STARTED.**
