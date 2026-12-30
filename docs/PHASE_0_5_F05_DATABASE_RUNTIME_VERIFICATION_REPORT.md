# Phase 0.5 — F-05 MySQL / MariaDB Runtime Verification Report

Date: 2026-12-30
Branch: freebuff/phase-0-5
HEAD: ac3e04331ff4fa3df83c1e02b94bdd34751ada30

## 1. Repository baseline and Git status

- Branch: freebuff/phase-0-5
- HEAD: ac3e04331ff4fa3df83c1e02b94bdd34751ada30
- Git status at start: 32 entries — 10 modified tracked files and 22 untracked files, no staged changes.
- No file was changed before this verification except the report created by this task and the F-05 section update in `docs/PHASE_0_5_IMPLEMENTATION_ACCEPTANCE_AUDIT.md`.
- No commits, pushes, deployments, branch changes, `.env` reads/creates or production database access occurred.

## 2. Available database engines and exact versions

### 2.1 MySQL

- Status: NOT AVAILABLE.
- Required minimum: MySQL 8.0.16 or newer.
- Binary search: `command -v mysql mariadb mysqld mariadbd` returned no executable (exit code 1).
- `find / -name mysqld` and `find / -name mariadbd` returned no results.
- No MySQL process is running (`ps aux` shows none).
- No MySQL socket file exists (`/var/run/mysqld` absent; no `*.sock` for mysql/mariadb).
- No listener on TCP 3306/3307 (`ss`/`netstat` show none).
- No container runtime is available (`docker`, `podman`, `nerdctl` not found).
- No root privileges are available (`id` shows uid 1001, non-root); `apt-get` cannot write the package lists.
- No MySQL server package or tarball is cached locally.

### 2.2 MariaDB

- Status: NOT AVAILABLE.
- Required minimum: MariaDB 10.6 or newer.
- Same findings as MySQL: no binary, no process, no socket, no port, no container runtime, no root, no cached package.

### 2.3 SQLite (context only — not a substitute)

- SQLite version: 3.45.1.
- SQLite is the only engine exercised in this environment.
- SQLite results are recorded here for context only. They are not claimed as MySQL or MariaDB verification.

### 2.4 Python, Django and driver

- Python: 3.12.3.
- Django: 5.2.19.
- Database driver (configured for MySQL mode): PyMySQL 1.2.4 (`pymysql.VERSION` = (1, 2, 4, 'final')).
- Operating system: Ubuntu 24.04.5 LTS, x86_64, glibc 2.39.
- Kernel: Linux 4.19.0-gvisor.
- Virtual environment used: `/tmp/atlas-verify-venv` (created from `requirements.txt` by a prior verification run; not committed).

### 2.5 Django MySQL settings (from `atlas/settings.py`)

- Engine: `django.db.backends.mysql` when `DJANGO_DB_ENGINE=mysql`.
- Host/port: `MYSQL_HOST` (default `127.0.0.1`) / `MYSQL_PORT` (default `3306`).
- Database/user/password: `MYSQL_DATABASE` (default `atlas`) / `MYSQL_USER` (default `atlas`) / `MYSQL_PASSWORD` (default `atlas_local_dev`).
- Charset: `utf8mb4`.
- SQL mode: `STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION`.
- Isolation level: `read committed`.
- Test database: `MYSQL_TEST_DATABASE` (default `atlas_test`), charset `utf8mb4`, collation `utf8mb4_0900_ai_ci`.
- No `.env` file was read, created or modified. Environment variables were not sourced from `.env`.

## 3. MySQL verification results

- Status: BLOCKED — no MySQL server is available.
- No MySQL version could be recorded because no server exists.
- No migration, constraint, trigger, raw-SQL, locking or concurrency test ran on MySQL.
- No MySQL PASS is claimed.

## 4. MariaDB verification results

- Status: BLOCKED — no MariaDB server is available.
- No MariaDB version could be recorded because no server exists.
- No migration, constraint, trigger, raw-SQL, locking or concurrency test ran on MariaDB.
- No MariaDB PASS is claimed.

## 5. Migration forward / reverse / reapply results

- Status: NOT RUN on MySQL or MariaDB.
- Reason: no MySQL/MariaDB server is available.
- The only migration round-trip evidence in this environment is the SQLite disposable-database round-trip recorded in `docs/PHASE_0_5_IMPLEMENTATION_ACCEPTANCE_AUDIT.md` §6.4 (`tests/test_phase05_migrations.py` passed on SQLite). That evidence is SQLite-only and is not claimed for MySQL or MariaDB.
- No production database was migrated.

## 6. Constraint and trigger results

- Status: NOT RUN on MySQL or MariaDB.
- Reason: no MySQL/MariaDB server is available.
- The constraints and triggers that would be verified on MySQL/MariaDB are:
  - `ck_booking_product_reference` (`apps/bookings/migrations/0005_product_refs_quantity_and_constraints.py:79`).
  - Booking quantity constraints.
  - CapacityReservation target/product consistency and ACTIVE/CONSUMED/RELEASED state rules.
  - MySQL BEFORE UPDATE trigger for CapacityReservation (`apps/inventory/migrations/0004_capacity_reservation_triggers.py:17-74`).
- The trigger SQL exists in the migration but its creation and execution on MySQL/MariaDB were not tested.
- No constraint was weakened or removed.

