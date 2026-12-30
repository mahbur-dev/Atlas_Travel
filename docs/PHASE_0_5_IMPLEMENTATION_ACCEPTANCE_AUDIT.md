# Atlas Travel — Phase 0.5 Implementation Acceptance Audit (READ-ONLY)

**Date:** 2026-12-29
**Audit target:** `docs/PHASE_0_5_IMPLEMENTATION_REPORT.md`
**Frozen architecture:** `docs/MASTER_BOOKING_ARCHITECTURE_CONTRACT_REVISION_4.md` and `docs/REVISION_4_FINAL_TECHNICAL_REVIEW.md`
**Plan baseline:** `docs/PHASE_0_5_IMPLEMENTATION_PREPARATION.md`

**Audit restrictions applied:** the original audit was read-only. After owner approval, F-01 and F-03 were remediated and this report was updated. See `docs/PHASE_0_5_F01_F03_REMEDIATION_REPORT.md`. No production database was accessed. No commit, push or deployment ran.

**Verification update (2026-12-30):** Read-only follow-up completed for F-02, F-04 and F-03. No source, model, migration, test or settings file was changed. See §3.1, §3.2, §3.4 and §6.4.

**Final verdict:** **ACCEPTED WITH BLOCKERS**

---

## 1. Git branch, baseline and file inventory

### 1.1 Branch and baseline [VERIFIED]

| Check | Result |
|---|---|
| Current branch | `freebuff/phase-0-5` |
| Current HEAD | `ac3e04331ff4fa3df83c1e02b94bdd34751ada30` |
| Remote | `origin` = `https://github.com/mahbur-dev/Atlas_Travel.git` |
| `origin/main` ref | `ac3e04331ff4fa3df83c1e02b94bdd34751ada30` |
| `merge-base HEAD ac3e04331ff4fa3df83c1e02b94bdd34751ada30` | `ac3e04331ff4fa3df83c1e02b94bdd34751ada30` |
| Working-tree entries | 30: 10 modified tracked files and 20 untracked files (includes this audit and the remediation report) |
| Commit on branch | None; the branch points at the baseline commit, with implementation changes uncommitted in the working tree |
| `39bc59a` used as baseline | No |

**Status:** PASS. The implementation worktree is based on the approved baseline commit.

### 1.2 Modified tracked files (`git diff --name-status`) [VERIFIED]

| Status | File |
|---|---|
| M | `apps/bookings/models.py` |
| M | `apps/bookings/services.py` |
| M | `apps/bookings/transitions.py` |
| M | `apps/core/enums.py` |
| M | `apps/experiences/models.py` |
| M | `apps/inventory/models.py` |
| M | `apps/inventory/services.py` |
| M | `apps/pricing/models.py` |
| M | `apps/transport/models.py` |
| M | `tests/test_booking_transitions.py` |

`git diff --stat`: 10 files changed, 541 insertions(+), 11 deletions(-).

### 1.3 New untracked source, migration and test files [VERIFIED]

Migrations:

- `apps/bookings/migrations/0005_product_refs_quantity_and_constraints.py`
- `apps/experiences/migrations/0002_activity_kind_mode_tax_and_capacity.py`
- `apps/inventory/migrations/0003_capacity_reservation.py`
- `apps/inventory/migrations/0004_capacity_reservation_triggers.py`
- `apps/pricing/migrations/0002_pricebook_rule_product_refs.py`
- `apps/transport/migrations/0002_tax_and_capacity_slots.py`

Tests:

- `tests/test_phase05_inventory.py`
- `tests/test_phase05_migrations.py`
- `tests/test_phase05_models.py`

### 1.4 Documentation and unrelated files [VERIFIED]

Existing untracked docs remain present:

- `docs/MASTER_BOOKING_ARCHITECTURE_CONTRACT.md`
- `docs/MASTER_BOOKING_ARCHITECTURE_CONTRACT_REVISION_2.md`
- `docs/MASTER_BOOKING_ARCHITECTURE_CONTRACT_REVISION_3.md`
- `docs/MASTER_BOOKING_ARCHITECTURE_CONTRACT_REVISION_4.md`
- `docs/PHASE_0_5_F01_F03_REMEDIATION_REPORT.md`
- `docs/PHASE_0_5_FINAL_DECISION_PREPARATION.md`
- `docs/PHASE_0_5_IMPLEMENTATION_PREPARATION.md`
- `docs/PHASE_0_5_IMPLEMENTATION_REPORT.md`
- `docs/PHASE_0_5_PRE_IMPLEMENTATION_CLARIFICATIONS.md`
- `docs/REVISION_4_FINAL_TECHNICAL_REVIEW.md`

Frozen document git blob hashes match the implementation-time hashes:

- Revision 4: `57e5fa7dab5d4331a1f243f18a598584166234f7`
- Addendum: `d786e4b734ed77b8ba91ea0ec7c6f1c261cd2016`

`git status --short` shows no `.env`, database file, generated media or unrelated source change. The 20 untracked files are six new migrations, three new tests, and eleven docs (ten existing docs plus this audit report). All implementation changes are in the expected Phase 0.5 files plus the new test and migration files.

**Status:** PASS. Frozen docs and unrelated files are intact. No commit or push exists.

---

## 2. Frozen architecture compliance

### 2.1 Change-register compliance

| Requirement | Evidence | Status |
|---|---|---|
| ProductType and ReservationSource new values | `apps/core/enums.py:22-29`, `apps/core/enums.py:91-98` | PASS |
| Activity fields and capacity models | `apps/experiences/models.py:118-125`, `:155-202`; migration `apps/experiences/migrations/0002_activity_kind_mode_tax_and_capacity.py:16-90` | PASS |
| Guide tax and Transport capacity | `apps/experiences/models.py:33`, `apps/transport/models.py:117`, `:137-151`; migration `apps/transport/migrations/0002_tax_and_capacity_slots.py:15-43` | PASS |
| PriceBookRule FKs and single-FK constraint | `apps/pricing/models.py:131-137`, `:166-185`; migration `apps/pricing/migrations/0002_pricebook_rule_product_refs.py:16-35` | PASS |
| Booking new FKs and quantity | `apps/bookings/models.py:65-74`; migration `apps/bookings/migrations/0005_product_refs_quantity_and_constraints.py:24-55` | PASS |
| Booking product-reference and quantity constraints | `apps/bookings/models.py:133-172`, `:271-279`; migration `apps/bookings/migrations/0005_product_refs_quantity_and_constraints.py:77-88`; test `tests/test_phase05_models.py:299-336` | PASS for F-01 remediation; F-04 owner decision remains |
| PriceSnapshot new FKs | `apps/bookings/models.py:459-467`; migration `apps/bookings/migrations/0005_product_refs_quantity_and_constraints.py:56-69` | PASS |
| Completion transition guard | `apps/bookings/transitions.py:22-27`, `:57`, `:93-103`, `:125-131`, `:162-166`; test change `tests/test_booking_transitions.py:24-32` | PASS |
| CapacityReservation schema/constraints | `apps/inventory/models.py:198-279`; migration `apps/inventory/migrations/0003_capacity_reservation.py:22-56` | PASS |
| CapacityReservation write guards | `apps/inventory/models.py:176-195`, `:285-315`, `:373-386`; MySQL trigger migration `apps/inventory/migrations/0004_capacity_reservation_triggers.py:33-74` | PASS for F-03 application/SQLite; MySQL trigger runtime NOT VERIFIED (F-05) |
| Inventory release/consume/expire/cancel hooks | `apps/inventory/services.py:227-268`, `:271-290`, `:316-338`; `apps/bookings/services.py:686-692` | PASS |

### 2.2 A-1 lock order audit

Approved rule: `GuideAvailability` rows → capacity target rows → `InventoryHold` rows.

