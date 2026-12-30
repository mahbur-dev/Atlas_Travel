# Atlas Travel — Revision 4 Final Technical Review (Targeted Addendum)

**Base contract:** `docs/MASTER_BOOKING_ARCHITECTURE_CONTRACT_REVISION_4.md`
**Addendum type:** targeted final technical review; closes the 7 remaining findings.
**Scope:** read-only. No source code, model, migration, database, import, publishing, booking, commit, push or deployment was changed.
**Controlling rule:** where this addendum and Revision 4 differ, this addendum controls.
**Phase 0.5:** remains BLOCKED pending explicit owner approval.
**Revision 5:** not created. Revision 4 is frozen as amended by this addendum.

---

## 1. Purpose and method

This report reviews seven findings raised against Revision 4 and gives, for each finding:

- the exact Revision 4 section references;
- corrected normative wording that amends Revision 4;
- verification evidence from read-only inspection of the source tree;
- a PASS or BLOCKED status.

No implementation is performed. No value is invented for a blocked business decision.

---

## 2. Finding summary

| # | Finding | Revision 4 sections | Status |
|---|---|---|---|
| 1 | `active_key` vs `active_marker` terminology and nullability | §0.2, §A.1, §C.1, §H.1 | PASS |
| 2 | Booking factory sequence | §B.5, §C.3.1 | PASS |
| 3 | Unsupported claim that production DB is confirmed SQLite | §0.13, §G.1, §J.15 | PASS (wording); production verification BLOCKED (§J.15) |
| 4 | GuideAvailability locking protocol for guide bookings and ExperienceSession scheduling | §E.1, §E.3, §E.5, §H.3 | PASS |
| 5 | Exact PriceBookRule candidate filtering | §A.6, §D.2 | PASS |
| 6 | Service-fee currency semantics | §A.3, §D.3, §J | BLOCKED (commercial value) |
| 7 | Booking-Hold invariant protection against bypass writes | §A.1, §C.3.1, §K | PASS |

---

## 3. Finding 1 — `active_key` vs `active_marker` terminology and nullability

### 3.1 Revision 4 sections

- §0, item 2 (line 13): uses `active_key` and calls the sentinel "non-null".
- §A.1, row "Single lifecycle state" (line 36): uses `active_marker`, nullable, default 1.
- §C.1, `CapacityReservation` model (line 402): `active_marker = PositiveSmallIntegerField(null=True, blank=True, default=1)`.
- §H.1: `active_marker` consistency with `status`.

### 3.2 Problem

Revision 4 uses two names for one column (`active_key` in §0, `active_marker` elsewhere) and calls the sentinel "non-null" in §0 while defining it as nullable in §A.1 and §C.1. The nullability is required: `RELEASED` rows must store `NULL` so that MySQL and SQLite treat each released row as distinct in the unique index.

### 3.3 Corrected normative wording (addendum to Revision 4)

Replace §0, item 2 with:

> `CapacityReservation` keeps a single lifecycle column (`status`) plus a nullable sentinel (`active_marker`) that is `1` only while the reservation is committed. `active_marker` is not a second status; it exists only to make a portable unique index on MySQL and SQLite. It is `NULL` for `RELEASED` rows and `1` for `ACTIVE` or `CONSUMED` rows. The pair is enforced by `ck_capres_marker_matches_status`. No code may write `active_marker` independently of `status`; both columns are set in the same statement by the status transition.

Replace the §A.1 row "Single lifecycle state" database-impact text with:

> New nullable column `active_marker PositiveSmallIntegerField(null=True, blank=True, default=1)` and check constraint `ck_capres_marker_matches_status`. The column is nullable at the database level. It is non-null (`=1`) only in committed states because the constraint requires it. `default=1` is valid only because the default `status` is `ACTIVE`.

Canonical name: `active_marker`. The name `active_key` is withdrawn and must not appear in any implementation, migration, test or document.

### 3.4 Verification evidence

- `apps/inventory/models.py` `RoomReservation` uses `status` plus nullable `is_active`; the new model replaces that pattern with `active_marker` (Revision 4 §A.1, existing file listed in the final report).
- `apps/inventory/services.py` uses `select_for_update` and status writes; no second status field is introduced.
- Django MySQL backend feature flags (verified in Revision 4 final report): MySQL treats `NULL` as distinct in unique indexes, so `NULL` released rows do not collide.

### 3.5 Status

PASS.

---

## 4. Finding 2 — Booking factory sequence

### 4.1 Revision 4 sections

