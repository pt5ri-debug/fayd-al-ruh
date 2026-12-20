# Phase 5A-R5-05 — Unified Cross-Store Backup Manifest

**Status:** PASS for the synthetic test suite. The engine is
`core/memory_backup.py`; the existing single-store backup interfaces are
unchanged and `gui.maintenance.MaintenanceService` exposes the unified methods.

## 1. Why a manifest, not a merge

The project keeps separate physical stores on purpose. This phase does not merge
SQLite, JSON, and JSONL. It adds one versioned inventory over them.

| Component | Store | Format | Role |
|---|---|---|---|
| `memory/<owner>/memory.sqlite3` | long-term memory | SQLite | authoritative |
| `learning/<owner>/learning.sqlite3` | learning events/procedures | SQLite | authoritative |
| `characters/learning/character_learning/<owner>.json` | character facts/exchanges | JSON | authoritative |
| `learning/fayd_al_ruh/<main-or-characters/...>/records.jsonl` | provenance records | JSONL | authoritative |
| `learning/fayd_al_ruh/<...>/stats.json` | record counts | JSON | optional |
| `learning/fayd_al_ruh/audit/learning-audit.jsonl` | shared audit | JSONL | optional; main owner only |

The shared audit is deliberately **not** included in a character's backup: it
contains other owners' activity, and a mixed-owner backup is refused.

## 2. Manifest

`core/memory_backup.py`

- `BACKUP_FORMAT = "fayd-unified-memory-backup"`, `BACKUP_FORMAT_VERSION = 1`.
- `BackupComponent` records `store`, `owner`, backup `path`, restore `target`,
  `format`, `schema_version`, `role`, `sha256`, `size`, `modified_at`, `required`.
- `BackupManifest` records `owner`, `created_at`, `snapshot_started`,
  `snapshot_finished`, `atomic=False`, `notes`, and every component.
- `UnifiedBackupService.backup` refuses an existing destination, copies each
  component, hashes it, writes the manifest atomically, then verifies the whole
  backup. A failed backup removes only the directory it created; a previous valid
  backup is untouched.

## 3. Verification

`UnifiedBackupService.verify` checks, before any restore:

1. Manifest format/version/owner.
2. Private-owner capability before path resolution.
3. Every component owner equals the manifest owner (mixed-owner refused).
4. Exact file set: no missing, extra, duplicate, absolute, `..`, symlink, or
   hard-linked file.
5. Size and SHA-256.
6. SQLite `PRAGMA integrity_check`, schema version, and owner marker.
7. JSON parses to an object.
8. JSONL parses every complete record; an incomplete trailing record is reported
   as `data_loss=True` with a warning, not a crash.

## 4. Restore

`UnifiedBackupService.restore`:

1. Calls `verify` first.
2. Stages every file under `.unified-restore-<token>` and re-checks hash/SQLite/
   JSON/JSONL there.
3. Copies every existing live target into `.unified-pre-restore-<token>`.
4. Replaces only after every candidate is staged and verified.
5. Removes stale SQLite `-wal`/`-shm` sidecars.
6. On any failure, restores every affected target from the recovery point.
7. Keeps the recovery point on success; `rollback(recovery_path)` restores it.

The manifest records `atomic=False` and the snapshot window, because the stores
are separate files and cannot be copied in one transaction.

## 5. Mandatory tests

`tests/test_security_phase5a_r5.py`:

- full synthetic backup (6 components, exact manifest/hashes)
- missing/extra/modified file refusal
- wrong-owner refusal
- mixed-owner component refusal
- Natasha backup/restore capability requirement
- invalid candidate leaves live data unchanged
- failed restore rolls back every component
- interrupted backup preserves the previous valid backup
- JSONL partial tail reported as data loss
- restore into a separate temporary root
- rollback recovery point
- `MaintenanceService.unified_backup` delegation

## 6. Limitations

- The snapshot is not atomic across stores; the manifest states this explicitly.
- The engine is tested with synthetic temporary roots only. It was not run
  against real data in this phase.
- The existing single-store `MaintenanceService.backup/restore` remains for
  compatibility; the unified engine is the cross-store path.
