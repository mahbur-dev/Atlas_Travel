# Atlas Travel — Phase 0.5 Remaining Findings: Owner Decision Report (READ-ONLY)

**Date:** 2026-12-30
**Branch:** `freebuff/phase-0-5`
**HEAD:** `ac3e04331ff4fa3df83c1e02b94bdd34751ada30`
**Baseline:** `main` @ `ac3e04331ff4fa3df83c1e02b94bdd34751ada30`
**Controlling documents:** `docs/MASTER_BOOKING_ARCHITECTURE_CONTRACT_REVISION_4.md`, `docs/REVISION_4_FINAL_TECHNICAL_REVIEW.md`
**Plan baseline:** `docs/PHASE_0_5_IMPLEMENTATION_PREPARATION.md`
**Related audit:** `docs/PHASE_0_5_IMPLEMENTATION_ACCEPTANCE_AUDIT.md`

**Restrictions applied:** read-only analysis. No source, model, migration, test, settings or existing report was changed. No `.env` was read or modified. No database was opened or queried. No production database or production command was accessed. No migration, data-changing command, commit, push, deploy or branch change ran. Existing tracked and untracked files were preserved. Phase 1B, Phase 2 and Phase 3 were not started.

**Status labels used:** `PASS`, `WARNING`, `BLOCKED`.

---

## 1. Summary and recommended owner decisions

| Finding | Status | Decision needed | Recommended owner decision |
|---|---|---|---|
| F-02 — Migration dependency | `WARNING` | Approve the exact dependency correction or accept the current graph | Approve removal of only `('packages','0008_package_is_sample')` from `pricing.0002`; do not add ordering edges; accept the planner order allowed by the remaining dependency graph |
| F-04 — Legacy constraint compatibility | `WARNING` | Choose strict or legacy-compatible constraint policy | Keep the current legacy-compatible `ck_booking_product_reference`; run the read-only audit on a read-only copy; decide on tightening only after audit results |
| F-05 — MySQL/MariaDB verification | `BLOCKED` | Approve a disposable MySQL 8.0.16+ verification run; decide whether MariaDB is in scope | Run the full MySQL verification first; treat MariaDB as unverified and out of scope until a MariaDB-compatible collation/settings and server are approved |
| F-06 — Production readiness | `BLOCKED` | Approve read-only production evidence collection and later maintenance-window preparation | Do not migrate production yet; collect J.15 engine/version evidence, run the legacy audit on a backup copy and complete a restore drill before any production approval |

**Overall:** Phase 0.5 is **not ready for production migration**. F-02 and F-04 are open owner decisions. F-05 and F-06 are blockers. This report does not approve any change.

**Git state at analysis:** branch `freebuff/phase-0-5`, HEAD `ac3e04331ff4fa3df83c1e02b94bdd34751ada30`, 30 working-tree entries (10 modified tracked files, 20 untracked files before this report), no staged changes, no commit, no push. `git diff --check` exited 0. Frozen doc blob hashes remain unchanged:
- Revision 4: `57e5fa7dab5d4331a1f243f18a598584166234f7`
- Addendum: `d786e4b734ed77b8ba91ea0ec7c6f1c261cd2016`

---

## 2. F-02 — Migration dependency

### 2.1 Current evidence [VERIFIED]

File `apps/pricing/migrations/0002_pricebook_rule_product_refs.py` declares:

```python
dependencies = [
    ('experiences', '0002_activity_kind_mode_tax_and_capacity'),
    ('packages', '0008_package_is_sample'),
    ('pricing', '0001_initial'),
    ('transport', '0002_tax_and_capacity_slots'),
]
```

Operations in `pricing.0002`:
1. `AddField` `PriceBookRule.activity` → FK to `experiences.Activity`.
2. `AddField` `PriceBookRule.guide` → FK to `experiences.Guide`.
3. `AddField` `PriceBookRule.transport_service` → FK to `transport.TransportService`.
4. `AddConstraint` `ck_pricebookrule_single_product_fk` → references `package_version`, `activity`, `transport_service`, `guide` on `pricing_pricebookrule`.

`packages.0008_package_is_sample` only adds `Package.is_sample`; it does not create or change `PackageVersion`. It depends on `packages.0007`.

Frozen Revision 4 §F.2 (`docs/MASTER_BOOKING_ARCHITECTURE_CONTRACT_REVISION_4.md:686-696`) lists only `pricing.0001`, `experiences.0002` and `transport.0002` as dependencies of `pricing.0002`. Preparation §5.2 lists the same three. The `packages.0008` dependency is unlisted.

### 2.2 Why `packages.0008` is present

Django's migration autodetector calls `generate_added_constraints()`, which calls `_get_dependencies_for_model()` for `PriceBookRule`. That scan walks every FK on the model, including the existing `package_version` FK to `packages.PackageVersion`. Because Phase 0.5 adds no `packages` migration, the autodetector pins the current `packages` leaf, `packages.0008_package_is_sample`. The new operations do not use any `packages.0008` change.

### 2.3 Safety of removing `packages.0008`

Removing only `('packages','0008_package_is_sample')` from `pricing.0002.dependencies` is safe:

| Referenced table or column | Created by | Available after removal because |
|---|---|---|
| `experiences_activity` (`Activity`) | `experiences.0001_initial` | `pricing.0002` depends on `experiences.0002`, which depends on `experiences.0001` |
| `experiences_guide` (`Guide`) | `experiences.0001_initial` | Same path through `experiences.0002` |
| `transport_transportservice` (`TransportService`) | `transport.0001_initial` | `pricing.0002` depends on `transport.0002`, which depends on `transport.0001` |
| `pricing_pricebookrule.package_version_id` | `pricing.0001_initial` | `pricing.0002` depends on `pricing.0001` |
| `packages_packageversion` (`PackageVersion`) | `packages.0001_initial` | `pricing.0001` depends on `packages.0001`; `packages_packageversion` is created at `apps/packages/migrations/0001_initial.py:205` |
| `pricing_pricebookrule` table | `pricing.0001_initial` | `pricing.0002` depends on `pricing.0001` |

