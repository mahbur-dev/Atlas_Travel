# Phase 0.5 — F-04 Read-Only Legacy Booking Data Audit Report

Date: 2026-12-30
Branch: freebuff/phase-0-5
HEAD: ac3e04331ff4fa3df83c1e02b94bdd34751ada30

## 1. Baseline and Git status

- Branch: freebuff/phase-0-5
- HEAD: ac3e04331ff4fa3df83c1e02b94bdd34751ada30
- Git status at start: 32 entries (10 modified tracked files + 22 untracked files), no staged changes.
- No file was changed before this audit except the later report and audit updates listed in section 10.

## 2. Exact constraint and contract comparison

### 2.1 Current implemented constraint

`ck_booking_product_reference` in `apps/bookings/models.py:133-163` and `apps/bookings/migrations/0005_product_refs_quantity_and_constraints.py:79` allows:

- PACKAGE non-custom: `product_type=PACKAGE`, `is_custom=False`, `package_version` not null, `quote` null, `activity` null, `experience_session` null, `transport_service` null, `guide` null.
- PACKAGE custom: `product_type=PACKAGE`, `is_custom=True`, `package_version` null, `quote` not null, `activity` null, `experience_session` null, `transport_service` null, `guide` null.
- HOTEL: `product_type=HOTEL`, `package_version` null, `activity` null, `experience_session` null, `transport_service` null, `guide` null.
- ACTIVITY/EXCURSION: product type in those two values, `activity` not null, `package_version` null, `quote` null, `experience_session` null, `transport_service` null, `guide` null.
- EXPERIENCE: `product_type=EXPERIENCE`, `experience_session` not null, `package_version` null, `quote` null, `activity` null, `transport_service` null, `guide` null.
- TRANSFER: `product_type=TRANSFER`, `transport_service` not null, `package_version` null, `quote` null, `activity` null, `experience_session` null, `guide` null.
- GUIDE: `product_type=GUIDE`, `guide` not null, `package_version` null, `quote` null, `activity` null, `experience_session` null, `transport_service` null.

The constraint does not reference `hotel`, `is_custom` for HOTEL, or `quote` for HOTEL. It also does not reference date fields or `product_kind`.

This matches Preparation §5.2, which defines the legacy-compatible condition and records that `quote`, `is_custom` and `hotel` are not constrained for HOTEL in order to preserve old rows.

### 2.2 Frozen Revision 4 §B.2

Revision 4 §B.2 requires for HOTEL:
- `hotel` is set.
- `check_in` and `check_out` are present.
- All other product FKs are null.

Revision 4 §B.2 also requires strict exclusivity for every product type, and states that invalid combinations raise `ValidationError` in `Booking.clean()` and are blocked by `ck_booking_product_reference`.

### 2.3 Exact differences

| Revision 4 §B.2 rule | Current constraint | Gap |
|---|---|---|
| HOTEL requires `hotel` set | HOTEL only requires other product FKs null | HOTEL row can have `hotel` null |
| HOTEL requires `check_in`/`check_out` | Date fields not in the constraint | Date presence is application-only in `Booking.clean()` |
| HOTEL should not carry `quote` | `quote` is not constrained for HOTEL | HOTEL row can have `quote` set |
| HOTEL should not be custom | `is_custom` is not constrained for HOTEL | HOTEL row can have `is_custom=True` |
| PACKAGE should not carry `hotel` | `hotel` is not referenced by any branch | PACKAGE row can have `hotel` set |
| Strict product exclusivity | Enforced for the listed product FKs | `hotel` is outside the constraint entirely |

Therefore the current constraint is legacy-compatible but does not fully enforce strict Revision 4 §B.2 for HOTEL or for `hotel` on PACKAGE.

## 3. Database source and access status

- No production database was accessed.
- No database was created, modified, migrated, imported or deleted.
- No `.env` file was read, modified or created.
- The configured backend was SQLite through Django settings (`DJANGO_DB_ENGINE=sqlite`), as selected by `atlas/settings.py`.
- No business or legacy dataset was available in the workspace.
- A disposable, already-migrated SQLite database from the earlier Phase 0.5 migration round-trip test was used only to validate the read-only queries. That database contained schema only and 0 Booking rows.
- Because no business dataset was available, actual legacy-data verification is BLOCKED.

## 4. Read-only queries and ORM methods used

The following read-only Django ORM queries were run against the disposable database:

1. Total Booking rows:
   `Booking.objects.count()`

2. `product_type=HOTEL` with `hotel` null:
   `Booking.objects.filter(product_type='HOTEL', hotel__isnull=True).count()`

3. `product_type=HOTEL` with `quote` not null:
   `Booking.objects.filter(product_type='HOTEL', quote__isnull=False).count()`

