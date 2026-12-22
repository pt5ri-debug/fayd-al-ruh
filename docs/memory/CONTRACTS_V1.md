# Phase 3-M — Unified Memory Contracts v1

**Status:** Phase 1 implemented (contracts and documentation only); Phase 1A decisions recorded and the three documentation differences closed (D11, D13, D18).
**Recorded:** 2026-12-18
**Baseline:** `main` @ `746ae0b` (Phase 0 and Phase 1 merged; Phase 0 reference `56d168b`)
**Owner decisions:** `docs/architecture/PHASE_3M_OWNER_DECISIONS.md` (D01–D10)
**Phase 1A decisions:** `docs/architecture/PHASE_1A_OWNER_DECISIONS.md` (D11–D18)

> **Phase 1 defines contracts only.** It does not implement the Unified Memory
> API, does not start a server, does not change `MemoryDatabase`,
> `LongTermMemory`, `MemoryRetriever`, the learning engine, or
> `core/learning_isolation.py`, and does not move or migrate any data.
> Authorization is enforced by the future Phase 3-M runtime, never by schema
> validation.

---

## 1. Why these contracts exist

Phase 2A (Rust), Phase 2B (TypeScript) and Phase 3-M (Python) must agree on the
shape of memory data **before** they are built. These ten versioned contracts
are that agreement. They are descriptive: they document what the existing Python
models already carry, plus a small number of clearly marked proposed fields for
Phase 3-M.

**Inventory provenance.** The authoritative ten names come from the approved
Phase 1 execution plan (COMMAND 01 §3). No pre-existing repository file listed
them; this document records that provenance rather than implying an older
approval.

---

## 2. Authoritative ten-contract inventory

| # | Contract | File | Maps to existing Python source |
|---|---|---|---|
| 1 | `MemoryRecord.v1` | `contracts/json-schema/v1/memory-record.v1.schema.json` | `core/memory_record.py` `MemoryRecord.to_primitive()`, `MemoryKind`, `VERIFICATIONS`, `SOURCES` |
| 2 | `LearningRecord.v1` | `contracts/json-schema/v1/learning-record.v1.schema.json` | `core/learning_records.py` `LearningRecord.to_primitive()`, `SOURCE_TYPES`, `LEARNING_STATUSES` |
| 3 | `AccessDecision.v1` | `contracts/json-schema/v1/access-decision.v1.schema.json` | `core/learning_isolation.py` `AccessDecision` (`reader`, `owner`, `allowed`, `reason`) |
| 4 | `AuditEvent.v1` | `contracts/json-schema/v1/audit-event.v1.schema.json` | `core/learning_audit.py` `AuditEvent` (`kind`, `actor`, `owner`, `detail`, `record_id`, `at`) |
| 5 | `Error.v1` | `contracts/json-schema/v1/error.v1.schema.json` | New error envelope; codes map to the Phase 1 error categories |
| 6 | `MemoryQuery.v1` | `contracts/json-schema/v1/memory-query.v1.schema.json` | `core/memory_retrieval.py` `MemoryRetriever.retrieve()` parameters |
| 7 | `MemorySearchResult.v1` | `contracts/json-schema/v1/memory-search-result.v1.schema.json` | `core/memory_retrieval.py` `RetrievalReport`, `MemoryHit`, `RankingSignals` |
| 8 | `MemoryPromotionRequest.v1` | `contracts/json-schema/v1/memory-promotion-request.v1.schema.json` | Proposed explicit promotion (no existing request type) |
| 9 | `MemoryPromotionResult.v1` | `contracts/json-schema/v1/memory-promotion-result.v1.schema.json` | Proposed result shape (no existing result type) |
| 10 | `CharacterIdentity.v1` | `contracts/json-schema/v1/character-identity.v1.schema.json` | `core/character_identity.py` `CharacterIdentity` (`owner`, `mouth`, `name`, `role`, `private`) |

---

## 3. Directory structure

```
contracts/
  README.md
  json-schema/v1/
    memory-record.v1.schema.json
    learning-record.v1.schema.json
    access-decision.v1.schema.json
    audit-event.v1.schema.json
    error.v1.schema.json
    memory-query.v1.schema.json
    memory-search-result.v1.schema.json
    memory-promotion-request.v1.schema.json
    memory-promotion-result.v1.schema.json
    character-identity.v1.schema.json
  openapi/v1/
    openapi.json
tools/
  validate_contracts.py
tests/
  test_memory_contracts.py
docs/memory/
  CONTRACTS_V1.md   (this file)
```