No operation in `pricing.0002` reads, writes or alters a table or column added by `packages.0002`–`packages.0008`. The `ck_pricebookrule_single_product_fk` constraint only needs `package_version_id` to exist; it does not need a `packages.0008` schema change.

### 2.4 Complete migration graph check [VERIFIED]

All 49 application migration files were parsed for declared dependencies. No application dependency target is missing. The only unresolved token is the framework `auth` migration, which is expected. No cycle exists in the current graph, after removing `packages.0008`, or after adding the proposed ordering edges.

Phase 0.5 actual dependencies:

| Migration | Declared dependencies |
|---|---|
| `experiences.0002` | `experiences.0001` |
| `transport.0002` | `transport.0001` |
| `pricing.0002` | `experiences.0002`, `packages.0008`, `pricing.0001`, `transport.0002` |
| `inventory.0003` | `bookings.0004`, `experiences.0002`, `inventory.0002`, `transport.0002` |
| `inventory.0004` | `inventory.0003` |
| `bookings.0005` | `bookings.0004`, `experiences.0002`, `packages.0008`, `quotes.0002`, `transport.0002` |

Key transitive facts:
- `pricing.0001` → `agencies.0001`, `packages.0001`, user.
- `packages.0001` → `destinations.0001`, `experiences.0001`.
- `packages.0002` → `experiences.0001`, `hotels.0001`, `packages.0001`, `pricing.0001`, `transport.0001`, user.
- `bookings.0004` → `bookings.0003` → `bookings.0002` → `bookings.0001`; `bookings.0001` needs `packages.0002`, `pricing.0001`, `quotes.0001`, `hotels.0001`, `agencies.0001`.
- `inventory.0002` → `inventory.0001`; `inventory.0001` needs `bookings.0001`, `packages.0002`, `hotels.0001`, `agencies.0001`.
- `pricing.0002`, `inventory.0003` and `bookings.0005` have no dependency between each other except through shared ancestors.
- `pricing.0002` does not currently depend on `inventory`; `bookings.0005` does not currently depend on `inventory`.
- `inventory.0003` does not currently depend on `pricing.0002`; `bookings.0005` does not currently depend on `pricing.0002`.

Actual planner order observed in the earlier acceptance audit via `showmigrations --plan`:
`transport.0002 → experiences.0002 → bookings.0005 → inventory.0003 → inventory.0004 → pricing.0002`.

Revision 4 §F.2 forward order:
`experiences.0002 → transport.0002 → pricing.0002 → inventory.0003 → inventory.0004 → bookings.0005` (with `inventory.0004` added by the Addendum after `inventory.0003`).

The actual graph differs because it has no edges requiring `pricing.0002` before `inventory.0003` or `bookings.0005`, and no edge requiring `inventory.0004` before `bookings.0005`.

### 2.5 Adding dependency edges to force Revision 4 order

Minimal edges to force the Revision 4 forward order:
1. `inventory.0003` depends on `pricing.0002`.
2. `bookings.0005` depends on `inventory.0004`.

Result: **no cycle**, but **unnecessary coupling**:
- `inventory.0003` only creates `CapacityReservation` and a metadata-only `RoomReservation.source` choices change; it does not use `PriceBookRule` or any pricing table.
- `bookings.0005` only changes `bookings_booking` and `bookings_pricesnapshot`; it does not use `CapacityReservation` or the inventory triggers.
- The edges would also require a dependency table deviation from Revision 4 §F.2, which lists neither edge.
- The edges would add unrelated failure coupling: a problem in pricing would block inventory, and a problem in inventory would block bookings.

Removing `packages.0008` alone does not force any order among `pricing.0002`, `inventory.0003` and `bookings.0005`; the planner may still choose any valid order after `experiences.0002` and `transport.0002`. That is safe because their operations touch disjoint tables and all required ancestors are already satisfied.

### 2.6 Recommended option and consequences

**Recommended option (Option A):** remove only `('packages','0008_package_is_sample')` from `pricing.0002.dependencies`. Do not add ordering edges. Record explicit owner acceptance that the planner order among independent Phase 0.5 migrations may differ from the table order in Revision 4 §F.2.

Consequences:
- `pricing.0002` then declares exactly the three dependencies in Revision 4 §F.2 and Preparation §5.2.
- No operation, schema, constraint or table changes.
- No cycle; all referenced tables remain available through remaining dependencies.
- Database end state is identical regardless of relative planner order.
- Required checks after the approved edit: `manage.py makemigrations --check --dry-run`; disposable forward/reverse migration round-trip on SQLite; and the same on MySQL 8.0.16+ under F-05. The existing reverse test reverses `bookings`, `inventory`, `pricing`, `transport`, `experiences` and should still pass because no reverse dependency changes.
- If the owner instead requires the literal Revision 4 forward order, Option B adds the two edges in §2.5. That option has no cycle but adds cross-app coupling and requires owner approval for a dependency-table deviation plus full migration re-verification.

**Status:** `WARNING` until the owner approves and applies the chosen option. Current migration files were not modified.

---

## 3. F-04 — Legacy constraint compatibility

### 3.1 Current constraint and comparison [VERIFIED]

Current `ck_booking_product_reference` is at `apps/bookings/models.py:133-163` and `apps/bookings/migrations/0005_product_refs_quantity_and_constraints.py:79`. It has seven OR branches:

