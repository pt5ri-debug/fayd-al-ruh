# Phase 3-M.16D — KnowledgeGraph Ownership Architecture Decisions & Specification

**Status:** Historical M.16D analysis and decision specification — **not implemented**.
**Baseline at M.16D:** `main` @ `f450057ff4bf1e394adb4b267805145ed91a86d4` (M.16C merged).
**Owner approval at M.16D:** Pending. Every recommendation below was a **recommendation only** and did not authorize implementation.
**Subsequent approval (M.16E, 2026-12-24):** D-01–D-09 are **APPROVED — L1 architectural/design only**; D-07 remains a **HARD PREREQUISITE; MAPPING OPEN**. See [`PHASE_3M_16E_GRAPH_OWNERSHIP_APPROVALS.md`](PHASE_3M_16E_GRAPH_OWNERSHIP_APPROVALS.md). No implementation is authorized.
**Scope:** Architecture assessment, evidence, alternatives, recommended defaults, prerequisites, staged roadmap, and acceptance criteria.
**Not changed:** runtime source, tests, schemas, persistent formats, migrations, owner assignments, Natasha privacy, prior work.

---

## 1. Executive summary

KnowledgeGraph ownership is not yet implemented. The current `KnowledgeGraph` is a
single in-process graph without an owner, visibility, or authorization field on any
entity, relation, evidence record, or belief. The graph has integrity and
transaction guarantees from M.16A/M.16B/M.16C, but those guarantees are about
referential integrity, rollback, and persistence — not about who may read or write
which graph object.

The memory architecture already has a mature owner boundary:
`core.learning_isolation` is the single owner matrix, `MemorySession` fixes one
authenticated actor and authorizes every memory read/write, `StorageRegistry`
resolves owner-scoped paths, and `MemorySession` writes only to the actor's own
store. Graph ownership should reuse those concepts, not create a competing policy.

The largest verified gaps are:

1. `KnowledgeGraph` has no owner scope; its record classes have no owner field.
2. An owner-bound `LearningCoordinator` can write the one shared graph, recording the
   owner only on the audit event, not on the graph objects.
3. The answer path (`GroundedAssistant` / Jarvis feedback) has no actor identity and
   mutates the global ontology and the global `learned-knowledge` carry.
4. `KnowledgePersistence` takes any graph and any `Persistence` store; it has no
   owner, authorization, or export scope.
5. `StorageRegistry` has no graph category and `UnifiedBackupService` has no graph
   component.
6. The app-profile-to-memory-owner mapping required by DA-01/DA-02 remains OPEN;
   therefore graph ownership cannot be implemented yet.
7. Existing `learned-knowledge` records carry labels and confidence only — no owner,
   actor, timestamp, or evidence — so they are unverified ownerless legacy data.

**Recommendation headline:** adopt a **hybrid owner-partition model**: one
owner-scoped graph partition per owner, one read-only `system_shared` partition,
and a future `GraphScope`/`GraphView` that composes only the partitions an actor is
authorized to see. Do not put authorization in `metadata["owner"]`; keep the
partition identity and the trusted actor resolution structural.

### Recommendation table (M.16D historical status; M.16E approval recorded separately)

| Decision | Recommended default | M.16D status at authoring | M.16E current status |
|---|---|---|---|
| D-01 Graph storage model | Hybrid: owner-scoped physical graph partitions + one read-only `system_shared` partition; no shared mutable graph | **RECOMMENDED — PENDING AT M.16D** | **APPROVED — L1** |
| D-02 System and seed knowledge | One immutable `system_shared` partition; no full duplication; bounded read-only projection/reference only | **RECOMMENDED — PENDING AT M.16D** | **APPROVED — L1** |
| D-03 Cross-ownership relations | Persona-owned relation may reference a `system_shared` entity only; persona-to-persona reference denied | **RECOMMENDED — PENDING AT M.16D** | **APPROVED — L1** |
| D-04 Main-model promotion | Explicit copied promotion with provenance; no automatic live merge; live projection optional and later only | **RECOMMENDED — PENDING AT M.16D** | **APPROVED — L1** |
| D-05 Legacy learned knowledge | Quarantine all ownerless records; adopt only with reliable, verified provenance; never silently assign to `fayd_al_ruh` | **RECOMMENDED — PENDING AT M.16D** | **APPROVED — L1** |
| D-06 Graph export | Separate administrative backup and owner/persona export scopes; backup authority is not read authorization | **RECOMMENDED — PENDING AT M.16D** | **APPROVED — L1** |
| D-07 Profile-to-owner dependency | Hard prerequisite; no graph ownership implementation while the mapping is OPEN | **RECOMMENDED — PENDING AT M.16D** | **APPROVED — HARD PREREQUISITE; MAPPING OPEN** |
| D-08 User-facing sharing | Staged: internal capability first; explicit user controls only after identity, security, and UI approvals | **RECOMMENDED — PENDING AT M.16D** | **APPROVED — L1** |
| D-09 Persistence cutover | Staged compatibility: v2 writes, v1 read-only import, controlled adoption; no migration now | **RECOMMENDED — PENDING AT M.16D** | **APPROVED — L1** |

The M.16D status column is preserved as historical provenance. The M.16E column is
the current approval; see
[`PHASE_3M_16E_GRAPH_OWNERSHIP_APPROVALS.md`](PHASE_3M_16E_GRAPH_OWNERSHIP_APPROVALS.md).

---

## 2. Baseline and preserved work

### 2.1 Verified baseline

- The local and remote `main` are at
  `f450057ff4bf1e394adb4b267805145ed91a86d4`.
- M.16C merged with the commit title
  `Phase 3-M.16C: harden graph persistence integrity`.
- M.16B merged as `10c8fab` (`Phase 3-M.16B: fix graph rollback integrity and
  snapshot rebinding`).
- The final M.16C CI run was green: `9284 passed, 16 skipped` on Python 3.12 and
  3.13, `ruff` clean, `mypy` clean over 1257 files, and `evaluation` `overall
  0.9918 -> 0.9918`.
- M.16A's exact scope is not restated here; this package preserves the verified
  M.16B/M.16C behavior below and does not attribute undocumented M.16A work.

### 2.2 M.16B and M.16C behavior that must remain intact

| Area | Verified behavior | Evidence |
|---|---|---|
| Graph transaction/rollback | `KnowledgeIntegrator.integrate` runs under `graph.transaction()`, snapshots exactly the state it changes, restores in place, and preserves unrelated concurrent adds | `core/knowledge_integration.py:119-176`, `:216-305`; `tests/test_knowledge_integration.py:230-310` |
| Atomic generation publication | `KnowledgePersistence.save` serializes, validates, writes a generation, writes meta last, and cleans only the unpublished generation on failure | `core/knowledge_persistence.py:168-239`; `tests/test_knowledge_persistence.py:255-353` |
| Belief persistence | `_belief_to_primitive` / `_belief_from_primitive` persist evidence links, status, provenance, and metadata | `core/knowledge_persistence.py:708-757`; `tests/test_knowledge_persistence.py:358-435` |
| Schema compatibility | Current schema 2; legacy schema 1 is readable through `load_legacy`/`import_legacy`; newer versions are refused | `core/knowledge_persistence.py:52-76`, `:287-297`, `:330-348`; `tests/test_knowledge_persistence.py:441-515` |
| Staged restore | Load parses into staging, validates references and graph integrity, then publishes into the target in one transaction | `core/knowledge_persistence.py:243-285`, `:398-544`; `tests/test_knowledge_persistence.py:540-561` |
| Snapshot rebinding | Controller restore replaces the graph and rebinds managers, query engine, retriever, loop, coordinator, and proactive mind; a failed rebind restores prior references | `core/cognitive_controller.py:756-822`; `tests/integration/test_persistence_completion.py:91-206` |

This M.16D document **does not** alter any of those behaviors. It proposes future
work that must preserve them.

---

## 3. Current architecture and trust boundaries

### 3.1 Three domains that must not be merged

The project currently has three distinct knowledge domains with different owners,
lifecycles, and write paths:

| Domain | Current implementation | Ownership today | Role |
|---|---|---|---|
| Controlled vocabulary / ontology | `core/ontology.py` `Ontology` (`concepts`, `relations`) | No owner model; seeded globally and mutated by `OntologyLearner` | Concepts, aliases, typed semantic relations used by reasoning and retrieval |
| KnowledgeGraph | `core/knowledge_graph.py` `KnowledgeGraph` (`entities`, `evidence`, `beliefs`, `relations`) | No owner model; one object supplied to managers, query engine, and controller | Evidence-aware claims and graph structure |
| LearnedKnowledgeStore | `core/knowledge_carry.py` `LearnedKnowledgeStore` over a `Persistence` | No owner model; global `data/learned-knowledge` path in `ai/jarvis.py` | Durable carry of learned relations between sessions |

