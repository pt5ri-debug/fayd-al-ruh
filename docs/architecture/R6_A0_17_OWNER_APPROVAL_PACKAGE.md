# R6-A0.17 — Corrected Owner Approval Package

## 1. Purpose

Present **design-level** owner decisions. Approval is Level 1 (design) only. It does not authorize implementation, security acceptance, production release, or Git operations.

## 2. Package structure and count correction

R6-A0.16 counted seven Q decisions as design-eligible. This package uses **nine individually approvable design statements** (`DA-01`–`DA-09`).

The difference is transparent:

- `DA-01` and `DA-02` separately express the identity-model separation and the Q-01 actor/owner principle.
- `DA-03`–`DA-08` map to Q-04, Q-05, Q-06, Q-07, Q-09, and Q-12.
- `DA-09` records the Q-13 deferral as a scope decision.

Nine DA statements are **not** nine new Q approvals and **not** nine implementation approvals.

### Current owner decision status

| Decision | Status |
|---|---|
| DA-01 | **APPROVED — L1 DESIGN ONLY** |
| DA-02 | **APPROVED — L1 DESIGN ONLY** |
| DA-03–DA-09 | Awaiting explicit owner decision |
| DC-01–DC-07 | Unchanged conditional status |
| DO-01–DO-09 | Unchanged open/deferred status |
| B-01–B-20 | Unchanged individual blocker statuses |

## 3. Category A — Design decisions eligible for explicit approval

### DA-01 — Identity model separation

**Owner decision:** **APPROVED — L1 DESIGN ONLY.**

**Approved architectural separation:** seven distinct identities:

1. **OS User Identity** — the Windows operating-system user identity.
2. **Application Principal** — the application-level principal representing the application actor.
3. **UI Transport/Service Actor** — the technical `ui` actor used for UI-to-Gateway communication.
4. **Memory Owner** — the owner of memory data; memory ownership must not be determined from an untrusted client-supplied value.
5. **`fayd-admin`** — a distinct, protected administrative identity.
6. **Natasha Companion Service Identity** — a dedicated identity distinct from the ordinary application principal, UI actor, Broker identity, and `fayd-admin`.
7. **Broker Service Identity** — a dedicated identity distinct from the ordinary application principal, UI actor, Natasha Companion Service identity, and `fayd-admin`.

**Scope:** L1 architectural/design approval only.

**Explicit limitations:**

- Does not authorize implementation.
- Does not establish that any identity separation has been implemented or tested.
- Does not constitute security acceptance.
- Does not authorize production release.
- Does not authorize administrative authentication implementation.
- Does not authorize Broker or Natasha Companion implementation.
- Does not approve any Windows service account configuration.
- Does not approve Virtual Service Account compatibility or deployment.
- Does not approve the N-01 fallback account implementation.
- Does not close any security blocker.

**App-profile-to-memory-owner mapping:** remains

`OPEN — REQUIRES A DOCUMENTED, VERIFIED CONTRACT AND INDEPENDENT REVIEW`

DA-01 does **not** approve that mapping. No mapping is inferred or invented.

### DA-02 — Q-01 actor/owner separation principle

**Owner decision:** **APPROVED — L1 DESIGN ONLY.**

**Approved architectural principles:**

1. The technical `ui` actor is a transport/service actor, not a memory owner.
2. The Gateway must not trust a client-supplied `owner` value.
3. Memory ownership must be resolved through a trusted server-side application-profile-to-memory-owner mapping contract.
4. The mapping contract remains OPEN until documented, independently reviewed, and explicitly approved through its required process.
5. This approval grants no access to Natasha-private memory.
6. This approval does not grant any new runtime permission or privilege.

**Scope:** L1 architectural/design approval only. DA-02 does not supersede DA-01; both remain separately traceable.

**Explicit limitations:**

