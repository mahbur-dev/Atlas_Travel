# Revision 1.2 — Audit Resolutions (Normative)

**Version:** 1.2
**Status:** Approved for implementation
**Supersedes:** the conflicting statements listed in §17
**Applies to:** Phases 01–04 implementation

---

## 1. Purpose and authority

This document is the normative resolution of the Phase 00 audit (items C-01…C-06 and M-01…M-06). Where this document and an earlier statement disagree, **this document wins** and the earlier statement is withdrawn (§17).

Each resolution states: the problem, the model, the algorithm, the constraints, and the tests that prove it. Implementation follows this document exactly; the Django code and the test IDs in §16 are the executable form of these rules.

---

## 2. C-01 — Inventory hold and payment window lifecycle

### 2.1 Problem

Revision 1.1 carried two unrelated timers — a 20-minute inventory hold and a 24-hour payment window — without defining how they interact. That left undefined what happens when a payment callback arrives after the hold expires, or when duplicate callbacks arrive.

### 2.2 The two windows are different objects

| Window | Object | Default | Purpose |
|---|---|---|---|
| Checkout hold | `InventoryHold` (`kind = CHECKOUT`) | 20 minutes | Reserve inventory while the customer is on the checkout page, before a `Booking` exists |
| Booking payment window | `InventoryHold` (`kind = BOOKING`) | 24 hours | Keep inventory reserved while the customer pays |

`InventoryHold` is the **single authority** on whether inventory is reserved. A hold owns one or more `RoomReservation` rows (and package seat reservations). `RoomReservation` rows carry no independent expiry of their own; they are released only by the hold that owns them, or by explicit cancellation.

```
InventoryHold
  id, public_id
  kind            ENUM('CHECKOUT','BOOKING')
  status          ENUM('ACTIVE','CONSUMED','EXPIRED','RELEASED')
  booking_id      FK booking NULL while kind = CHECKOUT
  cart_token      CHAR(64) NULL          -- checkout holds are keyed by cart, not booking
  expires_at      DATETIME
  extended_count  SMALLINT default 0
  created_at, updated_at
  UNIQUE (cart_token) WHERE status='ACTIVE' AND kind='CHECKOUT'
```

### 2.3 State machine

```
                 create checkout hold
  (none) ─────────────────────────────► ACTIVE(kind=CHECKOUT, t+20m)
                                            │
              booking created               │ cart abandoned / t+20m
        ┌───────────────────────────────────┤
        ▼                                   ▼
  ACTIVE(kind=BOOKING, t+24h)           EXPIRED  ── inventory released ──►
        │
        ├── payment success (hold valid) ──► CONSUMED ── booking CONFIRMED
        ├── payment failed ───────────────► stays ACTIVE until expiry (customer may retry)
        ├── customer cancels ─────────────► RELEASED ── inventory released
        └── t+expires_at ─────────────────► EXPIRED ── inventory released, booking EXPIRED
```

### 2.4 Transitions and rules

| ID | Rule |
|---|---|
| HL-01 | Every `RoomReservation` belongs to exactly one `InventoryHold`. A reservation with no hold is a defect caught by consistency check Q-04 (§14). |
| HL-02 | A `Booking` in `PENDING_PAYMENT` **must** have an `ACTIVE` or `CONSUMED` hold. `CONSUMED` holds never expire. |
| HL-03 | Checkout hold lifetime = `CHECKOUT_HOLD_MINUTES` (default 20). It is not renewable. |
| HL-04 | Booking payment window = `PAYMENT_WINDOW_HOURS` (default 24) from `booking.created_at`. |
| HL-05 | Payment initiation extends the hold **once** by `PAYMENT_HOLD_EXTENSION_MINUTES` (default 30), never past `created_at + PAYMENT_WINDOW_HOURS`, never if `extended_count >= PAYMENT_HOLD_MAX_EXTENSIONS` (default 2). Extension is recorded on the hold and in the audit log. |
| HL-06 | Extension never resurrects an `EXPIRED` or `RELEASED` hold. |
| HL-07 | Confirmation requires, inside one transaction: hold is `ACTIVE`, `expires_at > now()`, every owned reservation `status='ACTIVE'`, and ledger rows still `AVAILABLE`/`RESERVED` for this hold. Otherwise confirmation is refused with `INVENTORY_HOLD_EXPIRED`. |
| HL-08 | Expiry is executed by a Celery beat job (`inventory.expire_holds`, every 60 s) **and** lazily by any reader of the hold. Both paths are idempotent. |
| HL-09 | Release is `UPDATE ... WHERE status='ACTIVE'` guarded; concurrent release/consume resolves to exactly one winner. |

