# Atlas Travel — Phase 0.5 F-01 and F-03 Remediation Report

**Date:** 2026-12-29
**Approval:** Owner explicitly approved F-01 and F-03 only.
**Branch:** `freebuff/phase-0-5`
**HEAD:** `ac3e04331ff4fa3df83c1e02b94bdd34751ada30` (unchanged before and after)
**Overall audit verdict:** `ACCEPTED WITH BLOCKERS` (unchanged; other blockers remain)

---

## 1. Scope and outcome

| Finding | Before | After | Remaining limitation |
|---|---|---|---|
| F-01 — Legacy `Booking.clean()` quantity validation | BLOCKED | **PASS on SQLite** | None within F-01 scope |
| F-03 — `CapacityReservation` RELEASED row protection | BLOCKED | **PASS for application and SQLite regression** | MySQL/MariaDB trigger runtime remains unverified under F-05 |

F-02, F-04, F-05, F-06, F-07 and F-08 were not changed. A-2 (`GuideAvailability`) was not changed. No frozen architecture document was changed.

No `pytest` test was skipped because of a failure. All skipped tests are MySQL-only and are listed in §4.

---

## 2. Files changed

### 2.1 Remediation code and tests

| File | Change |
|---|---|
| `apps/bookings/models.py` | F-01: reject `quantity != 1` for legacy PACKAGE and HOTEL inside `Booking.clean()` (`:271-279`). |
| `apps/inventory/models.py` | F-03: reject `bulk_create(update_conflicts=True)` (`:176-184`); lock and validate persisted rows (`:285-315`, `:373-386`). |
| `apps/inventory/migrations/0004_capacity_reservation_triggers.py` | F-03: add matching MySQL BEFORE UPDATE guards for released-row immutability, ownership immutability and illegal status transitions (`:33-74`). No new migration file was added. |
| `tests/test_phase05_models.py` | Add F-01 legacy quantity tests (`:299-336`) and F-03 revival, reassignment, bulk-guard and lifecycle tests (`:430-502`). |

### 2.2 Documentation changed or added

| File | Change |
|---|---|
| `docs/PHASE_0_5_IMPLEMENTATION_ACCEPTANCE_AUDIT.md` | Update F-01 and F-03 status and evidence. Overall verdict remains `ACCEPTED WITH BLOCKERS`. |
| `docs/PHASE_0_5_F01_F03_REMEDIATION_REPORT.md` | This report. |

### 2.3 Migration audit note

No model field or constraint schema changed. `makemigrations --check --dry-run` reports `No changes detected`. Migration `inventory.0004_capacity_reservation_triggers` already exists as an untracked Phase 0.5 migration; its trigger SQL was updated in place. No new migration file was added. Only disposable SQLite test databases were migrated by the test suite. No production migration ran.

---

## 3. Implementation details

### 3.1 F-01 — Legacy booking quantity validation

- `Booking.clean()` now checks legacy PACKAGE and HOTEL rows after the existing new-product FK check:
  - `apps/bookings/models.py:271-279`
  - Raises `ValidationError` with message "A package or hotel booking quantity is fixed at one." when `quantity != 1`.
- Existing valid combinations remain accepted:
  - HOTEL with quantity 1.
  - PACKAGE with `package_version` and quantity 1.
  - Custom PACKAGE with `quote`, `is_custom=True` and quantity 1.
- Existing DB constraint `ck_booking_quantity_one_for_legacy` is unchanged at `apps/bookings/models.py:169-172` and migration `apps/bookings/migrations/0005_product_refs_quantity_and_constraints.py:85-88`.
- New test `test_booking_clean_enforces_legacy_quantity` at `tests/test_phase05_models.py:299-336` checks all three valid combinations and rejects quantity 2 for each through `clean()`.

### 3.2 F-03 — CapacityReservation released-row protection

Application-level guards:

- `CapacityReservationQuerySet.bulk_create()` now rejects `update_conflicts=True` before calling Django's upsert path (`apps/inventory/models.py:176-184`).
- Existing `update()`, `bulk_update()` and `delete()` guards remain unchanged (`apps/inventory/models.py:186-197`).
- `CapacityReservation.save()` now does this for an existing row:
  1. Opens `transaction.atomic()`.
  2. Loads the persisted row with `select_for_update()` (`apps/inventory/models.py:373-380`).
  3. Rejects any save of a row whose persisted status is `RELEASED` (`:302-305`).
  4. Rejects changes to ownership, quantity and time/target fields (`_IMMUTABLE_FIELDS`, `:285-289`, `:306-310`).
  5. Allows only `ACTIVE → ACTIVE/CONSUMED/RELEASED` and `CONSUMED → CONSUMED/RELEASED` transitions (`:290-297`, `:311-315`).
  6. Runs normal invariants and saves only after the checks pass (`:381-383`).
- New rows still use the normal create path and the existing invariant checks (`:385-386`).
- Legitimate service lifecycle remains:
  - `ACTIVE → CONSUMED` through `consume_hold`.
  - `ACTIVE → RELEASED` through release, expire or cancel.
  - `CONSUMED → RELEASED` through cancellation/release booking capacity.
  - Existing inventory lifecycle tests passed.

MySQL trigger update:

- Insert trigger remains the original hold/booking consistency check.
- Update trigger now includes, after the original check:
  - Released row immutability: `OLD.status = 'RELEASED'` signals an error (`apps/inventory/migrations/0004_capacity_reservation_triggers.py:33-38`).
  - Ownership, quantity, target and time immutability using null-safe `<=>` comparison (`:40-54`).
  - Rejection of `CONSUMED` rows moving to anything except `CONSUMED` or `RELEASED` (`:56-61`).
- Trigger installation remains MySQL-only and non-transactional (`atomic = False` at `:92-99`). SQLite relies on the Python guards, as before.

Tests added at `tests/test_phase05_models.py:430-502`:

- Released row cannot change to `ACTIVE` or `CONSUMED`.
- Released row cannot be reassigned to another hold, booking, target or quantity.
- Active row cannot change quantity through `save()`.
- `QuerySet.update`, `bulk_update` and `bulk_create(update_conflicts=True)` raise `ValidationError`.
- Valid `ACTIVE → CONSUMED → RELEASED` lifecycle still saves and reaches `RELEASED` with a null active marker.

---

## 4. Test commands and actual results

All commands used disposable SQLite paths under `/tmp` and test environment variables `DJANGO_ENV=test`, `ATLAS_SKIP_DOTENV=1`. No `.env` file was read or changed.

| Command | Actual result |
|---|---|
| `python manage.py check` | PASS — `System check identified no issues (0 silenced).` |
| `python manage.py makemigrations --check --dry-run` | PASS — `No changes detected` |
| `git diff --check` | PASS — exit 0, no output |
| Focused F-01/F-03 tests: `pytest tests/test_phase05_models.py::test_booking_clean_enforces_legacy_quantity tests/test_phase05_models.py::test_capacity_reservation_released_row_cannot_be_revived_or_reassigned -q` | **2 passed in 14.80s** |
| `pytest tests/test_phase05_models.py -q` | **19 passed in 15.97s** |
| `pytest tests/test_phase05_inventory.py tests/test_phase05_migrations.py tests/test_bookings.py tests/test_inventory.py tests/test_booking_transitions.py tests/test_pricing.py tests/test_pricing_precedence.py tests/test_booking_vouchers.py tests/test_db_immutability.py -q` | **96 passed, 33 skipped in 71.72s** |
| `pytest tests/test_api_bookings.py tests/test_api_contract.py tests/test_finance.py tests/test_agency_credit_ledger.py tests/test_api_quotes.py tests/test_payments.py -q` | **77 passed, 4 skipped in 46.48s** |

The regression group includes `tests/test_phase05_migrations.py`, including the disposable SQLite forward/reverse migration round-trip, and the existing hotel/package booking, inventory and transition tests. Existing PACKAGE/HOTEL behavior remained compatible in these SQLite runs.

### 4.1 Skipped tests and reasons

33 skipped in the booking/inventory/migration group:

- 2 tests in `tests/test_inventory.py` marked `mysql_only` at lines 172 and 249.
- 1 test in `tests/test_booking_vouchers.py` marked `mysql_only` at line 130.
- 30 tests in `tests/test_db_immutability.py` marked `requires_mysql` from line 54 onward (trigger tests).

Reason for the 3 `mysql_only` tests: `tests/conftest.py:288-298` skips tests that need real row locking on SQLite; SQLite locks the whole database, not a row. Reason for the 30 `requires_mysql` tests: `tests/test_db_immutability.py:54-57` states "MySQL triggers are the subject under test"; SQLite does not install those triggers.

4 skipped in the API/finance/quotes/payments group:

- 4 tests in `tests/test_agency_credit_ledger.py` marked `mysql_only` at lines 218, 778, 831 and 924, for the same SQLite row-lock reason (`tests/conftest.py:288-298`).

No test failed.

---

## 5. MySQL and MariaDB verification

| Database | Version | Result |
|---|---|---|
| SQLite (test only) | SQLite 3.45.1 / Django test environment | Focused and regression suites passed as listed in §4 |
| MySQL 8.0+ | Not available in this environment | **NOT VERIFIED** |
| MariaDB 10.11+ | Not available in this environment | **UNVERIFIED** |

No `mysql`, `mariadb`, `mysqld`, `mariadbd`, `docker` or `podman` executable was found. Therefore the updated `inventory.0004_capacity_reservation_triggers` SQL was **not executed against a real MySQL or MariaDB server**. No MySQL or MariaDB PASS is claimed.

Remaining database verification required under F-05:

1. Apply all six Phase 0.5 migrations on MySQL 8.0+ and MariaDB 10.11+.
2. Verify the update trigger rejects raw `UPDATE` on a `RELEASED` row and rejects ownership/quantity/target changes.
3. Verify the trigger allows `ACTIVE → CONSUMED → RELEASED` and accepts normal service updates.
4. Run the existing MySQL-only row-lock, concurrency and trigger tests.
5. Record exact server versions and outputs.

---

## 6. Git and change-control status

- **HEAD before:** `ac3e04331ff4fa3df83c1e02b94bdd34751ada30`
- **HEAD after:** `ac3e04331ff4fa3df83c1e02b94bdd34751ada30`
- **Branch:** `freebuff/phase-0-5`
- **Commit created:** No
- **Staged files:** No
- **Push/deploy:** No
- **Production access or migration:** No
- **Settings or dependency changes:** No
- **`.env` read, created, modified or staged:** No
- **Frozen document hashes:** Revision 4 `57e5fa7dab5d4331a1f243f18a598584166234f7`; Addendum `d786e4b734ed77b8ba91ea0ec7c6f1c261cd2016` (unchanged)

Pre-existing uncommitted Phase 0.5 work and existing untracked docs were preserved. The remediation changed the four code/test files listed in §2.1 and updated the audit report, then added this report. Existing unrelated HRM or other working-tree changes were not touched.

---

## 7. Remaining blockers and owner decisions

| Finding | Status after this remediation | Remaining action |
|---|---|---|
| F-01 | PASS | None |
| F-02 | WARNING | Owner acceptance or dependency/order correction; rerun on MySQL/MariaDB |
| F-03 | PASS on application/SQLite; database trigger runtime unverified | Complete F-05 MySQL/MariaDB trigger tests |
| F-04 | WARNING | Owner decision and target-data audit before tightening legacy reference constraint |
| F-05 | BLOCKED | Provision MySQL 8.0+ and MariaDB 10.11+ and run missing tests |
| F-06 | BLOCKED | Verify production engine/version, target legacy audit, backup and approval before any production migration |
| F-07 | WARNING (Phase 2/3 gate) | Implement A-2 before Phase 2/3 guide booking or guided session scheduling |
| F-08 | PASS | Keep A-1 verification for Phase 2/3 reserve/factory paths |

**Final remediation status:** F-01 and F-03 application remediation complete and locally verified on SQLite. Overall audit verdict remains `ACCEPTED WITH BLOCKERS` because F-05, F-06 and the other open items above remain. Work is uncommitted. Stop here and wait for the next owner approval.
