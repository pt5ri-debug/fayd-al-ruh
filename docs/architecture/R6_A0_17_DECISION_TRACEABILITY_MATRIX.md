# R6-A0.17 — Decision Traceability Matrix

## 1. Mapping types

- **Direct** — same subject, one-to-one.
- **Partial** — one part of a broader decision.
- **Derived** — a packaging statement derived from a Q decision.
- **Cross-reference** — related but not equivalent.
- **Superseded** — replaced only in stated scope.
- **Open** — unresolved.

## 2. DA-01 to DA-09

| DA | Subject | Q mapping | B mapping | Type | Status |
|---|---|---|---|---|---|
| DA-01 | Identity model separation | Q-01 partial | B-09 | Derived | **APPROVED — L1 DESIGN ONLY** |
| DA-02 | Q-01 actor/owner separation | Q-01 direct | B-09 | Direct | **APPROVED — L1 DESIGN ONLY** |
| DA-03 | Initial regular allowlist | Q-04 partial | B-13 | Direct | Design eligible |
| DA-04 | Tauri-mediated streaming | Q-05 direct | B-13 | Direct | Design eligible |
| DA-05 | Separate admin boundary | Q-06 partial | B-11 | Direct | Design eligible |
| DA-06 | Own/shareable/Natasha policy | Q-07 direct | B-06, B-14 | Direct | Design eligible |
| DA-07 | Home-first navigation | Q-09 direct | — | Direct | Design eligible |
| DA-08 | WCAG/RTL plan | Q-12 partial | B-18 | Direct | Plan only |
| DA-09 | Defer complex studios | Q-13 direct | — | Direct | Deferred |

### DA-01 owner approval trace

- **Owner decision:** **APPROVED — L1 DESIGN ONLY.**
- **Approved identities:** OS User Identity; Application Principal; UI Transport/Service Actor; Memory Owner; `fayd-admin`; Natasha Companion Service Identity; Broker Service Identity.
- **Approved boundary:** architectural separation only.
- **Unresolved:** app-profile-to-memory-owner mapping (`B-09` remains **OPEN**): `OPEN — REQUIRES A DOCUMENTED, VERIFIED CONTRACT AND INDEPENDENT REVIEW`.
- **No implementation, test, security acceptance, or blocker closure.**
- **At the time of the DA-01 record, DA-02–DA-09 were awaiting owner decision; DA-02 is now separately recorded below.**

### DA-02 owner approval trace

- **Owner decision:** **APPROVED — L1 DESIGN ONLY.**
- **Approved principles:** `ui` is a transport/service actor, not a memory owner; the Gateway must not trust a client-supplied `owner`; ownership must be resolved through a trusted server-side application-profile-to-memory-owner mapping contract.
- **Unresolved:** app-profile-to-memory-owner mapping (`B-09` remains **OPEN**): `OPEN — REQUIRES A DOCUMENTED, VERIFIED CONTRACT AND INDEPENDENT REVIEW`.
- **No implementation, Gateway-enforcement proof, isolation proof, Natasha access, security acceptance, or blocker closure.**
- **DA-01 remains approved and is not superseded.**
- **DA-03–DA-09 remain awaiting owner decision.**

## 3. DC-01 to DC-07

| DC | Subject | Q mapping | B mapping | Type | Status |
|---|---|---|---|---|---|
| DC-01 | Sidecar handshake | Q-03 | B-10 | Direct | Conditional |
| DC-02 | App-profile mapping | Q-01 | B-09 | Direct | Conditional |
| DC-03 | Full allowlist expansion | Q-04 | B-13 | Direct | Conditional |
| DC-04 | Administrative authentication | Q-06 | B-11 | Direct | Conditional |
| DC-05 | Streaming implementation/acceptance | Q-05 | B-13 | Direct | Conditional |
| DC-06 | Cache/index isolation | Q-07 | B-14 | Direct | Conditional |
| DC-07 | Executed accessibility acceptance | Q-12 | B-18 | Direct | Conditional |

## 4. DO-01 onward