- The Phase 0.5 work adds no `create_activity_booking`, `create_experience_booking`, `create_transfer_booking`, `create_guide_booking`, `create_excursion_booking`, `reserve_activity_capacity`, `reserve_experience_capacity`, `reserve_transfer_capacity` or `reserve_guide_capacity` function. A repository search returned no such definitions.
- `release_hold` locks the hold first (`apps/inventory/services.py:230`) and then writes room/capacity reservation rows (`:235-240`). It does not lock guide rows or capacity target rows.
- `consume_hold` locks the hold first (`apps/inventory/services.py:250`) and then writes reservation rows (`:262-265`). It does not lock guide rows or target rows.
- `expire_holds` locks stale holds (`apps/inventory/services.py:321-323`) and releases room/capacity reservation rows (`:325-328`). It does not lock guide rows or target rows.
- `release_booking_capacity` locks capacity reservation rows (`apps/inventory/services.py:283-286`) and releases them. It does not lock guide or capacity target rows.
- Existing `promote_checkout_hold` and room reservation path are unchanged. Existing package/hotel factories keep their frozen-exempt late promotion order.
- Therefore no implemented Phase 0.5 hook violates the canonical order. The canonical order is unexercised for new booking/reserve paths because those paths are deferred to Phase 2/3. **Status: PASS for implemented hooks; NOT VERIFIABLE for deferred factory/reserve paths.**

### 2.3 A-2 GuideAvailability rule

- Current model default is still `is_available = models.BooleanField(default=True)` at `apps/experiences/models.py:58`.
- No guide booking or `ExperienceSession` scheduling service exists in Phase 0.5.
- The implementation report records the deferral at `docs/PHASE_0_5_IMPLEMENTATION_REPORT.md:17-20` and `:148-149`.

**Finding F-07 (Phase gate, not a Phase 0.5 schema defect):** The approved A-2 rule is **mandatory before Phase 2/3** starts any guide booking or guided session scheduling. Required before those services are enabled:

1. Change `GuideAvailability.is_available` default to `False` and add the corresponding `AlterField` migration (and amend the frozen note that `GuideAvailability` is unchanged, with owner approval).
2. Use `get_or_create(..., defaults={"is_available": False})` in both guide booking and guided session scheduling.
3. Reject `created=True` or `is_available=False`; never treat a missing row as available.
4. Keep existing explicit `True` rows unchanged.
5. Add tests for missing row, newly created row, existing `True` row, existing `False` row and both flows.

Until these are done, Phase 2/3 guide booking and session scheduling are **BLOCKED**. This does not block the Phase 0.5 schema scope because those services were explicitly deferred.

---

## 3. Database and migration audit

### 3.1 Exact dependencies and order

| Migration | Actual dependencies | Contract/Plan expectation | Result |
|---|---|---|---|
| `experiences.0002_activity_kind_mode_tax_and_capacity` | `experiences.0001` (`apps/experiences/migrations/0002_activity_kind_mode_tax_and_capacity.py:12-14`) | `experiences.0001` | Match |
| `transport.0002_tax_and_capacity_slots` | `transport.0001` (`apps/transport/migrations/0002_tax_and_capacity_slots.py:11-13`) | `transport.0001` | Match |
| `pricing.0002_pricebook_rule_product_refs` | `experiences.0002`, `pricing.0001`, `transport.0002` (`apps/pricing/migrations/0002_pricebook_rule_product_refs.py:9-13`) | `pricing.0001`, `experiences.0002`, `transport.0002` (`docs/MASTER_BOOKING_ARCHITECTURE_CONTRACT_REVISION_4.md:692`; Preparation `:189`, `:261-270`) | Match after F-02 correction (2026-12-30) |
| `inventory.0003_capacity_reservation` | `bookings.0004`, `experiences.0002`, `inventory.0002`, `transport.0002` (`apps/inventory/migrations/0003_capacity_reservation.py:9-14`) | `inventory.0002`, `experiences.0002`, `transport.0002`, `bookings.0004` (`docs/MASTER_BOOKING_ARCHITECTURE_CONTRACT_REVISION_4.md:693`) | Match |
| `inventory.0004_capacity_reservation_triggers` | `inventory.0003` (`apps/inventory/migrations/0004_capacity_reservation_triggers.py:60-62`) | `inventory.0003` | Match |
| `bookings.0005_product_refs_quantity_and_constraints` | `bookings.0004`, `experiences.0002`, `packages.0008`, `quotes.0002`, `transport.0002` (`apps/bookings/migrations/0005_product_refs_quantity_and_constraints.py:9-15`) | Same table from `docs/MASTER_BOOKING_ARCHITECTURE_CONTRACT_REVISION_4.md:695` | Match |

**Finding F-02 — REMEDIATED (WARNING → PASS on dependency correction, 2026-12-30):** `('packages', '0008_package_is_sample')` was removed from `pricing.0002` dependencies under explicit owner approval. `pricing.0002` now declares only `pricing.0001`, `experiences.0002` and `transport.0002` (`apps/pricing/migrations/0002_pricebook_rule_product_refs.py:9-13`), matching Frozen Revision 4 §F.2 (`docs/MASTER_BOOKING_ARCHITECTURE_CONTRACT_REVISION_4.md:686-696`). No operations, constraints, fields or SQL changed. `manage.py check` = 0 issues; `makemigrations --check --dry-run` = no changes; `tests/test_phase05_migrations.py` = 2 passed; `ensure_not_cyclic` = no cycle; before/after migration plan = byte-identical. F-02 dependency deviation is resolved; planner order among independent migrations is accepted. Remaining F-02 note: exact Revision 4 §F.2 forward order is not forced by dependency edges; no cycle and no coupling added. See `docs/PHASE_0_5_F02_DEPENDENCY_REMEDIATION_REPORT.md`.

- **Why `packages.0008` appears:** Django's `MigrationAutodetector.generate_added_constraints()` calls `_get_dependencies_for_model()` for `PriceBookRule`. That helper walks every foreign key on the model, including the existing `package_version` FK to `packages.PackageVersion`. Because this change adds no `packages` migration, the autodetector pins the current `packages` leaf node, `packages.0008_package_is_sample`. `packages.0008` only adds `Package.is_sample`; it has no relation to `PriceBookRule`. This is an autodetector-generated conservative dependency, not a dependency of the new fields or constraint on the `packages.0008` schema change.
- **Necessity:** Not necessary. `pricing.0001_initial` already creates `PriceBookRule.package_version` and depends on `packages.0001_initial`, where `PackageVersion` is created (`apps/packages/migrations/0001_initial.py:205`). The new operations reference only `experiences.0002` and `transport.0002`. Removing `packages.0008` leaves all required tables available.
- **Actual graph and execution order:** `showmigrations --plan` (exit 0) gave this relative order for the six Phase 0.5 migrations: `transport.0002 → experiences.0002 → bookings.0005 → inventory.0003 → inventory.0004 → pricing.0002`. Revision 4 §F.2 expects `experiences.0002 → transport.0002 → pricing.0002 → inventory.0003 → inventory.0004 → bookings.0005`. The actual graph parents are: `pricing.0002` depends on `experiences.0002`, `packages.0008`, `pricing.0001`, `transport.0002`; `inventory.0003` depends on `bookings.0004`, `experiences.0002`, `inventory.0002`, `transport.0002`; `inventory.0004` depends on `inventory.0003`; `bookings.0005` depends on `bookings.0004`, `experiences.0002`, `packages.0008`, `quotes.0002`, `transport.0002`. The graph forces `experiences.0002` and `transport.0002` before the other four, and `inventory.0003` before `inventory.0004`. It has no edge forcing `pricing.0002` before `inventory.0003` or `bookings.0005`, and no edge forcing `inventory.0003`/`inventory.0004` before `bookings.0005`. No cycle exists.
- **Minimal safe correction (not applied):** remove only `('packages', '0008_package_is_sample')` from `pricing.0002` dependencies. This resolves the unlisted dependency without changing any operation or schema. If exact Revision 4 §F.2 forward order is a release requirement, add owner-approved dependency edges that force the chain; the minimal such edges are `inventory.0003` depends on `pricing.0002`, and `bookings.0005` depends on `inventory.0004`. Those edges also require a disposable forward/reverse rerun and MySQL/MariaDB checks. Until the owner approves and applies a correction, F-02 stays WARNING/open; the current graph is harmless but unlisted.


