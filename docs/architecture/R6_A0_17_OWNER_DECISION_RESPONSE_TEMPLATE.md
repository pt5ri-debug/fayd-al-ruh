# R6-A0.17 — Corrected Owner Decision Response Template

## Instructions

Complete only the decisions you intend. Blank means no decision. This template is not pre-approved.

## 1A. Recorded owner decision — DA-01 (2026-12-18)

This is a recorded decision appended for provenance. It does not fill or alter the reusable blank template below.

- **Decision:** DA-01 — Identity Model Separation.
- **Owner decision:** **APPROVED — L1 DESIGN ONLY.**
- **Approved scope:** architectural separation of seven identities: OS User Identity, Application Principal, UI Transport/Service Actor, Memory Owner, `fayd-admin`, Natasha Companion Service Identity, and Broker Service Identity.
- **App-profile-to-memory-owner mapping:** `OPEN — REQUIRES A DOCUMENTED, VERIFIED CONTRACT AND INDEPENDENT REVIEW`.
- **Limitations:** no implementation; no identity-separation test; no security acceptance; no production release; no administrative authentication implementation; no Broker or Natasha Companion implementation; no Windows service-account configuration; no VSA approval; no N-01 fallback implementation; no blocker closure.
- **Other decisions at the time:** DA-02–DA-09 were unchanged; DA-02 is now separately recorded in 1B. DC-01–DC-07, DO-01–DO-09, and B-01–B-20 remain unchanged.

## 1B. Recorded owner decision — DA-02 (2026-12-18)

This is a recorded decision appended for provenance. It does not fill or alter the reusable blank template below.

- **Decision:** DA-02 — Q-01 Actor/Owner Separation Principle.
- **Owner decision:** **APPROVED — L1 DESIGN ONLY.**
- **Approved principles:** `ui` is a transport/service actor, not a memory owner; the Gateway must not trust a client-supplied `owner`; ownership must come from a trusted server-side application-profile-to-memory-owner mapping contract.
- **Mapping status:** `OPEN — REQUIRES A DOCUMENTED, VERIFIED CONTRACT AND INDEPENDENT REVIEW`.
- **Limitations:** no implementation; no Gateway-enforcement proof; no cache/index/database/storage/backup/restore isolation; no Natasha-private access; no change to Natasha ownership or sharing; no Broker/Companion implementation; no security acceptance; no blocker closure; no production release; no new runtime privilege.
- **DA-01:** remains **APPROVED — L1 DESIGN ONLY**; DA-02 does not supersede it.
- **Other decisions:** DA-03–DA-09, DC-01–DC-07, DO-01–DO-09, and B-01–B-20 are unchanged.

## 1. Owner identity and date

- Owner: ____________________
- Date: ____________________
- Authorization reference: ____________________

## 2. Category A — Design approval (`DA-01`–`DA-09`)

Select one: APPROVE / REJECT / REVISE / DEFER.

| ID | Decision | APPROVE | REJECT | REVISE | DEFER | Notes |
|---|---|---|---|---|---|---|
| DA-01 | Identity model separation | [ ] | [ ] | [ ] | [ ] | |
| DA-02 | Q-01 actor/owner separation principle | [ ] | [ ] | [ ] | [ ] | |
| DA-03 | Q-04 initial restricted regular UI allowlist | [ ] | [ ] | [ ] | [ ] | |
| DA-04 | Q-05 Tauri-mediated streaming | [ ] | [ ] | [ ] | [ ] | |
| DA-05 | Q-06 separate administrative boundary | [ ] | [ ] | [ ] | [ ] | |
| DA-06 | Q-07 own/shareable; Natasha denied | [ ] | [ ] | [ ] | [ ] | |
| DA-07 | Q-09 Home-first navigation | [ ] | [ ] | [ ] | [ ] | |
| DA-08 | Q-12 WCAG/RTL acceptance plan | [ ] | [ ] | [ ] | [ ] | |
| DA-09 | Q-13 defer complex studios | [ ] | [ ] | [ ] | [ ] | |

## 3. Category B — Conditional design decisions (`DC-01`–`DC-07`)

Select one: KEEP PENDING / APPROVE CONDITIONALLY / REJECT / REVISE.

**Mandatory clarification:** Conditional approval is design approval only. It does not authorize implementation. Satisfaction of conditions requires a subsequent explicit owner decision before implementation.

| ID | Decision | KEEP PENDING | APPROVE CONDITIONALLY | REJECT | REVISE | Condition/notes |
|---|---|---|---|---|---|---|
| DC-01 | Q-03 sidecar handshake | [ ] | [ ] | [ ] | [ ] | |
| DC-02 | Q-01 app-profile-to-memory-owner mapping | [ ] | [ ] | [ ] | [ ] | |
| DC-03 | Q-04 full allowlist expansion | [ ] | [ ] | [ ] | [ ] | |
| DC-04 | Q-06 administrative authentication | [ ] | [ ] | [ ] | [ ] | |
| DC-05 | Q-05 streaming implementation/acceptance | [ ] | [ ] | [ ] | [ ] | |
| DC-06 | Q-07 cache/index isolation | [ ] | [ ] | [ ] | [ ] | |
| DC-07 | Q-12 executed accessibility acceptance | [ ] | [ ] | [ ] | [ ] | |

## 4. Category C — Open/deferred decisions (`DO-01` onward)

Select one: RETAIN OPEN / DEFER / REVISE / CLOSE ONLY AFTER EVIDENCE AND REQUIRED INDEPENDENT ACCEPTANCE.

| ID | Decision | RETAIN OPEN | DEFER | REVISE | CLOSE ONLY AFTER EVIDENCE AND ACCEPTANCE | Notes |
|---|---|---|---|---|---|---|
| DO-01 | Q-02 token lifetime | [ ] | [ ] | [ ] | [ ] | |
| DO-02 | Q-08 automation | [ ] | [ ] | [ ] | [ ] | |
| DO-03 | Q-10 Tkinter parity | [ ] | [ ] | [ ] | [ ] | |
| DO-04 | Q-11 performance | [ ] | [ ] | [ ] | [ ] | |
| DO-05 | Q-14 Windows verification environment | [ ] | [ ] | [ ] | [ ] | |
| DO-06 | Q-15 Tkinter retirement | [ ] | [ ] | [ ] | [ ] | |
| DO-07 | Administrative authentication | [ ] | [ ] | [ ] | [ ] | |
| DO-08 | App-profile mapping | [ ] | [ ] | [ ] | [ ] | |
| DO-09 | R6-A0.7 independent security acceptance | [ ] | [ ] | [ ] | [ ] | |

## 5. Owner acknowledgment of blocker register

This section acknowledges review only. It does not close any blocker.

- [ ] I have reviewed the B-01–B-20 register.
- [ ] I confirm that no blocker is considered closed merely by this acknowledgment.
- [ ] I confirm that each blocker retains its individual status.
- [ ] I confirm that closure requires the evidence and review defined for that blocker.

There is no single control to approve or close all twenty blockers.

## 6. Mandatory authorization confirmations

- [ ] Design approval does not authorize implementation.
- [ ] Conditional design approval does not authorize implementation.
- [ ] Implementation requires a separate, scope-specific explicit owner authorization.
- [ ] Security acceptance requires independent evidence and review.
- [ ] Production release is not authorized by this document.
- [ ] R6-A0.7 remains NOT ACCEPTED until independently closed.
- [ ] No technical or security blocker can be closed by owner acknowledgment alone.
- [ ] No Tkinter retirement is authorized.

## 7. Additional instructions

____________________________________________________________

## 8. Signature

____________________