### 2.5 Payment callbacks

Ordering is not guaranteed and duplicates are normal. Every gateway callback is stored before it is interpreted.

```
PaymentEvent
  id, gateway, event_id, event_type
  payload_hash, payload JSON
  received_at, processed_at NULL
  outcome ENUM('APPLIED','IGNORED_DUPLICATE','IGNORED_STALE','REQUIRES_RECONCILIATION','REJECTED')
  UNIQUE (gateway, event_id)
```

| ID | Rule |
|---|---|
| HL-10 | `INSERT` into `PaymentEvent` is the idempotency gate: duplicate `(gateway, event_id)` raises `IntegrityError` → response `200 OK` with `outcome=IGNORED_DUPLICATE`, no side effects. |
| HL-11 | Applying a success event uses a conditional update on the `Payment` row (`status='PENDING' → 'SUCCEEDED'`). Zero rows updated means it was already applied → `IGNORED_DUPLICATE`. |
| HL-12 | A success event for a booking whose hold is `EXPIRED`/`RELEASED` never confirms. The booking becomes `PAYMENT_RECEIVED_UNFULFILLED`, the money is recorded, and an automatic `Refund` (`reason='INVENTORY_LOST'`, `status='PENDING'`) is created for the full amount. |
| HL-13 | A failure event for an already `SUCCEEDED` payment is `IGNORED_STALE` and raises an operations alert; it never downgrades a confirmed booking. |
| HL-14 | Callbacks are acknowledged with `200` only after the database transaction commits; errors return `5xx` so the gateway retries. |
| HL-15 | Late success after the booking was customer-cancelled follows HL-12 (refund), with `reason='BOOKING_CANCELLED'`. |

### 2.6 Configuration

| Setting | Default | Admin editable |
|---|---|---|
| `CHECKOUT_HOLD_MINUTES` | 20 | yes |
| `PAYMENT_WINDOW_HOURS` | 24 | yes |
| `PAYMENT_HOLD_EXTENSION_MINUTES` | 30 | yes |
| `PAYMENT_HOLD_MAX_EXTENSIONS` | 2 | yes |
| `HOLD_EXPIRY_SWEEP_SECONDS` | 60 | no |

---

## 3. C-02 — Package capacity: passenger-space computation

### 3.1 Problem

`sellable = min(seat_sellable, room_sellable)` compared **passengers** with **rooms**. The units are incompatible, so the result was meaningless whenever a room held more than one passenger (i.e. always).

### 3.2 Unit of sale: the party

Packages are sold in **parties**. A party is the package's configured occupancy profile:

```
PartyProfile = (adults, children, rooms)
  default: (2, 1, 1)   -- two adults, one child, one room
```

Everything is converted into **parties** before any minimum is taken.

```
seat_parties        = floor(seat_capacity / party_pax)          party_pax = adults + children
room_parties(night) = floor(sellable_rooms(room_type, night) / party_rooms)
package_parties     = min(seat_parties, min over every (hotel, night) of room_parties(night))
sellable_passengers = package_parties × party_pax
```

A package spanning several hotels and nights is constrained by its **worst night**, not by an average; each hotel stay segment contributes every night it occupies.

### 3.3 Algorithm

```
function package_capacity(package_version, departure, as_of):
    pp        = package_version.party_profile            # (adults, children, rooms)
    party_pax = pp.adults + pp.children
    if party_pax <= 0 or pp.rooms <= 0: return 0

    # 1. seats
    seats          = seat_capacity(package_version, departure)      # passengers
    seat_parties   = seats // party_pax

    # 2. rooms, per hotel component and per occupied night
    room_parties   = +infinity
    for segment in hotel_segments(package_version):                 # 0..n hotels
        for night in nights_of(segment, departure):                 # checkout night excluded
            available = sellable_rooms(segment.room_type, night)    # §12 formula
            room_parties = min(room_parties, available // pp.rooms)

    if no hotel segments: room_parties = +infinity                 # seat-only package

    # 3. combine in party units
    return min(seat_parties, room_parties) × party_pax
```

`nights_of(segment, departure)` = every calendar date from the segment's arrival date to the night before its departure date, derived by shifting the segment's day offsets by `departure - version.start_date`. Checkout date is not an occupied night.

### 3.4 Worked example (authoritative)

