# Business Rules

**Project:** Atlas — International Travel Package Marketplace
**Document ID:** BR-001
**Phase:** 00 — Planning & Architecture
**Status:** Approved for Phase 01 planning
**Version:** 1.1
**Last updated:** 2026-11-27
**Revision:** 1.1 — adds BD-01 (hotel/room inventory, standalone hotel booking) and BD-02 (costing, override, margin)
**Related:** `PACKAGE_ENGINE.md`, `BOOKING_WORKFLOW.md`, `ROLES_PERMISSIONS.md`, `DATABASE_DESIGN.md`, `DECISIONS.md`

---

## 1. How to read this document

Each rule has an **ID**, a **statement**, and an **enforcement point**. Rules are binding:
implementation may not silently deviate. Where a rule depends on an undecided business
question, the rule says so and points to `DECISIONS.md` §5.

Enforcement points:

| Code | Meaning |
|---|---|
| `DB` | Database constraint (CHECK, UNIQUE, FK, NOT NULL) |
| `SVC` | Service layer function |
| `ADM` | Django admin form / action |
| `API` | DRF serializer / permission |
| `TASK` | Scheduled Celery task |
| `REV` | Code review / architecture rule (not automatically enforced) |

**Rule precedence when two rules appear to conflict:** security > financial integrity >
legal/compliance > customer experience > operational convenience. A rule marked
`[FINANCIAL]` always wins over a UX preference.

---

## 2. Catalogue and publication

| ID | Rule | Enforcement |
|---|---|---|
| BR-CAT-01 | A package is publicly visible only when `status = PUBLISHED` **and** `current_version.status = PUBLISHED` **and** `visibility = PUBLIC`. | SVC |
| BR-CAT-02 | `visibility = B2B_ONLY` packages never appear in public listings, sitemaps, search results or SEO endpoints — even for logged-in B2C customers. | SVC, API |
| BR-CAT-03 | `visibility = UNLISTED` packages are reachable by direct URL but excluded from listings and sitemaps. | SVC |
| BR-CAT-04 | Publishing requires every check in `PACKAGE_ENGINE.md` VR-07 to pass; the admin action lists all failures at once, not the first one. | SVC, ADM |
| BR-CAT-05 | A published version is immutable; edits create a new version. | SVC, DB guard |
| BR-CAT-06 | Archiving a package never affects existing bookings. | SVC |
| BR-CAT-07 | A package slug, once used publicly, must not be reassigned to a different package without creating a `Redirect`. | SVC, ADM |
| BR-CAT-08 | Deleting a destination/hotel/activity that is referenced by a published or superseded version is blocked, with the referencing count shown. | DB (`PROTECT`), ADM |
| BR-CAT-09 | Featured placement (`is_featured`) is limited per section and ordered by `display_order`, then by recency. | SVC |
| BR-CAT-10 | A package must belong to exactly one primary destination; multi-destination packages declare the primary and list the rest in `PackageDestination`. | DB, SVC |

---

## 3. Inventory

| ID | Rule | Enforcement |
|---|---|---|
| BR-INV-01 | An inventory item (hotel, room type, meal plan, meal package, transport, transfer, guide, activity) is defined once and reused; packages reference it, they never copy it. | SVC |
| BR-INV-02 | Inventory rows referenced by any published package version cannot be hard-deleted. | DB (`PROTECT`) |
| BR-INV-03 | Room rates are keyed by `(room_type, meal_plan, season, occupancy_basis, valid_from)`; a duplicate key is rejected. | DB (UNIQUE) |
| BR-INV-04 | A `RoomRate` for a season that does not cover its own `valid_from..valid_to` is a validation error. | SVC |
| BR-INV-05 | `PackageDayHotel.occupancy_adults ≤ RoomType.max_adults × rooms_count`; the admin form blocks the breach. | SVC, ADM |
| BR-INV-06 | An activity's `min_age` must be enforced when the traveller ages are known; under-age selection is blocked at checkout. | SVC |
| BR-INV-07 | Supplier status `BLACKLISTED` removes all its inventory from new packages and blocks new bookings. Existing bookings stand. | SVC |
| BR-INV-08 | Meal plan codes are canonical: `RO` (room only), `BB` (breakfast), `HB` (half board = breakfast + one main), `FB` (full board), `AI` (all inclusive). Custom names are display labels only. | DB (reference data) |
| BR-INV-09 | A `PackageDayMeal` of type `BREAKFAST` that is `is_included = True` requires the day's hotel meal plan to include breakfast. | SVC |
| BR-INV-10 | Inventory cost fields are internal; they are never exposed to customers, agencies or the public API. | API, SVC |

### 3.1 Hotel and room inventory (BD-01)

