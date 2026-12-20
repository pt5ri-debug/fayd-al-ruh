# R6-A0.17 — Q-01 to Q-15 Status Register

## 1. Status rules

`DESIGN APPROVED (L1)` is design direction only. `CONDITIONAL (L1)` is design direction subject to evidence and later owner confirmation. `OPEN`, `DEFERRED`, and `NOT ACCEPTED` have their ordinary meanings.

## Q-01 — Identity, actor, memory owner

- **Status:** DA-01 and DA-02 **APPROVED — L1 DESIGN ONLY**; app-profile mapping **OPEN**.
- **Mappings:** DA-01, DA-02, DC-02, DO-08; B-09.
- **DA-01 approved identities:** OS User Identity, Application Principal, UI Transport/Service Actor, Memory Owner, `fayd-admin`, Natasha Companion Service Identity, Broker Service Identity.
- **DA-02 approved principles:** `ui` is a transport/service actor, not a memory owner; the Gateway must not trust a client-supplied `owner`; ownership must be resolved through a trusted server-side application-profile-to-memory-owner mapping contract.
- **Preserved:** OS user, application principal, `ui` transport actor, memory owner, `fayd-admin` distinct.
- **Source-verified:** `MemorySession.actor` fixed; `ui` not a memory owner; `fayd_al_ruh` main owner; `decide` shareable; Natasha private.
- **Open:** app-profile→`fayd_al_ruh` mapping: `OPEN — REQUIRES A DOCUMENTED, VERIFIED CONTRACT AND INDEPENDENT REVIEW`.
- **Q-01 caveat:** approval of DA-01 and DA-02 is **not** approval of the app-profile mapping, Gateway enforcement, or isolation.
- **No implementation, test, security acceptance, Natasha access, or blocker closure.**

## Q-02 — Session token lifetime

- **Status:** OPEN.
- **Mappings:** DO-01; B-12.
- **Preserved:** 256-bit per-launch direction; 8h not approved.
- **Open:** max age, idle, renewal, rotation.
- **No numeric approval.**

## Q-03 — Sidecar handshake and process identity

- **Status:** CONDITIONAL (L1).
- **Mappings:** DC-01; B-10.
- **Preserved:** handle allowlist, first-instance pipe, DACL, remote reject, client identity, per-request binding, restart invalidation, backoff.
- **Open:** TOCTOU architectural risk; Windows verification.
- **No implementation.**

## Q-04 — Regular Gateway allowlist

- **Status:** DESIGN APPROVED (L1) initial subset.
- **Mappings:** DA-03, DC-03; B-13.
- **Preserved:** no admin/private; per-key settings; sanitized diagnostics; no Broker proxy.
- **Open:** Tauri command surface.
- **No expansion.**

## Q-05 — Streaming

- **Status:** DESIGN APPROVED (L1).
- **Mappings:** DA-04, DC-05; B-13.
- **Preserved:** Tauri-mediated; no token in React/URL/log; session-bound; cancel underlying; bounded backpressure; one terminal.
- **Open:** implementation/tests.

## Q-06 — Administrative authority

- **Status:** DESIGN APPROVED (L1 boundary); authentication OPEN.
- **Mappings:** DA-05, DC-04, DO-07; B-11.
- **Preserved:** separate IPC/identity/token/re-auth/per-command; no generic admin/Broker proxy.
- **Open:** Windows Hello/OS credential/secret selection.
- **No admin implementation.**

## Q-07 — Memory ownership/privacy

- **Status:** DESIGN APPROVED (L1).
- **Mappings:** DA-06, DC-06; B-06, B-14, B-15.
- **Preserved:** own-memory by authenticated owner; shareable policy; Natasha denied; promotion privileged.
- **Open:** app-profile mapping; cache/index/audit isolation tests.
- **No implementation or isolation claim.**

## Q-08 — Automation

- **Status:** DEFERRED.
- **Mappings:** DO-02.
- **Preserved:** future explicit scope/authz/sandbox/audit/cancel.
- **No implementation.**

## Q-09 — Navigation

- **Status:** DESIGN APPROVED (L1).
- **Mappings:** DA-07.
- **Order:** Home, Chat, Characters, Memory, Learning, Knowledge, Automation, Monitoring, Settings, Administration.
- **Administration is separate authority.**

## Q-10 — Tkinter parity

- **Status:** OPEN.
- **Mappings:** DO-03; B-17.
- **Required:** complete window/dialog/action/background/error/settings/keyboard/accessibility/RTL/LTR/workflow/security inventory.
- **No retirement or parity claim.**

## Q-11 — Performance

- **Status:** OPEN.
- **Mappings:** DO-04; B-16.
- **Required:** reference hardware, startup/UI/IPC/stream/search, P50/P95/P99, samples, methodology.
- **No measured claim.**

## Q-12 — Accessibility/localization

- **Status:** DESIGN APPROVED (L1 plan); acceptance OPEN.
- **Mappings:** DA-08, DC-07; B-18.
- **Required:** keyboard, focus, SR, contrast, zoom, bidi, tables/forms, error announcements, native desktop behavior.
- **No acceptance claim.**

## Q-13 — Complex studios

- **Status:** DEFERRED.
- **Mappings:** DA-09.
- **Scope:** Code, Presentation, Documents, Scene, Workplace, Romance.
- **No implementation or removal.**

## Q-14 — Windows environment

- **Status:** OPEN.
- **Mappings:** DO-05; B-19.
- **Required:** real Windows 11 host/VM; no local VM/ISO.
- **No Linux substitute.**

## Q-15 — Tkinter retirement

- **Status:** OPEN.
- **Mappings:** DO-06; B-17.
- **Required:** parity, tests, independent security review, rollback/recovery, no critical dependency, owner approval.
- **No retirement.**

## Summary

| Status | Q decisions |
|---|---|
| Design approved (L1) | Q-01 (DA-01 and DA-02 approved; mapping open), Q-04 initial, Q-05, Q-06 boundary, Q-07, Q-09, Q-12 plan |
| Conditional | Q-03 |
| Open | Q-02, Q-10, Q-11, Q-14, Q-15 |
| Deferred | Q-08, Q-13 |

No Q decision authorizes implementation or security acceptance.
