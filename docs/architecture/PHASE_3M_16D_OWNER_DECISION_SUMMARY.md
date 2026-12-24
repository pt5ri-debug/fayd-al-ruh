# Phase 3-M.16D — Owner Decision Summary

**Status at M.16D:** Decision package only. **No implementation is authorized.**
**Subsequent approval (M.16E, 2026-12-24):** D-01–D-09 are **APPROVED — L1 architectural/design only**; D-07 remains a **HARD PREREQUISITE; MAPPING OPEN**; DA-06 is **APPROVED — L1 POLICY ONLY**; DA-09 is **APPROVED — L1 SCOPE ONLY**.
**Canonical approval record:** [`PHASE_3M_16E_GRAPH_OWNERSHIP_APPROVALS.md`](PHASE_3M_16E_GRAPH_OWNERSHIP_APPROVALS.md).
**Baseline at M.16D:** `main` @ `f450057ff4bf1e394adb4b267805145ed91a86d4`.
**Full analysis:** [`PHASE_3M_16D_GRAPH_OWNERSHIP_DECISIONS.md`](PHASE_3M_16D_GRAPH_OWNERSHIP_DECISIONS.md).

---

## 1. What the owner was asked to decide at M.16D

At M.16D, the graph had no owner or visibility model, while memory and learning
already had a strong owner boundary. This package asked for a decision on nine
interdependent architecture choices before any `GraphSession`, `GraphScope`,
ownership enforcement, schema change, migration, export, or UI work began.

**M.16E update:** the owner subsequently approved D-01–D-09 at L1
architectural/design level only. D-07 remains a hard prerequisite whose mapping is
still OPEN. The recommended defaults below are now the approved design direction,
not implemented behavior.

---

## 2. Recommended defaults and M.16E status

| Decision | Recommended default | Alternative the owner may choose | What approval would authorize | M.16E status |
|---|---|---|---|---|
| **D-01 Graph storage** | **Hybrid:** one owner-scoped graph partition per owner + one read-only `system_shared` partition; a scoped view composes them | A: one shared graph with per-object metadata; B: per-owner stores without a system partition | Design of owner partitions and a canonical graph path; **not** implementation | **APPROVED — L1** |
| **D-02 System/seed knowledge** | One immutable `system_shared` partition; no full duplication; bounded read-only projection | Duplicate system objects into every owner; deny system references | Design of system partition and read-only projection | **APPROVED — L1** |
| **D-03 Cross-owner relations** | Persona-owned relation may reference a `system_shared` entity only, under strict endpoint/evidence/lifecycle rules; persona-to-persona denied | Deny all cross-partition relations | Design of the cross-partition reference validator | **APPROVED — L1** |
| **D-04 Main-model promotion** | Explicit **copied** promotion with provenance, revocation, and audit; no automatic live merge | Live read-only projection; hybrid copy + transient comparison | Design of graph promotion contract and manifest | **APPROVED — L1** |
| **D-05 Legacy learned knowledge** | **Quarantine all** ownerless records; adopt only with all four provenance requirements; never silently assign to `fayd_al_ruh` | Delete; assign to main model | Design of quarantine and adoption process | **APPROVED — L1** |
| **D-06 Graph export** | Separate scopes: `fayd-admin` backup, owner export, main-model promoted export | Admin-only full export; main-model own export only | Design of export/restore authorization and manifest | **APPROVED — L1** |
| **D-07 Profile-to-owner mapping** | **Hard prerequisite:** no graph ownership implementation until the mapping is documented, verified, and independently reviewed | Proceed on a configured actor string | Nothing beyond continued design work; this is a gate | **APPROVED — HARD PREREQUISITE; MAPPING OPEN** |
| **D-08 User sharing** | Staged: internal capability first; explicit UI controls only after separate approvals | Internal-only forever; UI now | No UI is authorized by this package | **APPROVED — L1** |
| **D-09 Persistence cutover** | Staged compatibility: v2 writes, v1 read-only import, pre-marker detection, quarantine, no in-place migration now | Disable v1 writes immediately; in-place migration now | Design of compatibility/import path only | **APPROVED — L1** |

### 2A. Dependency matrix

