# Phase 5A-R1 — Owner Isolation Remediation

**Status:** Implemented in the working tree; uncommitted and awaiting owner review.
**Scope:** R1 only — `LearningStore`, `PersonalityMemoryAccess`,
`CharacterMemoryView`, their directly related tests, and this record.
**Not accepted:** R1 completion does not constitute overall Phase 5A acceptance.
R2 (MaintenanceService) and R3 (Romance storage paths) remain deferred.

---

## 1. Findings addressed

### R1-01 — `LearningStore.restore()` accepted another owner's backup

`core/learning_store.py` now:

- opens the candidate **read-only**;
- checks SQLite integrity;
- requires a `store_owner` metadata marker;
- rejects a marker that differs from the destination store's owner;
- validates every event row's `owner` and the owner inside its JSON payload;
- validates every learned-item row's `owner` and the owner inside its payload;
- rejects the whole backup on the first foreign or inconsistent record;
- assembles the validated copy in a temporary sibling and atomically replaces
  the destination only after all checks pass.

A rejected restore leaves the destination database and records unchanged.
`LearningStore.backup()` validates the live store before writing, adds the
owner marker to the copy, and writes through a temporary sibling before the
rename.

### R1-02 — `PersonalityMemoryAccess.memory_for()` returned writable memory

`core/agents/memory_access.py` now delegates to
`PersonalityMemoryRegistry.read_memory()`. A cross-owner permitted read returns
the existing `ReadOnlyMemory` facade, which has no `capture`, `correct`,
`archive`, or `verify` method and whose `touch()` is a no-op. The owner's own
read still returns the writable `LongTermMemory`.

### R1-03 — `PersonalityMemoryAccess.learning_for()` returned mutable learning

`core/character_learning.py` adds `ReadOnlyCharacterLearning`, a narrow facade
exposing `facts`, `fact_records`, `exchanges`, `recall`, `summary`, and
`describe` (plus identity and root). It has no `record` attribute and no
`add_fact`, `remember`, `forget_fact`, `clear`, or persistence helper.
`PersonalityMemoryAccess.learning_for()` returns that facade for a cross-owner
read and the writable `CharacterLearning` for the owner's own read.

### R1-04 — `CharacterMemoryView.prune_faded(apply=True)` crossed owners

`core/character_memory_view.py` now requires both the existing read permission
**and** `reader == owner` before applying a prune. A cross-owner permitted
reader may preview faded facts but receives `LearningAccessError` on
`apply=True` before the store is touched. The CLI uses the same view, so it
cannot bypass the rule; the CLI's normal `LearningAccessError` handling exits
with the existing refusal code.

### R1-05 — `LearningStore` owner validation gaps

`core/learning_store.py` now:

- rejects `save_item()` for an item whose owner differs from the store owner;
- rejects an item-id collision whose existing row belongs to another owner;
- filters `get_item()`, `items()`, and `count_items()` to the store owner;
- filters event reads and counts to the store owner;
- skips a foreign event row during `events()` and reports it as skipped rather
  than returning it (preserving the existing corrupt-row tolerance);
- validates the live store before `backup()` and `copy_to()`;
- scopes `clear()` and rollback updates to the store owner.

---

## 2. Read-only interfaces and limits

### `ReadOnlyMemory`

Existing `core.memory_management.ReadOnlyMemory` is reused unchanged. It exposes
read methods and a read-only database facade; `touch()` deliberately returns
zero. Its underlying object is private. It does not expose mutation methods.

### `ReadOnlyCharacterLearning`

New, narrow facade over `CharacterLearning`. It is presentation/read-only:
it cannot save, add, remember, forget, clear, reload, or reach the mutable
record through a public attribute. The underlying object is private.

### Limits

- The facades prevent accidental use of a read path as a write path. They are
  not a process-level security boundary against arbitrary Python code that
  intentionally reaches private attributes or opens a file directly.
- Owner identity is still resolved by the existing
  `core.learning_isolation` policy; no new permission or privacy rule is added.
- R1 does not add encryption, OS-level access control, or TOCTOU redesign.

---

## 3. Owner validation rules

- The authenticated store owner is the `LearningStore.owner` supplied at
  construction, not a value read from the backup.
- A backup must carry `meta.store_owner`; it must equal the destination owner.
- Every `learning_events.owner` and `learned_items.owner` row must equal the
  destination owner.
- The owner inside each event/item JSON payload must also equal the destination
  owner.
- A missing marker, a foreign marker, a foreign row, a malformed payload, or a
  corrupt candidate rejects the whole backup.
- A rejected or failed restore does not modify the destination; the copy is
  assembled beside it and renamed only after validation.
- A backup never includes a foreign row silently: `backup()` refuses a mixed
  live store rather than exporting a partial or mixed copy.

---

## 4. Tests and verification

New focused tests are in `tests/test_owner_isolation_r1.py`:

