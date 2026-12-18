# Fayd Al-Ruh — Phase 3-M Unified Memory Contracts (v1)

This directory holds the **Phase 1 contract foundation** for Phase 3-M —
Unified Memory. It is documentation and schema only: no server, no runtime, and
no authorization logic live here.

**Authoritative guide:** [`docs/memory/CONTRACTS_V1.md`](../docs/memory/CONTRACTS_V1.md)

## Contents

```
json-schema/v1/   ten JSON Schema Draft 2020-12 contracts
openapi/v1/       the proposed local API (OpenAPI 3.1, JSON)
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
registry, and the OpenAPI 3.1 document. It is **not** a standards-complete JSON
Schema or OpenAPI validator; see the guide's "Known limitations".

## Rules

- Every payload carries `contract_version: "1.0"`.
- An unknown **major** version must be rejected.
- Additive changes get a new minor file; breaking changes get a new major
  directory. Existing v1 files are never silently edited.
- Schema validation is **not** authorization. The Phase 3-M Python runtime
  enforces `core/learning_isolation.py` (unchanged; Natasha remains private).
- No mandatory dependency is introduced.
