# Phase 0.5 — Dual Database Remediation Report

Date: 2026-12-30
Branch: freebuff/phase-0-5
HEAD: 9897b417aec09171d8eea6b76074d96ff314097c

## 1. Scope

This report records remediation of the three findings from the dual-database verification run:
1. MariaDB concurrency deadlock in `tests/test_inventory.py::test_concurrent_reservations_cannot_oversell`.
2. MySQL GitHub Actions failure during trigger migration because binary logging was enabled and the service user lacked SUPER privilege.
3. Trigger count mismatch: 36 installed triggers versus 34 expected by `scripts/trigger_verify.py`.

No production database, `.env`, migration history, commit, push or deployment was involved. The two existing uncommitted verification-report changes were preserved.

## 2. Finding 1 — MariaDB concurrency deadlock

### 2.1 Root cause

The deadlock occurred while two transactions created missing `RoomInventoryDay` rows and then locked inventory rows.

Deadlock evidence from `SHOW ENGINE INNODB STATUS` showed this cycle:
- Transaction A held an exclusive lock on the unique key for one `(room_type_id, stay_date)` pair and waited for a primary-key record lock held by transaction B.
- Transaction B held that primary-key record lock and waited for an S lock on the same unique key held by transaction A.

The cycle came from `reserve_rooms()` in `apps/inventory/services.py`. It called `get_or_create_inventory_day()` for every stay night before locking. Those inserts can run concurrently. One transaction could insert a missing night while another transaction had already locked the corresponding unique key through `SELECT ... FOR UPDATE`. MariaDB then deadlocked on the unique index during insert/lock acquisition.

The approved room lock order is unchanged: `RoomInventoryDay` rows are locked after the missing night rows are ensured. The missing piece was serialization before any insert or lock acquisition for the same room type.

### 2.2 Code change

File: `apps/inventory/services.py`

`reserve_rooms()` now locks the parent `RoomType` row before ensuring any inventory-day rows:

```python
RoomType.objects.select_for_update().get(pk=room_type.pk)
```

This is inside the existing `transaction.atomic()` block and runs before:

```python
for stay_date in stay_nights:
    get_or_create_inventory_day(room_type, stay_date)
```

Effect:
- Concurrent reserve attempts for the same room type serialize on the `RoomType` row.
- No two transactions insert or lock `RoomInventoryDay` rows concurrently for the same room type.
- Overselling protection is unchanged: `SELECT ... FOR UPDATE` on `RoomInventoryDay`, availability calculation, and `RoomReservation` creation remain in the same transaction.
- No retry loop was added.
- No constraint was weakened.

### 2.3 Repeated concurrency results

MySQL 8.0.40:
- Run 1: 1 passed in 47.08s
- Run 2: 1 passed in 41.91s
- Run 3: 1 passed in 65.01s

MariaDB 10.11.8:
- Run 1: 1 passed in 29.63s
- Run 2: 1 passed in 37.34s
- Run 3: 1 passed in 23.66s

Result: 6/6 passed. No deadlock 1213 occurred after the fix.

## 3. Finding 2 — MySQL GitHub Actions binary logging

### 3.1 Root cause

GitHub Actions run 52703348959 used MySQL 8.0.46 with binary logging enabled. The migration `packages.0004_database_immutability_triggers` creates triggers. The CI `atlas` user does not have SUPER privilege, so MySQL rejected trigger creation under binary logging.

### 3.2 Fix

File: `.github/workflows/phase05-dual-db.yml`

Before migration, the MySQL job now connects as root and sets:

```sql
SET GLOBAL log_bin_trust_function_creators = 1;
```

This is applied only to the disposable CI MySQL service. It does not grant application privileges, does not change production settings, and does not weaken production security.

### 3.3 GitHub Actions status

The workflow edit is present in the working tree. The previous GitHub Actions run remains:
- Run ID: 52703348959
- MySQL 8.0.46: failed at `packages.0004_database_immutability_triggers` due to binary logging/SUPER privilege.
- MariaDB 10.6.28: passed, including 28 Phase 0.5 tests.
- SQLite: passed.

