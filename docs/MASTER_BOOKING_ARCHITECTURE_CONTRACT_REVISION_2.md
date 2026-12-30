# Atlas Travel — Master Booking Architecture Contract, Revision 2 (READ-ONLY)

**Baseline:** `main` @ `ac3e04331ff4fa3df83c1e02b94bdd34751ada30`  
**Scope:** B2C Tour & DMC platform. Five product categories: Tour Packages, Holiday Packages, Activities, Experiences, Destination-based Services.  
**Change control:** READ-ONLY. No source code, database, migration, import, publish, booking, commit, push or deployment.  
**Style:** Modular monolith (Django). Reuse existing engines; no duplicate booking, pricing, payment, inventory or notification engines.

---

## 0. Executive summary

1. Keep one `Booking` aggregate. Extend it with explicit nullable product foreign keys and product-specific state guards.
2. Do not create per-product booking engines, per-product payment engines, or per-product inventory engines.
3. Do not create separate `BookingActivity`, `BookingExperience` or `BookingService` line-item models in Phase 2/3. The current aggregate is one product per booking; quantity and participants stay on `Booking`.
4. Reuse `Activity`, `Guide`, `TransportService` and `Attraction` as catalogue products. Do not add a unified `DestinationService` table.
5. Add `ActivityAvailabilitySlot`, `ExperienceSession`, `TransportCapacitySlot` and `CapacityReservation` for new capacity. Reuse `InventoryHold` as the single hold authority.
6. Keep the existing `BookingStatus` enum. Add product-specific transition guards only.
7. Treat holiday packages as a `PackageCategory`, not as a separate model.
8. Phase 1 package completion depends on verified business data. Software work for Phase 2 and Phase 3 can proceed in parallel after the shared booking reference migration.

---

## A. Final decisions and rejected alternatives

| Decision | Final choice | Rejected alternative | Reason |
|---|---|---|---|
| Booking aggregate | One `Booking` with `product_type` plus explicit nullable FKs | Generic `product_uuid` + content type | Explicit FKs keep referential integrity and match the existing `hotel`, `package_version`, `departure` pattern |
| Product reference style | Explicit nullable FKs: `activity`, `experience_session`, `transport_service`, `guide` | One generic `product_ref` UUID | Generic references cannot be constrained by the database and complicate admin/API |
| Activity vs Experience | `Activity` is the catalogue product; `ExperienceSession` is a scheduled occurrence with capacity and optional guide | Separate `Experience` model | Reuses the existing `Activity` model and prevents duplicate catalogue rows |
| Destination services | Reuse `TransportService`, `Guide`, `Activity` | New unified `DestinationService` table | The existing models already hold supplier, destination, route, vehicle, price and capacity data |
| Excursion product | Reuse `Activity` with `product_kind=EXCURSION` | Separate `Excursion` model | Avoids duplicate supplier and destination data |
| Booking line items | No per-product line-item models in Phase 2/3; quantity stays on `Booking` | `BookingActivity`, `BookingExperience`, `BookingService` | Prevents duplicate quantity, participant, price and product identity storage |
| Holiday packages | `PackageCategory` classification | Separate `HolidayPackage` model | Reuses the package engine, versions, departures, cost sheets and pricing |
| Pricing extension | Nullable FKs on `PriceBookRule` for `activity`, `transport_service`, `guide` | Generic pricing target / content type | Keeps the existing package-version rule pattern and database constraints |
| Capacity model | Reuse `InventoryHold`; add `CapacityReservation` | Separate hold tables per product | One hold authority and one expiry sweep |
| Status model | Keep existing `BookingStatus` enum | New activity/experience/service statuses | Avoids status proliferation and keeps transitions auditable |
| Completion | Add a guarded `CONFIRMED -> COMPLETED` move for new product types only | Allow all products to complete from `CONFIRMED` | Hotels still require `CHECKED_OUT`; packages still require `IN_PROGRESS` |

---

## B. Final Booking aggregate contract

### B.1 Existing Booking fields that remain authoritative

`apps/bookings/models.py` `Booking` already owns:

- Identity and lifecycle: `reference`, `product_type`, `booking_type`, `status`, `payment_status`.
- Ownership: `customer`, `agency`, `created_by`.
- Product references: `package_version`, `departure`, `quote`, `is_custom`, `hotel`.
- Party and dates: `contact_name`, `contact_email`, `contact_phone`, `adults`, `children`, `infants`, `rooms_total`, `check_in`, `check_out`, `departure_date`, `return_date`.
- Money: `currency`, `fx_rate`, `base_currency`, `subtotal_amount`, `discount_amount`, `tax_amount`, `service_fee_amount`, `total_amount`, `amount_paid`, `coupon`, `coupon_code`.
- Operational: `special_requests`, `locale`, `source`, `idempotency_key`, `expires_at`, `confirmed_at`, `cancelled_at`, `cancellation_reason`, `rescheduled_from`.