## 7. Raw SQL protection results

- Status: NOT RUN on MySQL or MariaDB.
- Reason: no MySQL/MariaDB server is available.
- The raw-SQL checks that would be run are listed in `docs/PHASE_0_5_IMPLEMENTATION_ACCEPTANCE_AUDIT.md` §6.3 and include:
  - Invalid raw `UPDATE` cannot revive a RELEASED reservation (`RELEASED → ACTIVE`).
  - Invalid raw `UPDATE` cannot reassign protected ownership, quantity, target or time fields.
  - Valid lifecycle transitions (`ACTIVE → CONSUMED → RELEASED`) remain possible.
  - MySQL raw `INSERT`/`UPDATE` mismatch rejection and legal transition acceptance.
  - MySQL unique-index behavior for multiple `RELEASED` rows (`active_marker = NULL`) versus duplicate ACTIVE/CONSUMED rows.
- No raw SQL was executed against any database in this verification.

## 8. Row-locking and concurrency results

- Status: NOT RUN on MySQL or MariaDB.
- Reason: no MySQL/MariaDB server is available.
- The concurrency checks that would be run are listed in `docs/PHASE_0_5_IMPLEMENTATION_ACCEPTANCE_AUDIT.md` §6.3 and include:
  - `select_for_update()` obtains the required row lock.
  - Concurrent capacity reservations cannot exceed available capacity.
  - ACTIVE and CONSUMED reservations are counted correctly; RELEASED reservations no longer consume capacity.
  - Duplicate active reservations are prevented.
  - Transaction rollback releases locks and leaves no partial reservations.
  - Lock ordering follows the approved A-1 sequence: GuideAvailability rows → capacity target rows → InventoryHold rows.
  - `select_for_update(skip_locked=True)` behavior and transaction rollback on failure.
- SQLite row-lock claims are not made. SQLite serialises writes, so row-level locking cannot be proven on SQLite.

## 9. Regression test counts

- Status: NOT RUN on MySQL or MariaDB.
- Reason: no MySQL/MariaDB server is available.
- The tests that would run on MySQL/MariaDB are listed in `docs/PHASE_0_5_IMPLEMENTATION_ACCEPTANCE_AUDIT.md` §6.3:
  - `tests/test_phase05_models.py`
  - `tests/test_phase05_inventory.py`
  - `tests/test_phase05_migrations.py`
  - Relevant booking, inventory, transition, pricing and payment regression tests.
  - MySQL-only concurrency tests marked `mysql_only` / `requires_mysql` (skipped on SQLite).
- Counts on MySQL/MariaDB: 0 passed, 0 failed, 0 skipped, 0 unavailable-ran. All listed tests are unavailable on MySQL/MariaDB in this environment.
- SQLite-only counts from the prior read-only verification (context only, not MySQL/MariaDB evidence) are recorded in `docs/PHASE_0_5_IMPLEMENTATION_ACCEPTANCE_AUDIT.md` §6.4: 192 passed, 0 failed, 37 skipped, 229 executed. Those skips are MySQL-only skips.

## 10. Skipped and unavailable tests with reasons

| Test group | Status | Reason |
|---|---|---|
| MySQL forward/reverse/reapply migrations | Unavailable | No MySQL server |
| MariaDB forward/reverse/reapply migrations | Unavailable | No MariaDB server |
| MySQL trigger creation and execution | Unavailable | No MySQL server |
| MariaDB trigger creation and execution | Unavailable | No MariaDB server |
| MySQL raw SQL protection checks | Unavailable | No MySQL server |
| MariaDB raw SQL protection checks | Unavailable | No MariaDB server |
| MySQL row-lock and concurrency checks | Unavailable | No MySQL server |
| MariaDB row-lock and concurrency checks | Unavailable | No MariaDB server |
| MySQL `mysql_only` / `requires_mysql` tests | Unavailable (skipped on SQLite) | SQLite is not MySQL; row locking differs |
| MariaDB `mysql_only` / `requires_mysql` tests | Unavailable | No MariaDB server |
| Phase 0.5 regression suite on MySQL/MariaDB | Unavailable | No MySQL/MariaDB server |

## 11. Defects found

- None recorded. No MySQL or MariaDB test ran, so no reproducible compatibility or integrity defect could be observed.
- The F-03 trigger guards remain unverified at the database level because no MySQL/MariaDB server exists. This is an infrastructure gap, not a recorded defect.

## 12. Final F-05 verdict

- Verdict: BLOCKED.
- Required MySQL and MariaDB verification did not complete because neither engine is available in this environment.
- MySQL: unverified.
- MariaDB: unverified.
- No PASS is claimed for either engine.
- No source, model, migration, trigger, test, settings or `.env` file was changed by this verification.

## Infrastructure needed to unblock F-05

- A disposable MySQL 8.0.16 or newer server (local or container), reachable by Django via `DJANGO_DB_ENGINE=mysql` and the existing `MYSQL_*` environment variables.
- A disposable MariaDB 10.6 or newer server, reachable the same way, with a MariaDB-compatible test database name and collation configured as required by the audit (§6.3 item 7).
- A container runtime (Docker/Podman) or root-level package installation capability, neither of which is present in this environment.
- No production database, production credentials or `.env` file may be used.
