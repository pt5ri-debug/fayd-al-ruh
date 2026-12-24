# Phase 3-M.16E — Unified Graph Ownership Decisions, Owner Approvals & Dependency Roadmap

**Status:** Canonical consolidated owner approval record — **L1 architectural/design
approval only; not implemented.**
**Approval recorded:** 2026-12-24 (UTC).
**Baseline:** `main` @ `065e4d2ce9db227938ca1ac456f53e9337041f57` (M.16D merged).
**Predecessor analysis:** [`PHASE_3M_16D_GRAPH_OWNERSHIP_DECISIONS.md`](PHASE_3M_16D_GRAPH_OWNERSHIP_DECISIONS.md).
**Owner summary:** [`PHASE_3M_16D_OWNER_DECISION_SUMMARY.md`](PHASE_3M_16D_OWNER_DECISION_SUMMARY.md).
**Scope:** documentation consolidation, decision status, binding constraints, dependency
matrix, implementation gates, roadmap, and documentation acceptance criteria.
**Not authorized:** runtime source, tests, schemas, OpenAPI contracts, persistence
formats, databases, migrations, owner assignment, quarantine movement, export/import,
UI, API, Gateway, Tauri, Broker, Companion, Windows service, authentication, training,
model weights, production data, or production readiness.

---

## 1. Purpose and scope

M.16D established the evidence-backed analysis and recommended a direction for nine
interdependent KnowledgeGraph ownership decisions. M.16E records the owner's
subsequent approval of those directions and reconciles the supporting authorization
records.

This document is the **canonical consolidated approval record**. It does not rewrite
the M.16D analysis as though its recommendations were approved when it was written.
The M.16D document keeps its historical status and points here for the later approval.

M.16E is strictly documentation-only. It establishes:

- the owner's L1 architectural/design approval of D-01 through D-09;
- the owner's L1 policy approval of DA-06/Q-07;
- the owner's L1 scope approval of DA-09/Q-13;
- D-07 as an approved dependency that remains **OPEN** as a mapping/contract
  deliverable and is the hard prerequisite for implementation;
- the difference between design approval, implementation authorization, and
  independent security acceptance;
- the exact dependency matrix and staged roadmap.

It does **not** establish that graph ownership exists, that any partition or scope is
implemented, that isolation is verified, that Natasha-private data is protected at
runtime, that export/backup is safe, that Windows controls work, that a blocker is
closed, that security is accepted, or that the system is production-ready.

---

## 2. Approval provenance and date

**Recorded approval date:** 2026-12-24 (UTC).

**Provenance:** the repository owner's explicit M.16E delegation and approval
instruction. The owner directed that D-01 through D-09 be recorded as approved
architectural decisions, and that DA-06 and DA-09 be recorded as newly approved L1
decisions under the owner's latest explicit delegation. This is a **subsequent
approval record**, not a historical approval predating M.16D or R6-A0.17.

No signature, identity proof, or approval mechanism beyond the owner's explicit
instruction is claimed. No approval date is attributed to earlier documents that did
not state one.

### 2.1 Three separate levels

| Level | What it means | What it does not mean |
|---|---|---|
| **L1 — Architectural/design approval** | The owner approves the direction, boundaries, and constraints recorded here. | Implementation, security acceptance, production readiness, blocker closure, or data movement. |
| **L2 — Implementation authorization** | A later, separate authorization names the exact files, tests, boundaries, exclusions, rollback, and Git permissions for a scoped change. | Security acceptance or production release. |
| **L3 — Independent security acceptance** | Independent evidence after implementation demonstrates the required identity, isolation, denial, audit, backup, and platform behavior. | Permission to implement or to release. |

M.16E grants **L1 only**. L2 and L3 remain absent.

---

## 3. Consolidated D-01 through D-09 decision matrix

