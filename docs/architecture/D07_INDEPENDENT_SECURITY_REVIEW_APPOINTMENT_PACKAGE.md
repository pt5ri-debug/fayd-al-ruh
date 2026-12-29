# D-07 — Independent Security Review Appointment Package

**Document type:** Independent review governance / reviewer appointment
**Classification:** Internal — security architecture review
**Status (as delivered):** `PREPARED — REVIEWER NOT YET APPOINTED`
**D-07:** `DESIGN PROPOSED — ACCEPTANCE PENDING`
**Runtime implementation:** `NOT AUTHORIZED`
**Filed:** 2026-12-29 · **Baseline:** `main` @ `08abb74`

> **Filing record.** The appointment package is reproduced verbatim from §1 onward. The
> project's filing note — baseline verification, resolved reference paths, and two reviewer
> aids — is at the end, clearly labelled as added by the project. Nothing in the delivered
> text was changed.

| Verified before filing | Result |
| --- | --- |
| Baseline commit | `08abb74` (`main`, matches §2) |
| PR #408 merged, documentation only, five files, no runtime code | confirmed — the merge touched `D-07_OWNER_EDITION_ADAPTATION_REVIEW.md`, `D-07_OWNER_EDITION_INDEPENDENT_REVIEW_PACKAGE.md`, `docs/architecture/D07_WINDOWS_SECURITY_EVIDENCE_ASSESSMENT_W01_W10.md`, `docs/architecture/PHASE_3M_16F_D07_OWNER_EDITION_APPROVAL.md`, `docs/architecture/README.md` |
| The five referenced documents exist | confirmed (paths in the filing note) |
| Windows evidence status | `COMPLETED WITH LIMITATIONS` — not passed, not security verified |
| Independent review | **not performed**; no reviewer appointed |
| Working tree at filing | clean except the untracked T2 feasibility report (unrelated, preserved) |

> **Status update (project record, 2026-12-29).** The appointment requirement this package
> defines is **`CLOSED — OWNER-CERTIFIED`**, and the review has been performed with the
> verdict **`INSUFFICIENT EVIDENCE`** — see
> [`D07_OWNER_CERTIFICATION_OF_REVIEWER_APPOINTMENT.md`](D07_OWNER_CERTIFICATION_OF_REVIEWER_APPOINTMENT.md).
> The text below (§1–§12) is preserved **as delivered**: its `Status (as delivered)`, its §11
> `[NOT APPOINTED]` record, and its §12 final status describe the package at delivery, not the
> current project record. D-07 remains `DESIGN PROPOSED — ACCEPTANCE PENDING`.

---

## 1. Purpose

This document establishes the requirements for appointing an independent reviewer to assess
the D-07 Owner Edition architecture, its security boundaries, the supporting evidence, and the
unresolved findings.

The purpose is to obtain an independent, evidence-based assessment before any final D-07
acceptance decision or implementation authorization.

This document supplements, and does not replace:

- `PHASE_3M_16F_D07_INDEPENDENT_REVIEW_HANDOFF.md`
- `D-07_OWNER_EDITION_INDEPENDENT_REVIEW_PACKAGE.md`
- `D-07_OWNER_EDITION_ADAPTATION_REVIEW.md`
- `PHASE_3M_16F_D07_OWNER_EDITION_APPROVAL.md`
- `D07_WINDOWS_SECURITY_EVIDENCE_ASSESSMENT_W01_W10.md`

The reviewer must use the actual repository documents and their applicable revisions as
authoritative sources. This appointment package does not redefine previously approved
decisions or reconstruct missing test specifications.

## 2. Baseline and review status

The review baseline is:

| Item | Recorded state |
|---|---|
| Repository | `pt5ri-debug/fayd-al-ruh` |
| Baseline branch | `main` |
| Baseline commit | `08abb74` |
| PR #408 | Merged |
| PR #408 scope | Documentation only; five files; no runtime code changes |
| Windows evidence | Completed with limitations; not passed; not security verified |
| D-07 | Design proposed — acceptance pending |
| Independent review | Not yet performed |
| Reviewer appointment | Pending |
| Runtime implementation | Not authorized |