| DO | Subject | Q mapping | B mapping | Type | Status |
|---|---|---|---|---|---|
| DO-01 | Token lifetime | Q-02 | B-12 | Direct | Open |
| DO-02 | Automation | Q-08 | — | Direct | Deferred |
| DO-03 | Tkinter parity | Q-10 | B-17 | Direct | Open |
| DO-04 | Performance | Q-11 | B-16 | Direct | Open |
| DO-05 | Windows environment | Q-14 | B-19 | Direct | Open |
| DO-06 | Tkinter retirement | Q-15 | B-17 | Direct | Open |
| DO-07 | Administrative authentication | Q-06 | B-11 | Direct | Open |
| DO-08 | App-profile mapping | Q-01 | B-09 | Direct | Open |
| DO-09 | R6-A0.7 acceptance | R6-A0.7 | B-01 | Direct | Open |

## 5. Q-01 to Q-15

| Q | Subject | DA/DC/DO | B | Status |
|---|---|---|---|---|
| Q-01 | Identity/actor/owner | DA-01, DA-02, DC-02, DO-08 | B-09 | DA-01 and DA-02 approved (L1); mapping OPEN |
| Q-02 | Token lifetime | DO-01 | B-12 | Open |
| Q-03 | Sidecar handshake | DC-01 | B-10 | Conditional; TOCTOU open |
| Q-04 | Allowlist | DA-03, DC-03 | B-13 | Initial design only |
| Q-05 | Streaming | DA-04, DC-05 | B-13 | Design only |
| Q-06 | Admin | DA-05, DC-04, DO-07 | B-11 | Boundary design; auth open |
| Q-07 | Memory policy | DA-06, DC-06 | B-06, B-14 | Design only |
| Q-08 | Automation | DO-02 | — | Deferred |
| Q-09 | Navigation | DA-07 | — | Design only |
| Q-10 | Tkinter parity | DO-03 | B-17 | Open |
| Q-11 | Performance | DO-04 | B-16 | Open/unmeasured |
| Q-12 | Accessibility | DA-08, DC-07 | B-18 | Plan only |
| Q-13 | Studios | DA-09 | — | Deferred |
| Q-14 | Windows env | DO-05 | B-19 | Open |
| Q-15 | Tkinter retirement | DO-06 | B-17 | Open |

## 6. B-01 to B-20

| B | Subject | Related decisions | Status |
|---|---|---|---|
| B-01 | R6-A0.7 trusted issuer boundary | DO-09 | NOT ACCEPTED |
| B-02 | Windows Broker implementation | Q-06, DO-05 | UNIMPLEMENTED |
| B-03 | Windows service identity/isolation | Q-06, DO-05 | UNVERIFIED |
| B-04 | D-A6/N-01 verification | Q-06, DO-05 | UNVERIFIED |
| B-05 | Authenticode | DO-05 | UNIMPLEMENTED |
| B-06 | Natasha-private isolation | DA-06, DC-06 | UNVERIFIED |
| B-07 | Broker signing/backup | Q-06 | UNIMPLEMENTED |
| B-08 | Linux-only claims | Q-14 | POLICY |
| B-09 | App-profile mapping | DA-01, DA-02, DC-02, DO-08 | OPEN |
| B-10 | TOCTOU | DC-01 | UNRESOLVED |
| B-11 | Admin authentication | DA-05, DC-04, DO-07 | OPEN |
| B-12 | Token lifetime | DO-01 | OPEN |
| B-13 | Tauri command surface | DA-03, DA-04, DC-03, DC-05 | UNREVIEWED |
| B-14 | Cache/index isolation | DA-06, DC-06 | UNVERIFIED |
| B-15 | Audit integrity | Q-07, Q-06 | UNVERIFIED |
| B-16 | Performance | DO-04 | OPEN |
| B-17 | Tkinter parity | DO-03, DO-06 | OPEN |
| B-18 | WCAG/RTL | DA-08, DC-07 | OPEN |
| B-19 | Windows environment | DO-05 | OPEN |
| B-20 | Broker/Companion implementation | Q-06, DO-05 | UNIMPLEMENTED |

## 7. Prior owner decisions