Package `PKG-COX-4N`, party profile 2 adults + 1 child + 1 room, departure 2027-02-10.

| Constraint | Value |
|---|---|
| Seat capacity | 20 passengers → `20 // 3 = 6` parties |
| Hotel A, room type `DLX`, nights 02-10 … 02-12 (3 nights) | sellable 7, 7, 6 rooms → `min(7,7,6) // 1 = 6` parties |
| Hotel B, room type `STD`, night 02-13 (1 night) | sellable 4 rooms → `4 // 1 = 4` parties |

```
seat_parties  = 6
room_parties  = min(6, 4) = 4          <-- Hotel B is the binding constraint
package_parties = 4
sellable_passengers = 4 × 3 = 12       (not min(20, 6) = 6)
```

### 3.5 Two-room parties and mixed occupancy

When `pp.rooms = 2` the same package yields `floor(available / 2)` parties: Hotel B's 4 rooms give 2 parties (6 passengers). Room count, not headcount, drives the constraint — that is the whole point of normalising to parties.

For a request that differs from the default profile (e.g. 3 adults, no child, 2 rooms), capacity is computed for **that** mix:

```
function capacity_for_mix(version, departure, mix):
    rooms_needed = ceil(mix.adults / room_type.max_adults) + ceil(mix.children / room_type.max_children_with_beds)
    parties = min(seat_capacity // mix.pax, min_nights(sellable_rooms // rooms_needed))
    return parties        # then multiply by mix.pax for passengers
```

`capacity_for_mix` is used by the availability endpoint; the stored `package_parties` uses the default profile for listing displays.

### 3.6 Edge cases

| Case | Behaviour |
|---|---|
| No hotel component (transport-only day trip) | `room_parties = ∞`; capacity is seat-bound |
| Hotel segment of 0 nights (same-day transit) | Contributes no night constraint; documented as a validation warning `SEG-ZERO-NIGHTS` |
| Two hotels on the same night (invalid itinerary) | Validation error `PKG-OVERLAP-NIGHTS`; capacity is not computed |
| `party_rooms > available` on any night | 0 parties, never negative |
| Allotment-held rooms | Already excluded by `sellable_rooms` (§12), so allotments reduce package capacity automatically |
| Sold-out single night | Package shows unavailable; no partial-party sale |

---

## 4. C-03 — Custom quote to booking

### 4.1 Problem

`Booking.version_id` was described as nullable in one section and required for `PACKAGE` bookings in another. A custom quote has no published `PackageVersion`, so it cannot satisfy "required".

### 4.2 Discriminator

```
Booking
  product_type   ENUM('PACKAGE','HOTEL')
  is_custom      BOOLEAN NOT NULL DEFAULT 0
  package_version_id  FK NULL
  quote_id       FK NULL
```

### 4.3 Database constraint (MySQL 8.0.16+ enforces CHECK)

```sql
CONSTRAINT ck_booking_version_consistency CHECK (
     (product_type = 'PACKAGE' AND is_custom = 0 AND package_version_id IS NOT NULL AND quote_id IS NULL)
  OR (product_type = 'PACKAGE' AND is_custom = 1 AND package_version_id IS NULL     AND quote_id IS NOT NULL)
  OR (product_type = 'HOTEL'                              AND package_version_id IS NULL)
)
```

A custom package booking therefore has: `product_type='PACKAGE'`, `is_custom=1`, `package_version=NULL`, `quote_id=<accepted quote>`.

### 4.4 Snapshots

Conversion writes one immutable `CustomPackageSnapshot`:

```
CustomPackageSnapshot
  booking_id UNIQUE FK
  quote_id FK
  itinerary_snapshot JSON     -- days, components, hotel stays, times
  component_snapshot JSON     -- resolved suppliers, costs at acceptance
  pricing_snapshot  JSON      -- price components, currency, FX, totals
  content_hash CHAR(64)
  created_at
```

The snapshot is written in the same transaction as the booking and is never updated afterwards. The booking's own `PriceSnapshot` is still written, so pricing history has one shape for both product types.

### 4.5 Rules

| ID | Rule |
|---|---|
| QC-01 | Only a quote in `ACCEPTED` status can convert; conversion is idempotent per quote (`booking.quote_id` unique). |
| QC-02 | The accepted quote's totals become the booking totals; no recalculation at conversion. |
| QC-03 | A quote that has passed `valid_until` cannot convert (`QUOTE_EXPIRED`). |
| QC-04 | Hotel bookings never carry `package_version` or `quote_id`-as-package; hotel quotes use `product_type='HOTEL'`. |
| QC-05 | Audit history records `quote.accepted` → `booking.created` with the quote's public reference. |

