# R6-A0.38 — Owner Decisions & Readiness Governance Resolution

**Document type:** Owner decision and readiness governance package.

**Document date:** 2026-12-18 (review date; not an approval date).

**Status:** `OWNER DECISION PACKAGE PREPARED — OWNER APPROVAL PENDING — DC-07 NOT READY — EXECUTION NOT AUTHORIZED`

---

## 1. Executive summary and decision status

This package presents six remaining accessibility governance decisions for independent owner review. It is decision-preparation only. It does not approve any decision, start DC-07, execute accessibility testing, close a readiness gap, or authorize implementation.

All six decisions are:

`PENDING OWNER DECISION`

No option is recorded as approved. No owner approval field is pre-filled. No individual reviewer or acceptance authority is nominated.

Current governance state remains:

- DA-08: `APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY`
- P-15: `APPROVED — L1 DESIGN / POLICY ONLY`
- P-13: historical cross-reference only; original decision not recovered
- DC-07: `EXECUTION NOT STARTED`
- B-18: `OPEN`
- Accessibility execution: `NOT STARTED`
- Evidence: `MISSING` until actually collected and reviewed
- Platform conformance: `NOT ASSESSED`
- Platform acceptance: `NOT ASSESSED`
- Implementation authorization: `NOT GRANTED`

The seven DA-08 owner constraints remain binding. Nothing in this package reinterprets DA-08 or P-15 as implementation authorization, platform conformance, or completed accessibility acceptance.

---

## 2. Verified repository baseline and source limitations

### 2.1 Verified baseline at the start of this task

| Item | Observed value |
|---|---|
| Branch | `main` |
| HEAD | `4977c1494c0a1697bdd27d999be145086aadf577` |
| `origin/main` | `4977c1494c0a1697bdd27d999be145086aadf577` |
| Shallow clone | `true` |
| Staged files | none |
| Modified files | none |
| Untracked files | none |
| Working tree | clean |

### 2.2 Preservation of prior deliverables

| Deliverable | SHA-256 | Status |
|---|---|---|
| `docs/architecture/R6_A0_36_ACCESSIBILITY_EXECUTION_READINESS_PLAN.md` | `cab4c35361d8961c4c169975e618b2f51b2a0e6b039b6f334ded3abdbc98edd2` | Present and unchanged; matches the required checksum |
| `docs/architecture/R6_A0_37_GAP_CLOSURE_AND_DECISION_PLAN.md` | `c1ac3cfcd5e083dac466cf0b65e4f46bd80842560c2eb61dc1d962bd4851f352` | Present and unchanged |

No prior deliverable was overwritten, reset, regenerated, deleted, renamed, or discarded.

### 2.3 Source limitations

- The clone is shallow, so full historical completeness is not available.
- No legal, contractual, or privacy review was performed for this package.
- No accessibility, AT, WCAG, keyboard, screen-reader, Arabic/RTL, or platform-conformance test was executed.
- No platform availability, AT compatibility, or implementation is claimed.
- The React/Tauri presence conclusion is limited to the current tree and available refs.

### 2.4 Governing and supporting sources

- `docs/architecture/R6_A0_32_P15_ACCESSIBILITY_GOVERNANCE.md`
- `docs/architecture/R6_A0_32_DA08_RECONCILIATION.md`
- `docs/architecture/R6_A0_35_DA08_APPROVAL_INTEGRATION.md`
- `docs/architecture/R6_A0_36_ACCESSIBILITY_EXECUTION_READINESS_PLAN.md`
- `docs/architecture/R6_A0_37_GAP_CLOSURE_AND_DECISION_PLAN.md`
- `docs/architecture/R6_A0_17_AUTHORIZATION_BOUNDARIES.md`
- `docs/architecture/R6_A0_17_B01_B20_BLOCKER_REFERENCE.md`
- `docs/architecture/README.md`
- `.github/workflows/ci.yml`
- `pyproject.toml`
- `gui/layout_direction.py`
- `gui/app.py`
- `gui/window_controls.py`

### 2.5 React/Tauri presence review