The reviewer must verify the actual baseline before beginning and record any subsequent
commits or document revisions that affect the review.

### 2.1 Known evidence limitations

The following must remain explicit in the review:

- W-01 is preliminary evidence from the Windows session, not verified evidence from the actual
  application process.
- W-02 remains unverified: the actual token file ACL was not inspected.
- W-03 remains unverified: the required negative access-denial test was not performed.
- F-1 remains open: inherited read/execute access for `CodexSandboxUsers` was observed on
  relevant project directories.
- F-2 is a reviewer question concerning default character selection and its possible
  interaction with owner restrictions.
- F-3 records that existing trusted-identity and reference-validation mechanisms must not be
  represented as the D-07 owner mapping or authorization implementation.
- W-04 through W-10 retain their previously documented limitations and statuses.

No missing evidence may be interpreted as a successful test.

## 3. Reviewer independence and eligibility

The reviewer must be a person who can independently evaluate security architecture, identity
and authorization boundaries, Windows security evidence, and the relevant application design.

The reviewer must:

1. Have sufficient technical experience to assess identity separation, access control,
   authorization, and fail-closed behavior.
2. Have no material role in authoring or implementing the D-07 design being reviewed.
3. Disclose any employment, financial, personal, or project relationship that could reasonably
   affect impartiality.
4. Disclose any prior participation in the design, implementation, or approval of the reviewed
   decisions.
5. Be able to report findings that disagree with the project owner's preferred design.
6. Provide a written assessment with traceable reasoning and evidence references.

The following do not, by themselves, establish independence:

- A different AI model or a different ChatGPT session.
- A review performed by the same author under a different role.
- A review that merely repeats the project's own conclusions.
- A review that checks document formatting without evaluating the security claims.

The reviewer may use automated tools as supporting aids, but the final assessment and its
conclusions must be attributable to the appointed human reviewer.

### 3.1 Independence declaration

The reviewer must complete:

- Reviewer name: `[TO BE COMPLETED]`
- Organization / professional affiliation: `[TO BE COMPLETED]`
- Relevant security experience: `[TO BE COMPLETED]`
- Previous involvement in Fayd Al-Ruh: `[NONE / DISCLOSE DETAILS]`
- Conflicts of interest: `[NONE / DISCLOSE DETAILS]`
- Independence statement: `[TO BE SIGNED]`
- Review start date: `[TO BE COMPLETED]`

Appointment is not effective until the identity, qualifications, and independence declaration
have been recorded.

## 4. Review scope

The review consists of six connected work areas.

### 4.1 Owner Edition governance — U-01 through U-15

Independently assess every decision from U-01 to U-15 against its authoritative decision
record.

For each decision, record:

- The exact approved or proposed wording.
- Whether the decision is internally consistent.
- Whether its security implications are adequately addressed.
- Whether it conflicts with another approved decision.
- Whether implementation requirements are sufficiently precise.
- Whether unresolved dependencies remain.
- Whether the evidence supports the decision's claimed security properties.

The review must preserve the distinction between:

- Owner-directed design choices.
- Approved governance decisions.
- Independently verified security properties.
- Final D-07 acceptance.
- Authorization to implement.

Approval of Owner Edition governance must not be interpreted as final security approval.

### 4.2 Owner mapping and authorization contract

Assess the complete D-07 trust relationship:

`Application Profile → Authorized ProfileOwnerScope → Active Session Owner`

The reviewer must examine:

- How the authorized scope is defined and constrained.
- How its permitted owners are derived.
- Whether the scope is closed, versioned, and resistant to unauthorized expansion.
- How the active session owner is selected by trusted runtime logic.
- Whether UI input or request payloads can influence owner authorization.
- How unknown, ambiguous, stale, invalid, or revoked mappings are handled.
- Whether failure consistently denies access.
- Whether any implicit default-owner fallback can bypass authorization.
- Whether ownership and authorization remain separate from UI visibility or selection.