| ID | Rule | Enforcement |
|---|---|---|
| BR-INV-11 | **There is exactly one hotel and room inventory.** Package departures and standalone hotel bookings reference the same `Hotel`, `RoomType`, `RoomRate` and `RoomInventoryDay` rows. Creating a package-specific copy of a hotel or room type is forbidden. | REV, DB |
| BR-INV-12 | `RoomInventoryDay` is unique per `(room_type, stay_date)`; `total_rooms`, `held_rooms`, `sold_rooms` and `blocked_rooms` are changed only by `inventory.services`, never by an admin form or a script. | DB (UNIQUE), SVC |
| BR-INV-13 | `held_rooms + sold_rooms + blocked_rooms ≤ total_rooms` for every night, always. | DB (CHECK) |
| BR-INV-14 | A `RoomInventoryBlock` may never push blocked rooms above `total_rooms`; the service rejects the block rather than letting the constraint fail during a sale. | SVC |
| BR-INV-15 | `RoomAllotment.rooms_per_night` may never exceed the room type's `total_rooms` on any night it covers. | SVC |
| BR-INV-16 | A hotel rate is resolved **per night**, deterministically by `priority`, then narrower date window, then newer id (`PACKAGE_ENGINE.md` §6.10). | SVC |
| BR-INV-17 | A `RoomRate` whose season does not cover its own `valid_from..valid_to` is a validation error. | SVC |
| BR-INV-18 | `Amenity` describes the room; `HotelFacility` describes the property. A property-level feature (pool, shuttle, gym) may never be recorded as a room amenity, because search filters would then lie. | SVC, REV |
| BR-INV-19 | Every change to room inventory totals or blocks is audited with actor and reason; a stock correction without a reason is rejected. | SVC, ADM |
| BR-INV-20 | Room inventory is never deleted while any `RoomReservation` references its night or the night is in the future. | DB (`PROTECT`), SVC |

---

## 4. Availability

| ID | Rule | Enforcement |
|---|---|---|
| BR-AVL-01 | Sellable seats = `capacity − booked_count − held_count`; a booking is accepted only if `sellable ≥ pax`. | DB (CHECK), SVC |
| BR-AVL-02 | `booked_count + held_count ≤ capacity` always holds. | DB (CHECK) |
| BR-AVL-03 | A departure is bookable only while `departure_date ≥ today + booking_cutoff_days`. | SVC |
| BR-AVL-04 | A `BlackoutDate` blocks new holds for the affected scope; holds created before the blackout remain valid. | SVC |
| BR-AVL-05 | Holds expire after `hold_ttl_minutes` (default 20) and are released by the sweep task, not by the browser. | TASK |
| BR-AVL-06 | `status = ON_REQUEST` departures accept quote requests only, never instant bookings. | SVC |
| BR-AVL-07 | Departures below `min_pax_to_operate` at T-14 are flagged for an operate/cancel decision; they are not auto-cancelled. | TASK |
| BR-AVL-08 | Cancelling a departure for min-pax is an operator cancellation: 100% refund, no penalty. | SVC |
| BR-AVL-09 | Capacity counters are never edited directly in admin; only services may change them, and every change is audited. | ADM, SVC |
| BR-AVL-10 | Releasing an already-released hold is a no-op, not an error. | SVC |
| BR-AVL-11 | An instant-booking attempt on an `ON_REQUEST` departure is refused with `409 DEPARTURE_ON_REQUEST` and the enquiry URL; `is_bookable` means *instantly bookable*, and payment cannot start on a pending `ON_REQUEST` booking. Existing `ON_REQUEST` bookings are preserved for manual review, never auto-cancelled, confirmed, repriced or converted. | SVC, API |

### 4.1 Per-night room availability (BD-01)

| ID | Rule | Enforcement |
|---|---|---|
| BR-AVL-11 | Sellable rooms for a night = `total_rooms − blocked_rooms − held_rooms − sold_rooms`. | SVC |
| BR-AVL-12 | A stay is bookable only if **every** night in `[check_in, check_out)` is sellable for the requested room count. A partial stay is never sold. | SVC |
| BR-AVL-13 | Room reservations lock `RoomInventoryDay` rows in ascending `(room_type_id, stay_date)` order. This lock order is mandatory and applies to reservations, blocks, releases and allotment changes alike. | SVC, REV |
| BR-AVL-14 | A package departure is sellable only when **both** seats and rooms allow it, expressed in **party units** (Rev 1.2 §3): `parties = min(floor(seats / party_pax), min over every hotel night of floor(sellable_rooms / party_rooms))`; `sellable_passengers = parties × party_pax`. Passenger counts and room counts are never compared directly. | SVC |
| BR-AVL-15 | An `ALLOTMENT` departure consumes its own pre-held rooms before general inventory; unused allotment is released at `release_days_before` and becomes generally sellable. | SVC, TASK |
| BR-AVL-16 | `stop_sell = True` blocks new sales regardless of counters; existing confirmed reservations stand. | SVC |
| BR-AVL-17 | Room counters are reconciled nightly from `RoomReservation`. A drift raises an alert **before** any repair; the repair is an audited service action, never a silent overwrite. | TASK |
| BR-AVL-18 | Releasing rooms that are already released is a no-op recorded in the log, not an error. | SVC |