---

## 5. C-04 — Money ledger (overpayment)

### 5.1 Problem

`amount_paid <= total_amount` made an overpayment impossible to record, which conflicts with the requirement to refund overpayments. The constraint was modelling "money received" as if it were a booking attribute.

### 5.2 Model

Money arrives as a `Payment`; it is **applied** to a booking through `PaymentAllocation`. Overpayment is simply an unapplied remainder — no amount is ever rewritten.

```
Payment
  id, public_id, booking_id FK NULL          -- gateways may report money before a booking link exists
  gateway, gateway_payment_id
  amount            DECIMAL(12,2) CHECK (amount > 0)
  currency          CHAR(3)
  amount_in_base    DECIMAL(12,2)             -- FX snapshot applied at receipt
  base_currency     CHAR(3)
  fx_rate_id FK NULL
  status            ENUM('PENDING','SUCCEEDED','FAILED','REFUNDED','PARTIALLY_REFUNDED')
  created_at, verified_at

PaymentAllocation
  id, payment_id FK, booking_id FK
  amount            DECIMAL(12,2) CHECK (amount <> 0)   -- negative = de-allocation/reversal
  kind              ENUM('BOOKING','REFUND_DEALLOCATION','TRANSFER')
  created_at
  UNIQUE (payment_id, booking_id, kind)      -- one allocation row per payment/booking/kind

Refund
  id, public_id, booking_id FK, payment_id FK NULL
  amount DECIMAL(12,2) CHECK (amount > 0)
  currency, reason ENUM('CUSTOMER_REQUEST','OVERPAYMENT','INVENTORY_LOST','BOOKING_CANCELLED','GOODWILL','GATEWAY_DISPUTE')
  status ENUM('PENDING','APPROVED','PROCESSING','COMPLETED','FAILED','REJECTED')
  gateway_refund_id, requested_by FK NULL, approved_by FK NULL, created_at, completed_at
```

### 5.3 Derived quantities (never stored as a constraint)

```
gross_verified     = Σ payment.amount          where status ∈ {SUCCEEDED, PARTIALLY_REFUNDED, REFUNDED}
applied_to_booking = Σ allocation.amount       for booking, kind='BOOKING'
unapplied          = gross_verified − Σ allocation.amount for the payment      (>0 ⇒ overpayment)
outstanding        = max(booking.total_amount − applied_to_booking, 0)
refundable         = max(applied_to_booking − Σ completed+approved refunds, 0)
```

### 5.4 Invariants

| ID | Invariant |
|---|---|
| LD-01 | `Σ allocations(payment) ≤ payment.amount`. Enforced in the service layer inside a transaction with the payment row locked. |
| LD-02 | `payment.amount` is immutable after `SUCCEEDED`; corrections are new payments or refunds. |
| LD-03 | `unapplied > 0` ⇒ a `Refund(reason='OVERPAYMENT')` is created automatically and appears in the reconciliation queue. |
| LD-04 | Booking confirmation requires `applied_to_booking ≥ booking.deposit_amount` (or full amount for `FULL_PAYMENT` mode); it never requires equality. |
| LD-05 | `refundable` can never exceed `applied_to_booking`; the cancellation policy caps the refund further. |
| LD-06 | The ledger is append-only: no `UPDATE`/`DELETE` on `Payment` amounts, `PaymentAllocation`, or completed `Refund` rows. |

---

## 6. C-05 — Multiple financial documents per booking

### 6.1 Problem

A unique relationship limited a booking to one invoice, which breaks revisions, credit notes and refund documentation.

### 6.2 Model

```
FinancialDocument
  id, public_id
  booking_id FK                -- many documents per booking
  document_type ENUM('INVOICE','CREDIT_NOTE','REFUND_NOTE','RECEIPT','ADJUSTMENT')
  number        VARCHAR(32)    -- ATL-INV-2027-000123
  revision      SMALLINT default 1
  status        ENUM('DRAFT','ISSUED','VOID','SUPERSEDED')
  supersedes_id FK self NULL
  currency, subtotal, tax_amount, total_amount
  issued_at, issued_by FK NULL
  pdf_file      VARCHAR(255) NULL
  metadata      JSON
  UNIQUE (document_type, number)
  UNIQUE (booking_id, document_type, revision)
  INDEX (booking_id, document_type, issued_at)
```

