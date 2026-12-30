# Phase 0.5 — MySQL CI Fix Report

**Date:** 2026-12-30
**Branch:** freebuff/phase-0-5 (local working branch); `main` HEAD `fa758d2c8f1652263124a4330926c96c2b9406d5`
**Repository:** mahbur-dev/Atlas_Travel
**Workflow:** `.github/workflows/phase05-dual-db.yml`
**Investigation:** `docs/PHASE_0_5_MYSQL_CI_FAILURE_INVESTIGATION.md`

## 1. Root cause

The MySQL 8.0.46 GitHub Actions job failed at `scripts/trigger_verify.py` because that script requires a seeded published `Package` (`build_fixture()` exits with `SystemExit("No published package in this database; run seed_demo first.")` when none exists). The workflow migrated an empty database and then ran trigger verification without seeding. Migrations and trigger migrations succeeded; the failure was a missing CI prerequisite, not a migration, trigger or engine defect.

## 2. Exact workflow change

File changed: `.github/workflows/phase05-dual-db.yml` (MySQL job only).

Diff:

```diff
@@ jobs.mysql env @@
+          DJANGO_ENV: test
           DJANGO_DB_ENGINE: mysql
@@ jobs.mysql run block @@
           python manage.py migrate --noinput
           python manage.py migrate --check
+          python manage.py seed_demo
           MYSQL_DATABASE=atlas_test python scripts/trigger_verify.py
```

- `DJANGO_ENV: test` was added to the MySQL job env block. Local verification showed `seed_demo` uses `SiteSetting.get(...)` which calls the Django cache; with the default `dev` profile the cache backend is Redis, which is not available in CI. `DJANGO_ENV=test` switches the cache to LocMem so `seed_demo` completes without Redis. This does not change the MariaDB or SQLite jobs.
- `python manage.py seed_demo` runs after successful migrations and before `trigger_verify.py`, against the disposable MySQL service container (`atlas_test` on 127.0.0.1:3306) under the existing env block.
- No trigger, model, migration, test or application code was changed.

## 3. Why `seed_demo` is safe in disposable CI

- It runs only against the MySQL service container created by the workflow (`atlas_test` on 127.0.0.1:3306). That database is disposable and destroyed when the job ends. It never touches production.
- `seed_demo` uses the configured Django database connection (ORM), not a hard-coded host or production credential. `ATLAS_SKIP_DOTENV=1` prevents `.env` from leaking production values.
- It is idempotent: re-running updates existing records instead of duplicating.
- It creates demo accounts (`admin@atlas.local`, `ops@atlas.local`, `customer@atlas.local`, `agency@atlas.local`, password `AtlasDemo!2026`). These are demo-only credentials documented in `docs/OPERATIONS.md` and are acceptable in CI/development only.
- It publishes packages through `PackageVersion.publish()` (the real domain path), which is exactly what the trigger verification "publish workflow produced published versions" check asserts.
- No trigger, migration, model, service, test or assertion is weakened. `trigger_verify.py` still requires 36 triggers and all 26 direct SQL checks; pytest still runs afterwards.

## 4. Local MySQL verification results

Environment: MySQL 8.0.40 on 127.0.0.1:3306 (local infra, `skip-log-bin`), Python 3.12, Django 5.2.19, venv `/tmp/atlas-verify-venv`. The `atlas_test` database was dropped and recreated empty before the run to simulate a fresh CI database.

| Step | Result |
|---|---|
| `SET GLOBAL log_bin_trust_function_creators = 1` | OK |
| `python manage.py check` | 0 issues |
| `python manage.py makemigrations --check --dry-run` | No changes detected |
| `python manage.py migrate --noinput` | All migrations applied, including `packages.0004_database_immutability_triggers` and `inventory.0004_capacity_reservation_triggers` |
| `python manage.py migrate --check` | OK |
| `python manage.py seed_demo` | OK — "Done: 2 destinations, 3 hotels, 2 packages." |
| `MYSQL_DATABASE=atlas_test python scripts/trigger_verify.py` | Exit 0 — 36 triggers (expected 36), 26/26 direct SQL checks passed |
| `pytest tests/test_phase05_models.py tests/test_phase05_inventory.py tests/test_phase05_migrations.py` | 28 passed |

Notes:
- Local engine is MySQL 8.0.40, not the CI 8.0.46. Engine-level differences are not expected for this change (migrations and triggers already passed on 8.0.46 in run 52716560888).
- Local server runs with `skip-log-bin`, so the `log_bin_trust_function_creators` step is a no-op locally but is retained for CI where binary logging is enabled.

## 5. Trigger verification results

- Triggers installed: **36** (expected 36).
- Direct SQL checks: **26/26 passed**.
- Draft workflow checks: passed (published versions produced by `seed_demo` = 2; draft create/edit OK; publish gate refuses incomplete draft; ORM refuses content edit after publish).
- Archived database checks: passed (all blocked/allowed expectations met).
- Exit code: 0.

## 6. Remaining blockers

- F-05 remains BLOCKED until the actual GitHub Actions MySQL 8.0.46 job passes with this change. Local verification on 8.0.40 supports the fix but is not CI evidence.
- F-04: no business dataset or owner decision on strict legacy reference exclusivity.
- F-06: production database readiness unverified.
- F-07: Phase 2/3 gate for `GuideAvailability`.

## 7. F-05 status

BLOCKED (pending actual CI run). Local verification of this fix passed on MySQL 8.0.40 (36/36 triggers, 26/26 direct SQL checks, 28/28 tests, seed_demo success). F-05 should be updated to PASS only after the GitHub Actions MySQL 8.0.46 job passes.

## 8. GitHub Actions workflow-dispatch instructions

1. Push is NOT performed by this task. After owner approval to commit/push, run the workflow:
   - Repository: mahbur-dev/Atlas_Travel
   - Branch: main
   - Workflow: "Phase 0.5 dual-database verification" (`.github/workflows/phase05-dual-db.yml`)
   - Trigger: `workflow_dispatch` on `main`.
2. In the MySQL job, confirm:
   - `manage.py check`: 0 issues
   - `makemigrations --check --dry-run`: no changes
   - `migrate --noinput` and `migrate --check`: success
   - `seed_demo`: completes ("Done: 2 destinations, 3 hotels, 2 packages.")
   - `trigger_verify.py`: 36 triggers (expected 36); 26/26 direct SQL checks pass; exit 0
   - pytest: 28 passed, 0 failed
3. Record the run URL and job IDs in `docs/PHASE_0_5_WORKFLOW_DISPATCH_VERIFICATION_REPORT.md` and update F-05 only if all steps pass.

## 9. Git status

- Branch: freebuff/phase-0-5
- HEAD: fa758d2c8f1652263124a4330926c96c2b9406d5
- Working tree: modified `.github/workflows/phase05-dual-db.yml`, modified `docs/PHASE_0_5_IMPLEMENTATION_ACCEPTANCE_AUDIT.md`, plus untracked docs including this report. No commit or push performed.
- `git diff --check`: passed.