---

## 5. Pricing

| ID | Rule | Enforcement |
|---|---|---|
| BR-PRC-01 | **All monetary values use `Decimal`.** Floats are forbidden in pricing, payments and ledger code. | REV, SVC |
| BR-PRC-02 | Every monetary value carries an explicit currency code; there is no implicit currency. | DB |
| BR-PRC-03 | Exactly one `PriceBook` is used for a quote, selected by the order in `PACKAGE_ENGINE.md` §6.1. | SVC |
| BR-PRC-04 | Price rule resolution is deterministic (scored, tie-broken). Row insertion order must never change the result. | SVC |
| BR-PRC-05 | If no rule matches the adult base price, the engine raises `PriceUnavailable`; it never guesses, zeroes, or borrows another currency. | SVC |
| BR-PRC-06 | A `PROMO` rule outranks a `SEASONAL` rule, which outranks `BASE`, for the same pax type and occupancy. | SVC |
| BR-PRC-07 | When two seasons overlap, the rule whose season has the higher `priority` wins; if equal, the more specific scope wins (destination > country > global); if still equal, the later `start_date` wins. | SVC |
| BR-PRC-08 | `sell_amount` is the authoritative customer price. `cost_amount`, `margin_amount` and `commission_amount` are for reporting and are never sent to the storefront. | API, SVC |
| BR-PRC-09 | Each line is rounded to the currency's decimal places with `ROUND_HALF_UP`; totals are sums of rounded lines and are never re-rounded. | SVC |
| BR-PRC-10 | FX conversion happens exactly once, at the final total, using the rate recorded in the snapshot. | SVC |
| BR-PRC-11 | Refunds are issued in the original payment currency at the original FX rate. | SVC |
| BR-PRC-12 | When the charge currency differs from the price book currency, the customer sees the rate used and the base-currency equivalent before paying. | API, UI |
| BR-PRC-13 | Taxes come from `TaxRule` applied to `taxable_base`. `PriceRule.tax_amount` is informational and is never added on top. | SVC |
| BR-PRC-14 | An inclusive tax is extracted (`base × r / (1 + r)`), never added; the grand total is unchanged. | SVC |
| BR-PRC-15 | A B2B net rate may not fall below `cost_amount` unless the agency has `allow_below_cost = True` (finance-only toggle). A rule that would breach the floor is rejected at save time. | SVC, ADM |
| BR-PRC-16 | A coupon is consumed only when a booking is created, never by a preview or an abandoned checkout. | SVC |
| BR-PRC-17 | Coupon redemption is unique per `(coupon, booking)`; double redemption is impossible. | DB (UNIQUE) |
| BR-PRC-18 | The service fee is non-refundable and is excluded from the cancellation penalty base. | SVC |
| BR-PRC-19 | Changing any price-relevant input requires a new `PackageVersion`; prices are never edited under an existing published version. | SVC |
| BR-PRC-20 | Every price shown on a booking or invoice after creation comes from the stored `PriceSnapshot`, never from a live recomputation. | SVC |

### 5.1 Costing, override and margin (BD-02)