- Does not authorize implementation.
- Does not approve or close the app-profile-to-memory-owner mapping.
- Does not establish that Gateway enforcement exists or works.
- Does not establish cache, index, database, storage, backup, or restore isolation.
- Does not authorize access to Natasha-private memory.
- Does not authorize changes to Natasha's private ownership or sharing policy.
- Does not authorize Broker or Companion implementation.
- Does not constitute security acceptance.
- Does not close any security blocker.
- Does not authorize production release.

**App-profile-to-memory-owner mapping:** remains

`OPEN — REQUIRES A DOCUMENTED, VERIFIED CONTRACT AND INDEPENDENT REVIEW`

No mapping algorithm is selected, inferred, or approved.

### DA-03 — Q-04 initial restricted regular UI allowlist

**Recommended approval wording:** "I approve the initial restricted regular-user UI allowlist as design direction only."

- **Scope:** initial subset, L1.
- **Exclusions:** no allowlist expansion; no administrative commands; no generic Broker proxy; no arbitrary IPC forwarding; no implementation.
- **Remaining verification:** Tauri command inventory, per-command authorization, endpoint tests.

### DA-04 — Q-05 Tauri-mediated streaming architecture

**Recommended approval wording:** "I approve Tauri-mediated streaming as design direction; React must not receive the privileged token."

- **Scope:** L1.
- **Exclusions:** no implementation; no security acceptance; no token in URL or React.
- **Remaining verification:** token-leak, reconnect, cancellation, backpressure tests.

### DA-05 — Q-06 separate administrative IPC and identity boundary

**Recommended approval wording:** "I approve a separate administrative IPC and identity boundary, with per-command authorization and exclusion of privileged administration from the regular UI authority."

- **Scope:** L1 boundary.
- **Exclusions:** does not approve an administrative authentication mechanism, Windows Hello, OS credential selection, a secret-based alternative, admin UI implementation, actual administrative privileges, or Broker access implementation.
- **Remaining verification:** administrative authentication remains OPEN.

### DA-06 — Q-07 own/shareable access and Natasha-private denial policy

**Recommended approval wording:** "I approve the policy direction that own-memory access follows authenticated ownership, shareable-owner access follows explicit policy, Natasha-private memory remains denied to ordinary UI and shared-character actors, and promotion remains privileged."

- **Scope:** L1 policy.
- **Exclusions:** does not establish that implementation or isolation testing has succeeded.
- **Remaining verification:** Gateway, cache, index, Companion, Broker, storage, backup, and restore isolation evidence.

### DA-07 — Q-09 Home-first navigation

**Recommended approval wording:** "I approve the Home-first navigation order: Home, Chat, Characters, Memory, Learning, Knowledge, Automation, Monitoring, Settings, Administration."

- **Scope:** L1.
- **Exclusions:** administrative navigation visibility does not imply administrative access.
- **Remaining verification:** navigation tests.

### DA-08 — Q-12 WCAG 2.2 AA and RTL/LTR acceptance plan

**Recommended approval wording:** "I approve the accessibility acceptance plan and targets: WCAG 2.2 AA, Arabic RTL, English LTR, keyboard navigation, focus behavior, screen-reader support, contrast, zoom, bidirectional text, tables and forms, error announcements, and native desktop behavior."

- **Scope:** L1 plan.
- **Exclusions:** no accessibility acceptance is claimed.
- **Remaining verification:** executed evidence and native review.

### DA-09 — Q-13 deferral of complex studios

**Recommended approval wording:** "I approve deferring the complex Code, Presentation, Documents, Scene, Workplace, and Romance studios."

- **Scope:** L1 scope.
- **Exclusions:** does not authorize removal of existing functionality; does not authorize implementation of those studios.
- **Remaining verification:** per-studio design when scheduled.

## 4. Approval limits

Approving any DA item:

- approves design direction only;
- does not authorize code;
- does not close a blocker;
- does not accept security;
- does not authorize production;
- does not authorize Tkinter retirement;
- does not authorize Git operations.

## 5. Status

**DA-01 AND DA-02 APPROVED — L1 DESIGN ONLY. DA-03–DA-09 REMAIN AWAITING OWNER DECISION.**
