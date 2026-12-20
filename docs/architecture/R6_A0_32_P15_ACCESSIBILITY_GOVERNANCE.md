# R6-A0.32 — P-15 Platform Accessibility and Localization Governance

## 1. Decision

**P-15 — Platform Accessibility and Localization Governance**

**Owner decision:** **APPROVED — L1 DESIGN / POLICY ONLY.**

**Approval provenance:** explicit owner approval of P-15 as a new independent decision. Approval date not specified; no approval date was invented.

**P-13 relationship:** P-13 remains a historical cross-reference only. Its original decision text and provenance were not recovered. P-15 is not recovered P-13, does not claim historical equivalence, and does not reinterpret P-13. Any `APPROVED` status shown for P-13 in the traceability matrix refers only to the available historical cross-reference record; it does not establish the original decision text, scope, wording, or approval date.

**DA-08 relationship:** P-15 remains independent. DA-08 is separately **APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY**; that approval does not authorize DC-07, implementation, platform conformance, or platform acceptance. DC-07 remains `EXECUTION NOT STARTED`; evidence `MISSING`; acceptance `NOT ASSESSED`; B-18 `OPEN`.

## 2. Identifier validation

**Finding:** the current P-series ends at P-14. `P-15` and `P-16` were not found in the current working tree or in the 17 locally available commits.

**Limitation:** the repository is a shallow clone. Global identifier uniqueness across the complete history or an authoritative external decision registry cannot be verified from this checkout.

**Registration status:** P-15 is approved as a new identifier with this disclosed registration limitation. It is not silently reassigned.

## 3. Platform scope

P-15 applies to all project UI platforms. Each platform has its own acceptance profile and evidence set:

1. React + Tauri.
2. Tkinter.
3. Any future browser-based UI formally added to project scope.

Evidence from one platform is not proof of conformance for another.

## 4. Browser scope

- For browser-based interfaces, WCAG 2.2 Level A and Level AA are the applicable accessibility requirements.
- Future browser-based interfaces are included when formally added to project scope.
- React + Tauri and Tkinter retain separate desktop acceptance profiles.
- WCAG is not claimed as a complete direct acceptance standard for every desktop-specific behavior.

**Criterion inventory status:** `POLICY REQUIREMENT APPROVED — CRITERION INVENTORY NOT PREPARED`.

P-15 approves the requirement to prepare and classify a complete WCAG 2.2 Level A and AA criterion inventory. The criterion-level inventory itself is future work. No criterion classifications, test results, evidence, or pass/fail statuses have been created or claimed.

## 5. Tkinter accessibility mapping

A documented mapping matrix is required for every relevant WCAG criterion, containing:

- Criterion identifier and description.
- Tkinter applicability.
- Equivalent desktop accessibility requirement where direct WCAG applicability is unsuitable.
- Technical rationale.
- Test method.
- Required evidence.
- Reviewer.
- Approval authority.
- Approval date.
- Reassessment trigger or date.

An N/A classification is not an automatic exemption.

## 6. N/A approval policy

Every N/A classification must include:

- Criterion identifier.
- Platform and platform version.
- Specific technical rationale.
- Supporting evidence.
- Reviewer identity.
- Approval authority.
- Approval date.
- Reassessment date or trigger.
- Auditable change history.

An N/A classification is not effective until all required information is present and the designated authority has approved it. Missing evidence is not N/A.

## 7. Multi-dimensional status model

Ambiguous single-state descriptions such as `Plan only` are replaced by independent dimensions.

### Decision

- `PROPOSED`
- `UNDER REVIEW`
- `APPROVED`
- `REJECTED`
- `DEFERRED`

### Plan

- `NOT PREPARED`
- `PLAN PREPARED`

### Execution

- `NOT STARTED`
- `IN PROGRESS`
- `COMPLETED`

### Evidence

- `MISSING`
- `PARTIAL`
- `COMPLETE`

### Acceptance

- `NOT ASSESSED`
- `ACCEPTED`
- `REJECTED`
- `CONDITIONALLY ACCEPTED`

### Blocker

- `OPEN`
- `RESOLVED`
- `DEFERRED`

These dimensions remain independent. Execution completion does not prove acceptance. Complete evidence does not automatically prove conformance. A prepared plan does not mean execution has started. An approved policy does not mean the product has passed accessibility assessment.

## 7A. Conditional acceptance guardrail