The reviewer must specifically verify the documented exclusion of Natasha from Owner Edition
scope and assess whether the design preserves the approved privacy boundary.

The review must not invent missing contract behavior. Any ambiguity must be recorded as an
unresolved requirement.

### 4.3 Contract checklist and T-01 through T-40

Review the contract checklist and all test vectors T-01 through T-40 in the existing handoff
and review documents.

For each test vector, record:

| Field | Required reviewer record |
|---|---|
| Test ID | Exact identifier |
| Requirement | Source requirement |
| Expected result | As defined by the authoritative contract |
| Evidence | Exact supporting artifact or reference |
| Result | Pass / Fail / Not Run / Not Testable |
| Limitation | Missing prerequisite or environmental restriction |
| Reviewer finding | Independent conclusion |

A test marked Not Run or Not Testable must never be reported as Passed.

The reviewer must not silently replace, merge, or reinterpret the existing test vectors.

### 4.4 Windows security evidence — W-01 through W-10

Review the Windows evidence assessment and determine whether each claim is supported by the
actual evidence.

The review must distinguish:

- Evidence collected.
- Evidence independently verified.
- Evidence that is partial or preliminary.
- Evidence that could not be collected.
- Tests that cannot currently run because prerequisite components do not exist.

Special attention is required for W-01, W-02, and W-03.

**W-01 — Application process identity**

Assess whether the evidence establishes the expected Windows identity from the actual
application process, rather than relying only on a separate PowerShell session.

**W-02 — Token file ACL**

Assess whether the actual token file exists and whether its ACL grants access only to the
intended security principal.

The assessment must account for direct and inherited permissions and relevant broad
principals, including `Everyone`, `Users`, `Authenticated Users`, `INTERACTIVE`, and Sandbox
accounts.

If the actual token file does not exist, W-02 must remain Not Verified or Not Testable, as
appropriate. A substitute file must not be created merely to obtain a passing result.

**W-03 — Negative access test**

Assess whether an ordinary standard user and applicable Sandbox account are denied access to
the actual token file.

A valid test must establish denial without exposing, printing, copying, or returning any token
bytes.

An ACL inspection alone does not satisfy this negative test.

**W-04 through W-10**

Assess each requirement using its original specification and recorded status. In particular,
the absence of project services, pipes, or runtime components must not be converted into
evidence that their security boundaries work correctly.

### 4.5 Findings F-1, F-2, and F-3

The reviewer must independently assess all three findings.

**F-1 — Inherited Sandbox access**

Assess the significance and scope of inherited `CodexSandboxUsers` read/execute permissions on
the relevant directories.

The review must consider:

- The observed inherited permissions.
- The actual files and sensitive resources within the affected scope.
- The relationship between `data/local_api` and Local API token material.
- The presence of private Natasha-related material under `data/characters`.
- The distinction between a latent exposure and an exposure demonstrated under an active
  runtime.
- Whether the absence of a current token or observed Sandbox process changes the risk
  assessment.
- Whether the proposed remediation alternatives address the actual access path without causing
  unrelated damage.

The reviewer must provide a reasoned severity assessment and identify any additional evidence
needed.

F-1 must remain Open until an independently justified disposition and an approved remediation
path are recorded.

**F-2 — Default character selection**

Assess the behavior documented in `gui/kb_manager.py`, including the default selection of the
first character or `"jarvis"`.

Determine whether this is merely a UI/navigation behavior or whether any actual data-access
path can use it to bypass owner authorization.

Do not treat the presence of Natasha in a character list as proof of unauthorized access.
Equally, do not assume that the behavior is harmless without tracing its relevant effects.

**F-3 — Existing identity and reference validation mechanisms**

Assess the project's use of:

- `core/trusted_identity.py`
- `core/memory_reference_validation.py`

