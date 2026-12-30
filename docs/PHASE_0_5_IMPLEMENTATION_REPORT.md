# Atlas Travel — Phase 0.5 Implementation Report

**Date:** 2026-12-29
**Baseline:** `ac3e04331ff4fa3df83c1e02b94bdd34751ada30` (`main`)
**Implementation branch:** `freebuff/phase-0-5`, created from `ac3e043` in `/workspace/chats/bdc2441bbbe2116719f56778`
**Scope:** frozen Revision 4 and Technical Review Addendum, Phase 0.5 shared booking reference changes only.
**Status:** implementation complete on a disposable SQLite environment; **not committed, not pushed, not deployed, no production migration applied**.

---

## 1. Owner-approved decisions applied

| Decision | Applied in this work |
|---|---|
| Baseline | Implementation uses branch `freebuff/phase-0-5` at `ac3e04331ff4fa3df83c1e02b94bdd34751ada30`. Commit `39bc59a` was not used. Existing untracked `docs/` reports were preserved. |
| A-1 approved | Canonical lock order recorded: `GuideAvailability` rows → capacity target rows → `InventoryHold` rows. No new booking factories or reserve services are in Phase 0.5 scope. Existing PACKAGE/HOTEL promotion and room reservation paths are unchanged. |
| A-2 approved | Ruling recorded: newly created `GuideAvailability` rows must be `is_available=False`; missing row is not available; existing `True` rows stay unchanged; same rule for guide booking and guided `ExperienceSession` scheduling. No guide booking or session scheduling service is in Phase 0.5 scope, so the model default change and its `AlterField` migration are deferred with the Phase 2/3 services (see §7). |
| Phase 0.5 approved | Implemented the shared schema/model/guard/service-hook scope from Revision 4 §I.2 and the Preparation Report, plus the approved clarification that `ck_booking_product_reference` matches Preparation Report §5.2 for legacy compatibility. |

**A-2 boundary note:** `GuideAvailability.is_available` still has model default `True` in Phase 0.5. Changing it now would add an extra migration outside the frozen six-migration Phase 0.5 sequence and change a model that Revision 4 §E.1 marks unchanged. The approved A-2 rule must be applied in the Phase 2/3 guide-booking and session-scheduling work before those services are enabled.

---

## 2. Source and model changes

| File | Change |
|---|---|
| `apps/core/enums.py` | Added `ProductType`: `ACTIVITY`, `EXPERIENCE`, `TRANSFER`, `GUIDE`, `EXCURSION`. Added matching `ReservationSource` values. |
| `apps/experiences/models.py` | Added `ActivityProductKind` and `ActivitySellingMode`. Added `Activity.product_kind`, `selling_mode`, `tax_pct`; added `Guide.tax_pct`. Added `ActivityAvailabilitySlot` with time-order and capacity checks, unique `(activity, slot_date, start_time)`, index `(activity, slot_date, is_active)`. Added `ExperienceSession` with nullable guide, time-order and capacity checks, unique `(activity, session_date, start_time)`. |
| `apps/transport/models.py` | Added `TransportService.tax_pct`. Added `TransportCapacitySlot` with unique `(transport_service, travel_date, departure_time)`. |
| `apps/pricing/models.py` | Added nullable `PriceBookRule.activity`, `transport_service`, `guide` (`CASCADE`) and check constraint `ck_pricebookrule_single_product_fk`. |
| `apps/inventory/models.py` | Added `CapacityReservation` with exact target/product, quantity, guide-time-range and status/marker constraints; four unique tuples and five indexes. Added `CapacityReservationQuerySet`: `bulk_create` validates instances; `update`, `bulk_update` and `delete` are refused. Added `clean()`/`save()` validation for booking/hold equality, target/product match, quantity, marker/status and guide time range. Added `release()` and `consume()` writing `status` and `active_marker` together. |
| `apps/bookings/models.py` | Added nullable `PROTECT` FKs on `Booking`: `activity`, `experience_session`, `transport_service`, `guide`; added `Booking.quantity` default 1. Added properties `is_activity`, `is_experience`, `is_transfer`, `is_guide`, `is_excursion`. Added `Booking.clean()` checks for new product types, product-kind match, date presence, FK exclusivity, person-sold quantity 1, transfer quantity >= adults + children, guide quantity >= 1. Removed `ck_booking_version_consistency`; added `ck_booking_product_reference`, `ck_booking_quantity_positive`, `ck_booking_quantity_one_for_legacy`. Added nullable `PROTECT` FKs on `PriceSnapshot`: `activity`, `experience_session`, `transport_service`, `guide`. |
| `apps/bookings/transitions.py` | Added `NEW_PRODUCT_COMPLETION_TYPES`. Added `(CONFIRMED, COMPLETED): ("service_ended",)` and `_service_ended`. Restricted `CONFIRMED → COMPLETED` to the five new product types. Added `COMPLETED` to `CONFIRMED` candidates in `allowed_next_statuses`; existing product guards filter it for PACKAGE/HOTEL. |

