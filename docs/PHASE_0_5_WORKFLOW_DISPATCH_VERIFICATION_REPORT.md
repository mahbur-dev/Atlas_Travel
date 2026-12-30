# Phase 0.5 Workflow Dispatch Verification Report

## Scope

Read-only inspection of the GitHub Actions run triggered by `workflow_dispatch` on `main` after the owner-approved MySQL CI fixture fix.

- Repository: `mahbur-dev/Atlas_Travel`
- Branch: `main`
- Commit: `db986b2fb369d83465aaa25ac3ad436638d7ae69`
- Workflow: `.github/workflows/phase05-dual-db.yml`
- Run ID: `52754623232`
- Run URL: `https://github.com/mahbur-dev/Atlas_Travel/actions/runs/52754623232`
- Run event: `workflow_dispatch`
- Overall conclusion: `success`

## Jobs

| Job | Database version | Job ID | Status | Conclusion |
|---|---|---|---|---|
| MySQL | MySQL 8.0.46 | `163279937078` | completed | success |
| MariaDB | MariaDB 10.6.28 | `163279936436` | completed | success |
| SQLite | SQLite (Python 3.12 runner) | `163279936873` | completed | success |

## MySQL job (Job ID `163279937078`)

Database version: MySQL 8.0.46.

- `python manage.py check`: `System check identified no issues (0 silenced).`
- `python manage.py makemigrations --check --dry-run`: `No changes detected`
- `python manage.py migrate --noinput`: all migrations applied, including `packages.0004_database_immutability_triggers`, `inventory.0004_capacity_reservation_triggers`
- `python manage.py migrate --check`: passed (no error)
- `python manage.py seed_demo`: `Seeding Atlas demo data…` / `Done: 2 destinations, 3 hotels, 2 packages.`
- `MYSQL_DATABASE=atlas_test python scripts/trigger_verify.py`:
  - Triggers installed: **36** (expected 36)
  - Direct-SQL checks: **26/26 passed**
  - Exit code 0
- `python -m pytest -q tests/test_phase05_models.py tests/test_phase05_inventory.py tests/test_phase05_migrations.py`: **28 passed in 44.92s** (0 failed, 0 skipped reported)

## MariaDB job (Job ID `163279936436`)

Database version: MariaDB 10.6.28.

- `python manage.py check`: `System check identified no issues (0 silenced).`
- `python manage.py makemigrations --check --dry-run`: `No changes detected`
- `python manage.py migrate --noinput`: passed
- `python manage.py migrate --check`: passed
- `python -m pytest -q tests/test_phase05_models.py tests/test_phase05_inventory.py tests/test_phase05_migrations.py`: **28 passed in 45.00s** (0 failed)

Note: the MariaDB job does not run `seed_demo` or `trigger_verify.py`, so trigger count and direct SQL checks were not run in this job. Trigger verification for MariaDB was covered by the local MariaDB 10.11.8 run (36/36 triggers, 26/26 direct SQL checks).

## SQLite job (Job ID `163279936873`)

- Python version: 3.12
- `python manage.py check`: passed
- `python manage.py makemigrations --check --dry-run`: `No changes detected`
- `python -m pytest -q tests/test_phase05_models.py tests/test_phase05_inventory.py tests/test_phase05_migrations.py`: **28 passed in 40.06s** (0 failed)

## F-05 status

F-05 moves from `BLOCKED` to `PASS` for database runtime verification.

Evidence now includes an actual GitHub Actions run on commit `db986b2fb369d83465aaa25ac3ad436638d7ae69` where all three jobs passed:

- MySQL 8.0.46: check (0 issues), makemigrations (no changes), migrate --noinput (PASS), migrate --check (PASS), seed_demo (2 destinations, 3 hotels, 2 packages), trigger_verify.py (36/36 triggers, 26/26 direct SQL checks, exit 0), pytest (28 passed).
- MariaDB 10.6.28: check, makemigrations, migrate --noinput, migrate --check, pytest (28 passed).
- SQLite: check, makemigrations, pytest (28 passed).

Production verification remains F-06 (separate, still BLOCKED).

## Final verdict

`PASS` - all three jobs (MySQL 8.0.46, MariaDB 10.6.28, SQLite) passed on commit `db986b2fb369d83465aaa25ac3ad436638d7ae69`.