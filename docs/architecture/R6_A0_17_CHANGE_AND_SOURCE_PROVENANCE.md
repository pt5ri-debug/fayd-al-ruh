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
- **At the time of the DA-01 record:** DA-02–DA-09 were unchanged; DA-02 is now separately recorded in 4B. DC-01–DC-07, DO-01–DO-09, B-01–B-20, and R6-A0.7 remain unchanged.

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
- **Unchanged:** DA-03–DA-09, DC-01–DC-07, DO-01–DO-09, B-01–B-20, and R6-A0.7.

Documents updated for this record: owner approval package, owner response template, traceability matrix, identifier policy, Q status register, authorization boundaries, and this provenance document. `docs/architecture/README.md` was updated to note DA-02 approval.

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

No historical report was edited.

## 6. Status

**DOCUMENTATION-ONLY; DA-01 AND DA-02 APPROVED — L1 DESIGN ONLY; NO IMPLEMENTATION; NO GIT OPERATION.**