- §B.5 (line 373): "New factories follow `create_package_booking` order: validate availability, price, lock agency credit, create checkout hold, insert booking, coupon, authorise credit, reserve capacity, create snapshot, promote hold, attach travelers, audit, outbox."
- §C.3, item 1 (line 482): factories enforce `booking_id == hold.booking_id` by calling `promote_checkout_hold(hold, booking)` before the first capacity reservation.

### 4.2 Problem

§B.5 places `promote_checkout_hold` after capacity reservation and after snapshot creation. That contradicts §C.3.1, which requires promotion before the first capacity reservation, because `CapacityReservation` stores a non-null `booking` FK that must equal `hold.booking_id`.

### 4.3 Corrected normative wording (addendum to Revision 4)

Replace the §B.5 factory paragraph with:

> New factories use this exact order, inside one `@transaction.atomic` block. Any failure rolls back the whole block.
>
> 1. Validate availability and idempotency.
> 2. Price the product.
> 3. Lock agency credit, if an agency is present.
> 4. Create the checkout hold with `create_checkout_hold()`.
> 5. Insert the `Booking` row with `_insert_booking(...)`. On `IntegrityError` from a duplicate idempotency key, release the new hold and return the existing booking.
> 6. Apply the coupon, if supplied.
> 7. Authorise agency credit on the final total.
> 8. Call `promote_checkout_hold(hold, booking)` and assert `hold.booking_id == booking.pk`.
> 9. Reserve capacity: lock the target row or rows first, then the hold row, then insert `CapacityReservation` rows with `hold` and `booking` both set.
> 10. Create the `PriceSnapshot` with the matching product FK.
> 11. Attach travelers.
> 12. Record the audit entry.
> 13. Emit the outbox event.
>
> Existing `create_package_booking`, `create_hotel_booking` and `create_quote_booking` are not changed by this contract: their room reservations do not carry the `CapacityReservation.booking` invariant. New product factories follow the order above. All new factories call `promote_checkout_hold(hold, booking)` before their first capacity reservation.

### 4.4 Verification evidence

- `apps/bookings/services.py` `create_package_booking` (lines 334-457): hold at line 340, booking insert at line 342, coupon at line 388, credit authorisation at line 394, room reservation at line 416, snapshot at line 421, `promote_checkout_hold` at line 450, travelers at line 454, audit and outbox at lines 455-457. This confirms the existing room-reservation path promotes late and must not be copied verbatim for capacity reservations.
- `apps/inventory/services.py` `promote_checkout_hold` (lines 206-213): sets `hold.booking = booking` and saves, so promotion is safe immediately after the booking row exists.
- `apps/inventory/services.py` `create_checkout_hold` (lines 178-192): creates an unattached hold that can be promoted later.

### 4.5 Status

PASS.

---

## 5. Finding 3 — Unsupported claim that production DB is confirmed SQLite

### 5.1 Revision 4 sections

- §0, item 13 (line 24): "Current production is SQLite."
- §G.1 (line 725): titled "Current production"; lists engine, pragmas and `can_rollback_ddl=True`.
- §J, item 15 (BLOCKED): production database backend and SQLite version.

### 5.2 Problem

Revision 4 states production is SQLite as a fact. The settings file documents SQLite as the cPanel deployment engine and defaults `DJANGO_DB_ENGINE` to `sqlite`, but no production database was queried. The production engine and version are unverified.

### 5.3 Corrected normative wording (addendum to Revision 4)

Replace §0, item 13 with:

> The configured default database engine is SQLite (`DJANGO_DB_ENGINE` defaults to `sqlite`; `atlas/settings.py` describes SQLite as the cPanel deployment engine). This is a configuration default and a deployment assumption, not a verified production fact. The production engine, SQLite version, data volume and migration state were not verified in this revision and remain BLOCKED (§J.15). MySQL 8.0.16+ is the supported migration target, verified against Django backend feature flags and settings, not against a production deployment.

Replace §G.1 heading and first bullet with:

> ### G.1 Configured default: SQLite
>
> - Engine setting: `DJANGO_DB_ENGINE=sqlite` (default). Database file is `db.sqlite3` or `DJANGO_DB_PATH`.
> - Assumed deployment: cPanel, per the settings comment. This assumption is not verified against production.
> - Pragmas applied by `init_command`: WAL, `synchronous=FULL`, `foreign_keys=ON`, busy timeout 30000 ms, transaction mode `IMMEDIATE`.
> - `can_rollback_ddl=True`.
> - SQLite does not enforce `SELECT ... FOR UPDATE` (it is a no-op). Concurrency is serialised by the database write lock.
> - SQLite supports check constraints and partial indexes.
> - Production database was not directly queried in this revision. Engine and version are unverified.