| ID | Rule | Enforcement |
|---|---|---|
| BR-PRC-21 | A package version cannot be published without an `APPROVED` `PackageCostSheet` and `PackagePricing` for that exact version. | SVC, ADM |
| BR-PRC-22 | Cost components are typed and reference real inventory rows; a cost line with no source is `MANUAL` and must carry a reason. | DB, SVC |
| BR-PRC-23 | **Three cost figures are stored separately:** the original calculated cost, the manual adjustment delta, and the final approved cost. They are never collapsed into one column. | DB, SVC |
| BR-PRC-24 | Every manual override — component, total, markup, selling price, discount — writes a `PricingOverrideLog` row with previous value, new value, actor, timestamp and a reason of at least 10 characters. An override without a reason is rejected. | SVC, DB |
| BR-PRC-25 | Recalculating a **draft** version may update its cost sheet in place and increments `revision`. A **published** version's cost sheet and pricing are immutable; any approved change requires a new version. | SVC |
| BR-PRC-26 | Existing bookings always keep their `PriceSnapshot`, including its cost and margin evidence, after any re-costing or re-pricing. | SVC |
| BR-PRC-27 | Margin is measured **before tax** on `net_revenue = b2c_selling_price − discount`; the service fee is reported separately and excluded from margin. | SVC |
| BR-PRC-28 | Publication is blocked when `expected_margin_pct < 0`, or below `SiteSetting.margin_warning_threshold_pct` without an explicit approval. | SVC, ADM |
| BR-PRC-29 | The version's base `PriceRule` lines for 2 adults must equal `b2c_selling_price` before publication; a mismatch is `PRICE_RULE_MISMATCH`. | SVC |
| BR-PRC-30 | **Cost, margin and supplier net rates are internal.** They are never returned by any public, customer or agency endpoint, export or PDF, and never shown to `AGENCY_OWNER`/`AGENCY_MANAGER`/`AGENCY_AGENT`/`AGENCY_FINANCE`. | API, SVC, REV |
| BR-PRC-31 | A B2B net rate may not fall below `PackagePricing.b2b_floor_amount` (default `final_cost_total`) unless the agency has `allow_below_cost`. | SVC, ADM |
| BR-PRC-32 | Cost currency and FX rate are frozen on the cost sheet at approval; converting a cost after approval requires a new cost sheet revision, not a re-read of today's rate. | SVC |
| BR-PRC-33 | Child cost allocation defaults to 60% of the adult share unless the component defines `child_cost_percent`; group-basis components are never multiplied by pax. | SVC |
| BR-PRC-34 | Approval of a cost sheet and approval of the selling price must not be performed by the same person who authored the component overrides above the configured GMV threshold. | SVC, REV |
| BR-PRC-35 | A cost override is never edited or deleted. A correction is a **new** override that records the superseded value in its log entry. | SVC, DB |

### 5.2 Coverage and reseller pricing (approved 2026-12-08)

The rules below are approved policy under A-06-16 and A-06-17
(`PHASE_06_OWNER_DECISIONS.md` §7). Rows marked **PENDING** are not shipped
behaviour yet; they take effect only after a separate implementation
authorization. They do not change BR-PRC-01…BR-PRC-35.

| ID | Rule | Enforcement |
|---|---|---|
| BR-PRC-36 | A departure with no valid published `PriceBook` for its segment, currency and travel date is not purchasable. It must not show a fallback cost-sheet price as an offer, must not show an instant-booking CTA, and must not emit a JSON-LD `Offer`. **Enforced on the package detail page (C1, 2026-12-08).** | SVC, UI |
| BR-PRC-37 | Missing price coverage is surfaced as Request a Quote, never as an estimated, borrowed or last-known price. The pricing engine keeps raising `PriceBookNotFound`. **Engine and detail-page presentation enforced (C1, 2026-12-08).** | SVC, UI |
| BR-PRC-38 | Admin is the only authority that publishes a price. No process may copy a prior year's prices, invent a price, or activate a book automatically. | ADM (procedure), SVC |
| BR-PRC-39 | Four states are distinct and must not be conflated: missing price coverage; admin-published valid coverage; instant-booking eligibility; Request-a-Quote eligibility. A departure may be quote-eligible without being instantly bookable. **Enforced on the package detail page (C1, 2026-12-08).** | SVC, UI |
| BR-PRC-40 | `B2B reseller net = B2C published list × (1 − configured trade discount)`. The discount comes from pricing configuration, never from application code; the verified configured value is 8.00%. **PENDING implementation.** | SVC |
| BR-PRC-41 | Publishing or changing a price never reprices an existing booking, quote, invoice or payment; historical snapshots are preserved (reaffirms BR-PRC-20 and BR-PRC-26). | SVC, DB |

---

## 6. Booking

| ID | Rule | Enforcement |
|---|---|---|
| BR-BKG-01 | A booking is never deleted; it ends in `COMPLETED`, `CANCELLED`, `EXPIRED` or `FAILED`. | DB (`PROTECT`), SVC |
| BR-BKG-02 | `Booking.status` changes only through the transition matrix; any other move raises `InvalidTransition`. | SVC |
| BR-BKG-03 | `CONFIRMED` requires `payment_status = PAID` **or** `settlement_type = CREDIT` with sufficient approved credit. There is no third path. | SVC |
| BR-BKG-04 | A booking is never created without an acquired capacity hold (except admin `MANUAL` bookings with explicit override, which are audited). | SVC |
| BR-BKG-05 | Traveller counts per pax type must equal the booking's `adults/children/infants` before confirmation. | SVC |
| BR-BKG-06 | Exactly one traveller is the lead traveller. | SVC |
| BR-BKG-07 | The booking's `input_hash` must match the current engine output at payment initiation; otherwise checkout stops with `PRICE_CHANGED`. | SVC |
| BR-BKG-08 | Every status change writes a `BookingStatusHistory` row with actor and reason, and an `AuditEvent`. | SVC |
| BR-BKG-09 | Unpaid bookings expire at `expires_at` (default 24 h) and release their hold. | TASK |
| BR-BKG-10 | A customer may cancel before `departure_date` subject to the package's cancellation policy; no cancellation after departure without staff intervention. | SVC |
| BR-BKG-11 | Money received is recorded on `Payment` and applied through `PaymentAllocation`; it is never forced to equal `total_amount`. Overpayment is an unapplied remainder that triggers a refund (Rev 1.2 §5). | SVC |
| BR-BKG-12 | Bookings are immutable in their commercial terms after `CONFIRMED`. Changes are cancel + rebook, linked by `rescheduled_from_id`. | SVC |
| BR-BKG-13 | Guest checkout is **disabled** (deferred pending the Phase 05 product decision Q-10). Every booking requires an authenticated, email-verified account; `ALLOW_GUEST_CHECKOUT=False` and booking views use `login_required`. There is no claim-by-reference flow. | SVC |
| BR-BKG-14 | All mutating booking endpoints are idempotent under retry. | SVC |
| BR-BKG-15 | Passport numbers and medical notes are encrypted at rest and masked in admin lists. | DB (encrypted field), ADM |