Verify that their documented functions are not incorrectly presented as a complete D-07
Profile-to-Owner mapping or Service-to-Service authorization mechanism.

The reviewer must distinguish capability validation, reference/data validation, and actual
owner authorization.

### 4.6 Privacy, operational boundaries, and failure behavior

Assess whether the design consistently preserves:

- Single human owner for Owner Edition.
- Multiple permitted Memory Owners within the approved scope.
- Natasha's exclusion from Owner Edition scope.
- Separation between Windows User Identity, Application Principal, UI Actor, Memory Owner,
  `fayd-admin`, Broker Identity, and Natasha Companion Service Identity.
- The rule that UI visibility does not imply authorization.
- Fail-closed behavior when identity or mapping information is missing or invalid.
- The separation between authorization decisions and execution authority.
- The restrictions on Local API and owner-scoped features until D-07 acceptance.

## 5. Questions the reviewer must answer

The final report must answer each question explicitly.

### Architecture and governance

1. Are U-01 through U-15 mutually consistent?
2. Does the Owner Edition design preserve the approved single-human-owner model without
   introducing an implicit multi-user account subsystem?
3. Is `ProfileOwnerScope` sufficiently defined to prevent unauthorized owner selection or scope
   expansion?
4. Is the active session owner derived exclusively through trusted runtime behavior?
5. Are UI, payload, and presentation layers prevented from asserting memory ownership?
6. Are Natasha's privacy boundaries enforced structurally rather than relying only on UI
   restrictions?
7. Are the identity roles and their authority boundaries sufficiently distinct?

### Authorization and failure behavior

8. Does the contract cover unknown, ambiguous, stale, invalid, and revoked mappings?
9. Does each failure mode deny access without falling back to a default owner?
10. Is there any path through which an existing capability or reference validator could be
    mistaken for owner authorization?
11. Are service-to-service authorization and execution boundaries adequately specified?
12. Are the required revocation and race conditions covered by the design and test plan?

### Windows and operational evidence

13. Does W-01 establish the identity of the actual application process?
14. Is W-02 supported by ACL evidence for the actual token file?
15. Is W-03 supported by a genuine negative access-denial test?
16. Does F-1 represent a credible exposure path, and is its scope adequately understood?
17. Are W-04 through W-10 correctly classified according to available prerequisites and
    evidence?
18. Are the existing audit mechanisms sufficient for the stated D-07 requirements, or is a
    separate security audit capability still required?

### Final assessment

19. Are the design, contract, and evidence sufficient to accept D-07?
20. If not, what exact conditions must be satisfied before acceptance?
21. Which risks must remain blocking conditions before any runtime implementation or Local API
    activation?

The reviewer must provide a reasoned answer, not just Yes/No selections.

## 6. Evidence acceptance criteria

Evidence is acceptable only when its source, context, meaning, and limitations can be
independently assessed.

### 6.1 General requirements

Each evidence item must include:

1. Unique evidence identifier.
2. Related requirement or test identifier.
3. Source file, system, or process.
4. Exact repository commit or applicable document revision, where relevant.
5. Collection date and time.
6. Environment and relevant configuration context.
7. Identity or test actor involved, using appropriately redacted identifiers.
8. Collection method or command.
9. Expected result.
10. Actual observed result.
11. Limitations and known uncertainty.
12. Reviewer conclusion and evidence reference.

Where an evidence artifact is retained, its integrity should be verifiable without exposing
confidential contents.

### 6.2 Evidence quality levels

Use the following classifications consistently:

| Classification | Meaning |
|---|---|
| Verified | Direct, relevant, reproducible evidence supports the requirement |
| Partially Verified | Evidence supports only part of the requirement |
| Preliminary | Initial observation; insufficient for security closure |
| Not Verified | Required evidence is missing or inadequate |
| Not Run | Test has not been executed |
| Not Testable | Required prerequisite component or environment is unavailable |
| Failed | Evidence demonstrates that the requirement is not satisfied |