### B.2 Required Booking changes

File: `apps/bookings/models.py`

Add these nullable foreign keys:

```python
activity = models.ForeignKey(
    "experiences.Activity", null=True, blank=True,
    on_delete=models.PROTECT, related_name="bookings"
)
experience_session = models.ForeignKey(
    "inventory.ExperienceSession", null=True, blank=True,
    on_delete=models.PROTECT, related_name="bookings"
)
transport_service = models.ForeignKey(
    "transport.TransportService", null=True, blank=True,
    on_delete=models.PROTECT, related_name="bookings"
)
guide = models.ForeignKey(
    "experiences.Guide", null=True, blank=True,
    on_delete=models.PROTECT, related_name="bookings"
)
```

Add one unit field for non-participant quantity:

```python
quantity = models.PositiveSmallIntegerField(
    default=1, help_text="Units sold: seats, guide days, service units"
)
```

Add properties:

```python
is_activity = product_type == ProductType.ACTIVITY
is_experience = product_type == ProductType.EXPERIENCE
is_transfer = product_type == ProductType.TRANSFER
is_guide = product_type == ProductType.GUIDE
is_excursion = product_type == ProductType.EXCURSION
```

### B.3 Valid and invalid product/FK combinations

Valid combinations:

| `product_type` | Required FK | All other product FKs |
|---|---|---|
| `PACKAGE` non-custom | `package_version` not null | `quote`, `hotel`, `activity`, `experience_session`, `transport_service`, `guide` null |
| `PACKAGE` custom | `quote` not null | `package_version`, `hotel`, `activity`, `experience_session`, `transport_service`, `guide` null |
| `HOTEL` | `hotel` not null | `package_version`, `quote`, `activity`, `experience_session`, `transport_service`, `guide` null |
| `ACTIVITY` | `activity` not null with `product_kind=ACTIVITY` | `package_version`, `quote`, `hotel`, `experience_session`, `transport_service`, `guide` null |
| `EXPERIENCE` | `experience_session` not null | `package_version`, `quote`, `hotel`, `activity`, `transport_service`, `guide` null |
| `TRANSFER` | `transport_service` not null | `package_version`, `quote`, `hotel`, `activity`, `experience_session`, `guide` null |
| `GUIDE` | `guide` not null | `package_version`, `quote`, `hotel`, `activity`, `experience_session`, `transport_service` null |
| `EXCURSION` | `activity` not null with `product_kind=EXCURSION` | `package_version`, `quote`, `hotel`, `experience_session`, `transport_service`, `guide` null |

Invalid combinations include:

- `product_type=HOTEL` with `package_version` set.
- `product_type=PACKAGE` custom without `quote`.
- `product_type=ACTIVITY` with `experience_session` set.
- Any product type with more than one product FK set.
- `product_type=EXCURSION` with an Activity whose `product_kind` is not `EXCURSION`.
- A Booking with a product FK that does not match `product_type`.

### B.4 Backward compatibility for Package and Hotel

- Existing `PACKAGE` and `HOTEL` rows keep their current FKs and values.
- `product_type` values remain `PACKAGE` and `HOTEL`.
- `is_package` and `is_hotel` remain unchanged.
- New FKs are nullable, so existing rows remain valid.
- Existing API responses remain unchanged because new fields are additive.
- New constraints replace `ck_booking_version_consistency`, but the new condition includes the old PACKAGE and HOTEL branches unchanged.

### B.5 Shared services remain reused

Files: `apps/bookings/services.py`

New factories must reuse:

- `_insert_booking`
- `_existing_owned_booking`
- `_attach_travelers`
- `_apply_coupon`
- `_outbox`
- `record_audit`
- hold creation, promotion and consumption
- `reserve_*` and release functions
- `PriceSnapshot.objects.create`
- agency credit lock, authorise and release functions

New factories:

- `create_activity_booking`
- `create_experience_booking`
- `create_transfer_booking`
- `create_guide_booking`
- `create_excursion_booking`

Each factory must follow the same transaction order as `create_package_booking`: validate availability, price, lock agency credit, create hold, insert booking, apply coupon, authorise credit, reserve capacity, create snapshot, promote hold, attach travelers, audit, outbox.

---

## C. Product-specific model and relationship diagrams

### C.1 Existing model relationships

- `Activity` already links to `Destination`, `Supplier`, `ActivityCategory`.
- `Guide` links to `Supplier` and has `GuideAvailability`.
- `TransportService` links to `Supplier`, `Vehicle`, `Route`.
- `Attraction` links to `Destination` and is informational only.
- `Restaurant` links to `Destination` and `Supplier` and is used by package meal components.

### C.2 New models

#### `Activity.product_kind`