| Check | Result |
|---|---|
| Tracked `tauri`, `package.json`, `.ts`, `.tsx`, `Cargo.toml` | No matches |
| Working-tree Tauri files | No matches |
| Working-tree `Cargo.toml` | No matches |
| Working-tree `.ts`, `.tsx`, `.jsx` | No matches |
| Working-tree `package.json` | Only `.pytest-tmp` test fixtures |
| Available commit history for Tauri/package/TS paths | No matches |
| All available local/remote refs | No Tauri/package/TS files found |

**Conclusion:** `REACT/TAURI PRESENCE — NOT PROVEN`.

The React + TypeScript + Tauri 2 profile is planning-only. The shallow clone is a disclosed limitation, but current presence is not proven.

---

## 3. Current accessibility readiness state

### 3.1 Governance state

| Dimension | Current state |
|---|---|
| DA-08 | `APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY` |
| P-15 | `APPROVED — L1 DESIGN / POLICY ONLY` |
| P-13 | Historical cross-reference only; original not recovered |
| DC-07 | `EXECUTION NOT STARTED` |
| B-18 | `OPEN` |
| Accessibility execution | `NOT STARTED` |
| Evidence | `MISSING` |
| Platform conformance | `NOT ASSESSED` |
| Platform acceptance | `NOT ASSESSED` |
| Implementation authorization | `NOT GRANTED` |

### 3.2 Readiness gap state

| Category | Count | State |
|---|---:|---|
| R6-A0.36 documented items | 2 | `DOCUMENTED` |
| R6-A0.36 `NOT MET` gaps | 13 | `OPEN` |
| R6-A0.36 partial item | 1 | `PARTIAL` |
| R6-A0.36 reviewed-open decision | 1 | `OPEN DECISION` |
| Gaps closed by this package | 0 | None |

This package does not close any gap. It prepares decisions that would allow the gap-closure work to proceed under approved governance.

---

## 4. Owner Decision Register

| Decision ID | Question | Current state | Options | Recommendation | Approval authority | Required before |
|---|---|---|---|---|---|---|
| OD-38-01 | Which evidence-retention periods apply? | R6-A0.37 proposal; unapproved | A approve subject to legal/contractual review; B amend; C defer pending legal/privacy review | A with conditions, or C if reviews unavailable | Project Owner | Evidence collection |
| OD-38-02 | How are the independent reviewers selected and approved? | Rubrics proposed; no reviewer identified | A approve as written; B approve with amendments; C competency-based assessment; D defer | B — approve with practical-gate amendment | Project Owner / Accessibility Governance Authority | DC-07 start |
| OD-38-03 | Who is the final platform Acceptance Authority? | Not appointed | A single authority; B separate platform authorities; C defer | A — single authority with independent reviewers | Project Owner | DC-07 start |
| OD-38-04 | Which items are mandatory DC-07 entry gates? | R6-A0.37 pre-DC-07 set; unconfirmed | A confirm; B amend; C defer | A — confirm, including G-15 | Project Owner | DC-07 start |
| OD-38-05 | What structure applies to G-04 and G-05 preparation? | Structures proposed; not prepared | A approve structure; B amend; C defer | A — approve structure | Project Owner / Accessibility Governance Authority | Platform test stage; where practical before DC-07 |
| OD-38-06 | What protocol governs gap closure and approval? | Protocol proposed; no gaps closed | A approve; B amend; C defer | A — approve with evidence-only closure rule | Project Owner | DC-07 start |

All decisions remain `PENDING OWNER DECISION`.

---

## 5. OD-38-01 — Evidence Retention Period

### 5.1 Decision

**Decision ID:** OD-38-01

**Question:** Should the Project Owner approve the R6-A0.37 evidence-retention periods, amend them, or defer approval pending legal and privacy review?

**Current state:** `PROPOSED — NOT APPROVED`. No evidence collection may begin under an unapproved retention policy where the policy is a prerequisite.

### 5.2 Proposed periods under review

| Evidence class | Proposed retention |
|---|---|
| Raw test results, screenshots, recordings, inspection output, defect records, retest records | 3 years after the later of final platform acceptance or last evidence update for that platform |
| Final platform acceptance decisions | 5 years after final acceptance or 1 year after platform retirement, whichever is later |
| Exceptions and residual-risk decisions | 5 years after the decision or 1 year after platform retirement, whichever is later |
| Reviewer independence and conflict-of-interest records | 5 years after the review or 1 year after platform retirement, whichever is later |
| Failed and superseded evidence | Same as related evidence, never shorter |
| Personal data | Minimum necessary; redact or dispose when the review purpose is served |