§J.15 remains BLOCKED and is not resolved by this wording change.

### 5.4 Verification evidence

- `atlas/settings.py` lines 168-176: `DB_ENGINE = os.environ.get("DJANGO_DB_ENGINE", "sqlite")...`; default `sqlite`.
- `atlas/settings.py` lines 160-167: comment "SQLite now, MySQL 8.0 when the deployment moves" and "sqlite is the engine of the cPanel deployment".
- `atlas/settings.py` lines 177-198: SQLite OPTIONS with WAL, synchronous, foreign_keys, busy_timeout, transaction_mode.
- Revision 4 final report: "Production database was not directly queried in this revision."

### 5.5 Status

PASS for the wording correction. Production database verification remains BLOCKED under §J.15.

---

## 6. Finding 4 — GuideAvailability locking protocol for guide bookings and ExperienceSession scheduling

### 6.1 Revision 4 sections

- §E.1 (line 634): guide booking requires an existing row; service must `get_or_create` before locking.
- §E.3: overlap prevention under `select_for_update`.
- §E.5: scheduling an `ExperienceSession` with a guide requires availability and no overlap.
- §H.3: concurrency tests for guide bookings.

### 6.2 Problem

Revision 4 states the `get_or_create` rule for guide bookings but does not state that `ExperienceSession` scheduling with a guide uses the same protocol. It also does not state a deterministic lock order across guide rows, target rows and hold rows, which is needed to avoid deadlocks when a guide booking and a session insert run together.

### 6.3 Corrected normative wording (addendum to Revision 4)

Add the following to §E.1:

> Both guide-booking creation and `ExperienceSession` scheduling with a guide use the same protocol:
>
> 1. `GuideAvailability.objects.get_or_create(guide=guide, date=date)` for every date involved, before any lock is taken. For a multi-day booking, create or fetch one row per date.
> 2. `select_for_update()` on each `GuideAvailability` row.
> 3. Reject if `is_available=False` or the row is missing.
> 4. Reject on committed reservation overlap and, by default, on active session overlap.
> 5. Insert the reservation or session row.
>
> `ExperienceSession` scheduling with `guide=None` takes no guide lock and creates no guide reservation.

Add the following lock order to §E.3 (replace the existing "Lock order for a multi-day booking" sentence):

> Lock order, deterministic and identical in every code path:
>
> 1. All `GuideAvailability` rows involved, sorted by `(guide_id, date)` ascending. One row at a time for a multi-day booking.
> 2. Then any capacity target row (`ActivityAvailabilitySlot`, `ExperienceSession`, `TransportCapacitySlot`), sorted by `(table_name, pk)`.
> 3. Then the `InventoryHold` row.
>
> A code path that locks a hold before a guide row, or a guide row after a slot row, is a defect. Guide rows are always locked before hold rows.

Add the following to §E.5:

> Scheduling an `ExperienceSession` with a guide must `get_or_create` and lock the `GuideAvailability` row for that guide and date before inserting the session, using the protocol in §E.1 and the lock order in §E.3. A session with `guide=None` does not lock or create a guide row.

### 6.4 Verification evidence

- `apps/experiences/models.py` `GuideAvailability` (lines 53-63): `unique_together = [("guide", "date")]`, so `get_or_create` is safe and matches the `get_or_create_inventory_day` pattern in `apps/inventory/services.py` (line 47).
- `apps/inventory/services.py` `reserve_rooms` (lines 314-329): locks inventory day rows with `select_for_update()` in date order, then the allotment; this is the existing pattern the guide protocol mirrors.
- Revision 4 §E.1 already requires `get_or_create` before locking for guide bookings; this addendum extends the same rule to session scheduling.

### 6.5 Status

PASS.

---

## 7. Finding 5 — Exact PriceBookRule candidate filtering

### 7.1 Revision 4 sections

- §A.6: PriceBookRule allows zero or one product FK; precedence defined.
- §D.2 (line 541): candidate rules are "the rule's product FK is null or equals the supplied product."

### 7.2 Problem

The §D.2 wording "the rule's product FK is null or equals the supplied product" is ambiguous when four product FKs exist. A rule that targets a different product of the same type, or a different product type, must never be a candidate. The filter must be defined per product, not as a loose null-or-equal test.

