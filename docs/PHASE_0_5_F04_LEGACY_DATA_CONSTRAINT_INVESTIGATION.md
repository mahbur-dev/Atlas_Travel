# Phase 0.5 — F-04 Legacy Data Constraint Investigation Report

Date: 2026-12-30
Branch: freebuff/phase-0-5
HEAD: eca93141aeb9b7862a3cb8c3565e2d02159c2b97
Change control: READ-ONLY investigation. No source, model, migration, test, database write or production access was performed. This report is the only file created.

## 1. Exact branch and HEAD

- Branch: freebuff/phase-0-5
- HEAD: eca93141aeb9b7862a3cb8c3565e2d02159c2b97
- Expected HEAD for this investigation: eca93141aeb9b7862a3cb8c3565e2d02159c2b97
- HEAD matches expected: yes
- Working tree before this report: clean (no staged or unstaged changes other than none)
- GitHub Actions evidence already recorded: run 52754623232 on commit db986b2fb369d83465aaa25ac3ad436638d7ae69, all three jobs passed. F-05 is PASS for database runtime verification only. F-04 and F-06 remain unresolved.

## 2. Scope and method

This report investigates finding F-04: the legacy-compatibility gaps between the current `ck_booking_product_reference` constraint and the stricter product-reference rules in Master Booking Architecture Contract Revision 4 §B.2.

Method:
- Read-only inspection of source code, migrations, tests and documentation.
- No database was created, modified, migrated or queried for business data.
- No `.env` file was read, modified or created.
- No production system was accessed.
- All legacy-data counts referenced here come from the prior read-only audit on a disposable, empty SQLite database (see docs/PHASE_0_5_F04_LEGACY_DATA_AUDIT_REPORT.md). They are not production evidence.

## 3. The four outstanding constraint gaps

Revision 4 §B.2 requires, for every product type, that exactly the listed product foreign key is set and "all other product FKs null". The current `ck_booking_product_reference` (apps/bookings/models.py:133-163; migration apps/bookings/migrations/0005_product_refs_quantity_and_constraints.py:79) is deliberately legacy-compatible: it leaves four combinations permitted that strict Revision 4 §B.2 would reject. These four are the gaps.

### Gap 1 — HOTEL row does not require `hotel` to be non-null

- Exact model/table and field: `apps/bookings/models.py` `Booking` model, table `bookings_booking`, field `hotel` (ForeignKey to `hotels.Hotel`, nullable, blank=True).
- Current database constraint: the HOTEL branch of `ck_booking_product_reference` requires only that `package_version`, `activity`, `experience_session`, `transport_service` and `guide` are null. It does not require `hotel` to be non-null. A HOTEL row may therefore have `hotel_id IS NULL`.
- Required Rev4 constraint: Revision 4 §B.2 valid combinations table requires `HOTEL` to have `hotel` set and all other product FKs null.
- Existing application-level validation: `Booking.clean()` (apps/bookings/models.py) checks that a HOTEL booking has `check_in` and `check_out`, and rejects `package_version` set, but it does not require `hotel` to be non-null and does not reject `quote` or `is_custom=True` for HOTEL.
- Existing database-level protection: none for this gap. The constraint permits the null `hotel`.
- Relevant migration and test coverage: migration `apps/bookings/migrations/0005_product_refs_quantity_and_constraints.py` (AddConstraint `ck_booking_product_reference`). Tests: `tests/test_phase05_models.py::test_db_booking_reference_constraint_blocks_wrong_fk` (blocks wrong FK combinations), `test_existing_legacy_booking_still_valid_with_quantity_one`, `test_booking_clean_enforces_legacy_quantity`.
- Exact risk if tightened: any existing HOTEL booking row with `hotel_id IS NULL` would fail a tightened constraint. On SQLite the table rebuild fails; on MySQL 8 the `AddConstraint` DDL fails and can leave a partial schema because DDL is non-transactional. Such rows would also break application code that assumes a hotel on a hotel booking (for example `create_hotel_booking` always sets hotel, but historical data may not).