File: `apps/experiences/models.py`

```python
class ActivityProductKind(models.TextChoices):
    ACTIVITY = "ACTIVITY", "Activity"
    EXCURSION = "EXCURSION", "Excursion"

product_kind = models.CharField(
    max_length=12, choices=ActivityProductKind.choices,
    default=ActivityProductKind.ACTIVITY, db_index=True
)
```

#### `ExperienceSession`

File: `apps/experiences/models.py`

```python
class ExperienceSession(UUIDModel, TimeStampedModel):
    activity = models.ForeignKey(Activity, on_delete=models.PROTECT, related_name="sessions")
    guide = models.ForeignKey(Guide, null=True, blank=True, on_delete=models.SET_NULL, related_name="sessions")
    session_date = models.DateField(db_index=True)
    start_time = models.TimeField()
    end_time = models.TimeField()
    capacity = models.PositiveSmallIntegerField(default=0, help_text="0 = use activity max_pax")
    price_override = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    is_private = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True, db_index=True)
```

Unique: `("activity", "session_date", "start_time")`.

#### Capacity slot models in `apps/inventory/models.py`

```python
class ActivityAvailabilitySlot(UUIDModel, TimeStampedModel):
    activity = models.ForeignKey("experiences.Activity", on_delete=models.CASCADE, related_name="availability_slots")
    slot_date = models.DateField(db_index=True)
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    capacity = models.PositiveSmallIntegerField(default=0, help_text="0 = use activity max_pax")
    is_active = models.BooleanField(default=True, db_index=True)
```

Unique: `("activity", "slot_date", "start_time", "end_time")`.

```python
class TransportCapacitySlot(UUIDModel, TimeStampedModel):
    transport_service = models.ForeignKey("transport.TransportService", on_delete=models.CASCADE, related_name="capacity_slots")
    travel_date = models.DateField(db_index=True)
    departure_time = models.TimeField(null=True, blank=True)
    capacity = models.PositiveSmallIntegerField(default=0, help_text="0 = use service capacity")
    is_active = models.BooleanField(default=True, db_index=True)
```

Unique: `("transport_service", "travel_date", "departure_time")`.

Guide capacity reuses existing `GuideAvailability`. A guide booking consumes one `GuideAvailability` row per date.

#### `CapacityReservation`

File: `apps/inventory/models.py`

```python
class CapacityReservation(TimeStampedModel):
    hold = models.ForeignKey(InventoryHold, on_delete=models.CASCADE, related_name="capacity_reservations")
    booking = models.ForeignKey("bookings.Booking", on_delete=models.CASCADE, related_name="capacity_reservations")
    product_type = models.CharField(max_length=12, choices=ProductType.choices)
    quantity = models.PositiveSmallIntegerField(default=1)
    status = models.CharField(max_length=10, choices=ReservationStatus.choices, default=ReservationStatus.ACTIVE, db_index=True)
    is_active = models.BooleanField(null=True, default=True)

    activity_slot = models.ForeignKey(ActivityAvailabilitySlot, null=True, blank=True, on_delete=models.PROTECT, related_name="reservations")
    experience_session = models.ForeignKey("experiences.ExperienceSession", null=True, blank=True, on_delete=models.PROTECT, related_name="reservations")
    transport_slot = models.ForeignKey(TransportCapacitySlot, null=True, blank=True, on_delete=models.PROTECT, related_name="reservations")
    guide_availability = models.ForeignKey("experiences.GuideAvailability", null=True, blank=True, on_delete=models.PROTECT, related_name="reservations")
```

Unique constraints:

- `("activity_slot", "booking", "is_active")`
- `("experience_session", "booking", "is_active")`
- `("transport_slot", "booking", "is_active")`
- `("guide_availability", "booking", "is_active")`

MySQL treats NULL values as distinct, so only the populated slot foreign key participates in each constraint.

### C.3 Relationship diagram

```mermaid
graph TB
    ACT[Activity] --> SLOT[ActivityAvailabilitySlot]
    ACT --> SES[ExperienceSession]
    TS[TransportService] --> TSLOT[TransportCapacitySlot]
    GUIDE[Guide] --> GA[GuideAvailability]

    BOOK[Booking] --> ACT
    BOOK --> SES
    BOOK --> TS
    BOOK --> GUIDE

    HOLD[InventoryHold] --> CAPRES[CapacityReservation]
    CAPRES --> SLOT
    CAPRES --> SES
    CAPRES --> TSLOT
    CAPRES --> GA
    CAPRES --> BOOK

    SNAP[PriceSnapshot] --> ACT
    SNAP --> SES
    SNAP --> TS
    SNAP --> GUIDE
```

### C.4 Duplicate prevention rules