### 6.3 Rules

| ID | Rule |
|---|---|
| FD-01 | A booking may hold many documents of many types; there is no one-to-one constraint. |
| FD-02 | Numbers are allocated from a per-type sequence per fiscal year inside a transaction (`SELECT ... FOR UPDATE` on the sequence row); gaps are permitted, reuse is not. |
| FD-03 | A revised invoice sets the previous invoice `status='SUPERSEDED'` and `supersedes_id` on the new one. Nothing is deleted. |
| FD-04 | A credit note always references the invoice it credits via `metadata.invoice_id`. |
| FD-05 | `ISSUED` documents are immutable; corrections are new documents. |
| FD-06 | Voiding keeps the number, sets `status='VOID'`, and records the reason in `metadata`. |

---

## 7. C-06 — Multi-currency costing

### 7.1 Problem

Cost components could be expressed in different currencies and were summed directly; cost-sheet currency, selling currency, B2C and B2B currencies were never related.

### 7.2 Model

```
FxRate
  id, base_currency CHAR(3), quote_currency CHAR(3)
  rate DECIMAL(18,8) CHECK (rate > 0)
  effective_date DATE
  source ENUM('CENTRAL_BANK','MANUAL','CONTRACT')
  created_by FK NULL, created_at
  UNIQUE (base_currency, quote_currency, effective_date)

PackageCostComponent
  amount            DECIMAL(12,2)     -- original, in component currency
  currency          CHAR(3)
  converted_amount  DECIMAL(12,2)     -- in cost-sheet currency, computed at save
  fx_rate_id        FK NULL
  fx_rate_value     DECIMAL(18,8)     -- snapshot of the rate used
  fx_rate_date      DATE              -- snapshot of the effective date used
```

### 7.3 Conversion

```
convert(amount, from_ccy, to_ccy, as_of):
    if from_ccy == to_ccy: return amount
    rate = resolve_fx(from_ccy, to_ccy, as_of)      # §9
    return round_half_up(amount × rate, 2)
```

`converted_amount` is always stored; aggregation sums `converted_amount` only. Summing `amount` across currencies is a defect guarded by test `CS-16`.

### 7.4 Currency relationships

| Concept | Currency source | Rule |
|---|---|---|
| Cost sheet currency | `PackageCostSheet.currency` | Fixed when the sheet is created; changing it requires a new sheet |
| Selling currency (B2C) | `PriceBook.currency` for segment `B2C` | Must match the price book that produced the price |
| Selling currency (B2B) | `PriceBook.currency` for segment `B2B` | May differ from B2C; conversion uses the same `resolve_fx` |
| Booking currency | `Booking.currency` | Snapshot of the selling currency at booking time; never recalculated |

### 7.5 Publishing rule

A cost sheet may only be published when every component has a non-null `converted_amount`, `fx_rate_id`, and `fx_rate_date` (unless the component currency equals the sheet currency). Otherwise `COST_FX_INCOMPLETE`.

### 7.6 Rounding

`ROUND_HALF_UP` to 2 decimals per component conversion and per price component. Totals are the sum of rounded components; totals are never re-rounded from unrounded intermediates. The rounding policy string is stored in the pricing snapshot.

---

## 8. M-01 — PriceBook validity and selection

```
PriceBook
  id, name, segment ENUM('B2C','B2B')
  currency CHAR(3)
  valid_from DATE, valid_to DATE          -- applies to booking/travel dates per scope
  date_scope ENUM('TRAVEL_DATE','BOOKING_DATE')   default TRAVEL_DATE
  priority SMALLINT default 100            -- higher wins
  agency_id FK NULL                        -- B2B only; NULL = all agencies
  is_active BOOLEAN default 1
  CHECK (valid_to >= valid_from)
  CHECK (segment = 'B2B' OR agency_id IS NULL)
```

Selection for `(package_version, travel_date, booking_date, segment, agency, currency)`:

```
1. candidates = price books where
      is_active
  and segment matches
  and currency matches requested currency (or conversion is explicitly allowed)
  and the scope date (travel_date or booking_date per date_scope) ∈ [valid_from, valid_to]
  and (segment = 'B2C' or agency_id IS NULL or agency_id = requesting agency)
2. if empty → PRICE_BOOK_NOT_FOUND (no silent fallback to a stale book)
3. order by priority DESC, agency_id specificity (agency-specific before global), valid_from DESC, id ASC
4. take the first; record its id and priority in the pricing snapshot
```