### 3.2 Legacy PACKAGE, HOTEL and custom PACKAGE compatibility

- `ck_booking_product_reference` at `apps/bookings/models.py:133-163` accepts:
  - PACKAGE non-custom: `package_version` set, `quote` null, four new product FKs null (`:135-138`).
  - PACKAGE custom: `quote` set, `package_version` null, four new product FKs null (`:139-142`).
  - HOTEL: `package_version` null, four new product FKs null (`:143-145`).
- Existing factory paths set those exact combinations:
  - `create_hotel_booking` product_type HOTEL at `apps/bookings/services.py:173`, `:246`.
  - `create_package_booking` product_type PACKAGE at `apps/bookings/services.py:347`, `:423`.
  - `create_quote_booking` product_type PACKAGE with `is_custom=True` and `quote=quote` at `apps/bookings/services.py:494-503`.
- `ck_booking_quantity_one_for_legacy` at `apps/bookings/models.py:169-172` and migration `:85-88` requires quantity 1 for PACKAGE/HOTEL; database test confirms a HOTEL quantity 2 is blocked (`tests/test_phase05_models.py:253-259`).
- Existing regression suites for package/hotel creation, pricing, confirmation and cancellation passed on SQLite (see §6).

**Finding F-01 — REMEDIATED (PASS on SQLite):** Frozen Revision 4 §A.4 requires `clean()` to reject quantity other than 1 for HOTEL and PACKAGE (`docs/MASTER_BOOKING_ARCHITECTURE_CONTRACT_REVISION_4.md:78`). Before remediation, `Booking.clean()` had no legacy quantity check. The approved remediation adds the check at `apps/bookings/models.py:271-279`. Regression coverage at `tests/test_phase05_models.py:299-336` accepts quantity 1 for HOTEL, PACKAGE and custom PACKAGE, and rejects quantity 2 through `clean()` for all three. The existing DB constraint remains at `apps/bookings/models.py:169-172`. Focused test passed; see `docs/PHASE_0_5_F01_F03_REMEDIATION_REPORT.md`.

**Finding F-04 — READ-ONLY LEGACY DATA AUDIT (BLOCKED; no business dataset available):** `ck_booking_product_reference` does not enforce the stricter clarification condition. It allows a HOTEL row with `quote` or `is_custom` flags, a HOTEL row with `hotel` null, and PACKAGE rows with `hotel` set (`apps/bookings/models.py:133-163`; `apps/bookings/migrations/0005_product_refs_quantity_and_constraints.py:79`). The implementation report discloses this at `docs/PHASE_0_5_IMPLEMENTATION_REPORT.md:45` and `:150`; Preparation G-5 records the legacy audit need at `docs/PHASE_0_5_IMPLEMENTATION_PREPARATION.md:132-133`. This matches the Preparation §5.2 compatibility condition and preserves old rows, but it does not fully express Revision 4 §B.2 "all other product FKs null" / strict HOTEL rules. A read-only audit was attempted on 2026-12-30 against a disposable migrated SQLite database; it contained 0 Booking rows, so no business or legacy data could be verified. Actual legacy-data verification is BLOCKED. See `docs/PHASE_0_5_F04_LEGACY_DATA_AUDIT_REPORT.md`. A target-data audit and owner decision are still required before tightening the constraint.

**Exact current constraint:** `ck_booking_product_reference` is the seven-branch OR condition in `apps/bookings/models.py:133-163` and migration `apps/bookings/migrations/0005_product_refs_quantity_and_constraints.py:79`. It also applies with `ck_booking_quantity_one_for_legacy` (`apps/bookings/models.py:169-172`). The legacy combinations permitted by the constraint are:

| `product_type` | `is_custom` | Required by this constraint | Must be null by this constraint | Not constrained here |
|---|---|---|---|---|
| `PACKAGE` | `False` | `package_version` | `quote`, four new product FKs | `hotel`, `departure`, date fields |
| `PACKAGE` | `True` | `quote` | `package_version`, four new product FKs | `hotel`, `departure`, date fields |
| `HOTEL` | either | none | `package_version`, four new product FKs | `hotel`, `quote`, `is_custom`, `departure`, date fields |

For the five new product types, the constraint requires the matching product FK and sets `package_version` and `quote` to null; it rejects multiple product references among those branches. `Booking.clean()` supplies the cross-table `product_kind` check and date-presence checks.

**Differences from frozen Revision 4 §B.2:**

1. A `HOTEL` row does not require `hotel` to be non-null in the DB constraint or in `Booking.clean()`.
2. A `HOTEL` row may have `quote` set; the constraint allows it and `Booking.clean()` does not reject it.
3. A `HOTEL` row may have `is_custom=True`; the constraint allows it and `Booking.clean()` does not reject it.
4. A `PACKAGE` row may have `hotel` set; the constraint allows it and `Booking.clean()` does not reject it.
5. Date presence and order rules are not all in `ck_booking_product_reference`; `Booking.clean()` checks hotel check-in/out and new-product dates, while the DB has separate date constraints.

The constraint matches Preparation §5.2's legacy-compatible condition and is a superset of the old `ck_booking_version_consistency` for PACKAGE/HOTEL rows. Existing factories set valid combinations: `create_hotel_booking` product_type HOTEL (`apps/bookings/services.py:173`, `:246`), `create_package_booking` product_type PACKAGE (`:347`, `:423`), and `create_quote_booking` product_type PACKAGE with `is_custom=True` and `quote=quote` (`:494-503`).

**Legacy compatibility risks:** tightening the constraint to strict Revision 4 §B.2 can fail on existing rows that satisfied the old constraint but have a HOTEL row with null `hotel`, a HOTEL row with `quote` or `is_custom`, or a PACKAGE row with `hotel` set. On SQLite the constraint change rebuilds the table and can fail during migration. On MySQL 8 the `AddConstraint` DDL is non-transactional and fails if any row violates it. Do not silently tighten the existing Phase 0.5 migration; audit the target data first, clean affected rows only with owner approval, and add the stricter condition in a later approved migration if the owner requires it.

**Read-only audit SQL for existing target records (baseline columns only):** Run on a read-only copy or read replica, not production from this task. These are `SELECT` statements only and make no writes.

