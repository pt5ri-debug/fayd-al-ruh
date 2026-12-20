# R6-A0.36 — Accessibility Execution Readiness & Evidence Planning

**Document type:** Planning artifact — review and planning only.

**Document date:** 2026-12-18 (review date; not an approval date).

**Status:** `READINESS PLAN PREPARED — EXECUTION NOT AUTHORIZED`

---

## 1. Executive summary

This document prepares the execution-readiness requirements for the already-approved DA-08 accessibility governance plan. It does not execute DC-07, run accessibility tests, perform assistive-technology (AT) compatibility testing, implement UI changes, install tools, create test environments, or claim platform conformance.

DA-08 remains:

`APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY`

P-15 remains:

`APPROVED — L1 DESIGN / POLICY ONLY`

DC-07 remains:

`EXECUTION NOT STARTED`

The readiness conclusion is:

**NOT READY TO START DC-07.**

Two governance prerequisites are documented and traceable: DA-08 approval and the P-15 policy. The execution-critical prerequisites are not yet satisfied: platform and runtime baselines are not pinned, the WCAG criterion inventory is not prepared, the Tkinter desktop-equivalent mapping is not prepared, AT combinations are not selected, the independent Arabic/RTL reviewer is not identified, evidence storage and retention are not approved, the acceptance authority is not identified, and the regression and residual-risk policies are not approved.

No tool combination is represented as verified. No reviewer is nominated. No retention duration is represented as approved. No WCAG conformance or platform acceptance is claimed.

---

## 2. Scope and exclusions

### 2.1 In scope

- A separate AT readiness matrix for React + TypeScript + Tauri 2.
- A separate desktop accessibility assessment profile for the Tkinter transitional UI.
- A separate browser acceptance profile for the future browser UI.
- A risk-based AT combination selection framework.
- Objective qualification requirements for an independent Arabic/RTL reviewer.
- An evidence-retention and protection plan.
- A RACI-style responsibility matrix with separation-of-duties rules.
- A testable, evidence-oriented DC-07 entry readiness checklist.
- Fail-closed acceptance rules.
- Open decisions, dependencies, and an explicit owner-authorization boundary.

### 2.2 Out of scope and prohibited in this task

- Starting DC-07.
- Running accessibility tests, AT compatibility tests, manual accessibility evaluations, or WCAG audits.
- Implementing or changing UI, application code, test code, schemas, contracts, configuration, dependencies, or build files.
- Modifying identity, authorization, ownership, or security boundaries.
- Changing databases, production data, backup archives, or preservation artifacts.
- Installing software, downloading tools, creating virtual machines, or creating ISO images.
- Any Git history or remote operation: commit, merge, push, pull, reset, rebase, checkout, branch creation, or PR operation.
- Nominating an individual reviewer.
- Inventing a legal retention obligation.
- Claiming WCAG conformance, AT compatibility, platform conformance, or platform acceptance.

---

## 3. Baseline and source references

### 3.1 Repository baseline at the start of this task

| Item | Observed value |
|---|---|
| Branch | `main` |
| HEAD | `0ed02383f1676906327fa7bd6979b89a3a0ed20b` |
| `origin/main` | `0ed02383f1676906327fa7bd6979b89a3a0ed20b` |
| Shallow clone | `true` |
| Staged files | none |
| Modified files | none |
| Untracked files | none |
| Working tree | clean |

The baseline was clean. No existing modification or untracked file required preservation at the start. The R6-A0.35 approval integration is present in `HEAD`.

### 3.2 Governing and supporting sources inspected

| Source | Relevant content |
|---|---|
| `docs/architecture/R6_A0_32_P15_ACCESSIBILITY_GOVERNANCE.md` | P-15 platform scope (§3), browser scope (§4), Tkinter mapping (§5), N/A policy (§6), multi-dimensional status model (§7), AT coverage (§8), keyboard/focus (§8A), coverage framework (§8B), Arabic/RTL review (§9), evidence governance (§10), residual risk (§11), separation of execution and acceptance (§12), regression policy (§13), DC-07/B-18 status (§14), prohibitions (§15), final status (§16). |
| `docs/architecture/R6_A0_32_DA08_RECONCILIATION.md` | AM-1 criterion inventory (§3), AM-2 N/A (§4), AM-3 RTL/LTR (§5), AM-4 keyboard (§6), AM-5 AT review (§7), AM-6 layered evidence (§8), AM-7 failures/acceptance (§9), AM-8 separation (§10), AM-9 owner selections and deferrals (§11), DA-08 readiness (§12), non-authorizations (§13), seven owner constraints (§14), final status (§15). |
| `docs/architecture/R6_A0_35_DA08_APPROVAL_INTEGRATION.md` | DA-08 owner approval, seven constraints, status invariants, deferred operational choices, fail-closed rules, final status. |
| `docs/architecture/R6_A0_17_OWNER_APPROVAL_PACKAGE.md` | DA-08 approval record and constraints. |
| `docs/architecture/R6_A0_17_AUTHORIZATION_BOUNDARIES.md` | L1/L2/L3 separation; L1 does not approve code, tests, security controls, blockers, production, Tkinter retirement, or Git operations (lines 5–26). |
| `docs/architecture/R6_A0_17_B01_B20_BLOCKER_REFERENCE.md` | B-18 `OPEN`; B-18 requires executed tests and native review (lines 36, 97); DA-08 cross-reference confirms no blocker closure (lines 112–122). |
| `docs/architecture/README.md` | Architecture index and R6-A0.35 entry (lines 141–145). |
| `.github/workflows/ci.yml` | CI baseline: `ubuntu-latest`; Python 3.12 and 3.13; Xvfb for Tk tests (lines 11–48); portable matrix `ubuntu-latest`, `windows-latest`, `macos-latest` (lines 78–90). |
| `pyproject.toml` | `requires-python = ">=3.12"` (line 11). |
| `gui/layout_direction.py` | Reading-direction preference; explicitly not a full mirroring of every dialog (lines 16–19); `side_for`/`default_alignment` (lines 52–59). |
| `gui/app.py` | Reading-direction toggle and rebuild (lines 1368–1396); direction used for navigation side and default alignment (lines 2235–2255). |
| `gui/window_controls.py` | Escape closes a dialog; main window is a Tk root and is left to its own shortcuts (lines 611–618). |
| Repository search | No React/Tauri implementation was found in this checkout: no Tauri files, and no `package.json` outside `.pytest-tmp` fixtures. No UIA/MSAA/AT-SPI/Narrator/NVDA/VoiceOver/Orca integration evidence was found in application code. |