| Decision | Status | Dependency / gate |
|---|---|---|
| D-01 | APPROVED — L1 | D-07 before implementation |
| D-02 | APPROVED — L1 | D-07 and D-03 validator |
| D-03 | APPROVED — L1 | D-07; trusted scope and endpoint validator |
| D-04 | APPROVED — L1 | D-07; promotion authority and provenance |
| D-05 | APPROVED — L1 | No data movement in M.16E; verified provenance for future adoption |
| D-06 | APPROVED — L1 | D-07; export authorization and backup model |
| D-07 | APPROVED — HARD PREREQUISITE; OPEN | Separate contract design and independent review |
| D-08 | APPROVED — L1 | D-07, Q-07, DA-03/DA-07 amendments, security/UI approval |
| D-09 | APPROVED — L1 | D-07; legacy inventory and safe import controls |
| DA-06 | APPROVED — L1 POLICY | Runtime enforcement and isolation evidence remain unverified |
| DA-09 | APPROVED — L1 SCOPE | Per-studio design remains deferred |

---

## 3. Historical owner response form (M.16D)

This blank form is preserved as M.16D provenance. It is not the current status.
The subsequent approval is recorded in §2A and in the
[M.16E canonical record](PHASE_3M_16E_GRAPH_OWNERSHIP_APPROVALS.md).

At M.16D, the owner could approve, reject, or defer each decision independently. A
rejection had to stop dependent design work; it must not be silently replaced by an
alternative.

| Decision | Approve recommended | Choose alternative | Reject | Defer | Owner note / date |
|---|---|---|---|---|---|
| D-01 | [ ] | [ ] Option A / [ ] Option B | [ ] | [ ] | |
| D-02 | [ ] | [ ] Duplicate / [ ] Deny refs | [ ] | [ ] | |
| D-03 | [ ] | [ ] Deny all cross-partition | [ ] | [ ] | |
| D-04 | [ ] | [ ] Live projection / [ ] Hybrid | [ ] | [ ] | |
| D-05 | [ ] | [ ] Delete / [ ] Assign main | [ ] | [ ] | |
| D-06 | [ ] | [ ] Admin-only / [ ] Main-only | [ ] | [ ] | |
| D-07 | [ ] | — (gate) | [ ] | [ ] | |
| D-08 | [ ] | [ ] Internal-only / [ ] UI now | [ ] | [ ] | |
| D-09 | [ ] | [ ] Immediate v1 write disable / [ ] In-place now | [ ] | [ ] | |

**Approval signature:** ____________________  **Date:** __________

---

## 4. Non-negotiable conditions

These are not alternatives; they are conditions of any approved option:

1. Natasha remains private to ordinary actors, including the main model.
2. A caller-supplied owner string is never authorization.
3. `metadata["owner"]` is never authorization.
4. Graph membership never grants access.
5. A denied cross-owner write does not create, open, or modify the target.
6. A read/traversal cannot disclose another persona's private endpoint.
7. An ownerless record is never silently assigned to `fayd_al_ruh`.
8. Existing M.16B transaction/rollback behavior is preserved.
9. Existing M.16C generation publication, belief persistence, schema refusal, and
   staged restore behavior is preserved.
10. `core/learning_isolation.py`, `MemorySession`, and unified backup boundaries are
    not weakened.
11. No schema/migration/export/UI work is authorized by this package.
12. Implementation requires separate L2 authorization and L3 security acceptance.

---

## 5. Blocking dependency

**D-07 is a hard gate.** The current repository has:

- no trusted application-profile-to-memory-owner mapping contract;
- an OPEN application-profile-to-memory-owner mapping decision;
- a configured local API actor, not a profile mapping;
- `MemorySession` accepting an actor identity claim with a separate trusted
  capability.

M.16E records L1 design approval of D-01–D-09, but the owner did **not** approve
D-01–D-06 or D-08–D-09 as implementation work. Implementation remains blocked until
the D-07 mapping contract and independent review exist. Design analysis may continue.

---

## 6. What this package does not authorize

- Any file in `core/`, `api/`, `gui/`, `ai/`, `cli/`, `tests/`, `contracts/`, or
  `storage/` being changed.
- Any schema version, graph record, owner field, or migration.
- Any owner assignment, quarantine move, adoption, or legacy-data movement.
- Any graph export, backup, restore, or API endpoint.
- Any UI or allowlist change.
- Any change to Natasha's privacy or the memory API.
- Any implementation of D-01–D-09 or of DA-06/DA-09.
- Any commit, push, merge, or PR beyond the authorized M.16E documentation delivery.

The full document records the evidence, alternative trade-offs, invariants,
roadmap, acceptance criteria, and traceability. The owner should read §4 and §5 of
the full document before deciding.