| `product_type` | `is_custom` | Required by constraint | Must be null by constraint | Not constrained here |
|---|---|---|---|---|
| `PACKAGE` | `False` | `package_version` | `quote`, four new product FKs | `hotel`, `departure`, date fields |
| `PACKAGE` | `True` | `quote` | `package_version`, four new product FKs | `hotel`, `departure`, date fields |
| `HOTEL` | either | none | `package_version`, four new product FKs | `hotel`, `quote`, `is_custom`, `departure`, date fields |
| `ACTIVITY` / `EXCURSION` | any | `activity` | `package_version`, `quote`, other new product FKs | `hotel`, dates, `product_kind` cross-table |
| `EXPERIENCE` | any | `experience_session` | `package_version`, `quote`, other new product FKs | `hotel`, dates |
| `TRANSFER` | any | `transport_service` | `package_version`, `quote`, other new product FKs | `hotel`, dates |
| `GUIDE` | any | `guide` | `package_version`, `quote`, other new product FKs | `hotel`, dates |

It is combined with `ck_booking_quantity_one_for_legacy` (`product_type not in PACKAGE/HOTEL OR quantity = 1`) and `ck_booking_quantity_positive` (`quantity >= 1`).

**Comparison with Revision 4 §B.2 (`docs/MASTER_BOOKING_ARCHITECTURE_CONTRACT_REVISION_4.md:274-310`):**

| Revision 4 §B.2 rule | Current behaviour | Gap |
|---|---|---|
| Valid combinations "all other product FKs null" | New product FKs are exclusive | No gap for the four new FKs |
| HOTEL requires `hotel` | Not required by DB constraint or `Booking.clean()` | Gap 1 |
| HOTEL has `quote` null | Allowed | Gap 2 |
| HOTEL has `is_custom=False` implied | `is_custom=True` allowed | Gap 3 |
| PACKAGE has `hotel` null | Allowed | Gap 4 |
| Dates from departure/quote; date field rules | `Booking.clean()` checks hotel stay dates and new-product dates; DB has separate date constraints | Application-only for some combinations |
| `product_kind` match for ACTIVITY/EXCURSION | `Booking.clean()` only; cross-table | Application-only by design |

**Comparison with Preparation §5.2:** the current constraint matches Preparation §5.2 exactly. Preparation §5.2 explicitly notes that `departure`, `hotel`, `is_custom` and date fields are not constrained for legacy rows beyond existing constraints, and that `product_kind` is application-validated. The current constraint is therefore deliberately legacy-compatible, not a regression from the approved plan.

### 3.2 Legacy compatibility risk

The old `ck_booking_version_consistency` allowed legacy rows that the strict Revision 4 §B.2 condition would reject, including:
- HOTEL row with `hotel` null.
- HOTEL row with `quote` set or `is_custom=True`.
- PACKAGE row with `hotel` set.
- Existing rows with `package_version`/`quote` combinations that passed the old constraint but fail the stricter combinations.

Tightening the existing Phase 0.5 migration is unsafe without a target audit:
- SQLite rebuilds `bookings_booking` during constraint DDL; a violating row fails the migration.
- MySQL 8 `AddConstraint` DDL is non-transactional; a violation fails and can leave a partial schema.
- Existing factories currently create valid rows: `create_hotel_booking` sets `product_type=HOTEL` without `quote`/`is_custom`; `create_package_booking` sets `PACKAGE`, non-custom, `package_version`; `create_quote_booking` sets `PACKAGE`, `is_custom=True`, `quote` (`apps/bookings/services.py:173`, `:246`, `:347`, `:423`, `:494-503`). The risk is historical rows, not the current factories.

Do not change `ck_booking_product_reference` in this task. Audit first, then decide.

### 3.3 Exact read-only audit SQL (already prepared in the acceptance audit)

Run on a read-only copy, read replica or staging clone with a read-only account. These are `SELECT` statements only. Do not run against production from this task.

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

### 3.4 Equivalent read-only Django ORM queries (already prepared in the acceptance audit)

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

### 3.5 What each query proves and when owner review is required

| Query | What it proves | Results that require owner review |
|---|---|---|
| 1 — Grouped counts | Shows every existing `product_type` + FK/flag combination and row volume. Confirms that existing rows use only expected combinations and that no unexpected product type exists. | Any group with `product_type` outside `PACKAGE`/`HOTEL`; any PACKAGE group with `hotel_id` non-null or missing required `package_version`/`quote`; any HOTEL group with `hotel_id` null, `quote_id` non-null, `is_custom=1` or `package_version_id` non-null. Also any unexpectedly large row count needs a performance/sampling decision. |
| 2 — Null/flag summary | Gives a compact view of null presence and flags per product type. Helps distinguish legacy rows from new-product rows and confirms boolean/null assumptions. | Any row with a new-product `product_type`; any NEW-type row with missing product FK; any HOTEL or PACKAGE row matching a strict gap; any non-zero count that does not match the legacy-compatible expectation. |
| 3 — Strict violation counts | Directly counts each strict Revision 4 §B.2 gap and any row that would fail a tightened constraint. | Any non-zero count. The owner must decide between keeping the legacy-compatible constraint, approving data correction/archival with a backup, or recording an explicit waiver. Do not tighten the migration while any count is non-zero. |
| 4 — Row detail | Identifies the exact rows behind the violation counts so the owner can review each business case. | Any returned row. Do not update or delete these rows without explicit owner approval and a verified backup. |

Interpretation:
- All strict violation counts zero and no unexpected product type: the owner may later approve a separate migration that adds a stricter constraint, after F-05/F-06 checks. Keep the existing `bookings.0005` migration unchanged in this task.
- Any non-zero violation: the owner must choose either (a) keep the current legacy-compatible constraint and record a documented waiver for strict §B.2, or (b) approve data cleanup and a later strict migration. Option (b) needs a backup, a cleanup plan and the same verification on SQLite and MySQL.
- The SQL and ORM queries use baseline columns only. They can run before `bookings.0005` exists. Do not run them against production from this task.