### Gap 2 — HOTEL row may have `quote` set

- Exact model/table and field: `apps/bookings/models.py` `Booking`, table `bookings_booking`, field `quote` (OneToOneField to `quotes.Quote`, nullable, blank=True).
- Current database constraint: the HOTEL branch does not reference `quote`. A HOTEL row may have `quote_id` non-null.
- Required Rev4 constraint: Revision 4 §B.2 requires HOTEL to have all other product FKs null, including `quote`.
- Existing application-level validation: `Booking.clean()` does not reject `quote` set for a HOTEL booking.
- Existing database-level protection: none for this gap.
- Relevant migration and test coverage: same migration and tests as Gap 1.
- Exact risk if tightened: any existing HOTEL booking row with `quote_id` non-null fails the tightened constraint. This combination could arise from legacy data or from a custom quote that was later booked as a hotel stay. Tightening would reject those rows during migration.

### Gap 3 — HOTEL row may have `is_custom=True`

- Exact model/table and field: `apps/bookings/models.py` `Booking`, table `bookings_booking`, field `is_custom` (BooleanField, default False).
- Current database constraint: the HOTEL branch does not reference `is_custom`. A HOTEL row may have `is_custom = True`.
- Required Rev4 constraint: Revision 4 §B.2 implies HOTEL is not a custom package; `is_custom` should be False for HOTEL.
- Existing application-level validation: `Booking.clean()` does not reject `is_custom=True` for a HOTEL booking.
- Existing database-level protection: none for this gap.
- Relevant migration and test coverage: same migration and tests as Gap 1.
- Exact risk if tightened: any existing HOTEL booking row with `is_custom = True` fails the tightened constraint. This may occur in legacy data where a hotel stay was recorded as a custom booking. Tightening would reject those rows during migration.

### Gap 4 — PACKAGE row may have `hotel` set

- Exact model/table and field: `apps/bookings/models.py` `Booking`, table `bookings_booking`, field `hotel` (ForeignKey to `hotels.Hotel`, nullable, blank=True).
- Current database constraint: neither PACKAGE branch (custom or non-custom) references `hotel`. A PACKAGE row may have `hotel_id` non-null.
- Required Rev4 constraint: Revision 4 §B.2 requires PACKAGE to have all other product FKs null, including `hotel`.
- Existing application-level validation: `Booking.clean()` rejects new product FKs for PACKAGE/HOTEL, but it does not reject `hotel` set for a PACKAGE booking.
- Existing database-level protection: none for this gap.
- Relevant migration and test coverage: same migration and tests as Gap 1.
- Exact risk if tightened: any existing PACKAGE booking row with `hotel_id` non-null fails the tightened constraint. This combination could arise from legacy package bookings that also carried a hotel reference. Tightening would reject those rows during migration.

Note on date fields: Revision 4 §B.2 also ties dates to the product type (for example HOTEL requires `check_in`/`check_out`). The current constraint does not include date fields, and `Booking.clean()` already checks hotel stay dates and new-product dates. The database has a separate stay-date constraint `ck_booking_stay_dates`. Date presence is therefore application-validated plus partially database-validated, and is not one of the four outstanding gaps. The four gaps above are the only ones that are deliberately left legacy-compatible by the current constraint.

## 4. Legacy-data evidence and limitations

### 4.1 What was actually inspected

The prior read-only audit (docs/PHASE_0_5_F04_LEGACY_DATA_AUDIT_REPORT.md) ran read-only Django ORM queries against a disposable, already-migrated SQLite database. That database contained schema only and 0 Booking rows. The read-only query path was validated, but no business or legacy data was available.

Recorded results (disposable database only, not production evidence):

| Check | Count |
|---|---|
| Total Booking rows | 0 |
| HOTEL with `hotel` null | 0 |
| HOTEL with `quote` not null | 0 |
| HOTEL with `is_custom=True` | 0 |
| PACKAGE with `hotel` not null | 0 |
| HOTEL strict violations | 0 |
| PACKAGE strict violations | 0 |
| Product-type distribution | empty |

