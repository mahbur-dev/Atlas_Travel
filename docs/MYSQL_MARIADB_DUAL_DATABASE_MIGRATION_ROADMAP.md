# MySQL and MariaDB Dual-Database Migration Roadmap

Date: 2026-12-30
Branch: freebuff/phase-0-5
HEAD: ac3e04331ff4fa3df83c1e02b94bdd34751ada30

## 1. Purpose

This roadmap prepares Atlas Travel for a future migration from SQLite to MySQL 8.0.16+ and MariaDB 10.6+, with both engines supported. It is documentation only. No implementation, migration, server installation or production access is performed in this task.

## 2. Stage A — Compatibility (keep SQLite functional)

Goal: ensure the application runs on SQLite while MySQL and MariaDB support is verified.

Actions:
- Keep `DJANGO_DB_ENGINE=sqlite` as the default.
- Do not remove SQLite support.
- Verify all queries use the Django ORM.
- Identify and document backend-specific code (triggers, raw SQL, generated columns).
- Confirm `USE_TZ = True` and UTC storage.
- Confirm `utf8mb4` character set for MySQL/MariaDB.

Exit criteria:
- All existing tests pass on SQLite.
- Compatibility gaps documented (see consolidated review).

## 3. Stage B — Disposable test environments

### 3.1 Minimum versions
- MySQL 8.0.16 or newer.
- MariaDB 10.6 or newer.

### 3.2 Database creation requirements
- Isolated disposable databases (not production).
- Test user with CREATE, DROP, CREATE TRIGGER, DROP TRIGGER, INDEX, ALTER privileges.
- Character set `utf8mb4`, collation engine-appropriate.
- InnoDB storage engine.

### 3.3 Test settings approach
- Set `DJANGO_DB_ENGINE=mysql`.
- Set `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_DATABASE`, `MYSQL_USER`, `MYSQL_PASSWORD`.
- Set `MYSQL_TEST_DATABASE` for the test runner.
- For MariaDB, use a MariaDB-appropriate collation (`utf8mb4_unicode_ci` or `utf8mb4_general_ci`) instead of `utf8mb4_0900_ai_ci`.
- Use environment variables only; do not modify `.env`.

### 3.4 Migration forward/reverse/reapply tests
- `manage.py migrate --noinput` on a fresh database.
- `manage.py migrate --check` (no pending migrations).
- Reverse to pre-Phase-0.5 state, then reapply.
- `makemigrations --check --dry-run` (no changes).

### 3.5 Constraint and trigger tests
- Verify all check constraints and unique constraints exist with correct names.
- Verify 34 package immutability triggers on MySQL/MariaDB.
- Verify 2 capacity reservation triggers on MySQL/MariaDB.
- Run `scripts/trigger_verify.py`.

### 3.6 Concurrency tests
- Row-level locking via `select_for_update()`.
- `skip_locked` behaviour.
- Two-writer race scenarios (mysql_only tests).

### 3.7 Regression tests
- Full pytest suite on both engines.
- MySQL-only tests (currently skipped on SQLite) must run and pass.

## 4. Stage C — Production migration preparation

### 4.1 Schema mapping
- Build schema from migrations only; never copy SQLite file into MySQL/MariaDB.
- Run `manage.py migrate --noinput` on the target engine.

### 4.2 Existing data export/import
- Export from SQLite with `dumpdata` (natural foreign keys, natural primary keys).
- Exclude contenttypes and auth.permission.
- Load into target with `loaddata`.
- Compare row counts before and after.

### 4.3 UUID preservation
- UUID fields are stored as char(32); values must be preserved exactly.

### 4.4 Foreign-key integrity
- Verify all FKs resolve after import.
- `PROTECT` constraints prevent deletion of referenced rows.

### 4.5 Sequence/auto-increment handling
- Django `BigAutoField` sequences must be reset after bulk load.
- Verify next ID values on the target engine.