### 6.1 Standalone hotel booking (BD-01)

| ID | Rule | Enforcement |
|---|---|---|
| BR-BKG-16 | A hotel booking requires an active `RoomReservation` covering every night of every `BookingRoom` line. No reservation, no booking. | SVC |
| BR-BKG-17 | A hotel booking has `product_type = HOTEL`, `version_id = NULL` and at least one `BookingRoom`. A package booking has `product_type = PACKAGE` and `version_id` set. The two are never mixed in one booking. | DB (CHECK), SVC |
| BR-BKG-18 | `CHECKED_IN`, `CHECKED_OUT` and `NO_SHOW` are reachable only when `product_type = HOTEL`; `IN_PROGRESS` is reachable only for `PACKAGE`. | SVC |
| BR-BKG-19 | Guest counts per room line may never exceed `RoomType.max_occupancy`, and extra beds may never exceed `max_extra_beds`. | SVC, ADM |
| BR-BKG-20 | A hotel booking amendment is a cancel-and-rebook of the affected `BookingRoom` line, producing a new snapshot. The original room line is never edited. | SVC |
| BR-BKG-21 | `NO_SHOW` is a distinct terminal state from `CANCELLED`; it consumes the nights and applies the property's no-show policy. It is never used to avoid a refund calculation. | SVC |
| BR-BKG-22 | An agency may create a hotel booking only for its own customers, and sees only its own hotel bookings. Tenant isolation is identical to package bookings. | SVC, API |
| BR-BKG-23 | A hotel booking's cancellation deadline counts back from **check-in**, not from departure. | SVC |
| BR-BKG-24 | A guest whose age crosses a child band between booking and check-in is priced at the age on the booking date; any property surcharge is a recorded folio adjustment, never a silent re-price. | SVC |

---

## 7. Quotes

| ID | Rule | Enforcement |
|---|---|---|
| BR-QTE-01 | A quote request is never deleted; it ends `ACCEPTED`, `DECLINED`, `EXPIRED` or `CANCELLED`. | SVC |
| BR-QTE-02 | Only one quote revision per request may be `SENT` at a time. | SVC |
| BR-QTE-03 | Sending a new revision supersedes the previous one; the superseded quote remains readable. | SVC |
| BR-QTE-04 | A quote can be accepted only while `status = SENT` and `now ≤ valid_until`. | SVC |
| BR-QTE-05 | Acceptance is atomic; concurrent accepts produce exactly one winner. | SVC (row lock) |
| BR-QTE-06 | An accepted quote is immutable. | SVC |
| BR-QTE-07 | Quote validity defaults to 7 days, maximum 30. | SVC |
| BR-QTE-08 | Converting a quote creates a booking with the quote's frozen snapshot; the quote is never re-priced at conversion. | SVC |
| BR-QTE-09 | If capacity is unavailable at conversion, the customer is offered alternatives; the quote is not silently cancelled. | SVC |
| BR-QTE-10 | Fully custom quotes may exist without a `PackageVersion`; such bookings are flagged `is_custom`. | SVC |
| BR-QTE-11 | A quote request with no offer for 30 days auto-expires. | TASK |

---

## 8. Payments and finance