`docs/architecture/PHASE_5A_STORAGE_REGISTRY.md:35-48` already describes the graph
as an in-process cognitive core and says semantic memory references the graph rather
than creating a second graph. M.16D preserves that separation: graph ownership must
not become ontology ownership, and learned-knowledge ownership must not become a
second graph.

### 3.2 Current trust path

```text
Authenticated local actor
  -> Local API token / GUI service / CLI session
  -> MemorySession(actor)          owner-scoped memory only
  -> ChatService / JarvisMode      no graph owner parameter
  -> GroundedAssistant             retrieval + ontology + global learned carry
  -> CognitiveController           one KnowledgeGraph + one Ontology
  -> LearningCoordinator(owner)    owner-scoped stores + the same shared graph
```

The memory path has a server-side actor. The graph and answer path do not.

### 3.3 What is already a real boundary

- `core/learning_isolation.py:204-252` is the one owner-read policy. It allows a
  reader's own store, allows the main model to read a shareable character, refuses
  Natasha, and denies character-to-character reads.
- `core/memory_api.py:425-472` fixes `MemorySession.actor` at construction and
  refuses a write targeting any owner except the actor (`:586-599`).
- `core/memory_api.py:572-584` calls `decide` before storage.
- `core/trusted_identity.py:210-234` requires a matching trusted actor capability
  for a private owner.
- `core/memory_reference_validation.py:275-293` deliberately defaults a raw global
  graph to `unavailable`; a caller must supply an owner-scoped view with
  `visibility="owner"`.
- `core/storage_registry.py:23-79` owns memory/learning/character paths and
  `:203-297` validates them. There is no `CATEGORY_GRAPH`.

### 3.4 What is not a boundary

- Graph membership.
- An `owner` string passed to a function.
- `metadata["owner"]` on an entity, relation, evidence, or belief.
- A caller-supplied `Persistence` store path.
- A relation that happens to point at an object with an owner-looking field.
- A `GraphScope` object that merely accepts an owner string without trusted actor
  resolution.

These are the assumptions the current code does not justify.

---

## 4. Evidence-backed findings

**Tag legend:** **[V]** verified from source/tests; **[D]** documented; **[A]** assumption; **[R]** recommendation. Line numbers are for baseline `f450057`.

### 4.1 Graph records have no owner or visibility

| ID | Finding | Evidence | Consequence | Blocks implementation |
|---|---|---|---|---|
| GF-01 **[V]** | `KnowledgeGraph` is one global dictionary container; it has no owner, scope, visibility, or authorization parameter | `core/knowledge_graph.py:38-67`; attributes `entities`, `evidence`, `beliefs`, `relations`, only a mutation `RLock` | Every caller with the graph can read every object; graph membership says nothing about permission | **Yes** |
| GF-02 **[V]** | `Entity`, `Relation`, `Evidence`, and `Belief` have no owner field; only free-form `metadata`/`properties` | `core/entity.py:21-50`; `core/relation.py:10-50`; `core/evidence.py:10-33`; `core/belief.py:21-64` | A future `metadata["owner"]` would be caller-controlled and is not authorization evidence | **Yes** |
| GF-03 **[V]** | `KnowledgeGraph.validate()` checks only referential integrity | `core/knowledge_graph.py:407-457` | It cannot detect a cross-owner reference or a private target | **Yes** |
| GF-04 **[V]** | `KnowledgeGraph.remove_entity` removes all relations touching the entity, and `remove_evidence` mutates every belief/relation that references it | `core/knowledge_graph.py:85-136`, `:156-166`, `:207-209` | A future multi-owner graph would cascade a deletion across owner boundaries; a scoped store avoids that only if deletion is also scoped | **Yes** (for shared model) |

### 4.2 The graph query surface is unscoped

| ID | Finding | Evidence | Consequence | Blocks implementation |
|---|---|---|---|---|
| GF-05 **[V]** | `KnowledgeQueryEngine` wraps one graph and exposes `entity`, `entities`, `relations_of`, `neighbors`, `path`, `evidence_for_*`, `by_source`, `context`, `contradictions`, time windows, `statistics` with no owner/visibility filter | `core/knowledge_query.py:124-158`, `:184-277`, `:283-390` | Any graph-aware caller can enumerate or traverse another owner's objects | **Yes** |
| GF-06 **[V]** | `MemoryRetriever.by_entity` uses graph neighbours only to expand entity keys; it deliberately reads records only from the supplied owner memory store | `core/memory_retrieval.py:376-430`, `:442-510` | This is safe for the **memory** result, but it is not graph read authorization: graph membership still drives what entity keys are considered | **Yes** (for graph access, not memory) |
| GF-07 **[V]** | `GraphReferenceResolver` reports a raw global graph as `unavailable` and requires an explicitly owner-scoped view | `core/memory_reference_validation.py:275-293`; `tests/test_memory_reference_validation.py:511-528` | The project already has the right honesty rule; GraphScope must supply that view rather than pretending the raw graph is authoritative | **Yes** |

### 4.3 Owner-bound learning writes the shared graph

| ID | Finding | Evidence | Consequence | Blocks implementation |
|---|---|---|---|---|
| GF-08 **[V]** | `LearningCoordinator.__init__` normalizes and validates one owner and uses that owner's memory/learning stores, but accepts any `KnowledgeGraph` and passes it to `KnowledgeLearningPipeline` | `core/learning_coordinator.py:130-203` | An owner-bound coordinator can mutate a graph that is not its own | **Yes** |
| GF-09 **[V]** | `KnowledgeLearningPipeline` records `owner` on the `LearningEvent` but writes claims through `KnowledgeIntegrator.integrate(claim, self.graph)` without any owner check on the graph or on existing objects | `core/knowledge_learning.py:143-170`, `:279-338` | The audit says who learned; the graph object does not. A private persona can write shared graph content. This is RI-04, explicitly left open by M.15A | **Yes** |
| GF-10 **[V]** | `CognitiveController.learning()` chooses the coordinator owner from `memory_session.actor` (else `fayd_al_ruh`) but always passes `graph=self.graph` | `core/cognitive_controller.py:1450-1468` | A controller opened as `vision` or `natasha` writes the same graph as `fayd_al_ruh` | **Yes** |
| GF-11 **[D]** | M.15A records the same limitation: “A private persona's knowledge-learning path can write to the shared graph. This task does not fix or hide that; a graph owner-scoping design is required separately.” | `docs/memory/PHASE_3M_15A_REFERENCE_VALIDATION.md:218-225` | This phase is that design; implementation remains blocked | **Yes** |

### 4.4 The answer path writes global ontology and global carry without an actor

| ID | Finding | Evidence | Consequence | Blocks implementation |
|---|---|---|---|---|
| GF-12 **[V]** | `GroundedAssistant` has no owner/actor parameter; it holds a retriever, optional memory, and optional learned carry | `core/assistant.py:246-277` | Answer generation has no identity from which graph/ontology write authority could be derived | **Yes** |
| GF-13 **[V]** | `GroundedAssistant.remember_relation` and `learn_from_text` mutate the retriever's ontology through `OntologyLearner` and capture into the configured learned store | `core/assistant.py:423-519` | A feedback/correction in any mouth teaches the global ontology; there is no owner partition | **Yes** |
| GF-14 **[V]** | Jarvis feedback delegates to `assistant.learn_from_text` with no actor | `core/jarvis.py:776-789` | The conversation control path cannot enforce graph/ontology ownership | **Yes** |
| GF-15 **[V]** | `build_default_assistant` seeds one global `Ontology` and returns an assistant with no owner | `core/assistant.py:695-772` | The default answer path is structurally single-owner today | **Yes** |
| GF-16 **[V]** | `Ontology` itself is mutable globally (`add_concept`, `add_relation`, `replace_relation`, `remove_relation`) and has no owner scope | `core/ontology.py:44-50`, `:151-214` | A persona can mutate the shared vocabulary; graph ownership cannot be complete while ontology ownership is unaddressed | **Yes** for a complete design; may be a separate stage |
| GF-17 **[V]** | The global carry store is `JsonStore(data_dir() / "learned-knowledge")`, not an owner path | `ai/jarvis.py:83-95` | Every mouth shares one learned-relation file | **Yes** |
| GF-18 **[V]** | `LearnedRelation` contains only `source`, `relation_type`, `target`, `confidence`; there is no owner, actor, timestamp, evidence, or provenance | `core/knowledge_carry.py:60-101` | Existing learned records cannot be attributed reliably | **Yes** for D-05 |
| GF-19 **[V]** | `LearnedKnowledgeStore` is a thin `Persistence` wrapper over one namespace/key; it has no owner parameter or owner check | `core/knowledge_carry.py:46-53`, `:212-266` | The carry cannot be scoped without a new owner-aware path and provenance | **Yes** |