| ID | Rule |
|---|---|
| PB-01 | Expired or not-yet-valid books are rejected, never used as fallback. |
| PB-02 | Registration on `(segment, currency, valid_from, priority)` interval overlap is validated in admin with a warning, not a hard block (overlaps are legal; ordering is deterministic). |
| PB-03 | The selected `price_book_id` is stored on every `PriceSnapshot`. |
| PB-04 | A B2B book never applies to a B2C request and vice versa. |

---

## 9. M-02 — FX rate resolution

```
resolve_fx(from_ccy, to_ccy, as_of):
    if from == to: return 1
    direct = FxRate(base=from, quote=to, effective_date <= as_of).latest('effective_date')
    if direct: return direct.rate
    inverse = FxRate(base=to, quote=from, effective_date <= as_of).latest('effective_date')
    if inverse: return 1 / inverse.rate
    raise MissingFxRate(from, to, as_of)     → error code FX_RATE_MISSING
```

| ID | Rule |
|---|---|
| FX-01 | Only rates with `effective_date <= as_of` are considered. A future-effective rate can never be used. |
| FX-02 | A missing rate blocks the calculation; it is never defaulted to 1.0. |
| FX-03 | A `MANUAL` rate may be created only by a role holding `pricing.manage_fxrate`, must carry `created_by`, and is audit-logged. |
| FX-04 | `as_of` defaults to today; historical recalculations pass the booking/travel date explicitly. |
| FX-05 | Each conversion stores `fx_rate_id`, `fx_rate_value`, `fx_rate_date` on the row that used it, so recomputation is reproducible. |
| FX-06 | Inverse rates are marked `derived=true` in the snapshot metadata so an auditor can see how the rate was obtained. |

---

## 10. M-03 — Hotel component reservation traceability

A package may contain several hotel segments. Every reservation must resolve to exactly one component.

```
RoomReservation
  id
  hold_id FK InventoryHold
  booking_room_id FK BookingRoom           -- the guest-facing room line
  room_type_id FK
  stay_date DATE
  status ENUM('ACTIVE','RELEASED','CONSUMED')
  source ENUM('PACKAGE','HOTEL')
  UNIQUE (booking_room_id, stay_date, status='ACTIVE' partial)   -- see §12.4

BookingRoom
  id, booking_id FK
  hotel_component_id FK PackageHotelComponent NULL   -- NULL for standalone hotel bookings
  room_type_id FK
  rooms SMALLINT
  check_in DATE, check_out DATE
  adults, children SMALLINT
  meal_plan_id FK NULL
  rate_snapshot JSON

PackageHotelComponent
  id, package_version_id FK, hotel_id FK, room_type_id FK
  day_from SMALLINT, day_to SMALLINT      -- offsets into the itinerary
  nights SMALLINT, rooms SMALLINT
  meal_plan_id FK NULL
```

| ID | Rule |
|---|---|
| TR-01 | `BookingRoom.hotel_component_id` is required when `Booking.product_type='PACKAGE'` and the room comes from an itinerary; NULL for `HOTEL` bookings. |
| TR-02 | Each reservation belongs to one `BookingRoom`; each `BookingRoom` belongs to one booking; hence booking → component → hotel → room type → dates → quantity → guests is always resolvable. |
| TR-03 | A component is validated to exist in the booked `package_version` (or the custom itinerary snapshot) — enforced in the reservation service. |
| TR-04 | Deleting a component is refused while active reservations exist. |

---

## 11. M-04 — Allotment allocation

### 11.1 Model

Allotments are **per-night** hold-backs of rooms from the shared pool. A night row is the only place a room can be counted once.

```
RoomAllotmentNight
  id
  room_type_id FK
  stay_date DATE
  rooms SMALLINT CHECK (rooms >= 0)
  owner_type ENUM('AGENCY','PACKAGE')
  agency_id FK NULL          -- owner_type=AGENCY
  package_version_id FK NULL -- owner_type=PACKAGE
  consumed SMALLINT default 0   -- rooms already reserved by the owner
  released SMALLINT default 0   -- rooms handed back to the pool
  status ENUM('HELD','RELEASED','EXPIRED')
  UNIQUE (room_type_id, stay_date, owner_type, agency_id, package_version_id)
  CHECK ((owner_type='AGENCY' AND agency_id IS NOT NULL AND package_version_id IS NULL)
      OR (owner_type='PACKAGE' AND agency_id IS NULL AND package_version_id IS NOT NULL))
```

### 11.2 Availability