This proposal is **not a legal conclusion**. No legal or contractual review has been performed.

### 5.3 Options

| Option | Description | Consequence |
|---|---|---|
| A | Approve the proposed periods, subject to legal and contractual review | Enables planning; evidence collection still waits for the recorded legal/contractual and privacy reviews |
| B | Amend one or more periods | Requires owner-specified periods and rationale; no collection until recorded |
| C | Defer approval pending legal/privacy review | Preserves the proposal; blocks evidence collection and G-11 closure |

### 5.4 Required considerations

- Applicable legal and contractual requirements.
- Privacy and data minimization.
- Evidence integrity and auditability.
- Secure storage, access, and disposal.
- Preservation of failed and superseded evidence.
- Legal hold and incident-investigation requirements.

### 5.5 Recommendation

**Recommended: Option A, with conditions precedent.**

Rationale: the proposed periods are operationally reasonable and preserve failed evidence, but the package cannot claim legal compliance. Approval should therefore be conditioned on a recorded legal/contractual review and a privacy review before any evidence is collected. If those reviews cannot be completed, **Option C** is the correct fallback.

### 5.6 Evidence required after approval

- `Retention Decision Record` with the chosen periods and rationale.
- Legal/contractual review record.
- Privacy review record.
- Evidence storage, access, backup, and disposal plan.
- Legal-hold and incident-investigation procedure.
- Owner approval record.

### 5.7 What approval does not authorize

Approval of OD-38-01 does not authorize evidence collection before the conditions are met, does not create a legal compliance claim, does not close G-11 by itself, and does not authorize DC-07.

---

## 6. OD-38-02 — Independent Reviewer Selection Governance

### 6.1 Decision

**Decision ID:** OD-38-02

**Question:** Should the Project Owner approve the R6-A0.37 reviewer rubrics as written, amend them, replace them with a competency-based assessment, or defer?

**Current state:** `PROPOSED — NO REVIEWER IDENTIFIED`.

### 6.2 Arabic/RTL reviewer rubric

| Criterion | Weight | Minimum |
|---|---:|---:|
| Arabic language proficiency | 20 | 15 |
| Arabic RTL interface review experience | 20 | 15 |
| Bidirectional and mixed-content assessment | 15 | 10 |
| Keyboard and focus review in RTL | 10 | 7 |
| Accessibility/WCAG knowledge | 10 | 7 |
| Evidence review and defect reporting | 10 | 7 |
| Independence and conflict-of-interest status | 10 | 10 |
| Availability for the review window | 5 | 3 |
| **Total** | **100** | **75** |

Mandatory: independence must be 10/10. A conflict of interest is disqualifying unless resolved and approved.

### 6.3 Independent accessibility reviewer rubric

| Criterion | Weight | Minimum |
|---|---:|---:|
| Accessibility and WCAG expertise | 25 | 20 |
| Independent accessibility review experience | 20 | 15 |
| Platform and AT knowledge | 15 | 10 |
| Evidence review and defect reporting | 15 | 12 |
| Independence and conflict-of-interest status | 15 | 15 |
| Availability for the review window | 10 | 7 |
| **Total** | **100** | **80** |

Mandatory: independence must be 15/15. The reviewer must not have implemented the UI under review.

### 6.4 Options for each rubric

| Option | Description | Consequence |
|---|---|---|
| A | Approve as written | Rubrics become the selection standard |
| B | Approve with amendments | Owner specifies amendments; the amended rubric becomes the standard |
| C | Replace with a competency-based assessment without numerical scoring | Requires a documented competency framework and assessor |
| D | Defer pending further review | No reviewer selection under the rubric until decided |

### 6.5 Required governance elements

- Documented qualifications.
- Practical assessment with a known answer key.
- Conflict-of-interest declaration.
- Independence determination.
- Appointment authority.
- Reassessment triggers.
- Removal and replacement process.
- Evidence of appointment.

### 6.6 Recommendation

**Recommended: Option B for both rubrics.**

Rationale: the weights are objective and preserve mandatory independence, but the practical sample should be a mandatory pass/fail gate rather than an advisory step. The amendment should state that a failed practical assessment disqualifies the candidate regardless of the numerical score.

### 6.7 Separation rules