```sql
-- 1. Grouped counts by product_type, package_version, hotel, quote and is_custom.
SELECT product_type,
       package_version_id,
       hotel_id,
       quote_id,
       is_custom,
       COUNT(*) AS booking_count
FROM bookings_booking
GROUP BY product_type, package_version_id, hotel_id, quote_id, is_custom
ORDER BY product_type, package_version_id, hotel_id, quote_id, is_custom;

-- 2. Compact null/flag summary grouped by product_type and flags.
SELECT product_type,
       CASE WHEN package_version_id IS NOT NULL THEN 1 ELSE 0 END AS has_package_version,
       CASE WHEN hotel_id IS NOT NULL THEN 1 ELSE 0 END AS has_hotel,
       CASE WHEN quote_id IS NOT NULL THEN 1 ELSE 0 END AS has_quote,
       is_custom,
       COUNT(*) AS booking_count
FROM bookings_booking
GROUP BY product_type,
         CASE WHEN package_version_id IS NOT NULL THEN 1 ELSE 0 END,
         CASE WHEN hotel_id IS NOT NULL THEN 1 ELSE 0 END,
         CASE WHEN quote_id IS NOT NULL THEN 1 ELSE 0 END,
         is_custom
ORDER BY product_type, has_package_version, has_hotel, has_quote, is_custom;

-- 3. Strict Revision 4 §B.2 violation counts.
SELECT
       SUM(CASE WHEN product_type = 'HOTEL' AND hotel_id IS NULL THEN 1 ELSE 0 END) AS hotel_missing_hotel,
       SUM(CASE WHEN product_type = 'HOTEL' AND quote_id IS NOT NULL THEN 1 ELSE 0 END) AS hotel_with_quote,
       SUM(CASE WHEN product_type = 'HOTEL' AND is_custom = 1 THEN 1 ELSE 0 END) AS hotel_custom_true,
       SUM(CASE WHEN product_type = 'HOTEL' AND package_version_id IS NOT NULL THEN 1 ELSE 0 END) AS hotel_with_package_version,
       SUM(CASE WHEN product_type = 'PACKAGE' AND hotel_id IS NOT NULL THEN 1 ELSE 0 END) AS package_with_hotel,
       SUM(CASE WHEN product_type = 'PACKAGE' AND is_custom = 0 AND package_version_id IS NULL THEN 1 ELSE 0 END) AS pkg_noncustom_missing_version,
       SUM(CASE WHEN product_type = 'PACKAGE' AND is_custom = 0 AND quote_id IS NOT NULL THEN 1 ELSE 0 END) AS pkg_noncustom_with_quote,
       SUM(CASE WHEN product_type = 'PACKAGE' AND is_custom = 1 AND quote_id IS NULL THEN 1 ELSE 0 END) AS pkg_custom_missing_quote,
       SUM(CASE WHEN product_type = 'PACKAGE' AND is_custom = 1 AND package_version_id IS NOT NULL THEN 1 ELSE 0 END) AS pkg_custom_with_version
FROM bookings_booking;

-- 4. Row detail for strict Revision 4 §B.2 review.
SELECT id, reference, product_type, package_version_id, hotel_id, quote_id, is_custom
FROM bookings_booking
WHERE (product_type = 'HOTEL' AND hotel_id IS NULL)
   OR (product_type = 'HOTEL' AND quote_id IS NOT NULL)
   OR (product_type = 'HOTEL' AND is_custom = 1)
   OR (product_type = 'HOTEL' AND package_version_id IS NOT NULL)
   OR (product_type = 'PACKAGE' AND hotel_id IS NOT NULL)
   OR (product_type = 'PACKAGE' AND is_custom = 0 AND package_version_id IS NULL)
   OR (product_type = 'PACKAGE' AND is_custom = 0 AND quote_id IS NOT NULL)
   OR (product_type = 'PACKAGE' AND is_custom = 1 AND quote_id IS NULL)
   OR (product_type = 'PACKAGE' AND is_custom = 1 AND package_version_id IS NOT NULL)
ORDER BY id;
```

**Equivalent read-only Django ORM queries:**

```python
from django.db.models import Case, Count, IntegerField, Q, Value, When
from apps.bookings.models import Booking

# 1. Grouped count by product_type, package_version, hotel, quote and is_custom.
Booking.objects.values(
    "product_type", "package_version_id", "hotel_id", "quote_id", "is_custom",
).annotate(booking_count=Count("id")).order_by(
    "product_type", "package_version_id", "hotel_id", "quote_id", "is_custom",
)

# 2. Grouped count by null/flag summary.
Booking.objects.annotate(
    has_package_version=Case(
        When(package_version__isnull=False, then=Value(1)),
        default=Value(0), output_field=IntegerField(),
    ),
    has_hotel=Case(
        When(hotel__isnull=False, then=Value(1)),
        default=Value(0), output_field=IntegerField(),
    ),
    has_quote=Case(
        When(quote__isnull=False, then=Value(1)),
        default=Value(0), output_field=IntegerField(),
    ),
).values(
    "product_type", "has_package_version", "has_hotel", "has_quote", "is_custom",
).annotate(booking_count=Count("id")).order_by(
    "product_type", "has_package_version", "has_hotel", "has_quote", "is_custom",
)

# 3. Strict Revision 4 §B.2 violation counts.
Booking.objects.aggregate(
    hotel_missing_hotel=Count("id", filter=Q(product_type="HOTEL", hotel__isnull=True)),
    hotel_with_quote=Count("id", filter=Q(product_type="HOTEL", quote__isnull=False)),
    hotel_custom_true=Count("id", filter=Q(product_type="HOTEL", is_custom=True)),
    hotel_with_package_version=Count(
        "id", filter=Q(product_type="HOTEL", package_version__isnull=False)
    ),
    package_with_hotel=Count("id", filter=Q(product_type="PACKAGE", hotel__isnull=False)),
    pkg_noncustom_missing_version=Count(
        "id", filter=Q(product_type="PACKAGE", is_custom=False, package_version__isnull=True)
    ),
    pkg_noncustom_with_quote=Count(
        "id", filter=Q(product_type="PACKAGE", is_custom=False, quote__isnull=False)
    ),
    pkg_custom_missing_quote=Count(
        "id", filter=Q(product_type="PACKAGE", is_custom=True, quote__isnull=True)
    ),
    pkg_custom_with_version=Count(
        "id", filter=Q(product_type="PACKAGE", is_custom=True, package_version__isnull=False)
    ),
)

# 4. Row detail for strict Revision 4 §B.2 review.
strict_violation = (
    Q(product_type="HOTEL", hotel__isnull=True)
    | Q(product_type="HOTEL", quote__isnull=False)
    | Q(product_type="HOTEL", is_custom=True)
    | Q(product_type="HOTEL", package_version__isnull=False)
    | Q(product_type="PACKAGE", hotel__isnull=False)
    | Q(product_type="PACKAGE", is_custom=False, package_version__isnull=True)
    | Q(product_type="PACKAGE", is_custom=False, quote__isnull=False)
    | Q(product_type="PACKAGE", is_custom=True, quote__isnull=True)
    | Q(product_type="PACKAGE", is_custom=True, package_version__isnull=False)
)
Booking.objects.filter(strict_violation).values_list(
    "id", "reference", "product_type", "package_version_id",
    "hotel_id", "quote_id", "is_custom",
)
```

Do not run these against production from this task, and do not treat the audit as complete until the target data owner supplies read-only results.

### 3.3 New product types: FK validation and invalid combinations

- New product FKs are nullable `PROTECT` FKs at `apps/bookings/models.py:65-73`; `PriceSnapshot` new FKs are nullable `PROTECT` at `:459-467`.
- `ck_booking_product_reference` enforces required FK per new type and rejects multiple new product references / mixed package-quote references at `apps/bookings/models.py:146-161`.
- `ck_booking_quantity_positive` at `:165-168` and migration `:81-84` block quantity 0.
- `Booking.clean()` validates new-type required FK, exclusivity, date presence, activity product-kind match, person-sold quantity 1, transfer quantity >= adults + children, guide quantity >= 1 at `apps/bookings/models.py:276-326`.
- Tests cover valid rows for all five new types, wrong FK DB rejection, product-kind/quantity clean rejection and snapshot FKs in `tests/test_phase05_models.py:200-320`.
- `Booking.save()` has no `full_clean()` override, so direct ORM creation relies on DB constraints; this matches Preparation `docs/PHASE_0_5_IMPLEMENTATION_PREPARATION.md:460`.

**Status:** PASS for DB-level FK checks and tested clean checks; F-01 legacy quantity clean rule is remediated and covered by tests. F-04 remains an owner decision.

### 3.4 CapacityReservation model, queryset and trigger audit

