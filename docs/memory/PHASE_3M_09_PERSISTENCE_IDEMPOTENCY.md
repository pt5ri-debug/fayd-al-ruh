# Phase 3-M.09 — Persistence Outcomes and Pipeline Idempotency

**Status:** Implemented, focused tests green.
**Baseline:** `main` @ `54e6c24` (Phase 3-M.08 merged).
**Constraint honoured:** no schema migration, no new mandatory dependency, no
change to `core/learning_isolation.py`, and no weakening of the Natasha-private
policy.

This report records what the implementation actually does. It distinguishes
verified behaviour (exercised by tests) from deliberately deferred work.

---

## 1. Problem

Two reliability gaps remained after Phase 3-M.08:

1. `core/character_learning.py` wrote its JSON record through
   `core.best_effort.best_effort`, so a failed durable write was invisible. The
   in-memory record had already changed, and existing methods still returned
   their old success-shaped values (`True`, an exchange, or `None`).
2. `core/learning_pipeline.py` had no submission identity. Calling `learn()` twice
   for the same logical response appended two learning records, and a retry after
   a failed append could duplicate history.

## 2. Character-learning persistence outcomes

`core/character_learning.py` now exposes:

- `PersistenceOutcome` (`operation`, `status`, `owner`, `error_type`, `reason`,
  `cause`, `to_primitive()`);
- `CharacterLearningPersistenceError`;
- `PERSISTENCE_PERSISTED`, `PERSISTENCE_FAILED`, `PERSISTENCE_IN_MEMORY`,
  `PERSISTENCE_NOT_NEEDED`;
- `CharacterLearning.last_outcome`, `.persistence_outcome`,
  `.persistence_failed`, `.flush()`, and `.retry_persistence()`.

The statuses mean:

| Status | Meaning |
|---|---|
| `persisted` | The JSON file was atomically replaced; the record is durable. |
| `failed` | The in-memory record may have changed, but the file did not. |
| `in_memory` | The record was intentionally built with `in_memory=True`; no file exists. |
| `not_needed` | The operation required no write (a duplicate or blank fact, or an unknown fact to forget). |

`last_outcome` deliberately carries no path and no record text. The underlying
exception is available as `cause`, while `reason`/`describe()` are safe for a
UI or log. A cross-owner `ReadOnlyCharacterLearning` still has no write method
and no root.

### 2.1 Compatibility

The default remains non-fatal. `add_fact()` still returns `bool`,
`remember()` still returns a `CharacterExchange`, `forget_fact()` still returns
`bool`, and `clear()` still returns `None`. A caller that needs durability reads
`last_outcome` or passes `strict=True`, which raises
`CharacterLearningPersistenceError` instead of returning an in-memory-only
result.

### 2.2 Retry

After a failed **additive** write (`add_fact`, `remember`), call `flush()` (or
`retry_persistence()`), not the high-level operation again. `flush()` merges the
current in-memory record with the file on disk (the existing union semantics)
and writes once, so:

- a fact or exchange written by another window meanwhile is preserved;
- the failed fact/exchange is written once;
- repeating `remember()` is not required and would append a second exchange.

A failed **destructive** write (`forget_fact`, `clear`) is different: the
in-memory change is rolled back, so the instance and the file stay in step and
the caller simply retries the same operation. `forget_fact` returns `False` on a
failed durable removal; `clear` leaves the record as it was. A failed
`strict=True` destructive write restores the snapshot before raising.

The JSON file is still replaced by `storage.json_store.JsonStore` through a
unique temporary file and `os.replace`, so a reader sees the old complete file
or the new complete file.

## 3. Learning-store append outcome

`core/character_learning_store.py` now reports whether an append reached the
JSONL file:

- `LearningAppendOutcome` (`record`, `appended`, `persisted`, `error_type`,
  `reason`, `cause`, `describe()`);
- `CharacterLearningStore.last_append_outcome`;
- `append()` keeps its historical return value (the record) but only logs the
  learned event and refreshes stats when the line was really written;
- `append_many()` returns the number of records actually persisted;
- `revise()` only logs the status event and refreshes stats when the new line
  was really written.

The JSONL file remains append-only and is still written under the existing
owner file lock.

## 4. Pipeline submission idempotency