```
pool_rooms(room_type, night) = inventory_day.total_rooms − inventory_day.blocked
held_out(room_type, night)   = Σ (allotment.rooms − allotment.released)
sold(room_type, night)       = Σ active reservations + Σ inventory_day.sold_adjustment

sellable_general(rt, night)  = max(pool_rooms − sold − held_out, 0)
sellable_for_owner(owner)    = min(remaining_allotment(owner), pool_rooms − sold_without_allotment)
```

| ID | Rule |
|---|---|
| AL-01 | `held_out` rooms are invisible to other channels; a room is never both in the general pool and an allotment. |
| AL-02 | `remaining_allotment = rooms − consumed − released`. |
| AL-03 | Consumption increments `consumed` and creates the reservation in the same transaction; total reservations can never exceed `pool_rooms`. |
| AL-04 | Release returns rooms to the pool (`released += n`), audited, and cannot exceed the remainder. |
| AL-05 | Expiry is scheduled (`ALLOTMENT_RELEASE_DAYS`, default 21 before the stay date): `status='EXPIRED'`, remainder released to the pool. |
| AL-06 | Cancelling an owner reservation decrements `consumed` (never below zero), returning the room to the owner's allotment, not automatically to the pool. |

---

## 12. M-05 — SERIES allotments

### 12.1 Problem

`SERIES` was an allotment type with no parent/child definition: it named neither the dates it covered nor who owned it.

### 12.2 Model

A series is a **generator**: it expands into `RoomAllotmentNight` rows and then has no runtime role.

```
AllotmentSeries
  id, name
  room_type_id FK
  starts_on DATE, ends_on DATE
  weekday_mask SMALLINT        -- bit 0 = Monday … bit 6 = Sunday; 127 = every day
  rooms_per_night SMALLINT CHECK (rooms_per_night > 0)
  owner_type ENUM('AGENCY','PACKAGE')
  agency_id FK NULL, package_version_id FK NULL
  status ENUM('DRAFT','GENERATED','EXPIRED')
  CHECK (ends_on >= starts_on)
  CHECK ((owner_type='AGENCY' AND agency_id IS NOT NULL AND package_version_id IS NULL)
      OR (owner_type='PACKAGE' AND agency_id IS NULL AND package_version_id IS NOT NULL))
```

Generation is idempotent: for every date in range matching the mask it upserts one `RoomAllotmentNight`, keyed by the unique constraint in §11.1. Regeneration never doubles an allotment; changing `rooms_per_night` updates the existing night rows for future dates only.

| ID | Rule |
|---|---|
| SR-01 | A series must state owner type, owner id, room type, date range, mask and rooms per night. |
| SR-02 | Generation refuses overlapping ownership conflicts (a night already allotted to a different owner) with `ALLOTMENT_CONFLICT`. |
| SR-03 | Regeneration is safe to re-run; it is the recovery path after partial failure. |
| SR-04 | Nights already consumed are never reduced below `consumed`. |

---

## 13. M-06 — Missing inventory-day creation race

Two requests for the same `(room_type, stay_date)` may find no row and both insert.

```python
def get_or_create_inventory_day(room_type, stay_date):
    try:
        return RoomInventoryDay.objects.get(room_type=room_type, stay_date=stay_date)
    except RoomInventoryDay.DoesNotExist:
        try:
            with transaction.atomic():
                return RoomInventoryDay.objects.create(
                    room_type=room_type, stay_date=stay_date,
                    total_rooms=room_type.default_inventory,
                )
        except IntegrityError:                      # lost the insert race
            return RoomInventoryDay.objects.get(room_type=room_type, stay_date=stay_date)
```

| ID | Rule |
|---|---|
| ID-01 | `UNIQUE (room_type_id, stay_date)` is the only defence that works; application checks alone race. |
| ID-02 | The loser re-reads and continues; it never retries the whole booking. |
| ID-03 | Rows are created for the **whole stay** before locking, in ascending `stay_date` then ascending `room_type_id` order. |
| ID-04 | Locking uses `SELECT ... FOR UPDATE` over the ordered set in one query so no deadlock cycle can form. |
| ID-05 | Inventory rows are never deleted while reservations exist. |

---

## 14. Schema delta summary

New tables: `InventoryHold`, `PaymentEvent`, `PaymentAllocation`, `CustomPackageSnapshot`, `FinancialDocument`, `DocumentSequence`, `FxRate`, `RoomAllotmentNight`, `AllotmentSeries`, `RoomInventoryBlock`.