**Recommended owner decision:** retain the current legacy-compatible constraint for Phase 0.5. Authorize the read-only audit on a restorable copy. Revisit strictness in a separate owner-approved change only if the audit returns zero violations or the owner approves cleanup/waiver.

**Status:** `WARNING`. Constraint not changed; audit not executed; production not accessed.

---

## 4. F-05 — MySQL and MariaDB verification

### 4.1 Tests that remain skipped on SQLite

The 2026-12-30 verification subset produced **37 skipped tests**:

**A. `mysql_only` concurrency tests inside the verified subset (7):**
- `tests/test_inventory.py:172` — `test_concurrent_reservations_cannot_oversell`
- `tests/test_inventory.py:249` — `test_concurrent_confirmation_cannot_double_consume`
- `tests/test_booking_vouchers.py:130` — `test_concurrent_voucher_issuance`
- `tests/test_agency_credit_ledger.py:218` — `test_two_concurrent_bookings_cannot_both_pass_the_limit`
- `tests/test_agency_credit_ledger.py:778` — `test_a_limit_change_cannot_race_a_booking_into_an_over_limit_state`
- `tests/test_agency_credit_ledger.py:831` — `test_concurrent_limit_changes_serialise_and_chain_the_audit`
- `tests/test_agency_credit_ledger.py:924` — `test_only_one_concurrent_reversal_posts`

**B. `requires_mysql` raw-SQL trigger tests in `tests/test_db_immutability.py` (30):**
- `test_all_expected_triggers_exist` (`:60`)
- `test_raw_update_of_published_version_is_refused` (`:95`)
- `test_raw_update_of_published_tax_and_capacity_is_refused` (`:107`)
- `test_raw_delete_of_published_version_is_refused` (`:119`)
- `test_raw_sql_cannot_publish_without_the_publish_marker` (`:126`)
- `test_raw_sql_cannot_unpublish_a_published_version` (`:137`)
- `test_raw_insert_of_child_into_published_version_is_refused` (`:148`)
- `test_raw_update_of_published_child_is_refused` (`:162`)
- `test_raw_delete_of_published_child_is_refused` (`:172`)
- `test_raw_update_of_published_cost_sheet_is_refused` (`:179`)
- `test_raw_update_of_published_cost_component_is_refused` (`:189`)
- `test_raw_update_of_published_pricing_is_refused` (`:202`)
- `test_raw_update_of_published_package_content_is_refused` (`:213`)
- `test_raw_update_of_package_bengali_content_is_refused` (`:222`)
- `test_merchandising_flags_stay_writable` (`:231`)
- `test_raw_delete_of_published_package_is_refused` (`:240`)
- `test_raw_destination_set_change_is_refused` (`:246`)
- `test_raw_destination_removal_is_refused` (`:257`)
- `test_archiving_a_published_version_is_allowed` (`:268`)
- `test_drafts_stay_fully_editable_with_raw_sql` (`:277`)
- `test_a_new_version_is_writable_until_it_is_published` (`:295`)
- `test_publication_still_works_through_publish` (`:318`)
- `test_historical_booking_snapshot_survives_a_blocked_sql_edit` (`:330`)
- `test_departure_capacity_remains_operational` (`:357`)
- `test_raw_archived_version_content_update_is_refused` (`:383`)
- `test_raw_archived_version_cannot_be_unarchived_or_republished` (`:396`)
- `test_raw_delete_of_archived_version_is_refused` (`:413`)
- `test_raw_child_writes_are_refused_for_an_archived_version` (`:421`)
- `test_raw_archived_cost_sheet_components_and_pricing_are_frozen` (`:443`)
- `test_raw_archived_departures_and_merchandising_stay_writable` (`:478`)

**C. Additional `mysql_only` tests in the repository but outside the verified subset (7):**
- `tests/test_api_idempotency_scope.py:163` — `test_concurrent_same_resource_requests_create_one_payment`
- `tests/test_api_idempotency_scope.py:197` — `test_concurrent_requests_for_different_bookings_do_not_cross_replay`
- `tests/test_api_refresh_concurrency.py:34` — `test_one_concurrent_refresh_wins_and_every_replay_is_refused`
- `tests/test_form_idempotency.py:312` — `test_concurrent_package_submits_create_one_booking`
- `tests/test_payment_refund_concurrency.py:127` — `test_concurrent_full_refunds_never_exceed_the_balance`
- `tests/test_payment_refund_concurrency.py:169` — `test_payment_and_refund_concurrency_do_not_deadlock`
- `tests/test_quote_concurrency.py:121` — `test_two_threads_accepting_the_same_quote_create_one_booking`

**Total MySQL-dependent tests in the repository:** 14 `mysql_only` + 30 `requires_mysql` = **44**. A full SQLite suite skips all 44. The earlier verification subset skipped 37 of them.

**Phase 0.5 gap note:** no existing Phase 0.5 test exercises the new `inventory.0004` MySQL triggers, the new MySQL check constraints or capacity row locks. `tests/test_phase05_models.py` and `tests/test_phase05_inventory.py` test Python/Model guards on SQLite. `tests/test_phase05_migrations.py` hard-codes `DJANGO_DB_ENGINE=sqlite` in its subprocess helper, so it does not test MySQL migration execution. New MySQL checks are required under F-05; do not infer them from the SQLite pass.

### 4.2 Minimum compatible versions and test environment