A missing artifact, unavailable component, or unexecuted test must never be classified as
Verified.

### 6.3 Sensitive evidence handling

The reviewer must not require disclosure of:

- Local API token values.
- Passwords, private keys, or authentication secrets.
- Contents of private Natasha memory or character data.
- Unnecessary personal identifiers.
- Production database contents.

For W-02 and W-03, ACL metadata and sanitized test results are preferred over any access to
file contents.

For W-03, the test result must establish denial without exposing even a single byte of the
protected file.

Screenshots may supplement evidence but must not replace the underlying command output or
reproducible observation where those are available.

### 6.4 Evidence that is not acceptable

The following do not independently establish a security property:

- A design document that merely claims the control exists.
- A test fixture presented as proof of production behavior.
- A UI state presented as proof of backend authorization.
- A generic Windows service presented as a Fayd Al-Ruh service.
- A process-local capability presented as persistent owner mapping.
- A reference validator presented as an authorization resolver.
- An ACL on a parent directory presented as the ACL of the actual token file.
- An access-control configuration presented as proof that a negative access test was
  successful.
- A test marked Not Run or Not Testable presented as Passed.

## 7. Review execution boundaries

The appointment and independent review are initially documentation and evidence-assessment
activities.

The reviewer is not authorized by this package to:

- Modify project source code or runtime behavior.
- Create or modify a ProfileOwnerScope resolver.
- Create or modify owner mapping storage.
- Modify Windows ACLs or inherited permissions.
- Create, disable, or modify Windows accounts.
- Install or register Windows services.
- Create or modify Named Pipes.
- Change authentication or token configuration.
- Activate Local API, Configuration, Memory, or Exchanges.
- Modify database schemas or migrate data.
- Read private Natasha memory contents.
- Perform destructive, intrusive, or production-data tests.

Any later test execution requiring changes to Windows, the application, or its configuration
must be separately authorized and documented.

The reviewer may identify required tests and propose safe procedures without executing them.

## 8. Required reviewer deliverables

The reviewer must produce the following:

### Deliverable A — Independence and scope declaration

- Reviewer identity and qualifications.
- Conflict-of-interest disclosure.
- Independence statement.
- Review baseline and scope.

### Deliverable B — Decision assessment matrix

A complete U-01 through U-15 matrix with independent findings and references.

### Deliverable C — Contract and test assessment

A complete assessment of the contract checklist and T-01 through T-40.

### Deliverable D — Windows evidence assessment

A W-01 through W-10 matrix with evidence references, limitations, and independent conclusions.

### Deliverable E — Security findings report

At minimum, explicit assessments of F-1, F-2, and F-3, including severity, impact, supporting
evidence, and required action.

### Deliverable F — Final independent recommendation

Exactly one overall recommendation:

- **ACCEPT** — Evidence and design are sufficient for the reviewer to recommend D-07
  acceptance.
- **REJECT** — Material design or security defects prevent acceptance.
- **INSUFFICIENT EVIDENCE** — The reviewer cannot reasonably establish the required security
  properties from the available evidence.

The reviewer may recommend conditional follow-up work, but must not label D-07 accepted while
blocking requirements remain unresolved.

## 9. Acceptance criteria for the independent review

The review itself is considered complete only when:

- The reviewer has signed the independence declaration.
- The baseline commit and document revisions are recorded.
- U-01 through U-15 have been individually assessed.
- The contract checklist and T-01 through T-40 have been addressed.
- W-01 through W-10 have been individually assessed.
- W-01, W-02, and W-03 limitations are explicitly addressed.
- F-1, F-2, and F-3 have independent written assessments.
- All material findings have evidence references.
- Missing evidence and untested requirements are clearly identified.
- The final recommendation is signed and dated.
- Any dissent or unresolved disagreement is recorded.

A completed independent review is not automatically equivalent to final D-07 acceptance.

## 10. Final D-07 decision gate

The final D-07 decision remains with the project owner after considering:

1. The independent review report.
2. Outstanding Windows evidence.
3. F-1 disposition and any required remediation.
4. Unresolved design or contract findings.
5. Evidence that all mandatory acceptance conditions have been satisfied.

Until that separate decision is recorded:

- D-07 remains `DESIGN PROPOSED — ACCEPTANCE PENDING`.
- Runtime implementation remains unauthorized.
- Configuration, Memory, and Exchanges remain unavailable.
- Local API must not be activated on a system where the outstanding exposure has not been
  appropriately resolved.
- Owner-scoped functionality must remain blocked as required by the existing governance
  decisions.

## 11. Reviewer appointment record

| Field | Value |
|---|---|
| Reviewer | `[NOT APPOINTED]` |
| Appointment date | `[PENDING]` |
| Independence declaration | `[PENDING]` |
| Review baseline | `08abb74` |
| Review status | `NOT STARTED` |
| Final recommendation | `NOT ISSUED` |
| Project owner decision | `PENDING` |

## 12. Document integrity and change control

This package establishes review scope and evidence acceptance requirements only.

It does not modify or supersede the approved Owner Edition governance decisions, the existing
D-07 handoff, or the Windows evidence assessment.

Any amendment to the review scope must be documented and traceable.

**Current final status:**

`INDEPENDENT REVIEW: NOT STARTED — REVIEWER NOT APPOINTED`

`WINDOWS EVIDENCE: COMPLETED WITH LIMITATIONS — NOT PASSED, NOT SECURITY VERIFIED`

`D-07: DESIGN PROPOSED — ACCEPTANCE PENDING`

`RUNTIME IMPLEMENTATION: NOT AUTHORIZED`

---

# Filing note (added by the project — not part of the delivered package)

## N.1 Resolved reference paths

The five documents named in §1 resolve as follows in this repository:

| Name used in §1 | Actual path |
| --- | --- |
| `PHASE_3M_16F_D07_INDEPENDENT_REVIEW_HANDOFF.md` | `docs/architecture/PHASE_3M_16F_D07_INDEPENDENT_REVIEW_HANDOFF.md` |
| `D-07_OWNER_EDITION_INDEPENDENT_REVIEW_PACKAGE.md` | repository root |
| `D-07_OWNER_EDITION_ADAPTATION_REVIEW.md` | repository root |
| `PHASE_3M_16F_D07_OWNER_EDITION_APPROVAL.md` | `docs/architecture/PHASE_3M_16F_D07_OWNER_EDITION_APPROVAL.md` |
| `D07_WINDOWS_SECURITY_EVIDENCE_ASSESSMENT_W01_W10.md` | `docs/architecture/D07_WINDOWS_SECURITY_EVIDENCE_ASSESSMENT_W01_W10.md` |

## N.2 Two reviewer aids (facts, not conclusions)

1. **Where the token file would live.** The Local API bearer token is resolved to
   `data/local_api/<TOKEN_FILENAME>` by `ApiConfig.token_file` (`api/config.py:87-91`) over
   `core.paths.local_api_dir()` (`core/paths.py:695-702`). W-02/W-03 must be run against that
   file — and it does not exist until the API is provisioned, which §10 forbids while F-1 is
   open. "Not Testable" is therefore the honest status until a decision on F-1 is recorded.
2. **The four gates are already separated** in the approval record
   (`docs/architecture/PHASE_3M_16F_D07_OWNER_EDITION_APPROVAL.md` §2) and in the evidence
   record (Part C), so a reviewer can check that no document has collapsed governance
   approval into D-07 acceptance.

## N.3 Filing status

| Field | Value |
| --- | --- |
| Package filed | 2026-12-29 |
| Reviewer appointed | **no** |
| Review started | **no** |
| Effect on D-07 | **none** — `DESIGN PROPOSED — ACCEPTANCE PENDING` |
| Effect on implementation authorization | **none** — still not granted |
| Files, permissions, accounts, services, pipes, databases changed | **none** |
