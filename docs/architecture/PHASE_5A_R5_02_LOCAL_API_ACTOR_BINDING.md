# Phase 5A-R5-02 — Local API Actor Binding

**Status:** PASS. A valid bearer token is bound server-side to one actor; request
headers, query parameters, and bodies cannot replace it.

## 1. Authentication and actor binding

| File | Symbol | Line | Behavior |
|---|---|---:|---|
| `api/config.py` | `ApiConfig` | 45 | `actor` is normalised and validated server-side. |
| `api/authentication.py` | `parse_bearer_header` | 76 | Exactly one `Authorization: Bearer` header. |
| `api/authentication.py` | `TokenStore.verify` | 235 | Constant-time token comparison; returns the token's bound actor. |
| `api/authentication.py` | `TokenStore.rotate` | 172 | New token, same `self.actor`; old token invalidated. |
| `api/server.py` | `LocalApiServer.__init__` | 89 | Rejects an injected session whose actor differs from `ApiConfig.actor`. |
| `api/server.py` | `_authenticate` | 404 | Rejects a token whose actor is not the session actor. |
| `api/server.py` | `_dispatch` | 296 | Authenticates before the handler runs. |
| `api/server.py` | `_remember_minimal` | 574 | A body `owner` is passed to `MemorySession`, which allows only the actor's own store. |
| `api/server.py` | `_handle_get_record` | 620 | A query `owner` is a target, never an actor; policy runs before read. |
| `api/server.py` | `_handle_update_record` | 631 | A body `owner` is checked by `MemorySession._require_own`. |

## 2. Controls

1. The server actor is fixed by `ApiConfig.actor`; a request cannot change it.
2. `TokenStore` loads the actor from the token document and refuses a document
   whose actor differs from the configured actor.
3. `_authenticate` requires the verified token actor to equal the session actor.
4. Header actor spoofing (`X-Actor`, `X-Owner`, `X-User`) is ignored.
5. Query actor spoofing is rejected by the handler's `query_values` allow-list.
6. Body actor spoofing is rejected as an unsupported field (`422`) or by the
   session's own-store rule (`403`).
7. A Vision token cannot create/read Natasha: `MemorySession._require_own` and
   `_authorize` deny before a storage path is resolved.
8. Rotation writes a new token with the same `self.actor`; it never changes the
   actor identity.
9. A missing/invalid token is a generic authentication error and is logged
   without the token.
10. Loopback binding, Host/Origin validation, constant-time comparison, response
    privacy, and no-CORS behavior are preserved.

## 3. Mandatory tests

`tests/test_local_api.py`:

- `test_authentication_is_required_and_a_bad_token_is_generic`
- `test_a_client_cannot_choose_the_actor`
- `test_actor_bound_token_is_the_token_owner`
- `test_header_actor_spoofing_is_ignored` (new)
- `test_query_actor_spoofing_is_rejected` (new)
- `test_vision_token_cannot_become_natasha` (new)
- `test_audit_redacts_a_private_owners_record_id_and_detail`
- `test_a_bad_token_is_not_written_to_the_log`

## 4. Result

The API tests pass; the exact counts are recorded in
`PHASE_5A_R5_06_QUALITY_GATES.md`.
