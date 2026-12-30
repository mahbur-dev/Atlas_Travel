# Phase 0.5 — MySQL CI Fix: Final Pre-Commit Review (READ-ONLY)

**Date:** 2026-12-30
**Review type:** Read-only final pre-commit review
**Repository:** mahbur-dev/Atlas_Travel
**Branch:** freebuff/phase-0-5
**HEAD:** fa758d2c8f1652263124a4330926c96c2b9406d5
**Workflow:** .github/workflows/phase05-dual-db.yml
**Scope reviewed:** .github/workflows/phase05-dual-db.yml, docs/PHASE_0_5_IMPLEMENTATION_ACCEPTANCE_AUDIT.md, docs/PHASE_0_5_MYSQL_CI_FAILURE_INVESTIGATION.md, docs/PHASE_0_5_MYSQL_CI_FIX_REPORT.md, docs/PHASE_0_5_POST_PUSH_CI_VERIFICATION_REPORT.md, docs/PHASE_0_5_WORKFLOW_DISPATCH_VERIFICATION_REPORT.md

---

## 1. Branch and HEAD

- Current branch: `freebuff/phase-0-5`
- HEAD: `fa758d2c8f1652263124a4330926c96c2b9406d5`
- No commit or push was performed during this review.

## 2. Complete changed-file inventory

Tracked (modified):
- `.github/workflows/phase05-dual-db.yml`
- `docs/PHASE_0_5_IMPLEMENTATION_ACCEPTANCE_AUDIT.md`

Untracked (new, docs only):
- `docs/PHASE_0_5_MYSQL_CI_FAILURE_INVESTIGATION.md`
- `docs/PHASE_0_5_MYSQL_CI_FIX_REPORT.md`
- `docs/PHASE_0_5_POST_PUSH_CI_VERIFICATION_REPORT.md`
- `docs/PHASE_0_5_WORKFLOW_DISPATCH_VERIFICATION_REPORT.md`

No staged changes (`git diff --cached` empty). No `.env` file was read, modified, created, staged, committed or pushed. No source, model, migration, trigger, test or settings file was changed. No production database was accessed.

## 3. Workflow review result

MySQL job env block (reviewed):
- `DJANGO_ENV: test` (added) — switches cache to LocMem so `seed_demo`'s `SiteSetting.get` does not need Redis.
- `DJANGO_DB_ENGINE: mysql`
- `MYSQL_HOST: 127.0.0.1`, `MYSQL_PORT: 3306`, `MYSQL_DATABASE: atlas_test`, `MYSQL_USER: atlas`, `MYSQL_PASSWORD: atlas_local_dev`, `MYSQL_TEST_DATABASE: atlas_test`, `MYSQL_COLLATION: utf8mb4_0900_ai_ci`, `ATLAS_SKIP_DOTENV: 1`

MySQL job run block (reviewed, in order):
1. `SET GLOBAL log_bin_trust_function_creators = 1`
2. `python manage.py check`
3. `python manage.py makemigrations --check --dry-run`
4. `python manage.py migrate --noinput`
5. `python manage.py migrate --check`
6. `python manage.py seed_demo` (added)
7. `MYSQL_DATABASE=atlas_test python scripts/trigger_verify.py`
8. `python -m pytest -q tests/test_phase05_models.py tests/test_phase05_inventory.py tests/test_phase05_migrations.py`

Result: the run block matches the approved scope. `seed_demo` runs after successful migrations and before `trigger_verify.py`, against the disposable MySQL service container (`atlas_test` on 127.0.0.1:3306). The existing Phase 0.5 pytest step is retained.

## 4. MariaDB and SQLite jobs

- Diff of `.github/workflows/phase05-dual-db.yml` contains only MySQL-job lines (`DJANGO_ENV: test` and `python manage.py seed_demo`). No MariaDB or SQLite job line changed.
- Result: PASS — MariaDB and SQLite jobs remain intact.

## 5. seed_demo safety assessment

