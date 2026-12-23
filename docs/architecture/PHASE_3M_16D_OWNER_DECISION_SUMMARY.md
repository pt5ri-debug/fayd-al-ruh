# Phase 3-M.16D — Owner Decision Summary

**Status:** Decision package only. **No implementation is authorized.**
**Baseline:** `main` @ `f450057ff4bf1e394adb4b267805145ed91a86d4`.
**Full analysis:** [`PHASE_3M_16D_GRAPH_OWNERSHIP_DECISIONS.md`](PHASE_3M_16D_GRAPH_OWNERSHIP_DECISIONS.md).

---

## 1. What the owner is being asked to decide

The graph currently has no owner or visibility model, while memory and learning
already have a strong owner boundary. This package asks for a decision on nine
interdependent architecture choices before any `GraphSession`, `GraphScope`,
ownership enforcement, schema change, migration, export, or UI work begins.

**No decision below is final until the owner records approval.** The recommended
defaults are evidence-based proposals, not implemented behavior.

---

## 2. Recommended defaults

| Decision | Recommended default | Alternative the owner may choose | What approval would authorize |
|---|---|---|---|
| **D-01 Graph storage** | **Hybrid:** one owner-scoped graph partition per owner + one read-only `system_shared` partition; a scoped view composes them | A: one shared graph with per-object metadata; B: per-owner stores without a system partition | Design of owner partitions and a canonical graph path; **not** implementation |
| **D-02 System/seed knowledge** | One immutable `system_shared` partition; no full duplication; bounded read-only projection | Duplicate system objects into every owner; deny system references | Design of system partition and read-only projection |
| **D-03 Cross-owner relations** | Persona-owned relation may reference a `system_shared` entity only, under strict endpoint/evidence/lifecycle rules; persona-to-persona denied | Deny all cross-partition relations | Design of the cross-partition reference validator |
| **D-04 Main-model promotion** | Explicit **copied** promotion with provenance, revocation, and audit; no automatic live merge | Live read-only projection; hybrid copy + transient comparison | Design of graph promotion contract and manifest |
| **D-05 Legacy learned knowledge** | **Quarantine all** ownerless records; adopt only with all four provenance requirements; never silently assign to `fayd_al_ruh` | Delete; assign to main model | Design of quarantine and adoption process |
| **D-06 Graph export** | Separate scopes: `fayd-admin` backup, owner export, main-model promoted export | Admin-only full export; main-model own export only | Design of export/restore authorization and manifest |
| **D-07 Profile-to-owner mapping** | **Hard prerequisite:** no graph ownership implementation until the mapping is documented, verified, and independently reviewed | Proceed on a configured actor string | Nothing beyond continued design work; this is a gate |
| **D-08 User sharing** | Staged: internal capability first; explicit UI controls only after separate approvals | Internal-only forever; UI now | No UI is authorized by this package |
| **D-09 Persistence cutover** | Staged compatibility: v2 writes, v1 read-only import, pre-marker detection, quarantine, no in-place migration now | Disable v1 writes immediately; in-place migration now | Design of compatibility/import path only |

---

## 3. Owner response block

The owner may approve, reject, or defer each decision independently. A rejection
must stop dependent design work; it must not be silently replaced by an alternative.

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
- an OPEN DA-02 mapping decision;
- a configured local API actor, not a profile mapping;
- `MemorySession` accepting an actor identity claim with a separate trusted
  capability.

The owner must not approve D-01–D-06 or D-08–D-09 as implementation work until the
mapping contract and independent review exist. Design analysis may continue.

---

## 6. What this package does not authorize

- Any file in `core/`, `api/`, `gui/`, `ai/`, `cli/`, `tests/`, `contracts/`, or
  `storage/` being changed.
- Any schema version, graph record, owner field, or migration.
- Any owner assignment, quarantine move, adoption, or legacy-data movement.
- Any graph export, backup, restore, or API endpoint.
- Any UI or allowlist change.
- Any change to Natasha's privacy or the memory API.
- Any commit, push, merge, or PR beyond publishing this documentation package for
  review.

The full document records the evidence, alternative trade-offs, invariants,
roadmap, acceptance criteria, and traceability. The owner should read §4 and §5 of
the full document before deciding.
