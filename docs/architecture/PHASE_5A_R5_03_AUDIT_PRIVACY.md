# Phase 5A-R5-03 — Audit Privacy and Denial Consistency

**Status:** PASS. Direct `MemorySession.audit_events()` and the HTTP `/v1/audit`
endpoint now use one visibility/redaction policy.

## 1. The one policy

`core/learning_audit.py` adds `LearningAudit.visible_events(reader, limit=)`:

1. Resolve the reader through `owner_for`.
2. Filter **before** the bounded window: a non-main reader sees only events it
   acted in or that concern its own store.
3. Redact a private owner's `record_id` and `detail` for every other reader,
   replacing the detail with `activity in a private store`.
4. Keep kind, actor, owner, and time visible so the audit trail is not lost.
5. A corrupt line is skipped; a private record's existence is not disclosed by a
   different error.

`core/memory_api.py:MemorySession.audit_events` delegates to that method, so the
direct session and the API cannot disagree. `api/server.py:_handle_audit` keeps a
defensive second redaction and still validates `AuditEvent.v1`.

## 2. Denial recording

- `MemorySession._authorize` and `_require_own` log a denied cross-owner
  operation through `LearningAudit.log_denied`.
- The audit event contains actor, owner, kind, time, and a reason; it contains no
  bearer token, memory content, or private record id for an unauthorized reader.
- Store-level constructors fail closed with `TrustedIdentityError` before any
  path is resolved; the session-level denial is auditable.

## 3. Mandatory tests

`tests/test_security_phase5a_r5.py`:

- `test_direct_session_audit_applies_the_api_privacy_rules`
- `test_audit_pagination_cannot_bypass_the_filter`

`tests/test_local_api.py`:

- `test_audit_redacts_a_private_owners_record_id_and_detail`
- `test_audit_is_scoped_to_the_authenticated_actor`
- `test_a_bad_token_is_not_written_to_the_log`

## 4. Residual

A store-level denial raised by a constructor is not yet written to the audit by
that constructor; the caller/session logs the denial it observes. The audit is
append-only JSONL and is not exposed as a writable client surface.