1. An `Activity` has either `product_kind=ACTIVITY` or `product_kind=EXCURSION`, not both.
2. A real-world service is represented once. Do not create the same excursion as both a Package component and a standalone Activity unless the business explicitly sells both.
3. `Activity` direct booking uses `ActivityAvailabilitySlot`. `ExperienceSession` booking uses `ExperienceSession`. A booking uses one or the other, never both.
4. `Booking` has one product type and one product FK. The database constraints in Section F enforce this.
5. Idempotency is scoped to customer and form token, so a double submit returns the existing booking instead of creating a second one.

---

## D. Pricing and inventory contracts

### D.1 Pricing architecture

Files: `apps/pricing/services.py`, `apps/pricing/models.py`, `apps/packages/services.py`

Keep `resolve_price(base_amount, *, segment, currency, travel_date, booking_date, agency, package_version)` as the single adjustment engine. Extend `PriceBookRule` with nullable product FKs:

```python
activity = models.ForeignKey("experiences.Activity", null=True, blank=True, on_delete=models.CASCADE, related_name="price_rules")
transport_service = models.ForeignKey("transport.TransportService", null=True, blank=True, on_delete=models.CASCADE, related_name="price_rules")
guide = models.ForeignKey("experiences.Guide", null=True, blank=True, on_delete=models.CASCADE, related_name="price_rules")
```

Rule applicability becomes:

- `package_version` null or equal to the priced package version.
- `activity` null or equal to the priced activity.
- `transport_service` null or equal to the priced transport service.
- `guide` null or equal to the priced guide.
- If all product FKs are null, the rule is global for that price book.

Price resolution order:

1. Read the product base price in the product currency.
2. Select the active price book by segment, currency and travel date.
3. Apply at most one winning rule: PROMO, then SEASONAL, then BASE; highest priority within the same kind.
4. Add product tax.
5. Add the global service fee from `settings.ATLAS["SERVICE_FEE"]`.
6. Apply coupon discount to the subtotal before credit authorisation.
7. Convert currencies with `resolve_fx(base, quote, as_of=travel_date)` only when the product currency and selling currency differ.
8. Store the final values in `Booking` and `PriceSnapshot`.

Product base price functions:

- Activity: `activity.price_per_person * max(adults + children, activity.min_pax)`
- Experience: session `price_override` if set, otherwise activity base price plus guide day rate when a guide is assigned
- Transfer: `transport_service.price_per_seat * quantity`
- Guide: `guide.day_rate * quantity` or `guide.half_day_rate` for a half-day booking

Tax and fee:

- Activity and experience use `activity` tax handling. If no product tax field exists, use `settings.ATLAS["HOTEL_TAX_PCT"]` as the interim default and record it as an owner decision.
- Transfer uses `transport_service` currency and no tax unless the supplier contract requires it.
- Guide uses `guide.currency` and no tax unless required by contract.
- The global service fee remains `Decimal("500.00")` unless the owner changes it.

Coupon:

- `_apply_coupon` remains the single coupon path.
- Coupon discount is applied to `subtotal_amount` and recalculates `total_amount`.
- New product factories call `_apply_coupon` in the same position as `create_package_booking`.

FX:

- `resolve_fx` is the only FX path.
- Store `currency`, `base_currency` and `fx_rate` on `Booking`.
- Store the same values on `PriceSnapshot`.
- Cost amounts are converted to selling currency with the same `as_of` date.

Immutable snapshot:

- `PriceSnapshot` remains immutable through `save()`.
- Add nullable FKs: `activity`, `experience_session`, `transport_service`, `guide`.
- Store `quantity` inside `price_components` JSON, not as a separate snapshot column, to avoid duplicate storage.
- `CustomPackageSnapshot` remains unchanged and is used only for quote conversions.

### D.2 Inventory and capacity contract

Files: `apps/inventory/models.py`, `apps/inventory/services.py`

Reuse `InventoryHold` for all products. `InventoryHold` already links to `Booking` and owns reservations.

Capacity rules:

1. Room inventory uses `RoomInventoryDay`, `RoomReservation` and allotments exactly as implemented.
2. Activity capacity uses `ActivityAvailabilitySlot` and `CapacityReservation`.
3. Experience capacity uses `ExperienceSession` and `CapacityReservation`.
4. Transfer capacity uses `TransportCapacitySlot` and `CapacityReservation`.
5. Guide capacity uses `GuideAvailability` and `CapacityReservation`.

Hold lifecycle:

- `create_checkout_hold()` creates a 20-minute hold.
- `promote_checkout_hold()` attaches the hold to the booking and extends it to the payment window.
- `hold_for_booking()` creates a 24-hour hold for quote conversions.
- `consume_hold()` marks the hold and all reservations as consumed on confirmation.
- `release_hold()` releases all reservations and marks the hold released.
- `expire_holds()` releases expired holds and their reservations.

Concurrency rules:

1. Every availability check and reservation runs inside `transaction.atomic()`.
2. Lock the slot row with `select_for_update()` before checking capacity.
3. Lock slot rows in ascending primary key or date order when multiple rows are involved.
4. Calculate committed quantity as the sum of `ACTIVE` and `CONSUMED` reservations.
5. Create the `CapacityReservation` row before returning from the factory.
6. Use the unique active reservation constraint to stop duplicate active reservations for the same booking and slot.
7. Idempotent replay returns the existing booking and does not reserve again.

Overbooking prevention:

- `sellable = capacity - committed_quantity`.
- A reservation is allowed only when `sellable >= requested_quantity`.
- Confirmation does not increase committed quantity because the reservation already counts as committed.
- Cancellation sets the reservation to `RELEASED`, which removes it from committed quantity.
- Hold expiry sets the reservation to `RELEASED`.
- Allotment rooms for packages continue to use the existing allotment consumption logic.

Room vs activity/service difference:

- Room inventory is per night and can span multiple nights.
- Activity, experience, transfer and guide capacity are per slot or date.
- Room reservations store `stay_date`; capacity reservations store the slot foreign key.
- Room allotments remain package/agency specific. Capacity slots do not need allotments in Phase 2/3.

---

## E. API, service and admin contracts

### E.1 Service functions

Files: `apps/bookings/services.py`, `apps/packages/services.py`, `apps/pricing/services.py`, `apps/inventory/services.py`

Required new service functions:

- `create_activity_booking`
- `create_experience_booking`
- `create_transfer_booking`
- `create_guide_booking`
- `create_excursion_booking`
- `price_activity`
- `price_experience`
- `price_transfer`
- `price_guide`
- `price_excursion`
- `activity_availability`
- `experience_availability`
- `transfer_availability`
- `guide_availability`
- `reserve_activity_capacity`
- `reserve_experience_capacity`
- `reserve_transfer_capacity`
- `reserve_guide_capacity`
- `release_capacity_reservations`

Each pricing function must return the same keys as `price_party`:

- `currency`
- `subtotal`
- `tax_pct`
- `tax_amount`
- `service_fee`
- `total_amount`
- `price_book_id`
- `price_book_name`
- `rule_kind`
- `price_resolution`

### E.2 API endpoints

Add under `/api/v1/`:

- `GET /activities/`
- `GET /activities/<slug>/`
- `GET /activities/<slug>/availability/`
- `GET /activities/<slug>/price/`
- `POST /activity-bookings/`
- `GET /experiences/`
- `GET /experiences/<slug>/`
- `GET /experiences/<slug>/sessions/`
- `GET /experiences/<slug>/availability/`
- `GET /experiences/<slug>/price/`
- `POST /experience-bookings/`
- `GET /transfers/`
- `GET /transfers/<slug>/`
- `GET /transfers/<slug>/availability/`
- `GET /transfers/<slug>/price/`
- `POST /transfer-bookings/`
- `GET /guides/`
- `GET /guides/<slug>/`
- `GET /guides/<slug>/availability/`
- `GET /guides/<slug>/price/`
- `POST /guide-bookings/`

Reuse existing endpoints:

- `GET /me/bookings/`
- `GET /bookings/<reference>/`
- payment endpoints
- cancel endpoint
- transition endpoints

### E.3 Admin contracts

Files: `apps/experiences/admin.py`, `apps/transport/admin.py`, `apps/inventory/admin.py`, `apps/bookings/admin.py`

Add admin registration for:

- `ActivityAvailabilitySlot`
- `ExperienceSession`
- `TransportCapacitySlot`
- `CapacityReservation`
- `Activity.product_kind` field in Activity admin

Extend Booking admin to display and filter by new product types.

### E.4 Finance contract

File: `apps/finance/services.py`

Extend `issue_voucher` product name and date logic:

- `ACTIVITY`: activity name and slot date.
- `EXPERIENCE`: activity name and session date.
- `TRANSFER`: transport service name and travel date.
- `GUIDE`: guide name and service date range.
- `EXCURSION`: activity name and slot date.

No new document types are required.

---

## F. Database constraints and migration sequence

### F.1 Core enum changes

File: `apps/core/enums.py`

Extend `ProductType`:

```python
ACTIVITY = "ACTIVITY", "Activity"
EXPERIENCE = "EXPERIENCE", "Experience"
TRANSFER = "TRANSFER", "Transfer"
GUIDE = "GUIDE", "Guide"
EXCURSION = "EXCURSION", "Excursion"
```

Extend `ReservationSource`:

```python
ACTIVITY = "ACTIVITY", "Activity booking"
EXPERIENCE = "EXPERIENCE", "Experience booking"
TRANSFER = "TRANSFER", "Transfer booking"
GUIDE = "GUIDE", "Guide booking"
EXCURSION = "EXCURSION", "Excursion booking"
```