### 4.6 Decimal precision
- All DecimalFields have explicit `max_digits`/`decimal_places`.
- Verify no rounding or truncation occurs.

### 4.7 Date/time conversion
- SQLite stores dates as text; target stores as DATE/DATETIME.
- Django handles conversion; verify timezone-aware values.

### 4.8 JSON preservation
- JSONFields stored as TEXT (SQLite) or native JSON (MySQL/MariaDB).
- Verify all JSON values round-trip correctly.

### 4.9 File/media references
- Media files are on disk, not in the database.
- Back up `media/` and `private_media/` separately.

### 4.10 Password and authentication data preservation
- `PII_ENCRYPTION_KEY` and `TOTP_ENCRYPTION_KEY` must remain identical.
- Password hashes (Argon2id/PBKDF2) are portable.

### 4.11 Booking and payment data reconciliation
- Verify booking counts, payment counts, refund counts.
- Verify capacity reservation rows (none expected before migration).
- Verify price snapshot rows.

### 4.12 Row counts and checksums
- Compare row counts for every model.
- Run checksums on critical tables.

### 4.13 Rollback and recovery
- Keep the SQLite file untouched until verification passes.
- Restore from backup if migration fails.
- Re-enter data created after cutover if rolling back.

## 5. Stage D — Production cutover

### 5.1 Preconditions
- Confirmed production engine/version.
- Verified current migration state.
- Fresh verified backup.
- Successful restore drill.
- Read-only legacy-data audit passed.
- MySQL/MariaDB runtime verification passed.
- Forward and reverse migration evidence on target engine.
- Trigger and constraint verification passed.
- Rollback procedure documented and tested.

### 5.2 Owner approval gates
- Explicit owner approval before any production access.
- Explicit owner approval before any migration execution.
- Explicit owner approval for maintenance window.
- Explicit owner approval for cutover.

### 5.3 Cutover steps (future, not now)
1. Take maintenance window.
2. Create fresh backup.
3. Run migration on target.
4. Verify triggers and constraints.
5. Run smoke tests.
6. Switch application configuration.
7. Restart application.
8. Monitor.

### 5.4 Rollback (future, not now)
1. Revert configuration to SQLite.
2. Restart application.
3. Re-enter any data created on target after cutover.

## 6. Exact blockers and owner decisions

| Blocker | Status | Unblocked by |
|---|---|---|
| F-04 legacy data | BLOCKED | Approved production copy + owner decision |
| F-05 runtime verification | BLOCKED | Isolated MySQL 8.0.16+ and MariaDB 10.6+ servers |
| F-06 production readiness | BLOCKED | Production engine/version, migration state, backup, restore drill |
| MariaDB collation strategy | Open | Owner decision |
| MariaDB as first-class target | Open | Owner decision |

## 7. Recommended implementation sequence

1. Owner approval to provision isolated test servers.
2. Add MariaDB collation handling (separate task, owner-approved).
3. Run full migration cycle on both engines.
4. Run trigger, constraint and concurrency tests.
5. Run read-only legacy-data audit on approved production copy.
6. Obtain fresh backup and complete restore drill.
7. Obtain explicit owner approval for production migration.

## 8. Files and code areas that may require future changes

- `atlas/settings.py` — engine switch, collation, sql_mode.
- `apps/inventory/services.py` — `skip_locked` MariaDB handling.
- `apps/agencies/kyc.py` — generated columns verification.
- Trigger migrations — MariaDB syntax verification.
- `tests/conftest.py` — test gating for MariaDB.
- `scripts/trigger_verify.py` — MariaDB trigger verification.

## 9. Restrictions preserved

- No source-code changes.
- No model changes.
- No migration changes.
- No test changes.
- No settings changes.
- No dependency changes.
- No database server installation.
- No database creation or writes.
- No production database access.
- No `.env` reading or modification.
- No commit, push or deployment.

Branch: freebuff/phase-0-5
HEAD: ac3e04331ff4fa3df83c1e02b94bdd34751ada30
Production system accessed: NO