These counts do not represent legacy data. They only confirm that the read-only query path works.

### 4.2 What can be inspected safely

- A read-only copy, read replica or staging clone of the target/production database, accessed with a read-only account.
- The eight read-only queries already prepared in docs/PHASE_0_5_IMPLEMENTATION_ACCEPTANCE_AUDIT.md §3.2 and docs/PHASE_0_5_REMAINING_FINDINGS_DECISION_REPORT.md §3.3 (four aggregate SQL queries plus ORM equivalents).
- Grouped counts by `product_type`, `package_version_id`, `hotel_id`, `quote_id`, `is_custom`.
- Compact null/flag summary grouped by product type and flags.
- Strict violation counts for each of the four gaps.
- Row detail for any violating rows (id, reference, product_type, package_version_id, hotel_id, quote_id, is_custom).

### 4.3 What cannot be determined from the repository

- Whether any production or legacy Booking row violates any of the four gaps.
- The total Booking row count and product-type distribution in production.
- Whether any historical HOTEL row has a null `hotel`, a set `quote`, or `is_custom=True`.
- Whether any historical PACKAGE row has `hotel` set.
- Production database engine, version, migration state and data volume (this is F-06, BLOCKED).

### 4.4 Limitations

- No production database was accessed at any point.
- No business or legacy dataset was available in the workspace.
- The disposable database contained 0 Booking rows, so it cannot represent legacy data.
- The read-only queries were validated only on an empty schema.
- No constraint, model, migration, test or setting was changed during this investigation.
- No data cleanup, archival or migration was performed.
- No production verification or production migration readiness is claimed.

## 5. Database compatibility

### 5.1 MySQL 8.0.16+

- Check constraints are enforced (supported since 8.0.16).
- `AddConstraint` DDL is non-transactional. A violation fails the migration and can leave a partial schema that needs manual DDL recovery.
- NULL is treated as distinct in unique indexes, so released rows do not collide.
- Trigger support exists (used by `packages.0004_database_immutability_triggers` and `inventory.0004_capacity_reservation_triggers`).
- Tightening any of the four gaps requires a successful `AddConstraint` (or table rebuild) on a database with no violating rows.

### 5.2 MariaDB 10.6+

- Check constraints are supported (since 10.2.1).
- The project's configured test collation `utf8mb4_0900_ai_ci` is not available on MariaDB; the project marks MariaDB as unverified for production.
- DDL behaviour and partial-failure recovery are comparable to MySQL but not exercised by this project.
- Any constraint change must be validated on a disposable MariaDB database before approval.

### 5.3 SQLite (local development)

- Check constraints are enforced.
- Constraint changes rebuild the table. A violating row fails the migration.
- DDL is rollback-capable (`can_rollback_ddl=True`).
- SQLite does not enforce `SELECT ... FOR UPDATE` (no-op); concurrency is serialised by the write lock.
- SQLite treats NULL as distinct in unique indexes.

### 5.4 Compatibility conclusion

All three supported backends can express the tightened constraint. The risk is not backend capability; the risk is existing data that violates the tightened condition. No backend-specific blocker exists for the constraint itself.

## 6. Migration and rollback risks

### 6.1 Additive vs destructive

- Tightening `ck_booking_product_reference` is not additive data: it changes which combinations are allowed. It is additive DDL (a new constraint version) but restrictive in effect.
- No data is deleted by the DDL itself. However, the migration fails if any row violates the new condition, so the effective change requires prior data cleanup or a waiver.
- The four gaps cannot be tightened independently in a safe way without also updating `Booking.clean()` and the services, because application code currently permits these combinations.

### 6.2 Data cleanup / backfill