- A developer, remediation owner, or test executor must not independently approve their own results.
- The Arabic/RTL reviewer must be independent of the implementation team.
- The independent accessibility reviewer must not be the sole executor of the tests they review.
- A combined Arabic/RTL and accessibility reviewer role requires explicit owner approval and documented independence for both roles.

### 6.8 What approval does not authorize

Approval of OD-38-02 does not appoint any individual, does not close G-08, does not authorize testing, and does not authorize DC-07.

---

## 7. OD-38-03 — Platform Acceptance Authority

### 7.1 Decision

**Decision ID:** OD-38-03

**Question:** Which acceptance model should govern final acceptance of each platform?

**Current state:** `NOT APPOINTED`.

### 7.2 Role distinctions

| Role | Responsibility | Boundary |
|---|---|---|
| Project Owner | Strategic governance, retention, appointments, DC-07 authorization | Approval is not an execution credential |
| Accessibility Governance Authority | Delegated policy and selection approval | Cannot override fail-closed rules |
| Acceptance Authority | Final platform acceptance decision | Must be independent of implementation |
| Accessibility Test Lead | Test design and criterion inventory | Cannot approve own results |
| Independent reviewers | Independent evidence review | Cannot be the sole executor |
| Test Executor | Execution and raw evidence capture | Cannot approve acceptance |
| UI Engineering/Remediation Lead | Remediation | Cannot approve remediation evidence |
| Evidence Custodian | Evidence integrity and custody | Cannot alter raw evidence without audit |
| Security/Privacy Owner | Access, privacy, secure storage | Cannot approve conformance |
| DC-07 Coordinator | Readiness tracking and decision records | Cannot authorize DC-07 |

### 7.3 Options

| Option | Description | Consequence |
|---|---|---|
| A | A single formally appointed Acceptance Authority for all platforms, supported by independent reviewers | Consistent decisions and one accountability point; requires cross-platform support and clear delegation |
| B | Separate platform Acceptance Authorities under a common Project Owner governance framework | Platform-specific expertise; requires coordination and consistent criteria |
| C | Defer final appointment | DC-07 cannot start until the appointment is completed |

### 7.4 Recommendation

**Recommended: Option A.**

Rationale: a single Acceptance Authority gives the strongest consistency and accountability across React/Tauri, Tkinter, and future browser UI, while independent reviewers supply platform-specific evidence. The current platform state does not justify three separate authorities, and a single authority reduces the risk of inconsistent acceptance criteria. Platform-specific deputies may support the authority, but the final decision remains with the appointed authority.

### 7.5 Required appointment record

- Named authority or role.
- Scope and platforms.
- Delegated authority boundaries.
- Independence and conflict disclosure.
- Relationship to independent reviewers.
- Decision rights and escalation path.
- Effective date and reassessment trigger.

No person is named or implied to be appointed in this package.

### 7.6 What approval does not authorize

Approval of OD-38-03 does not appoint any person, does not accept any platform, does not replace independent review, and does not authorize DC-07.

---

## 8. OD-38-04 — Mandatory DC-07 Entry Requirements

### 8.1 Decision

**Decision ID:** OD-38-04

**Question:** Should the Project Owner confirm the mandatory pre-DC-07 gate set, amend it, or defer it?

**Current state:** `PROPOSED — NOT CONFIRMED`.

### 8.2 Proposed mandatory pre-DC-07 gates