`CONDITIONALLY ACCEPTED` is part of the status vocabulary, but it is **not currently in effect for DA-08 or DC-07**.

`CONDITIONALLY ACCEPTED`:

- Cannot override a failed mandatory criterion.
- Cannot replace missing evidence.
- Cannot convert an unexecuted test into a pass.
- Cannot be used to claim WCAG conformance.
- Cannot bypass the fail-closed acceptance rules in §11.
- Cannot be used to treat owner acceptance of residual risk as accessibility conformance.

Any future exception or conditional-acceptance mechanism requires a separately defined, reviewed, and approved governance policy. No such mechanism is approved by this document.

## 8. Assistive technology coverage

A risk-based assistive-technology coverage methodology with mandatory human review is required.

- Identify applicable assistive-technology categories per platform.
- Evaluate screen-reader interaction, keyboard-only operation, zoom/magnification, contrast settings, and other applicable interaction modes.
- Record tool names, versions, configurations, platform versions, and test environments before DC-07 execution.
- Human review is required in addition to automated checks.
- Results must be reproducible and evidence retained.

Specific tool/version combinations are not mandated in advance. Exact combinations must be selected before DC-07 execution.

## 8A. Keyboard and focus management

Keyboard operability and focus management are mandatory policy requirements for every platform.

- **Keyboard operability:** every interactive control and navigation path must be operable by keyboard alone, without requiring a pointing device.
- **Logical and predictable focus order:** focus order must follow the visual and reading order, and must remain stable across rerenders and route/screen changes.
- **Visible focus indication:** every keyboard-focusable control must show a visible focus indicator with sufficient contrast.
- **Focus not obscured:** focused controls must not be hidden behind sticky headers, footers, overlays, or other content.
- **Keyboard trap vs modal focus containment:** an unintended keyboard trap — focus entering a control or region and being unable to leave it by keyboard — is prohibited. Modal focus containment is intentional and temporary: while a modal dialog is open, focus may be constrained to that dialog, but it must remain keyboard-navigable, provide a keyboard-operable close path, and restore focus on close. Containment is not a trap.
- **Escape behavior:** Escape must dismiss a dialog, overlay, menu, or popup where platform conventions provide it, without silently losing user data. If Escape cannot close a surface, a documented keyboard-operable alternative must be provided.
- **Skip navigation:** where repeated navigation blocks precede the main content, a keyboard-operable skip mechanism must be available.
- **Route and screen-change focus:** after a route change, screen change, or major dynamic update, focus must move to a logical heading or control and be positioned predictably; focus must not remain on a removed or hidden element.
- **Dialogs and overlays:** opening a dialog or overlay must move focus into it, keep focus within it while modal, and provide a keyboard-operable close path.
- **Focus restoration:** closing a dialog or overlay must restore focus to the control that opened it, or to a documented logical fallback.
- **Navigation and interactive controls:** menus, tabs, composite widgets, tables, forms, and custom controls must expose keyboard behavior appropriate to their role.
- **Platform-specific assessment:** React/Tauri, Tkinter, and any future browser-based UI each require separate keyboard and focus assessment and evidence. Evidence from one platform is not proof for another.

This section states policy requirements only. It does not assert that keyboard testing, focus testing, or platform assessment has been executed.

## 8B. Accessibility coverage framework

The required accessibility coverage framework is:

| Area | Required coverage | Platform applicability |
|---|---|---|
| Responsive behavior | Layout remains usable across supported window sizes and orientations without loss of content or function. | React/Tauri, Tkinter, future browser UI |
| Zoom and reflow | Content remains readable and operable under supported zoom/reflow settings. | React/Tauri, future browser UI; documented desktop equivalent for Tkinter |
| Keyboard-only operation | All interactive functions and navigation are operable by keyboard alone. | All platforms |
| Focus order and visibility | Logical focus order, visible focus indication, focus not obscured, and focus restoration. | All platforms |
| Screen-reader compatibility | Names, roles, states, values, and live changes are exposed to assistive technology. | All platforms, with platform-specific AT assessment |
| Semantic structure and accessible names | Headings, landmarks, lists, tables, forms, dialogs, and controls expose appropriate semantics and accessible names. | React/Tauri, future browser UI; documented desktop equivalent for Tkinter |
| Arabic RTL behavior | Arabic layout, navigation, text flow, punctuation, numbers, and bidirectional content are usable and correctly ordered. | All platforms |
| English LTR behavior | English layout and text flow remain correct alongside Arabic and mixed content. | All platforms |
| Bidirectional text handling | Mixed Arabic/English text, numbers, punctuation, and embedded identifiers render and read correctly. | All platforms |
| Dialogs, overlays, and dynamic content | Focus management, announcements, keyboard access, and state changes remain accessible. | All platforms |
| Platform-specific native accessibility behavior | Native controls, accessibility APIs, high-contrast settings, and OS assistive technologies are assessed per platform. | React/Tauri, Tkinter, future browser UI |

