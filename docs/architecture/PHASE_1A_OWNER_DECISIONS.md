# Phase 1A — Owner Decisions Recording, Contract Compatibility & Security Clarification

**Status:** Phase 1A complete (documentation only).
**Recorded:** 2026-12-18
**Baseline:** `main` @ `746ae0b` (contains Phase 0 and Phase 1; the Phase 0 reference revision was `56d168b`)
**Working tree at recording:** clean before Phase 1A; only these documentation files changed.
**Extends:** `docs/architecture/PHASE_3M_OWNER_DECISIONS.md` (D01–D10).

> **Scope.** Phase 1A records the owner's approval of D11–D18, the contract
> compatibility rules, and the mandatory Phase 3-M security requirements. It
> does **not** implement runtime enforcement, authentication, authorization, an
> HTTP server, a database change, or a migration. The published v1 schemas are
> **not modified**: the structural contracts already satisfy D11–D15, and a
> description-only wording update is proposed but not applied (see §8).

---

## 1. Approval status

All eight decisions were explicitly approved by the project owner. They are
binding for Phase 3-M and for any later consumer (Rust, TypeScript, Kotlin).

| ID | Decision | Status |
|---|---|---|
| D11 | `AccessDecision.action` is an optional field | **Approved** |
| D12 | `AuditEvent.kind` stays a flexible string | **Approved** |
| D13 | `MemoryPromotionResult.v1` structure | **Approved** |
| D14 | `MemoryQuery.owner` stays required | **Approved** |
| D15 | `contract_version` stays at the API boundary | **Approved** |
| D16 | Contract packaging deferred to Phase 3-M | **Approved** |
| D17 | No mandatory standards validator | **Approved** |
| D18 | HTTP error mapping as future documentation | **Approved** |

---

## 2. D11 — `AccessDecision.action`

**Decision (approved).** Approve `action` as an optional field in
`AccessDecision.v1`. It must not grant permissions or alter authorization
behavior by itself. The runtime must independently enforce the isolation policy.

**Rationale.** An authorization decision needs to say *which operation* it
decided, but the operation name must never become a capability. Keeping `action`
optional lets the current `AccessDecision` (which has no action) remain valid
while Phase 3-M adds the operation context.

**Contract impact.** `AccessDecision.v1` already declares `action` as an optional
property with the enum `read`, `write`, `manage`, `share`, `promote`; it is not in
`required`. **No structural schema change is needed.** The schema's description
still carries the Phase 1 word "PROPOSED"; a description-only update is proposed
in §8 and not applied here.

**Runtime implications (Phase 3-M).** `MemorySession.can(owner, action)` may
populate `action`. The authoritative decision remains
`core/learning_isolation.decide(reader, owner)`; the action is descriptive
metadata, never a grant. A payload cannot add an action to obtain access.

**Compatibility.** Optional; a v1 consumer must not require it. Adding it was
already part of v1.0, so no version bump is needed.

**Security.** The runtime must ignore any client-supplied `action` when deciding
access; it must derive the operation from the authenticated request.

**Deferred.** None beyond the description-only wording update.

---

## 3. D12 — `AuditEvent.kind`

**Decision (approved).** Keep `kind` as a flexible string. Document recognized
event kinds and their meanings. Future additions must follow the documented
version compatibility policy. Audit events must not contain private memory
content.

**Rationale.** Phase 3-M will add memory-access and memory-mutation audit kinds.
A closed enum in v1 would force a breaking change for every new operational
event; a string with a documented vocabulary allows additive growth.

**Recognized kinds (current source, `core/learning_audit.py`).**

| Kind | Meaning |
|---|---|
| `learned` | A learning record/claim was accepted and stored. |
| `status` | A record's verification or learning status changed. |
| `reset` | A confirmed reset of an owner's store was performed. |
| `shared` | Knowledge was shared from a character to the main model. |
| `denied` | An access attempt was refused by the policy. |

**Proposed Phase 3-M additions (not yet part of v1).** `memory_access` (an
allowed or denied read/search), `memory_mutation` (remember/correct/archive/
promote). These will be added under the compatibility policy (a new minor
document version, or a new major if the shape changes).

**Contract impact.** `AuditEvent.v1` already types `kind` as a string. **No
structural schema change is needed.** The recognized vocabulary is documented
here and in `docs/memory/CONTRACTS_V1.md`.

**Runtime implications (Phase 3-M).** Record allow, deny, and mutation outcomes.
`detail` is operational metadata only; it must never contain memory content, a
secret, or a private companion message.

