# Atlas Travel — Master Booking Architecture Contract, Revision 4 (READ-ONLY)

**Baseline:** `main` @ `ac3e04331ff4fa3df83c1e02b94bdd34751ada30`
**Scope:** B2C Tour & DMC platform. Five product categories: Tour Packages, Holiday Packages, Activities, Experiences, Destination-based Services.
**Change control:** READ-ONLY. No source code, database, migration, import, publish, booking, commit, push or deployment.
**Style:** Modular monolith (Django). Reuse existing engines; no duplicate booking, pricing, payment, inventory or notification engines.

---

## 0. Executive summary

1. One `Booking` aggregate stays. It gains explicit nullable product foreign keys, `quantity`, and an extended constraint set. No per-product booking engines.
2. `CapacityReservation` keeps a single lifecycle column (`status`) plus a non-null sentinel (`active_key`) that is `1` only while the reservation is committed. The sentinel is not a second status; it exists only to make a portable unique index on MySQL and SQLite.
3. One capacity target per reservation. A check constraint enforces exactly one of `activity_slot`, `experience_session`, `transport_slot`, `guide_availability` is populated, and that `product_type` matches that target.
4. `CapacityReservation` stores both `hold` and `booking` (non-null). The factories call `promote_checkout_hold` before reserving, so `reservation.booking_id == reservation.hold.booking_id`. `CapacityReservation.clean()` and `save()` reject any mismatch. The equality is an application invariant; it cannot be expressed as a portable cross-table database constraint, so direct ORM writes are guarded by the model and by tests.
5. `Activity` keeps one catalogue row. It gains `product_kind` (`ACTIVITY` or `EXCURSION`) and `selling_mode` (`DIRECT` or `SESSION`). An Activity has exactly one capacity owner for a given date and time.
6. Direct Activity booking uses `ActivityAvailabilitySlot`. Experience booking uses `ExperienceSession`. A booking uses one or the other, never both. The Activity's `selling_mode` prevents duplicate capacity ownership.
7. Pricing currency is the product's own currency. There is no FX conversion at booking time in the current code; `base_currency` and `fx_rate` on `Booking` and `PriceSnapshot` stay nullable and are reserved for a future selling-currency override. Cost-sheet FX (component currency to sheet currency) stays in `costing.py`.
8. Tax is read from the product's own `tax_pct` field. `settings.ATLAS["HOTEL_TAX_PCT"]` is not used for any new product and is not used by the hotel path either (hotel uses `Hotel.tax_pct`). It remains dead configuration.
9. `quantity` is separate from `adults`, `children` and `infants`. `quantity` is the capacity unit for unit-sold products (transfer seats, guide days). For person-sold products (activity, experience, excursion) capacity consumption is `adults + children` and `quantity` is fixed at `1`.
10. Guide capacity is a date mutex (`GuideAvailability`) plus time-range overlap checks under `select_for_update`. Full-day, half-day and arbitrary time ranges are all stored as `start_time`/`end_time` on the capacity reservation.
11. `PriceBookRule` allows zero or one product foreign key. A global rule has all null. A product rule has exactly one of `package_version`, `activity`, `transport_service`, `guide`. Precedence: product-specific over global, then PROMO over SEASONAL over BASE, then highest priority, then latest `departure_date_from`, then lowest primary key.
12. Migration order is corrected against the real migration graph. No data migration is required. Rollback after new bookings or reservations exist is not safe and is marked BLOCKED unless manual cleanup is performed first.
13. Current production is SQLite. The supported migration target is MySQL 8.0. MariaDB 10.5+ is supported by Django but is not exercised by this project and is marked unverified.
14. Phase 0.5 is limited to shared booking reference changes. Phase 1B (business data for all 80 packages) is separate from software implementation and can run in parallel with Phase 2 and Phase 3.
15. All 80 sample packages must ultimately become genuine, complete, Published and Bookable, subject only to verified business data.

---

## A. Resolved architecture decisions

### A.1 CapacityReservation

| Decision | Existing (file/model/service) | Proposed change | Database impact | Regression risk | Required verification |
|---|---|---|---|---|---|
| Single lifecycle state | `apps/inventory/models.py` `RoomReservation` has `status` (`ACTIVE`/`RELEASED`/`CONSUMED`) plus nullable `is_active` | Keep `status` as the only lifecycle state on `CapacityReservation`. Do not add an `is_active` boolean. Add `active_marker` (nullable `PositiveSmallIntegerField`, value `1` while committed, `NULL` when released). A check constraint ties it to `status`: `RELEASED` means `active_marker IS NULL`; `ACTIVE` or `CONSUMED` means `active_marker = 1`. `active_marker` is a uniqueness sentinel only and cannot change independently of `status` | New nullable column and check constraint | Misreading `active_marker` as a second status | Unit tests assert the check constraint rejects any mismatch between `status` and `active_marker` |
| One capacity target per reservation | Rev 2 proposed four nullable FKs with no exclusion | Add one `CheckConstraint` requiring exactly one of `activity_slot`, `experience_session`, `transport_slot`, `guide_availability` to be non-null | Check constraint on SQLite and MySQL 8.0.16+ | Constraint blocks legitimate multi-target rows | Migration dry-run on both backends; constraint tests |
| Product type and target consistency | Rev 2 proposed `product_type` plus four FKs with no link | The same `CheckConstraint` requires the populated FK to match `product_type`: `ACTIVITY` or `EXCURSION` with `activity_slot`; `EXPERIENCE` with `experience_session`; `TRANSFER` with `transport_slot`; `GUIDE` with `guide_availability` | Check constraint only | Rule drift between enum and target | Transition and model tests |
| Same Booking as the hold | Rev 2 proposed `hold` and `booking` FKs on `CapacityReservation` | Store both `hold` (non-null, `on_delete=PROTECT`) and `booking` (non-null, `on_delete=PROTECT`). Enforce in `CapacityReservation.clean()`, `save()`, and every reserve service that `reservation.booking_id == reservation.hold.booking_id`. Factories call `promote_checkout_hold(hold, booking)` before the first capacity reservation so the hold already carries the booking | Two FK columns; equality is an application invariant, not a portable database constraint | A direct ORM write can create a mismatch | Service and model tests assert a mismatch raises `ValidationError` |
| Uniqueness and concurrency | `RoomReservation` uses `unique_together (booking_room, stay_date, is_active)`; MySQL has no partial unique index | Use four plain unique indexes, one per target: `(booking, activity_slot, active_marker)`, `(booking, experience_session, active_marker)`, `(booking, transport_slot, active_marker)`, `(booking, guide_availability, active_marker)`. MySQL and SQLite treat NULL as distinct, so any number of `RELEASED` rows is allowed while at most one committed row per booking and target is enforced | Unique indexes on both backends | Duplicate committed rows for the same booking and target | Migration tests on SQLite and MySQL; concurrent insert tests |
| Capacity commitment | `apps/inventory/services.py` `_active_reservations` sums `ACTIVE` and `CONSUMED`; `release()` sets `is_active=None` | Committed quantity = sum of reservation `quantity` where `status IN (ACTIVE, CONSUMED)`. `ACTIVE` holds capacity. `CONSUMED` keeps the capacity sold after confirmation. `RELEASED` removes the capacity from the committed sum | No extra column | Cancelled booking still blocks capacity | Concurrency and cancellation tests |
| Locking order | `reserve_rooms` locks `RoomInventoryDay` rows in ascending date order | Lock the target row with `select_for_update()` in a fixed order: slot or session row first, then guide rows by ascending `(date, id)`. Lock the hold row before changing its status. Never lock a hold after a slot in one code path and the reverse in another | No schema change | Deadlock between booking creation and expiry | Concurrency tests with two workers |

### A.2 ActivityAvailabilitySlot and ExperienceSession