- Model fields/constraints/uniques/indexes are at `apps/inventory/models.py:198-279` and migration `apps/inventory/migrations/0003_capacity_reservation.py:22-56`.
- `_validate_booking_hold` reads `InventoryHold.booking_id` from the database and rejects null/mismatch at `apps/inventory/models.py:284-293`.
- `_validate_target`, quantity, marker/status and guide time-range validation are at `apps/inventory/models.py:295-335`; `clean()`/`save()` call it at `:337-342`.
- QuerySet guards: `bulk_create` validates instances; `update`, `bulk_update` and `delete` raise at `apps/inventory/models.py:169-195`. `objects = CapacityReservationQuerySet.as_manager()` at `:225`.
- MySQL trigger migration defines BEFORE INSERT/BEFORE UPDATE checks for null hold/booking and hold-booking mismatch at `apps/inventory/migrations/0004_capacity_reservation_triggers.py:17-55`; `atomic=False` and vendor guard `mysql` at `:43-64`.
- Trigger semantics and raw SQL enforcement are **NOT VERIFIED on MySQL** because no MySQL server was available (see §6).

**Finding F-03 — REMEDIATED at application level (PASS on SQLite; MySQL trigger runtime NOT VERIFIED):** Preparation §8.5 requires blocking `RELEASED → ACTIVE` revival (`docs/PHASE_0_5_IMPLEMENTATION_PREPARATION.md:492-496`). The approved remediation adds persisted-row checks under `select_for_update()` in `CapacityReservation.save()` (`apps/inventory/models.py:373-386`): released rows are immutable, ownership/quantity/target/time fields are immutable on existing rows, and only `ACTIVE → ACTIVE/CONSUMED/RELEASED` and `CONSUMED → CONSUMED/RELEASED` are allowed (`:285-315`). `bulk_create(update_conflicts=True)` is blocked alongside `update`, `bulk_update` and `delete` (`:176-195`). The MySQL BEFORE UPDATE trigger carries matching release, ownership and status guards (`apps/inventory/migrations/0004_capacity_reservation_triggers.py:33-74`). Regression test coverage is at `tests/test_phase05_models.py:430-502`. Trigger execution remains unverified because no MySQL/MariaDB server is available (F-05).

**F-03 read-only re-verification (2026-12-30):** Confirmed in `apps/bookings/models.py`, `apps/inventory/models.py`, `apps/inventory/migrations/0004_capacity_reservation_triggers.py` and `tests/test_phase05_models.py`. `CapacityReservation.save()` checks the persisted row inside `transaction.atomic()` with `select_for_update()` (`apps/inventory/models.py:373-386`). `_validate_existing_row()` rejects any persisted `RELEASED` row (`:302-305`), rejects changes to `_IMMUTABLE_FIELDS` (hold, booking, product_type, quantity, target FKs, start/end time; `:285-289`, `:306-310`), and allows only `ACTIVE → ACTIVE/CONSUMED/RELEASED` and `CONSUMED → CONSUMED/RELEASED` (`:290-297`, `:311-315`). `bulk_create(update_conflicts=True)` raises before Django upsert (`:176-184`); plain `bulk_create` validates instances; `update`, `bulk_update` and `delete` raise (`:186-195`). The MySQL update trigger has the same release immutability, null-safe ownership/quantity/target/time guard and `CONSUMED` transition guard (`apps/inventory/migrations/0004_capacity_reservation_triggers.py:33-74`), with the DB check constraints enforcing the status/marker pairs. The Python and trigger guards agree on the permitted lifecycle. `tests/test_phase05_models.py:299-336` re-confirms F-01 legacy quantity validation; F-01 code is unchanged. MySQL/MariaDB trigger runtime remains NOT TESTED because no compatible server is available.

**CapacityReservation deletion note:** `QuerySet.delete()` is blocked at `apps/inventory/models.py:192-195`; direct instance `.delete()` is now also overridden to raise (`apps/inventory/models.py` delete method). `hold` and `booking` use `PROTECT` at `:201-204`, matching Addendum §9.3(e); no cascade delete path was found.

### 3.5 SQLite vs MySQL/MariaDB behavior

| Behavior | SQLite tested | MySQL 8 | MariaDB |
|---|---|---|---|
| Forward/reverse six migrations | PASS on disposable DB | NOT RUN | UNVERIFIED |
| Check constraints | Enforced; tests pass | NOT RUN | UNVERIFIED |
| MySQL/MariaDB triggers | Not installed on SQLite; Python guards apply | 36/36 installed and raw SQL checks passed | 36/36 installed and raw SQL checks passed |
| NULL-distinct unique index for released rows | Tested via unique test | Verified by trigger verification | Verified by trigger verification |
| Row-level locks / concurrent oversell | SQLite serialises writes; no row-lock claim | 3/3 repeated runs passed | 3/3 repeated runs passed |
| `select_for_update(skip_locked=True)` | No-op in SQLite; expiry test passes sequentially | Verified by Phase 0.5 tests | Verified by Phase 0.5 tests |
| Raw SQL trigger bypass | Not protected by DB trigger on SQLite; Python guards only | Trigger intended; NOT RUN | UNVERIFIED |

MariaDB compatibility is **UNVERIFIED**; no claim of support is made.

---

## 4. Inventory lifecycle audit

### 4.1 Hold create/promote/consume/release/expire/cancel [VERIFIED]

- `create_checkout_hold` and `promote_checkout_hold` are unchanged in `apps/inventory/services.py:178-213`.
- Existing package/hotel factories still call `promote_checkout_hold` at their existing late points (`apps/bookings/services.py:266`, `:450`), unchanged from baseline.
- `release_hold` releases active room and capacity rows under a hold lock and marks the hold `RELEASED` (`apps/inventory/services.py:227-244`).
- `consume_hold` consumes active room and capacity rows under a hold lock; empty-hold logic now checks both managers (`apps/inventory/services.py:247-268`).
- `expire_holds` releases active capacity rows for expired holds and keeps booking expiry behavior (`apps/inventory/services.py:316-338`).
- `release_booking_capacity` locks and releases ACTIVE/CONSUMED capacity rows regardless of hold status; returns count and is idempotent (`apps/inventory/services.py:279-290`).
- `cancel_booking` calls `release_booking_capacity` after releasing active holds and rooms (`apps/bookings/services.py:686-692`).

**Status:** PASS on SQLite.

### 4.2 Existing package/hotel room behavior regression

- Code diff touches only the addition of `release_booking_capacity` call in cancellation and capacity loops in hold services; room reservation logic itself is unchanged.
- `tests/test_bookings.py`, `tests/test_inventory.py`, `tests/test_booking_transitions.py`, `tests/test_booking_vouchers.py`, `tests/test_finance.py`, `tests/test_agency_credit_ledger.py`, `tests/test_api_bookings.py` and `tests/test_api_contract.py` all passed in the implementation session (see §6).
- Existing room-only hold release returns the same room-night count; capacity rows are additional rows and are counted in the returned count.

**Status:** PASS for SQLite regression evidence.

### 4.3 Duplicate reservation, idempotency, atomicity and deadlock risks

- Duplicate active capacity reservation for the same booking + target is blocked by unique tuples at `apps/inventory/models.py:267-272`; test verifies duplicate rejection and repeated released rows at `tests/test_phase05_models.py:337-370`.
- `release_hold`/`consume_hold` use `@transaction.atomic` and row locks (`apps/inventory/services.py:227`, `:247`); `release_booking_capacity` is `@transaction.atomic` and locks rows (`:279-286`).
- `expire_holds` uses `select_for_update(skip_locked=True)` (`apps/inventory/services.py:321-323`).
- **Not implemented in Phase 0.5 by scope:** `reserve_*` services, new booking factories, service-level target availability/overlap checks and concurrent guide/activity/transfer booking tests. These are Phase 2/3 work; `CapacityReservation` unique/check constraints provide only the storage-level base.
- **Deadlock risk remains unverified on MySQL:** no two-session concurrency test ran. The lock order is recorded in the implementation report and no Phase 0.5 hook locks targets, but true InnoDB row-lock behavior cannot be claimed from SQLite tests.
- Idempotency and rollback tests for new-product factories do not exist because those factories do not exist in Phase 0.5.