### F.2 Booking constraints to replace

File: `apps/bookings/models.py`

Replace `ck_booking_version_consistency` with a condition that includes all product types and requires exactly one product FK.

Replace `ck_booking_hotel_states` to keep hotel-only statuses:

```python
~Q(status__in=["CHECKED_IN", "CHECKED_OUT", "NO_SHOW"]) | Q(product_type="HOTEL")
```

Replace `ck_booking_package_states` to keep package-only `IN_PROGRESS`:

```python
~Q(status__in=["IN_PROGRESS"]) | Q(product_type="PACKAGE")
```

Add a completion guard in `transitions.py`, not in the database, because it depends on the current and target status.

### F.3 PriceSnapshot constraints

File: `apps/bookings/models.py`

Add nullable FKs:

- `activity`
- `experience_session`
- `transport_service`
- `guide`

No new check constraint is required beyond application validation because PriceSnapshot is created by trusted services.

### F.4 Proposed migration order

| Order | App | Migration | Depends on |
|---|---|---|---|
| 1 | experiences | `0002_activity_product_kind` | experiences `0001` |
| 2 | experiences | `0003_activity_slots_and_sessions` | experiences `0002`, destinations `0004`, agencies `0003` |
| 3 | transport | `0002_transport_capacity_slots` | transport `0001` |
| 4 | inventory | `0003_capacity_reservation` | inventory `0002`, experiences `0003`, transport `0002` |
| 5 | bookings | `0005_product_refs_quantity_and_constraints` | bookings `0004`, experiences `0003`, transport `0002`, packages `0008`, quotes `0002` |
| 6 | pricing | `0002_pricebook_rule_product_refs` | pricing `0001`, packages `0008`, experiences `0003`, transport `0002` |

Core enum changes are code-only and do not need a migration.

### F.5 MySQL and MariaDB compatibility

- Use Django ORM migrations only.
- Check constraints require MySQL 8.0.16 or later or MariaDB 10.2 or later. The project targets MySQL 8.0.
- `select_for_update()` and `skip_locked` require MySQL 8.0 or MariaDB 10.3 or later.
- JSON fields are supported.
- Nullable boolean `is_active` relies on NULLs being distinct in unique constraints. MySQL and MariaDB treat NULL as distinct.
- Triggers, if added for new immutable tables, must use `SIGNAL SQLSTATE '45000'` and be deterministic.
- Test every migration with `DJANGO_DB_ENGINE=mysql` against a disposable database before production use.

### F.6 Nullable FKs are not enough

Adding nullable FKs alone does not make the design correct. The following are also required:

- Constraint replacement for `ck_booking_version_consistency`.
- State constraints and transition guards.
- `clean()` validation on `Booking`.
- Product-specific factories.
- PriceSnapshot FKs.
- PriceBookRule FKs.
- Capacity reservation integration.
- Finance voucher logic.
- Admin and API changes.
- Regression tests.

---

## G. Regression and concurrency test matrix

### G.1 Unit tests

- `ProductType` values and `Booking` property methods.
- `Activity.product_kind` values and default.
- `ExperienceSession`, slot and capacity reservation model constraints.
- `PriceBookRule` applicability for each product FK.
- `resolve_price` with activity, transport and guide FKs.
- Transition guards per product type.

### G.2 Service tests

- Create booking for each product type.
- Idempotent replay returns the same booking.
- Insufficient capacity raises before any booking row is created.
- Coupon application for each product type.
- Cancellation and refund for each product type.
- Confirmation consumes holds and reservations.
- Hold expiry releases capacity.

### G.3 Concurrency tests

- Two concurrent activity bookings for the last slot: one succeeds, one fails with `InsufficientInventory`.
- Two concurrent guide bookings for the same date: one succeeds, one fails.
- Two concurrent transfer bookings for the last seats: one succeeds, one fails.
- Double submit with the same idempotency key returns one booking.
- Hold expiry sweep does not deadlock with booking creation.

### G.4 Regression tests

- Existing package booking tests still pass.
- Existing hotel booking tests still pass.
- Existing API contract tests still pass.
- Existing migration check remains clean on SQLite.
- Migration check passes on MySQL.

### G.5 Business data tests

- No test may invent prices, hotel contracts, departure dates or supplier availability.
- Sample packages remain non-bookable until readiness checks pass.
- `from_price` remains null for sample packages.

---

## H. Backward compatibility and rollback strategy

### H.1 Backward compatibility

- Existing `PACKAGE` and `HOTEL` bookings remain valid.
- Existing PriceSnapshot rows keep null new FKs.
- Existing PriceBookRule rows keep null new FKs.
- Existing API responses remain additive only.
- Existing permissions remain; new permissions are additive.
- Existing translations remain; new strings are additive.