### 2.1 Legacy compatibility rule in `ck_booking_product_reference`

The implemented condition matches Preparation Report §5.2:

- PACKAGE non-custom: `package_version` set, `quote` null, all four new product FKs null.
- PACKAGE custom: `quote` set, `package_version` null, all four new product FKs null.
- HOTEL: `package_version` null, all four new product FKs null.
- New product types: required matching product FK set; the other product references null.

The condition does not newly constrain legacy `Booking.hotel`, `Booking.quote`, `Booking.is_custom`, or `Booking.departure` on HOTEL/PACKAGE rows. This keeps older accepted legacy rows valid. A target-database audit is still required before any real migration (see §6).

---

## 3. Inventory service and cancellation changes

File: `apps/inventory/services.py`

- `release_hold`: still locks the hold and releases active room reservations; now also releases active `capacity_reservations` and counts them in the returned total.
- `consume_hold`: consumes active room reservations and active capacity reservations; empty-hold check now considers both `reservations` and `capacity_reservations`. A capacity-only hold whose rows were already released now raises `InventoryHoldExpired`, matching the existing room behaviour. A truly empty hold remains allowed.
- `expire_holds`: releases active capacity reservations on expired holds alongside room reservations.
- Added `release_booking_capacity(booking, *, reason="")`: locks and releases every `ACTIVE` or `CONSUMED` capacity reservation for the booking regardless of hold status; idempotent; returns released row count.

File: `apps/bookings/services.py`

- `cancel_booking` now calls `release_booking_capacity(locked, reason="booking cancelled")` next to `release_booking_rooms(locked, ...)`.

**Unchanged:** `promote_checkout_hold`, `reserve_rooms`, `create_package_booking`, `create_hotel_booking`, `create_quote_booking`, room reservation schema and Package/Hotel pricing paths. Existing PACKAGE and HOTEL booking behavior remains backward-compatible.

---

## 4. Migrations created (not applied to production)

| Order | App | Migration | Main operations |
|---|---|---|---|
| 1 | experiences | `apps/experiences/migrations/0002_activity_kind_mode_tax_and_capacity.py` | Add four fields; create `ActivityAvailabilitySlot` and `ExperienceSession` with constraints/indexes/uniques. |
| 2 | transport | `apps/transport/migrations/0002_tax_and_capacity_slots.py` | Add `TransportService.tax_pct`; create `TransportCapacitySlot`. |
| 3 | pricing | `apps/pricing/migrations/0002_pricebook_rule_product_refs.py` | Add three product FKs and `ck_pricebookrule_single_product_fk`. |
| 4 | inventory | `apps/inventory/migrations/0003_capacity_reservation.py` | Create `CapacityReservation` with constraints, uniques and indexes. Contains metadata-only `AlterField` for `RoomReservation.source` choices. |
| 5 | inventory | `apps/inventory/migrations/0004_capacity_reservation_triggers.py` | MySQL-only `BEFORE INSERT` and `BEFORE UPDATE` triggers for booking/hold equality; no-op on SQLite; `atomic=False`. |
| 6 | bookings | `apps/bookings/migrations/0005_product_refs_quantity_and_constraints.py` | Remove old version-consistency constraint; add Booking and PriceSnapshot FKs; add `Booking.quantity`; add the three new constraints. Contains metadata-only `AlterField` for `product_type` choices. |