4. `product_type=HOTEL` with `is_custom=True`:
   `Booking.objects.filter(product_type='HOTEL', is_custom=True).count()`

5. `product_type=PACKAGE` with `hotel` not null:
   `Booking.objects.filter(product_type='PACKAGE', hotel__isnull=False).count()`

6. Product-type distribution:
   `Booking.objects.values('product_type').annotate(n=Count('id')).order_by('product_type')`

7. HOTEL strict-violation count:
   `Booking.objects.filter(product_type='HOTEL').filter(Q(hotel__isnull=True) | Q(quote__isnull=False) | Q(is_custom=True)).count()`

8. PACKAGE strict-violation count:
   `Booking.objects.filter(product_type='PACKAGE', hotel__isnull=False).count()`

Equivalent read-only SQL for a SQL audit (not run against production) is documented in `docs/PHASE_0_5_IMPLEMENTATION_ACCEPTANCE_AUDIT.md` §3.2 and `docs/PHASE_0_5_REMAINING_FINDINGS_DECISION_REPORT.md`.

## 5. Aggregate results

Disposable database result (schema only, no business data):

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

These counts do not represent legacy data. They only show that the read-only query path works.

## 6. Data-integrity and migration risks

- Tightening `ck_booking_product_reference` to strict Revision 4 §B.2 could reject existing rows if any HOTEL row has null `hotel`, a `quote`, or `is_custom=True`, or if any PACKAGE row has `hotel` set.
- On SQLite, changing the constraint rebuilds the table and can fail during migration if any row violates it.
- On MySQL 8, `AddConstraint` DDL is non-transactional and fails if any row violates it.
- The current constraint is a superset of the old `ck_booking_version_consistency` for PACKAGE and HOTEL, so existing rows that passed the old constraint still pass the current one.
- The difference between the current constraint and strict Revision 4 §B.2 is deliberate legacy compatibility, not an accidental regression.
- `Booking.clean()` and services already enforce product exclusivity, date presence and `product_kind` at application level. The database constraint is intentionally weaker for legacy rows.

## 7. Tests covering product-reference combinations

Relevant tests found:

- `tests/test_phase05_models.py::test_db_booking_reference_constraint_blocks_wrong_fk` — verifies that wrong FK combinations raise `IntegrityError`.
- `tests/test_phase05_models.py::test_existing_legacy_booking_still_valid_with_quantity_one` — verifies a legacy HOTEL booking with quantity 1 remains valid.
- `tests/test_phase05_models.py::test_booking_clean_rejects_product_kind_and_quantity_errors` — verifies `clean()` rejects bad product kind and quantity.
- `tests/test_phase05_models.py::test_booking_clean_enforces_legacy_quantity` — verifies legacy quantity rules.

These tests cover constraint behavior on a clean test database. They do not audit production or legacy data.

## 8. Final F-04 verdict

BLOCKED — no safe business dataset or production copy was available, so actual legacy-data compatibility could not be verified.

The current constraint remains unchanged. It matches Preparation §5.2 and preserves legacy rows. Whether to tighten it to strict Revision 4 §B.2 requires an owner decision after a read-only audit on a real target dataset.

## 9. Explicit limitations

- No production database was accessed.
- No business or legacy data was available for audit.
- The disposable database contained 0 Booking rows.
- The read-only queries were validated only on an empty schema.
- No constraint, model, migration, test or setting was changed.
- No data cleanup, archival or migration was performed.

## 10. Files inspected and changed

Inspected:
- apps/bookings/models.py
- apps/bookings/migrations/0005_product_refs_quantity_and_constraints.py
- docs/MASTER_BOOKING_ARCHITECTURE_CONTRACT_REVISION_4.md (§B.2, §B.3)
- docs/PHASE_0_5_IMPLEMENTATION_PREPARATION.md (§5.2, G-5)
- docs/PHASE_0_5_IMPLEMENTATION_ACCEPTANCE_AUDIT.md (F-04 section)
- docs/PHASE_0_5_IMPLEMENTATION_REPORT.md
- tests/test_phase05_models.py

Changed:
- docs/PHASE_0_5_F04_LEGACY_DATA_AUDIT_REPORT.md (created)
- docs/PHASE_0_5_IMPLEMENTATION_ACCEPTANCE_AUDIT.md (F-04 section updated)

No other file was changed.

## 11. Recommended next step

1. Obtain read-only access to a safe copy of the target or production database.
2. Run the eight read-only queries in section 4 against that copy.
3. Review aggregate counts and any nonconforming rows with the owner.
4. Decide whether to keep the legacy-compatible constraint, approve data cleanup with backup, or record an explicit waiver.
5. Do not tighten the constraint or run any migration until that decision is recorded.

Stop after this report. Await separate owner approval before any F-04 remediation.