### 4.5 Persistence has integrity, not ownership

| ID | Finding | Evidence | Consequence | Blocks implementation |
|---|---|---|---|---|
| GF-20 **[V]** | `KnowledgePersistence` accepts any `store` and any `graph`; it has no owner, actor, or authorization | `core/knowledge_persistence.py:152-164`, `:168-173`, `:243-248` | Any caller can persist or load any graph to any store it can construct | **Yes** |
| GF-21 **[V]** | M.16C safely publishes generations, but generation identity is not an owner identity; no owner is stored in meta or records | `core/knowledge_persistence.py:205-216`; `tests/test_knowledge_persistence.py:129-182` | Two owners cannot be distinguished from the same file's contents | **Yes** |
| GF-22 **[V]** | `load` with no metadata marker returns an empty graph, and `save` treats no marker as a first save that writes the legacy base namespaces | `core/knowledge_persistence.py:199-203`, `:261-264`; `tests/test_knowledge_persistence.py:138-147` | A pre-marker legacy store could be overwritten by a first v2 save; D-09 must require detection/quarantine before any write | **Yes** for migration |
| GF-23 **[V]** | `GraphStore.dump` serializes the whole graph, and `KnowledgeStore.snapshot` writes graph + memory + state + contexts + causal graph + provenance as one snapshot | `core/graph_store.py:7-18`; `core/knowledge_store.py:18-41`; `core/cognitive_controller.py:743-754` | A snapshot is a full-graph export with no owner scope | **Yes** for D-06 |
| GF-24 **[V]** | `StorageRegistry` has no `CATEGORY_GRAPH` and no graph path resolver | `core/storage_registry.py:23-79`, `:219-297` | There is no canonical owner graph location or owner validation today | **Yes** for D-01 |
| GF-25 **[V]** | `UnifiedBackupService._sources` includes memory, learning, character learning, records, and audit, but no graph component | `core/memory_backup.py:391-470` | An owner backup cannot currently restore the owner's graph; graph backup is undefined | **Yes** for D-06/D-09 |
| GF-26 **[V]** | No graph JSON Schema or OpenAPI graph endpoint exists in `contracts/json-schema/v1/` or `contracts/openapi/v1/openapi.json` | `contracts/json-schema/v1/` inventory; `contracts/openapi/v1/openapi.json`; `tests/test_memory_contracts.py:36-48` | Cross-language graph contracts are future work; no current contract may be assumed | **Yes** for future API/TS/Rust/Kotlin |

### 4.6 The identity dependency is unresolved

| ID | Finding | Evidence | Consequence | Blocks implementation |
|---|---|---|---|---|
| GF-27 **[D]** | DA-01 defines seven identities, including a Memory Owner never determined from an untrusted client value | `docs/architecture/R6_A0_17_AUTHORIZATION_BOUNDARIES.md:28-41` | Graph owner must be a trusted server-side identity, not a payload field | **Yes** |
| GF-28 **[D]** | DA-02 requires a trusted server-side application-profile-to-memory-owner mapping; that mapping is OPEN and requires a documented, verified contract and independent review | `docs/architecture/R6_A0_17_AUTHORIZATION_BOUNDARIES.md:44`, `:58-70`; `docs/architecture/R6_A0_17_OWNER_APPROVAL_PACKAGE.md:71-105`, `:158`; `docs/architecture/README.md:131` | No GraphSession/GraphScope may be built on a guessed mapping | **Yes** |
| GF-29 **[D]** | DA-03 keeps `memory.search_own` and `memory.read_own` deferred until the mapping exists and is independently reviewed | `docs/architecture/R6_A0_17_AUTHORIZATION_BOUNDARIES.md:104`, `:127` | Graph read/write UI/API is even less authorized | **Yes** |
| GF-30 **[D]** | At M.16D, DA-06/Q-07 own/shareable/Natasha policy and DA-09 were awaiting owner decision. **M.16E update:** DA-06 is APPROVED — L1 POLICY ONLY and DA-09 is APPROVED — L1 SCOPE ONLY; runtime enforcement, isolation evidence, and UI approval remain absent. | `docs/architecture/R6_A0_17_AUTHORIZATION_BOUNDARIES.md:241`, `:266-268`; `docs/architecture/R6_A0_17_OWNER_APPROVAL_PACKAGE.md:543-549`; [`PHASE_3M_16E_GRAPH_OWNERSHIP_APPROVALS.md`](PHASE_3M_16E_GRAPH_OWNERSHIP_APPROVALS.md) | Graph sharing defaults still cannot be implemented ahead of Q-07 runtime evidence and D-07 | **Yes** |
| GF-31 **[V]** | `ApiConfig.actor` is a fixed server-side configuration value; `LocalApiServer` opens `MemorySession` with that actor; the HTTP payload `owner` is only a target | `api/config.py:43-67`; `api/server.py:83-102`, `:170-195`; `docs/architecture/PHASE_4A_LOCAL_API.md:145-173` | The current service actor is not an application-profile mapping; it is a configured single actor | **Yes** |
| GF-32 **[V]** | `MemorySession`/`open_session` accept an actor string and a trusted capability; the actor string alone is explicitly an identity claim | `core/memory_api.py:444-472`, `:1119-1147`; `core/trusted_identity.py:1-15` | Graph ownership cannot safely accept a caller actor string either | **Yes** |

### 4.7 Existing privacy controls that must be preserved

| ID | Finding | Evidence | Consequence | Blocks implementation |
|---|---|---|---|---|
| GF-33 **[V]** | Natasha is the only private owner; the main model and every character are denied her records before path resolution | `core/learning_isolation.py:83-103`, `:204-252`; `tests/test_memory_api.py:90-102`, `:207-221`; `tests/test_memory_audit_boundary.py:180-206` | Graph ownership must preserve the same denial, including traversal and export | **Yes** |
| GF-34 **[V]** | A denied cross-owner write does not create the target path and is audited | `tests/test_memory_audit_boundary.py:180-192` | Graph write refusal must likewise fail before opening a partition and must audit | **Yes** |
| GF-35 **[V]** | `KnowledgeSharing` copies only knowledge into the main model's own store; private character refuses before path resolution; source is not written; duplicate source ids are skipped | `core/knowledge_sharing.py:177-252`; promotion gate `core/memory_promotion.py:152-177` | This is the model for D-04, not a live graph projection | **Yes** for D-04 |
| GF-36 **[V]** | `LearningCoordinator.learn_from` is main-model-only, refuses Natasha, requires evidence through `promote_memory_records`, and records provenance | `core/learning_coordinator.py:249-324`; `core/memory_promotion.py:180-220` | Promotion semantics already exist for memory and should be extended, not reinvented, for graph | **Yes** for D-04 |
| GF-37 **[V]** | M.16B does not erase an unrelated concurrent graph change during rollback | `tests/test_knowledge_integration.py:253-286` | A future scoped graph must keep this property within a partition | **No**, but must preserve |
| GF-38 **[V]** | M.16C never exposes a partial snapshot and preserves the previous snapshot on failure | `tests/test_knowledge_persistence.py:255-353` | A future partition store must keep this property per partition | **No**, but must preserve |

### 4.8 Findings summary by severity

| Severity | Findings | Meaning |
|---|---|---|
| Critical / blocks any implementation | GF-01…GF-11, GF-20…GF-22, GF-24, GF-27…GF-32 | Owner model, write path, persistence, and identity dependency are absent |
| High | GF-12…GF-19, GF-23, GF-25, GF-26, GF-33…GF-36 | Global answer/ontology/carry, full export, missing backup/contracts, privacy preservation |
| Preserved constraints | GF-37, GF-38 | M.16B/M.16C guarantees must not regress |