| Gap | Completion deliverable | Supporting evidence | Functional owner | Independent reviewer | Approval authority | Objective closure criteria | Reassessment trigger | Mandatory before DC-07 |
|---|---|---|---|---|---|---|---|---|
| G-03 | Platform Inventory Record | OS, webview, Tk/Tcl, browser, architecture, support status | PEL | IAR where applicable | PO + Architecture/Release Authority | All supported platforms and versions recorded and verified | Platform or runtime change | Yes |
| G-06 | AT Combination Selection Record | Platform, OS, AT, browser/runtime, language/direction, purpose, limitations | ATL | IAR | PO / AGA | Every selected combination has a complete record and state | AT or platform change | Yes |
| G-07 | Version Baseline Record | Exact versions, support status, source, configuration | PEL | IAR where applicable | PO / AA | Every baseline is exact, sourced, and reproducible | Version or support change | Yes |
| G-08 | Reviewer Appointment Record | Qualifications, practical assessment, independence, COI, scope | PO | None for appointment; IAR may advise | PO / AGA | Named reviewer appointed with documented independence | Reviewer role or relationship change | Yes |
| G-09 | RACI Acceptance Record | Named roles, acknowledgements, separation checks, escalation | PO | IAR | AA | Every role assigned and separation confirmed | Organization or role change | Yes |
| G-10 | Evidence Storage and Access Control Record | Location, access matrix, audit log, backup/restore, encryption | EC | IAR where applicable | SPO + PO | Controls defined and operationally tested | Storage or access change | Yes |
| G-11 | Retention Decision Record | Periods, start/end, holds, disposal, personal-data rules | EC | Privacy reviewer | PO | Owner-approved retention and legal/privacy review recorded | Legal or contractual change | Yes |
| G-12 | Test Environment and Data Handling Plan | OS/runtime, test data, privacy, redaction, reset, isolation | ATL | IAR | SPO + AA | Environment and data rules approved and reproducible | Environment or data change | Yes |
| G-13 | Defect Severity and Mandatory-Failure Procedure | Severity scale, mandatory-failure list, escalation, retest, closure authority | AA | IAR | PO / AGA | Procedure testable and fail-closed | Defect trend or process change | Yes |
| G-14 | Regression Plan | Scope, reference suite, thresholds, retest, invalidation rule | ATL | IAR | AA | Scope and thresholds approved | Platform or criterion change | Yes |
| G-16 | Evidence Template Pack | Test plan, result, defect, review, approval, retention, disposal | EC | IAR | AA | Templates and audit trail ready | Evidence process change | Yes |
| G-15 | Acceptance Authority Appointment Record | Named authority, scope, delegation, independence | PO | IAR may advise | PO / AGA | Authority formally appointed before DC-07 | Role or scope change | Yes |

**G-15 clarification:** R6-A0.37 placed G-15 before final acceptance and recommended it before DC-07. This package makes G-15 a mandatory pre-DC-07 appointment condition, consistent with the DC-07 entry gate in §11. This is a governance clarification, not a gap closure.

### 8.3 Options

| Option | Description | Consequence |
|---|---|---|
| A | Confirm the gate set, including G-15 | DC-07 remains blocked until every gate is closed |
| B | Amend the gate set | Owner specifies additions/removals; DC-07 remains blocked |
| C | Defer | DC-07 remains blocked |

### 8.4 Recommendation

**Recommended: Option A.**

Rationale: the gate set covers platform definition, AT selection, reviewer independence, evidence controls, test environment, defect handling, regression, evidence templates, and acceptance authority. Adding G-15 closes the governance gap between “acceptance authority identified” and “DC-07 can start.”

### 8.5 What approval does not authorize

Approval of OD-38-04 does not close any gap, does not execute any test, does not authorize DC-07, and does not accept any platform.

---

## 9. OD-38-05 — Pre-Execution Preparation of G-04 and G-05

### 9.1 Decision

**Decision ID:** OD-38-05

**Question:** Should the Project Owner approve the proposed structures for G-04 and G-05, amend them, or defer them?

**Current state:** `STRUCTURE PROPOSED — NOT PREPARED`.

### 9.2 G-04 — WCAG 2.2 A/AA criterion inventory

Required structure:

| Field | Requirement |
|---|---|
| Criterion identifier and name | Exact WCAG 2.2 identifier and title |
| Level | A or AA |
| Applicability | Applicable / applicability analysis required / not applicable with justification |
| Platform/version | Browser and platform version |
| Implementation scope | Surface, component, or route |
| Test method | Manual, automated, AT, or inspection method |
| Required evidence | Artifact and metadata |
| Reviewer | Independent reviewer |
| Approval authority | Designated authority |
| Status and reassessment trigger | Current status and review trigger |

### 9.3 G-05 — Tkinter desktop-equivalent mapping

Required structure:

| Field | Requirement |
|---|---|
| WCAG criterion reference | Exact WCAG 2.2 reference |
| Desktop-equivalent requirement | Equivalent desktop accessibility requirement |
| Applicability | Applicable / not applicable with justification |
| Technical rationale | Why the mapping is suitable |
| Test method | How the requirement is evaluated |
| Required evidence | Artifact and metadata |
| Reviewer | Independent reviewer |
| Approval authority | Designated authority |
| Date and reassessment trigger | Mapping date and review trigger |