| Decision | Existing (file/model/service) | Proposed change | Database impact | Regression risk | Required verification |
|---|---|---|---|---|---|
| Exact responsibilities | `apps/experiences/models.py` `Activity` (catalogue) and `GuideAvailability` (date flag) | `ActivityAvailabilitySlot` declares a sellable date and optional time for a direct Activity booking. `ExperienceSession` declares a scheduled, sellable occurrence with guide, time range, capacity and optional price override | Two new tables | Confusion about which one to use | Model and service tests |
| Selling mode | No equivalent field | Add `Activity.selling_mode` (`DIRECT` or `SESSION`, default `DIRECT`) | New column with default | Mode set wrongly blocks sales | Admin and API tests |
| Prevent duplicate capacity ownership | No rule today | An Activity with `selling_mode=DIRECT` may have `ActivityAvailabilitySlot` rows and no `ExperienceSession` rows. An Activity with `selling_mode=SESSION` may have `ExperienceSession` rows and no `ActivityAvailabilitySlot` rows. Services and `clean()` reject the opposite combination. Range overlap between two slots or two sessions of the same Activity on the same date is also rejected under an Activity row lock | Application-level only; no cross-table DB constraint | Race condition under concurrent admin edits | Concurrency tests |
| Direct vs session booking | Rev 2 left this as owner decision 1 | Resolved technically: both are supported. The Activity's `selling_mode` decides which capacity model applies. The per-Activity choice is business data and is listed in section J | No schema change beyond `selling_mode` | Owner may want only sessions | J item 1 (confirm or override) |
| Slot uniqueness | `GuideAvailability` uses `unique_together (guide, date)` | `ActivityAvailabilitySlot` unique on `(activity, slot_date, start_time)` with `start_time` non-null (default `00:00` meaning the Activity's default start). `ExperienceSession` unique on `(activity, session_date, start_time)` | Plain unique indexes | MySQL treats NULL as distinct, so `start_time` must not be nullable | Migration tests on both backends |
| Capacity default for zero | `Activity.max_pax` uses `0 = no limit`; slot `capacity` uses `0 = use activity max_pax` | `capacity` must be greater than zero for a sellable slot. A slot or session with `capacity=0` is closed and not sellable. No "inherit" behaviour | Check constraint `capacity__gt=0` for active rows is not possible conditionally; enforce in `clean()` and services | Unlimited sale if zero slips through | Service tests |

### A.3 Pricing

| Decision | Existing (file/model/service) | Proposed change | Database impact | Regression risk | Required verification |
|---|---|---|---|---|---|
| Pricing currency | `apps/packages/services.py` `price_party` uses `pricing.currency` from the cost sheet; `apps/pricing/services.py` `select_price_book` filters by currency | The selling currency is the product's own currency: `PackageVersion` cost sheet currency, `Activity.currency`, `TransportService.currency`, `Guide.currency`. The price book is selected with that currency. No conversion happens at booking time | No schema change | A missing price book in that currency raises `PriceBookNotFound` | Pricing tests per product |
| Cost-sheet FX | `apps/packages/costing.py` `resolve_fx` converts component currencies to the sheet currency | Unchanged. This remains the only FX path in the system today | No change | Component cost FX drift | Existing costing tests |
| Booking FX fields | `Booking.fx_rate`, `Booking.base_currency`, `PriceSnapshot.fx_rate`, `PriceSnapshot.base_currency` exist but are never written in the current code | Retain as nullable. Do not populate them in the new factories. Document them as reserved for a future selling-currency override, which must use `resolve_fx(base=product currency, quote=selling currency, as_of=travel_date)` | No change | Future code must not guess a rate | Code review and tests if override is added |
| Tax source | `PackageVersion.tax_pct`; `Hotel.tax_pct`; `settings.ATLAS["HOTEL_TAX_PCT"]` (seeded, unused in code) | Add `tax_pct` to `Activity`, `Guide` and `TransportService` (default `0.00`). Pricing uses `product.tax_pct`. No fallback to `HOTEL_TAX_PCT` | New columns, default `0.00` | Zero tax may be wrong for a product | Owner sets values; readiness check blocks publish with unset tax if required |
| Service fee | `settings.ATLAS["SERVICE_FEE"]` = `500.00`, applied in `price_party` | Unchanged. All new products add the same global service fee to the subtotal | No change | Fee double counting | Pricing tests |
| Coupon order | `_apply_coupon` in `apps/bookings/services.py` | Unchanged order: base price, price-book rule, tax, service fee, coupon discount on the subtotal, then credit authorisation | No change | Coupon applied after credit | Service tests |
| PriceBookRule matching | `resolve_price` filters by `package_version` only | Extend to filter by `activity`, `transport_service` and `guide` as well, using equality or null | No schema change beyond FKs | Rule matches the wrong product | Pricing tests |
| PriceBookRule precedence | `PRECEDENCE` dict in `apps/pricing/services.py` | Product-specific rule beats a global rule. Then PROMO, SEASONAL, BASE. Then highest `priority`. Then latest `departure_date_from`. Then lowest primary key | No schema change | Ambiguous winner | Pricing tests |
| Immutable snapshot | `PriceSnapshot.save()` raises if `pk` is set | Add nullable FKs `activity`, `experience_session`, `transport_service`, `guide`. Store `quantity` inside `price_components` JSON, not as a new column | New nullable FKs | Snapshot loses product identity | Snapshot tests |
| Experience pricing | New | `price_experience` = session `price_override` if set, otherwise Activity base price, plus guide day rate when a guide is assigned, then the price-book rule for the Activity, then tax, fee, coupon | No schema change | Guide cost not priced | Pricing tests |

### A.4 Quantity and participants

| Decision | Existing (file/model/service) | Proposed change | Database impact | Regression risk | Required verification |
|---|---|---|---|---|---|
| Separate quantity | `Booking` has `adults`, `children`, `infants`, `rooms_total` only | Add `Booking.quantity` (`PositiveSmallIntegerField`, default 1) | New column, default 1 | Existing rows get 1 | Migration dry-run |
| Person-sold products | `Activity.total_for(pax)` uses `max(pax, min_pax)` | Activity, Experience and Excursion capacity consumption = `adults + children`. `quantity` stays 1. Price uses `price_per_person * max(adults + children, min_pax)` | No schema change | Quantity misused as people | Service tests |
| Unit-sold products | Transfer price = `price_per_seat * quantity` (new) | Transfer capacity consumption = `quantity`. Guide capacity consumption = `quantity` GuideAvailability rows (one per date). Participants are informational; validate `quantity >= adults + children` for transfers | No schema change | Participant count differs from seats | Validation tests |
| Infants | `infants` field exists | Infants do not consume capacity by default. This is a stated default, not a verified business rule | No schema change | Wrong capacity for infant-heavy bookings | Owner confirms; see J |
| No duplicate storage | `Booking.rooms_total` already exists for hotels | `quantity` is not used for hotels or packages. `rooms_total` remains the hotel room count. Do not copy `quantity` into `rooms_total` or vice versa | No schema change | Two sources of truth | Model `clean()` rejects a quantity other than 1 for hotels and packages |

### A.5 Guide availability

| Decision | Existing (file/model/service) | Proposed change | Database impact | Regression risk | Required verification |
|---|---|---|---|---|---|
| Full-day, half-day, time range | `GuideAvailability` has `date`, `is_available`, `note` only | Keep `GuideAvailability` as the per-guide per-date mutex and availability flag. Store the reserved time range on `CapacityReservation` (`start_time`, `end_time`) for guide targets only | New columns on `CapacityReservation` | Time range on the wrong row | Model tests |
| Overlap prevention | No overlap check today | Before creating a guide reservation, lock the `GuideAvailability` row with `select_for_update`, then reject if any committed guide reservation for the same guide and date overlaps in time | Application-level under a lock | Race without the lock | Concurrency tests |
| Guide session conflict | `ExperienceSession.guide` is optional | Scheduling an `ExperienceSession` with a guide requires `GuideAvailability.is_available=True` for that date and no overlapping committed guide reservation for that guide. A guide booking rejects a range that overlaps an active session assigned to that guide | Application-level | Session and booking both hold the guide | Service tests |
| Release on cancellation | `cancel_booking` releases holds and calls `release_booking_rooms` | Add `release_booking_capacity(booking)` that releases every committed `CapacityReservation` for the booking, regardless of hold status, and sets them to `RELEASED` | No schema change | Consumed reservations stay committed after cancellation | Cancellation tests |
| Release on hold expiry | `expire_holds` releases room reservations | Extend `expire_holds` to release capacity reservations owned by the expired hold | No schema change | Capacity stays held after expiry | Expiry tests |

### A.6 PriceBookRule

| Decision | Existing (file/model/service) | Proposed change | Database impact | Regression risk | Required verification |
|---|---|---|---|---|---|
| Global rules | `PriceBookRule` has `package_version` only (nullable) | A rule with all product FKs null is global for that price book | No change | Global rule applied to the wrong product | Pricing tests |
| Product-specific rules | Rev 2 adds `activity`, `transport_service`, `guide` | Add the three FKs to `PriceBookRule`. Exactly one of `package_version`, `activity`, `transport_service`, `guide` may be non-null, or all null | New nullable FKs and a check constraint | Multiple FKs populated | Constraint tests |
| No simultaneous product FKs | No rule today | `CheckConstraint`: the count of non-null values among the four product FKs is 0 or 1 | Check constraint | A rule targeting two products | Migration tests |
| Precedence | `resolve_price` sorts by kind, priority, date, pk | Product-specific beats global. Then PROMO, SEASONAL, BASE. Then priority, then `departure_date_from`, then pk | No schema change | Wrong winner | Pricing tests |
| Experience target | New | An experience is priced against the Activity's rules. The guide day rate is a cost component, not a separately ruled product | No schema change | Guide-specific promotion ignored | Documented limitation |

---

## B. Final Booking and product reference constraints

### B.1 Enum and model changes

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

File: `apps/experiences/models.py` (new fields)

```python
class ActivityProductKind(models.TextChoices):
    ACTIVITY = "ACTIVITY", "Activity"
    EXCURSION = "EXCURSION", "Excursion"

class ActivitySellingMode(models.TextChoices):
    DIRECT = "DIRECT", "Direct booking"
    SESSION = "SESSION", "Scheduled sessions only"

product_kind = models.CharField(max_length=12, choices=ActivityProductKind.choices,
                                default=ActivityProductKind.ACTIVITY, db_index=True)
selling_mode = models.CharField(max_length=8, choices=ActivitySellingMode.choices,
                                default=ActivitySellingMode.DIRECT, db_index=True)
tax_pct = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
```

`product_kind` (ACTIVITY or EXCURSION) determines the booking path, the capacity owner and the pricing base. `Activity.category` (`ActivityCategory`) is catalogue display and filtering only and never affects booking, capacity or pricing. An activity is an excursion when `product_kind=EXCURSION`; `ActivityCategory` may still group it for the catalogue.

File: `apps/experiences/models.py` (new models)

```python
class ActivityAvailabilitySlot(UUIDModel, TimeStampedModel):
    activity = models.ForeignKey(Activity, on_delete=models.PROTECT, related_name="availability_slots")
    slot_date = models.DateField(db_index=True)
    start_time = models.TimeField(default=time(0, 0))  # 00:00 = activity default start
    end_time = models.TimeField()  # required; full day is 00:00-23:59
    capacity = models.PositiveSmallIntegerField(default=0)  # 0 = closed
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        unique_together = [("activity", "slot_date", "start_time")]
        constraints = [
            models.CheckConstraint(condition=Q(end_time__gt=models.F("start_time")),
                                   name="ck_activity_slot_time_order"),
            models.CheckConstraint(condition=Q(capacity__gte=0),
                                   name="ck_activity_slot_capacity_nonneg"),
        ]
        indexes = [models.Index(fields=["activity", "slot_date", "is_active"])]
```

```python
class ExperienceSession(UUIDModel, TimeStampedModel):
    activity = models.ForeignKey(Activity, on_delete=models.PROTECT, related_name="sessions")
    guide = models.ForeignKey(Guide, null=True, blank=True, on_delete=models.SET_NULL, related_name="sessions")
    session_date = models.DateField(db_index=True)
    start_time = models.TimeField(default=time(0, 0))
    end_time = models.TimeField()
    capacity = models.PositiveSmallIntegerField(default=0)  # 0 = closed
    price_override = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    is_private = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        unique_together = [("activity", "session_date", "start_time")]
        constraints = [
            models.CheckConstraint(condition=Q(end_time__gt=models.F("start_time")),
                                   name="ck_experience_session_time_order"),
            models.CheckConstraint(condition=Q(capacity__gte=0),
                                   name="ck_experience_session_capacity_nonneg"),
        ]
```

`ExperienceSession` has no currency field; it inherits `Activity.currency`. `price_override` (when set) is in `Activity.currency`. Capacity consumption for a session is `adults + children` against `session.capacity`.

File: `apps/transport/models.py` (new model)

```python
class TransportCapacitySlot(TimeStampedModel):
    transport_service = models.ForeignKey(TransportService, on_delete=models.PROTECT,
                                          related_name="capacity_slots")
    travel_date = models.DateField(db_index=True)
    departure_time = models.TimeField(default=time(0, 0))  # normalised from service.departure_time
    capacity = models.PositiveSmallIntegerField(default=0)  # 0 = closed
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        unique_together = [("transport_service", "travel_date", "departure_time")]
```

File: `apps/transport/models.py` (existing model change)

```python
TransportService.tax_pct = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
```

File: `apps/experiences/models.py` (existing model change)

```python
Guide.tax_pct = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
```

File: `apps/bookings/models.py` (new fields on `Booking`)

```python
activity = models.ForeignKey("experiences.Activity", null=True, blank=True,
                             on_delete=models.PROTECT, related_name="bookings")
experience_session = models.ForeignKey("experiences.ExperienceSession", null=True, blank=True,
                                       on_delete=models.PROTECT, related_name="bookings")
transport_service = models.ForeignKey("transport.TransportService", null=True, blank=True,
                                      on_delete=models.PROTECT, related_name="bookings")
guide = models.ForeignKey("experiences.Guide", null=True, blank=True,
                          on_delete=models.PROTECT, related_name="bookings")
quantity = models.PositiveSmallIntegerField(default=1)
```

Properties:

```python
@property
def is_activity(self) -> bool: return self.product_type == ProductType.ACTIVITY
@property
def is_experience(self) -> bool: return self.product_type == ProductType.EXPERIENCE
@property
def is_transfer(self) -> bool: return self.product_type == ProductType.TRANSFER
@property
def is_guide(self) -> bool: return self.product_type == ProductType.GUIDE
@property
def is_excursion(self) -> bool: return self.product_type == ProductType.EXCURSION
```

File: `apps/bookings/models.py` (new fields on `PriceSnapshot`)

```python
activity = models.ForeignKey("experiences.Activity", null=True, blank=True,
                             on_delete=models.PROTECT, related_name="+")
experience_session = models.ForeignKey("experiences.ExperienceSession", null=True, blank=True,
                                       on_delete=models.PROTECT, related_name="+")
transport_service = models.ForeignKey("transport.TransportService", null=True, blank=True,
                                      on_delete=models.PROTECT, related_name="+")
guide = models.ForeignKey("experiences.Guide", null=True, blank=True,
                          on_delete=models.PROTECT, related_name="+")
```

File: `apps/pricing/models.py` (new fields on `PriceBookRule`)

```python
activity = models.ForeignKey("experiences.Activity", null=True, blank=True,
                             on_delete=models.CASCADE, related_name="price_rules")
transport_service = models.ForeignKey("transport.TransportService", null=True, blank=True,
                                      on_delete=models.CASCADE, related_name="price_rules")
guide = models.ForeignKey("experiences.Guide", null=True, blank=True,
                          on_delete=models.CASCADE, related_name="price_rules")
```

### B.2 Valid and invalid product/FK combinations

Valid combinations (all other product FKs null):

| `product_type` | Required FK | Date fields |
|---|---|---|
| `PACKAGE` non-custom | `package_version` | `departure_date`, `return_date` from the departure |
| `PACKAGE` custom | `quote` | `departure_date`, `return_date` from the quote |
| `HOTEL` | `hotel` | `check_in`, `check_out` |
| `ACTIVITY` | `activity` with `product_kind=ACTIVITY` | `departure_date` = slot date, `return_date` = slot date |
| `EXPERIENCE` | `experience_session` | `departure_date` = session date, `return_date` = session date |
| `TRANSFER` | `transport_service` | `departure_date` = travel date, `return_date` = travel date |
| `GUIDE` | `guide` | `departure_date` = first date, `return_date` = last date |
| `EXCURSION` | `activity` with `product_kind=EXCURSION` | `departure_date` = slot date, `return_date` = slot date |

Invalid combinations raise `ValidationError` in `Booking.clean()` and are blocked by `ck_booking_product_reference`:

- `product_type=HOTEL` with `package_version` set, or `check_in`/`check_out` missing.
- `product_type=PACKAGE` custom without `quote`, or non-custom without `package_version`.
- `product_type=ACTIVITY` with `experience_session` set, or `activity.product_kind != ACTIVITY`.
- `product_type=EXCURSION` with `activity.product_kind != EXCURSION`.
- `product_type=EXPERIENCE` with `activity` set (the activity is reached through `experience_session.activity`).
- Any product type with more than one product FK set.
- `quantity != 1` for `PACKAGE` or `HOTEL`.
- `quantity < 1` for any product.

### B.3 Constraints

File: `apps/bookings/models.py` `Booking.Meta.constraints`

Replace `ck_booking_version_consistency` with `ck_booking_product_reference` (condition shown above). Keep `ck_booking_hotel_states` and `ck_booking_package_states` unchanged: they already forbid hotel-only and package-only statuses for other product types. Add:

```python
models.CheckConstraint(
    condition=Q(quantity__gte=1),
    name="ck_booking_quantity_positive",
),
models.CheckConstraint(
    condition=(~Q(product_type__in=["PACKAGE", "HOTEL"]) | Q(quantity=1)),
    name="ck_booking_quantity_one_for_legacy",
),
```

File: `apps/bookings/models.py` `PriceSnapshot.Meta.constraints` — none beyond application validation, matching the existing note. No new check constraint is required.

File: `apps/pricing/models.py` `PriceBookRule.Meta.constraints` — add:

```python
models.CheckConstraint(
    condition=(
        Q(package_version__isnull=True, activity__isnull=True,
          transport_service__isnull=True, guide__isnull=True)
        | Q(package_version__isnull=False, activity__isnull=True,
            transport_service__isnull=True, guide__isnull=True)
        | Q(package_version__isnull=True, activity__isnull=False,
            transport_service__isnull=True, guide__isnull=True)
        | Q(package_version__isnull=True, activity__isnull=True,
            transport_service__isnull=False, guide__isnull=True)
        | Q(package_version__isnull=True, activity__isnull=True,
            transport_service__isnull=True, guide__isnull=False)
    ),
    name="ck_pricebookrule_single_product_fk",
),
```

### B.4 Transitions

File: `apps/bookings/transitions.py`

Add:

```python
NEW_PRODUCT_COMPLETION_TYPES = frozenset({
    ProductType.ACTIVITY, ProductType.EXPERIENCE, ProductType.TRANSFER,
    ProductType.GUIDE, ProductType.EXCURSION,
})
```

Add matrix entry:

```python
(BookingStatus.CONFIRMED, BookingStatus.COMPLETED): ("service_ended",),
```

Add guard:

```python
def _service_ended(booking) -> bool:
    return booking.return_date is not None and _today() >= booking.return_date
```

In `validate_transition`, reject `(CONFIRMED, COMPLETED)` unless `booking.product_type in NEW_PRODUCT_COMPLETION_TYPES`. In `allowed_next_statuses`, include `COMPLETED` in the `CONFIRMED` candidate list (the existing `is_allowed` filter removes it for package and hotel bookings).

File: `apps/bookings/models.py` `Booking.clean()` — add per-product checks for the five new types, including date presence, FK presence and `product_kind` consistency.

### B.5 Factories

File: `apps/bookings/services.py`

New factories follow `create_package_booking` order: validate availability, price, lock agency credit, create checkout hold, insert booking, coupon, authorise credit, reserve capacity, create snapshot, promote hold, attach travelers, audit, outbox. Every factory calls `promote_checkout_hold(hold, booking)` before its first capacity reservation.

New factories:

- `create_activity_booking`
- `create_experience_booking`
- `create_transfer_booking`
- `create_guide_booking`
- `create_excursion_booking`

Each reserves capacity through the new `apps/inventory/services.py` functions and creates a `PriceSnapshot` with the matching FK.


## C. Capacity and inventory contract

### C.1 New capacity model

File: `apps/inventory/models.py`

```python
class CapacityReservation(TimeStampedModel):
    hold = models.ForeignKey(InventoryHold, on_delete=models.PROTECT,
                             related_name="capacity_reservations")
    booking = models.ForeignKey("bookings.Booking", on_delete=models.PROTECT,
                                related_name="capacity_reservations")
    product_type = models.CharField(max_length=10, choices=ProductType.choices)
    quantity = models.PositiveSmallIntegerField(default=1)
    status = models.CharField(max_length=10, choices=ReservationStatus.choices,
                              default=ReservationStatus.ACTIVE, db_index=True)
    active_marker = models.PositiveSmallIntegerField(null=True, blank=True, default=1)
    activity_slot = models.ForeignKey("experiences.ActivityAvailabilitySlot", null=True, blank=True,
                                      on_delete=models.PROTECT, related_name="reservations")
    experience_session = models.ForeignKey("experiences.ExperienceSession", null=True, blank=True,
                                          on_delete=models.PROTECT, related_name="reservations")
    transport_slot = models.ForeignKey("transport.TransportCapacitySlot", null=True, blank=True,
                                       on_delete=models.PROTECT, related_name="reservations")
    guide_availability = models.ForeignKey("experiences.GuideAvailability", null=True, blank=True,
                                           on_delete=models.PROTECT, related_name="reservations")
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(product_type__in=["ACTIVITY", "EXCURSION"], activity_slot__isnull=False,
                      experience_session__isnull=True, transport_slot__isnull=True,
                      guide_availability__isnull=True)
                    | Q(product_type="EXPERIENCE", experience_session__isnull=False,
                        activity_slot__isnull=True, transport_slot__isnull=True,
                        guide_availability__isnull=True)
                    | Q(product_type="TRANSFER", transport_slot__isnull=False,
                        activity_slot__isnull=True, experience_session__isnull=True,
                        guide_availability__isnull=True)
                    | Q(product_type="GUIDE", guide_availability__isnull=False,
                        activity_slot__isnull=True, experience_session__isnull=True,
                        transport_slot__isnull=True)
                ),
                name="ck_capres_target_matches_product",
            ),
            models.CheckConstraint(
                condition=Q(quantity__gte=1),
                name="ck_capres_quantity_positive",
            ),
            models.CheckConstraint(
                condition=(
                    Q(guide_availability__isnull=True, start_time__isnull=True, end_time__isnull=True)
                    | Q(guide_availability__isnull=False, start_time__isnull=False,
                        end_time__isnull=False, end_time__gt=models.F("start_time"))
                ),
                name="ck_capres_guide_time_range",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="RELEASED", active_marker__isnull=True)
                    | Q(status__in=["ACTIVE", "CONSUMED"], active_marker=1)
                ),
                name="ck_capres_marker_matches_status",
            ),
        ]
        unique_together = [
            ("booking", "activity_slot", "active_marker"),
            ("booking", "experience_session", "active_marker"),
            ("booking", "transport_slot", "active_marker"),
            ("booking", "guide_availability", "active_marker"),
        ]
        indexes = [
            models.Index(fields=["hold", "status"]),
            models.Index(fields=["activity_slot", "status"]),
            models.Index(fields=["experience_session", "status"]),
            models.Index(fields=["transport_slot", "status"]),
            models.Index(fields=["guide_availability", "status"]),
        ]
```

### C.2 Sellability rules

Committed quantity for a target = sum of `quantity` of reservations with `status IN (ACTIVE, CONSUMED)`. `sellable = capacity - committed`. A reservation is allowed only when `capacity > 0`, `is_active=True`, the target date is today or later, and `sellable >= requested_quantity`.

- Activity: `requested_quantity = adults + children`. `capacity` = slot capacity.
- Experience: `requested_quantity = adults + children`. `capacity` = session capacity.
- Transfer: `requested_quantity = Booking.quantity` (seats). Validate `Booking.quantity >= adults + children`. `capacity` = slot capacity.
- Guide: one reservation row per date, `quantity = 1`, `capacity` is not used (the guide is a single resource; overlap check is the real guard). A date is sellable when `GuideAvailability.is_available=True` and no committed reservation overlaps in time.
- Excursion: same as Activity, with `activity.product_kind=EXCURSION`.

Confirmation does not change committed quantity, because the reservation already counts as committed. Cancellation sets every committed reservation for the booking to `RELEASED` (`active_marker=NULL`), which removes it from committed quantity. Hold expiry sets committed reservations on that hold to `RELEASED`.

### C.3 Service invariants

1. `CapacityReservation.booking_id == CapacityReservation.hold.booking_id`. Factories enforce this by calling `promote_checkout_hold(hold, booking)` before the first reservation. `clean()` and `save()` raise `ValidationError` on mismatch.
2. A `CapacityReservation` is created only after the `Booking` row exists.
3. `Booking.departure_date` and `Booking.return_date` mirror the reserved target date (or date range for guide). The voucher and transition guards read those fields.
4. `Activity.selling_mode=DIRECT` activities have no `ExperienceSession` rows. `SESSION` activities have no `ActivityAvailabilitySlot` rows. Services and `clean()` reject the opposite combination. The database cannot enforce this across tables, so it is an application invariant backed by tests.
5. A slot or session with `capacity=0` is closed and never sellable.
6. `InventoryHold` and `CapacityReservation` services are extended:
   - `consume_hold` consumes `capacity_reservations` as well as room reservations.
   - `release_hold` releases `capacity_reservations` on that hold.
   - `expire_holds` releases `capacity_reservations` on expired holds.
   - `release_booking_capacity(booking)` releases every committed capacity reservation for the booking, regardless of hold status. `cancel_booking` calls it.
7. Hold and slot locks are never taken in opposite orders. Slot row first, then hold row, in every path.

### C.4 InventoryHold reuse

`InventoryHold` is not changed. It remains the single hold authority. `CapacityReservation` is a child of `InventoryHold` through `hold`. This keeps one expiry sweep and one promotion path.

### C.5 Room vs capacity difference

- Room inventory is per night and can span multiple nights.
- Activity, experience, transfer and guide capacity is per slot or date.
- Room reservations store `stay_date`; capacity reservations store the target foreign key plus `start_time`/`end_time` for guide.
- Room allotments remain package and agency specific. Capacity slots do not need allotments in Phase 2/3.


## D. Pricing and snapshot contract

### D.1 Pricing currency and FX

1. Product currency: `Activity.currency`, `TransportService.currency`, `Guide.currency`, and the `PackageVersion` cost sheet currency (`PackagePricing.currency`).
2. Price book selection uses the product currency. `select_price_book(segment, currency=product currency, travel_date, booking_date, agency)`. A missing book raises `PriceBookNotFound`.
3. No FX conversion happens at booking time. `Booking.currency` and `PriceSnapshot.currency` equal the product currency. `Booking.base_currency`, `Booking.fx_rate`, `PriceSnapshot.base_currency` and `PriceSnapshot.fx_rate` remain null, matching the existing code where they are never written.
4. Cost-sheet FX stays in `apps/packages/costing.py`: component currencies are converted to the sheet currency with `resolve_fx(base=component currency, quote=sheet currency, as_of=component date)`. `converted_amount`, `fx_rate_value` and `fx_rate_date` are stored on `PackageCostComponent`.
5. If a future selling currency is introduced, it must be a single `resolve_fx(base=product currency, quote=selling currency, as_of=travel_date)` call, stored on both `Booking` and `PriceSnapshot`, and never applied twice. That is a separate change, not part of this contract.

### D.2 PriceBookRule matching and precedence

File: `apps/pricing/services.py` `resolve_price`

New signature:

```python
def resolve_price(
    base_amount,
    *,
    segment,
    currency,
    travel_date,
    booking_date=None,
    agency=None,
    package_version=None,
    activity=None,
    transport_service=None,
    guide=None,
):
```

Matching rules:

- The price book is selected first, by segment, currency and date.
- Candidate rules are `book.rules.filter(is_active=True)` where `applies_on(travel_date)` is true and the rule's product FK is null or equals the supplied product.
- A rule with `package_version` set matches only when `package_version` is supplied and equal.
- A rule with `activity` set matches only when `activity` is supplied and equal.
- A rule with `transport_service` set matches only when `transport_service` is supplied and equal.
- A rule with `guide` set matches only when `guide` is supplied and equal.
- Global rules (all product FKs null) are always candidates.
- An experience is priced with `activity` set to the session's activity. A guide rule does not apply to an experience.

Precedence sort key:

```python
key = (
    0 if not (rule.package_version_id is None and rule.activity_id is None
              and rule.transport_service_id is None and rule.guide_id is None) else 1,  # product-specific first
    -PRECEDENCE.get(rule.kind, 0),
    -rule.priority,
    -(rule.departure_date_from.toordinal() if rule.departure_date_from else 0),
    rule.pk,
)
```

Winner is the first candidate after sorting. At most one rule applies.

### D.3 Tax, service fee and coupon order

1. Read the product base price in the product currency.
2. Compute the priced unit in the product currency.
3. Select the price book and apply the winning rule to the unit price.
4. Multiply by the number of units to get `subtotal_amount`.
5. Tax = `subtotal_amount * product.tax_pct / 100`, quantised to 2 decimals.
6. Service fee = `settings.ATLAS["SERVICE_FEE"]`.
7. `total_amount = subtotal_amount + tax_amount + service_fee_amount`.
8. `_apply_coupon` recalculates `total_amount = subtotal_amount - discount + tax_amount + service_fee_amount` and stores `discount_amount`.
9. Agency credit is authorised on the final total, after the coupon.
10. Store all values on `Booking` and `PriceSnapshot`.

Tax sources:

- Package: `PackageVersion.tax_pct`.
- Hotel: `Hotel.tax_pct`.
- Activity, experience, excursion: `Activity.tax_pct`.
- Transfer: `TransportService.tax_pct`.
- Guide: `Guide.tax_pct`.

`settings.ATLAS["HOTEL_TAX_PCT"]` is not read by any pricing path and is not a fallback for any product.

### D.4 Product base price functions

- Activity: `activity.price_per_person * max(adults + children, activity.min_pax)`. Rule applies to `price_per_person`; subtotal = adjusted unit * `max(adults + children, min_pax)`. `min_pax` affects price only: capacity consumption is always the actual `adults + children` (C.2), even when pricing charges for `min_pax`.
- Experience: session `price_override` per person if set, otherwise `activity.price_per_person`. `price_override` and `activity.price_per_person` are both in `Activity.currency`; `ExperienceSession` has no currency field of its own. A guide assigned to the session is not charged separately by default (see J.2): the guide's day rate is part of the session cost and is not added to the subtotal. If the owner later decides guide is charged separately, the guide becomes a separate booking and `guide.day_rate` is not added here. Rule applies to the activity unit only.
- Transfer: `transport_service.price_per_seat * Booking.quantity`. Rule applies to `price_per_seat`.
- Guide: `guide.day_rate * Booking.quantity` for a full-day booking, or `guide.half_day_rate * Booking.quantity` for a half-day booking. Rule applies to the day rate.
- Excursion: same as Activity.

Cost fields used in `PriceSnapshot.cost_total_amount`:

- Activity: `activity.cost_per_person * priced units`.
- Experience: `activity.cost_per_person * priced units` plus the guide cost if a guide cost field exists (none today; see J).
- Transfer: `transport_service.cost_per_seat * quantity`.
- Guide: `0.00` until a guide cost field exists (see J).
- Package: unchanged (`cost_sheet.final_cost * parties`).

### D.5 Immutable snapshot

File: `apps/bookings/models.py` `PriceSnapshot`

- Add nullable FKs `activity`, `experience_session`, `transport_service`, `guide`.
- Store `quantity` inside `price_components` JSON, not as a new column.
- `save()` continues to raise if `pk` is set.
- `CustomPackageSnapshot` is unchanged and is used only for quote conversions.

### D.6 Snapshot hash

`PriceSnapshot.compute_hash` already includes `price_components` and `price_book`. No change is required. New product snapshots include their product identity in `price_components`.


## E. Guide availability contract

### E.1 Model and mutex

File: `apps/experiences/models.py` `GuideAvailability` is unchanged:

```python
class GuideAvailability(TimeStampedModel):
    guide = models.ForeignKey(Guide, on_delete=models.CASCADE, related_name="availability")
    date = models.DateField()
    is_available = models.BooleanField(default=True)
    note = models.CharField(max_length=120, blank=True)

    class Meta:
        unique_together = [("guide", "date")]
```

`GuideAvailability` is the per-guide per-date mutex. A guide booking requires an existing row with `is_available=True` for every date it covers. A missing row means not available. The service must `get_or_create` the row before locking it, exactly as `get_or_create_inventory_day` does for room nights, so that two concurrent first bookings for the same guide and date do not fail on a missing row or deadlock on insert.

### E.2 Time ranges

`CapacityReservation.start_time` and `end_time` are non-null for guide targets. They define the reserved window on that date:

- Full day: `00:00` to `23:59`.
- Half day: any range shorter than a full day, supplied by the request. The service does not impose fixed AM/PM times.
- Time range: any range with `start_time < end_time`.

`Booking.quantity` is the number of days covered. One `CapacityReservation` row exists per date, each with `quantity=1` and that date's window. A multi-day booking requires `GuideAvailability.is_available=True` for every date it covers; if any date is missing or unavailable, the whole booking is rejected (no partial booking).

### E.3 Overlap prevention

Under `select_for_update` on the `GuideAvailability` row for that guide and date:

1. Reject if `is_available=False` or the row is missing.
2. Reject if any committed guide reservation for the same guide and date overlaps in time: `existing.start_time < new.end_time and existing.end_time > new.start_time`.
3. Reject if an active `ExperienceSession` with the same guide and date overlaps in time, where the session is active. Whether an unsold session blocks guide bookings is a business decision; the contract default is that any active session blocks. See J.
4. Insert the reservation row with `status=ACTIVE`, `active_marker=1`.

Lock order for a multi-day booking: dates in ascending order, one `GuideAvailability` row at a time. Hold row is locked after the last date row and before the reservation insert.

### E.4 Release behavior

- Cancellation: `release_booking_capacity(booking)` sets every committed guide reservation for the booking to `RELEASED` (`active_marker=NULL`), regardless of hold status.
- Hold expiry: `expire_holds` releases capacity reservations on the expired hold.
- A cancelled guide booking frees every date and time window it held.
- There is no partial-day release. A booking cancellation releases whole days.

### E.5 Guide in experience sessions

Scheduling an `ExperienceSession` with a guide requires `GuideAvailability.is_available=True` for the session date and no overlapping committed guide reservation for that guide. Creating the session does not create a `CapacityReservation`; the guide is committed by the session existence. When a guide booking conflicts with an active session, the booking is rejected.


## F. Verified migration dependency graph

### F.1 Actual graph facts verified by inspection

- `apps/bookings/migrations/0001_initial.py` depends on `agencies 0001`, `hotels 0001`, `packages 0002`, `pricing 0001`, `quotes 0001`, user.
- `apps/packages/migrations/0001_initial.py` depends on `destinations 0001`, `experiences 0001`.
- `apps/packages/migrations/0002_initial.py` depends on `experiences 0001`, `hotels 0001`, `packages 0001`, `pricing 0001`, `transport 0001`, user.
- `apps/pricing/migrations/0001_initial.py` depends on `agencies 0001`, `packages 0001`, user.
- `apps/inventory/migrations/0001_initial.py` depends on `agencies 0001`, `bookings 0001`, `hotels 0001`, `packages 0002`, user.
- `apps/agencies/migrations/0002_...py` depends on `agencies 0001`, `bookings 0004`, user.
- `apps/agencies/migrations/0003_alter_agency_options.py` depends on `agencies 0002`.
- `apps/experiences/migrations/0001_initial.py` depends on `agencies 0001`, `destinations 0001`.
- `apps/transport/migrations/0001_initial.py` depends on `agencies 0001`, `destinations 0001`.
- `apps/quotes/migrations/0002_quoterequest_idempotency_key.py` depends on `quotes 0001`.

These facts fix the order: `experiences 0001` and `transport 0001` are roots; `packages 0001` needs `experiences 0001`; `pricing 0001` needs `packages 0001`; `packages 0002` needs `pricing 0001`, `experiences 0001`, `transport 0001`, `hotels 0001`; `bookings 0001` needs `packages 0002`, `pricing 0001`, `quotes 0001`, `hotels 0001`, `agencies 0001`; `inventory 0001` needs `bookings 0001`, `packages 0002`, `hotels 0001`, `agencies 0001`; `agencies 0002` needs `bookings 0004`.

### F.2 Corrected migration order

| Order | App | Migration | Depends on |
|---|---|---|---|
| 1 | experiences | `0002_activity_kind_mode_tax_and_capacity` | experiences `0001` |
| 2 | transport | `0002_tax_and_capacity_slots` | transport `0001` |
| 3 | pricing | `0002_pricebook_rule_product_refs` | pricing `0001`, experiences `0002`, transport `0002` |
| 4 | inventory | `0003_capacity_reservation` | inventory `0002`, experiences `0002`, transport `0002`, bookings `0004` |
| 5 | bookings | `0005_product_refs_quantity_and_constraints` | bookings `0004`, experiences `0002`, transport `0002`, packages `0008`, quotes `0002` |

Core enum changes are code-only and need no migration. `packages` and `quotes` are not changed by this contract.

### F.3 Existing-row default population

- `Activity.product_kind` default `ACTIVITY`: existing rows become `ACTIVITY`.
- `Activity.selling_mode` default `DIRECT`: existing rows become `DIRECT` with no slots, so they are not bookable until slots are added.
- `Activity.tax_pct` default `0.00`: existing rows get zero tax until the owner sets a value.
- `TransportService.tax_pct` default `0.00`.
- `Guide.tax_pct` default `0.00`.
- `Booking.quantity` default `1`: existing rows get `1`.
- `Booking` new FKs default null: existing rows stay valid.
- `PriceSnapshot` new FKs default null: existing rows stay valid.
- `PriceBookRule` new FKs default null: existing rules with `package_version` stay package-specific; rules with all null become global.
- No data migration is required. All new tables start empty.

### F.4 Rollback

Reverse order: bookings `0005`, inventory `0003`, pricing `0002`, transport `0002`, experiences `0002`.

- Reversing bookings `0005` drops the new FKs and `quantity` and restores the original `ck_booking_version_consistency`. If any new-product booking exists, the restored constraint fails and the migration fails. Rollback is not safe in that case.
- Reversing inventory `0003` drops `CapacityReservation`. It must run before experiences `0002` and transport `0002` are reversed, otherwise reservation rows still reference slot rows.
- Reversing pricing `0002` drops the product FKs. Rules that targeted an activity, transport service or guide lose that targeting and become global for their price book. That changes pricing if any such rule exists.
- Reversing experiences `0002` or transport `0002` drops slots, sessions and the new product fields. It fails if any reservation still references a slot or session.
- SQLite supports DDL rollback (`can_rollback_ddl=True`). MySQL does not (`can_rollback_ddl=False`); a failed migration can leave a partial schema and needs manual DDL recovery.
- Conclusion: rollback is only safe before any new-product data exists. After new bookings, capacity reservations, slots or sessions exist, rollback requires manual cleanup (archive or delete those rows) and is a destructive action that needs explicit owner approval.


## G. Backend compatibility matrix

### G.1 Current production

- Engine: SQLite 3 (version 3.45.1 in the development environment; production version not verified).
- Settings: `DJANGO_DB_ENGINE=sqlite` (default). Database file is `db.sqlite3` or `DJANGO_DB_PATH`.
- Pragmas: WAL, `synchronous=FULL`, `foreign_keys=ON`, busy timeout 30000 ms, transaction mode `IMMEDIATE`.
- `can_rollback_ddl=True`.
- SQLite does not enforce `SELECT ... FOR UPDATE` (it is a no-op). Concurrency is serialised by the database write lock.
- SQLite supports check constraints and partial indexes.
- Production database was not directly queried in this revision.

### G.2 Supported target: MySQL 8.0

- Settings: `DJANGO_DB_ENGINE=mysql`. Django backend `django.db.backends.mysql` with PyMySQL 1.2.4.
- Django minimum version: MySQL 8.0.11. Check constraints are enforced from 8.0.16 (`supports_table_check_constraints`). This contract requires MySQL 8.0.16 or later.
- Collation: `utf8mb4_0900_ai_ci` (MySQL 8 only). Charset `utf8mb4`.
- Isolation level: `read committed`.
- SQL mode: `STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION`.
- `can_rollback_ddl=False` (DDL is not transactional).
- `has_select_for_update_skip_locked=True` on MySQL 8.0.
- JSON fields supported.
- NULL is distinct in unique indexes.

### G.3 MariaDB

- Django minimum version: MariaDB 10.5 (`minimum_database_version`).
- `has_select_for_update_skip_locked=True` only from MariaDB 10.6.
- Check constraints enforced from MariaDB 10.2.1.
- The configured test collation `utf8mb4_0900_ai_ci` is a MySQL 8 collation and is not available on MariaDB. The settings would need a MariaDB-specific collation and test name before MariaDB can be used.
- MariaDB is not a configured engine branch and is not exercised by this project. It is marked unverified. No claim of MariaDB support is made.

### G.4 PostgreSQL

- Not supported. `atlas/settings.py` raises `ImproperlyConfigured` for any engine other than `sqlite` or `mysql`.

### G.5 Backend-specific test requirements

1. Run `manage.py check` and `makemigrations --check --dry-run` on SQLite before every commit.
2. Run the new model, constraint and service tests on SQLite and on MySQL 8.0.16+.
3. Run concurrency tests on MySQL 8.0 for true row-lock behaviour. On SQLite, assert serialised behaviour (one succeeds, one fails) under the write lock.
4. Run migration forward and reverse on a disposable SQLite database and a disposable MySQL 8.0 database. Never on production.
5. Do not claim a constraint works on MySQL unless it was tested on MySQL. SQLite-only evidence is not sufficient for MySQL claims.


## H. Updated test matrix

### H.1 Unit tests

- `ProductType` new values and `Booking` property methods.
- `Activity.product_kind`, `Activity.selling_mode`, `Activity.tax_pct`.
- `ExperienceSession`, `ActivityAvailabilitySlot`, `TransportCapacitySlot` constraints and uniqueness.
- `CapacityReservation` check constraints: target matches product, guide time range, marker matches status, quantity positive.
- `PriceBookRule` single-product-FK constraint.
- `resolve_price` with `activity`, `transport_service` and `guide` parameters.
- Transition guards per product type, including `CONFIRMED -> COMPLETED` for new types only.
- `active_marker` consistency with `status`.

### H.2 Service tests

- Create booking for each product type.
- Idempotent replay returns the same booking.
- Insufficient capacity raises before any booking row is created.
- Coupon application for each product type.
- Cancellation and refund for each product type, including `release_booking_capacity`.
- Confirmation consumes holds and reservations.
- Hold expiry releases capacity.
- Guide overlap rejection for same guide and date.
- Activity slot overlap rejection for same activity and date.
- Selling mode prevents mixing slots and sessions.
- `CapacityReservation.booking_id == hold.booking_id` invariant.

### H.3 Concurrency tests

- Two concurrent activity bookings for the last slot: one succeeds, one fails with `InsufficientInventory`.
- Two concurrent guide bookings for the same date and overlapping time: one succeeds, one fails.
- Two concurrent transfer bookings for the last seats: one succeeds, one fails.
- Double submit with the same idempotency key returns one booking.
- Hold expiry sweep does not deadlock with booking creation.
- Guide multi-day booking locks dates in ascending order.

### H.4 Regression tests

- Existing package booking tests still pass.
- Existing hotel booking tests still pass.
- Existing API contract tests still pass.
- Existing migration check remains clean on SQLite.
- Migration check passes on MySQL.
- `manage.py check` passes with 0 issues.

### H.5 Business data tests

- No test may invent prices, hotel contracts, departure dates or supplier availability.
- Sample packages remain non-bookable until readiness checks pass.
- `from_price` remains null for sample packages.
- Activity, experience, transfer and guide products are not sellable until `tax_pct`, capacity and availability data are set by the owner.


## I. Final dependency-based roadmap

### I.1 Phase 0 — Foundations (complete)

Shared auth, booking aggregate, payments, notifications, inventory, pricing, quotes, suppliers and destinations.

### I.2 Phase 0.5 — Shared booking reference changes

Scope is limited to the shared contract. No product factories, APIs, templates, admin pages or business data.

1. Extend `ProductType` and `ReservationSource`.
2. Add `Activity.product_kind`, `Activity.selling_mode`, `Activity.tax_pct`.
3. Add `Guide.tax_pct`, `TransportService.tax_pct`.
4. Add `ExperienceSession`, `ActivityAvailabilitySlot`, `TransportCapacitySlot`.
5. Add `CapacityReservation`.
6. Add `Booking` product FKs and `quantity`.
7. Add `PriceSnapshot` product FKs.
8. Add `PriceBookRule` product FKs and single-FK constraint.
9. Replace `ck_booking_version_consistency` with `ck_booking_product_reference` and add quantity constraints.
10. Add transition guard for `CONFIRMED -> COMPLETED` for new product types.
11. Extend inventory services: `consume_hold`, `release_hold`, `expire_holds` and `release_booking_capacity`.

### I.3 Phase 1A — Package software readiness

1. Confirm publish readiness checks end to end.
2. Confirm the package booking flow end to end.
3. Confirm sample catalogue safety.

No schema change beyond Phase 0.5.

### I.4 Phase 1B — Package business data completion

1. For each of the 80 sample packages: set category (including holiday classification), genuine itinerary and components, hotel contracts, departures with dates and seats, cost sheet with selling prices, tax, and publish through `PackageVersion.publish`.
2. Pass `version_readiness` for each package.
3. Remove `is_sample` only after readiness passes.
4. Publish only verified packages.

All 80 sample packages must ultimately become genuine, complete, Published and Bookable. This phase depends on owner-provided business data and does not block Phase 2 or Phase 3 software work.

### I.5 Phase 2 — Activities and Experiences

Dependencies: Phase 0.5.

1. Add `Activity.product_kind` and `Activity.selling_mode` data (business data).
2. Add activity and experience pricing (`price_activity`, `price_experience`).
3. Add booking factories (`create_activity_booking`, `create_experience_booking`).
4. Add capacity reservation integration.
5. Add APIs, templates and admin.
6. Add tests.

### I.6 Phase 3 — Destination-based Services

Dependencies: Phase 0.5. Can run in parallel with Phase 2.

1. Reuse `TransportService` for transfers.
2. Reuse `Guide` and `GuideAvailability` for guides.
3. Reuse `Activity` with `product_kind=EXCURSION` for excursions.
4. Add transport capacity slots.
5. Add pricing and booking factories.
6. Add APIs, templates and admin.
7. Add tests.

### I.7 Phase 4 — Holiday package classification

Dependencies: Phase 1A.

1. Classify holiday packages through `PackageCategory`.
2. Add holiday-specific price book rules by package version if needed.
3. Add family and couple rules only after owner approval.

### I.8 Phase 5 — Unified discovery

Dependencies: Phases 2, 3 and 4.

1. Extend unified search to transfers, guides and excursions.
2. Add destination pages that show all product types.
3. Add comparison and filtering.

### I.9 Phase 6 — Launch hardening

Dependencies: all previous phases.

1. Live payment gateway integration.
2. Notification configuration and monitoring.
3. Performance and security audit.
4. Production readiness.

### I.10 Dependency graph

```text
Phase 0 -> Phase 0.5 -> Phase 1A
Phase 0.5 -> Phase 2 -> Phase 5 -> Phase 6
Phase 0.5 -> Phase 3 -> Phase 5 -> Phase 6
Phase 1A -> Phase 1B
Phase 1A -> Phase 4 -> Phase 5
```

Phase 2 and Phase 3 share the Phase 0.5 booking reference changes and should be implemented together where those changes are involved. Phase 1B and the per-product business data run in parallel with Phase 2 and Phase 3.


## J. Remaining owner/business decisions

All items below are BLOCKED on owner input. The software contract does not invent a value for any of them.

1. **BLOCKED — Activity selling mode assignment.** Which activities are `DIRECT` and which are `SESSION`. The model supports both; each Activity row must be set from verified catalogue data.
2. **BLOCKED — Guide inclusion in experience price.** Is the guide's day rate included in `ExperienceSession.price_override` or charged separately? The contract default is "not charged separately" (guide is part of session cost) until the owner decides.
3. **BLOCKED — Tax rates for new products.** `Activity.tax_pct`, `TransportService.tax_pct`, `Guide.tax_pct` values. Architecture reads the field; the value is business data.
4. **BLOCKED — Capacity default for zero.** Contract treats `capacity=0` as closed. Owner must confirm or supply a default capacity source.
5. **BLOCKED — Infants and capacity.** Contract default: infants do not consume capacity. Owner must confirm.
6. **BLOCKED — Guide half-day definition and minimum booking duration.** Contract stores any supplied time range; business rules for what counts as half-day are not defined.
7. **BLOCKED — Unsold session blocking guide bookings.** Contract default: any active session with a guide blocks a guide booking in that time range. Owner must confirm.
8. **BLOCKED — Cancellation and penalty tiers for new products.** `_cancellation_policy` currently falls back to package tiers. Product-specific tiers are required.
9. **BLOCKED — Automatic completion.** Whether a confirmed new-product booking completes automatically after the service date or only by staff action. The guarded transition exists either way.
10. **RESOLVED (Rev 4) — Guide cost field.** `Guide` has selling rates (`day_rate`, `half_day_rate`, `currency`) but no internal cost field (`cost_per_person`). `PriceSnapshot.cost_total_amount` for a guide booking is `0.00` until the owner supplies an internal cost field; selling price uses `day_rate`/`half_day_rate`. No BLOCKED item remains for pricing.
11. **BLOCKED — Payment gateway, notification provider and worker configuration.** Required for launch hardening.
12. **BLOCKED — DMC/operator entity.** Separate entity or `Supplier`.
13. **BLOCKED — Holiday package classification of the 80 sample packages.**
14. **BLOCKED — Multi-item cart.** Determines whether booking line items are needed later.
15. **BLOCKED — Production database backend and SQLite version.** Settings default to SQLite; the production SQLite version is unverified. Confirm the production engine and version before claiming compatibility.
16. **RESOLVED (Rev 4) — Excursion classification.** `Activity.product_kind` alone is sufficient: it determines the booking path, capacity owner and pricing base. `ActivityCategory` is catalogue display and filtering only (see B.1). No separate excursion category is required.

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
| `apps/experiences/models.py` | Add `product_kind`, `selling_mode`, `tax_pct`, `ExperienceSession`, `ActivityAvailabilitySlot` | destinations, agencies | Duplicate catalogue products | Model tests |
| `apps/transport/models.py` | Add `tax_pct`, `TransportCapacitySlot` | transport `0001` | Slot mismatch | Service tests |
| `apps/inventory/models.py` | Add `CapacityReservation` | experiences, transport, bookings | Overbooking | Concurrency tests |
| `apps/inventory/services.py` | Extend consume, release and expiry; add `release_booking_capacity` | bookings | Hold expiry races | Concurrency tests |
| `apps/bookings/models.py` | Add product FKs, `quantity`, constraints, `PriceSnapshot` FKs | experiences, transport, packages, quotes | Existing booking rows | Migration and regression tests |
| `apps/bookings/services.py` | Add product factories and shared helper reuse | inventory, pricing, agencies | Factory divergence | Service tests |
| `apps/bookings/transitions.py` | Add product guards and completion guard | bookings | Invalid transitions | Transition tests |
| `apps/pricing/models.py` | Add product FKs to `PriceBookRule` | experiences, transport, packages | Pricing mismatch | Pricing tests |
| `apps/pricing/services.py` | Extend `resolve_price` with product parameters | pricing models | Pricing mismatch | Pricing tests |
| `apps/finance/services.py` | Extend voucher product names and dates | bookings | Voucher errors | Finance tests |
| `apps/bookings/admin.py` | Display new product types | bookings | Admin errors | Admin smoke tests |
| `apps/*/api_views.py` and serializers | Add product endpoints | bookings, pricing, inventory | API contract drift | API tests |

## L. Revision 3 → Revision 4 correction matrix

| # | Review finding (Revision 3 → Revision 4) | Section(s) affected | Change |
|---|---|---|---|
| 1 | Precedence sort key was inverted: global rules sorted before product-specific rules. | D.2 | Sort key first element changed to `0 if product-specific else 1` so product-specific rules win regardless of kind or priority. |
| 2 | `GuideAvailability` rows were assumed to exist before locking; concurrent first bookings could fail or deadlock. | E.1 | Service must `get_or_create` the `GuideAvailability` row before locking, matching `get_or_create_inventory_day`. |
| 3 | Experience guide cost default conflicted with D.4, which added `guide.day_rate` to the subtotal. | D.4, J.2 | Default is "not charged separately"; `guide.day_rate` is not added to the experience subtotal. If charged separately, guide is a separate booking. |
| 4 | Minimum-pax pricing vs capacity consumption was not stated. | D.4, C.2 | `min_pax` affects price only; capacity consumption is always actual `adults + children`. |
| 5 | Multi-day guide bookings did not state that every covered date must be available. | E.2 | A multi-day booking requires `GuideAvailability.is_available=True` for every date; otherwise the whole booking is rejected. |
| 6 | `Activity.product_kind` vs `Activity.category` responsibility was unclear. | B.1, J.16 | `product_kind` determines booking path, capacity owner and pricing base; `category` is display/filter only. J.16 resolved. |
| 7 | `ExperienceSession` currency and capacity consumption were not stated. | B.1, D.4 | `ExperienceSession` has no currency field (inherits `Activity.currency`); `price_override` is in `Activity.currency`; capacity consumption is `adults + children`. |
| 8 | Guide cost recording was marked BLOCKED, but `Guide` has no internal cost field (only selling rates). | D.4, J.10 | `PriceSnapshot.cost_total_amount` for guide is `0.00` until an internal cost field exists; selling price uses `day_rate`/`half_day_rate`. J.10 resolved. |

### Final report

**Created report path:** `/workspace/chats/bdc2441bbbe2116719f56778/docs/MASTER_BOOKING_ARCHITECTURE_CONTRACT_REVISION_4.md`

**Actual files/models inspected:**

- `apps/core/enums.py`
- `apps/bookings/models.py`
- `apps/bookings/services.py`
- `apps/bookings/transitions.py`
- `apps/packages/models.py`
- `apps/packages/services.py`
- `apps/packages/readiness.py`
- `apps/packages/costing.py`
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
- `apps/hotels/models.py`
- `apps/hotels/services.py`
- `apps/core/search.py`
- `apps/bookings/migrations/0004_booking_state_constraints.py`
- `apps/packages/migrations/0004_database_immutability_triggers.py`
- `apps/packages/migrations/0005_archived_version_immutability.py`
- `atlas/settings.py`
- `docs/MASTER_BOOKING_ARCHITECTURE_CONTRACT_REVISION_2.md`

**Resolved issues:**

- CapacityReservation duplicate active state replaced by `active_marker` tied to `status` by a check constraint.
- One capacity target per reservation enforced by a check constraint.
- Product type and capacity target consistency enforced by a check constraint.
- InventoryHold and CapacityReservation reference the same Booking through both FKs plus a service/model invariant.
- MySQL/MariaDB-compatible uniqueness uses a portable sentinel column, not a partial index.
- ActivityAvailabilitySlot and ExperienceSession responsibilities defined; selling mode prevents duplicate capacity ownership.
- Direct vs session booking resolved: both supported, selected per Activity by `selling_mode`.
- Pricing currency is the product currency; no FX at booking time; cost-sheet FX is the only FX path.
- PriceBookRule matching and precedence defined, including single-product-FK constraint.
- Tax comes from the product's own `tax_pct`; `HOTEL_TAX_PCT` is not used.
- Quantity is separate from participants; capacity consumption rules defined per product.
- Guide availability supports full-day, half-day and time ranges with overlap prevention.
- Guide release on cancellation and hold expiry defined.
- Migration dependencies corrected against the actual migration graph.
- Existing-row defaults and rollback limits documented.
- SQLite vs MySQL vs MariaDB compatibility separated and version assumptions verified against Django 5.2.
- Phase 0.5 boundaries clarified; business data separated from software implementation.
- All 80 packages remain required to become Published and Bookable subject to verified business data.

**Unresolved / BLOCKED:**

- Section J now lists 14 BLOCKED owner/business decisions; items 10 and 16 were resolved in Revision 4 (guide cost field; excursion classification). No code value was invented for the remaining blocked items.

**Verification evidence:**

- `manage.py check` completed with 0 issues.
- `makemigrations --check --dry-run` reported no changes.
- Django 5.2.19, Python 3.12.3, PyMySQL 1.2.4, SQLite 3.45.1.
- Migration dependency graph inspected from all migration files.
- Django MySQL backend feature checks: MySQL 8.0.11 minimum, check constraints from 8.0.16, skip locked from MySQL 8.0 or MariaDB 10.6.
- No source code, migration, database write, import, publish, booking, commit, push or deployment was performed.

**Status:** PASS for the read-only architecture revision deliverable. Implementation remains BLOCKED pending explicit owner approval.