**Generated choice-field note:** Django generated metadata-only `AlterField` operations for `Booking.product_type`, `PriceSnapshot.product_type` and `RoomReservation.source` because enum choices changed. Column lengths are unchanged (`max_length=10` already fits `EXPERIENCE`).

**Declared dependencies:**

- `experiences.0002` → `experiences.0001`
- `transport.0002` → `transport.0001`
- `pricing.0002` → `pricing.0001`, `experiences.0002`, `transport.0002`, `packages.0008`
- `inventory.0003` → `inventory.0002`, `experiences.0002`, `transport.0002`, `bookings.0004`
- `inventory.0004` → `inventory.0003`
- `bookings.0005` → `bookings.0004`, `experiences.0002`, `transport.0002`, `packages.0008`, `quotes.0002`

**Observed planner order:** a plain `migrate` on a fresh SQLite DB has no cycle. Because some app migrations are independent, the planner may apply `bookings.0005` before `pricing.0002`/`inventory.0003`. The contract forward order in §5 and the reverse order in §7 were exercised explicitly by the migration round-trip test and both passed.

---

## 5. Tests and checks executed

Test environment: Django 5.2.19, Python 3.12.3, SQLite 3.45.1, `DJANGO_ENV=test`, `ATLAS_SKIP_DOTENV=1`, disposable DB path under `/tmp`. No `.env` was read. No production database was accessed.

| Check | Result |
|---|---|
| `manage.py check` | **PASS** — System check identified no issues (0 silenced). |
| `manage.py makemigrations --check --dry-run` | **PASS** — No changes detected. |
| Fresh disposable SQLite `manage.py migrate --noinput` | **PASS** — all migrations applied, including six Phase 0.5 migrations. |
| `tests/test_phase05_models.py` + `tests/test_phase05_inventory.py` | **PASS** — 24 passed. |
| `tests/test_phase05_migrations.py` + `tests/test_bookings.py` + `tests/test_inventory.py` + `tests/test_booking_transitions.py` + `tests/test_pricing.py` + `tests/test_pricing_precedence.py` + `tests/test_booking_vouchers.py` + `tests/test_db_immutability.py` | **PASS** — 89 passed, 33 skipped (skipped tests are MySQL-only). Includes migration forward → reverse → forward round-trip on disposable SQLite. |
| `tests/test_api_bookings.py` + `tests/test_api_contract.py` + `tests/test_finance.py` + `tests/test_agency_credit_ledger.py` + `tests/test_api_quotes.py` + `tests/test_payments.py` | **PASS** — 77 passed, 4 skipped. |
| `git diff --check` | **PASS** — no whitespace errors. |

**Test files added:**

- `tests/test_phase05_models.py`
- `tests/test_phase05_inventory.py`
- `tests/test_phase05_migrations.py`

**Existing test changed:** `tests/test_booking_transitions.py` adds `(CONFIRMED, COMPLETED)` to `GUARDED_PAIRS` because the matrix now contains that pair for new product types only; the existing test that asserts it is refused for a hotel booking remains in place.

**Not run / not available:**

- No MySQL server binary (`mysql`, `mysqld`, `mariadb`, `mariadbd`) was present in the environment. MySQL 8.0.16+ migration, trigger, check-constraint and row-lock concurrency tests were **not run**.
- MariaDB compatibility remains **UNVERIFIED** (no server; configured test collation is MySQL 8 only).
- No browser tests, no production database checks, no import/publish/booking against sample data.

---