- If the read-only audit finds violating rows, a decision is required: keep the legacy-compatible constraint, or approve data cleanup/backfill with owner approval and a verified backup.
- Data cleanup may require business judgement (for example deciding whether a HOTEL row with `quote` set should be reclassified as a custom package booking).
- No data cleanup or backfill is performed by this investigation.

### 6.3 Reverse migration risks

- Reverse migration restores the old `ck_booking_version_consistency` constraint and drops the new product FK columns and `quantity`.
- If any new-product Booking row or PriceSnapshot row with a new FK exists, reverse fails or loses product identity.
- Reverse is only safe before any new-product data exists. This is already documented in Preparation §5.2 and the implementation report.

### 6.4 Failure modes on existing production data

- SQLite: table rebuild fails on the first violating row; the transaction rolls back the migration (DDL is rollback-capable).
- MySQL 8: `AddConstraint` fails on the first violating row; because DDL is non-transactional, the table may be left without the reference constraint, requiring manual DDL recovery.
- MariaDB: comparable to MySQL; not exercised by this project.

### 6.5 Partial-schema risk

On MySQL 8, a failure between `RemoveConstraint` and `AddConstraint` leaves `bookings_booking` without the product-reference constraint entirely. This is the same partial-schema risk already documented for the existing Phase 0.5 migration. Any future change must be staged and tested on disposable databases first.

## 7. Missing tests

The following tests are needed before any tightening is approved. None exist today. They must be added only under a separate owner-approved task; this investigation does not add or run them.

For each gap, tests are needed at two levels: application (`Booking.clean()`) and database (constraint rejection).

### Gap 1 — HOTEL requires `hotel`

- Application test: a HOTEL booking with `hotel=None` raises `ValidationError` in `clean()`.
- Application test: a HOTEL booking with `hotel` set passes `clean()`.
- Database test: inserting a HOTEL row with `hotel_id IS NULL` raises `IntegrityError` (after tightening).
- Regression test: existing `test_existing_legacy_booking_still_valid_with_quantity_one` and `test_booking_clean_enforces_legacy_quantity` still pass for valid HOTEL rows.

### Gap 2 — HOTEL has `quote` null

- Application test: a HOTEL booking with `quote` set raises `ValidationError` in `clean()`.
- Application test: a HOTEL booking with `quote=None` passes `clean()`.
- Database test: inserting a HOTEL row with `quote_id` non-null raises `IntegrityError` (after tightening).
- Regression test: `create_quote_booking` (PACKAGE, custom) is unaffected because it is not HOTEL.

### Gap 3 — HOTEL has `is_custom=False`

- Application test: a HOTEL booking with `is_custom=True` raises `ValidationError` in `clean()`.
- Application test: a HOTEL booking with `is_custom=False` passes `clean()`.
- Database test: inserting a HOTEL row with `is_custom=True` raises `IntegrityError` (after tightening).

### Gap 4 — PACKAGE has `hotel` null

- Application test: a PACKAGE booking with `hotel` set raises `ValidationError` in `clean()`.
- Application test: a PACKAGE booking with `hotel=None` passes `clean()`.
- Database test: inserting a PACKAGE row with `hotel_id` non-null raises `IntegrityError` (after tightening).
- Regression test: `create_hotel_booking` (HOTEL) is unaffected because it is not PACKAGE.

### Cross-cutting tests

- Migration test: forward migration on a disposable SQLite database with a violating row fails with a clear error (to document the failure mode).
- Migration test: forward migration on a disposable SQLite database with no violating rows succeeds.
- Migration test: reverse migration before any new-product data exists succeeds.
- Regression: all existing Phase 0.5 tests (28 tests across `test_phase05_models.py`, `test_phase05_inventory.py`, `test_phase05_migrations.py`) still pass.

## 8. Owner decisions required

For each gap, the classification follows the user's requested categories.

### Gap 1 — HOTEL requires `hotel`

- Classification: Requires production legacy-data evidence, then explicit owner decision.
- Reason: whether any existing HOTEL row has a null `hotel` is unknown. The disposable database had 0 rows. Tightening is unsafe until the read-only audit runs on a real copy.