**MySQL:**
- **MySQL 8.0.16 or later.** Django minimum is 8.0.11, but MySQL 8.0.11–8.0.15 silently ignores `CHECK` constraints; this contract requires enforced check constraints. Use InnoDB, `utf8mb4`, collation `utf8mb4_0900_ai_ci`, isolation level `READ COMMITTED`, strict SQL mode as configured in `atlas/settings.py:196-212`, PyMySQL 1.2.4.
- The database user needs `CREATE TRIGGER` and `DROP TRIGGER` (and normal DDL/DML on the disposable databases).
- Use a disposable MySQL server/database or a disposable container. Never point the test environment at production.

**MariaDB:**
- **MariaDB 10.6 or later** for the required feature set: `select_for_update(skip_locked=True)` is available only from MariaDB 10.6; check constraints exist from 10.2.1; Django's minimum is 10.5, which is not sufficient for `skip_locked`.
- The current test collation `utf8mb4_0900_ai_ci` is MySQL 8 only and fails on MariaDB. MariaDB needs a MariaDB-supported collation (for example `utf8mb4_unicode_ci`) and test database name. `atlas/settings.py` has no MariaDB collation override, so a later approved task must add a controlled override or a temporary approved settings module. Do not edit settings in this read-only task.
- MariaDB is not a configured engine branch and is marked **unverified**. Do not claim MariaDB support until a real server run passes.

**Required environment variables (placeholders; supply real disposable credentials at run time, never store secrets in this report):**
- `DJANGO_ENV=test`
- `ATLAS_SKIP_DOTENV=1`
- `DJANGO_DB_ENGINE=mysql`
- `MYSQL_HOST=<disposable-host>`
- `MYSQL_PORT=<port>`
- `MYSQL_DATABASE=<disposable-verify-db>`
- `MYSQL_USER=<test-user>`
- `MYSQL_PASSWORD=<test-password>`
- `MYSQL_TEST_DATABASE=<disposable-test-db>`
- Python 3.12.3, Django 5.2.19, PyMySQL 1.2.4, `requirements.txt` installed in a disposable virtual environment.

### 4.3 Exact checks required for a later approved MySQL/MariaDB run