| Decision | Final M.16E status | Binding direction | Dependency / gate |
|---|---|---|---|
| **D-01** Graph storage model | **APPROVED — L1** | Option C, Hybrid: one mutable physical graph partition per owner + one separate read-only `system_shared` partition; no shared mutable graph | D-07 before implementation; L2 and L3 remain required |
| **D-02** System and seed knowledge | **APPROVED — L1** | Option C, Isolated Projection: one authoritative `system_shared` copy, bounded read-only projection, no full duplication | D-07 and the D-03 trusted validator |
| **D-03** Cross-ownership relations | **APPROVED — L1** | Option B: persona-owned relation may reference a `system_shared` entity only through a strict trusted validator; persona-to-persona denied | D-07; trusted scope and endpoint validator |
| **D-04** Main-model promotion | **APPROVED — L1** | Option B: explicit copied promotion with provenance, revocation, and audit; no automatic live merge | D-07; promotion authority and provenance |
| **D-05** Ownerless legacy learned knowledge | **APPROVED — L1** | Option B: quarantine all ownerless records; no automatic owner assignment; adoption only with verified provenance and explicit approval | No data movement in M.16E; verified provenance for future adoption |
| **D-06** Graph export authorization | **APPROVED — L1** | Option C: separate administrative backup, owner export, and promoted-export scopes; backup authority is not read authority | D-07; export authorization, manifests, and backup model |
| **D-07** Application Profile to Memory Owner mapping | **APPROVED — HARD PREREQUISITE; MAPPING OPEN** | The dependency and its acceptance requirements are approved; the mapping contract is not resolved and must not be guessed | Separate contract design and independent identity/authorization review |
| **D-08** User-facing graph sharing | **APPROVED — L1** | Option C, staged: internal audited capability first; read-only view later; explicit controls last | D-07, Q-07, DA-03/DA-07 amendments, security and UI approval |
| **D-09** Persistence cutover | **APPROVED — L1** | Option B, staged compatibility: continue v2 writes, v1 read-only import, detect/quarantine ambiguous legacy stores, no bulk migration now | D-07; legacy inventory and safe import controls |

**DA-06** is separately **APPROVED — L1 POLICY ONLY**. **DA-09** is separately
**APPROVED — L1 SCOPE ONLY**. Neither is an implementation or security-acceptance
decision.

---

## 4. Binding constraints by decision

### D-01 — Graph storage model

**Approved direction:** Option C, Hybrid.

- One mutable physical graph partition per owner.
- One separate, read-only `system_shared` partition.
- No shared mutable graph.
- A future `GraphScope`/`GraphView` composition must be authorized by trusted
  server-side identity.
- A persona sees its own partition and read-only system knowledge.
- The main model sees its own partition, read-only system knowledge, and only
  records explicitly promoted into its own partition.
- No scope may combine two persona partitions.
- Natasha's private partition remains inaccessible to ordinary actors, including the
  main model, before any path is opened.
- Partition identity is structural, not `metadata["owner"]`.
- Existing v2 generation persistence and M.16B transaction behavior must be
  preserved.
- This decision alone authorizes no schema change and no new graph storage category.

### D-02 — System and seed knowledge

**Approved direction:** Option C, Isolated Projection.

- Keep one authoritative system knowledge copy in `system_shared`.
- Do not duplicate the complete system graph into each owner partition.
- A future `GraphView` may expose only the bounded system entities and evidence
  required by an authorized query.
- Projection is read-only and may carry a system revision or digest.
- Projection must never become an owner-writable copy.
- `Ontology`, `KnowledgeGraph`, and `LearnedKnowledgeStore` remain distinct domains
  with distinct lifecycles.
- Seeded ontology is system-controlled and read-only in the target architecture.
- Persona-specific extensions remain owner-scoped or follow an explicitly approved
  promotion path.
- D-03 validation is required before a persona relation may reference a system
  entity.

### D-03 — Cross-ownership relations

**Approved direction:** Option B.

A persona-owned relation may reference a `system_shared` entity only through a
strict trusted validator. The following constraints are mandatory:

1. Relation-writer authority is resolved server-side from a trusted actor.
2. The writer's scope must be allowed to read the system endpoint at its recorded
   revision.
3. Persona-to-persona relations are denied.
4. Relations must not reference another persona's entities, evidence, beliefs, or
   relations.
5. Attached evidence must belong to the relation owner or `system_shared`.
6. Natasha-private targets are denied directly and through aliases.
7. Audit the actor, owner partition, system revision, relation ID, and evidence IDs
   without recording private content.
