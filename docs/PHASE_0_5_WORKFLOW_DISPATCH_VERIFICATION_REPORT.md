# Phase 0.5 Workflow Dispatch Verification Report

## Scope

Read-only inspection of GitHub Actions run triggered by `workflow_dispatch` on `main`.

- Repository: `mahbur-dev/Atlas_Travel`
- Branch: `main`
- Commit: `fa758d2c8f1652263124a4330926c96c2b9406d5`
- Workflow: `.github/workflows/phase05-dual-db.yml`
- Run ID: `52716560888`
- Run URL: `https://github.com/mahbur-dev/Atlas_Travel/actions/runs/52716560888`
- Run event: `workflow_dispatch`
- Overall conclusion: `failure`

## Jobs

| Job | Database version | Status | Conclusion |
|---|---|---|---|
| MySQL | MySQL 8.0.46 | completed | failure |
| MariaDB | MariaDB 10.6.28 | completed | success |
| SQLite | SQLite (Python 3.12 runner) | completed | success |

## MySQL job

- Job ID: `163151593831`
- Conclusion: `failure`
- Failing step: step 6, `Run python - <<'PY'`
- Exact error: `No published package in this database; run seed_demo first.`

Observed successful steps in MySQL job:

- `python manage.py check`: `System check identified no issues (0 silenced).`
- `python manage.py makemigrations --check --dry-run`: `No changes detected`
- `python manage.py migrate --noinput`: all migrations applied, including `inventory.0004_capacity_reservation_triggers`
- `python manage.py migrate --check`: no migration error reported

The job failed before `scripts/trigger_verify.py` could complete its direct SQL checks, and before pytest ran. Therefore:

- Trigger count: not verified in this run
- Direct SQL checks: not verified in this run
- Phase 0.5 pytest tests: not run in this run
- Inventory concurrency tests: not run in this run

Root cause: `scripts/trigger_verify.py` calls `build_fixture()`, which requires an existing published `Package` with a published version. The MySQL job migrates an empty database and does not run `seed_demo` or any equivalent seeding step. The workflow invokes `trigger_verify.py` against that empty database, so it exits with `SystemExit("No published package in this database; run seed_demo first.")`.

The MySQL binary-logging remediation worked: migration of trigger-bearing migrations succeeded on MySQL 8.0.46.

## MariaDB job

- Job ID: `163151594105`
- Conclusion: `success`
- Database version: `10.6.28-MariaDB-ubu2204`
- Step 6 run block passed, including `manage.py check`, `makemigrations --check --dry-run`, `migrate --noinput`, `migrate --check`, and pytest.
- Pytest result: `28 passed in 45.34s`
- Failed tests: 0
- Skipped tests: 0 reported
- Trigger verification script is not included in the MariaDB job, so trigger count and direct SQL checks were not run in this job.

## SQLite job

- Job ID: `163151594315`
- Conclusion: `success`
- Python version: 3.12
- `manage.py check`: passed
- `manage.py makemigrations --check --dry-run`: passed (`No changes detected`)
- Pytest result: `28 passed in 33.67s`
- Failed tests: 0
- Skipped tests: 0 reported

## F-05 status

F-05 remains `BLOCKED`.

The corrected workflow was re-run, but the MySQL job failed before trigger verification and Phase 0.5 tests could run. MariaDB and SQLite passed their configured checks. The MySQL failure is a workflow/data-seeding issue, not a migration or binary-logging issue.

## Next move

1. Obtain owner approval to update the workflow so MySQL trigger verification has the required seeded published package data, or adjust the verification step as approved.
2. Re-run the MySQL 8.0.46 job.
3. Record trigger count, direct SQL check results, Phase 0.5 test counts, skipped tests, and concurrency results.
4. Keep F-05 `BLOCKED` until the MySQL job passes.

## Final verdict

`BLOCKED` - MySQL job failed; MariaDB and SQLite passed.