**Step 1 — confirm server and Django feature flags (read-only):**
```bash
mysql --host="$MYSQL_HOST" --port="$MYSQL_PORT" --user="$MYSQL_USER" -p \
  -e "SELECT VERSION(), @@version_comment, @@collation_server, @@transaction_isolation, @@sql_mode;"
```
Confirm `VERSION()` is `8.0.16+` for MySQL, or `10.6+` for MariaDB, and that `CHECK` constraints are supported (`supports_table_check_constraints` is true in Django's MySQL backend).
```bash
DJANGO_ENV=test ATLAS_SKIP_DOTENV=1 DJANGO_DB_ENGINE=mysql \
MYSQL_HOST=... MYSQL_PORT=... MYSQL_DATABASE=... MYSQL_USER=... MYSQL_PASSWORD=... \
python manage.py check
DJANGO_ENV=test ATLAS_SKIP_DOTENV=1 DJANGO_DB_ENGINE=mysql \
MYSQL_HOST=... MYSQL_PORT=... MYSQL_DATABASE=... MYSQL_USER=... MYSQL_PASSWORD=... \
python manage.py makemigrations --check --dry-run
```

**Step 2 — forward migration on a fresh disposable database:**
```bash
DJANGO_ENV=test ATLAS_SKIP_DOTENV=1 DJANGO_DB_ENGINE=mysql \
MYSQL_HOST=... MYSQL_PORT=... MYSQL_DATABASE=... MYSQL_USER=... MYSQL_PASSWORD=... \
python manage.py migrate --noinput
```
Verify:
- all migrations apply from empty schema through the six Phase 0.5 migrations;
- `django_migrations` contains the six Phase 0.5 rows;
- `information_schema.triggers` contains `trg_inventory_capres_before_insert` and `trg_inventory_capres_before_update` on `inventory_capacityreservation`;
- `information_schema.check_constraints` / `table_constraints` contains `ck_booking_product_reference`, `ck_booking_quantity_positive`, `ck_booking_quantity_one_for_legacy`, `ck_pricebookrule_single_product_fk`, `ck_capres_target_matches_product`, `ck_capres_quantity_positive`, `ck_capres_guide_time_range`, `ck_capres_marker_matches_status`, and the legacy constraint was removed;
- `SHOW CREATE TABLE inventory_capacityreservation` and `SHOW CREATE TABLE bookings_booking` match the model constraints;
- trigger privileges work and no migration error occurs.

**Step 3 — reverse migration on the same disposable database (before any new-product data exists):**
```bash
python manage.py migrate bookings 0004_booking_state_constraints --noinput
python manage.py migrate inventory 0002_roomreservation_allotment_rooms_and_more --noinput
python manage.py migrate pricing 0001_initial --noinput
python manage.py migrate transport 0001_initial --noinput
python manage.py migrate experiences 0001_initial --noinput
```
Verify:
- the reverse order completes without error;
- `inventory.0004` drops both triggers before `inventory.0003` drops the table;
- `bookings_booking` restores `ck_booking_version_consistency`, and the new Phase 0.5 constraints and columns are gone;
- `pricing_pricebookrule` drops the three product FKs and `ck_pricebookrule_single_product_fk`;
- `experiences` and `transport` Phase 0.5 tables/columns are gone;
- rerun `python manage.py migrate --noinput` and confirm forward succeeds again.
- Capture exit codes and full outputs. Do not reverse after any new-product data exists.

**Step 4 — run the existing MySQL test suites:**
```bash
DJANGO_ENV=test ATLAS_SKIP_DOTENV=1 DJANGO_DB_ENGINE=mysql \
MYSQL_HOST=... MYSQL_PORT=... MYSQL_DATABASE=... MYSQL_USER=... MYSQL_PASSWORD=... \
MYSQL_TEST_DATABASE=... \
pytest tests/test_phase05_models.py tests/test_phase05_inventory.py \
  tests/test_phase05_migrations.py tests/test_bookings.py tests/test_inventory.py \
  tests/test_booking_transitions.py tests/test_pricing.py tests/test_pricing_precedence.py \
  tests/test_booking_vouchers.py tests/test_db_immutability.py \
  tests/test_api_bookings.py tests/test_api_contract.py tests/test_finance.py \
  tests/test_agency_credit_ledger.py tests/test_api_quotes.py tests/test_payments.py -q
```
Also run the seven additional `mysql_only` files listed in §4.1(C) to remove their SQLite skips:
`tests/test_api_idempotency_scope.py`, `tests/test_api_refresh_concurrency.py`, `tests/test_form_idempotency.py`, `tests/test_payment_refund_concurrency.py`, `tests/test_quote_concurrency.py`.
Record exact passed/failed/skipped counts. The `requires_mysql` tests in `tests/test_db_immutability.py` must run, not skip.

**Step 5 — new Phase 0.5 MySQL trigger and raw-SQL checks (not present today; add only in a later approved task):**
Use raw SQL through a separate PyMySQL connection so the ORM guards are bypassed. Confirm:
1. `trg_inventory_capres_before_insert` rejects a raw `INSERT` into `inventory_capacityreservation` when `hold_id` or `booking_id` is NULL (SQLSTATE `45000`, MySQL error 1644).
2. The same trigger rejects a raw `INSERT` when the hold's `booking_id` is NULL or differs from `NEW.booking_id`.
3. `trg_inventory_capres_before_update` rejects a raw `UPDATE` that changes `booking_id` or `hold_id` to a mismatched hold/booking.
4. The update trigger rejects any change to a `RELEASED` row (`OLD.status = 'RELEASED'`).
5. The update trigger rejects changes to `hold_id`, `booking_id`, `product_type`, `quantity`, target FKs, `start_time` or `end_time`.
6. The update trigger rejects `CONSUMED` → any status other than `CONSUMED` or `RELEASED`.
7. Legal raw writes are accepted: valid `ACTIVE` insert with matching hold/booking; `ACTIVE → CONSUMED`; `ACTIVE → RELEASED` with `active_marker = NULL`; legal `CONSUMED → RELEASED`; repeated `RELEASED` rows with `active_marker = NULL`.
8. `ck_capres_marker_matches_status`, `ck_capres_target_matches_product`, `ck_capres_quantity_positive`, `ck_capres_guide_time_range` reject invalid raw rows.
9. `ck_booking_product_reference` and the quantity constraints reject invalid raw rows on MySQL, including legacy PACKAGE/HOTEL quantity 2 and wrong/multiple product FKs.
10. `ck_pricebookrule_single_product_fk` rejects two product FKs and accepts zero or one.

**Step 6 — row-lock and concurrency checks:**
Run two real database sessions/threads against MySQL (and MariaDB if in scope):
1. Last activity slot: two concurrent bookings/reservations for one remaining unit — one succeeds, one is refused with the domain error; no oversell; verify row locks are used (`SELECT ... FOR UPDATE`), not database-wide locking.
2. Last transfer seat: same one-success/one-refusal check.
3. Same guide/date overlapping time window: one success, one refusal; verify deterministic lock order `GuideAvailability` → capacity target → `InventoryHold`.
4. Hold-expiry sweep concurrent with booking creation: no deadlock, no orphan capacity reservation, no expired hold consumed.
5. Same idempotency key concurrent double submit: one booking, one replay/conflict; no duplicate reservation.
6. `select_for_update(skip_locked=True)` on expired holds: skips locked rows and releases the rest on MySQL 8.0+ / MariaDB 10.6+.
7. Transaction rollback after a forced failure: no Booking, hold, reservation or snapshot remains; coupon/credit rollback is clean.
8. Verify `NULL` sentinel unique behaviour on MySQL/MariaDB: repeated `RELEASED` rows allowed; two `ACTIVE`/`CONSUMED` rows for the same booking + target rejected.

**Status:** `BLOCKED`. No MySQL or MariaDB server is available in the analysis environment; `command -v mysql mariadb mysqld mariadbd docker podman` found none. No MySQL/MariaDB claim is made.

---

## 5. F-06 — Production readiness

### 5.1 Evidence required to establish the actual production database engine and version

Collect this evidence only under a later explicit approval; do not run production commands from this task.

1. **Production configuration evidence:** operator confirmation of the production `DJANGO_DB_ENGINE` branch (`sqlite` or `mysql`) and database host/name. Do not read or paste `.env` secrets or keys into reports.
2. **Production database session evidence** (read-only account or approved read-only replica):
   - Django: `connection.vendor`, `connection.display_name`, `connection.Database` server version.
   - SQLite: `SELECT sqlite_version();` and `PRAGMA journal_mode;`, `PRAGMA foreign_keys;`.
   - MySQL/MariaDB: `SELECT VERSION(), @@version_comment, @@collation_server, @@transaction_isolation, @@sql_mode;`, `SELECT @@innodb_version;` where relevant, `SHOW GRANTS FOR CURRENT_USER();` read-only, and `SHOW VARIABLES LIKE 'have_innodb';` or equivalent InnoDB confirmation.
3. **Schema state evidence:** applied migrations from `django_migrations` or `manage.py showmigrations --plan`; count of tables; row counts for `bookings_booking`, `bookings_pricesnapshot`, `pricing_pricebookrule`, `inventory_inventoryhold`, `inventory_roomreservation`.
4. **Data state evidence:** `SELECT product_type, COUNT(*) FROM bookings_booking GROUP BY product_type;`, and the F-04 read-only audit queries in §3.3 on a restorable copy.
5. **Operational state evidence:** database file size (SQLite) or database/table sizes (MySQL), free disk space, backup location and last successful backup timestamp, application deployment revision, maintenance-window availability, and database user privileges (including `CREATE TRIGGER`/`DROP TRIGGER` for MySQL).
6. **Evidence record:** store command outputs, server version strings, timestamps and operator names in the later approved report. This report records none because no production access ran.

### 5.2 Required backup, migration preflight, legacy-data audit and rollback checks

**Backup (required before any migration):**
- SQLite: `python scripts/sqlite_backup.py --keep 30`, verify the backup with `scripts/sqlite_restore.py` into a scratch path, keep the old live file untouched, copy the backup off the server, and record SHA-256 checksum and size.
- MySQL: `mysqldump --single-transaction --routines --triggers --default-character-set=utf8mb4 ... > backup-atlas-YYYY-MM-DD.sql`; verify restore into a scratch database and run the schema/checksum verification; store off-server and record checksum.
- Media and private documents: back up `media/` and `private_media/`; protect customer documents and keep the copy off the server.
- Restoration is the rollback baseline. A backup that has not been restore-tested is not sufficient evidence.

**Migration preflight:**
- Confirm production engine/version satisfies the chosen target: SQLite as configured, or MySQL 8.0.16+ if MySQL. MariaDB is not approved unless separately verified.
- Run `manage.py check` and `manage.py makemigrations --check --dry-run` in the approved production-like environment; expect 0 issues and no changes.
- Run `manage.py showmigrations --plan` and compare the pending list with the six Phase 0.5 migrations.
- Confirm no conflicting manual schema changes, no pending unrelated migrations, and sufficient disk space for SQLite rebuild or MySQL DDL.
- For MySQL: confirm InnoDB, `utf8mb4`, `utf8mb4_0900_ai_ci`, strict SQL mode, transaction isolation, trigger privileges and non-transactional DDL awareness.
- Apply the approved forward/reverse round-trip on a disposable database with the same engine/version first; record exit codes and outputs.
- Schedule a maintenance window, stop application writes during migration, and keep the previous application and database backup ready for rollback.

**Legacy-data audit (read-only, before migration):**
- Run §3.3 queries 1–4 on a read-only copy or read replica.
- Confirm the F-04 expected results; any non-zero strict violation count or unexpected product type is a stop condition requiring owner review.
- Confirm old constraint compatibility: existing PACKAGE/HOTEL rows satisfy the old constraint and the new legacy-compatible constraint; verify new product FK columns do not exist yet or, in a copy with the migration applied, are all NULL on legacy rows.
- Check row counts in `bookings_booking`, `bookings_pricesnapshot` and `pricing_pricebookrule` before and after migration on the disposable copy.

**Rollback checks:**
- Before any new-product data exists, test the reverse order on a disposable copy: `bookings.0005` → `inventory.0004_capacity_reservation_triggers` → `inventory.0003_capacity_reservation` → `pricing.0002` → `transport.0002` → `experiences.0002` (or the equivalent `migrate` targets used in §4.3 Step 3). Confirm old constraint and schema restored and triggers dropped.
- For MySQL, accept that DDL is non-transactional. A failure between `RemoveConstraint` and `AddConstraint` can leave a partial schema; the rollback plan must include manual DDL inspection/repair, restore from the verified backup, and owner approval for any manual repair.
- After any new-product Booking, PriceSnapshot with new FK, CapacityReservation, slot/session or new-product PriceBookRule exists, reverse is **BLOCKED / unsafe**:
  - `bookings.0005` reverse fails on restored `ck_booking_version_consistency` for new-type bookings and loses new product FKs/quantity;
  - `inventory.0003` reverse drops capacity rows and must happen before reversing `experiences.0002`/`transport.0002`;
  - `pricing.0002` reverse makes new-product rules global and changes pricing;
  - `experiences.0002`/`transport.0002` reverse drops slots/sessions and loses data.
- Manual cleanup (archive/delete rows) is destructive and needs explicit owner approval plus a verified backup.
- Record the rollback decision matrix and the operator who approved it before starting the migration.

### 5.3 Recommended owner decision

Keep production migration **BLOCKED**. Approve only a later read-only evidence task for J.15: production engine/version, migration state, row counts and F-04 audit on a read-only copy. After F-05 passes on disposable MySQL 8.0.16+ and F-02/F-04 decisions are recorded, prepare a separate production change plan with backup, restore drill, maintenance window, migration preflight and rollback owner approval. Do not access production from this task.

**Status:** `BLOCKED`.

---

## 6. Exact commands for a later approved verification

These commands are **not executed** in this task. They are a plan for a later approved run. Use disposable databases and disposable test credentials. Do not run them against production. Do not store passwords in this report or in git.

### 6.1 F-02 after owner approval to edit `pricing.0002`

```bash
# In an approved implementation task, remove only:
#   ('packages', '0008_package_is_sample')
# from apps/pricing/migrations/0002_pricebook_rule_product_refs.py
DJANGO_ENV=test ATLAS_SKIP_DOTENV=1 DJANGO_DB_ENGINE=sqlite \
DJANGO_DB_PATH=/tmp/atlas-phase05-f02.sqlite3 \
python manage.py check
DJANGO_ENV=test ATLAS_SKIP_DOTENV=1 DJANGO_DB_ENGINE=sqlite \
DJANGO_DB_PATH=/tmp/atlas-phase05-f02.sqlite3 \
python manage.py makemigrations --check --dry-run
DJANGO_ENV=test ATLAS_SKIP_DOTENV=1 DJANGO_DB_ENGINE=sqlite \
DJANGO_DB_PATH=/tmp/atlas-phase05-f02.sqlite3 \
python manage.py showmigrations --plan
pytest tests/test_phase05_migrations.py -q
```
Expected: no changes detected, no cycle, migration dependencies match Revision 4 §F.2, and forward/reverse round-trip passes. Then rerun the §4.3 MySQL checks.

### 6.2 F-04 read-only audit on a restorable copy (not production)

Use the SQL in §3.3 or the ORM in §3.4. For example, on a read-only copy:
```bash
sqlite3 /path/to/read-only-copy.sqlite3 "SELECT ...;"   # paste §3.3 SELECT 1-4
```
or, for a read-only MySQL replica/copy:
```bash
mysql --host=<read-only-host> --user=<read-only-user> -p <copy-db> < audit-f04.sql
```
Using Django ORM on a read-only copy:
```bash
DJANGO_ENV=test ATLAS_SKIP_DOTENV=1 DJANGO_DB_ENGINE=sqlite \
DJANGO_DB_PATH=/path/to/read-only-copy.sqlite3 \
python manage.py shell -c "from apps.bookings.models import Booking; ..."
```
The ORM must run in a read-only context. Do not run these commands against production from this task. Record exact counts and row IDs; apply the interpretation in §3.5.

### 6.3 F-05 MySQL/MariaDB verification

Follow §4.3 Steps 1–6. Use disposable databases named for verification, for example:
```bash
export DJANGO_ENV=test
export ATLAS_SKIP_DOTENV=1
export DJANGO_DB_ENGINE=mysql
export MYSQL_HOST=<disposable-host>
export MYSQL_PORT=<port>
export MYSQL_DATABASE=atlas_phase05_verify_YYYYMMDD
export MYSQL_TEST_DATABASE=atlas_phase05_test_YYYYMMDD
export MYSQL_USER=<test-user>
export MYSQL_PASSWORD=<test-password>
```
Before creating the disposable databases, confirm the host is not production and take a server snapshot or exclusions. For MariaDB, use a separate MariaDB 10.6+ server and an approved MariaDB collation/settings mechanism; the current settings only configure `utf8mb4_0900_ai_ci`, which MariaDB does not support. Do not modify settings in this read-only task.

### 6.4 F-06 production evidence collection (later approved, read-only)

On the approved production environment or a read-only replica, collect only read-only evidence:
```bash
# Confirm the configured engine without printing secrets.
DJANGO_ENV=production ATLAS_SKIP_DOTENV=1 python manage.py shell -c \
"from django.db import connection; print(connection.vendor); print(connection.display_name)"
```
For SQLite, on the production database file via a read-only connection: `SELECT sqlite_version();` and `PRAGMA journal_mode;`.
For MySQL: `SELECT VERSION(), @@version_comment, @@collation_server, @@transaction_isolation, @@sql_mode;`.
Then capture `python manage.py showmigrations --plan`, table/row counts, the §3.3 audit on a restorable read-only copy, backup checksum and restore-drill result. Do not run `manage.py migrate` on production from this report. Do not read or paste `.env` secrets.

---

## 7. Risks and impact summary

| Finding | Risk if left open | Impact | Mitigation / owner action |
|---|---|---|---|
| F-02 | Low: unlisted conservative dependency and planner-order deviation | No cycle and no schema impact; audit traceability differs from frozen §F.2 | Approve Option A dependency removal; or approve Option B edges with full re-verification |
| F-04 | Medium: strict §B.2 not fully enforced; possible legacy rows that fail a later tightening | Constraint accepts HOTEL missing `hotel`, HOTEL with `quote`/`is_custom`, PACKAGE with `hotel`; tightening without audit could fail migration | Keep legacy-compatible constraint; run read-only audit; owner decides strictness/cleanup/waiver |
| F-05 | High: no real MySQL/MariaDB runtime evidence | Trigger, check-constraint, migration-DDL and row-lock behavior on the target engine are unproven | Run disposable MySQL 8.0.16+ forward/reverse, trigger, raw-SQL and concurrency checks; treat MariaDB as unverified |
| F-06 | High: production engine/version and legacy data state unverified | Migration could fail, leave partial MySQL DDL or affect legacy rows | Collect J.15 evidence, restore-tested backup, read-only legacy audit, migration preflight, rollback plan and owner approval |

---

## 8. PASS / WARNING / BLOCKED status and final recommendation

| Item | Status | Reason |
|---|---|---|
| F-02 — Migration dependency | `WARNING` | `packages.0008` extra dependency is not necessary; removing it is safe; correction not applied; owner decision open |
| F-04 — Legacy constraint compatibility | `WARNING` | Constraint matches Preparation §5.2 and is legacy-compatible, but strict Revision 4 §B.2 gaps remain; target audit not run; owner decision open |
| F-05 — MySQL/MariaDB verification | `BLOCKED` | No MySQL/MariaDB server available; 44 MySQL-dependent tests skip on SQLite; Phase 0.5 trigger/concurrency checks not yet run |
| F-06 — Production readiness | `BLOCKED` | Production engine/version (J.15), legacy audit, backup/restore drill and migration approval not established |

**Recommended owner decisions:**
1. Approve Option A for F-02: remove only `packages.0008_package_is_sample` from `pricing.0002` dependencies; accept planner order among independent migrations.
2. Keep the current F-04 legacy-compatible constraint; authorize the read-only audit on a restorable copy; decide strictness only after results.
3. Approve a disposable MySQL 8.0.16+ verification run under F-05; leave MariaDB unverified and out of scope until a MariaDB-compatible environment is approved.
4. Approve only read-only production evidence collection for F-06; do not migrate production until J.15, backup/restore, legacy audit and rollback approvals are complete.

**Stop:** awaiting explicit owner approval. No source, migration, test, settings or existing report was changed. No `.env`, database or production access occurred. No commit, push or deployment ran.