8. Hidden endpoints must appear unavailable or redacted without disclosing their
   labels, owner, or existence.
9. Relation IDs are not capabilities and must not become existence oracles.
10. Traversal may cross into `system_shared`, never another persona partition.
11. System-object deletion must not cascade into persona partitions.
12. Persona relations may be deactivated by their owner; system entities remain under
    system-administrator authority.

### D-04 — Main-model promotion

**Approved direction:** Option B, Explicit Copy with Provenance.

- Promotion creates new records in the main model's own partition.
- Source records remain unchanged.
- Every promoted record must record the source owner, partition, object ID, source
  revision/digest, record type, shareable evidence references or explicit
  evidence-redaction state, promotion actor, authorization decision, timestamp,
  approval reference, target ID, and lifecycle status.
- Promotion, re-promotion, revocation, and refusal are auditable.
- Revocation marks promoted targets revoked or superseded; it does not silently erase
  history.
- A source change requires a new explicit promotion.
- Live projection is not the default. It may be considered later only as a
  transient, request-scoped, non-cacheable view under separate approval.
- Never promote Natasha-private content or private evidence.

This decision does not change the existing memory-read policy. The main model may
still read a shareable persona's memory through `core.learning_isolation.decide`;
graph promotion is the separate durable-copy mechanism for graph knowledge.

### D-05 — Ownerless legacy learned knowledge

**Approved direction:** Option B, Quarantine.

- Preserve all ownerless legacy records.
- Do not automatically assign them to `fayd_al_ruh` or any other owner.
- Quarantine is read-only and excluded from normal retrieval, learning,
  `GraphScope`, and ontology loading.
- Record source path/hash, import time, importing actor, per-record hash, and the
  absence of provenance.
- Adoption requires all documented provenance evidence and explicit authorized
  approval.
- Unresolved records remain isolated indefinitely.
- No deletion or destructive migration is authorized.

This is an architectural disposition decision only. M.16E performs no quarantine
movement, copy, or legacy-data operation.

### D-06 — Graph export authorization

**Approved direction:** Option C, Separate Scopes.

Three independent future scopes are approved as design directions:

1. **`graph.backup.admin`**
   - `fayd-admin` only.
   - Full owner partitions plus `system_shared` and a manifest.
   - Administrative backup authority is not ordinary graph-read authority.
2. **`graph.export.owner`**
   - Trusted owner actor only.
   - Own partition, system-reference manifest/digest, and provenance.
   - Never another persona's partition.
3. **`graph.export.promoted`**
   - Main model's own partition and explicitly promoted records with provenance.
   - Never live shareable persona partitions or Natasha.

Every export must include scope, owner, schema, partitions, counts, hashes,
redactions, revisions, actor, timestamp, and approval reference.

Restore must validate matching scope and owner. A backup from one owner must not be
restored into another owner.

Raw `KnowledgePersistence` APIs are not export-authorization interfaces.

Encryption-at-rest remains deferred under the existing D06 decision. The
plaintext-backup risk is recorded and must be reconsidered before any sync or cloud
use. M.16E does not approve an encryption implementation.

### D-07 — Application Profile to Memory Owner mapping

**Approved direction:** HARD PREREQUISITE, NOT YET RESOLVED.

The decision approves the mandatory dependency and its acceptance requirements. It
does not approve a guessed mapping or claim that the mapping already exists.

A separate D-07 task must establish:

1. A documented contract mapping an authenticated application profile to exactly one
   Memory Owner.
2. A trusted server-side resolver that does not derive ownership from HTTP payloads,
   local settings, filenames, metadata, or caller-supplied owner strings.
3. Fail-closed behavior for unknown, ambiguous, stale, revoked, or invalid profiles.
4. Audited profile/mapping changes and an explicit revocation path.
5. Test vectors for profile switching, session expiry, concurrent profiles,
   private-owner refusal, and client-supplied owner forgery.
6. Independent identity/authorization review.

Until D-07 is completed and independently reviewed:

- no `GraphSession`, `GraphScope`, or `GraphView` implementation;
- no graph owner parameter or graph API endpoint;
- no graph UI sharing control;
- no migration or owner assignment;
- no implementation of D-01 through D-06, D-08, or D-09 that depends on trusted
  owner resolution.