---

## 4. Field semantics and design decisions

The JSON Schema files are authoritative. This section records the decisions that
are not obvious from a field list.

### 4.1 `contract_version`
Every payload requires `contract_version: "1.0"`. The current
`MemoryRecord.to_primitive()` and `LearningRecord.to_primitive()` do **not**
write it; Phase 3-M adds it at the API boundary without changing the stored
payload. This is a contract requirement, not a storage change.

### 4.2 Timestamps
`created_at` and `at` are RFC 3339 date-times. The existing serialisers emit
`valid_from`, `valid_until`, and `last_accessed` as the **empty string** when
unset, so those three are typed `string` (not nullable) and documented as
"RFC 3339 or empty". `MemoryQuery.created_between` and `valid_at` use `null` for
"open", matching the Python `None` in the retriever.

### 4.3 Identifiers
Identifiers are opaque, stable strings (`record_id`, `event_id`, `owner`,
`source_reference`, `evidence_ids`). A migration must preserve them. The
contracts never ask a consumer to parse an identifier.

### 4.4 Enumerations
Enums are used only where the source already defines a closed set:
`MemoryKind` (4), `SOURCES` (8), `VERIFICATIONS` (5), `LEARNING_STATUSES` (6),
`SOURCE_TYPES` (5), the owner set (8), the mouth set (8), and the five proposed
actions in `AccessDecision.action`. `AuditEvent.kind` is deliberately a
**string**, because Phase 3-M added memory-access kinds; the current kinds
(`learned`, `status`, `reset`, `shared`, `denied`, `memory_access`,
`memory_mutation`, `memory_search`, `memory_promotion`, `api_auth`, `api_lifecycle`, `api_error`) are listed in the
description. `CharacterIdentity.role` is a free-form persona
description, not an enum.

### 4.5 Ownership and privacy metadata
`owner` is present on `MemoryRecord`, `LearningRecord`, `AccessDecision`,
`AuditEvent`, `MemoryQuery`, and `CharacterIdentity`. `CharacterIdentity.private`
is a boolean metadata flag. **No schema grants access.** The runtime calls
`core/learning_isolation.decide()` before any path is resolved.

### 4.6 `additionalProperties`
Every authoritative object sets `additionalProperties: false`, so a payload
cannot smuggle an unknown field (including private content) past a consumer.
`metadata` and `details` are the only free-form objects, and both are documented
as "must not carry another owner's private content".

`LearningRecord.metadata` may carry the Phase 3-M.09 idempotency association
(`idempotency_key` and `idempotency_scope`). It is an **owner-local** operation
key, not an authorization credential: the store resolves the owner first and
scans only that owner's records. No contract-version or schema change is
required, and a consumer that does not understand the fields ignores them.

### 4.7 Existing vs proposed
| Field / shape | Status |
|---|---|
| All `MemoryRecord`, `LearningRecord`, `AuditEvent`, `CharacterIdentity` fields | Existing (serialisers/source) |
| `contract_version` | New, required by Phase 1; kept at the API boundary (D15) |
| `AccessDecision.action` | **Approved optional (D11)**; absent from current `AccessDecision`; never grants permission |
| `MemoryQuery` / `MemorySearchResult` | Existing retriever concepts, packaged as API contracts; `owner` is required and is a target, not a credential (D14) |
| `MemoryPromotionRequest` / `MemoryPromotionResult` | Request is proposed; result structure **approved (D13)**; identifiers/reasons only |
| `Error.v1` codes | New, mapping the Phase 1 error categories; HTTP mapping approved as documentation (D18) |

---

## 5. Versioning and compatibility

### 5.1 JSON Schema
- Draft 2020-12 (`$schema` on every file).
- Stable `$id` under `https://fayd-al-ruh.local/contracts/json-schema/v1/`.
- `contract_version` is an exact string (`"1.0"`), not a range.
- **Additive** change (new optional field) → new minor file (`v1.1`) and a new
  `contract_version` value; the v1.0 file is not edited.
- **Breaking** change (removed/renamed field, changed type or meaning) → new
  major directory (`v2/`) and a new `contract_version`.
- A reader must **reject** an unknown major with
  `UNSUPPORTED_CONTRACT_VERSION`; it must not silently ignore unknown fields.
- A reader that supports 1.x may accept 1.1 only if it was built against the
  v1.1 schema; otherwise it rejects with the same code.