No finding in this section is a claim that the current memory API is insecure. The
memory path has real actor and owner controls. The gap is specifically the graph,
ontology, and learned-carry path.


---

## 5. Decision analysis

At M.16D, the owner had to decide each item independently; the recommendations
below were not approvals and none authorized code, schema, migration, or UI work.
**M.16E update:** D-01–D-09 are now **APPROVED — L1 architectural/design only**.
D-07 remains a **HARD PREREQUISITE; MAPPING OPEN**. The analysis below is preserved
as the historical M.16D record; see
[`PHASE_3M_16E_GRAPH_OWNERSHIP_APPROVALS.md`](PHASE_3M_16E_GRAPH_OWNERSHIP_APPROVALS.md)
for the binding approval constraints.

### D-01 — Graph storage model

**Question:** Should graph knowledge live in one shared graph with per-object owner
metadata, separate graph stores per owner, or a hybrid?

#### Alternatives

| Option | Advantages | Disadvantages | Security implication |
|---|---|---|---|
| A. One shared graph with per-object owner/visibility metadata | One graph, simplest whole-graph query, one transaction domain, no duplicate system nodes, easiest global analytics | Every query must filter correctly; a missed filter leaks; object owner is mutable data; traversal can cross boundaries; deletion can cascade across owners; backup/export mixes owners; one corrupt write can affect all | Authorization depends on code discipline and metadata integrity. A caller that constructs `KnowledgeGraph` directly bypasses it |
| B. Separate graph store per owner | Structural isolation; an owner's graph can be locked, backed up, exported, encrypted, and deleted independently; a missing partition is a natural deny; no per-object owner field; map naturally to `StorageRegistry` owner categories | A main-model cross-owner query needs a controlled composition; system knowledge must be a separate shared store or duplicated; multi-store transactions are not atomic; operational inventory grows; duplicate concept nodes if no system partition | Strongest default for persona privacy. A bug is limited to one owner partition |
| C. Hybrid: owner-scoped physical partitions + one read-only `system_shared` partition + scoped composition | Structural owner isolation; system knowledge stays single-copy and controlled; a query composes only authorized partitions; each partition can use M.16C persistence and M.16B transaction semantics; system updates are separate from persona writes | Requires a scope/view abstraction; cross-partition references need an explicit validator; composition must never union persona partitions automatically; more operational components than A | Best balance of isolation and reuse. Authorization is a property of the partition and the trusted actor, not of a mutable object field |

#### Recommendation **D-01-R — Option C, hybrid**

- One mutable graph partition per owner, with an immutable partition identity.
- One read-only `system_shared` partition for curated system knowledge.
- A future `GraphScope`/`GraphView` is the only way a caller reads or writes:
  - a persona scope = its own partition + `system_shared` (read-only);
  - the main model scope = its own partition + `system_shared`, plus only records
    explicitly promoted into its partition;
  - no scope unions two persona partitions;
  - Natasha's partition is denied to every ordinary actor, including the main
    model, before a path is opened.
- The partition identity is structural (store/partition metadata controlled by the
  trusted layer), not `metadata["owner"]`.
- A partition is persisted with **one `KnowledgePersistence` instance per
  partition** and the existing v2 generation format; ownership does not require a
  new per-record column in the existing serialized payload.
- Transactions remain per partition. A cross-partition operation (promotion, export)
  is an explicit two-step operation with audit and a recoverable manifest, never a
  distributed transaction pretending atomicity.

**Why this fits the evidence:** the memory and learning layers already use
per-owner stores and a single policy (`core/learning_isolation.py:169-201`;
`core/storage_registry.py:246-297`). `KnowledgePersistence` is already a per-store
class (`core/knowledge_persistence.py:152-164`), so it can be instantiated per
partition without changing its format. The current global graph is the outlier.

**Conditions:** no implementation until D-07; no new storage category until the
owner approves the path and backup model; no schema change to `KnowledgePersistence`
unless separately authorized; no deletion of the current graph.

### D-02 — System and seed knowledge

**Question:** Should curated ontology/corpus objects be `system_shared` read-only,
duplicated into each owner graph, or managed through another isolated projection?

#### Alternatives

| Option | Advantages | Disadvantages | Security implication |
|---|---|---|---|
| A. `system_shared`, read-only to personas | One source of truth; system updates are controlled; no duplication; a persona cannot mutate curated facts | Every persona read needs the system partition; cross-partition reference support is needed; a system outage affects all | Strong if system writes are a separate admin boundary |
| B. Duplicate into each owner graph | No cross-store reference; each graph self-contained; easy offline queries | Duplication drift; a persona can accidentally modify its copy; storage growth; revocation/update becomes an N-owner migration; system evidence can be mistaken for owner evidence | Weak: copies blur provenance and create many writable copies |
| C. Isolated projection | System remains single-copy; only the bounded objects a query needs are projected read-only; can carry a system revision/digest | Projection logic must be exact; staleness; must never become a writable copy | Strong if projection is generated by trusted code and never persisted as owner-mutable data |

#### Recommendation **D-02-R — system_shared single copy + bounded read-only projection**

- Curated ontology concepts/relations, corpus documents, and system evidence are
  `system_shared`.
- A persona may read them but never write them.
- Do not duplicate the whole system partition into every owner.
- A future `GraphView` may project only the system entities/evidence a permitted
  query actually needs, with the system revision/digest attached.
- `Ontology` remains the controlled vocabulary; `KnowledgeGraph` remains the
  evidence/claim graph; `LearnedKnowledgeStore` remains a carry, not a system
  source. The three lifecycle analyses stay separate.
- A system object is identified by partition + stable object id + system revision.
  `metadata["owner"]` is not used.
- A persona-owned relation may use a system entity only when the cross-partition
  reference validator of D-03 is implemented; otherwise the relation is refused
  rather than silently given a fabricated local endpoint.

**Recommendation on `Ontology`:** treat the seeded ontology as `system_shared`
read-only in the target model. Persona-specific ontology extensions must be
owner-scoped (future) or promoted (D-04); they must not mutate the system seed in
place. This is a target requirement, not a change in this phase.

### D-03 — Cross-ownership relations

**Question:** May a persona-owned relation reference a `system_shared` entity?

#### Alternatives

| Option | Advantages | Disadvantages | Security implication |
|---|---|---|---|
| A. Deny all cross-partition relations | Simplest; no cross-store endpoint resolution | Persona cannot connect a claim to curated system concepts without duplicating them; weakens useful reasoning | Strongest isolation, but may force duplication |
| B. Allow persona → system only, with a validated reference | Keeps system single-copy; persona claims can attach to curated concepts; no persona-to-persona leak | Need an external-reference validator, visibility checks on every endpoint, and lifecycle rules | Recommended with strict scope constraints |
| C. Allow any cross-owner relation | Flexible global graph | A relation becomes an indirect path to private objects; deletion and export become unsafe | Rejected |

#### Recommendation **D-03-R — Option B, with hard constraints**

A persona-owned relation may reference a `system_shared` entity **only** when all
of the following hold:

1. **Actor authority:** the writer is the trusted owner of the relation's
   partition (resolved server-side; never a caller string).
2. **Endpoint visibility:** the writer's `GraphScope` can read the system entity at
   the recorded system revision.
3. **No persona endpoint:** the other endpoint is never another persona's entity,
   evidence, belief, or relation. Persona-to-persona relation writes are denied.
4. **Evidence ownership:** every evidence id attached to the relation resolves to
   the writer's own evidence or to `system_shared` evidence. An evidence id from
   another persona is refused, not redacted silently.
5. **No private target:** a relation may never point at Natasha's private
   partition, directly or through an alias.
6. **Audit:** the write records actor, owner partition, system revision, relation
   id, and evidence ids (no content).

**Read and redaction rules**

- A read view shows only endpoints visible to the actor. An endpoint outside the
  scope is reported as unavailable/redacted, not as its label, owner, or existence.
- A relation itself is not a capability. Knowing a relation id does not grant
  access to its endpoints.
- A path traversal may cross into `system_shared` only; it may never cross into
  another persona partition. A path that would need a private endpoint is not
  returned.
- A cross-owner relation id is not an existence oracle: denied and absent must be
  indistinguishable where the owner is private.

**Evidence visibility**

- The relation's own evidence is owned by the relation owner unless it is system
  evidence.
- A system evidence record may be referenced read-only; its content is already
  system-public.
- A private persona evidence record may never be attached to a relation that is
  visible outside that persona.