### 3.3 Verified facts, assumptions, and unresolved facts

**Verified in this checkout**

- The current application UI is Python/Tkinter; 40 GUI/CLI/AI modules import Tkinter.
- The repository requires Python `>=3.12`; CI tests Python 3.12 and 3.13.
- CI uses GitHub-hosted `ubuntu-latest`, `windows-latest`, and `macos-latest`; exact runner image versions are not pinned in the workflow.
- No React, TypeScript, or Tauri 2 application files are present in this checkout.
- The reading-direction preference is partial: it moves navigation and default alignment, and explicitly does not mirror every dialog.
- Escape closes dialogs; the main window leaves Escape to its own shortcuts.
- No accessibility-tree, AT-compatibility, screen-reader, Arabic/RTL review, or platform-conformance evidence exists in the repository.
- B-18 is `OPEN`; DC-07 is `EXECUTION NOT STARTED`.

**Assumptions requiring verification**

- A future React + TypeScript + Tauri 2 build will use the platform webview: WebView2 on Windows, WKWebView on macOS, and WebKitGTK on Linux. This is a Tauri platform assumption, not a repository-verified fact.
- A future browser UI will be a separate deployable surface with its own browser/AT matrix. This is approved scope, not an implemented surface.

**Unresolved**

- Exact supported Windows, macOS, and Linux versions.
- Exact WebView2, WKWebView, and WebKitGTK versions.
- Exact Tk/Tcl version used by each supported build.
- Exact AT products and versions.
- Exact browser versions and browser/AT combinations.
- Identity and qualifications of the independent Arabic/RTL reviewer.
- Identity of the independent accessibility reviewer.
- Identity of the acceptance authority.
- Evidence-retention duration.
- Residual-risk policy.
- Regression thresholds and reference test suite.
- Evidence storage location and access-control implementation.
- Test environment and test-data handling rules.
- Defect severity and mandatory-failure handling details.

---

## 4. Platform-specific AT readiness matrices

Each platform has its own assessment profile and evidence set. Evidence from one platform is not proof for another.

Tool product names below are candidate classes only. Their presence is not evidence that they are installed, supported, or compatible, and no version is proposed unless a reliable baseline exists.

### 4.1 React + TypeScript + Tauri 2

**Readiness status:** `PROFILE PROPOSED — PLATFORM NOT PRESENT IN THIS CHECKOUT — AT SELECTION UNRESOLVED`