### 7.3 Corrected normative wording (addendum to Revision 4)

Replace the §D.2 "Matching rules" bullets with:

> - The price book is selected first, by segment, currency and date.
> - Candidate rules are `book.rules.filter(is_active=True)` where `applies_on(travel_date)` is true and the rule matches the supplied product under the exact filter below.
> - A rule matches only if all of the following hold:
>   - every product FK that is not the supplied product's FK is `NULL`; and
>   - the supplied product's FK, if any, equals the rule's value for that FK.
> - Concretely, build the candidate filter as `global_q OR product_q`, where:
>   - `global_q = Q(package_version__isnull=True, activity__isnull=True, transport_service__isnull=True, guide__isnull=True)`; and
>   - `product_q` is exactly one of:
>     - package: `Q(package_version_id=<pk>, activity__isnull=True, transport_service__isnull=True, guide__isnull=True)` when `package_version` is supplied;
>     - activity: `Q(activity_id=<pk>, package_version__isnull=True, transport_service__isnull=True, guide__isnull=True)` when `activity` is supplied;
>     - transport: `Q(transport_service_id=<pk>, package_version__isnull=True, activity__isnull=True, guide__isnull=True)` when `transport_service` is supplied;
>     - guide: `Q(guide_id=<pk>, package_version__isnull=True, activity__isnull=True, transport_service__isnull=True)` when `guide` is supplied.
> - If no product is supplied, only `global_q` applies.
> - A rule whose single non-null FK names a different product or a different product type fails every clause above and is never a candidate. The single-FK check constraint in §B.3 already prevents two product FKs on one rule.
> - An experience is priced with `activity` set to the session's activity. A guide rule does not apply to an experience.
>
> Precedence sort key (unchanged, restated for clarity):
>
> ```python
> key = (
>     0 if not (rule.package_version_id is None and rule.activity_id is None
>               and rule.transport_service_id is None and rule.guide_id is None) else 1,
>     -PRECEDENCE.get(rule.kind, 0),
>     -rule.priority,
>     -(rule.departure_date_from.toordinal() if rule.departure_date_from else 0),
>     rule.pk,
> )
> ```
>
> Winner is the first candidate after sorting. At most one rule applies. Product-specific rules always beat global rules, regardless of kind or priority.

### 7.4 Verification evidence

- `apps/pricing/services.py` `resolve_price` (lines 153-190): filters `book.rules.filter(is_active=True)` and keeps a rule when `rule.package_version_id is None or (package_version is not None and rule.package_version_id == package_version.pk)`. This is the pattern to extend to the other three FKs.
- `apps/pricing/models.py` `PriceBookRule` (lines 122-160): only `package_version` FK exists today; Revision 4 adds `activity`, `transport_service`, `guide`.
- `apps/pricing/services.py` line 108: `PRECEDENCE = {PROMO: 3, SEASONAL: 2, BASE: 1}`.
- Revision 4 §B.3 adds `ck_pricebookrule_single_product_fk`.

### 7.5 Status

PASS.

---

## 8. Finding 6 — Service-fee currency semantics

### 8.1 Revision 4 sections

- §A.3, row "Service fee" (line 63): "Unchanged. All new products add the same global service fee to the subtotal."
- §D.3, step 6 (line 571): "Service fee = `settings.ATLAS[\"SERVICE_FEE\"]`."
- §J: blocked decisions list (no service-fee-currency item today).

### 8.2 Problem

`settings.ATLAS["SERVICE_FEE"]` is `Decimal("500.00")` with no currency. The default product currency is `BDT` and `Coupon.currency` defaults to `BDT`, so the fee is implicitly BDT. Applying the same number to a product priced in another currency is wrong. Revision 4 does not state this assumption and would let a non-BDT product silently carry a 500-unit fee in its own currency.

### 8.3 Corrected normative wording (addendum to Revision 4)

Replace the §A.3 row "Service fee" with:

> `settings.ATLAS["SERVICE_FEE"]` = `500.00` is an amount in one declared currency. The fee currency is `settings.ATLAS.get("SERVICE_FEE_CURRENCY", "BDT")`. Pricing applies the fee only when the product currency equals the fee currency. If they differ, pricing raises a configuration error (`ServiceFeeNotConfigured` for that currency) and no booking is created. The numeric fee is never converted, never reused across currencies, and never applied to a product whose currency differs.

Replace §D.3, step 6 with:

> 6. Service fee = the configured fee for the product currency. If `product.currency == SERVICE_FEE_CURRENCY`, use `settings.ATLAS["SERVICE_FEE"]`. Otherwise raise `ServiceFeeNotConfigured(product.currency)` and stop. No fallback, no conversion, no reuse of the number.

Add to §D.3:

> Display-time conversion in the API layer (`convert_amount` on the service fee) is presentation only. `PriceSnapshot.service_fee_amount` is stored in the product currency. `Booking.base_currency`, `Booking.fx_rate`, `PriceSnapshot.base_currency` and `PriceSnapshot.fx_rate` remain null.

Add §J item 17:

> 17. **BLOCKED — Service fee per currency.** The fee amount and its currency must be supplied by the owner. Until then, products whose currency differs from `SERVICE_FEE_CURRENCY` cannot be priced. Architecture supplies the guard; the commercial value is owner data.

### 8.4 Verification evidence

- `atlas/settings.py` lines 569-570: `"HOTEL_TAX_PCT": Decimal("5.00")`, `"SERVICE_FEE": Decimal("500.00")`. No currency key exists today.
- `apps/packages/services.py` line 290: `fee = Decimal(str(settings.ATLAS["SERVICE_FEE"]))`, applied to `pricing.currency` without a currency check.
- `apps/hotels/services.py` line 135: `fee = money(settings.ATLAS["SERVICE_FEE"]) if include_fee else Decimal("0.00")`, applied to hotel currency without a currency check.
- `apps/packages/api_views.py` lines 206-241: display-time `convert_amount` for `service_fee` when the requested currency differs. This is presentation conversion and confirms the fee is stored in the product currency.
- `apps/core/enums` and models: `Activity.currency`, `TransportService.currency`, `Guide.currency` default to `BDT`; `Coupon.currency` defaults to `BDT`.

### 8.5 Status

BLOCKED. The guard is normative; the commercial value (fee amount per currency) requires owner input (§J.17).

---

## 9. Finding 7 — Booking-Hold invariant protection against bypass writes

### 9.1 Revision 4 sections

- §A.1, row "Same Booking as the hold" (line 39): equality is an application invariant; direct ORM writes are guarded by the model and by tests.
- §C.3, item 1 (line 482): factories enforce the invariant; `clean()` and `save()` raise `ValidationError` on mismatch.
- §K change register: `apps/inventory/models.py` add `CapacityReservation`.

### 9.2 Problem

Revision 4 relies on `clean()` and `save()`. Those are bypassed by `QuerySet.bulk_create`, `QuerySet.update` and raw SQL. The contract must either protect those paths or define an enforced single write-service boundary. The project already uses both patterns (guarded querysets plus MySQL triggers) for package immutability, so the same defence-in-depth applies here.

### 9.3 Corrected normative wording (addendum to Revision 4)

Add §C.3, item 8:

> 8. `CapacityReservation` write boundary:
>
>    a. Single write service: `CapacityReservation` rows are created and updated only by the inventory reservation services: `reserve_*`, `consume_hold`, `release_hold`, `expire_holds` and `release_booking_capacity`. No view, serializer, admin action or factory writes the model directly.
>
>    b. Model guards: `CapacityReservation.clean()` and `save()` raise `ValidationError` when `booking_id != hold.booking_id` or when `hold.booking` is null.
>
>    c. QuerySet guards: `CapacityReservation` uses a custom `CapacityReservationQuerySet` and manager. `bulk_create` validates every instance and raises if any instance has `booking_id != hold.booking_id` or a null `hold.booking`. `update()` raises if the kwargs include `hold`, `booking`, `status` or `active_marker`. Other fields are not updatable on this model.
>
>    d. Database guards: a MySQL-only migration installs `BEFORE INSERT` and `BEFORE UPDATE` triggers on `inventory_capacityreservation` that reject the row when `NEW.booking_id <> (SELECT booking_id FROM inventory_inventoryhold WHERE id = NEW.hold_id)` or when the hold has no booking. The trigger migration is MySQL-only; on SQLite the Python guards in (b) and (c) apply, matching the project pattern for package immutability triggers.
>
>    e. Deletion guards: `hold` and `booking` use `on_delete=PROTECT`, so a reservation cannot be deleted by cascading from either side.
>
>    f. Tests: attempt `bulk_create`, `update` and a raw `INSERT`/`UPDATE` with a mismatched booking and assert rejection on MySQL; on SQLite assert the model and queryset guards raise. The database trigger is verified on MySQL only, per §G.5.

