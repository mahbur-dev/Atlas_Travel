# Phase 0.5 — Dual Database Verification Report

Date: 2026-12-30
Branch: freebuff/phase-0-5
HEAD: 9897b417aec09171d8eea6b76074d96ff314097c

## 1. Scope and method

This report records actual MySQL and MariaDB runtime verification for Phase 0.5.
No production database was accessed. No `.env` file was read or modified. Verification used isolated local databases with disposable credentials.

MySQL 8.0.40 and MariaDB 10.11.8 were installed and run in the local sandbox. Django used `DATABASES["default"]` through environment variables. SQLite was not used for these runs.

A GitHub Actions run of `.github/workflows/phase05-dual-db.yml` was also triggered. That run used MySQL 8.0.46 and MariaDB 10.6.28. The MySQL job failed during migration because binary logging was enabled and the service user lacked the SUPER privilege. The MariaDB job passed. The local runs below supersede the failed MySQL CI job.

## 2. MySQL 8.0.40 results

- Engine/version: MySQL 8.0.40 (local build).
- Collation: `utf8mb4_0900_ai_ci`.
- `manage.py check`: 0 issues.
- `makemigrations --check --dry-run`: no changes.
- `migrate --noinput`: success. All Phase 0.5 migrations applied, including `packages.0004_database_immutability_triggers` and `inventory.0004_capacity_reservation_triggers`.
- `migrate --check`: success.
- `scripts/trigger_verify.py`: 36 triggers found (script expects 36 after remediation); 26/26 direct SQL checks passed.
- `tests/test_phase05_models.py`, `test_phase05_inventory.py`, `test_phase05_migrations.py`: 28 passed.
- `tests/test_inventory.py`: 17 passed, including `test_concurrent_reservations_cannot_oversell`.

MySQL test counts for the runs above: 45 passed, 0 failed, 0 skipped.

## 3. MariaDB 10.11.8 results

- Engine/version: MariaDB 10.11.8.
- Collation: `utf8mb4_unicode_ci`.
- `manage.py check`: 0 issues.
- `makemigrations --check --dry-run`: no changes.
- `migrate --noinput`: success. All Phase 0.5 migrations applied, including trigger migrations.
- `migrate --check`: success.
- `scripts/trigger_verify.py`: 36 triggers found (script expects 36 after remediation); 26/26 direct SQL checks passed.
- `tests/test_phase05_models.py`, `test_phase05_inventory.py`, `test_phase05_migrations.py`: 28 passed.
- `tests/test_inventory.py`: 17 passed.

MariaDB test counts for the runs above: 45 passed, 0 failed, 0 skipped.

Note: the original deadlock was resolved by serializing reserve attempts on the parent `RoomType` row. See `docs/PHASE_0_5_DUAL_DATABASE_REMEDIATION_REPORT.md`.

## 4. Constraint, trigger and raw SQL results

- Booking product-reference constraints: verified by Phase 0.5 migration and model tests.
- Booking quantity constraints: verified by Phase 0.5 migration and model tests.
- CapacityReservation guards: verified by Phase 0.5 tests and trigger verification.
- Database trigger creation: succeeded on both engines.
- Database trigger execution: 26/26 direct SQL checks passed on both engines.
- Raw SQL protection: 26/26 checks passed on both engines.
- RELEASED reservation immutability: verified in trigger verification.
- Duplicate and invalid product references: covered by Phase 0.5 tests.
- Transaction rollback behaviour: covered by Phase 0.5 tests.

## 5. Concurrency results

- MySQL 8.0.40: `test_concurrent_reservations_cannot_oversell` passed in 3/3 repeated runs.
- MariaDB 10.11.8: `test_concurrent_reservations_cannot_oversell` passed in 3/3 repeated runs after remediation.

## 6. Commands and environment details

Common settings:
- `DJANGO_DB_ENGINE=mysql`
- `MYSQL_HOST=127.0.0.1`
- `MYSQL_DATABASE=atlas_test`
- `MYSQL_USER=atlas`
- `MYSQL_PASSWORD=atlas_local_dev`
- `MYSQL_TEST_DATABASE=atlas_test`
- `ATLAS_SKIP_DOTENV=1`
- `REDIS_URL=` (empty, so local memory cache is used)

MySQL settings:
- `MYSQL_PORT=3306`
- `MYSQL_COLLATION=utf8mb4_0900_ai_ci`

MariaDB settings:
- `MYSQL_PORT=3307`
- `MYSQL_COLLATION=utf8mb4_unicode_ci`
- `MYSQL_INIT_COMMAND=SET sql_mode='STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO'`

Commands run on both engines:
- `manage.py check`
- `manage.py makemigrations --check --dry-run`
- `manage.py migrate --noinput`
- `manage.py migrate --check`
- `manage.py seed_demo`
- `python scripts/trigger_verify.py`
- `python -m pytest -q tests/test_phase05_models.py tests/test_phase05_inventory.py tests/test_phase05_migrations.py`
- `python -m pytest -q tests/test_inventory.py`

GitHub Actions run: workflow `phase05-dual-db.yml`, run 52703348959.
- MySQL job (8.0.46): failed at `packages.0004_database_immutability_triggers` due to binary logging and missing SUPER privilege.
- MariaDB job (10.6.28): passed, including 28 Phase 0.5 tests.
- SQLite job: passed.

## 7. Findings and blockers

1. Trigger count mismatch: resolved. `scripts/trigger_verify.py` now expects 36 triggers, matching the installed trigger count. See `docs/PHASE_0_5_DUAL_DATABASE_REMEDIATION_REPORT.md`.
2. MariaDB concurrency failure: resolved. `reserve_rooms()` now serializes on the parent `RoomType` row before inserting or locking `RoomInventoryDay` rows. Repeated runs passed on MySQL 8.0.40 (3/3) and MariaDB 10.11.8 (3/3).
3. F-04 remains BLOCKED: no business dataset is available.
4. F-06 remains BLOCKED: no production engine/version, migration state, backup or restore-drill evidence.
5. MariaDB collation and first-class support scope remain open owner decisions.

## 8. Overall verdict

PARTIAL.

Local MySQL 8.0.40 and MariaDB 10.11.8 passed migration, trigger, constraint and concurrency verification. The CI workflow was corrected for MySQL binary logging, but the GitHub Actions job was not re-run. F-05 remains BLOCKED until that CI run completes. F-04 and F-06 remain BLOCKED.