| Area | Required coverage | Candidate method / tool class | Version rule | OS / platform | Test purpose | Limitations | Required human verification | Evidence to retain | Status |
|---|---|---|---|---|---|---|---|---|---|
| Keyboard-only operation | Every interactive control and navigation path operable without a pointing device; logical focus order; visible focus; no unintended traps; modal containment; Escape; skip navigation; route/screen-change focus | Manual keyboard-only test procedure; OS keyboard settings | No tool version; record OS and runtime version | Windows, macOS, Linux | Prove complete keyboard operation and focus behavior | Manual; depends on tester discipline and platform conventions | Independent keyboard/focus review | Test script, step log, screenshots/recordings, defect records | `PROPOSED — UNVERIFIED` |
| Screen-reader compatibility | Names, roles, states, values, relationships, and live changes exposed to AT | Candidate screen readers: NVDA (Windows), VoiceOver (macOS), Orca (Linux) | `SELECTION REQUIRED`; no version pinned by repository evidence | Windows, macOS, Linux | Prove screen-reader access to the accessibility tree and dynamic updates | Screen-reader behavior varies by browser/webview and AT version; no compatibility claim without execution | Independent screen-reader review | AT product/version, OS version, runtime version, verbatim announcements, recordings, defect records | `PROPOSED — UNVERIFIED` |
| Browser accessibility tree and semantic inspection | Headings, landmarks, lists, tables, forms, dialogs, names, roles, states, and relationships | Candidate inspectors: Chromium DevTools Accessibility pane; Firefox Accessibility Inspector | Browser-version-bound; `SELECTION REQUIRED` | Windows, macOS, Linux | Inspect semantic exposure and accessibility-tree structure | Inspector output is not proof of AT behavior; webview inspection may differ from browser inspection | Independent semantic review | Accessibility-tree snapshots, DOM/ARIA inspection notes, screenshots | `PROPOSED — UNVERIFIED` |
| Focus order, visibility, restoration, and modal behavior | Predictable order; visible focus; focus not obscured; dialog entry/containment/restoration; Escape; route focus | Manual focus walkthrough; browser focus inspection | No tool version; record runtime version | Windows, macOS, Linux | Prove focus behavior across routes, dialogs, overlays, and dynamic content | Manual; custom widgets can diverge from native semantics | Independent focus review | Focus-order map, step log, screenshots/recordings, defect records | `PROPOSED — UNVERIFIED` |
| Zoom, magnification, contrast, and reflow | Usable at supported zoom; no loss of content/function; contrast settings; reflow at narrow widths | OS zoom/magnification; browser zoom; forced-colors/high-contrast mode; manual reflow | Record OS/browser/runtime versions | Windows, macOS, Linux | Prove readability and operability under zoom, contrast, and reflow | Tool settings vary; webview zoom behavior may differ from browser zoom | Independent visual/operability review | Settings, screenshots at each zoom/contrast level, reflow measurements | `PROPOSED — UNVERIFIED` |
| Dynamic content and announcements | Live changes announced appropriately; no excessive or missing announcements; status/error messaging | Screen reader + manual interaction | AT/browser/runtime versions required | Windows, macOS, Linux | Prove dynamic content is perceivable and not disruptive | Announcement behavior is AT- and browser-specific; tool output alone is insufficient | Independent screen-reader review | Announcement transcripts, recordings, defect records | `PROPOSED — UNVERIFIED` |
| Arabic RTL, English LTR, and bidirectional text | Correct layout, navigation, text flow, punctuation, numbers, embedded identifiers, and mixed content | Manual Arabic/RTL review; Unicode bidi inspection; visual inspection | No tool version; record platform/runtime | Windows, macOS, Linux | Prove Arabic RTL and mixed Arabic/English behavior | Navigation alignment alone is not proof; bidi behavior depends on webview and text rendering | Independent Arabic/RTL reviewer | RTL/LTR test scripts, mixed-content samples, screenshots/recordings, reviewer findings | `PROPOSED — UNVERIFIED` |
| Native desktop accessibility integration | Native window/control exposure, OS accessibility APIs, high-contrast integration, native dialogs | Platform accessibility APIs: Windows UIA/WebView2, macOS accessibility, Linux AT-SPI/WebKitGTK | API/runtime versions required | Windows, macOS, Linux | Prove the desktop shell and webview expose usable native accessibility information | Tauri webview and native shell behavior must be verified per OS; no repository evidence exists | Independent desktop accessibility review | OS/API versions, accessibility-tree dumps, AT results, screenshots/recordings | `PROPOSED — UNVERIFIED` |

**Notes**

- No React/Tauri build exists in this checkout, so this matrix is a planning profile only.
- Candidate product names are not compatibility claims. Every entry remains `PROPOSED — UNVERIFIED` until a selection record, execution record, and evidence review exist.
- Exact OS, webview, browser, and AT versions remain unresolved.

### 4.2 Tkinter transitional UI

**Readiness status:** `PROFILE PROPOSED — CURRENT TKINTER UI EXISTS — ACCESSIBILITY EVIDENCE MISSING`

| Area | Required coverage | Candidate method / tool class | Version rule | OS / platform | Test purpose | Limitations | Required human verification | Evidence to retain | Status |
|---|---|---|---|---|---|---|---|---|---|
| Keyboard-only operation | All interactive controls and navigation operable by keyboard; logical focus order; visible focus; no unintended traps; Escape where applicable | Manual keyboard-only procedure | No tool version; record Python/Tk/Tcl and OS versions | Windows, macOS, Linux | Prove keyboard operation of the transitional UI | Tk focus traversal and custom Canvas controls need widget-by-widget verification | Independent keyboard/focus review | Test script, step log, screenshots/recordings, defect records | `PROPOSED — UNVERIFIED` |
| Focus behavior | Predictable focus entry, traversal, restoration, and dialog behavior | Manual focus walkthrough | Record Tk/Tcl and OS versions | Windows, macOS, Linux | Prove focus behavior across windows, dialogs, lists, and custom controls | Tk has no DOM; focus behavior is widget- and platform-dependent | Independent focus review | Focus-order map, step log, screenshots/recordings | `PROPOSED — UNVERIFIED` |
| Screen-reader accessibility | Names, roles, states, values, and changes exposed to AT | Candidate screen readers: Windows Narrator/NVDA; macOS VoiceOver; Linux Orca | `SELECTION REQUIRED`; no version pinned | Windows, macOS, Linux | Determine whether Tk widgets expose usable accessibility information | Tkinter accessibility exposure depends on Tcl/Tk build and platform; no repository evidence of UIA/MSAA/AT-SPI integration | Independent screen-reader review | AT product/version, OS version, Tk/Tcl version, verbatim announcements, recordings | `PROPOSED — UNVERIFIED` |
| Native Windows accessibility integration | Windows UIA/MSAA exposure, native control behavior, high-contrast integration | Windows accessibility APIs; manual inspection | Windows and Tk/Tcl versions required | Windows | Prove the Windows desktop build exposes usable native accessibility information | No repository evidence of explicit UIA/MSAA integration; Tk may expose limited information | Independent Windows accessibility review | UIA/MSAA inspection output, AT results, screenshots/recordings | `PROPOSED — UNVERIFIED` |
| Zoom and high-contrast behavior | Readable and operable under OS scaling, Tk scaling, and high-contrast themes | OS display scaling; Tk scaling; Windows high-contrast mode | Record OS/Tk versions | Windows, macOS, Linux | Prove readability and operability under zoom and contrast settings | Tk scaling and theme colors may not follow OS high-contrast settings consistently | Independent visual/operability review | Settings, screenshots at each level, defect records | `PROPOSED — UNVERIFIED` |
| RTL/LTR behavior | Arabic RTL and English LTR layout, navigation, text flow, mixed content | Manual Arabic/RTL review; repository direction preference | Record platform/Tk version | Windows, macOS, Linux | Prove RTL/LTR behavior of the transitional UI | The repository preference moves navigation and default alignment; it explicitly does not mirror every dialog | Independent Arabic/RTL reviewer | RTL/LTR scripts, mixed-content samples, screenshots/recordings, reviewer findings | `PROPOSED — UNVERIFIED` |
| Widget-specific assessment | Menus, lists, tables, forms, dialogs, custom Canvas controls, text widgets, scroll regions | Widget inventory + manual assessment | Record widget/Tk versions | Windows, macOS, Linux | Identify widget-specific accessibility gaps and test methods | No complete widget inventory or accessibility mapping exists | Independent widget-level review | Widget inventory, per-widget test records, defect records | `PROPOSED — UNVERIFIED` |
| Desktop-equivalent mapping for applicable WCAG criteria | Documented mapping of each relevant WCAG criterion to a desktop requirement, test method, evidence, reviewer, and approval | Criterion-by-criterion mapping matrix | WCAG 2.2 A/AA reference; platform/Tk versions | Windows, macOS, Linux | Provide a defensible desktop-equivalent requirement where direct WCAG applicability is unsuitable | Mapping does not exist yet; N/A is not an exemption | Independent accessibility review | Mapping matrix, rationale, evidence references, approvals | `PROPOSED — UNVERIFIED` |