- Promotion (D-04) copies only relations whose evidence is shareable, or records
  the relation as an explicitly unreferenced claim if the owner later approves that
  degraded form. It never copies private evidence.

**Deletion and lifecycle**

- A persona relation is soft-deactivated by its owner; the system entity is
  untouched.
- A system entity is deactivated only by the system administrator; dependent
  persona relations become `unresolved` on the next read and are reported, not
  deleted or silently rewritten.
- Deleting a system object never cascades into a persona partition.
- A deletion/tombstone is itself visible only to actors allowed to see the object.

**Why:** the current `KnowledgeGraph.add_relation` merely checks both endpoints are
in the same dict (`core/knowledge_graph.py:180-202`); that is integrity, not
authorization. The future validator must add the scope rules above explicitly.

### D-04 — Main-model promotion

**Question:** Should the main model read shareable persona knowledge through a live
read-only projection, or through an explicit copied promotion record?

#### Alternatives

| Option | Advantages | Disadvantages | Security implication |
|---|---|---|---|
| A. Live read-only projection of shareable persona knowledge | Always current; no duplication; one source | The main model's visible graph changes without a promotion event; revocation is temporal; a projection can leak through joins; backup/export semantics unclear; no stable audit of what was learned when | Medium–high; safe only with request-scoped, non-cacheable, fully filtered projection |
| B. Explicit copied promotion record with provenance | Stable, auditable target; source remains separate; revocation/update are explicit; matches existing `MemoryPromotion`/`KnowledgeSharing`; backup/export are clear | Duplication; promotion can become stale; requires a manifest and re-promotion | Recommended; strongest audit and least accidental disclosure |
| C. Hybrid: copy for durable knowledge, live projection only for a user-requested comparison | Current comparison when needed; durable copy only when approved | Two semantics to test; projection must be marked transient | Optional future extension, not a default |

#### Recommendation **D-04-R — Option B, explicit copy**

Every promoted graph object is a **new object in the main model's own partition**,
carrying:

- source owner;
- source partition id and source object id;
- source revision/digest at promotion time;
- source record type (entity/relation/evidence/belief);
- source evidence ids that were shareable, or an explicit `evidence_redacted` flag;
- promotion actor and authorization decision;
- promotion timestamp and approval reference;
- target object id;
- status (`active`, `superseded`, `revoked`).

**Revocation:** withdrawing a source object marks the target `revoked` or
`superseded`; it does not delete the target and does not silently rewrite history.
The source freeze does not retroactively invalidate an earlier promotion.

**Update:** a later source change requires a new promotion. There is no automatic
update of the target.

**Audit:** every promotion, re-promotion, revocation, and refusal is recorded. The
target's provenance is visible to a reader allowed to see the target; it never
reveals private source content.

**Live projection:** not the default. It may be considered later only as a
request-scoped, non-cacheable read view with the same `GraphView` filtering and a
visible "live source" label. It must never be persisted as if it were a promotion.

**Why:** existing memory and learning sharing already copy into the consumer's own
store (`core/learning_coordinator.py:249-324`,
`core/knowledge_sharing.py:177-252`). Extending that semantics to graph is
consistent; a live union would be a new, less auditable mechanism. This decision
does **not** change the existing memory policy: the main model may still read a
shareable persona's memory through `core.learning_isolation.decide`; graph
promotion is the separate, durable-copy mechanism for graph knowledge.



### D-05 — Legacy global learned knowledge

**Question:** What is a safe disposition for existing ownerless `learned-knowledge`
records?

#### Verified facts

- The answer path opens `LearnedKnowledgeStore(JsonStore(data_dir() /
  "learned-knowledge"))` (`ai/jarvis.py:83-95`).
- The namespace/key is global (`core/knowledge_carry.py:46-53`).
- A record carries only labels, relation type, and confidence
  (`core/knowledge_carry.py:60-101`).
- There is no owner marker, actor, timestamp, evidence, source-record id, or
  promotion receipt.
- The store is not part of `UnifiedBackupService` and has no owner path in
  `StorageRegistry`.
- `GroundedAssistant` writes the carry during Jarvis feedback/correction
  (`core/assistant.py:488-519`; `core/jarvis.py:776-789`).

#### Alternatives

| Option | Advantages | Disadvantages | Security implication |
|---|---|---|---|
| A. Assign all existing records to `fayd_al_ruh` | Simple; no quarantine | Violates the rule that unowned records are not silently assigned; may absorb another persona's or a user's untrusted statement; no provenance | Rejected |
| B. Quarantine all; adopt only with verified provenance | Preserves data; no false ownership; auditable; reversible | Requires administrative process and human work; useful links remain unavailable until reviewed | Recommended |
| C. Delete all ownerless records | Clean slate | Data loss; cannot be recovered; violates preservation expectations | Rejected |

#### Recommendation **D-05-R — Option B, quarantine**

**Quarantine requirements**

- Move/copy the existing ownerless store into an explicit, read-only **quarantine**
  namespace with:
  - source path and file hash;
  - import time and importing actor;
  - per-record content hash;
  - no owner field, no inferred owner, no default `fayd_al_ruh`;
  - a manifest that names the absence of provenance.
- Quarantine is **not loaded** into any `GraphScope`, any `Ontology`, or any
  answer path. It cannot influence retrieval or learning.
- It is accessible only to an authorized administrative adoption process, not to a
  normal persona or to the main model as ordinary read.

**Adoption evidence (all required before assigning an owner)**

1. A trusted writer's owner marker from the source store (for example a future
   `store_owner` marker) that names the owner.
2. A corroborating audit event or source record whose actor/owner is trusted and
   matches.
3. An immutable source reference (record id, account, or signed manifest) that
   links the item to that owner.
4. An explicit adoption approval by the owner or `fayd-admin` with the required
   authority and an audit record.

A label that merely looks like `fayd_al_ruh` content is not evidence. A caller's
statement is not evidence. A filename or path is not evidence.

**Unresolved records** remain quarantined and isolated indefinitely; they are not
deleted merely to make a count look clean. A future administrative review may
adopt, retain, or archive them; that is outside this phase.

**Why all current records are presumed ownerless:** none of the four required
provenance properties exists in the current record shape or global path. There is
no case in the inspected source where an owner can be verified from the record
alone.

### D-06 — Graph export authorization

**Question:** Should full graph export be restricted to `fayd-admin`, restricted to
the main model's own graph, or split into separate administrative and persona
scopes?

#### Alternatives

| Option | Advantages | Disadvantages | Security implication |
|---|---|---|---|
| A. Full graph export restricted to `fayd-admin` only | Simple administrative model; one authority | Ordinary owner cannot export its own data; main model cannot obtain its own backup; no persona interchange; admin becomes a bottleneck | Strong but incomplete |
| B. Main-model export restricted to its own graph | Good for the main model; no cross-owner export | Personas cannot export their own graph; no administrative full backup; ambiguous with mirroring | Incomplete |
| C. Separate scopes: administrative backup, owner interchange, system reference | Least privilege; each actor gets only what it needs; backup and read authority are visibly separate; owner exports remain portable | More scopes and manifests; must prevent scope confusion; restore must validate the scope | Recommended |

#### Recommendation **D-06-R — Option C, separate scopes**

Define three future export scopes, each with its own authorization:

| Scope | Who | Contents | Notes |
|---|---|---|---|
| `graph.backup.admin` | `fayd-admin` only | All owner partitions + `system_shared` + manifest | Administrative backup authority; not ordinary read; not exposed as a graph read endpoint |
| `graph.export.owner` | The owner's trusted actor | That owner's partition + a system-reference manifest (no system body) + provenance | Persona-level interchange; may be imported only into the same owner or an explicitly authorized owner |
| `graph.export.promoted` | The main model's trusted actor | The main model's own partition + explicitly promoted records with provenance | Never includes live shareable personas or Natasha |

**Rules**

- An administrative backup is **not** a read authorization. Holding a backup file
  does not let an ordinary actor read the source graph through the service.
- A main-model export never includes Natasha's partition and never includes a live
  shareable persona partition. Shareable data reaches the main model only through
  D-04 promotion.
- A persona export never includes another persona's partition. It may include
  `system_shared` references/digest only.
- Every export has a manifest: scope, owner, schema, partitions, object counts,
  hashes, redactions, source revisions, actor, time, and approval reference.
- Restore requires the matching scope and owner; a backup from one owner cannot be
  restored into another owner.
- `KnowledgePersistence`'s raw `store`/`graph` API must not become the export
  interface. A future export service wraps it with authorization.