Changed: `Booking` (+`is_custom`, `quote_id`, CHECK constraint), `Payment` (+`amount_in_base`, `base_currency`, `fx_rate_id`, no `amount_paid` constraint), `RoomReservation` (+`hold_id`, partial unique), `PackageCostComponent` (+FX columns), `PriceBook` (+`date_scope`, `priority`, `agency_id`, CHECKs).

Removed: `Booking.amount_paid <= total_amount` constraint; unique booking↔invoice; `RoomAllotment.type='SERIES'` without parent.

Consistency checks (scheduled task, §19 of DATABASE_DESIGN):

| Check | Query intent |
|---|---|
| Q-04 | reservations without an active hold |
| Q-05 | `Σ allocations > payment.amount` |
| Q-06 | negative `remaining_allotment` |
| Q-07 | bookings `CONFIRMED` without a `CONSUMED` hold |
| Q-08 | cost components summing `amount` across currencies |

---

## 15. Configurable business defaults

| Topic | Default | Setting key | Notes |
|---|---|---|---|
| Missing supplier cost | Block publish (`COST_INCOMPLETE`) | — | no silent zero |
| Hotel cancellation | Free until 7 days; 50% 3–6 days; 100% < 72 h; no-show = 1 night | `HOTEL_CANCEL_POLICY_DEFAULT` | per-property override |
| Child age bands | Child 2–11, infant < 2 free, adult ≥ 12 | `CHILD_AGE_MAX`, `INFANT_AGE_MAX` | per-property override |
| Hotel tax | On stay subtotal | `HOTEL_TAX_ON` | configurable rate |
| Agency billing | `RESELLER` and `AGENT` both enabled | `AGENCY_BILLING_MODES` | per agency |
| Negative margin | Warn < 8%, block < 0% unless `pricing.approve_negative_margin` | `MARGIN_WARN_PCT`, `MARGIN_BLOCK_PCT` | audited override |
| Allotment release | 21 days before stay | `ALLOTMENT_RELEASE_DAYS` | per series |
| Package cancellation | Tiered by days before departure | `PACKAGE_CANCEL_TIERS` | JSON |
| Coupon lifecycle | `DRAFT→ACTIVE→EXPIRED`; usage counted per booking | — | no auto-renew |
| Guest checkout | Deferred/disabled (no claim-by-reference flow implemented); authenticated verified account required | `ALLOW_GUEST_CHECKOUT` | pending Q-10 |
| Fiscal year | 1 July – 30 June | `FISCAL_YEAR_START_MONTH` | document numbering |
| Payment gateway | Sandbox adapter only | `PAYMENT_GATEWAY` | live adapter deferred |
| Default currency / FX source | `BDT`, `MANUAL` | `DEFAULT_CURRENCY`, `FX_SOURCE_DEFAULT` | |

---

## 16. Test coverage map

| Audit item | Test IDs |
|---|---|
| C-01 | `HL-01…HL-15`, `IT-20…IT-27` |
| C-02 | `CAP-01…CAP-12` |
| C-03 | `QC-01…QC-08` |
| C-04 | `LD-01…LD-10` |
| C-05 | `FD-01…FD-08` |
| C-06 | `FX-01…FX-08`, `CS-16` |
| M-01 | `PB-01…PB-06` |
| M-02 | `FXR-01…FXR-05` |
| M-03 | `TR-01…TR-05` |
| M-04 | `AL-01…AL-08` |
| M-05 | `SR-01…SR-05` |
| M-06 | `ID-01…ID-05` |

---

## 17. Statements withdrawn

| Original statement | Where | Replaced by |
|---|---|---|
| `sellable = min(seat_sellable, room_sellable)` | PACKAGE_ENGINE §9 | §3 party-unit algorithm |
| "A booking has one invoice" (unique constraint) | DATABASE_DESIGN §10 | §6 multi-document model |
| `CHECK (amount_paid <= total_amount)` | DATABASE_DESIGN §8 | §5 ledger |
| "`version_id` is nullable for package bookings" | DATABASE_DESIGN §8 / BOOKING_WORKFLOW §4 | §4 discriminator + CHECK |
| "20-minute hold, 24-hour payment window" as unrelated timers | BOOKING_WORKFLOW §8 | §2 lifecycle |
| `RoomAllotment.type` ∈ {…, `SERIES`} with no parent | DATABASE_DESIGN §4 | §12 generator model |
| Cost components summed without conversion | PACKAGE_ENGINE §6 | §7 FX conversion |