| ID | Rule | Enforcement |
|---|---|---|
| BR-PAY-01 | **An unverified payment never confirms a paid booking.** | SVC |
| BR-PAY-02 | Only money on a `SUCCEEDED` payment, applied through a `PaymentAllocation`, counts toward the booking's paid amount (Rev 1.2 §5). | SVC |
| BR-PAY-03 | A gateway payment is verified only when its signature is valid and amount and currency match the booking. | SVC |
| BR-PAY-04 | A manual payment requires a proof file and a named finance verifier. | SVC, ADM |
| BR-PAY-05 | Webhook events are idempotent by `(provider_code, event_id)`. | DB (UNIQUE) |
| BR-PAY-06 | A payment amount may never be edited after creation; corrections are new payment/refund rows. | SVC |
| BR-PAY-07 | `Σ completed refunds ≤ payment.amount`. | SVC |
| BR-PAY-08 | Refund approval requires `FINANCE_MANAGER` or `ADMIN`; the approver must not be the requester. | SVC, REV |
| BR-PAY-09 | Invoice numbers are sequential per fiscal year with no gaps from manual editing; gaps caused by a rolled-back transaction are acceptable, duplicates are not. | DB (UNIQUE), SVC |
| BR-PAY-10 | Every ledger transaction group balances (`Σ debit = Σ credit`). | SVC, TASK check |
| BR-PAY-11 | Financial rows (payments, refunds, invoices, ledger) are never deleted. | DB (`PROTECT`) |
| BR-PAY-12 | Every financial mutation writes an `AuditEvent` with `is_sensitive = True`. | SVC |
| BR-PAY-13 | Late payments after booking expiry are flagged `LATE_PAYMENT` and refunded or rebooked; they never resurrect an expired booking. | SVC |
| BR-PAY-14 | Overpayment is refunded in full within 3 business days. | SVC |
| BR-PAY-15 | Gateway credentials live in environment variables only; never in `PaymentProvider.config` or the database. | REV, SVC |

---

## 9. Cancellation and refunds

| ID | Rule | Enforcement |
|---|---|---|
| BR-CAN-01 | Cancellation is allowed only before the departure date, subject to the policy snapshot taken at booking. | SVC |
| BR-CAN-02 | The policy used is the one frozen on the booking, even if the package's current policy differs. | SVC |
| BR-CAN-03 | Cancellation tiers must be contiguous, non-overlapping and cover 0 days to infinity. | SVC (validation) |
| BR-CAN-04 | **Penalty computation:** `penalty_base = subtotal − discount`; `penalty = tier(penalty_base)`; tax is refunded proportionally unless marked non-refundable; the service fee is never refunded. | SVC |
| BR-CAN-05 | `0 ≤ refund_amount ≤ refundable_balance`, where `refundable_balance = applied_to_booking − Σ approved/completed refunds` (Rev 1.2 §5.3). Reason: money received may exceed the booking total. | SVC |
| BR-CAN-06 | Operator cancellation (min-pax, force majeure, supplier failure) refunds 100% with no penalty. | SVC |
| BR-CAN-07 | A cancellation must be approved by `BOOKING_MANAGER` or above; refund execution by `FINANCE_MANAGER`. | SVC |
| BR-CAN-08 | A cancelled booking's invoice is credited with a credit note; the original invoice is never edited. | SVC |
| BR-CAN-09 | Cancellation never deletes the booking or its documents. | DB |
| BR-CAN-10 | Refund failures leave `Refund.FAILED` with a reason and an open finance queue item; the booking stays `CANCELLED`. | SVC |

---

## 10. B2B / agency

| ID | Rule | Enforcement |
|---|---|---|
| BR-B2B-01 | An agency cannot log in or book until `status = APPROVED`. | SVC, API |
| BR-B2B-02 | Every agency user belongs to exactly one agency at GA (multi-agency membership is deferred). | DB (UNIQUE) |
| BR-B2B-03 | An agency must always have at least one active `OWNER`. | SVC |
| BR-B2B-04 | **Agency data isolation is absolute:** no agency user may read or mutate another agency's bookings, customers, quotes, ledger or documents — enforced server-side on every query. | SVC, API |
| BR-B2B-05 | A client-supplied agency id is never trusted; the agency is derived from the authenticated membership. | SVC |
| BR-B2B-06 | Agency pricing resolves in the order defined in `PACKAGE_ENGINE.md` §6.8; the most specific rule wins. | SVC |
| BR-B2B-07 | In `RESELLER` mode, Atlas invoices the agency at the net rate; the agency's own selling price is its business and is not stored as revenue. | SVC |
| BR-B2B-08 | In `AGENT` mode, commission is earned only after the booking is `COMPLETED` (no commission on cancelled travel). | SVC, TASK |
| BR-B2B-09 | An agency may not create a booking that exceeds its `credit_limit` when `settlement_type = CREDIT`. | SVC |
| BR-B2B-10 | Agency ledger entries are append-only; corrections are `ADJUSTMENT` rows with a mandatory reason. | SVC, DB |
| BR-B2B-11 | `AGENCY_AGENT` bookings above `booking_limit_amount` require `AGENCY_MANAGER` approval. | SVC |
| BR-B2B-12 | Agency members never see Atlas cost or internal margin. | API, SVC |
| BR-B2B-13 | Suspending an agency blocks new bookings but leaves existing bookings valid and payable. | SVC |
| BR-B2B-14 | Agency KYC documents are private, accessible only to that agency's `OWNER`/`FINANCE` and Atlas staff. | SVC, storage policy |

