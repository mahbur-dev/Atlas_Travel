# Phase 0.5 — Dual Database Final Remediation Review (READ-ONLY)

Date: 2026-12-30
Branch: `freebuff/phase-0-5`
HEAD: `9897b417aec09171d8eea6b76074d96ff314097c`
Repository: `mahbur-dev/Atlas_Travel`

Scope: read-only review of the six modified/untracked files listed below. No implementation, settings, migration, test or production change was made. No staging, commit, push or deployment was performed.

Reviewed files:

1. `apps/inventory/services.py`
2. `scripts/trigger_verify.py`
3. `.github/workflows/phase05-dual-db.yml`
4. `docs/PHASE_0_5_IMPLEMENTATION_ACCEPTANCE_AUDIT.md`
5. `docs/PHASE_0_5_DUAL_DATABASE_VERIFICATION_REPORT.md`
6. `docs/PHASE_0_5_DUAL_DATABASE_REMEDIATION_REPORT.md`

## 1. Git and security baseline

- Branch: `freebuff/phase-0-5`. HEAD: `9897b417aec09171d8eea6b76074d96ff314097c`. Matches the expected branch and HEAD.
- Working tree contains exactly the six expected files: 4 tracked modifications and 2 untracked documents. No other source, migration, test, settings or documentation change is present.
- No `.env` file exists in the repository root. No database file, backup, dump, generated media or secret value was found among the changed files.
- `git diff --check` exited 0 with no output for tracked changes.
- The workflow uses disposable CI-only credentials (`atlas_root`, `atlas_local_dev`) inside the GitHub Actions MySQL service definition. These are not production credentials and are not written to `.env`.

## 2. A. MariaDB deadlock remediation

### 2.1 Implementation

File: `apps/inventory/services.py`, function `reserve_rooms()`.

The change adds one statement inside the existing `@transaction.atomic` block, before any inventory-day row is created or locked:

```python
RoomType.objects.select_for_update().get(pk=room_type.pk)
```

This locks the parent `RoomType` row first. The subsequent steps remain unchanged:

1. `get_or_create_inventory_day()` for every stay night.
2. `RoomInventoryDay.objects.select_for_update()` for all nights in ascending `stay_date` order.
3. Availability validation and allotment lookup.
4. Allotment consumption and `RoomReservation` creation.

### 2.2 Lock-order review

- New order for `reserve_rooms()`: `RoomType` (parent) → `RoomInventoryDay` rows (ascending stay date) → `RoomAllotmentNight` (per night, when applicable). This is a strict superset of the previous order with a new outermost lock. No cycle is introduced because the parent lock is acquired before any child lock and is never re-acquired later.
- `release_hold` locks `InventoryHold` then reservation rows; it does not lock `RoomType` or `RoomInventoryDay`, so it cannot form a cycle with `reserve_rooms()`.
- `consume_hold` locks `InventoryHold` then reservation rows; same conclusion.
- `release_booking_capacity` locks `CapacityReservation` rows only.
- `expire_holds` locks stale `InventoryHold` rows with `skip_locked=True`.
- No new lock-order conflict was found. The approved A-1 order (`GuideAvailability` → capacity target → `InventoryHold`) is unaffected because no Phase 0.5 hook locks guide or target rows.

### 2.3 Transaction and overselling review

- `reserve_rooms()` remains decorated with `@transaction.atomic`. The new `RoomType` lock is inside that boundary, so it is released on commit or rollback.
- Availability is still calculated under `RoomInventoryDay` row locks, and `RoomReservation` rows are still created in the same transaction. Overselling protection is unchanged.
- No retry loop was added. No constraint was weakened. No test was changed to ignore deadlocks.

### 2.4 Concurrency evidence

Documented in `docs/PHASE_0_5_DUAL_DATABASE_REMEDIATION_REPORT.md` §2.3 and `docs/PHASE_0_5_DUAL_DATABASE_VERIFICATION_REPORT.md` §5:

- MySQL 8.0.40: 3/3 passes (`test_concurrent_reservations_cannot_oversell`), run times 47.08s, 41.91s, 65.01s.
- MariaDB 10.11.8: 3/3 passes, run times 29.63s, 37.34s, 23.66s.
- No deadlock 1213 occurred after the fix.
- 6/6 total repeated runs passed.

Result: A passes.

## 3. B. MySQL CI configuration

File: `.github/workflows/phase05-dual-db.yml`, `mysql` job.

- The job runs a Python snippet as `root` against the disposable MySQL 8.0 service before `manage.py check`, `makemigrations`, and `migrate`:
  ```sql
  SET GLOBAL log_bin_trust_function_creators = 1;
  ```
- This is applied before migration execution, so trigger creation under binary logging succeeds.
- The application user `atlas` is not granted SUPER or any additional privilege. Only the root session sets the global variable. The `atlas` credentials remain unchanged.
- The job is isolated from production: it uses the GitHub Actions MySQL service container, local environment variables, `ATLAS_SKIP_DOTENV=1`, and no production secret or production database reference.
- The MariaDB and SQLite jobs are unchanged.

Result: B passes.

## 4. C. Trigger verification

### 4.1 Trigger count

`scripts/trigger_verify.py` now declares `EXPECTED_TRIGGERS = 36`. The migration definitions install exactly 36 triggers:

- `apps/packages/migrations/0004_database_immutability_triggers.py` and its superseding `apps/packages/migrations/0005_archived_version_immutability.py` define 34 triggers for package version, version children, cost sheet, cost components, pricing, package identity and package destinations.
- `apps/inventory/migrations/0004_capacity_reservation_triggers.py` defines 2 triggers: `trg_inventory_capres_before_insert` and `trg_inventory_capres_before_update`.

Total: 34 + 2 = 36, matching `EXPECTED_TRIGGERS`.

### 4.2 Direct SQL checks

The script runs 26 direct SQL checks per successful run (the count is dynamic and depends on fixture data; the documented run reported 26/26 passed). Coverage includes:

- Published package: content UPDATE refused, DELETE refused, merchandising UPDATE allowed.
- Published version: composition UPDATE, status back to DRAFT, DELETE, INSERT day, UPDATE day, DELETE day, pricing UPDATE, destination set INSERT refused.
- Operational rows: departures UPDATE allowed.
- Archived version: composition UPDATE, status back to DRAFT, DELETE, INSERT day, UPDATE day, DELETE day, cost sheet UPDATE, cost component UPDATE, pricing UPDATE refused; merchandising UPDATE allowed.
- Draft workflow: draft creation, draft editing, publish gate refusal for incomplete draft, ORM refusal of content edit after publish.
- Archived probe failure path is recorded if archiving cannot be completed.

Result: 36 installed triggers correspond to migration definitions, and the 26 documented checks cover the intended immutability protections. C passes.

## 5. D. Documentation

### 5.1 Test counts and database versions

Cross-checked against `docs/PHASE_0_5_DUAL_DATABASE_VERIFICATION_REPORT.md` and `docs/PHASE_0_5_DUAL_DATABASE_REMEDIATION_REPORT.md`:

| Item | Reported value | Assessment |
|---|---|---|
| Local MySQL engine | 8.0.40 | Matches verification report |
| Local MariaDB engine | 10.11.8 | Matches verification report |
| CI MySQL engine | 8.0.46 | Matches workflow `mysql:8.0` and run 52703348959 |
| CI MariaDB engine | 10.6.28 | Matches workflow `mariadb:10.6` and run 52703348959 |
| Phase 0.5 tests | 28 passed per engine | Matches report |
| Inventory tests | 17 passed per engine | Matches report |
| Per-engine total | 45 passed, 0 failed, 0 skipped | Matches report |
| Trigger verification | 36/36 triggers, 26/26 checks per engine | Matches report |
| Concurrency | 3/3 passes per engine | Matches report |
| SQLite regression | 849 passed, 65 skipped, 0 failed | Matches remediation report |
| `manage.py check` | 0 issues | Matches report |
| `makemigrations --check --dry-run` | no changes | Matches report |

### 5.2 Local vs CI distinction

Both verification reports clearly separate local verification (MySQL 8.0.40 and MariaDB 10.11.8) from GitHub Actions verification (MySQL 8.0.46 and MariaDB 10.6.28). The failed CI run ID 52703348959 is recorded, and the local runs are stated to supersede the failed MySQL CI job. This distinction is preserved.

### 5.3 Blocker status

- F-05 remains BLOCKED in both `docs/PHASE_0_5_IMPLEMENTATION_ACCEPTANCE_AUDIT.md` and `docs/PHASE_0_5_DUAL_DATABASE_REMEDIATION_REPORT.md`, with the explicit condition that the corrected GitHub Actions job must pass before F-05 can close. The corrected workflow has not been re-run because no commit or push was performed. This is correctly stated.
- F-04 remains BLOCKED: no business dataset, owner decision open.
- F-06 remains BLOCKED: no production verification.
- F-07 remains a Phase 2/3 gate (WARNING), not a Phase 0.5 blocker.
- F-01, F-02 and F-03 status is unchanged by this remediation review.

### 5.4 Minor documentation note

`docs/PHASE_0_5_IMPLEMENTATION_ACCEPTANCE_AUDIT.md` §1.1 still records the original baseline HEAD `ac3e04331ff4fa3df83c1e02b94bdd34751ada30` from the pre-remediation audit. The current branch HEAD is `9897b417aec09171d8eea6b76074d96ff314097c`. The later verification and remediation reports record the current HEAD. This is a historical baseline note, not a functional defect, and does not affect the remediation verdict.

Result: D passes.

## 6. E. Security and Git

- No `.env` file is present. No secret, production credential, production data, backup or dump is included in the six files.
- The workflow change only sets a global variable on a disposable CI MySQL service. It does not grant application privileges or alter production configuration.
- `services.py` change is limited to a five-line parent-row lock plus comments.
- `trigger_verify.py` change is a single expected-count update from 34 to 36.
- Audit and report documents are documentation only.
- All six expected working-tree changes are preserved. No implementation file was modified during this review.
- `git diff --check` passed for tracked changes.

Result: E passes.

## 7. Final verdict

READY FOR OWNER COMMIT APPROVAL

The MariaDB deadlock remediation is minimal, correctly ordered and verified. The MySQL CI configuration is correctly placed before migration and does not grant unnecessary privileges. The trigger count matches the migration definitions. Documentation preserves the required blocker distinctions. No security or Git hygiene issue was found.

Remaining owner actions (not part of this review and not performed here):

1. Owner approval to commit and push the corrected workflow and remediation changes.
2. Re-run GitHub Actions MySQL 8.0.46 and MariaDB 10.6.28 jobs. Keep F-05 BLOCKED until the MySQL job passes.
3. F-04 legacy-data audit and owner decision remain open.
4. F-06 production verification remains open.
5. F-07 remains a Phase 2/3 gate.