### Gap 2 — HOTEL has `quote` null

- Classification: Requires production legacy-data evidence, then explicit owner decision.
- Reason: same as Gap 1. A non-null `quote` on a HOTEL row may represent a legitimate historical combination (custom quote booked as a hotel stay) that needs business judgement.

### Gap 3 — HOTEL has `is_custom=False`

- Classification: Requires production legacy-data evidence, then explicit owner decision.
- Reason: same as Gap 1. `is_custom=True` on a HOTEL row may be intentional legacy data.

### Gap 4 — PACKAGE has `hotel` null

- Classification: Requires production legacy-data evidence, then explicit owner decision.
- Reason: same as Gap 1. A non-null `hotel` on a PACKAGE row may represent a package booking that also carried a hotel reference.

### Additional decision: application-level enforcement

- Classification: Requires a separate architecture decision.
- Reason: even if the database constraint is tightened, `Booking.clean()` must also be updated to reject the four combinations. This is a behaviour change that affects factory paths, tests and any direct ORM usage. The owner must decide whether to enforce at application level first, database level first, or both together, and in which phase.

### Additional decision: legacy data cleanup policy

- Classification: Requires explicit owner decision.
- Reason: if the audit finds violating rows, the owner must choose between (a) keeping the legacy-compatible constraint indefinitely, (b) approving data cleanup/backfill with a verified backup, or (c) recording an explicit waiver. This is a business decision, not a technical one.

## 9. Recommended remediation sequence

No implementation is approved by this report. The following sequence is recommended for a future, separately approved task.

1. Obtain read-only access to a safe copy of the target/production database (this is F-06 scope and remains BLOCKED until separately approved).
2. Run the four read-only audit queries (docs/PHASE_0_5_REMAINING_FINDINGS_DECISION_REPORT.md §3.3) against that copy.
3. Review aggregate counts and any violating rows with the owner.
4. Record the owner decision: keep legacy-compatible, approve cleanup, or waive.
5. If tightening is approved: update `Booking.clean()` first to reject the four combinations, with the application tests from section 7.
6. Then update `ck_booking_product_reference` in both `apps/bookings/models.py` and a new migration (do not modify the existing `0005` migration), with the database tests from section 7.
7. Run the full Phase 0.5 test suite on disposable SQLite and MySQL 8.0.16+ databases.
8. Run a reverse-migration test on a disposable database before any new-product data exists.
9. Record the result in the acceptance audit and update F-04 status only after evidence exists.

## 10. Clear PASS/BLOCKED status for each gap

| Gap | Description | Status |
|---|---|---|
| Gap 1 | HOTEL requires `hotel` non-null | BLOCKED — requires production legacy-data evidence |
| Gap 2 | HOTEL has `quote` null | BLOCKED — requires production legacy-data evidence |
| Gap 3 | HOTEL has `is_custom=False` | BLOCKED — requires production legacy-data evidence |
| Gap 4 | PACKAGE has `hotel` null | BLOCKED — requires production legacy-data evidence |
| Application-level enforcement | `Booking.clean()` rejects the four combinations | BLOCKED — requires a separate architecture decision |
| Legacy data cleanup policy | Keep / clean / waive | BLOCKED — requires explicit owner decision |

No gap is PASS. The current constraint remains unchanged and matches Preparation §5.2. It is deliberately legacy-compatible and preserves existing rows.

## 11. Final recommendation

BLOCKED — MORE EVIDENCE REQUIRED.

F-04 cannot be resolved without a read-only audit on a real target or production copy. The four gaps are well understood and documented, the audit SQL is prepared, the compatibility implications for MySQL 8.0.16+, MariaDB 10.6+ and SQLite are documented, and the missing tests are identified. No code, model, migration, test or database change was made during this investigation.

Await separate owner approval before any remediation. Do not tighten the constraint, change `Booking.clean()`, run migrations or access production from this task.