The updated workflow was not committed or pushed, so the CI job was not re-run. Re-running it requires owner approval for commit/push.

## 4. Finding 3 — Trigger count mismatch

### 4.1 Verification

Inspection of trigger migrations and `scripts/trigger_verify.py` confirms 36 installed triggers are intentional:
- 34 from the original trigger set.
- 2 capacity-reservation triggers added in Phase 0.5.

Actual trigger verification results:
- MySQL 8.0.40: 36/36 triggers, 26/26 direct SQL checks passed.
- MariaDB 10.11.8: 36/36 triggers, 26/26 direct SQL checks passed.

### 4.2 Code change

File: `scripts/trigger_verify.py`

```python
EXPECTED_TRIGGERS = 36
```

The script now matches the actual installed trigger count. Exit code is 0 when all 36 triggers and 26 direct SQL checks pass.

## 5. Complete verification results

### 5.1 MySQL 8.0.40

- `manage.py check`: 0 issues.
- `makemigrations --check --dry-run`: no changes.
- `migrate --noinput`: success.
- `migrate --check`: success.
- `scripts/trigger_verify.py`: 36 triggers found (expected 36); 26/26 direct SQL checks passed.
- `tests/test_phase05_models.py`, `test_phase05_inventory.py`, `test_phase05_migrations.py`: 28 passed.
- `tests/test_inventory.py`: 17 passed.
- `test_concurrent_reservations_cannot_oversell`: 3/3 passed.

Counts for the MySQL runs above: 45 passed, 0 failed, 0 skipped.

### 5.2 MariaDB 10.11.8

- `manage.py check`: 0 issues.
- `makemigrations --check --dry-run`: no changes.
- `migrate --noinput`: success.
- `migrate --check`: success.
- `scripts/trigger_verify.py`: 36 triggers found (expected 36); 26/26 direct SQL checks passed.
- `tests/test_phase05_models.py`, `test_phase05_inventory.py`, `test_phase05_migrations.py`: 28 passed.
- `tests/test_inventory.py`: 17 passed.
- `test_concurrent_reservations_cannot_oversell`: 3/3 passed.

Counts for the MariaDB runs above: 45 passed, 0 failed, 0 skipped.

### 5.3 SQLite regression

Command: `DJANGO_ENV=test ... pytest -q`

Result: 849 passed, 65 skipped, 0 failed.

### 5.4 GitHub Actions

Not re-run after the workflow edit. Previous run 52703348959:
- MySQL 8.0.46: failed during migration.
- MariaDB 10.6.28: passed, including 28 Phase 0.5 tests.
- SQLite: passed.

## 6. F-05 status

F-05 remains BLOCKED. Local MySQL 8.0.40 and MariaDB 10.11.8 now pass migration, trigger, constraint and concurrency verification. The CI configuration has been corrected, but the GitHub Actions job has not been re-run because no commit or push was performed. Production database verification remains outside scope.

## 7. Remaining blockers

- GitHub Actions MySQL job must be re-run after the workflow change is committed and pushed by owner approval.
- F-04 remains BLOCKED: no business dataset and no owner decision on strict legacy reference exclusivity.
- F-06 remains BLOCKED: no production database verification, backup or restore drill.
- F-07 remains a Phase 2/3 gate for guide availability.

## 8. Git status

- Branch: `freebuff/phase-0-5`
- HEAD: `9897b417aec09171d8eea6b76074d96ff314097c`
- Uncommitted changes:
  - `apps/inventory/services.py`
  - `scripts/trigger_verify.py`
  - `.github/workflows/phase05-dual-db.yml`
  - `docs/PHASE_0_5_IMPLEMENTATION_ACCEPTANCE_AUDIT.md`
  - `docs/PHASE_0_5_DUAL_DATABASE_VERIFICATION_REPORT.md`
  - `docs/PHASE_0_5_DUAL_DATABASE_REMEDIATION_REPORT.md`
No commit or push was performed.