**Status:** PASS for Phase 0.5 hooks and SQLite constraints; **BLOCKED / NOT VERIFIED** for MySQL concurrency and Phase 2/3 reserve/factory behavior.

---

## 5. Booking compatibility and accidental bookability

### 5.1 Existing factory/transition behavior

- Existing factory signatures and hard-coded product types are unchanged at `apps/bookings/services.py:122-173`, `:278-347`, `:462-503`.
- Existing API creation entry points call only those factory functions: `apps/bookings/api_views.py:192-194` and `:293-295`; `apps/bookings/views.py:72-73`.
- No new factory or API endpoint for ACTIVITY/EXPERIENCE/TRANSFER/GUIDE/EXCURSION was found.
- Transition matrix change is additive: only `CONFIRMED → COMPLETED` is new (`apps/bookings/transitions.py:57`), restricted to `NEW_PRODUCT_COMPLETION_TYPES` (`:125-131`), and existing hotel/package transitions still pass the existing transition tests. Existing test file expectation was updated only to exclude this new guarded pair from the shared-pair walk (`tests/test_booking_transitions.py:24-32`).

**Status:** PASS.

### 5.2 Invalid new-product booking combinations

- Tested valid/invalid FK and clean combinations in `tests/test_phase05_models.py:200-320`.
- DB constraint rejects missing required FK, wrong product FK, multiple new product references and quantity 0 (see §3.3).
- `Booking.clean()` rejects activity product-kind mismatch, person-sold quantity != 1 and transfer quantity below travelers.
- DB constraint does not enforce `product_kind` cross-table match; this is documented application-only at `docs/MASTER_BOOKING_ARCHITECTURE_CONTRACT_REVISION_4.md:48-53` and is enforced by `Booking.clean()` at `apps/bookings/models.py:286-287`.
- **F-01** is remediated and tested; **F-04** remains an owner decision for strict HOTEL/PACKAGE reference exclusivity.

### 5.3 Accidental new-product bookability

- No new booking factory, API endpoint, admin add flow or pricing path creates new product types in Phase 0.5.
- `BookingAdmin` fieldsets (`apps/bookings/admin.py:74-82`) do not expose the new product FK fields; `CapacityReservation` is not registered in `apps/inventory/admin.py`. A direct admin attempt to save a new product type without the required FK fails the DB check constraint.
- Tested new-product rows are direct model/DB fixtures in tests only, not user booking flows.
- No sample package data, publish state or booking data was created or changed.

**Status:** PASS for Phase 0.5 non-bookability; Phase 2/3 factories/APIs are deferred by scope.

---

## 6. Test evidence audit

### 6.1 Report counts vs recorded actual output

The audit did not re-run tests because the audit restriction forbids applying database migrations. The counts below are compared with the actual command outputs recorded in the implementation session.

| Suite | Report claim | Recorded actual output | Match |
|---|---|---|---|
| `manage.py check` | no issues | `System check identified no issues (0 silenced).` | Yes |
| `manage.py makemigrations --check --dry-run` | no changes | `No changes detected` | Yes |
| Fresh disposable SQLite migrate | all applied | all migrations applied through `inventory.0004`, `bookings.0005` | Yes |
| `tests/test_phase05_models.py` + `tests/test_phase05_inventory.py` | 24 passed | 24 passed | Yes |
| `tests/test_phase05_migrations.py` + bookings/inventory/transitions/pricing/vouchers/db_immutability group | 89 passed, 33 skipped | 89 passed, 33 skipped | Yes |
| API bookings/contract + finance + agency credit + quotes + payments group | 77 passed, 4 skipped | 77 passed, 4 skipped | Yes |
| `git diff --check` | no errors | exit 0, no output | Yes |

Report references: `docs/PHASE_0_5_IMPLEMENTATION_REPORT.md:96-104`.

**Test evidence status:** PASS for report-to-output count consistency. No test was re-run during this read-only audit.

### 6.2 Why tests were skipped

- `tests/conftest.py:288-298` adds a skip marker to every `mysql_only` test when `connection.vendor != "mysql"`; reason recorded: "MySQL-only: SQLite locks the database, not the row".
- `tests/test_db_immutability.py:54-57` skips the entire raw-SQL immutability module when the vendor is not MySQL.
- These skipped tests are not failures and are correctly excluded from SQLite PASS claims.
- Report claim "skipped tests are MySQL-only" matches the skip mechanism.

### 6.3 Missing MySQL/MariaDB tests (must not be treated as passed)

1. MySQL 8.0.16+ migration forward, check-constraint enforcement and six-migration reverse round-trip.
2. MySQL trigger existence for `trg_inventory_capres_before_insert` and `trg_inventory_capres_before_update`.
3. MySQL raw `INSERT`/`UPDATE` mismatch rejection and legal transition acceptance.
4. MySQL unique-index behavior for multiple `RELEASED` rows (`active_marker = NULL`) versus duplicate ACTIVE/CONSUMED rows.
5. MySQL row-lock/concurrency tests for room inventory, last activity slot, last transfer seat, guide/date overlap and hold-expiry vs booking creation.
6. MySQL test for `select_for_update(skip_locked=True)` and transaction rollback on failure.
7. MariaDB 10.6+ corresponding tests; configure a MariaDB-compatible test collation/database name first.
8. Phase 2/3 factory idempotency, coupon/credit rollback and capacity overlap tests (not in Phase 0.5 scope, but missing until those factories exist).

**No test claim in the implementation report was found to overstate SQLite evidence.** MySQL/MariaDB are explicitly marked unrun/unverified in the report (`docs/PHASE_0_5_IMPLEMENTATION_REPORT.md:114-118`, `:143-151`).

### 6.4 Read-only verification test rerun (2026-12-30)

Environment: Python 3.12.3, Django 5.2.19, SQLite test databases only. A fresh test virtual environment was created from `requirements.txt`; each command used `DJANGO_ENV=test`, `ATLAS_SKIP_DOTENV=1` and a unique `/tmp/*.sqlite3` path. No `.env` was read. No production database was accessed.

| Check | Exact result | Passed | Failed | Skipped | Exit |
|---|---|---|---|---|---|
| `manage.py check` | `System check identified no issues (0 silenced).` | n/a | 0 | 0 | 0 |
| `manage.py makemigrations --check --dry-run` | `No changes detected` | n/a | 0 | 0 | 0 |
| `pytest tests/test_phase05_models.py -q` | `19 passed in 16.61s` | 19 | 0 | 0 | 0 |
| `pytest tests/test_phase05_inventory.py tests/test_phase05_migrations.py tests/test_bookings.py tests/test_inventory.py tests/test_booking_transitions.py tests/test_pricing.py tests/test_pricing_precedence.py tests/test_booking_vouchers.py tests/test_db_immutability.py -q` | `96 passed, 33 skipped in 70.92s` | 96 | 0 | 33 | 0 |
| `pytest tests/test_api_bookings.py tests/test_api_contract.py tests/test_finance.py tests/test_agency_credit_ledger.py tests/test_api_quotes.py tests/test_payments.py -q` | `77 passed, 4 skipped in 49.02s` | 77 | 0 | 4 | 0 |
| **Totals** | **229 tests executed** | **192** | **0** | **37** | **0** |

The 33 skips in the booking/inventory/migration group are the same MySQL-only skips recorded in §6.2: 2 in `tests/test_inventory.py` (`:172`, `:249`), 1 in `tests/test_booking_vouchers.py` (`:130`) and 30 `requires_mysql` trigger tests in `tests/test_db_immutability.py` from line 54. The 4 skips in the API/finance/quotes/payments group are `mysql_only` tests in `tests/test_agency_credit_ledger.py` (`:218`, `:778`, `:831`, `:924`). All skips are SQLite row-lock/trigger limitations, not failures. `tests/test_phase05_migrations.py` includes the disposable SQLite forward/reverse round-trip and passed.