---

## 11. Accounts and customers

| ID | Rule | Enforcement |
|---|---|---|
| BR-ACC-01 | Email is the login identifier and is unique (case-insensitive). | DB (UNIQUE) |
| BR-ACC-02 | Passwords are hashed with Argon2; minimum length 10; no maximum below 128. | SVC |
| BR-ACC-03 | Five failed logins lock the account for 15 minutes; the lock is recorded and observable. | SVC |
| BR-ACC-04 | Staff accounts must use MFA before accessing the admin in production. | SVC, REV |
| BR-ACC-05 | A customer can only read and modify their own profile, bookings, reviews and documents. | SVC, API |
| BR-ACC-06 | Account deletion is anonymization: PII is replaced, financial rows are retained with a pseudonymous reference. | SVC |
| BR-ACC-07 | Email changes require confirmation of both old and new addresses. | SVC |
| BR-ACC-08 | Guest bookings are claimable only with a matching email **and** the booking reference. | SVC |

---

## 12. Content and reviews

| ID | Rule | Enforcement |
|---|---|---|
| BR-CMS-01 | Published content must have complete SEO fields (title, description) in the default language. | SVC |
| BR-CMS-02 | A published page/post must have a unique slug per language. | DB (UNIQUE) |
| BR-CMS-03 | Reviews require moderation (`APPROVED`) before appearing publicly. | SVC |
| BR-CMS-04 | A review is marked `is_verified_purchase` only when linked to a `COMPLETED` booking by the same user. | SVC |
| BR-CMS-05 | One review per `(user, booking, package)`; editing is allowed for 30 days, then locked. | DB (UNIQUE), SVC |
| BR-CMS-06 | Staff may hide a review but never delete it; hiding requires a reason. | SVC |
| BR-CMS-07 | Aggregate ratings are cached counters updated on approval/hide, not computed per request. | SVC |
| BR-CMS-08 | Uploaded media must pass MIME sniffing and size limits; private documents are never served from public URLs. | SVC |
| BR-CMS-09 | Deleting a page that is referenced by a menu item or redirect is blocked until references are cleared. | SVC |
| BR-CMS-10 | Reviews containing contact details are flagged for manual review before approval. | SVC |

---

## 13. Localization

| ID | Rule | Enforcement |
|---|---|---|
| BR-I18N-01 | English is the default and fallback language; Bengali is the secondary language. | SVC |
| BR-I18N-02 | Public URLs are language-prefixed: `/en/...` and `/bn/...`; the bare root redirects to the negotiated language. | SVC |
| BR-I18N-03 | Every public page declares `hreflang` for `en`, `bn` and `x-default`. | REV |
| BR-I18N-04 | A published entity missing required Bengali fields is flagged in a coverage report; the site falls back to English and shows a language notice. | SVC, TASK |
| BR-I18N-05 | No user-facing string is hard-coded in a template; all go through `gettext`. | REV |
| BR-I18N-06 | Money is formatted with the currency's decimal places and the active locale's separators. | SVC |
| BR-I18N-07 | Dates are stored as dates or UTC datetimes; display uses the destination timezone for travel dates and the user's timezone for account events. | SVC |
| BR-I18N-08 | The default display currency follows the visitor's country, with a manual override persisted in session and profile. | SVC |
| BR-I18N-09 | Email and SMS templates exist per language; a missing template falls back to English and is logged. | SVC |
| BR-I18N-10 | Currency conversion is display-only; the charge currency is confirmed explicitly at checkout. | SVC |
| BR-I18N-11 | Business eligibility dates — "today" for package discovery, departure-date eligibility and any future booking cutoff — are the calendar date in the single fixed business timezone `Asia/Dhaka` (`apps/core/business_time.py`), while storage stays UTC. An exact date matches a departure starting that day; a month matches departures starting in that calendar month; no ±N window. This is separate from display (BR-I18N-07) and never rewrites stored bookings, quotes or departures. | SVC |

---

## 14. Data, retention, audit

| ID | Rule | Enforcement |
|---|---|---|
| BR-DATA-01 | Bookings, payments, refunds, invoices and ledger rows are retained for at least 7 years. | REV |
| BR-DATA-02 | `AuditEvent` rows are append-only and retained at least 2 years. | DB grants, REV |
| BR-DATA-03 | Analytics events are retained 400 days, then aggregated and purged. | TASK |
| BR-DATA-04 | `LoginAttempt` rows are purged after 90 days. | TASK |
| BR-DATA-05 | PII (passport, medical notes) is encrypted at rest and masked in UI and exports by default. | SVC |
| BR-DATA-06 | Exports containing PII require `FINANCE_MANAGER`/`ADMIN` and are themselves audited. | SVC |
| BR-DATA-07 | Every admin create/update/delete on business models writes an `AuditEvent`. | SVC |
| BR-DATA-08 | Audit records include actor, role, IP, request id and before/after values for changed fields. | SVC |
| BR-DATA-09 | Backups are encrypted and restore-tested monthly. | REV |
| BR-DATA-10 | No production data is copied to local or test environments without anonymization. | REV |