**Observed repository evidence — not an accessibility assessment**

- `gui/layout_direction.py` documents that the preference is not a full mirroring of every dialog (lines 16–19) and provides only navigation-side and default-alignment helpers (lines 52–59).
- `gui/app.py` implements the direction toggle and rebuild (lines 1368–1396) and uses the direction for navigation side and default alignment (lines 2235–2255).
- `gui/window_controls.py` binds Escape to close a dialog (lines 611–618); the main window is a Tk root and is left to its own shortcuts.
- No UIA/MSAA/AT-SPI/Narrator/NVDA/VoiceOver/Orca integration evidence was found in application code.

**Explicitly unsupported or unverified areas**

- Screen-reader name/role/state/value exposure for Tk widgets.
- Native Windows UIA/MSAA integration.
- Full RTL mirroring of every dialog.
- High-contrast color mapping across all themes and widgets.
- Widget-specific keyboard and focus behavior across all dialogs.
- Desktop-equivalent WCAG mapping.
- Any claim that browser-oriented tools or results apply to Tkinter.

### 4.3 Future browser UI

**Readiness status:** `PROFILE PROPOSED — FUTURE SCOPE — NOT IMPLEMENTED OR TESTED`

The approved browser requirement is:

`WCAG 2.2 Level A and Level AA`

Candidate browser/AT combinations to select before DC-07:

| Candidate combination | Platform | Test purpose | Version rule | Status |
|---|---|---|---|---|
| Chromium-based browser + NVDA | Windows | Keyboard, screen reader, accessibility tree, dynamic content, zoom/reflow | Browser, OS, and NVDA versions must be selected and recorded | `PROPOSED — UNVERIFIED` |
| Firefox + NVDA | Windows | Cross-browser screen-reader and semantic behavior | Browser, OS, and NVDA versions must be selected and recorded | `PROPOSED — UNVERIFIED` |
| Safari + VoiceOver | `macOS` | Native macOS browser/AT behavior | macOS, Safari, and VoiceOver versions must be selected and recorded | `PROPOSED — UNVERIFIED` |
| Chromium-based browser + Orca | Linux | Linux browser/AT behavior | Distribution, browser, and Orca versions must be selected and recorded | `PROPOSED — UNVERIFIED` |
| Keyboard-only, no AT | All browser platforms | Keyboard operation, focus, dialogs, route focus | Browser and OS versions must be recorded | `PROPOSED — UNVERIFIED` |

**Notes**

- No browser UI exists in this checkout.
- Candidate combinations are planning options, not verified compatibility.
- Exact browser and AT versions remain unresolved.
- WCAG 2.2 A/AA is the approved target; no conformance claim is made.

---

## 5. AT combination selection framework

### 5.1 Selection states

| State | Meaning | Required evidence |
|---|---|---|
| `PROPOSED CANDIDATE` | A possible platform/AT/browser combination for consideration | Name, platform class, purpose, known limitations |
| `SELECTED FOR FUTURE EXECUTION` | Approved for a future test plan, not yet executed | Selection record, owner, approval authority, version rule, rationale |
| `COMPATIBILITY VERIFIED` | A specific combination has been executed and the result recorded | Execution record, exact versions, test script, raw results, reviewer sign-off |
| `TEST EXECUTED` | The test was run; this does not by itself prove conformance | Raw results, environment record, executor identity, date |
| `EVIDENCE REVIEWED` | Independent reviewer examined the evidence and recorded findings | Review record, findings, defects, reviewer identity, date |
| `ACCEPTED` | The designated acceptance authority accepted the result under the approved policy | Acceptance record, authority identity, scope, date, evidence references |

No state beyond `PROPOSED CANDIDATE` is claimed in this document.

### 5.2 Selection fields

Every selected combination must record:

- Platform and version.
- Operating-system version.
- AT product and version.
- Browser/runtime version where applicable.
- Language and direction (Arabic RTL, English LTR, mixed).
- Test purpose.
- User interaction patterns covered.
- Known limitations.
- Required independent human review.
- Evidence artifacts.
- Selection owner.
- Approval authority.
- Selection state.
- Reassessment trigger.

### 5.3 Proposed risk-based scoring

The following weights are **proposed** and require owner approval before use:

| Factor | Proposed weight | Rationale |
|---|---:|---|
| Platform/AT prevalence | 20% | Cover the combinations users are most likely to rely on |
| Arabic/RTL coverage | 20% | The project is Arabic-first; RTL and bidi are high-risk |
| Interaction criticality | 20% | Prioritize authentication, navigation, forms, dialogs, and data views |
| Tool maturity and documentation | 15% | Prefer tools with stable, documented behavior |
| Evidence availability and reproducibility | 15% | Prefer combinations that produce reviewable evidence |
| Independence and conflict risk | 10% | Preserve independent review |

Selection tiers:

- **Tier 1 — mandatory:** keyboard-only, primary screen reader per supported OS, Arabic RTL, English LTR, zoom/reflow, high contrast.
- **Tier 2 — risk-based:** secondary browsers, secondary screen readers, magnification, dynamic-content announcements.
- **Tier 3 — exploratory:** additional AT products or uncommon configurations, only with a documented rationale.

### 5.4 Selection governance

- The selection owner and approval authority are **unresolved**.
- No combination may be described as verified or accepted without an execution record and reviewed evidence.
- A tool’s common use is not evidence of compatibility.
- A vendor statement is not project evidence unless it is recorded, scoped, and reviewed.
- Every combination must state its limitations and the human review it requires.

---

## 6. Arabic/RTL reviewer qualification requirements

### 6.1 Required role

**Independent Arabic/RTL Accessibility Reviewer.**

The reviewer is independent of the implementation team and reviews Arabic-language, RTL, and bidirectional behavior. The reviewer does not replace the independent accessibility reviewer or the acceptance authority.

### 6.2 Proposed qualification criteria

These criteria are proposed for owner approval:

1. Professional Arabic-language proficiency sufficient to evaluate interface meaning, tone, punctuation, and mixed Arabic/English content.
2. Demonstrated practical experience reviewing Arabic RTL interfaces.
3. Understanding of bidirectional text behavior, including mixed Arabic/English, numbers, punctuation, embedded identifiers, and text flow.
4. Ability to assess Arabic RTL navigation, layout, forms, tables, lists, dialogs, and dynamic content.
5. Experience with keyboard navigation and focus behavior in RTL interfaces.
6. Familiarity with accessibility principles and the relevant WCAG 2.2 A/AA requirements.
7. Independence from the implementation team.
8. A written conflict-of-interest disclosure.
9. Ability to review evidence, record findings, assign severity, and report defects.
10. Ability to distinguish a genuine RTL defect from a navigation-alignment-only observation.

### 6.3 Qualification evidence

- Current professional profile or CV.
- Evidence of Arabic-language proficiency.
- Examples of prior Arabic RTL interface reviews, with confidential details redacted.
- References or attestations, where available.
- Conflict-of-interest declaration.
- Independence attestation.
- Sample review record or defect report.
- Confirmation of availability for the planned review window.

### 6.4 Independence checks

- No current employment or contract with the implementation team during the review.
- No financial interest in the acceptance outcome.
- No direct authority over the developers whose work is reviewed.
- No participation in implementing the UI under review.
- Any prior involvement must be disclosed and assessed by the approval authority.
- Independence is reassessed if the reviewer’s role or relationship changes.

### 6.5 Appointment and approval authority

- The reviewer is appointed by the project owner or a designated accessibility governance authority.
- The implementation team may propose candidates but must not approve them.
- The appointment record must name the reviewer, role, scope, qualifications, independence determination, and approval authority.
- The actual reviewer is **not identified in this document**.

### 6.6 Review scope

- Arabic RTL layout and navigation.
- English LTR behavior alongside Arabic.
- Mixed Arabic/English and bidirectional text.
- Numbers, punctuation, dates, units, and embedded identifiers.
- Forms, tables, lists, dialogs, menus, and dynamic content.
- Keyboard navigation and focus behavior in RTL contexts.
- Platform-specific RTL behavior for React/Tauri, Tkinter, and future browser UI.
- Evidence review and defect reporting.

### 6.7 Required review records

- Reviewer identity and role.
- Qualification evidence.
- Conflict-of-interest and independence records.
- Review scope and platform/version.
- Test cases or review checklist.
- Findings, severity, and evidence references.
- Retest records.
- Reviewer sign-off or dissent.
- Date and approval authority.

### 6.8 Replacement and reassessment conditions

- Independence is compromised.
- Qualification evidence is found to be inaccurate.
- Reviewer is unavailable for the required window.
- Material UI, platform, or AT change.
- New WCAG target or scope change.
- A pattern of unreviewable or inconsistent findings.
- A conflict of interest emerges.

**Status:** `REVIEWER NOT IDENTIFIED — REQUIRED BEFORE DC-07 EXECUTION`

---

## 7. Evidence-retention and protection plan

### 7.1 Evidence classes

