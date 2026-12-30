# Phase 0.5 — MySQL CI Failure Investigation

Date: 2026-12-30
Branch: freebuff/phase-0-5 (local); main HEAD: fa758d2c8f1652263124a4330926c96c2b9406d5
Repository: mahbur-dev/Atlas_Travel
Workflow: .github/workflows/phase05-dual-db.yml
Failed run: 52716560888 (https://github.com/mahbur-dev/Atlas_Travel/actions/runs/52716560888)
Scope: read-only investigation. No source code, workflow, migration, test, `.env` or production change was made. No `seed_demo` was run. All existing working-tree changes preserved.

## 1. Summary

The MySQL 8.0.46 CI job fails because `scripts/trigger_verify.py` is run against a migrated but empty database. `build_fixture()` requires an existing published `Package` with a published version, and exits with `SystemExit("No published package in this database; run seed_demo first.")` when none exists. MySQL migrations and trigger migrations succeed; the failure is a data prerequisite, not a migration or engine defect.

Classification: missing CI prerequisite (primary). Not a defect in `trigger_verify.py` (it behaves as documented) and not database-specific behaviour (the same empty database would fail on any engine). The workflow omits the seeding step that the script's own documentation requires.

Final verdict for this investigation: READY FOR OWNER IMPLEMENTATION APPROVAL.

## 2. Exact failing execution path

1. Workflow `phase05-dual-db.yml`, job `mysql`, service container `mysql:8.0`.
2. Environment sets `DJANGO_DB_ENGINE=mysql`, `MYSQL_DATABASE=atlas_test`, `MYSQL_USER=atlas`, etc., `ATLAS_SKIP_DOTENV=1`.
3. Step 6 runs as root:
   - `SET GLOBAL log_bin_trust_function_creators = 1` (succeeds).
   - `python manage.py check` (succeeds: 0 issues).
   - `python manage.py makemigrations --check --dry-run` (succeeds: no changes).
   - `python manage.py migrate --noinput` (succeeds: all migrations applied, including `packages.0004_database_immutability_triggers` and `inventory.0004_capacity_reservation_triggers`).
   - `python manage.py migrate --check` (succeeds).
   - `MYSQL_DATABASE=atlas_test python scripts/trigger_verify.py` (FAILS).
4. `scripts/trigger_verify.py:main()`:
   - `raw_connection()` opens the pymysql connection (succeeds).
   - `trigger_inventory(conn)` returns the installed triggers (36 expected; migration succeeded).
   - `build_fixture()` runs `Package.objects.filter(status=PackageStatus.PUBLISHED, current_version__isnull=False).order_by("id").first()`.
   - On the empty migrated database this returns `None`.
   - `build_fixture()` raises `SystemExit("No published package in this database; run seed_demo first.")`.
5. The script exits with code 1 before any direct SQL check, before `draft_workflow_checks` and `archived_database_checks`, and before pytest runs. Consequently the MySQL job never reports trigger count, direct SQL results, or the 28 Phase 0.5 tests.

## 3. Why `trigger_verify.py` requires a published package

`build_fixture()` (scripts/trigger_verify.py) needs a published package because the script's purpose is to prove the database refuses raw SQL writes against a real published (and archived) package, and that the legitimate draft -> publish -> archive workflow still works.

Concretely:
- The top-level checks in `main()` use the fixture's `package_id` and `version_id` to run raw SQL UPDATE/DELETE/INSERT against a published package, version, days, pricing and destination set, plus an allowed merchandising UPDATE and an allowed departures UPDATE.
- `draft_workflow_checks(fixture)` uses `fixture["package_id"]` to confirm the ORM refuses a content edit on a package that has a published version.
- `draft_workflow_checks` also asserts that at least one `PackageVersion` with `status=PUBLISHED` and `published_at` set exists (evidence that the real publish path completed on this schema).
- `archived_database_checks()` creates its own archived probe rows in a rolled-back transaction and does not depend on the fixture, but it needs a staff user (`User.objects.filter(is_staff=True).order_by("id").first()`), which comes from seeded data.

The fixture is obtained from "the seeded catalogue", as the comment in `build_fixture()` states. The script's module docstring states it must be run against a "migrated + seeded database", with example `MYSQL_DATABASE=atlas_fresh2 .venv/bin/python scripts/trigger_verify.py`. Therefore requiring a seeded published package is intended behaviour, not a defect.

## 4. Why MariaDB passed while MySQL failed

The MariaDB CI job does not invoke `scripts/trigger_verify.py` at all. Its steps are: `manage.py check`, `makemigrations --check --dry-run`, `migrate --noinput`, `migrate --check`, and pytest (28 tests). There is no trigger verification step in the MariaDB job. Therefore MariaDB never exercises the trigger verification path in CI, and it cannot fail on the missing-seed prerequisite.

By contrast, the MySQL job includes `MYSQL_DATABASE=atlas_test python scripts/trigger_verify.py` between migration and pytest. That step is the only place the missing-seed prerequisite is exercised, and it is the failing step.

Locally (per docs/PHASE_0_5_DUAL_DATABASE_VERIFICATION_REPORT.md), MariaDB 10.11.8 runs `trigger_verify.py` successfully with 36/36 triggers and 26/26 direct SQL checks when the database is seeded via `seed_demo`. So MariaDB is capable of the same verification; the CI difference is the workflow configuration, not engine capability.

Conclusion: the MySQL failure is a workflow/data-seeding issue, not a migration, trigger, or database-engine issue. The earlier MySQL binary-logging remediation worked: trigger migration succeeded on MySQL 8.0.46.

## 5. Comparison of candidate solutions

### Approach A — Minimal disposable test fixture inside trigger verification

Create a published package (with days, cost sheet, pricing) from within `trigger_verify.py` when none exists, run the checks, and leave or roll back the rows.

- Pros: self-contained; no dependency on `seed_demo`; no demo data in the CI database.
- Cons: must reproduce the full publish readiness path (itinerary days matching duration, approved cost sheet, pricing, seat capacity, hotel component or cost sheet) so `version.publish()` succeeds. Published packages cannot be deleted while triggers are installed, so the fixture would persist unless the transaction is restructured; restructuring would couple the raw SQL checks to a single transaction and change the script's contract. Invasive and risks introducing a new defect.

### Approach B — Reuse existing test factories

Extract `_build_package` from `tests/conftest.py` and call it from `trigger_verify.py`.

- Pros: reuses a tested factory that already creates a complete published package.
- Cons: couples a production verification script to test infrastructure; still requires creating destination, hotel, room type and price book first; the factory lives in test code and is not intended for script use. Invasive and blurs the test/production boundary.

### Approach C — Run `seed_demo` on the disposable CI database before trigger verification

Add `python manage.py seed_demo` to the MySQL job (same environment block) before `trigger_verify.py`.

- Pros: uses the existing, tested seeding command that `trigger_verify.py` was designed to run against; creates the staff user and published package that the script needs; `seed_demo` is idempotent and publishes through `PackageVersion.publish()` (the real domain path, which is exactly what the script's "publish workflow produced published versions" check verifies); minimal change (workflow only); no source code, model, migration, trigger or test change; matches the documented usage in the module docstring and in docs/OPERATIONS.md.
- Cons: creates demo data, including demo accounts with the known password `AtlasDemo!2026`, in the CI database. Acceptable only on a disposable database; never acceptable on production.

### Recommended approach

Approach C. It is the least invasive (workflow-only) and the safest relative to the existing design: `trigger_verify.py` already assumes a seeded database, and `seed_demo` is the documented way to produce one. Approaches A and B would require changing the verification script and risk new defects, for no benefit on a disposable CI database.

## 6. Safety implications of the recommended approach

- `seed_demo` runs only against the MySQL service container created by the workflow (`atlas_test` on 127.0.0.1:3306). That database is disposable and destroyed when the job ends. It never touches production.
- `seed_demo` must not be run against a production database. The recommended change is confined to the CI workflow and adds no application code path that could be invoked in production.
- Demo accounts created by `seed_demo` (`admin@atlas.local`, `ops@atlas.local`, `customer@atlas.local`, `agency@atlas.local`, password `AtlasDemo!2026`) are demo-only credentials documented in docs/OPERATIONS.md. They are acceptable in CI/development and must not be present in production.
- No trigger, migration, model, service, test or assertion is weakened. `trigger_verify.py` still requires 36 triggers and all direct SQL checks; pytest still runs afterwards.
- F-05 is not changed by this investigation. It remains BLOCKED until a re-run passes.

## 7. Why this is not a trigger_verify defect or DB-specific behaviour

- `trigger_verify.py` documents its prerequisite (seeded database) and the failing message is the intended guard, not an unhandled error. The script is not broken.
- MySQL migration, including both trigger migrations, succeeded on MySQL 8.0.46. The database engine created all 36 triggers. There is no MySQL-specific failure in migration or trigger creation.
- The failure occurs at the data-dependency guard, which is engine-independent: any empty migrated database (SQLite, MySQL, MariaDB) would produce the same `SystemExit`.
- Therefore the cause is a missing CI prerequisite, combined with the workflow invoking trigger verification without first seeding. It is not a combination involving database-specific behaviour.

## 8. Proposed verification steps (owner implementation)

1. Owner approves the workflow change.
2. In `.github/workflows/phase05-dual-db.yml`, MySQL job, add `python manage.py seed_demo` to the run block before `MYSQL_DATABASE=atlas_test python scripts/trigger_verify.py`, within the existing env block (so `DJANGO_DB_ENGINE=mysql`, host, port, database, user, password, collation and `ATLAS_SKIP_DOTENV=1` apply).
3. Run `workflow_dispatch` on `main`.
4. Confirm in the MySQL job:
   - `manage.py check`: 0 issues.
   - `makemigrations --check --dry-run`: no changes.
   - `migrate --noinput` and `migrate --check`: success.
   - `seed_demo`: completes (idempotent).
   - `trigger_verify.py`: 36 triggers found (expected 36); all direct SQL checks pass; draft workflow checks pass; archived database checks pass; exit code 0.
   - pytest (`tests/test_phase05_models.py`, `test_phase05_inventory.py`, `test_phase05_migrations.py`): 28 passed, 0 failed, 0 skipped.
5. Record the results in the existing verification reports and update F-05 evidence. Only change F-05 from BLOCKED to PASS if every step above passes.
6. Optional, for parity: apply the same seed + `trigger_verify.py` step to the MariaDB job, which currently does not run trigger verification in CI. This is an enhancement, not required to fix the MySQL failure.

## 9. Expected affected files (owner implementation)

- `.github/workflows/phase05-dual-db.yml` (MySQL job run block only).
- No change to `scripts/trigger_verify.py`, models, migrations, triggers, tests, `.env`, or production configuration.

## 10. Final verdict

READY FOR OWNER IMPLEMENTATION APPROVAL.