`apps/core/management/commands/seed_demo.py` (read-only inspection):
- Uses the configured Django database connection only (ORM `get_or_create`/`update_or_create`); no hard-coded host or production credential.
- `ATLAS_SKIP_DOTENV=1` in the workflow prevents `.env` from leaking production values.
- Runs only against the disposable MySQL service container created by the workflow (`atlas_test`); that database is destroyed when the job ends.
- Idempotent: published versions are not rewritten on re-run; only departures are topped up.
- Publishes packages through `PackageVersion.publish()` (the real domain path), which is what `trigger_verify.py`'s "publish workflow produced published versions" check asserts.
- Creates demo-only accounts (`admin@atlas.local`, `ops@atlas.local`, `customer@atlas.local`, `agency@atlas.local`, password `AtlasDemo!2026`), acceptable in CI/development only; documented in docs/OPERATIONS.md.
- `SiteSetting.get("CHECKOUT_HOLD_MINUTES")` uses the Django cache; `DJANGO_ENV: test` switches it to LocMem, avoiding Redis dependency in CI.
- No production access, no real customer data, no trigger/migration/model/test change.

Result: PASS — safe for disposable CI use only; must never run against production.

## 6. Documentation consistency assessment

- `docs/PHASE_0_5_MYSQL_CI_FIX_REPORT.md` records root cause, exact workflow change, seed_demo safety, local MySQL 8.0.40 verification (36/36 triggers, 26/26 direct SQL checks, 28 tests, seed_demo success), remaining blockers, F-05 BLOCKED status, and exact `workflow_dispatch` instructions.
- `docs/PHASE_0_5_IMPLEMENTATION_ACCEPTANCE_AUDIT.md` F-05 entry distinguishes: previous MySQL 8.0.40 local verification; prior GitHub Actions run 52716560888 (MariaDB/SQLite passed, MySQL failed on missing seed); the owner-approved fix; and states F-05 stays BLOCKED until the GitHub Actions MySQL 8.0.46 job passes with this change.
- `docs/PHASE_0_5_MYSQL_CI_FAILURE_INVESTIGATION.md`, `docs/PHASE_0_5_POST_PUSH_CI_VERIFICATION_REPORT.md` and `docs/PHASE_0_5_WORKFLOW_DISPATCH_VERIFICATION_REPORT.md` consistently describe the pending MySQL 8.0.46 verification and do not claim CI success.
- Result: PASS — documentation clearly distinguishes local 8.0.40 verification, static/YAML validation, and the still-pending actual GitHub Actions MySQL 8.0.46 verification.

## 7. Validation commands and results

- `python3 -c "import yaml; yaml.safe_load(...)"` → YAML OK; jobs: ['sqlite', 'mysql', 'mariadb'] (pyyaml installed with `--break-system-packages` for this check only; no project change).
- `git diff --check` → exit 0, no output.
- `git diff --cached --name-status` → empty (no accidental staging).
- `git status --short` → 2 modified tracked + 4 untracked docs; no `.env` entry.
- `command -v mysql mariadb mysqld mariadbd docker podman` → none available; MySQL runtime CI could not be executed in this environment.

## 8. F-05 status

F-05 remains **BLOCKED**. No actual GitHub Actions MySQL 8.0.46 run with this change has passed. Local verification (MySQL 8.0.40) and static/YAML checks support the fix but are not CI evidence. F-05 must be updated to PASS only after the MySQL job passes (36 triggers, 26/26 direct SQL checks, 28 tests, concurrency tests).

## 9. Blocking findings

None for commit approval. The only open gate (F-05) is a CI execution gate, not a code defect, and is expected to be resolved by the post-commit `workflow_dispatch` run.

## 10. Final recommendation

READY FOR OWNER COMMIT APPROVAL.

Commit and push only after owner approval, then run `workflow_dispatch` on `main` and record results. Do not mark F-05 PASS until the GitHub Actions MySQL 8.0.46 job passes. No commit, push, deploy or production action was performed by this review.