| Evidence class | Examples | Minimum metadata |
|---|---|---|
| Test plans and test-case versions | Test plan, checklist, script, revision | Plan ID, version, author, date, scope |
| Tool and platform versions | OS, browser, webview, Tk/Tcl, AT, tool | Exact version strings and configuration |
| Raw test results | Logs, output, pass/fail records | Test ID, executor, date, environment, raw output |
| Screenshots and recordings | Screen captures, audio/video where appropriate | Test ID, timestamp, device/display settings |
| Accessibility-tree or semantic inspection | Tree dumps, DOM/ARIA notes, UIA/MSAA/AT-SPI output | Tool, version, configuration, captured state |
| Defect records | Description, severity, reproduction, owner | Defect ID, status, evidence links |
| Retest evidence | Retest result, environment, reviewer | Original defect ID, retest ID, result |
| Reviewer comments and approvals | Findings, sign-off, dissent | Reviewer identity, date, scope |
| Exceptions and residual-risk decisions | Request, rationale, approval | Decision ID, authority, scope, expiry/reassessment |
| Historical and superseded evidence | Earlier results, replaced versions | Supersession link, retention state |

### 7.2 Proposed controls

| Control | Proposed requirement |
|---|---|
| Evidence ownership | A named Evidence Custodian owns integrity, access, backup, and disposal records. |
| Integrity and hashing | Each evidence artifact receives a SHA-256 digest at capture; a manifest records the digest, size, timestamp, and custodian. |
| Access permissions | Least privilege; role-based read/write; reviewer read-only where appropriate; access log retained. |
| Confidentiality and personal-data minimization | Collect only what the test needs; redact personal data; record consent or authority where applicable; keep evidence local unless an approved transfer exists. |
| Secure storage | Approved access-controlled repository; no public share; encryption at rest where supported; separate from production data. |
| Backup and recovery | Documented backup schedule; restore test; integrity check after restore; preserve the pre-restore state. |
| Audit trail | Append-only record of capture, access, review, change, export, and disposal. |
| Retention start event | The earlier of test execution start or first evidence capture. |
| Retention end event | Authorized disposal date after the approved retention period and after all holds are cleared. |
| Legal or operational preservation holds | A hold suspends disposal; the hold authority and scope are recorded. |
| Secure disposal after authorized expiry | Authorized, recorded, irreversible deletion; disposal certificate or log retained. |

### 7.3 Retention duration

No documented project, operational, or legal retention requirement was found in the inspected repository documents.

Therefore:

`RETENTION PERIOD — PROPOSED, OWNER APPROVAL REQUIRED BEFORE EVIDENCE COLLECTION`

No retention duration is represented as approved.

### 7.4 Preservation rules

- Failed evidence is preserved.
- Superseded evidence is preserved and linked to the evidence that superseded it.
- A later passing result does not delete or overwrite an earlier failing result.
- Historical evidence remains identifiable by version and date.
- An exception or residual-risk decision is retained with the evidence it concerns.
- Disposal is blocked while a legal or operational hold is active.

---

## 8. RACI responsibility matrix

### 8.1 Roles

- UI developers.
- Accessibility test designers.
- Test executors.
- Independent Arabic/RTL reviewer.
- Independent accessibility reviewer.
- Defect remediation owner.
- Evidence custodian.
- Acceptance authority.
- Project owner.

No actual personnel assignments are made in this document.

### 8.2 RACI matrix

`R` = responsible, `A` = accountable, `C` = consulted, `I` = informed.

| Activity | UI developers | Test designers | Test executors | Arabic/RTL reviewer | Accessibility reviewer | Remediation owner | Evidence custodian | Acceptance authority | Project owner |
|---|---|---|---|---|---|---|---|---|---|
| Test strategy and scope | C | A/R | C | C | C | I | I | C | I |
| Test design and cases | C | A/R | C | C | C | I | I | C | I |
| Test environment and data rules | C | A/R | C | I | C | I | C | C | I |
| Test execution | I | C | A/R | C | C | I | C | I | I |
| Raw evidence capture | I | C | A/R | C | C | I | C | I | I |
| Evidence custody and integrity | I | I | C | I | I | I | A/R | I | I |
| Arabic/RTL review | C | C | C | A/R | C | I | C | I | I |
| Accessibility review | C | C | C | C | A/R | I | C | I | I |
| Defect remediation | A/R | C | C | C | C | A/R | I | I | I |
| Retest | I | C | A/R | C | C | C | C | I | I |
| Acceptance recommendation | I | C | C | R | A/R | I | C | C | I |
| Acceptance decision | I | I | I | C | C | I | C | A/R | I |
| Exception / residual risk | I | C | C | C | C | C | C | R | A |
| Retention and disposal | I | I | I | I | I | I | A/R | C | I |

### 8.3 Separation requirements

1. Developers must not independently approve their own accessibility results.
2. Test executors must preserve raw evidence.
3. Independent reviewers must be able to challenge results.
4. The evidence custodian must preserve integrity and access records.
5. The acceptance authority must be identified before final acceptance.
6. Project-owner approval does not replace technical evidence or independent review.
7. No single role may silently bypass mandatory acceptance criteria.

### 8.4 Additional separation rules

- The Arabic/RTL reviewer must be independent of the implementation team.
- The independent accessibility reviewer must not be the sole executor of the tests they review.
- The acceptance authority must not be the developer who implemented the feature under review.
- The evidence custodian must not be able to alter raw evidence without an audit record.
- A defect remediation owner may not close a defect without retest evidence and reviewer confirmation.

---

## 9. DC-07 entry readiness checklist

Classification values:

- `REQUIRED BEFORE DC-07 STARTS`
- `REQUIRED BEFORE A SPECIFIC PLATFORM TEST STAGE`
- `REQUIRED BEFORE FINAL ACCEPTANCE`
- `DEFERRED WITH DOCUMENTED RATIONALE`