### H.2 Rollback order

1. Reverse pricing migration.
2. Reverse bookings migration.
3. Reverse inventory migration.
4. Reverse transport migration.
5. Reverse experiences migrations.
6. Restore the previous `ck_booking_version_consistency` condition if the bookings migration was reversed.

### H.3 Rollback risks

- Rolling back after new product bookings exist will fail unless those bookings are cancelled or archived first.
- Rolling back after new capacity reservations exist will fail unless those reservations are released first.
- MySQL trigger reversals must drop and recreate triggers in the correct order.
- SQLite rollback tests do not prove MySQL trigger behaviour.

### H.4 Data safety

- No data migration is required for additive changes.
- No existing row is updated by the proposed migrations.
- All new columns are nullable.
- All new tables are empty on deployment.

---

## I. Revised dependency-based roadmap

### Phase 0 — Foundations (complete)

Shared auth, booking aggregate, payments, notifications, inventory, pricing, quotes, suppliers and destinations.

### Phase 0.5 — Shared booking reference changes

Add the new product FKs, constraints, enums, PriceSnapshot FKs, PriceBookRule FKs, CapacityReservation and transition guards. This phase is a prerequisite for Phase 2 and Phase 3 software work.

### Phase 1A — Package software readiness

1. Confirm publish readiness checks.
2. Confirm booking flow end to end.
3. Confirm sample catalogue safety.

### Phase 1B — Package business data completion

1. Add hotel components, departures, cost sheets, pricing and publish data for each of the 80 sample packages.
2. Pass readiness checks for each package.
3. Publish only verified packages.

Phase 1B depends on owner-provided business data. It does not block Phase 2 or Phase 3 software work.

### Phase 2 — Activities and Experiences

Dependencies: Phase 0 and Phase 0.5.

1. Add `Activity.product_kind`.
2. Add `ActivityAvailabilitySlot` and `ExperienceSession`.
3. Add activity and experience pricing.
4. Add booking factories.
5. Add capacity reservation integration.
6. Add APIs, templates and admin.
7. Add tests.

### Phase 3 — Destination-based Services

Dependencies: Phase 0 and Phase 0.5. Can run in parallel with Phase 2.

1. Reuse `TransportService` for transfers.
2. Reuse `Guide` and `GuideAvailability` for guides.
3. Reuse `Activity` with `product_kind=EXCURSION` for excursions.
4. Add transport capacity slots.
5. Add pricing and booking factories.
6. Add APIs, templates and admin.
7. Add tests.

### Phase 4 — Holiday package classification

Dependencies: Phase 1A.

1. Classify holiday packages through `PackageCategory`.
2. Add holiday-specific price book rules by package version if needed.
3. Add family and couple rules only after owner approval.

### Phase 5 — Unified discovery

Dependencies: Phases 2 and 3.

1. Extend unified search to transfers, guides and excursions.
2. Add destination pages that show all product types.
3. Add comparison and filtering.

### Phase 6 — Launch hardening

Dependencies: all previous phases.

1. Live payment gateway integration.
2. Notification configuration and monitoring.
3. Performance and security audit.
4. Production readiness.

### Dependency graph

```text
Phase 0 -> Phase 0.5 -> Phase 1A
Phase 0.5 -> Phase 2 -> Phase 5 -> Phase 6
Phase 0.5 -> Phase 3 -> Phase 5 -> Phase 6
Phase 1A -> Phase 1B
Phase 1A -> Phase 4 -> Phase 5
```

Phase 2 and Phase 3 share the Phase 0.5 booking reference changes and should be implemented together where those changes are involved. Phase 1B can run in parallel with Phase 2 and Phase 3.

---

## J. Unresolved business decisions and required owner inputs

1. Should Activity be bookable directly and through ExperienceSession, or only through sessions?
2. Should guide booking require a minimum number of days?
3. Should excursions be classified by `Activity.product_kind` or by `ActivityCategory`?
4. What cancellation and penalty tiers apply to activities, experiences, transfers, guides and excursions?
5. Should new products complete automatically after the service date, or only through staff action?
6. What payment gateway provider and credentials will be used in production?
7. What notification provider and templates will be used in production?
8. Should DMC or operator be a separate entity or remain a `Supplier`?
9. Which of the 80 sample packages are holiday packages?
10. Is a multi-item cart or multi-product booking required? This determines whether booking line items are needed later.
11. What tax rate applies to activities, experiences, transfers and guides?
12. What capacity default applies when `capacity=0` on an activity, experience, transfer or guide?

---

## K. Implementation approval boundaries

No implementation has been performed. The following require explicit owner approval before work begins:

- Changes to application source code.
- New or altered database migrations.
- Database writes or schema changes.
- Import, publish or activation of packages.
- Creation of bookings.
- Commit, push or deployment.
- Any change to payment or notification configuration.