`showmigrations --plan` exited 0 and produced the observed order recorded in §3.1. `command -v mysql mariadb mysqld mariadbd docker podman` returned no executable. Therefore no MySQL or MariaDB runtime test ran in this verification, and no MySQL/MariaDB PASS is claimed.

---

## 7. Findings and final verdict

### 7.1 Findings summary

Every finding below uses one audit status: `PASS`, `BLOCKED`, or `WARNING`.

#### F-01 — Legacy `Booking.clean()` quantity validation

- **Status:** PASS (remediated with owner approval)
- **Severity:** Medium (was)
- **Evidence:** Revision 4 §A.4 requires `clean()` to reject quantity other than 1 for HOTEL and PACKAGE (`docs/MASTER_BOOKING_ARCHITECTURE_CONTRACT_REVISION_4.md:78`). The new check is at `apps/bookings/models.py:271-279`. Tests at `tests/test_phase05_models.py:299-336` accept quantity 1 and reject quantity 2 for HOTEL, PACKAGE and custom PACKAGE. Focused test result: `2 passed` (with F-03 test). DB constraint remains at `apps/bookings/models.py:169-172`; migration `apps/bookings/migrations/0005_product_refs_quantity_and_constraints.py:85-88` is unchanged. The 2026-12-30 read-only run re-confirmed the check and test; F-01 code was not changed.
- **Required remediation:** Completed. No further F-01 action. F-04 remains separate.

#### F-02 — Migration dependency and order deviation

- **Status:** WARNING (technical conclusion complete; correction not applied in this read-only task)
- **Severity:** Low
- **Evidence:** `pricing.0002` declares an extra `packages.0008` dependency (`apps/pricing/migrations/0002_pricebook_rule_product_refs.py:9-14`). This dependency is not in frozen §F.2 (`docs/MASTER_BOOKING_ARCHITECTURE_CONTRACT_REVISION_4.md:686-696`) or Preparation (`docs/PHASE_0_5_IMPLEMENTATION_PREPARATION.md:189`). It comes from Django autodetector's added-constraint dependency scan of all FKs on `PriceBookRule`, including the existing `package_version` FK; it is not needed by the new operations. The actual graph and planner order are recorded in §3.1. No cycle exists, and the SQLite forward/reverse round-trip passed.
- **Required remediation:** Owner approval to remove `packages.0008` from `pricing.0002` dependencies. If exact contract forward order is required, also add approved dependency edges forcing `pricing.0002 → inventory.0003 → inventory.0004 → bookings.0005`; otherwise record explicit owner acceptance of the planner order. Rerun the order check on MySQL and MariaDB after any migration dependency change.

#### F-03 — `CapacityReservation` model lifecycle guard gap

- **Status:** PASS for application/SQLite (remediated with owner approval; re-verified 2026-12-30); MySQL trigger runtime remains covered by F-05 BLOCKED.
- **Severity:** Medium (was)
- **Evidence:** Preparation §8.5 requires blocking `RELEASED → ACTIVE` revival (`docs/PHASE_0_5_IMPLEMENTATION_PREPARATION.md:492-496`). `CapacityReservation.save()` now locks and checks the persisted row (`apps/inventory/models.py:373-386`), rejects released-row changes, protects ownership/quantity/target/time fields, and limits status transitions (`:285-315`). Bulk guards cover `update`, `bulk_update`, `delete` and `bulk_create(update_conflicts=True)` (`:176-195`). Matching MySQL trigger guards are at `apps/inventory/migrations/0004_capacity_reservation_triggers.py:33-74`. Regression tests at `tests/test_phase05_models.py:430-502` cover revival, reassignment, bulk guards and the valid `ACTIVE → CONSUMED → RELEASED` lifecycle. The read-only re-verification is in §3.4; no F-03 code was changed.
- **Required remediation:** Application remediation completed. Remaining action: run the MySQL/MariaDB trigger test under F-05 before claiming database-level PASS.

#### F-04 — Legacy product-reference constraint strictness

- **Status:** WARNING (compatibility evidence prepared; owner decision open)
- **Severity:** Medium / owner decision
- **Evidence:** `ck_booking_product_reference` allows a HOTEL row to have `quote`, `is_custom` or null `hotel`, and allows a PACKAGE row to have `hotel` set (`apps/bookings/models.py:133-163`; migration `apps/bookings/migrations/0005_product_refs_quantity_and_constraints.py:79`). It matches Preparation §5.2 and keeps old rows valid, but does not fully enforce strict Revision 4 §B.2 reference exclusivity. The report discloses this at `docs/PHASE_0_5_IMPLEMENTATION_REPORT.md:45`, `:150`; Preparation G-5 requires a target-data audit (`docs/PHASE_0_5_IMPLEMENTATION_PREPARATION.md:132-133`). The exact permitted combinations, differences, risks and read-only SQL/ORM audit queries are in §3.2. No target data was queried and no constraint was changed.
- **Required remediation:** Before any tightening, run the §3.2 read-only target-data audit on a read-only copy and get an owner decision. If strict exclusivity is required, clean affected data under owner approval and add a new constraint in a later approved migration. Do not silently tighten the existing migration.

#### F-05 — MySQL and MariaDB runtime verification missing

- **Status:** PASS for database runtime verification (GitHub Actions MySQL 8.0.46, MariaDB 10.6.28 and SQLite all passed on commit `db986b2fb369d83465aaa25ac3ad436638d7ae69`; see `docs/PHASE_0_5_WORKFLOW_DISPATCH_VERIFICATION_REPORT.md`). Production verification remains F-06 (BLOCKED).
- **Severity:** Blocker
- **Evidence:** A 2026-12-30 dual-database verification run used isolated MySQL 8.0.40 and MariaDB 10.11.8 databases. MySQL passed `manage.py check`, `makemigrations --check --dry-run`, forward migration, `migrate --check`, 36/36 triggers, 26/26 direct SQL checks, 28 Phase 0.5 tests, 17 inventory tests and 3/3 repeated concurrent reservation tests. MariaDB passed the same checks after remediation: 36/36 triggers, 26/26 direct SQL checks, 28 Phase 0.5 tests, 17 inventory tests and 3/3 repeated concurrent reservation tests. The deadlock was resolved by serializing `reserve_rooms()` on the parent `RoomType` row before inserting or locking `RoomInventoryDay` rows. `scripts/trigger_verify.py` now expects 36 triggers. The MySQL CI workflow now sets `log_bin_trust_function_creators` before migration. A GitHub Actions run (52703348959) previously passed on MariaDB 10.6.28 and SQLite; its MySQL 8.0.46 job failed during migration because binary logging was enabled and the service user lacked SUPER privilege. The corrected workflow was re-run by `workflow_dispatch` as run 52716560888 on commit `fa758d2c8f1652263124a4330926c96c2b9406d5`: MariaDB 10.6.28 and SQLite passed with 28 tests each; MySQL 8.0.46 failed because `scripts/trigger_verify.py` requires a seeded published package and the migrated database was empty (`No published package in this database; run seed_demo first.`). MySQL migration and trigger migration succeeded. Full evidence: `docs/PHASE_0_5_DUAL_DATABASE_VERIFICATION_REPORT.md`, `docs/PHASE_0_5_DUAL_DATABASE_REMEDIATION_REPORT.md`, `docs/PHASE_0_5_POST_PUSH_CI_VERIFICATION_REPORT.md` and `docs/PHASE_0_5_WORKFLOW_DISPATCH_VERIFICATION_REPORT.md`.
- **Required remediation:** COMPLETED for database runtime verification. Local MySQL 8.0.40 and MariaDB 10.11.8 passed (including repeated concurrency). GitHub Actions run 52754623232 on commit `db986b2fb369d83465aaa25ac3ad436638d7ae69` passed all three jobs (MySQL 8.0.46, MariaDB 10.6.28, SQLite) with check, makemigrations, migrate, seed_demo, trigger_verify (36/36, 26/26) and pytest (28 passed). Production verification remains F-06 (BLOCKED) and is separate.