The mapping remains **OPEN**. D-07 is the next separate work phase after M.16E is
merged.

### D-08 — User-facing graph sharing

**Approved direction:** Option C, Staged.

- **Stage 1:** internal audited capability only, and only after D-07 and the required
  policy/security approvals.
- **Stage 2:** a read-only "what is shared" view only after the required DA-07
  navigation and DA-03 allowlist amendments are separately approved.
- **Stage 3:** explicit per-character sharing controls require separate design and
  security approval, including scope, revocation, and audit.
- No UI, route, or allowlist expansion is authorized by M.16E.

### D-09 — Persistence cutover

**Approved direction:** Option B, Staged Compatibility.

- Continue schema v2 writes under the existing generation-based persistence model.
- Retain v1 as read-only import compatibility during a controlled period.
- No bulk migration now.
- Detect and quarantine ambiguous pre-marker legacy stores before any first-save
  operation that could overwrite legacy namespaces.
- Require ownership review and D-07 before any owner-specific import or cutover.
- Do not invent a retirement date; record it as a future parameter requiring a
  separate decision.
- Preserve M.16B rollback and M.16C atomic generation-publication guarantees.

---

## 5. DA-06 and DA-09 — Newly approved owner decisions

### DA-06 — Q-07 own/shareable access and Natasha-private denial policy

**Owner decision:** **APPROVED — L1 POLICY ONLY.**

**Approval provenance:** the owner's latest explicit delegation recorded in M.16E,
2026-12-24 (UTC). This is a subsequent approval, not a historical approval predating
this task.

**Approved policy direction:**

> "I approve the policy direction that own-memory access follows authenticated
> ownership, shareable-owner access follows explicit policy, Natasha-private memory
> remains denied to ordinary UI and shared-character actors, and promotion remains
> privileged."

**Preserved restrictions:**

- Own-memory access follows authenticated ownership.
- Shareable-owner access follows explicit policy and trusted authorization.
- Natasha-private memory remains denied to ordinary UI and shared-character actors.
- Promotion remains privileged and subject to its existing approval boundary.
- No implementation, isolation success, or security acceptance is implied.
- Gateway, cache, index, Companion, Broker, storage, backup, and restore isolation
  still require evidence.
- DA-10 does not supersede or alter DA-06/Q-07.

### DA-09 — Q-13 deferral of complex studios

**Owner decision:** **APPROVED — L1 SCOPE ONLY.**

**Approval provenance:** the owner's latest explicit delegation recorded in M.16E,
2026-12-24 (UTC). This is a subsequent approval, not a historical approval predating
this task.

**Approved deferral applies to:** Code, Presentation, Documents, Scene, Workplace,
and Romance.

**Preserved restrictions:**

- Deferral does not authorize removal of existing functionality.
- Deferral does not authorize implementation of those studios.
- Each studio requires its own design when scheduled.
- Existing project capabilities and data must be preserved.
- DA-09 is not a code-change authorization.

---

## 6. Dependency matrix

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

No row in this matrix grants L2 implementation authorization.

---

## 7. Preserved prior work and exclusions

The approval preserves:

- M.16B transaction and rollback guarantees.
- M.16C generation-based persistence integrity.
- Existing memory ownership and authorization boundaries.
- Natasha's private-owner denial before path resolution.
- `MemorySession` and `StorageRegistry` as existing authoritative components within
  their established domains.
- No replacement or parallel memory-management architecture.
- No conflation of `Ontology`, `KnowledgeGraph`, and `LearnedKnowledgeStore`.
- No automatic ownership assignment to legacy records.
- No assumption that graph ownership is already implemented.
- No assumption that Linux tests prove Windows security controls.
- No changes to existing security blocker states.
- The D06 encryption-at-rest deferral.

M.16E does not authorize:

- runtime source code, tests, fixtures, schemas, OpenAPI contracts, serialized
  persistence formats, configuration, dependencies, databases, or persistent stores;
- graph ownership implementation, memory-owner mapping implementation, or a
  `GraphSession`/`GraphScope`/`GraphView`;