Add to §K change register, row for `apps/inventory/models.py`:

> Add `CapacityReservation` with `CapacityReservationQuerySet`/manager guards; add migration `inventory.0004_capacity_reservation_triggers` (MySQL-only `RunPython`, `atomic=False`) depending on `inventory.0003_capacity_reservation`, installing and reversing the triggers as in `packages.0004_database_immutability_triggers`.

### 9.4 Verification evidence

- `apps/packages/immutability.py` `PackageVersionQuerySet` (lines 139-193): overrides `bulk_create` and `update` to block unsafe writes; this is the existing project pattern to mirror.
- `apps/packages/migrations/0004_database_immutability_triggers.py` lines 260-283: `install_triggers` and `remove_triggers` run only when `connection.vendor == "mysql"` and use `RunPython` with `atomic=False`. The same mechanism applies to the new capacity trigger migration.
- `apps/inventory/models.py` `InventoryHold` and `RoomReservation`: `RoomReservation.hold` is nullable with `on_delete=SET_NULL`; for `CapacityReservation` both `hold` and `booking` are non-null with `on_delete=PROTECT` (Revision 4 §C.1).
- `apps/inventory/services.py`: all reservation writes already go through service functions (`reserve_rooms`, `release_hold`, `consume_hold`, `expire_holds`), so adding capacity functions to the same module keeps one write boundary.

### 9.5 Status

PASS.

---

## 10. Consolidated amendments to Revision 4

The following Revision 4 statements are amended by this addendum. Revision 4 text is otherwise unchanged.

1. §0.2: `active_key` → `active_marker`; sentinel is nullable.
2. §A.1 "Single lifecycle state": canonical name `active_marker`; nullable; default 1 only because default status is `ACTIVE`.
3. §B.5: factory order corrected; promotion before capacity reservation.
4. §0.13 and §G.1: "current production is SQLite" → configured default, unverified production fact.
5. §E.1, §E.3, §E.5: `ExperienceSession` scheduling uses the same `get_or_create` + lock protocol; deterministic lock order added.
6. §D.2: exact candidate filter added; product-specific rules never match another product.
7. §A.3 and §D.3: service fee is currency-bound; no silent reuse across currencies; §J.17 added.
8. §C.3: item 8 added; CapacityReservation write boundary defined.
9. §F.4: rollback reverse order starts with the new `inventory.0004_capacity_reservation_triggers` migration, then `inventory.0003_capacity_reservation`.

---

## 11. Updated blocked decisions

Revision 4 §J listed 14 BLOCKED items (1-9, 11-15; 10 and 16 resolved). This addendum adds item 17. The blocked count is now 15.

- §J.15 remains BLOCKED: production database backend and SQLite version unverified.
- §J.17 (new): service fee amount per currency.

No blocked item is resolved by this addendum. Phase 0.5 remains BLOCKED pending explicit owner approval.

---

## 12. Freeze statement

Revision 4 is frozen as amended by this targeted addendum. No Revision 5 is created. The corrected normative wording in sections 3 to 9 above is the controlling text for implementation planning. Phase 0.5 does not start on the basis of this report.

---

## 13. Verification evidence summary

Read-only inspection performed; no code, migration, database, import, publish, booking, commit, push or deployment performed.

Files inspected for this review:

- `docs/MASTER_BOOKING_ARCHITECTURE_CONTRACT_REVISION_4.md`
- `atlas/settings.py` (lines 160-221, 560-575)
- `apps/bookings/services.py` (lines 320-470)
- `apps/inventory/services.py` (lines 47, 178-213, 226-360)
- `apps/inventory/models.py` (lines 82-140)
- `apps/pricing/services.py` (lines 108-190)
- `apps/pricing/models.py` (lines 122-160)
- `apps/experiences/models.py` (lines 1-110)
- `apps/packages/immutability.py` (lines 139-235)
- `apps/packages/migrations/0004_database_immutability_triggers.py` (lines 250-283)
- `apps/packages/services.py` (lines 250-310)
- `apps/packages/api_views.py` (lines 190-290)
- `apps/hotels/services.py` (lines 120-160)

Verification commands reported by Revision 4 and unchanged by this addendum:

- `manage.py check` completed with 0 issues.
- `makemigrations --check --dry-run` reported no changes.
- Django 5.2.19, Python 3.12.3, PyMySQL 1.2.4, SQLite 3.45.1 in the development environment.
- Migration dependency graph inspected from all migration files.

No test was run for this addendum. No new migration was generated. No database was touched.