- The current `UnifiedBackupService` gap (GF-25) must be closed before an owner
  graph is treated as backed up.
- Encryption remains deferred under D06; the risk of plaintext backups is recorded
  in §10 and must be reconsidered before any sync/cloud use.

**Why:** today `GraphStore.dump` and `KnowledgeStore.snapshot` serialize the whole
graph with no scope, and `KnowledgePersistence` accepts any store. There is no
export gate at all. The owner must decide the authority model before any export
surface exists.

### D-07 — Profile-to-owner mapping dependency

**Question:** What exact dependency does graph ownership have on application
profile identity and memory owner resolution?

#### Verified evidence

- DA-01 defines the Memory Owner as an identity never determined from an untrusted
  client-supplied value (`R6_A0_17_AUTHORIZATION_BOUNDARIES.md:28-41`).
- DA-02 requires a trusted **server-side** application-profile-to-memory-owner
  mapping contract; it is explicitly OPEN and requires a documented, verified
  contract and independent review (`:44`, `:58-70`).
- DA-03 defers `memory.search_own` and `memory.read_own` until that mapping is a
  verified contract and the identity/authorization behavior is independently
  reviewed (`:104`, `:127`).
- DA-07 B-5 repeats that client-supplied owner claims are not authorization
  evidence (`:590-595`).
- `core/memory_api.py:444-472` fixes an actor string at session construction and
  `open_session(actor=...)` accepts it; the module docstring calls the actor an
  identity claim unless a trusted capability is supplied.
- `api/config.py:43-67` sets a fixed `ApiConfig.actor`; `api/server.py:170-193`
  opens the session with that actor. This is a configured service actor, not an
  application-profile mapping.
- `core/trusted_identity.py:172-234` issues/validates an actor capability; it does
  not map an application profile to an owner.
- There is no `profile`/`owner` mapping table, contract, or schema in the inspected
  source; `contracts/json-schema/v1/character-identity.v1.schema.json` is identity
  metadata only, not an authenticated profile mapping.

#### Recommendation **D-07-R — hard prerequisite, not resolved here**

Graph ownership implementation must wait until all of the following exist and are
independently reviewed:

1. A documented contract mapping the authenticated application profile to exactly
   one Memory Owner.
2. A trusted server-side resolver that is not populated from an HTTP payload, a
   local settings value, a filename, or `metadata["owner"]`.
3. Unknown, ambiguous, stale, or revoked profiles fail closed.
4. Profile/mapping changes are audited and have an explicit revocation path.
5. Test vectors cover profile switching, session expiry, concurrent profiles,
   private-owner refusal, and a client attempt to supply an owner.
6. Independent identity/authorization review.

Until then:

- no `GraphSession`, `GraphScope`, `GraphView`, or owner parameter;
- no graph endpoint in the local API;
- no UI sharing control;
- no migration or owner assignment.

This is the single most important dependency in the package. D-01, D-02, D-03,
D-04, D-06, D-08, and D-09 cannot be implemented safely without it.

### D-08 — User-facing graph sharing

**Question:** Should sharing remain internal to the main-model architecture, be
exposed as explicit user controls, or be staged?

#### Alternatives

| Option | Advantages | Disadvantages | Security implication |
|---|---|---|---|
| A. Internal-only sharing/projection | No new UI; smallest attack surface; follows existing `KnowledgeSharing` CLI/service | User cannot inspect or revoke what is shared; support burden | Strongest short-term; limited transparency |
| B. Explicit user-facing sharing controls now | User control and transparency | Requires D-07, Q-07, DA-03 allowlist expansion, Home-first integration, accessibility, audit UX, and security acceptance; not approved | Too early |
| C. Staged: internal capability first; explicit user controls later | Ships no UI before identity/security evidence; leaves a clear path for user control | Longer path; two reviews | Recommended |

#### Recommendation **D-08-R — Option C, staged**

- Stage 1: no UI. The main model's graph-sharing capability is internal and
  audited, and is exercised only by CLI/service tests after D-07 and Q-07.
- Stage 2: a read-only "what is shared" view may be added only after the DA-07
  Home-first navigation and DA-03 allowlist are amended by the owner.
- Stage 3: explicit per-character sharing controls require separate design and
  security approval; they must show scope, revocation, and audit.
- No UI implementation, route, or allowlist expansion is authorized by this
  document.

**Approved UI constraints preserved:** Home-first, visibility-is-not-authorization,
trusted backend enforcement, reject untrusted claims, administrative separation,
Arabic RTL/English LTR, and no claim of accessibility conformance
(`R6_A0_17_OWNER_APPROVAL_PACKAGE.md:551-638`).

### D-09 — Persistence migration cutover

**Question:** Should legacy v1 writes be disabled immediately with read-only import,
should there be a staged compatibility period, or another approach?

#### Verified current state

- `SCHEMA_VERSION = 2`, `LEGACY_SCHEMA_VERSION = 1`
  (`core/knowledge_persistence.py:52-76`).
- `KnowledgePersistence.save` always writes schema 2 and a generation
  (`:168-239`).
- `load`/`load_legacy`/`import_legacy` read schema 1 and current schema; the legacy
  door is read-only (`:243-297`).
- Newer versions and malformed schema declarations are refused (`:330-380`).
- A pre-marker store with base records but no meta is treated as empty on load, and
  a first save would write the base namespaces (`:199-203`, `:261-264`). This is a
  cutover hazard: a legacy store without a marker must be detected and quarantined,
  not overwritten.
- No graph migration is implemented, and no production graph path is wired through
  `StorageRegistry`.

#### Alternatives

| Option | Advantages | Disadvantages | Security implication |
|---|---|---|---|
| A. Disable v1 writes now, retain read-only import | Clear write model; v1 cannot grow | Existing v1 files still need a read path; no owner quarantine; pre-marker stores still ambiguous | Safe for new writes, incomplete for legacy ownership |
| B. Staged compatibility: v2 writes now, v1 read-only for a defined period, controlled import/quarantine | Preserves old data; allows inventory and owner review; no forced bulk migration; aligns with M.16C | Longer dual-format support; must prevent accidental first-save overwrite; requires a retirement date | Recommended |
| C. In-place migration of all graph files now | Single format quickly | No owner mapping; risks data loss; not authorized; conflicts with D-05/D-07 | Rejected |

#### Recommendation **D-09-R — Option B, staged compatibility**

1. New writes use schema 2 and per-partition storage; no new v1 writes.
2. Keep v1 **read-only** import for at least one release after the owner model is
   implemented.
3. Detect a pre-marker/base-only store before any save; do not call the legacy
   first-save path against it. Quarantine/import instead.
4. Import into a staging graph, validate every record, then adopt only records with
   verified owner provenance; unverified records remain quarantined.
5. Do not touch the source v1 file during import.
6. Retire v1 reads only after an explicit owner decision, a complete inventory, and
   a signed rollback plan.
7. M.16C generation publication, M.16B transaction behavior, belief persistence,
   schema refusal, and staged restore remain unchanged.

**Cutover acceptance:** a v1 import is byte-preserving on the source, an
interrupted import leaves no partially published target, a newer schema is
refused, and a pre-marker store is detected before overwrite.

---

## 6. Mandatory security and ownership invariants

The future design must enforce all of the following. Each is a testable
requirement, not a slogan.

| # | Invariant | Required evidence |
|---|---|---|
| I-01 | Graph membership never grants authorization | A graph view containing an object still refuses an unauthorized actor |
| I-02 | Caller-provided owner strings are not authorization evidence | A request with `owner=natasha`/`owner=vision` is denied unless the trusted actor is that owner |
| I-03 | `metadata["owner"]` alone is not authorization evidence | A forged metadata owner does not change the decision |
| I-04 | Unowned legacy objects are quarantined unless reliable provenance verifies ownership | No ownerless record is loaded into a scope |
| I-05 | Natasha remains private to ordinary actors | Main model and every persona are denied, including traversal and export |
| I-06 | Exceptional Natasha access uses only the approved private authority mechanism | A matching trusted actor capability is required; no general bypass |
| I-07 | Shared system knowledge does not expose persona-private evidence | A system relation cannot reference private evidence |
| I-08 | Read visibility and write authorization are separate | A read view cannot write even when reading is allowed |
| I-09 | A relation or traversal is not an indirect path to private information | Cross-partition paths/endpoints are denied and redacted |
| I-10 | Graph ownership depends on trusted profile-to-owner resolution | D-07 contract is present and reviewed |
| I-11 | MemorySession and learning-isolation boundaries are not bypassed | Graph operations never open a memory/learning path directly |
| I-12 | KnowledgeGraph, Ontology, and LearnedKnowledgeStore retain distinct ownership/lifecycle analyses | Separate findings, tests, and roadmap stages |