**Compatibility.** Adding a new `kind` value is an additive change. A consumer
must tolerate an unknown `kind` (it is a string) but must not reinterpret an
unsupported **contract version**.

**Security.** An audit event names the actor and the owner, not the content. For
a private target, the detail must not reveal content.

**Deferred.** None beyond documenting the proposed new kinds when Phase 3-M
implements them.

---

## 4. D13 — `MemoryPromotionResult.v1`

**Decision (approved).** Approve the proposed `MemoryPromotionResult.v1`
structure. It must contain identifiers and status/reason information only. It
must not expose promoted memory content. Promotion must remain explicit and
evidence-bearing.

**Rationale.** A promotion result is an operational receipt, not a copy of the
knowledge. Identifiers and reasons let a caller reconcile the outcome without
turning the response into a second content channel.

**Contract impact.** `MemoryPromotionResult.v1` already contains
`source_owner`, `target_owner`, `promoted` (`source_record_id`,
`target_record_id`), `skipped` (`record_id`, `reason`), `refused`
(`record_id`, `reason`), and `at`. **No structural schema change is needed.**
The schema's description still carries the Phase 1 word "PROPOSED"; a
description-only update is proposed in §8 and not applied here.

**Runtime implications (Phase 3-M).** `promote()` returns this shape. It must
not include `content`, `summary`, `knowledge`, `answer`, or any other memory
text. A private source is refused before any record is read.

**Compatibility.** The shape is approved for v1.0. A future addition (for
example an event id) is additive and must be reviewed under the compatibility
policy.

**Security.** Promotion is explicit, evidence-bearing, and authorized. Reading a
memory never promotes it; the result cannot be used to exfiltrate content.

**Deferred.** None beyond the description-only wording update.

---

## 5. D14 — `MemoryQuery.owner`

**Decision (approved).** Keep `owner` required. It identifies the requested
target owner only. It does not grant the requesting actor permission to access
that owner. Runtime authorization must use the authenticated reader identity and
the existing isolation decision mechanism.

**Rationale.** A query must name whose memory it targets, but a target is not a
credential. Requiring `owner` makes the routing explicit and prevents an
implicit "current owner" ambiguity.

**Contract impact.** `MemoryQuery.v1` already requires `owner`. **No structural
schema change is needed.**

**Runtime implications (Phase 3-M).** The actor comes from the authenticated
session/token, never from the payload. The runtime calls
`core/learning_isolation.decide(actor, owner)` before resolving a path or
executing the query. A valid payload with an unauthorized `owner` must be
refused with `MEMORY_DENIED`.

**Compatibility.** `owner` is required in v1.0; no change.

**Security.** Preserve the existing Natasha-private matrix unchanged. The main
model may read only explicitly shareable owners.

**Deferred.** None.

---

## 6. D15 — `contract_version`

**Decision (approved).** Keep `contract_version` at the API boundary. Do not add
it to existing database records or storage serializers. No storage migration is
authorized.

**Rationale.** The stored payloads are an internal representation with their own
schema versions (`memory_db` v1, `learning_store` v1, …). Adding an API version
to every stored row would force a migration and couple storage to the transport
contract.

**Contract impact.** Every v1 contract requires `contract_version: "1.0"`.
**No schema change is needed.** The existing `MemoryRecord.to_primitive()` and
`LearningRecord.to_primitive()` do not write it, and they remain unchanged.

**Runtime implications (Phase 3-M).** The API layer adds `contract_version` when
serialising a response and validates it on a request. It strips or ignores it
before storage. No database or serializer is modified.

**Compatibility.** The API version is exact (`"1.0"`); an unknown major is
rejected. Storage schema versions remain separate.

**Security.** None directly; the field is metadata, not an authorization token.

**Deferred.** No storage migration. Any future storage change is a separate
owner decision.

---

## 7. D16–D18 — Packaging, validator, and error mapping

### D16 — Contract packaging

**Decision (approved).** Defer packaging of `contracts/` into wheel/PyInstaller
distributions until Phase 3-M. Document the packaging requirement for that
phase. Do not change packaging configuration now.

**Rationale.** Phase 1 contracts are consumed by developers and future
components, not by the running application. Packaging them now would change
`pyproject.toml` and `fayd-al-ruh.spec` for no runtime benefit.