### Change register

| Existing file/model/service | Required change | Dependencies | Regression risk | Required tests |
|---|---|---|---|---|
| `apps/core/enums.py` | Add product and reservation source values | None | Enum value drift | Unit tests |
| `apps/experiences/models.py` | Add `Activity.product_kind`, `ExperienceSession` | destinations, agencies | Duplicate catalogue products | Model tests |
| `apps/inventory/models.py` | Add capacity slots and `CapacityReservation` | experiences, transport | Overbooking | Concurrency tests |
| `apps/transport/models.py` | Add `TransportCapacitySlot` | transport `0001` | Slot mismatch | Service tests |
| `apps/bookings/models.py` | Add product FKs, `quantity`, constraints, PriceSnapshot FKs | experiences, transport, packages, quotes | Existing booking rows | Migration and regression tests |
| `apps/pricing/models.py` | Add product FKs to `PriceBookRule` | experiences, transport, packages | Pricing mismatch | Pricing tests |
| `apps/bookings/services.py` | Add product factories and shared helper reuse | inventory, pricing, agencies | Factory divergence | Service tests |
| `apps/inventory/services.py` | Add capacity reserve, release, consume and expiry integration | bookings | Hold expiry races | Concurrency tests |
| `apps/bookings/transitions.py` | Add product guards and completion guard | bookings | Invalid transitions | Transition tests |
| `apps/finance/services.py` | Extend voucher product names and dates | bookings | Voucher errors | Finance tests |
| `apps/bookings/admin.py` | Display new product types | bookings | Admin errors | Admin smoke tests |
| `apps/*/api_views.py` and serializers | Add product endpoints | bookings, pricing, inventory | API contract drift | API tests |

---

## Final report

**Created report path:** `/workspace/chats/bdc2441bbbe2116719f56778/docs/MASTER_BOOKING_ARCHITECTURE_CONTRACT_REVISION_2.md`

**Actual files/models inspected:**

- `apps/core/enums.py`
- `apps/bookings/models.py`
- `apps/bookings/services.py`
- `apps/bookings/transitions.py`
- `apps/packages/models.py`
- `apps/packages/services.py`
- `apps/pricing/models.py`
- `apps/pricing/services.py`
- `apps/inventory/models.py`
- `apps/inventory/services.py`
- `apps/experiences/models.py`
- `apps/transport/models.py`
- `apps/destinations/models.py`
- `apps/agencies/models.py`
- `apps/quotes/models.py`
- `apps/finance/services.py`
- `apps/core/search.py`
- `apps/bookings/migrations/0004_booking_state_constraints.py`
- `apps/packages/migrations/0004_database_immutability_triggers.py`
- `apps/packages/migrations/0005_archived_version_immutability.py`
- `atlas/settings.py`

**Decisions finalized:**

- One Booking aggregate with explicit nullable product FKs.
- No generic product reference or duplicate booking engines.
- No per-product booking line-item models in Phase 2/3.
- Reuse Activity, Guide, TransportService and Attraction; no unified DestinationService table.
- Add Activity.product_kind for Activity vs Excursion.
- Add ExperienceSession and capacity slot models.
- Reuse InventoryHold and add CapacityReservation.
- Keep the existing BookingStatus enum and add product-specific transition guards.
- Use PackageCategory for holiday packages.
- Extend PriceBookRule with nullable product FKs.
- Add a guarded CONFIRMED to COMPLETED transition for new product types only.

**Remaining business decisions:**

- Direct vs session-based activity booking.
- Guide minimum booking duration.
- Excursion classification method.
- Cancellation and penalty tiers for new products.
- Automatic completion after service date.
- Payment gateway provider and credentials.
- Notification provider and templates.
- DMC/operator as Supplier or separate entity.
- Holiday package classification.
- Multi-item cart requirement.
- Tax rates for new products.
- Default capacity when capacity is zero.

**Verification evidence:**

- `manage.py check` completed with 0 issues.
- `makemigrations --check --dry-run` reported no changes.
- Prior focused tests passed: sample catalogue/API/on-request/unpriced 51 passed; bookings/payments/pricing/API 133+ passed.
- Production HTTP evidence: 80 sample packages, all `is_sample=true`, all `from_price=null`; detail shows itinerary days but 0 hotels, 0 activities and 0 departures; availability and price return 404.
- Code inspection confirmed the Booking aggregate, constraints, services, transitions, pricing, inventory, quotes, finance and unified search implementations.

**Limitations:**

- Production database was not directly queried.
- Live payment, notification and worker configuration were not verified.
- Visual browser review was not performed.
- No code, migration, database write, import, publish, booking, commit, push or deployment was performed.

**Status:** PASS for the read-only architecture revision deliverable. Implementation remains BLOCKED pending explicit owner approval.
EOF
echo done