### 5.2 OpenAPI
- OpenAPI `3.1.0`, JSON format (no YAML parser needed).
- API version `1.0.0` in `info.version`.
- The document is **implemented in Phase 4A**: every operation carries
  `x-status: "implemented"` and `x-implemented: true`.
- A breaking API change requires a new major path prefix (`/v2/...`) and a new
  document.

### 5.3 Contract compatibility rules (Phase 1A, D11–D18)

1. **v1 validation remains strict.** `additionalProperties: false` stays on the
   published v1 contracts.
2. **Unknown fields are rejected** by strict v1 validation. A payload cannot
   smuggle an unknown field past a v1 consumer.
3. **Optional fields may be absent** when the schema permits absence.
4. **Adding an optional field to an existing published v1 schema requires
   explicit compatibility review and documentation.** It is not a silent edit.
5. **Breaking changes require a new major contract version.**
6. **A consumer must not silently reinterpret an unsupported contract version.**
   It must reject it (for example with `UNSUPPORTED_CONTRACT_VERSION`).
7. **Do not claim that strict v1 schemas automatically accept future fields.**
   A future minor version is a new file with a new `contract_version`; a v1.0
   consumer rejects it unless it was built for it.

`additionalProperties: false` is preserved on purpose: it is what makes rule 2
true. Loosening it to claim "forward compatibility" would let unknown fields
(including private content) through. Forward compatibility is achieved by a new
versioned file, not by weakening v1.

---

## 6. Error conventions

| Code | HTTP (Phase 4A) | Meaning |
|---|---|---|
| `VALIDATION_FAILED` | 400 / 422 | Malformed payload, missing field, wrong type |
| `MEMORY_DENIED` | 403 | The owner policy refused the operation |
| `MEMORY_NOT_FOUND` | 404 | Unknown record (or not visible to this actor) |
| `MEMORY_CONFLICT` | 409 | Supersession/version conflict |
| `MEMORY_DUPLICATE` | 409 | Duplicate record |
| `UNSUPPORTED_CONTRACT_VERSION` | 422 | Unknown contract major |
| `OFFLINE_BLOCKED` | 503 | The offline guard refused an external action |
| `INTERNAL_ERROR` | 500 | Unexpected failure; no memory content |

**Privacy rule:** an error must never contain memory content. For a private
target, omit `owner` and use `MEMORY_DENIED` with a generic message. The
`Error.v1` schema enforces `additionalProperties: false` on the error object, so
`content`/`knowledge`/`answer` cannot be added.

**D18 approved mapping (implemented in Phase 4A).** The owner approved the
following HTTP mapping: **400** malformed request, **403** forbidden access,
**404** resource not found, **409** conflict, **422** contract validation
failure, **503** service unavailable. The Phase 4A local API implements these
six; the OpenAPI document records them in `x-d18-error-mapping` and references
`ServiceUnavailable` (503) from every operation. `Unauthorized` (401) is the
authentication-specific transport response and `405` is method validation; both
use the same `Error.v1` envelope but are not part of the six D18 mappings.
`InternalError` (500) remains a general runtime response.
`OFFLINE_BLOCKED` maps naturally to 503.

---

## 7. Security and privacy

- **D05 is unchanged.** `core/learning_isolation.py` and its matrix were not
  touched. Natasha remains the only private owner.
- **Schema validation is not authorization.** A payload can validate and still
  be refused by the runtime.
- **No implicit promotion or sharing.** Reading a memory never copies it;
  `MemoryPromotionRequest.v1` is an explicit, evidence-carrying act.
- **No private content in examples.** All examples use generic technical text
  and no companion conversation.
- **D06 accepted risk.** Encryption at rest is deferred. Memory databases,
  exports, and backups are protected by OS file permissions only. This is
  recorded here and must be carried into the Phase 6 security assessment.
- **Loopback only.** The Phase 4A server binds `127.0.0.1` by default, refuses a
  non-loopback bind, checks `Host`/`Origin`, and uses a per-process bearer token.
  `http.server` is not hardened by itself; the service is local-only.

### 7.1 Phase 1A security requirements (D11–D18)

These were documented requirements in Phase 1A; Phase 4A implements the local
HTTP service and its authentication/authorization boundary.

- **Owner authorization.** The actor is identified independently from the
  requested owner. `MemoryQuery.owner` is a routing/target field, not a
  credential. Every read, search, mutation, promotion, and adapter access passes
  the applicable `core/learning_isolation.decide()` decision. The Natasha-private
  matrix is unchanged.