Status values:

- `DOCUMENTED` — evidence inspected in this task.
- `NOT MET` — no evidence or not prepared.
- `PARTIAL` — some policy exists, but the required operational detail is missing.
- `REVIEWED — OPEN` — reviewed, but the item remains unresolved.

No checklist item is deferred. Every item is required at the stage shown; `DEFERRED WITH DOCUMENTED RATIONALE` is not used in this plan.

| # | Readiness item | Classification | Status | Evidence required | Proposed owner |
|---:|---|---|---|---|---|
| 1 | DA-08 approval recorded and traceable | `REQUIRED BEFORE DC-07 STARTS` | `DOCUMENTED` | `R6_A0_35_DA08_APPROVAL_INTEGRATION.md`; owner approval package; traceability matrix | Project owner / governance |
| 2 | P-15 governance policy available | `REQUIRED BEFORE DC-07 STARTS` | `DOCUMENTED` | `R6_A0_32_P15_ACCESSIBILITY_GOVERNANCE.md` | Project owner / governance |
| 3 | Platform inventory and versions established | `REQUIRED BEFORE DC-07 STARTS` | `NOT MET` | Supported OS versions, webview/runtime versions, Tk/Tcl versions, browser versions | Test designer / platform owner |
| 4 | Applicable WCAG criterion inventory prepared for browser UI | `REQUIRED BEFORE BROWSER TEST STAGE` | `NOT MET` | Classified WCAG 2.2 A/AA inventory with applicability decisions | Test designer |
| 5 | Tkinter desktop-equivalent mapping prepared | `REQUIRED BEFORE TKINTER TEST STAGE` | `NOT MET` | Criterion-by-criterion mapping with rationale, method, evidence, reviewer, approval | Test designer / accessibility reviewer |
| 6 | AT combinations selected and documented | `REQUIRED BEFORE DC-07 STARTS` | `NOT MET` | Selection records with platform, OS, AT, browser/runtime, language/direction, purpose, limitations | Test designer / selection owner |
| 7 | AT versions and OS/runtime baselines established | `REQUIRED BEFORE DC-07 STARTS` | `NOT MET` | Exact version strings and configuration records | Test designer / evidence custodian |
| 8 | Independent Arabic/RTL reviewer identified and approved | `REQUIRED BEFORE DC-07 STARTS` | `NOT MET` | Appointment record, qualifications, independence and conflict-of-interest records | Project owner / governance authority |
| 9 | Accessibility test responsibilities assigned | `REQUIRED BEFORE DC-07 STARTS` | `NOT MET` | Named role assignments and RACI acceptance | Project owner / acceptance authority |
| 10 | Evidence storage and access controls established | `REQUIRED BEFORE EVIDENCE COLLECTION` | `NOT MET` | Storage location, access matrix, audit log, backup/restore plan | Evidence custodian / security |
| 11 | Evidence-retention period approved | `REQUIRED BEFORE EVIDENCE COLLECTION` | `NOT MET` | Approved retention decision with start/end events and holds | Project owner |
| 12 | Test environment and data-handling rules defined | `REQUIRED BEFORE DC-07 STARTS` | `NOT MET` | Environment specification, test data rules, privacy/redaction rules | Test designer / security |
| 13 | Defect severity and mandatory-failure handling defined | `REQUIRED BEFORE DC-07 STARTS` | `PARTIAL` | Severity scale, mandatory-failure list, fail-closed handling, escalation path | Acceptance authority / test designer |
| 14 | Regression scope and thresholds approved | `REQUIRED BEFORE DC-07 STARTS` | `NOT MET` | Regression scope, reference suite, thresholds, retest rules | Acceptance authority / test designer |
| 15 | Acceptance authority identified | `REQUIRED BEFORE FINAL ACCEPTANCE` | `NOT MET` | Named authority, scope, delegation, independence confirmation | Project owner |
| 16 | Evidence templates and audit trail prepared | `REQUIRED BEFORE EVIDENCE COLLECTION` | `NOT MET` | Test plan, result, defect, review, approval, retention, and disposal templates | Evidence custodian / test designer |
| 17 | All relevant prerequisites and blockers reviewed | `REQUIRED BEFORE DC-07 STARTS` | `REVIEWED — OPEN` | Prerequisite review record; B-18 remains `OPEN`; DC-07 authorization not granted | Project owner / acceptance authority |

### 9.1 Checklist summary

- `DOCUMENTED`: 2 items (DA-08 approval, P-15 policy).
- `PARTIAL`: 1 item (defect severity and mandatory-failure handling).
- `REVIEWED — OPEN`: 1 item (prerequisites and blockers; B-18 remains open).
- `NOT MET`: 13 items.
- Overall: **NOT READY TO START DC-07.**

No checklist item is marked complete without inspected evidence. A documented policy is not the same as an executed test or an accepted result.

---

## 10. Fail-closed acceptance rules

The following rules are preserved without weakening:

1. Mandatory criterion failure blocks acceptance.
2. Missing evidence is not a pass.
3. Unexecuted tests are not successful tests.
4. Tool output alone is not sufficient evidence of conformance.
5. Automated testing supplements but does not replace human review.
6. Owner risk acceptance does not establish WCAG conformance.
7. No implicit exception or conditional acceptance can bypass mandatory criteria.
8. Any future exception mechanism requires a separate approved policy and review.
9. Previously accepted mandatory criteria must not regress.