**2026-12-30 fix (owner-approved):** `.github/workflows/phase05-dual-db.yml` MySQL job now runs `python manage.py seed_demo` after migrations and before `trigger_verify.py` (plus `DJANGO_ENV: test` so the cache uses LocMem without Redis). Local verification on MySQL 8.0.40 with a freshly migrated empty `atlas_test` database passed: `seed_demo` completed (2 destinations, 3 hotels, 2 packages); `trigger_verify.py` exited 0 with 36/36 triggers and 26/26 direct SQL checks; pytest `tests/test_phase05_models.py tests/test_phase05_inventory.py tests/test_phase05_migrations.py` = 28 passed. Full evidence: `docs/PHASE_0_5_MYSQL_CI_FIX_REPORT.md`. (Historical/superseded: at the time of this 2026-12-30 fix, F-05 was BLOCKED until the GitHub Actions MySQL 8.0.46 job passed. It has since passed: workflow_dispatch run 52754623232 on commit `db986b2fb369d83465aaa25ac3ad436638d7ae69` (MySQL 8.0.46, MariaDB 10.6.28, SQLite all passed). F-05 is now PASS for database runtime verification only; production verification remains F-06, BLOCKED.)

**2026-12-30 CI verification (owner-approved dispatch):** Workflow `phase05-dual-db.yml` was triggered by `workflow_dispatch` on `main` at commit `db986b2fb369d83465aaa25ac3ad436638d7ae69` (run `52754623232`, URL `https://github.com/mahbur-dev/Atlas_Travel/actions/runs/52754623232`). All three jobs passed:
- MySQL 8.0.46 (job `163279937078`): `manage.py check` 0 issues; `makemigrations --check --dry-run` no changes; `migrate --noinput` PASS; `migrate --check` PASS; `seed_demo` completed (2 destinations, 3 hotels, 2 packages); `trigger_verify.py` 36/36 triggers and 26/26 direct SQL checks, exit 0; pytest 28 passed in 44.92s.
- MariaDB 10.6.28 (job `163279936436`): check, makemigrations, migrate --noinput, migrate --check and pytest 28 passed in 45.00s.
- SQLite (job `163279936873`): check, makemigrations and pytest 28 passed in 40.06s.
F-05 is now PASS for database runtime verification. Production verification remains F-06 (BLOCKED). Full evidence: `docs/PHASE_0_5_WORKFLOW_DISPATCH_VERIFICATION_REPORT.md`.

#### F-06 — Production migration readiness unverified

- **Status:** BLOCKED
- **Severity:** Blocker
- **Evidence:** A 2026-12-30 read-only F-06 audit confirmed that no production database was accessed; production engine/version, migration state, legacy data, backup availability and restore readiness are all unverified. Documentation claims SQLite is deployed, but this is not verified production evidence. F-04 remains an owner decision (WARNING; unresolved). F-05 was BLOCKED at the time of that audit and is now PASS for database runtime verification only (workflow_dispatch run 52754623232 on commit `db986b2fb369d83465aaa25ac3ad436638d7ae69`). F-06 remains BLOCKED. The blockers are recorded at `docs/PHASE_0_5_IMPLEMENTATION_REPORT.md:143-144` and in `docs/PHASE_0_5_F06_PRODUCTION_MIGRATION_READINESS_AUDIT.md`.
- **Required remediation:** Verify the production database engine and version. Run the legacy-data audit on a read-only copy. Obtain a fresh verified backup and complete a restore drill. Complete MySQL/MariaDB runtime verification (F-05). Obtain explicit owner approval before any production action. This audit did not access production. See `docs/MYSQL_MARIADB_DUAL_DATABASE_MIGRATION_ROADMAP.md` and `docs/PHASE_0_5_FINAL_CONSOLIDATED_REVIEW.md`.

#### F-07 — A-2 `GuideAvailability` rule deferred

- **Status:** WARNING
- **Severity:** Phase 2/3 gate
- **Evidence:** `GuideAvailability.is_available` still has `default=True` (`apps/experiences/models.py:55-58`). No guide booking or guided session scheduling service exists in Phase 0.5. The implementation report records the deferral at `docs/PHASE_0_5_IMPLEMENTATION_REPORT.md:17-20`, `:148-149`.
- **Required remediation:** Mandatory before Phase 2/3 guide booking or guided session scheduling: change the default to `False` with a migration, use `get_or_create` with `defaults={"is_available": False}` in both flows, reject missing or false rows, preserve existing true rows, and add tests for all cases. This does not block the Phase 0.5 schema scope under the approved boundary.

#### F-08 — A-1 canonical lock order

- **Status:** PASS
- **Severity:** Info
- **Evidence:** Implemented hooks lock the hold before updating reservation rows and do not lock guide or target rows: `apps/inventory/services.py:227-290`, `:316-338`. No new product factory or `reserve_*` service exists in Phase 0.5. The report records this at `docs/PHASE_0_5_IMPLEMENTATION_REPORT.md:16`, `:147`.
- **Required remediation:** None for Phase 0.5. For Phase 2/3, verify the full order `GuideAvailability → capacity target → InventoryHold` in every new factory and reserve service, with real MySQL concurrency tests.

### 7.2 Final verdict

## ACCEPTED WITH BLOCKERS

**Acceptance status after the 2026-12-30 read-only verification:**

| Finding | Status |
|---|---|
| F-01 | PASS |
| F-02 | PASS (dependency correction applied 2026-12-30; planner order among independent migrations accepted) |
| F-03 | PASS for application/SQLite; MySQL/MariaDB trigger runtime unverified |
| F-04 | BLOCKED — read-only audit found no business dataset; constraint remains legacy-compatible; owner decision open |
| F-05 | BLOCKED — MySQL/MariaDB verification |
| F-06 | BLOCKED — production database readiness |
| F-07 | WARNING — Phase 2/3 gate; A-2 remains applicable |
| F-08 | PASS |

**Reason:** The Phase 0.5 implementation covers the approved shared schema, model constraints, write guards, migration set, transition guard and inventory hooks. The SQLite tests and migration round-trip outputs match the implementation report. Baseline, branch, frozen docs and unrelated files are intact.

It is **not ACCEPTED unconditionally** because:

1. **F-02** dependency deviation resolved; exact §F.2 forward order is still not forced by dependency edges and remains an accepted planner order.
2. **F-04** requires an owner decision and target-data audit for strict legacy reference exclusivity.
3. **F-05** blocks MySQL/MariaDB compatibility claims because no real MySQL/MariaDB tests were run, including the updated F-03 trigger guards.
4. **F-06** blocks production migration until J.15, target audit and backup/approval are complete.
5. **F-07** is mandatory before any Phase 2/3 guide booking or guided session scheduling.

**Post-audit remediation:** Under explicit owner approval, F-01 and F-03 were remediated locally. F-01 is PASS on SQLite. F-03 application guards pass SQLite tests; MySQL trigger runtime stays unverified under F-05. The 2026-12-30 read-only verification re-ran the checks/tests in §6.4, documented the F-02 technical conclusion in §3.1 and prepared the F-04 compatibility evidence and audit queries in §3.2. Under explicit owner approval on 2026-12-30, F-02 dependency correction was applied to `apps/pricing/migrations/0002_pricebook_rule_product_refs.py` only. F-01 and F-03 remediation remain as previously recorded. No other source, migration, test, settings, `.env` or production data was changed. The work is uncommitted and no production action ran. See `docs/PHASE_0_5_F01_F03_REMEDIATION_REPORT.md` and `docs/PHASE_0_5_F02_DEPENDENCY_REMEDIATION_REPORT.md`. Waiting for the next owner approval.