`LearningPipeline.learn()` accepts an optional `idempotency_key` (also available
through `learn_from_model`, `learn_from_internet`, `learn_from_user`, and
`learn_conclusion` via their `**kwargs`).

The key is:

- stripped; blank means "no idempotency" and preserves the old behaviour;
- bounded to 200 characters and rejected if it contains control characters;
- stored in `LearningRecord.metadata` as `idempotency_key`, with
  `idempotency_scope` naming the owner;
- scoped by the owner's own store, so the same key in Jarvis's and Vision's
  stores is two independent submissions.

The key scan and the append run under the store's existing owner file lock, so
concurrent duplicate submissions cannot both append. The association survives a
process restart because it is in the durable record.

### 4.1 Equivalent payload

`learning_payload_signature()` compares the material submission:

`owner`, `source_type`, `source_reference`, `question`, `answer`, `knowledge`,
`confidence`, `statements`, `evidence`, `source_character`, `source_record_id`,
`source_date`.

Lifecycle fields (`record_id`, `created_at`, `verification`,
`learning_status`, `note`, `supersedes`) and `metadata` are excluded. A retry is
about the same logical submission, not the same stored row.

### 4.2 Outcomes

`LearningOutcome` gained:

- `idempotent` — the key resolved to an existing record;
- `conflict` — the key exists with a different material payload;
- `existing_record_id`;
- `persistence_failed` and `persistence_reason`;
- `newly_stored` (true only for a first, durable, non-idempotent store);
- `record` (the logical record, or `None`).

Rules:

- same key + equivalent payload → the existing record is returned, no append,
  no new audit event, and **no automatic verification**;
- same key + different payload → `conflict=True`, `stored=()`, no append, no
  audit event;
- append failure → `persistence_failed=True`, `stored=()`, no audit event;
- no key → the historical append-only behaviour is unchanged.

A conflict is an outcome, not a raised exception, so existing callers are not
broken. `LearningIdempotencyConflictError` is raised by the store's low-level
`append_idempotent()` path and is exported for callers that need it.

## 5. Owner isolation and privacy

- The store is built for one owner and resolves its own path; no caller supplies
  another owner's key.
- `find_idempotent()` scans only the store owner's records.
- The idempotency key is not copied by `KnowledgeSharing._copy()`, so sharing a
  record cannot import another owner's operation key.
- The outcome objects contain no path and no record body. A refusal or conflict
  names the owner, the key, and (where applicable) the existing record id.
- `core/learning_isolation.py` is unchanged; Natasha remains private and is
  refused before any path is resolved.

## 6. Known limits

- A durable append that partially writes a line can leave a corrupt tail; the
  existing reader skips a corrupt line. A retry then appends a new complete
  record, not a second complete copy. A transactional JSONL rewrite is not
  introduced here.
- The idempotency scan is linear in the owner's record count. The store is
  append-only and bounded by what a character actually learned; an index would
  be a later performance change, not a correctness requirement.
- `append_many()` remains a sequence of appends, not one atomic multi-record
  transaction. Its return count now reflects what was really persisted.
- Learning rollback remains event-level (F-14); this phase does not add
  record-level rollback.

## 7. Tests

```bash
python -m pytest -q \
  tests/test_character_learning_persistence_outcomes.py \
  tests/test_learning_pipeline_idempotency.py \
  tests/test_character_learning.py \
  tests/test_character_learning_concurrency.py \
  tests/test_character_system.py \
  tests/test_owner_isolation_r1.py \
  tests/test_store_recovery.py
```

Covered:

- durable success, in-memory-only, and no-write-needed outcomes;
- a failed `JsonStore.save` is observable, keeps the previous valid file, and
  exposes the cause without a path;
- `strict=True` raises `CharacterLearningPersistenceError`;
- `flush()` retries a failed fact/exchange without duplication and merges a
  second window's write;
- existing return values remain compatible;
- store append success/failure outcomes;
- same-key equivalent submissions return one record and one JSONL line;
- same-key different payload is a conflict and appends nothing;
- different keys and missing/blank keys keep append-only behaviour;
- owner scoping, restart durability, and no automatic verification on retry;
- concurrent duplicate submissions store one record;
- a failed append is reported and a retry stores once.