- owner restores a valid own backup;
- cross-owner restore is refused;
- mixed-owner backup is refused;
- missing owner metadata is refused;
- rejected restore leaves destination records unchanged;
- foreign-owner learning items cannot be saved, read, counted, or backed up;
- cross-owner memory is `ReadOnlyMemory` and cannot be mutated;
- cross-owner learning is `ReadOnlyCharacterLearning` and cannot be mutated;
- owner retains writable memory and learning;
- owner-only pruning, cross-owner preview, and denied pruning without mutation.

The existing `tests/test_character_depth.py` pruning tests now use
`CharacterMemoryView(..., reader="ultron")` so they exercise the owner's
authorized write path rather than the main model's read path.

Verification commands were run in the available environment where possible.
`pytest`, `ruff`, and `mypy` are not installed in the current audit environment;
the unavailable-tool limitation is reported in the final task response. The
source was syntax-parsed with `ast`, and the security boundaries were exercised
with isolated temporary directories.

---

## 5. Remaining limitations and deferred findings

Deferred to R2:

- `MaintenanceService` arbitrary backup destination and unvalidated restore.

Deferred to R3:

- `CompanionStorageService(root=...)` GUI/CLI Romance path reconciliation.

Deferred elsewhere:

- general `StorageRegistry` coverage expansion;
- TOCTOU/descriptor-relative hardening;
- Windows junction/reparse-point validation;
- denial-audit expansion beyond the paths changed here;
- database migrations, encryption, training, weights, and model changes.

No real user database, memory store, backup, or learning file was intentionally
opened or modified by R1.

---

## 6. R1-R2 remediation additions (working tree)

The second remediation pass extends the same fail-closed rules to the durable
memory database, the character learning store, backups, and training datasets.

### Memory database ownership

- `core/memory_db.py` writes an immutable `memory_owner` marker once when a
  managed store is created. An existing owner store must already carry the
  matching marker; an unmarked legacy store, a foreign marker, an empty file, a
  corrupt file, and a newer schema are refused before schema/journal writes.
- The constructor rejects a NUL byte, a `..` component, and a symlink path.
- `save()` / `save_many()` reject a foreign record, a foreign record-id
  collision, and a mixed batch (all-or-nothing).
- `get()`, `list_records()`, `all_records()`, `count()`, `counts_by_kind()`,
  `exists()`, `search_terms()`, `duplicates()`, `touch()`, and `clear()` are
  owner-scoped. A managed reader cannot count, retrieve, reinforce, or clear a
  foreign row; `get()` raises rather than publishing one.
- `backup()` validates the live source and an existing destination, refuses a
  foreign/unmarked destination, refuses self-backup, writes through a sibling
  temporary file, validates the copy, and atomically renames it into place.
- `restore()` validates the destination and candidate owner metadata and every
  row/payload, refuses cross-owner, self, unmarked, corrupt, and newer-schema
  candidates, keeps a `.pre-restore` safety copy, and publishes the candidate
  atomically. A refused restore leaves the destination bytes unchanged.
- SQLite WAL is read through a WAL-aware read-only connection; `immutable=1` is
  used only when no `-wal` sidecar exists, so a stale main file can never hide a
  current marker or a foreign row.

### Learning store and backups

- `LearningStore` now carries a `store_owner` marker, validates the marker
  before schema/journal writes, and refuses unmarked/foreign legacy stores.
- Backup/restore validate the live store, destination, candidate, every event
  and item row, every JSON payload owner, and the schema version. Rejected
  operations leave the destination untouched; publication is atomic.
- `backup()`/`restore()` reject unsafe paths (NUL, `..`, symlink), self
  operations, foreign learning folders, and an existing destination that is not
  a same-owner marked store.
- A failed backup/restore cleans its temporary sibling and sidecars; a successful
  backup/restore does not leave temporary sidecars behind.

### Character learning and training datasets

- `CharacterLearning` normalises the owner through the isolation policy and
  supports a reader distinct from the owner. A cross-owner read is a
  `ReadOnlyCharacterLearning` snapshot; a private owner (Natasha) is refused even
  for the main model.
- `CharacterLearningStore` skips a record whose payload owner is foreign rather
  than publishing it, and writes only when the reader is the store owner.
- `ml/training/datasets.py` excludes the private owner from every aggregated
  dataset, including when `include_private=True` is requested, because the
  access policy refuses the read.

### Tests

`tests/test_owner_isolation_r1.py` adds regression coverage for the memory
database owner marker, cross-owner restore, foreign payload backup refusal,
foreign-row hiding/counting, record-id collision refusal, and corrupt-restore
byte preservation. Existing tests for the learning store, character memory view,
read-only facades, and training datasets remain the compatibility gate.

`pytest`, `ruff`, and `mypy` are not installed in this audit environment; the
changed modules were syntax-compiled and the owner boundaries were exercised
with isolated temporary stores. Full CI remains the acceptance gate.