### 9.4 Explicit limits

- Preparing a matrix is not evidence of conformance.
- An applicability decision is not a test result.
- N/A is not effective until all P-15 requirements are met and approved.
- No cross-platform evidence credit is permitted.
- No completed criterion inventory or verified Tkinter mapping is fabricated in this package.

### 9.5 Options

| Option | Description | Consequence |
|---|---|---|
| A | Approve the structures | G-04 and G-05 can be prepared before their platform stages |
| B | Amend the structures | Owner specifies changes |
| C | Defer | Preparation remains blocked |

### 9.6 Recommendation

**Recommended: Option A.**

Rationale: the structures match P-15 §5 and §6 and DA-08 AM-1/AM-2. They are preparation formats, not evidence. They should be prepared before their respective platform test stages and, where practical, before DC-07.

### 9.7 What approval does not authorize

Approval of OD-38-05 does not create a criterion inventory, does not create a Tkinter mapping, does not establish conformance, and does not authorize platform testing.

---

## 10. OD-38-06 — Gap Closure Evidence and Approval Protocol

### 10.1 Decision

**Decision ID:** OD-38-06

**Question:** Should the Project Owner approve the gap-closure evidence and approval protocol, amend it, or defer it?

**Current state:** `PROTOCOL PROPOSED — NO GAP CLOSED`.

### 10.2 Required closure record

Every gap closure record must include:

| Field | Requirement |
|---|---|
| Gap ID | G-03 through G-16, or OD-17 |
| Requirement | Governing P-15/DA-08 requirement |
| Current status | OPEN / IN PROGRESS / READY FOR REVIEW / CLOSED / REJECTED / REOPENED |
| Required deliverable | Exact artifact |
| Evidence references and integrity | Artifact IDs, hashes, storage location |
| Functional owner | Accountable role |
| Person who performed the work | Named individual or role |
| Independent reviewer | Where required |
| Approval authority | Designated authority |
| Review date | Date of review |
| Decision and rationale | Approved / rejected / deferred with reason |
| Outstanding limitations | Known limits |
| Reassessment trigger | Event or date |
| Audit-trail reference | Immutable record |

### 10.3 Permitted status transitions

```text
OPEN → IN PROGRESS → READY FOR REVIEW → CLOSED
```

Rejection path:

```text
READY FOR REVIEW → REJECTED → IN PROGRESS
READY FOR REVIEW → REJECTED → OPEN
```

Reopening path:

```text
CLOSED → REOPENED → IN PROGRESS
```

Rules:

- No transition may skip `READY FOR REVIEW`.
- A gap may be `CLOSED` only after required evidence is present, reviewed, and approved.
- Documentation-only planning cannot close an execution or evidence gap.
- A missing artifact, unexecuted test, or unverified tool must never be represented as a pass.
- OD-17 remains open while B-18 remains open and DC-07 entry conditions are unmet.

### 10.4 Options

| Option | Description | Consequence |
|---|---|---|
| A | Approve the protocol | Uniform evidence and approval path |
| B | Amend the protocol | Owner specifies changes |
| C | Defer | No uniform closure protocol |

### 10.5 Recommendation

**Recommended: Option A.**

Rationale: the protocol makes closure evidence-based, auditable, and independent. It prevents a planning document from being mistaken for a closed gap and preserves rejection and reopening history.

### 10.6 What approval does not authorize

Approval of OD-38-06 does not close any gap, does not create evidence, does not authorize testing, and does not authorize DC-07.

---

## 11. DC-07 entry gate

### 11.1 Consolidated checklist

| # | Entry condition | Current status |
|---:|---|---|
| 1 | All mandatory pre-DC-07 gaps formally closed | `NOT MET` |
| 2 | Platform inventory and version baselines verified | `NOT MET` |
| 3 | AT combinations and versions approved | `NOT MET` |
| 4 | Independent Arabic/RTL reviewer appointed | `NOT MET` |
| 5 | Test and review responsibilities assigned | `NOT MET` |
| 6 | Evidence storage and access controls operationally defined | `NOT MET` |
| 7 | Retention policy approved | `NOT MET` |
| 8 | Test environment and data rules approved | `NOT MET` |
| 9 | Defect severity and mandatory-failure process approved | `NOT MET` |
| 10 | Regression thresholds and reference scope approved | `NOT MET` |
| 11 | Evidence templates and audit trail ready | `NOT MET` |
| 12 | Acceptance authority formally appointed | `NOT MET` |
| 13 | B-18 status reviewed without treating planning as closure | `NOT MET` |
| 14 | Explicit Project Owner authorization for DC-07 | `NOT MET` |