### 6.1 Required denial behavior

- Denials occur before resolving a partition path.
- A denied private target is not named in an error visible to an unauthorized actor.
- A denied cross-owner mutation does not create, open, or modify the target
  partition.
- Every denial is audited with actor, target (where safe), operation, and a
  non-content reason.
- An ownerless/quarantined object is not returned as “not found” if its existence
  would itself be private; the response is indistinguishable from an absent object.

---

## 7. Legacy-data quarantine and provenance requirements

### 7.1 Ownerless sources identified

| Source | Why it is ownerless | Current evidence |
|---|---|---|
| `data/learned-knowledge` (`learned-knowledge/relations`) | Global `JsonStore`; `LearnedRelation` has no owner/actor/time/evidence | `ai/jarvis.py:83-95`; `core/knowledge_carry.py:46-101` |
| Global `Ontology` learned relations | One mutable `Ontology`; `OntologyLearner` writes it from the answer path | `core/assistant.py:423-519`; `core/ontology.py:151-214` |
| Pre-marker graph base namespaces | `KnowledgePersistence.load` treats no meta as an empty graph; an old base-only store is not recognized | `core/knowledge_persistence.py:261-264`; `tests/test_knowledge_persistence.py:138-147` |
| Any future graph file copied outside a partition path | No owner marker or owner-aware registry category | `core/storage_registry.py:23-79` |

### 7.2 Quarantine contract (future)

A quarantine record must have at least:

```text
quarantine_id
source_kind
source_path
source_file_sha256
record_sha256
imported_at
imported_by_actor
schema_or_shape_version
content_ref (encrypted/restricted location or inline, per decision)
owner: null                 # never inferred
ownership_status: "unverified" | "adopted" | "retained" | "archived"
adoption_id: null | UUID
adoption_evidence_refs: []
```

The exact schema is a future contract decision; this document does not create it.

### 7.3 Provenance requirements for adoption

A record may move from `unverified` to `adopted` only when **all** apply:

1. The source store or writer has a trusted owner marker that names the owner.
2. A corroborating actor/audit record exists and matches.
3. The source record identity is immutable and linkable.
4. The owner or `fayd-admin` explicitly approves the adoption for that record or
   bounded batch.
5. The adoption is recorded in an append-only audit and is reversible until the
   retention policy says otherwise.
6. The target is the verified owner's own partition, never a caller-chosen one.

`fayd_al_ruh` is not a default. A record is not assigned to it merely because the
project is the main user of the application.

### 7.4 Isolation of unresolved records

- No unresolved record is loaded into `GraphScope`, `GraphView`, `Ontology`,
  retrieval, training, or export.
- No unresolved record is counted as active graph knowledge.
- An unresolved record's content is not shown in ordinary diagnostics.
- A future admin adoption tool must operate on a quarantine copy only; it must not
  mutate the source until the adoption is committed and audited.
- A quarantine store must be excluded from ordinary owner export and unified
  backup; an administrative backup may include it only under D-06's admin scope.

---

## 8. Dependency graph and implementation prerequisites

### 8.1 Dependency graph

```text
D-07 trusted profile -> owner mapping + independent review
  |
  +--> D-01 partition model and canonical graph path
  |      |
  |      +--> D-02 system_shared partition
  |      |      |
  |      |      +--> D-03 cross-partition reference validator
  |      |             |
  |      |             +--> D-04 promotion copy + provenance
  |      |
  |      +--> scoped read / traversal boundary
  |      +--> scoped write / mutation boundary
  |      +--> D-09 persistence compatibility and import
  |      +--> D-06 admin backup / owner export
  |
  +--> D-05 legacy quarantine / adoption
  |
  +--> D-08 user-facing sharing (last; separate UI/security approval)
```

**Hard prerequisites**

| Prerequisite | Why | Cannot be bypassed by |
|---|---|---|
| P-01 Trusted profile→owner contract and independent review (D-07) | Every owner decision needs a trusted owner | A caller owner, `ApiConfig.actor`, `metadata["owner"]`, or a graph path |
| P-02 Owner partition contract and canonical path (D-01/D-02) | Reads/writes need a real partition identity | A mock owner string or a test-only path |
| P-03 Read/traversal scope (D-01/D-03) | Prevent indirect disclosure | Filtering after fetching; a relation id check |
| P-04 Write/mutation scope (D-01/D-03) | Writes must target only the actor's partition | A writable view or a low-level `KnowledgeGraph` handle |
| P-05 Quarantine and provenance (D-05) | Protect unowned data | A default owner or filename inference |
| P-06 Persistence compatibility and import (D-09) | Preserve M.16B/M.16C and legacy data | A first-save overwrite or in-place migration |
| P-07 Administrative export/backup (D-06) | Separate backup authority from read | A raw `Persistence`/`GraphStore` handle |
| P-08 Integration and negative security tests | Prove refusal and no leakage | Unit tests that only exercise the permitted path |

### 8.2 What must not be built yet

- `GraphSession`
- `GraphScope`
- `GraphView`
- owner fields added to `Entity`/`Relation`/`Evidence`/`Belief`
- a new `KnowledgeGraph` manager
- a new owner/learning/memory registry
- any graph storage category or path
- any graph API endpoint or UI control
- any migration, owner assignment, or data move
- any NATASHA access change

---

## 9. Staged implementation roadmap

Each stage is independently reviewable and stops for owner authorization. No stage
may be combined with a later stage to bypass a prerequisite.

| Stage | Scope | Deliverables | Exit criteria |
|---|---|---|---|
| S0 | Decision package and evidence | This document + owner decision summary | Owner reviews; no code |
| S1 | Trusted profile→owner contract | Documented contract, resolver design, negative tests plan, independent review | D-07 approved; no caller owner accepted |
| S2 | Partition and path model | Owner partition contract; canonical graph path design; system partition; backup impact | D-01/D-02 approved; no schema change without authorization |
| S3 | Scoped read and traversal | `GraphScope`/`KnowledgeQueryEngine` scoped read; endpoint/path filtering; redaction | Read side cannot see other persona; Natasha denied before path |
| S4 | Scoped write and mutation | Ownership check before write; no cross-persona write; audit; rollback inside partition | Write only actor's partition; M.16B transaction preserved |
| S5 | System references | Cross-partition validator for persona→system endpoint; evidence visibility; lifecycle | D-03 tests; no private evidence in system path |
| S6 | Promotion | Copy promotion manifest, provenance, revocation, re-promotion, audit | D-04 tests; no automatic live merge; Natasha refused |
| S7 | Legacy quarantine | Inventory, read-only quarantine, adoption tool, no default owner | D-05 tests; unresolved records isolated; source not modified |
| S8 | Persistence compatibility | v1 import, v2 writes, pre-marker detection, staging, rollback | D-09 tests; no partial publish; no overwrite |
| S9 | Admin backup/export | Export scopes, manifest, restore validation, audit | D-06 tests; backup ≠ read; owner export scoped |
| S10 | User-facing sharing | Only after separate UI/security approval | DA-03/DA-07 constraints; accessibility evidence; no silent expansion |

**Sequencing rationale:** D-07 is the gate for S2–S9. S3 and S4 are separate because
read visibility and write authorization are separate decisions. S7/S8 are separate
because quarantine is not migration. S10 is last because it is a UI and policy
change, not a graph primitive.

---

## 10. Acceptance criteria for future implementation phases

These are criteria for **future** phases; this document does not execute them.

### 10.1 Security and ownership

- A persona can read/write only its own partition and read `system_shared`.
- A persona cannot read another persona's partition, even by object id, relation
  traversal, path query, statistics, export, or audit.
- The main model can read its own partition and system knowledge; shareable
  persona data reaches it only through an explicit D-04 promotion.
- Natasha is refused for every ordinary actor before a path is opened; her content
  is never in a main-model scope, export, search, path, or audit detail.
- A caller-supplied owner, a forged `metadata["owner"]`, a graph membership, and a
  relation endpoint are all proven not to grant access.
- A denied operation leaves no target path, no target write, and one audit event
  with no content.
- A relation/traversal cannot disclose a private endpoint or its existence.
- A read-only view cannot write; a write does not imply a read grant.