**Contract impact.** None.
**Runtime implications.** Phase 3-M must add `contracts/` to the wheel
`data-files` (or package data) and to the PyInstaller `datas`, then verify a
wheel and a bundle can read the schemas. This is **deferred**.
**Deferred.** Packaging configuration change, wheel/bundle verification.

### D17 — Standards validator

**Decision (approved).** Do not add `jsonschema` or another mandatory dependency.
Retain the documented standard-library structural validator. Clearly document
its limitations. A standards-complete validator may be reconsidered later as an
optional development tool, subject to owner approval.

**Rationale.** D10 forbids new mandatory base dependencies. The existing
`tools/validate_contracts.py` checks structure, required fields, types, enums,
bounds, `$ref` resolution, examples, the ten-contract registry, and the OpenAPI
3.1 document. It is explicitly a subset, not a standards-complete validator.

**Contract impact.** None.
**Runtime implications.** None; the validator is a development tool.
**Deferred.** An optional development-only standards validator, only with owner
approval.

### D18 — HTTP error mapping

**Decision (approved).** Approve the proposed mapping as future API
documentation only:

| Status | Meaning |
|---|---|
| 400 | Malformed request |
| 403 | Forbidden access |
| 404 | Resource not found |
| 409 | Conflict |
| 422 | Contract validation failure |
| 503 | Service unavailable |

Do not implement HTTP endpoints or a server. Do not claim these mappings are
operational.

**Rationale.** A stable mapping lets Phase 2B generate a client and Phase 3-M
implement the service against one documented contract.

**Contract impact.** Documentation only. The OpenAPI document currently
proposes 400/401/403/404/409/422/500; it does **not** yet include 503, and it
includes 401/500 which are not part of D18. Reconciling the OpenAPI response set
with D18 is a documentation task for Phase 2B/3-M and is **not** done in Phase
1A. No endpoint is operational.

**Runtime implications.** Phase 3-M/2B will implement the mapping. `503` is the
natural status for `OFFLINE_BLOCKED` (the offline guard) or an unavailable
service.
**Deferred.** Adding the 503 response to OpenAPI; implementing any endpoint.

---

## 8. Schema and OpenAPI closure (applied)

The three Phase 1A differences are now closed. **No structural validation
behavior changed** — no `required`, `type`, `enum`, `additionalProperties`, or
example was altered.

| Decision | Schema evidence | Phase 1A closure |
|---|---|---|
| D11 | `AccessDecision.v1`: `action` is a property, not in `required` | Top-level and `action` descriptions now state that `action` is approved, optional, and never grants authorization |
| D12 | `AuditEvent.v1`: `kind` is `type: string` | Recognized kinds documented in §3 and `CONTRACTS_V1.md` |
| D13 | `MemoryPromotionResult.v1`: identifiers and reasons only | Top-level description now states the structure is approved and that a result does not imply authorization or execution |
| D14 | `MemoryQuery.v1`: `owner` is in `required` | Documented as a target, not a credential |
| D15 | Every contract requires `contract_version`; storage serializers are unchanged | Documented; no storage change |

**Applied description-only edits.**

- `contracts/json-schema/v1/access-decision.v1.schema.json` — the top-level
  description and the `action` description now reflect D11 (optional; absence
  valid; presence does not grant or establish authorization; the isolation
  policy remains authoritative).
- `contracts/json-schema/v1/memory-promotion-result.v1.schema.json` — the
  top-level description now reflects D13 (approved structure; identifiers and
  reasons only; a result object does not itself imply that promotion was
  authorized or executed; promotion remains explicit and evidence-bearing).

**Applied OpenAPI reconciliation (D18).**

- Added `ServiceUnavailable` (503) and referenced it from all seven operations.
- Added `x-d18-error-mapping` with the six approved mappings:
  400 malformed request, 403 forbidden, 404 not found, 409 conflict,
  422 contract validation failure, 503 service unavailable.
- Marked `BadRequest` (400), `Forbidden` (403), `NotFound` (404), `Conflict`
  (409), `UnprocessableEntity` (422), and `ServiceUnavailable` (503) with
  `x-d18-approved: true`.
- Retained `Unauthorized` (401) and `InternalError` (500) as general
  transport/runtime responses, marked `x-d18-approved: false` with a note that
  they are not part of D18. Rationale: 401 is the transport-level
  unauthenticated response, and 500 is the general unexpected-failure response;
  neither is one of the six owner-approved semantic mappings.
- No endpoint or server was added; every operation remains
  `x-implemented: false` and `x-status: proposed`.