Coverage must be defined and evidenced separately for each platform. This framework is a governance requirement only; it does not execute tests, create evidence, or claim conformance.

## 9. Arabic and RTL review

An independent qualified Arabic-language and RTL reviewer is required.

Qualification criteria include the ability to evaluate:

- Arabic UI comprehension and interaction.
- RTL navigation and layout behavior.
- Mixed Arabic/English text.
- Numbers, punctuation, and bidirectional text.
- Forms, tables, lists, dialogs, and navigation.
- Platform-specific interaction behavior.

The reviewer must be independent of the implementation being reviewed. The actual reviewer must be identified before DC-07 execution. Navigation alignment alone is never proof of complete RTL support.

## 10. Evidence governance

Structured, auditable evidence must contain, as applicable:

- Platform and application version.
- Operating-system version.
- Tool and version.
- Tool configuration.
- Test steps and reproducibility instructions.
- Pass and fail results.
- Screenshots, recordings, or reports when appropriate.
- Executor and reviewer identities.
- Test and review dates.
- Remediation and retest history.

Failure evidence and historical results are preserved. Failed evidence is not silently replaced with later passing evidence. Access control, retention, and deletion principles are required; the exact retention period must be established before evidence collection.

## 11. Residual risk and exceptions

Interim policy is fail-closed:

- Failure of a mandatory accessibility criterion prevents acceptance.
- Missing evidence is not a pass.
- Owner risk acceptance does not establish WCAG conformance.
- No implicit accessibility exceptions are permitted.
- No conditional acceptance is permitted merely because a future remediation plan exists.
- Any exception requires a separately documented policy, explicit justification, review, and approval.

No exception mechanism is approved by this document. Detailed residual-risk policy remains a separate governance deliverable.

## 12. Separation of execution and acceptance

- Developers implement remediation.
- Test personnel execute tests and collect evidence.
- An independent reviewer examines the evidence.
- The designated acceptance authority issues the final acceptance decision.

Developers must not independently approve their own implementation. The actual DC-07 acceptance authority must be identified before DC-07 acceptance. Owner authority does not override technical requirements or independent review.

## 13. Regression policy

- Any regression in a previously accepted mandatory criterion invalidates the affected acceptance.
- Changes affecting RTL, keyboard operation, or assistive technology require retesting of affected areas.
- Material changes require broader reassessment.
- Detailed regression thresholds and the reference test suite must be established before DC-07.
- Aggregate scores must never conceal a mandatory criterion failure.

## 14. DC-07 and B-18

- DA-08: `APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY`; plan `PLAN PREPARED`; execution `NOT STARTED`; evidence `MISSING`; acceptance `NOT ASSESSED`; implementation `NOT GRANTED`.
- DC-07: `EXECUTION NOT STARTED`.
- Evidence: `MISSING`.
- Acceptance: `NOT ASSESSED`.
- B-18: `OPEN`.

No accessibility or RTL/LTR tests are authorized by P-15. No WCAG conformance, desktop accessibility acceptance, or Windows verification is claimed.

## 15. What P-15 does not authorize

- No application or source-code implementation.
- No React/Tauri implementation.
- No Tkinter code change.
- No test execution.
- No accessibility acceptance.
- No WCAG conformance claim.
- No B-18 closure.
- No change to DA-01/DA-02/DA-03/DA-04/DA-05/DA-06/DA-07/DA-10.
- No change to identity, ownership, authorization, or security boundaries.
- No Git history or branch operation.

## 16. Status

**P-15 APPROVED — L1 DESIGN / POLICY ONLY. P-13 REMAINS HISTORICAL. DA-08 APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY; PLAN PREPARED; EXECUTION NOT STARTED; EVIDENCE MISSING; ACCEPTANCE NOT ASSESSED; IMPLEMENTATION NOT GRANTED. DC-07 NOT STARTED. B-18 OPEN. NO IMPLEMENTATION OR ACCESSIBILITY ACCEPTANCE AUTHORIZED.**