### 10.2 Persistence and recovery

- Each partition uses M.16C's atomic generation publication; a failed save leaves
  the previous snapshot loadable.
- Each partition uses M.16B's transaction/rollback behavior; an unrelated
  concurrent change survives a failed transaction.
- A v1 import is read-only on the source and does not publish partial data.
- A newer schema is refused before mutation.
- A pre-marker/base-only store is detected and quarantined, not overwritten.
- A bad backup is refused before replacing a good partition.
- A restore is scoped to the same owner/scope and cannot cross owners.

### 10.3 Legacy and promotion

- No ownerless record is auto-assigned.
- A record can be adopted only with all D-05 provenance evidence.
- Promotion has immutable source references, target provenance, status, revocation,
  and audit.
- A revoked source does not silently delete/rewrite the promoted target.
- A second promotion is idempotent; a conflicting promotion is reported.

### 10.4 Compatibility and regression

- Existing graph API call sites either gain an explicit scope or remain on the
  documented single-owner compatibility path; no caller silently reads the wrong
  owner.
- `KnowledgePersistence` v2 behavior, belief round-trip, schema refusal, and staged
  restore tests remain green.
- M.16B controller rebinding and rollback tests remain green.
- Memory API, learning isolation, Natasha privacy, and promotion tests remain green.
- `python -m evaluation` does not regress; any graph ownership metric has negative
  controls.
- No new mandatory base dependency; no network on import; no model/weight change.

---

## 11. Risks, unresolved questions, and owner approvals required

### 11.1 Risks

| Risk | Level | Mitigation |
|---|---|---|
| Identity mapping is unresolved; any graph owner implementation would guess | Critical | Block S2+ until D-07; no caller owner |
| A shared graph leaks through unscoped query/traversal | Critical | Partition model; scope-before-fetch; negative path tests |
| Owner-bound learning writes another owner's graph (RI-04) | Critical | Scoped write boundary; reject before graph mutation |
| Global ontology/carry writes remain actorless | High | Stage ontology/carry separately; no ownerless write |
| Existing learned knowledge cannot be attributed | High | Quarantine; no default owner; admin adoption |
| Graph backup is missing from unified backup | High | D-06 scope design before graph is considered backed up |
| Export becomes a read bypass | High | Separate scopes; admin backup is not a read; manifest + restore gate |
| Cross-partition relation becomes an indirect disclosure | High | D-03 endpoint/evidence/path rules; redaction |
| Pre-marker v1 store overwritten by first v2 save | High | Detect and quarantine before save |
| Per-owner stores increase operational complexity | Medium | Canonical registry, inventory, per-partition backup, bounded tests |
| Graph persistence is not production-wired today; design may drift | Medium | Keep `KnowledgePersistence` as the one persistence mechanism; no second graph store |
| Windows path/permission differences | Medium | Reuse `StorageRegistry` validation; no POSIX-only claim |
| Plaintext backups (D06 encryption deferred) | Medium | Record risk; revisit before sync/cloud; admin-only access |
| M.16D docs age against code | Medium | Traceability matrix; update in each future phase |

### 11.2 Owner decisions at M.16D and subsequent M.16E status

M.16D did not decide these items. M.16E subsequently recorded:

- **D-01–D-09:** **APPROVED — L1 architectural/design only**; implementation
  remains unauthorized pending D-07 and L2/L3.
- **D-07:** **APPROVED — HARD PREREQUISITE; MAPPING OPEN**; the mapping contract
  and independent review remain outstanding.
- **DA-06/Q-07:** **APPROVED — L1 POLICY ONLY**; runtime enforcement and isolation
  evidence remain unverified.
- **DA-09:** **APPROVED — L1 SCOPE ONLY**; per-studio design remains deferred.

The following remain unresolved:

- The app-profile-to-memory-owner mapping (OPEN).
- The exact `fayd-admin` authentication/authorization mechanism (DA-05 remains
  design-only; implementation/authentication OPEN).
- Encryption of exports/backups (D06 deferred).
- Retention period for retired graph generations and quarantine records.
- Whether a live read-only projection is ever allowed in addition to D-04 copies.
- Exact D-03 degraded-promotion rule when evidence is not shareable.
- Exact per-owner graph file naming/path and whether `system_shared` is one file or
  a set of system partitions.

### 11.3 Approvals required before any implementation

1. L1 design approval: recorded in M.16E for D-01–D-09, DA-06, and DA-09.
2. D-07 mapping contract approval and independent identity/authorization review.
3. L2 implementation authorization naming files, tests, boundaries, exclusions,
   rollback, and Git permissions.
4. Separate UI/API authorization for D-08; no UI is implied by D-01–D-07.
5. Security acceptance (L3) after implementation evidence; this package grants none.

---

## 12. Traceability table

| Finding | Decisions | Future stage | Required verification |
|---|---|---|---|
| GF-01, GF-02, GF-03 | D-01, D-02, D-03 | S2, S3, S4 | Owner scope, forged metadata, cross-owner read/write denial |
| GF-04 | D-01, D-03 | S4 | Scoped deletion; no cross-partition cascade |
| GF-05 | D-01, D-03 | S3 | Enumeration/path/statistics scoped; Natasha denied |
| GF-06 | D-01, D-03 | S3 | Graph lookup never returns another owner's memory |
| GF-07 | D-01, D-03 | S3 | Raw graph unavailable; owner view required |
| GF-08, GF-09, GF-10, GF-11 | D-01, D-03 | S4 | Owner-bound coordinator writes only its partition; RI-04 closed |
| GF-12, GF-13, GF-14, GF-15 | D-01, D-02, D-07 | S1, S4 | Answer path actor required for graph/ontology write |
| GF-16 | D-02 | S2, S4 | System ontology read-only; persona extensions scoped |
| GF-17, GF-18, GF-19 | D-05 | S7 | No ownerless write/read; quarantine; adoption evidence |
| GF-20, GF-21 | D-01, D-09 | S2, S8 | Partition persistence; no owner inference from generation |
| GF-22 | D-09 | S8 | Pre-marker detection; no first-save overwrite |
| GF-23 | D-06 | S9 | Export scope/manifest; no raw full dump |
| GF-24 | D-01, D-06 | S2, S9 | Canonical graph path; backup/export coverage |
| GF-25 | D-06, D-09 | S9 | Owner graph backup/restore; no missing component |
| GF-26 | D-01, D-06 | S2, S9 | Versioned graph contracts; no undocumented API |
| GF-27, GF-28, GF-29 | D-07 | S1 | Mapping contract; server-side resolution; deferred memory reads |
| GF-30 | D-07, D-08 | S1, S10 | Q-07/DA-09 status; no UI before approval |
| GF-31, GF-32 | D-07 | S1 | Configured actor is not a profile mapping; caller owner denied |
| GF-33, GF-34 | D-01, D-03, D-06 | S3, S4, S9 | Natasha denied before path; denial audit |
| GF-35, GF-36 | D-04 | S6 | Copy provenance; Natasha refusal; idempotence |
| GF-37 | D-01, D-04 | S4, S6 | M.16B rollback preserved |
| GF-38 | D-01, D-09 | S2, S8 | M.16C failure preservation preserved |

### 12.1 Decision-to-document traceability

| Decision | Main section | Owner summary |
|---|---|---|
| D-01 | §5 D-01 | `PHASE_3M_16D_OWNER_DECISION_SUMMARY.md` |
| D-02 | §5 D-02 | same |
| D-03 | §5 D-03 | same |
| D-04 | §5 D-04 | same |
| D-05 | §5 D-05, §7 | same |
| D-06 | §5 D-06 | same |
| D-07 | §5 D-07, §8 | same |
| D-08 | §5 D-08 | same |
| D-09 | §5 D-09, §7, §8 | same |

---

## 13. Explicit confirmation for this phase

This document is **documentation only**. It did not:

- modify runtime source code;
- modify tests;
- change a database schema or persistence format;
- run a migration, import, export, or production-data operation;
- assign an owner to any existing graph or learned record;
- change `core/learning_isolation.py` or Natasha's privacy;
- create a GraphSession, GraphScope, GraphView, or graph manager;
- install a dependency, download a model, or run training;
- access `data/romance/romance.db` or a backup archive;
- alter M.16A/M.16B/M.16C behavior.

The subsequent L1 design approval is recorded in M.16E. Implementation still
requires a separate L2 authorization after D-07 is independently reviewed and
accepted; no implementation is authorized by M.16D or M.16E.