- **Free-form metadata.** `metadata`, `details`, and similar fields must not
  become a channel for private memory disclosure. The producer must not place
  private content there; the runtime must validate, bound, and sanitise it.
  JSON Schema cannot detect sensitive values inside an allowed field.
- **Audit.** Audit records contain operational metadata, not private memory
  content. The runtime records allow, deny, and mutation outcomes. Error
  messages never expose private content.
- **Promotion.** Promotion is explicit, evidence-bearing, and authorized.
  Results contain identifiers and reasons only, never memory content. No
  implicit cross-owner sharing is allowed.

---

## 8. How Phase 3-M will consume these contracts

1. `MemorySession` returns `MemoryRecord.v1` / `MemorySearchResult.v1` payloads
   and adds `contract_version` at the API boundary.
2. `decide()` produces `AccessDecision.v1`; every allow/deny writes an
   `AuditEvent.v1`.
3. `promote()` accepts `MemoryPromotionRequest.v1` and returns
   `MemoryPromotionResult.v1`; it refuses a private source before reading.
4. `Error.v1` is the only error envelope.
5. Phase 2B's TypeScript client is generated from `openapi.json` and never
   computes authorization itself.
6. Phase 2A's Rust engine receives already-authorized, already-validated data
   and returns scores/ids; it never reads a contract it was not handed.

The §7.1 requirements are binding: the actor is never taken from the payload;
`owner` is a target, not a credential; every access passes `decide()`; audit
records outcomes without content; promotion is explicit and evidence-bearing.

---

## 9. Validation

```
python tools/validate_contracts.py
```

The utility (standard library only) checks:

1. exactly the ten contracts are registered and present;
2. every JSON file parses;
3. every schema declares Draft 2020-12;
4. every schema has a stable `$id` and a unique one;
5. every internal and relative-file `$ref` resolves;
6. OpenAPI declares 3.1.x;
7. OpenAPI references resolve and registers all ten contracts;
8. every schema's `contract_version` is `"1.0"`;
9. every example validates against the supported structural subset;
10. the validator itself imports only the standard library.

**What it does not verify:** full JSON Schema semantics (for example `pattern`,
conditional schemas, `format` beyond a date-time sanity check, annotation
behaviour) and full OpenAPI conformance. A standards validator may be added as
an optional development dependency later, only with owner approval; Phase 1 and
Phase 1A add none (D10, D17).

Tests: `tests/test_memory_contracts.py` (18 tests) exercise valid/invalid
payloads, missing fields, unknown fields, wrong types, bounds, unknown major
versions, error serialization, private-field protection, OpenAPI version and
loopback, reference resolution, and the registry.

---

## 10. Known limitations and unresolved decisions

| Item | Status |
|---|---|
| Local HTTP server | **Implemented in Phase 4A** (`api/`), loopback only |
| Authentication implementation | **Implemented in Phase 4A** (bearer token, actor binding, private token file) |
| No standards-complete validator | Documented limitation; stdlib structural checker retained (D17) |
| `AccessDecision.action` | **Approved optional (D11)**; the runtime must not treat it as a grant |
| `AuditEvent.kind` additions | **Approved flexible string (D12)**; new kinds documented under the compatibility policy |
| `MemoryPromotionResult` shape | **Approved (D13)**; identifiers/reasons only |
| `contract_version` placement | **Approved at the API boundary (D15)**; no storage migration |
| Contract packaging | **Deferred to Phase 3-M (D16)**; no packaging change now |
| Encryption at rest (D06) | Deferred; accepted risk documented |
| Companion/Hakeem/Romance contracts | Not included; adapters are Phase 3-M/5 (D04) |
| Legacy storage paths | Not changed (D01 registry-over-legacy) |
| OpenAPI `503` response | **Added (D18)**; 401/500 retained as general responses marked `x-d18-approved: false` |

---

## 11. Verification status

| Category | Status |
|---|---|
| Implemented and verified | Ten JSON Schemas, OpenAPI document, validator, 18 focused tests, this documentation |
| Implemented but not fully verified | Standards-complete JSON Schema/OpenAPI conformance (only the documented structural subset was checked) |
| Implemented in Phase 4A | Local API endpoints, bearer authentication, loopback enforcement, the D18 error mapping, audit kinds |
| Deferred | Phase 2A Rust, Phase 2B TypeScript, Phase 5 migration, contract packaging (D16), optional standards validator (D17), TLS/CORS |
| Awaiting owner approval | None for D11–D18 (all approved); D06 encryption remains deferred; Phase 4A implementation is ready for review |
