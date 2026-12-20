# R6-A0.17 — B-01 to B-20 Blocker Reference

## 1. Rule

Blockers are technical/security/implementation/evidence/policy items. They are not owner decision IDs. No blocker is closed by documentation, acknowledgment, design approval, or conditional approval.

## 2. B-01 — R6-A0.7 trusted issuer/capability boundary

- **Primary:** Critical Security Boundary.
- **Status:** **NOT ACCEPTED.**
- **Source findings:** importable `_DEFAULT_AUTHORITY`/`_TRUSTED_ISSUER`; readable `TrustedAuthority._secret`; public `trusted_test_issuer()`/`trusted_test_actor()`; test/evaluation/gate private minting; no audience/service binding; short TTL and secret isolation unverified.
- **Historical:** PASS only for supported threat model; hostile in-process Python not contained.
- **Closure:** independent reproduction, remediation, negative tests, secret isolation, independent review.
- **Blocks:** private-authority implementation, security acceptance, release.

## 3. B-02 to B-20

| ID | Title | Primary | Status | Closure evidence |
|---|---|---|---|---|
| B-02 | Windows Broker implementation | Implementation/Windows | UNIMPLEMENTED | service code, ACL, IPC, Windows tests |
| B-03 | Windows service identity/isolation | Windows/Identity | UNVERIFIED | SID/token/ACL/no-logon tests |
| B-04 | D-A6/N-01 verification | Windows | UNVERIFIED | VSA report or dedicated accounts |
| B-05 | Authenticode | Release/Implementation | UNIMPLEMENTED | signed artifacts + verification |
| B-06 | Natasha-private isolation | Data Privacy | POLICY/UNVERIFIED | UI/Gateway/Companion/Broker/cache/backup tests |
| B-07 | Broker signing/backup authority | Security Architecture | UNIMPLEMENTED | Broker-only negative tests |
| B-08 | Linux-only security claims | Policy | POLICY | Windows evidence; no false claim |
| B-09 | App-profile mapping | Identity/Authz | OPEN | protected mapping contract test |
| B-10 | TOCTOU executable identity | Security/Windows | UNRESOLVED | Windows race/replacement tests |
| B-11 | Administrative authentication | Identity/Governance | OPEN | mechanism + Windows tests |
| B-12 | Token lifetime | Security/Governance | OPEN | threat analysis + leakage/replay |
| B-13 | Tauri command surface | Security/Implementation | UNREVIEWED | command inventory/authz/negative tests |
| B-14 | Cache/index isolation | Data Privacy | UNVERIFIED | cross-owner/cross-visibility tests |
| B-15 | Audit integrity | Audit | UNVERIFIED | tamper/failure/fail-closed/redaction |
| B-16 | Performance | Performance/A11y | OPEN | reference hardware + P50/P95/P99 |
| B-17 | Tkinter parity | Implementation/Governance | OPEN | full matrix + parity tests |
| B-18 | WCAG/RTL | Performance/A11y | OPEN | executed tests + native review |
| B-19 | Windows environment | Windows/Environment | OPEN | real Windows 11 host/VM |
| B-20 | Broker/Companion implementation | Implementation/Windows | UNIMPLEMENTED | code + Windows tests + review |

## 4. Individual closure requirements

Each blocker requires:

1. Its own evidence.
2. Its own tests.
3. Independent review where security-relevant.
4. A status change only after evidence.
5. No bulk closure.

## 5. Release impact

B-01, B-02, B-03, B-04, B-05, B-06, B-07, B-09, B-10, B-11, B-12, B-13, B-14, B-15, B-18, B-19, and B-20 block security acceptance/release as applicable. B-16/B-17/B-18 are quality/release gates; B-08 is a policy prohibition.

## 6. Status

**20 BLOCKERS REFERENCED; NONE CLOSED.**