### P-01 to P-14

| ID | Subject | Traceability | Type | Status |
|---|---|---|---|---|
| P-01 | UI stack | DA-01/DA-04 cross-reference | Cross-reference | APPROVED |
| P-02 | Sidecar supervision | DC-01 cross-reference | Cross-reference | APPROVED |
| P-03 | UI actor | DA-02 cross-reference | Cross-reference | APPROVED |
| P-04 | C# Broker/Companion scope | DO-09/B-02/B-20 cross-reference | Cross-reference | APPROVED |
| P-05 | Signed .NET LTS | B-05 cross-reference | Cross-reference | APPROVED |
| P-06 | Rust pilot/D07 | D07 cross-reference | Cross-reference | APPROVED |
| P-07 | SQLite | — | Cross-reference | APPROVED |
| P-08 | JSON Schema/OpenAPI v1 | D11–D18 cross-reference | Cross-reference | APPROVED |
| P-09 | Authenticode/SBOM | B-05 cross-reference | Cross-reference | APPROVED |
| P-10 | Windows acceptance | DO-05/B-19 cross-reference | Cross-reference | APPROVED |
| P-11 | Tkinter retirement gate | DO-06/Q-15 cross-reference | Cross-reference | APPROVED |
| P-12 | No data migration this phase | — | Cross-reference | APPROVED |
| P-13 | WCAG 2.2 AA/RTL | DA-08/DC-07 cross-reference | Cross-reference | APPROVED |
| P-14 | Installer recovery/rollback | B-05 cross-reference | Cross-reference | APPROVED |

### D-A1 to D-A10

| ID | Subject | Traceability | Type | Status |
|---|---|---|---|---|
| D-A1 | Approved security/identity decision | Preserved; no renumbering | Cross-reference | APPROVED |
| D-A2 | Approved security/identity decision | Preserved; no renumbering | Cross-reference | APPROVED |
| D-A3 | Approved security/identity decision | Preserved; no renumbering | Cross-reference | APPROVED |
| D-A4 | Approved security/identity decision | Preserved; no renumbering | Cross-reference | APPROVED |
| D-A5 | Approved security/identity decision | Preserved; no renumbering | Cross-reference | APPROVED |
| D-A6 | Approved security/identity decision (D-A6/N-01 linkage) | N-01/B-04 cross-reference | Cross-reference | APPROVED |
| D-A7 | Approved security/identity decision | Preserved; no renumbering | Cross-reference | APPROVED |
| D-A8 | Approved security/identity decision | Preserved; no renumbering | Cross-reference | APPROVED |
| D-A9 | Approved security/identity decision | Preserved; no renumbering | Cross-reference | APPROVED |
| D-A10 | Approved security/identity decision | Preserved; no renumbering | Cross-reference | APPROVED |

### N-01, D11–D18, D07

| ID | Subject | Traceability | Type | Status |
|---|---|---|---|---|
| N-01 | Service-account fallback | B-04/B-19 | Cross-reference | APPROVED |
| D11 | `AccessDecision.action` optional | P-08 | Cross-reference | APPROVED |
| D12 | `AuditEvent.kind` flexible string | P-08 | Cross-reference | APPROVED |
| D13 | `MemoryPromotionResult.v1` | P-08 | Cross-reference | APPROVED |
| D14 | `MemoryQuery.owner` required | P-08 | Cross-reference | APPROVED |
| D15 | `contract_version` at API boundary | P-08 | Cross-reference | APPROVED |
| D16 | Packaging deferred | P-08 | Cross-reference | APPROVED |
| D17 | No mandatory standards validator | P-08 | Cross-reference | APPROVED |
| D18 | HTTP error mapping | P-08 | Cross-reference | APPROVED |
| D07 | Rust performance gate | P-06 | Cross-reference | APPROVED |
| D03 | UI direction | Limited supersession | Superseded (UI only) | LIMITED SUPERSESSION |

## 8. Status

**TRACEABILITY COMPLETE; DA-01 AND DA-02 APPROVED — L1 DESIGN ONLY; NO IMPLEMENTATION AUTHORIZED.**
