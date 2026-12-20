# R6-A0.17 — Authorization Boundaries

## 1. Three levels

| Level | Meaning | Does not mean |
|---|---|---|
| L1 Design Approval | architecture/principles/boundaries | implementation, security acceptance, release |
| L2 Implementation Authorization | specific scoped file work | security acceptance, release |
| L3 Security Acceptance | independent evidence after implementation | implementation permission |

## 2. L1 — Design approval

Eligible for L1 approval:

- DA-01–DA-09 design statements. Only DA-01 and DA-02 are currently approved; DA-03–DA-09 remain awaiting owner decision.
- Conditional design direction DC-01–DC-07.
- Open/deferred DO-01–DO-09 status.

Does not approve:

- code or tests;
- security controls;
- blockers;
- production;
- Tkinter retirement;
- Git operations.

## 2A. DA-01 — seven identity boundaries (approved, L1 design only)

The owner approved the architectural separation of seven identities:

1. **OS User Identity** — Windows operating-system user identity.
2. **Application Principal** — application-level principal representing the application actor.
3. **UI Transport/Service Actor** — technical `ui` actor for UI-to-Gateway communication.
4. **Memory Owner** — owner of memory data; never determined from an untrusted client-supplied value.
5. **`fayd-admin`** — distinct, protected administrative identity.
6. **Natasha Companion Service Identity** — distinct from application principal, UI actor, Broker identity, and `fayd-admin`.
7. **Broker Service Identity** — distinct from application principal, UI actor, Natasha Companion Service identity, and `fayd-admin`.

**Architectural boundary vs runtime enforcement:** these are design boundaries. DA-01 does **not** establish that any separation is implemented, configured, tested, or independently accepted.

**Explicit exclusions:** no implementation; no administrative authentication implementation; no Broker or Natasha Companion implementation; no Windows service account configuration; no VSA compatibility/deployment; no N-01 fallback implementation; no blocker closure.

**App-profile-to-memory-owner mapping:** remains `OPEN — REQUIRES A DOCUMENTED, VERIFIED CONTRACT AND INDEPENDENT REVIEW`.

**Preserved restrictions:** Natasha Relay remains limited to the five approved operations; administrative authority remains separate; Broker authority remains protected.

The five Natasha Relay operations are exactly:

- `natasha.chat`
- `natasha.new_session`
- `natasha.current_session`
- `natasha.status`
- `natasha.cancel`

No expansion of these operations is authorized by DA-01 or DA-02.

## 2B. DA-02 — actor/owner separation (approved, L1 design only)

- The technical `ui` actor is a **transport/service actor**, not a memory owner.
- The Gateway must **not** trust a client-supplied `owner` value.
- Memory ownership must be resolved through a trusted **server-side** application-profile-to-memory-owner mapping contract.
- The mapping contract remains `OPEN — REQUIRES A DOCUMENTED, VERIFIED CONTRACT AND INDEPENDENT REVIEW`.
- The approval grants **no** access to Natasha-private memory and **no** new runtime permission or privilege.

**Design principle vs runtime enforcement:** DA-02 is a design principle. It does **not** establish that Gateway enforcement exists or works, nor cache/index/database/storage/backup/restore isolation.

**Explicit exclusions:** no implementation; no mapping approval; no Natasha ownership/sharing change; no Broker/Companion implementation; no security acceptance; no blocker closure; no production release.

**DA-01 relationship:** DA-01 remains approved; DA-02 does not supersede it. Both remain separately traceable.

## 3. L2 — Implementation authorization

Future authorization must identify:

- scope and decision IDs;
- exact files/components;
- permitted/prohibited changes;
- tests;
- preservation/rollback;
- Git permission (none by default);
- excluded data/subsystems;
- expiry/stop conditions.

No L2 is granted by R6-A0.17.

## 4. L3 — Security acceptance

Requires:

- independent evidence;
- executed tests;
- Windows evidence where applicable;
- R6-A0.7 closure;
- no open critical blocker;
- independent reviewer sign-off.

No L3 is granted.

## 5. Conditional approval meaning

`APPROVE CONDITIONALLY` means **conditional design approval only**, subject to listed evidence and subsequent owner confirmation. It does not authorize implementation, close a blocker, grant security acceptance, or authorize release.

## 6. Repository boundary

R6-A0.17 authorizes documentation-only changes:

- eight new Markdown files in `docs/architecture/`;
- one index update in `docs/architecture/README.md`.

It does not authorize source, tests, schemas, config, dependencies, database, services, or Git.

## 7. Status

**BOUNDARIES DEFINED; DA-01 AND DA-02 APPROVED — L1 DESIGN ONLY; NO IMPLEMENTATION AUTHORIZED.**