Additional planning rules:

10. A platform’s evidence is not proof for another platform.
11. An aggregate score must never conceal a mandatory criterion failure.
12. A failed or missing result remains visible in the evidence record.
13. A later passing result does not erase an earlier failing result.
14. A vendor statement or common tool usage is not project evidence.
15. An N/A classification requires the P-15 §6 evidence and approval record.
16. Acceptance requires the identified acceptance authority and reviewed evidence.
17. DC-07 cannot be completed from a plan, a checklist, or an unexecuted test.

---

## 11. Open decisions and dependencies

| Open item | Why it is open | Decision owner / authority | Required before |
|---|---|---|---|
| AT combinations | No selection record exists | Project owner / designated accessibility governance authority | DC-07 execution |
| Arabic/RTL reviewer | No individual identified or approved | Project owner / governance authority | DC-07 execution |
| Evidence-retention period | No documented project/legal requirement found | Project owner | Evidence collection |
| Acceptance authority | Not identified | Project owner | Final acceptance |
| Residual-risk policy | Not approved | Project owner / security governance | Final acceptance |
| Regression thresholds and reference suite | Not established | Acceptance authority / test designer | DC-07 execution |
| Exact OS, webview, Tk/Tcl, browser, and AT versions | Not pinned | Test designer / platform owner | Platform test stage |
| WCAG criterion inventory | Policy requirement approved; inventory not prepared | Test designer | Browser test stage |
| Tkinter desktop-equivalent mapping | Not prepared | Test designer / accessibility reviewer | Tkinter test stage |
| Evidence storage and access controls | Not established | Evidence custodian / security | Evidence collection |
| Test environment and data-handling rules | Not defined | Test designer / security | DC-07 execution |
| Defect severity and mandatory-failure handling | Only fail-closed policy exists | Acceptance authority / test designer | DC-07 execution |
| DC-07 authorization | Not granted | Project owner | Any execution |
| B-18 closure | Remains open | Acceptance authority after evidence | After execution and acceptance |

Dependencies:

- P-15 remains the governing policy; DA-08 remains the approved plan.
- DA-08 approval does not authorize DC-07.
- B-18 remains open until executed tests and native review exist.
- The independent Arabic/RTL reviewer and the acceptance authority must be separate from the implementation team.
- Evidence retention must be approved before evidence collection.
- The future browser UI is not implemented; its profile is planning-only.
- React/Tauri is not present in this checkout; its profile is planning-only.

---

## 12. Readiness assessment and recommendation

### 12.1 Assessment

**Overall readiness:** `NOT READY FOR DC-07 EXECUTION`

Reasons:

- The plan is prepared, but execution prerequisites are not met.
- The WCAG criterion inventory is not prepared.
- The Tkinter desktop-equivalent mapping is not prepared.
- AT combinations and exact versions are not selected.
- The independent Arabic/RTL reviewer is not identified.
- Evidence storage, access, templates, and retention are not approved.
- The acceptance authority, residual-risk policy, and regression thresholds are not established.
- B-18 remains open.
- No accessibility execution or evidence exists.

### 12.2 Recommendation

Do not start DC-07. Complete the entry criteria in this order:

1. Owner approves the evidence-retention period and the reviewer selection process.
2. Prepare the platform inventory and exact version baselines.
3. Prepare the WCAG 2.2 A/AA criterion inventory for browser UI.
4. Prepare the Tkinter desktop-equivalent mapping.
5. Select AT combinations and record their versions, limitations, and human-review requirements.
6. Identify and approve the independent Arabic/RTL reviewer and the independent accessibility reviewer.
7. Identify the acceptance authority.
8. Establish evidence storage, access controls, templates, and audit trail.
9. Define test environment and data-handling rules.
10. Define defect severity, mandatory-failure handling, regression scope, and thresholds.
11. Re-run this readiness review with inspected evidence.
12. Request explicit owner authorization for DC-07.

No step in this sequence is authorized by this document.

---

## 13. Explicit owner authorization boundary

This document is a planning artifact only. It does not authorize:

- DC-07 execution.
- Accessibility testing, AT compatibility testing, manual accessibility evaluation, or WCAG auditing.
- UI implementation or remediation.
- Application code, test code, schema, contract, configuration, dependency, or build-file changes.
- Identity, authorization, ownership, or security-boundary changes.
- Database, production-data, backup-archive, or preservation-artifact changes.
- Software installation, tool download, virtual-machine creation, or ISO creation.
- Git history or remote operations, including commit, merge, push, pull, reset, rebase, checkout, branch creation, or PR creation.

The following statuses remain in force:

- DA-08: `APPROVED — L1 DESIGN / ACCESSIBILITY GOVERNANCE PLAN ONLY`
- P-15: `APPROVED — L1 DESIGN / POLICY ONLY`
- P-13: `HISTORICAL CROSS-REFERENCE ONLY; ORIGINAL DECISION NOT RECOVERED`
- DC-07: `EXECUTION NOT STARTED`
- B-18: `OPEN`
- Accessibility execution: `NOT STARTED`
- Accessibility evidence: `MISSING UNTIL ACTUALLY COLLECTED`
- Platform conformance: `NOT ASSESSED`
- Platform acceptance: `NOT ASSESSED`
- Implementation authorization: `NOT GRANTED`

**Final status:** `READINESS PLAN PREPARED — DC-07 EXECUTION NOT STARTED — B-18 OPEN — NO EXECUTION, EVIDENCE, CONFORMANCE, OR ACCEPTANCE CLAIMED.`
