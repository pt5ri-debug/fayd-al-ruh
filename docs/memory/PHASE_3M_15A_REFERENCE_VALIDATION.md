# Phase 3-M.15A — Memory Reference Integrity & Validation

## Status

Implemented on the `phase-3-m15a-reference-integrity` branch. This is the
focused M.15A slice identified by the read-only Phase 3 memory architecture
analysis: validate references that `MemoryRecord.v1` actually defines, without
changing storage schemas, owner policy, graph ownership, or historical records.

RI-04 (the knowledge graph has no owner visibility model) is **not fixed** here.
A raw global graph is deliberately reported `unavailable` rather than treated as
an owner-scoped authority.

## Implemented behaviour

### New module

`core/memory_reference_validation.py` provides:

- `ReferenceValidationMode`: `off`, `lenient`, `strict`
- `ReferenceFinding`
- `ReferenceValidationReport`
- `ReferenceValidationPolicy`
- `MemoryReferenceValidationError`
- `MemoryReferenceValidator`
- `GraphReferenceResolver`
- `ReferenceResolver` protocol

Findings contain only a field name, a reference value, a status, a reason, and
an owner scope. They never contain memory content, question text, secrets, or
unrelated stored data.

### Supported reference fields

| Field | Lookup | Owner scope |
|---|---|---|
| `entities` | Explicitly supplied owner-scoped resolver | `owner_resolver` |
| `relations` | Explicitly supplied owner-scoped resolver, exact triple | `owner_resolver` |
| `evidence_ids` | Explicitly supplied owner-scoped resolver, exact id | `owner_resolver` |
| `supersedes` | The actor's already-authorized own memory store | `own` |
| `superseded_by` | The actor's already-authorized own memory store | `own` |

A relation is never inferred from endpoint existence. The resolver must find the
exact `(source, relation_type, target)` relation.

A resolver is treated as untrusted input: an exception or a malformed return
value becomes `unavailable` (`resolver_failed` or
`invalid_resolver_result`), never `valid`. Exception text is not copied into the
report.

### Unsupported fields

These are **not** treated as authoritative references in `MemoryRecord.v1`:

- `metadata` (including `metadata["belief_id"]` and
  `metadata["ontology_concept"]`)
- `source_reference`
- `task_refs`
- `tags`
- ontology concepts in general
- beliefs in general

They may be explicitly requested for assessment with `assess_unsupported`, in
which case they produce `unsupported` findings. Their values are not read or
interpreted. Ontology and belief references require a separately approved
versioned contract before becoming authoritative.

### Status meaning

| Status | Meaning |
|---|---|
| `valid` | Exactly one permitted lookup found the object. |
| `invalid` | The reference is malformed, empty, or ambiguous. |
| `unresolved` | The lookup was available and found no matching object. |
| `unavailable` | The lookup could not be performed here. |
| `unsupported` | The field is not a formal v1 reference. |

`unresolved` and `unavailable` are deliberately distinct. An absent graph is not
reported as an unknown entity.

### Modes

- `off` — default for every existing caller. No graph, evidence, ontology, or
  record lookup occurs.
- `lenient` — validates what a permitted resolver can validate, reports every
  outcome, and permits storage.
- `strict` — validates before durable mutation, rejects `invalid` and
  `unresolved`, rejects `unavailable` when `fail_closed_unavailable=True`
  (the default), and raises `MemoryReferenceValidationError` with the report.
  `unsupported` is reported and never considered valid; it is non-fatal by
  default and becomes fatal only with `fail_on_unsupported=True`.

## Integration

### `MemorySession`

`core/memory_api.py` gains keyword-only optional parameters:
`reference_validator`, `reference_validation`, and an explicit
`validate_references(...)` helper. `remember` and `remember_contract` accept an
optional per-call `reference_validation` override.

The order is unchanged for authorization:

1. actor validation;
2. owner authorization (`_require_own`);
3. own store resolution;
4. structural contract validation;
5. optional reference validation;
6. persistence;
7. mutation audit only if the write really changed state.

`last_reference_report` exposes the most recent report. A strict rejection
happens before `_persist_record`, so it writes no record and emits no mutation
audit.

### Promotion

