# Fayd Al-Ruh — Phase 3-M Unified Memory Contracts (v1)

This directory holds the **contract foundation** for Phase 3-M — Unified
Memory and the Phase 4A local API. The JSON Schemas remain documentation and
validation contracts: no server, runtime, or authorization logic lives here.

**Authoritative guide:** [`docs/memory/CONTRACTS_V1.md`](../docs/memory/CONTRACTS_V1.md)
**Phase 1A decisions:** [`docs/architecture/PHASE_1A_OWNER_DECISIONS.md`](../docs/architecture/PHASE_1A_OWNER_DECISIONS.md) (D11–D18)

## Contents

```
json-schema/v1/   ten JSON Schema Draft 2020-12 contracts
openapi/v1/       the implemented local API (OpenAPI 3.1, JSON)
```

| Contract | File |
|---|---|
| `MemoryRecord.v1` | `json-schema/v1/memory-record.v1.schema.json` |
| `LearningRecord.v1` | `json-schema/v1/learning-record.v1.schema.json` |
| `AccessDecision.v1` | `json-schema/v1/access-decision.v1.schema.json` |
| `AuditEvent.v1` | `json-schema/v1/audit-event.v1.schema.json` |
| `Error.v1` | `json-schema/v1/error.v1.schema.json` |
| `MemoryQuery.v1` | `json-schema/v1/memory-query.v1.schema.json` |
| `MemorySearchResult.v1` | `json-schema/v1/memory-search-result.v1.schema.json` |
| `MemoryPromotionRequest.v1` | `json-schema/v1/memory-promotion-request.v1.schema.json` |
| `MemoryPromotionResult.v1` | `json-schema/v1/memory-promotion-result.v1.schema.json` |
| `CharacterIdentity.v1` | `json-schema/v1/character-identity.v1.schema.json` |

## Validate

```bash
python tools/validate_contracts.py
```

The checker uses the standard library only and verifies structure, required
fields, types, enums, bounds, `$ref` resolution, examples, the ten-contract
registry, and the Phase 4A OpenAPI 3.1 document. It is **not** a standards-complete JSON
Schema or OpenAPI validator; see the guide's "Known limitations".

## Rules

- Every payload carries `contract_version: "1.0"`.
- An unknown **major** version must be rejected; a consumer must not silently
  reinterpret an unsupported contract version.
- v1 validation is **strict**: `additionalProperties: false` stays, and unknown
  fields are rejected. A future minor version is a new file, not a loosened v1
  (D11–D18 compatibility rules).
- Additive changes get a new minor file; breaking changes get a new major
  directory. Existing v1 files are never silently edited.
- `contract_version` stays at the API boundary; storage serializers and
  databases are unchanged (D15).
- `MemoryQuery.owner` is a target, not a credential; the runtime uses the
  authenticated actor and `decide()` (D14).
- Contract packaging was delivered in Phase 3-M (D16).
- The stdlib structural validator is retained; no `jsonschema` dependency
  (D17).
- The HTTP error mapping (400/403/404/409/422/503) is implemented by the
  Phase 4A local API (D18). `401` (authentication) and `405` (method) are
  separate transport responses; `500` remains a general runtime response.
- Schema validation is **not** authorization. The Phase 3-M Python runtime
  enforces `core/learning_isolation.py` (unchanged; Natasha remains private).
- No mandatory dependency is introduced.