---

## 15. Rule conflict resolution examples

These are the cases most likely to be argued about. The resolution is binding.

| Situation | Resolution |
|---|---|
| Customer wants a refund outside policy; ops wants goodwill | Ops may issue a goodwill `Refund` with reason `GOODWILL`, requiring `FINANCE_MANAGER`; the booking remains `CANCELLED` under policy. The policy is not retroactively edited. |
| A promo price is lower than cost | BR-PRC-15 blocks it unless finance explicitly allows below-cost. |
| A published package has a wrong price | Fix by publishing a new version; existing bookings keep their snapshot (BR-PRC-20). |
| An agency wants a price lower than another agency's | Allowed via `AgencyPriceRule`; isolation prevents the other agency from seeing it (BR-B2B-04). |
| A customer disputes the charged amount | Compare `PriceSnapshot.input_hash` and the payment record; the snapshot is authoritative. |
| A guest insists the hotel was cheaper last week | The rate was resolved per night at booking; show the nightly snapshot lines. Rates are not retroactively applied. |
| An agency asks to see "your cost" to justify the net rate | Refused. Cost and margin are internal (BR-PRC-30); the net rate and the agency's own margin are the commercial facts. |
| A pricing manager wants to fix one wrong cost on a live package | Not possible in place. Clone the version, correct the cost, approve, publish; existing bookings keep their snapshot. |
| Hotel is overbooked by the property itself | Operator cancellation: 100% refund, rooms restored, incident recorded. The guest is never left to argue with the hotel. |
| A package departure has seats but no rooms left | The departure is not sellable (BR-AVL-14). Ops either releases/extends allotment or moves the departure to `ON_REQUEST`. |
| Content manager wants to hide a bad review | Allowed (`HIDDEN`) with a reason; deletion is not (BR-CMS-06). |
| Bengali translation is missing at publish time | Publication is allowed with an English fallback and a coverage flag (BR-I18N-04), unless the entity is flagged `translation_required`. |
| An unpaid booking must be kept alive past expiry | Staff may extend `expires_at` once, audited, with a reason. |


---

## 14. Remediation clarifications (2026-11-30)

### 14.1 Authoritative price precedence
`price_party()` always resolves through the active price book:

1. **Segment base** — B2B uses `b2b_selling_price`; B2C uses `b2c_selling_price`.
2. **Departure override** — when set, it replaces the segment base for that
   departure only. It does **not** skip price-book resolution.
3. **Price book rule** — the winning SEASONAL/PROMO rule for the segment,
   currency, travel date and agency applies once (PROMO > SEASONAL > BASE).
4. **Tax and fee** — `version.tax_pct` then the service fee.

An agency-specific B2B book therefore keeps winning over a generic one, and its
rules still apply on top of an override. If no active book covers the segment,
currency and travel date the price fails loudly (`PriceBookNotFound`) rather than
falling back to an unapproved number. Invoices, agency statements and
`PriceSnapshot` all use this one result.

**Approval status:** this precedence is the engineering resolution of audit
finding D. No owner/commercial approval record exists in the repository (open
question Q-10/Q-04 in `DECISIONS.md`). Until an owner signs it off, treat it as
implemented-but-pending-commercial-approval; do not present it as an approved
commercial policy.

### 14.2 Publication rules
A version can be published only when: the package has a name and code; itinerary
days 1…`duration_days` exist with titles; hotel segments do not overlap or run
past the last day; `seat_capacity >= 1`; a cost sheet exists and is APPROVED; the
cost totals above zero; every foreign-currency cost has an FX conversion; a B2C
selling price is set; and margin is not below the block threshold unless the
actor holds `approve_negative_margin`. Departures are optional at publication
(documenting an "on request" product), but booking always requires a scheduled
departure with seats.

### 14.3 Quote acceptance
Only a proposed, unexpired quote can be accepted. Acceptance and booking creation
are atomic and a quote yields at most one booking. A repeated acceptance returns
the existing booking with an informational message; it never creates another
invoice, hold or inventory consumption.

### 14.4 Email verification
New customer accounts must verify their email before their first booking. The
rule is enforced in `create_hotel_booking`, `create_package_booking` and quote
conversion, not only in the UI, and can be switched off only by an explicit
deployment setting.