### 11.2 Status vocabulary

| Status | Meaning |
|---|---|
| `DOCUMENTED` | A document exists; it is not evidence of execution or approval |
| `EVIDENCE PROVIDED` | Evidence exists; it has not necessarily been reviewed |
| `REVIEWED` | Independent review occurred; approval is not implied |
| `APPROVED` | The designated authority approved the specific item |
| `EXECUTION VERIFIED` | Execution was observed or independently verified |
| `NOT MET` | The condition is not satisfied |

No single status implies another. `DOCUMENTED` is not `APPROVED`; `REVIEWED` is not `ACCEPTED`; `EXECUTION VERIFIED` is not platform acceptance.

### 11.3 Entry decision

DC-07 remains **NOT READY** because every entry condition is `NOT MET`.

---

## 12. Platform scope and current repository evidence

| Platform | Repository evidence | Profile status | Current limitation |
|---|---|---|---|
| React + TypeScript + Tauri 2 | No application files found in current tree or available refs | `PLANNING ONLY — PRESENCE NOT PROVEN` | Cannot schedule platform test or acceptance as if built |
| Tkinter desktop UI | Python/Tkinter modules present | `EXISTING — ACCESSIBILITY EVIDENCE MISSING` | No accessibility-tree, AT, or conformance evidence |
| Future browser UI | No browser application present | `PLANNING ONLY — NOT IMPLEMENTED` | No browser/AT matrix or WCAG inventory prepared |

Platform-specific evidence separation is mandatory. Evidence from one platform is not proof for another. No cross-platform evidence credit is permitted.

---

## 13. Separation of duties and approval boundaries

### 13.1 Minimum separation

| Activity | May be performed by | May not be approved by |
|---|---|---|
| Test design | Accessibility Test Lead / test designer | The same person as sole approver |
| Test execution | Test Executor | The developer whose work is tested |
| Remediation | UI Engineering/Remediation Lead | The same person as independent reviewer |
| Independent review | Independent reviewer | The implementing developer or test executor |
| Evidence custody | Evidence Custodian | A person who can alter raw evidence without audit |
| Final platform acceptance | Acceptance Authority | The implementing developer or remediation owner |

### 13.2 Rules

- The person who performs remediation must not independently approve the remediation's accessibility evidence.
- The Acceptance Authority is not a substitute for independent review.
- The Project Owner may approve governance decisions and authorize a future DC-07 start, but this task does not request or grant that authorization.
- No role may silently bypass a mandatory criterion or a fail-closed rule.
- A conflict of interest must be disclosed and resolved before appointment.

---

## 14. Outstanding questions and deferred decisions

| Item | Status | Decision owner / authority | Required before |
|---|---|---|---|
| OD-38-01 retention periods | `PENDING OWNER DECISION` | PO | Evidence collection |
| OD-38-02 reviewer selection | `PENDING OWNER DECISION` | PO / AGA | DC-07 start |
| OD-38-03 acceptance authority model | `PENDING OWNER DECISION` | PO | DC-07 start |
| OD-38-04 mandatory gate set | `PENDING OWNER DECISION` | PO | DC-07 start |
| OD-38-05 G-04/G-05 structures | `PENDING OWNER DECISION` | PO / AGA | Platform test stage |
| OD-38-06 closure protocol | `PENDING OWNER DECISION` | PO | DC-07 start |
| Legal/contractual retention review | Not performed | Legal/contractual authority | Evidence collection |
| Privacy review | Not performed | Security/Privacy Owner | Evidence collection |
| Arabic/RTL reviewer appointment | No individual identified | PO / AGA | DC-07 start |
| Independent accessibility reviewer appointment | No individual identified | PO / AGA | DC-07 start |
| Acceptance authority appointment | No individual identified | PO / AGA | DC-07 start |
| Platform inventory | Not prepared | PEL | DC-07 start |
| AT combinations and versions | Not selected | ATL / PEL | DC-07 start |
| Evidence storage and access | Not established | EC / SPO | Evidence collection |
| Test environment and data rules | Not defined | ATL / SPO | DC-07 start |
| Defect severity procedure | Partial | AA / PO | DC-07 start |
| Regression thresholds | Not approved | ATL / AA | DC-07 start |
| Evidence templates | Not prepared | EC / AA | Evidence collection |
| G-04 criterion inventory | Not prepared | ATL / IAR | Browser test stage |
| G-05 Tkinter mapping | Not prepared | ATL / IAR | Tkinter test stage |
| B-18 | `OPEN` | AA after evidence | After execution and acceptance |
| DC-07 authorization | `NOT GRANTED` | PO | Any execution |
| React/Tauri presence | `NOT PROVEN` | PEL / PO | Before any React/Tauri stage |