## 6. Migration risk, rollback risk and unresolved blockers

### 6.1 Rollback

- **Before any new-product data exists:** reverse order tested on disposable SQLite:
  1. `bookings` to `0004_booking_state_constraints` (reverses `0005`)
  2. `inventory` to `0002_roomreservation_allotment_rooms_and_more` (reverses triggers `0004` and table `0003`)
  3. `pricing` to `0001_initial` (reverses `0002`)
  4. `transport` to `0001_initial` (reverses `0002`)
  5. `experiences` to `0001_initial` (reverses `0002`)
- **After any new-product data exists:** reverse is **BLOCKED / unsafe**.
  - Reversing `bookings.0005` loses product FKs and `quantity`; restored `ck_booking_version_consistency` rejects a new-type Booking.
  - Reversing `inventory.0003` drops all capacity rows; it fails while slot/session/transport rows still exist if order is wrong.
  - Reversing `pricing.0002` removes product targeting; existing new-product rules become global and change pricing.
  - Reversing `experiences.0002` or `transport.0002` drops slots/sessions and tax/kind fields; data is lost.
- **MySQL DDL is non-transactional.** A failed middle migration can leave partial schema and needs backup and manual DDL recovery. No MySQL DDL test was run here.

### 6.2 Unresolved blockers and deferred items

| Item | Status |
|---|---|
| Production migration | **BLOCKED** — J.15 production engine/version unverified; no production access; target not backed up or audited. |
| Pre-migration legacy audit | **NOT EXECUTED** — target database/copy not provided. Must confirm zero invalid PACKAGE/HOTEL rows before a real migration. |
| MySQL 8 trigger/constraint/concurrency verification | **BLOCKED / NOT RUN** — no MySQL server in environment. |
| MariaDB compatibility | **UNVERIFIED** — no claim of support. |
| A-1 implementation in factories/reserve services | **DEFERRED to Phase 2/3** — no new factory or `reserve_*` service exists in Phase 0.5. Canonical lock order is recorded for those services. |
| A-2 implementation in guide/session services and `GuideAvailability` default | **DEFERRED to Phase 2/3** — approved ruling recorded; `GuideAvailability.is_available` default remains `True` during Phase 0.5. Apply model default `False` + migration and both service protocols before enabling guide booking or guided session scheduling. |
| A-2 guidance on existing rows | Existing rows are not changed; Phase 2/3 service must reject `created=True` or `is_available=False`, and never treat a missing row as available. |
| Legacy strictness of `ck_booking_product_reference` | Implemented Preparation Report §5.2 compatible condition. Strict `HOTEL.hotel_id`, `HOTEL.quote_id`, `HOTEL.is_custom` and `PACKAGE.hotel_id` checks from the clarification report were **not** added; if the owner wants them later, audit existing rows first. |
| New-product factories, prices, vouchers, admin/API display, service-fee currency guard | **DEFERRED to Phase 2/3**; not implemented. |
| Phase 1B / 80 sample packages | **UNTOUCHED**; requirement unchanged: all 80 must ultimately become genuine, complete, Published and Bookable, subject to verified business data. |
| Commit / push / deployment | **NOT DONE** — needs separate owner permission. |

---

## 7. Confirmation of restrictions

- No `.env` file was read, created, modified, staged or committed. Test commands used `ATLAS_SKIP_DOTENV=1`.
- No production database was accessed or changed.
- No production migration was applied. Migrations ran only on disposable `/tmp` SQLite databases.
- No package was imported, published or booked.
- Phase 1B, Phase 2 and Phase 3 implementation were not started.
- No commit, push or deployment ran.
- Frozen Revision 4 (`57e5fa7d...`) and Technical Review Addendum (`d786e4b7...`) were not modified.
- Existing untracked docs and unrelated work were preserved.
- Existing PACKAGE and HOTEL creation, pricing, confirmation and cancellation regression tests passed.
- Only Phase 0.5 source, migration, test files and this report were added/changed.