`core/memory_promotion.promote_memory_records` gains optional keyword-only
`reference_validator` and `reference_validation` parameters. It validates the
proposed **target** record after constructing it and before
`target_memory.database.insert(...)`. A strict failure appends a refusal and
continues; no partial target record is inserted. Existing target records,
conflict handling, idempotency, the evidence-required gate, and Natasha's
private-source refusal are unchanged.

`MemorySession.promote` passes its validator/policy through. `LearningCoordinator`
also accepts and forwards the optional validator/policy when it calls the
promotion gate.

### Enforcement boundary

Validation is enforced at the governed `MemorySession` write boundary
(`remember`, `remember_contract`, and `promote`) and on the promotion path used
by `LearningCoordinator`. The low-level `LongTermMemory.capture(...)` API and
direct database inserts remain outside this boundary; that compatibility
decision is deliberate. Consequently M.15A does **not** claim universal
reference enforcement for every storage path. A caller that needs validation
must use the session or promotion API, not direct low-level storage.

### Graph resolver boundary

`GraphReferenceResolver` wraps an existing read-only graph object but defaults
to `visibility="unavailable"`. A caller must explicitly supply a graph view whose
visibility is already limited to the owner and set `visibility="owner"`. A raw
global `KnowledgeGraph` is therefore reported `unavailable`, not silently
trusted. This is a data-quality boundary, not an authorization mechanism.

## Privacy and authorization guarantees

- `core/learning_isolation.py` is unchanged. Natasha remains private.
- A graph/resolver lookup never grants memory access or changes `decide`.
- Supersession lookups use only `memory.get` on the already-authorized own store;
  another owner's store is never searched to distinguish missing from private.
- Validation never creates or mutates graph entities, relations, evidence,
  memory records, ontology concepts, or owner metadata.
- Validation never changes verification state, confidence, or factual trust.
- Finding and error text contains no memory content.

## Compatibility

- `MemoryRecord.v1` and `LearningRecord.v1` are unchanged.
- No storage schema version, column, migration, path, or historical record was
  changed.
- All new persistent-facing API parameters are keyword-only with default `off`.
- Existing callers that do not pass a validator behave exactly as before.
- Character-learning and free-form learning evidence are unchanged; they are not
  interpreted as graph references.
- No new mandatory dependency was added.

## Contracts

Added under `contracts/json-schema/v1/`:

- `memory-reference-validation-result.v1.schema.json`
- `memory-reference-validation-policy.v1.schema.json`

They are registered in `core/memory_contracts.py`, `tools/validate_contracts.py`,
and the OpenAPI component inventory. Existing v1 record schemas are unchanged.
The runtime validators are `validate_reference_validation_result` and
`validate_reference_validation_policy`.

## Tests

`tests/test_memory_reference_validation.py` covers:

- `off` performs no lookups;
- `lenient` reports unresolved/unknown references and stores;
- `strict` rejects unresolved references before storage;
- unavailable and unresolved remain distinct;
- strict unavailable fails closed by default and can be explicitly relaxed;
- unsupported metadata is never valid;
- valid entity, relation, and evidence through an owner-scoped resolver;
- unknown entity, relation, and evidence;
- malformed relation shape;
- same-owner and missing supersession;
- cross-owner supersession is never resolved through the other store;
- graph membership never changes authorization;
- a resolver exception or malformed resolver result is unavailable, not valid;
- a record-lookup exception is unavailable, not valid;
- resolver owner mismatch and raw global graph are unavailable;
- validation never mutates the graph;
- strict failure writes nothing and emits no mutation audit;
- audit details contain no content;
- contracts round-trip and reject unknown properties;
- promotion strict failure inserts nothing;
- promotion idempotency/conflict behaviour remains;
- Natasha privacy remains;
- v1 schema remains unchanged;
- direct promotion accepts an optional validator.

Also updated: `tests/test_memory_contracts.py` registers twelve contracts.

## Verification

Commands and exact results are recorded in the final PR report after the full
repository checks complete.

## Deferred findings

- **RI-04**: `KnowledgeGraph` still has no owner visibility model. A private
  persona's knowledge-learning path can write to the shared graph. This task
  does not fix or hide that; a graph owner-scoping design is required separately.
- Belief and ontology references remain unsupported until a separately approved
  versioned contract exists.
- `KnowledgePersistence` still does not persist beliefs; unrelated to M.15A.
- Unified backup still does not include companion, Hakeem, or Romance databases;
  unrelated to M.15A.