**Verification.** `python tools/validate_contracts.py` → **4/4 PASS**;
**18/18** contract test functions pass.

---

## 9. Contract compatibility clarification

These rules are binding for every v1 contract and every consumer.

1. **v1 validation remains strict.** `additionalProperties: false` stays on the
   published v1 contracts.
2. **Unknown fields are rejected** by strict v1 validation. A payload cannot
   smuggle an unknown field past a v1 consumer.
3. **Optional fields may be absent** when the schema permits absence. Absence is
   not an error.
4. **Adding an optional field to an existing published v1 schema requires
   explicit compatibility review and documentation.** It is not a silent edit.
5. **Breaking changes require a new major contract version.** A v1 file is never
   silently changed in a breaking way.
6. **A consumer must not silently reinterpret an unsupported contract version.**
   It must reject it (for example with `UNSUPPORTED_CONTRACT_VERSION`).
7. **Do not claim that strict v1 schemas automatically accept future fields.**
   They do not; a future minor version is a new file with a new
   `contract_version`, and a v1.0 consumer rejects it unless it was built for it.

**Why `additionalProperties: false` is preserved.** It is the mechanism that
makes rule 2 true. Weakening it to claim "forward compatibility" would let
unknown fields (including private content) through, which is the opposite of the
security goal. Forward compatibility is achieved by a new versioned file, not by
loosening v1.

---

## 10. Security clarification (mandatory for Phase 3-M)

These are documented requirements only; Phase 1A implements none of them.

### 10.1 Owner authorization

- The requesting actor must be identified independently from the requested
  owner (for example from a per-process bearer token mapped to one actor).
- `MemoryQuery.owner` is a routing/target field, **not** an authorization
  credential.
- Every read, search, mutation, promotion, and adapter access must pass the
  applicable authorization decision (`core/learning_isolation.decide`).
- Preserve the existing Natasha-private matrix unchanged.

### 10.2 Free-form metadata

- `metadata`, `details`, and other free-form fields must not become a channel for
  private memory disclosure.
- The producer is responsible for not putting private content into a free-form
  field; the runtime is responsible for validating, bounding, and (where
  applicable) sanitising it before storage or display.
- JSON Schema alone **cannot** detect or prevent all sensitive-content leakage.
  `additionalProperties: false` prevents unknown *fields*, not sensitive *values*
  inside an allowed field.

### 10.3 Audit

- Audit records contain operational metadata, not private memory content.
- The future runtime records allow, deny, and mutation outcomes.
- Error messages must not expose private content; for a private target, omit the
  owner and use a generic `MEMORY_DENIED` message.

### 10.4 Promotion

- Promotion is explicit, evidence-bearing, and authorized.
- Results contain identifiers and status/reason information only, never memory
  content.
- No implicit cross-owner sharing is allowed; reading never promotes.

---

## 11. Deferred work

| Item | Phase | Note |
|---|---|---|
| Runtime enforcement of D11–D14 | 3-M | `MemorySession`, `decide()`, audit |
| New audit kinds (`memory_access`, `memory_mutation`) | 3-M | Additive; document under the compatibility policy |
| `503` response in OpenAPI | 2B/3-M | Documentation reconciliation with D18 |
| Description-only schema wording (D11/D13) | Future | Proposed in §8; not applied |
| Contract packaging (D16) | 3-M | `pyproject.toml` + PyInstaller `datas` |
| Optional standards validator (D17) | Later | Only with owner approval |
| Encryption at rest (D06) | Deferred | Accepted risk remains documented |
| HTTP endpoints / server (D18) | 3-M/2B | Not started |

---

## 12. Verification status

| Check | Result |
|---|---|
| All eight decisions recorded | Yes (D11–D18) |
| Ten contracts still registered | Yes |
| Schema references resolve | Yes (validator) |
| OpenAPI remains 3.1 | Yes |
| Three documentation differences closed | Yes (D11, D13, D18) |
| Structural validator | **4/4 PASS** |
| Contract tests | **18/18 passed** |
| Mandatory dependencies added | None |
| Runtime memory implementation modified | No (Phase 1A closure) |
| Database or user data touched | No |
| Natasha privacy policy changed | No |

---

## 13. Change control

- Phase 1A changes documentation only.
- No schema, OpenAPI, runtime, database, packaging, dependency, or privacy-policy
  change was made.
- No commit or push was performed.
- Phase 2A, Phase 2B, and Phase 3-M have not started.
