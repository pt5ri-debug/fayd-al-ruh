# R6-A0.17 — Decision Identifier Policy

## 1. Namespaces

| Prefix | Meaning | Owner |
|---|---|---|
| `DA-xx` | Category A design approval decisions | R6-A0.17 owner package |
| `DC-xx` | Category B conditional design decisions | R6-A0.17 owner package |
| `DO-xx` | Category C open/deferred owner decisions | R6-A0.17 owner package |
| `Q-xx` | Original architecture questions | R6-A0.13–A0.16 |
| `B-xx` | Technical/security/implementation blockers | R6-A0.15–A0.17 |
| `P-xx` | Previously approved platform decisions | Owner authority |
| `D-Ax` | Previously approved security/identity decisions | Owner authority |
| `N-01` | Service-account fallback | Owner authority |
| `Dxx` | Previously approved API/security contract decisions | Phase 1A/3M |

## 2. Rules

1. An identifier is never reused across namespaces.
2. `B-01` is not a decision ID.
3. `DA`, `DC`, `DO` do not replace `Q`; they map to it.
4. A `DA` approval is L1 design only.
5. A `DC` conditional approval is design only, subject to evidence and later owner confirmation.
6. A `DO` closure requires evidence and independent acceptance where applicable.
7. `B-xx` status is independent of any owner acknowledgment.
8. Historical IDs remain historical; no renumbering.

## 2A. DA-01 approval provenance

- **DA-01:** **APPROVED — L1 DESIGN ONLY** (owner decision recorded 2026-12-18).
- **Approved subject:** architectural separation of the seven identities: OS User Identity, Application Principal, UI Transport/Service Actor, Memory Owner, `fayd-admin`, Natasha Companion Service Identity, and Broker Service Identity.
- **Unresolved:** app-profile-to-memory-owner mapping remains `OPEN — REQUIRES A DOCUMENTED, VERIFIED CONTRACT AND INDEPENDENT REVIEW`.
- **No effect at the time of the DA-01 record:** DA-02–DA-09, DC-01–DC-07, DO-01–DO-09, B-01–B-20, and R6-A0.7 were unchanged.

## 2B. DA-02 approval provenance

- **DA-02:** **APPROVED — L1 DESIGN ONLY** (owner decision recorded 2026-12-18).
- **Approved subject:** Q-01 actor/owner separation: `ui` is a transport/service actor, not a memory owner; the Gateway must not trust a client-supplied `owner`; ownership must come from a trusted server-side application-profile-to-memory-owner mapping contract.
- **Unresolved:** app-profile-to-memory-owner mapping remains `OPEN — REQUIRES A DOCUMENTED, VERIFIED CONTRACT AND INDEPENDENT REVIEW`.
- **DA-01:** remains approved; DA-02 does not supersede it.
- **No effect:** DA-03–DA-09, DC-01–DC-07, DO-01–DO-09, B-01–B-20, and R6-A0.7 are unchanged.

## 3. D03 limited supersession

D03 is superseded **only** for UI direction:

- React + TypeScript + Tauri 2 is the approved primary UI direction.
- Tkinter remains transitional until functional parity and explicit owner approval for retirement.
- No other D03 scope is superseded.

## 4. Status vocabulary

- `APPROVED` — prior owner authority.
- `DESIGN APPROVED (L1)` — design direction only.
- `APPROVED — L1 DESIGN ONLY` — explicit owner approval of a named design statement; no implementation.
- `CONDITIONAL (L1)` — design direction subject to evidence and later owner confirmation.
- `OPEN` — no final decision.
- `DEFERRED` — not in current scope.
- `NOT ACCEPTED` — security/technical acceptance not granted.
- `UNVERIFIED` — no executed evidence.
- `UNIMPLEMENTED` — no code.
- `POLICY` — rule, not technical vulnerability.

## 5. Cross-reference rules

- A decision may map to multiple Q IDs only when explicitly stated.
- A blocker may be referenced by multiple decisions, but retains one primary register row.
- A design document may not close a `B-xx`.
- A test document may not close a `B-xx` without evidence.

## 6. Status

**POLICY DEFINED; NO IMPLEMENTATION AUTHORIZED.**