---

## 15. Owner Decision Response Template

This template is intentionally blank. No approval is pre-filled.

### 15.1 Decision response

| Field | Owner response |
|---|---|
| Decision ID | `OD-38-__` |
| Decision | `APPROVE` / `APPROVE WITH AMENDMENTS` / `REJECT` / `DEFER` |
| Selected option | `A` / `B` / `C` / `D` |
| Amendments or conditions | |
| Rationale | |
| Effective date | |
| Owner name / signature | |
| Evidence reference | |
| Follow-up owner | |
| Reassessment date or trigger | |
| Explicit acknowledgement that this decision does not authorize DC-07, implementation, conformance, or acceptance | |

### 15.2 Decision-by-decision response sheet

| Decision ID | Approve | Approve with amendments | Reject | Defer | Selected option | Conditions / amendments | Owner signature | Date |
|---|---|---|---|---|---|---|---|---|
| OD-38-01 | ☐ | ☐ | ☐ | ☐ | | | | |
| OD-38-02 | ☐ | ☐ | ☐ | ☐ | | | | |
| OD-38-03 | ☐ | ☐ | ☐ | ☐ | | | | |
| OD-38-04 | ☐ | ☐ | ☐ | ☐ | | | | |
| OD-38-05 | ☐ | ☐ | ☐ | ☐ | | | | |
| OD-38-06 | ☐ | ☐ | ☐ | ☐ | | | | |

### 15.3 Required owner statement

A valid response must state:

> I understand that approval of this governance decision does not authorize DC-07 execution, accessibility testing, implementation, platform conformance, or platform acceptance.

No response is valid without the owner’s explicit selection and signature.

---

## 16. Validation and non-authorization

### 16.1 Validation

- All six Owner Decisions present: `OD-38-01` through `OD-38-06`.
- All mandatory pre-DC-07 gaps listed: G-03, G-06, G-07, G-08, G-09, G-10, G-11, G-12, G-13, G-14, G-16, plus G-15 appointment.
- G-04 and G-05 distinguished from pre-DC-07 execution gates: yes.
- G-15 treated as mandatory before DC-07: yes.
- Retention proposal remains unapproved until owner approval: yes.
- Reviewer rubrics remain proposals until approved: yes.
- No individual invented or nominated: yes.
- Closure protocol requires evidence and approval: yes.
- B-18 remains `OPEN`: yes.
- DC-07 remains `EXECUTION NOT STARTED`: yes.
- DA-08 and P-15 statuses unchanged: yes.
- P-13 remains historical and unrecovered: yes.
- Platform-specific evidence separation preserved: yes.

### 16.2 Non-authorization

This package does not authorize:

- DC-07 execution.
- Accessibility, AT, WCAG, keyboard, screen-reader, Arabic/RTL, or platform-conformance testing.
- UI implementation or remediation.
- Application code, test code, schema, contract, configuration, dependency, or build-file changes.
- Identity, authorization, ownership, security-boundary, or service-behavior changes.
- Production database or user-data access.
- Backup or preservation-archive changes.
- Software installation, tool download, VM creation, or ISO download.
- Git history or remote operations, including commit, merge, push, pull, reset, rebase, checkout, branch creation, or PR operations.

**Final status:** `OWNER DECISION PACKAGE PREPARED — OWNER APPROVAL PENDING — DC-07 NOT READY — EXECUTION NOT AUTHORIZED`