- quarantine movement, legacy adoption, owner assignment, migration, import, export,
  or backup/restore;
- UI, API, Gateway, Tauri, Broker, Companion, Windows service, or authentication
  changes;
- training, model downloads, production-data access, or security acceptance.

---

## 8. Staged implementation roadmap

The design directions are approved, but the following is a **dependency order**, not
an implementation authorization.

1. M.16E documentation consolidation and merge.
2. D-07 contract design and evidence assessment.
3. Independent D-07 identity/authorization review.
4. Only after D-07 acceptance: detailed implementation planning for graph partitions
   and trusted scope resolution.
5. D-03 cross-partition validator and scoped read/traversal design.
6. D-04 explicit promotion design and provenance.
7. D-05 legacy quarantine implementation planning, preserving source data.
8. D-09 staged compatibility and safe legacy detection.
9. D-06 backup/export/restore scopes and manifests.
10. D-08 staged sharing UX only after all prerequisite approvals.

Later roadmap items are not authorized for implementation merely because their design
directions are approved.

---

## 9. Acceptance criteria for the M.16E documentation phase

- The canonical approval record exists and is linked from the architecture index.
- D-01 through D-09 show one consistent final status: **APPROVED — L1**.
- D-07 remains explicitly **OPEN** as a mapping/contract deliverable and the hard
  prerequisite.
- DA-06 is recorded as **APPROVED — L1 POLICY ONLY** with the exact approved policy
  direction and restrictions.
- DA-09 is recorded as **APPROVED — L1 SCOPE ONLY** with the exact studio list and
  restrictions.
- M.16D retains its historical analysis and recommendation provenance while linking
  to the subsequent M.16E approval.
- The M.16D owner summary and dependency matrix agree with this record.
- The R6 authorization boundaries and owner approval package agree on DA-06/DA-09
  status and do not alter other decisions or blocker states.
- No text implies implementation, security acceptance, production readiness, or
  blocker closure.
- Markdown headings, tables, and internal links are valid.
- `git diff --check` is clean.
- The final diff contains only authorized Markdown documentation files.
- Existing lightweight documentation validation passes.
- Required CI passes before merge.

---

## 10. Traceability

| Record | Role |
|---|---|
| [`PHASE_3M_16D_GRAPH_OWNERSHIP_DECISIONS.md`](PHASE_3M_16D_GRAPH_OWNERSHIP_DECISIONS.md) | Historical M.16D analysis, evidence, alternatives, and recommendations; now points here for approval. |
| [`PHASE_3M_16D_OWNER_DECISION_SUMMARY.md`](PHASE_3M_16D_OWNER_DECISION_SUMMARY.md) | Reconciled summary and dependency matrix. |
| [`R6_A0_17_AUTHORIZATION_BOUNDARIES.md`](R6_A0_17_AUTHORIZATION_BOUNDARIES.md) | DA-06 and DA-09 reconciled; all other statuses preserved. |
| [`R6_A0_17_OWNER_APPROVAL_PACKAGE.md`](R6_A0_17_OWNER_APPROVAL_PACKAGE.md) | DA-06 and DA-09 approval provenance and scope reconciled. |
| [`README.md`](README.md) | Architecture index and decision register. |

---

## 11. Explicit non-claims

M.16E does **not** establish any of the following:

- that a graph partition, `GraphScope`, `GraphView`, owner resolver, or graph API
  exists;
- that `KnowledgeGraph`, `Ontology`, or `LearnedKnowledgeStore` already enforce
  ownership;
- that Natasha-private data is protected at runtime;
- that export, backup, restore, quarantine, or promotion is implemented;
- that a legacy record has been assigned, adopted, moved, or deleted;
- that a security blocker is closed or that R6-A0.7 is accepted;
- that Linux evidence proves Windows behavior;
- that encryption-at-rest is approved or implemented;
- that L2 implementation authorization exists;
- that L3 independent security acceptance exists;
- that the project is production-ready.

**M.16E is documentation-complete after merge. The next separate task is D-07 contract
design and identity/authorization evidence assessment. No graph ownership
implementation is authorized until D-07 is independently reviewed and accepted.**
