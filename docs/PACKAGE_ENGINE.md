# Package Engine & Pricing Architecture

**Project:** Atlas — International Travel Package Marketplace
**Document ID:** PKG-001
**Phase:** 00 — Planning & Architecture
**Status:** Approved for Phase 01 planning
**Version:** 1.1
**Last updated:** 2026-11-27
**Revision:** 1.1 — BD-01 hotel inventory and nightly pricing, BD-02 hybrid costing
**Related:** `DATABASE_DESIGN.md` §5–§7, `BOOKING_WORKFLOW.md`, `BUSINESS_RULES.md`, `DECISIONS.md`

---

## 1. Scope

This document specifies how a travel package is **composed**, **versioned**, **priced**,
**scheduled** and **reproduced**. It is the highest-risk area of the product: a pricing bug
is a direct financial loss, and a versioning bug corrupts historical bookings.

It does not specify implementation code (Phase 01+), only the model, the algorithms and the
invariants that the implementation must satisfy.

---

## 2. Concept model

Five distinct concepts that beginners collapse into one "package" object. They are kept
separate here because each has a different lifecycle and a different mutability rule.

```mermaid
graph LR
    A[Package<br/>identity + catalogue metadata<br/>mutable] --> B[PackageVersion<br/>composition + terms<br/>IMMUTABLE once published]
    B --> C[PriceBook<br/>currency + market prices<br/>versioned with B]
    B --> D[PackageAvailability<br/>dated departures + capacity<br/>mutable counters]
    D --> E[Booking<br/>references B and D<br/>frozen forever]
    C --> E
    B --> F[PriceSnapshot<br/>frozen price evidence]
    F --> E
```

| Concept | Answers | Mutable? | Deleted? |
|---|---|---|---|
| **Package** | "What is this product called, where is it, who can see it?" | Yes | Soft only |
| **PackageVersion** | "What exactly is included, day by day?" | No, once published | Never |
| **PriceBook / PriceRule** | "What does it cost, in which currency, for which market?" | Only while its version is draft | With draft version |
| **PackageAvailability** | "On which dates can it be sold, and how many seats?" | Yes (counters) | Soft only |
| **RoomReservation** | "Which physical rooms are held, for which nights, for whom?" | Status only | Never |
| **PackageCostSheet / PackagePricing** | "What did it cost, what do we sell it for, what margin?" | Draft only | With draft version |
| **Booking** | "What did this customer buy, at what price?" | Status only | Never |

**Why this matters.** If a package is edited after a sale, the booking must still show what
was sold. The booking therefore points at `PackageVersion` (never at `Package`), and the
price is copied into `PriceSnapshot` at booking time. Re-reading a package to render a past
booking is a bug, not an optimisation.

---

## 3. Version lifecycle

```mermaid
stateDiagram-v2
    [*] --> DRAFT : create package
    DRAFT --> DRAFT : edit freely
    DRAFT --> IN_REVIEW : submit for review (package status)
    IN_REVIEW --> DRAFT : rejected
    IN_REVIEW --> PUBLISHED : publish (version status)
    PUBLISHED --> SUPERSEDED : a newer version is published
    PUBLISHED --> ARCHIVED : withdrawn from sale
    SUPERSEDED --> ARCHIVED : aged out
    ARCHIVED --> [*]
```

### 3.1 Rules

| ID | Rule |
|---|---|
| VR-01 | A new `PackageVersion` starts at `version_no = max(existing) + 1` and `status = DRAFT`. |
| VR-02 | `Package.current_version_id` points at the published version that the storefront renders. |
| VR-03 | Publishing a version sets the previous `PUBLISHED` version to `SUPERSEDED`, never deletes it. |
| VR-04 | A `PUBLISHED`/`SUPERSEDED`/`ARCHIVED` version and all its child rows are read-only. |
| VR-05 | Editing a published package means: clone current version → edit clone → publish clone. |
| VR-06 | `Package.duration_days/nights` must equal the version's day count and night sum at publish time. |
| VR-07 | Publishing requires: ≥1 day, ≥1 destination, ≥1 price book with ≥1 ADULT `BASE` rule, a cancellation policy, ≥3 inclusions, and complete SEO fields. |
| VR-08 | Every publish writes an `AuditEvent` (`package.publish`) with before/after fingerprints. |
| VR-09 | Two fingerprints are stored: `content_fingerprint` (itinerary text/structure) and `pricing_fingerprint` (price-relevant inputs). Publishing bumps the catalogue cache version. |
| VR-10 | Unpublishing (`ARCHIVED`) blocks new bookings but never affects existing ones. |

### 3.2 Immutability enforcement (defense in depth)

1. **Service layer:** `packages.services.update_*` raise `PublishedVersionImmutable` when the
   target version is not `DRAFT`.
2. **Model guard:** `pre_save` on every version-child model raises if its version is not
   `DRAFT`.
3. **Admin:** inlines are read-only (`has_add_permission = False`,
   `has_change_permission = False`) for non-draft versions.
4. **Database (production hardening):** optional `BEFORE UPDATE`/`BEFORE DELETE` triggers on
   version-child tables; documented in `SECURITY.md` §9. Not required locally.

---

## 4. Composition model

### 4.1 Typed components, not generic foreign keys

A package day can contain hotels, meals, transport, activities and guides. The naive
solution is a single `PackageComponent` table with `content_type` + `object_id`. **Rejected**
(`DECISIONS.md` ADR-004) because:

- A `GenericForeignKey` cannot be `PROTECT`-ed, so deleting a hotel could silently orphan a
  published package.
- No FK means no `JOIN`, so listing pages and the "where is this used" report become N+1.
- No DB-level referential integrity for the most financially important relations.

Instead, six explicit child tables hang off `PackageDay`:

```
PackageVersion
└── PackageDay (day_no, destination)
    ├── PackageDayHotel     (hotel, room_type, meal_plan, nights, rooms, occupancy)
    ├── PackageDayMeal      (meal_type, meal_package, restaurant, is_included)
    ├── PackageDayTransport (transport_option | transfer, leg_order, times)
    ├── PackageDayActivity  (activity, start_time, is_optional)
    └── PackageDayGuide     (guide, hours, language)
```

Each child holds real FKs with `on_delete=PROTECT` for the inventory side and `CASCADE` for
the day side. Cross-inventory reuse is unaffected: the *inventory* rows are shared; only the
*links* are per-package.

### 4.2 Reusable inventory guarantee (FR-INV-12)

A `Hotel`, `RoomType`, `MealPlan`, `MealPackage`, `Activity`, `TransportOption`, `Transfer`
or `Guide` row is defined once and referenced by any number of `PackageDay*` rows across any
number of packages and versions.

The same rule now extends to **inventory, not just catalogue data**: a `RoomType` has exactly
one nightly ledger (`RoomInventoryDay`), and package departures, standalone hotel bookings and
agency blocks all consume `RoomReservation` rows against it. Duplicating hotel or room rows for
the package side is explicitly forbidden (`BR-INV-11`), because two inventories inevitably
diverge and the divergence is discovered by an angry guest at check-in.

**Usage report** (admin, FR-INV-13):

```sql
-- example: where is this hotel used?
SELECT pv.package_id, p.id AS version_id, p.status, pk.title, pd.day_no
FROM package_day_hotel pdh
JOIN package_day pd       ON pd.id = pdh.package_day_id
JOIN package_version pv   ON pv.id = pd.version_id
JOIN package p            ON p.id  = pv.package_id
JOIN package pk           ON pk.id = p.id
WHERE pdh.hotel_id = %s
ORDER BY pv.package_id, pv.version_no DESC;
```

**Deletion guard.** Inventory deletes are soft, and blocked when the item is referenced by a
`PUBLISHED` or `SUPERSEDED` version. Attempting a hard delete raises `ProtectedError` from
the FK, which the admin surfaces as "This hotel is used in 12 packages".

### 4.3 Combination packages (FR-PKG-12)

A `COMBO` package composes other packages. Modelled explicitly as `PackageBundle`
(`combo_version_id`, `child_package_id`, `child_nights`, `sequence`) rather than nesting
versions, so each child keeps its own price book and availability. Pricing sums child lines
and applies a bundle discount rule (`PriceRule.rule_type = PROMO` with
`PackageBundle` scope). Deferred to Phase 04 if the catalogue needs it — the table is
planned but not built in Phase 01.

---

## 5. Pricing architecture — inputs

`pricing.services.quote(...)` receives a single immutable request object:

| Input | Source | Example |
|---|---|---|
| `version` | checkout context | `PackageVersion#412` |
| `departure_date` | user selection | `2026-03-14` |
| `pax` | user selection | `{adults: 2, children: [7], infants: []}` |
| `addons` | user selection | `[{id: 88, qty: 2}, {id: 91, qty: 3}]` |
| `currency` | user selection or country default | `BDT` |
| `market` | session (`B2C`/`B2B`) | `B2C` |
| `agency` | session (B2B only) | `Agency#12` |
| `coupon_code` | user input | `EID10` |
| `as_of` | now (injectable for tests) | `2026-02-01T10:22:31Z` |

Child ages are converted to a `pax_type` + age band at this boundary, so the engine never
sees a birthdate.

---

## 6. Pricing architecture — algorithm

### 6.1 Price book selection

```mermaid
flowchart TD
    A[Resolve price book] --> B{Availability has<br/>price_book_override?}
    B -->|yes| C[Use override]
    B -->|no| D{ACTIVE book for<br/>version + currency + market?}
    D -->|yes| E[Use it]
    D -->|no| F{ACTIVE book for<br/>version + currency + ALL?}
    F -->|yes| E
    F -->|no| G{ACTIVE book in<br/>base currency?}
    G -->|yes| H[Use base book + FX convert]
    G -->|no| I[PriceUnavailable error]
```

Exactly one book is selected. Mixing currencies inside one price book is impossible by
schema (`PriceBook.currency` is a single column).

### 6.2 Rule resolution (deterministic, scored)

For each `(pax_type, occupancy)` the engine collects candidate `PriceRule` rows that are
`is_active`, belong to the selected book, match the `pax_type`, match the age band (for
CHILD/INFANT), match `occupancy` (or have `occupancy IS NULL`), and whose season matches the
departure date.

Candidates are ranked by a **specificity score**, highest wins:

| Weight | Criterion |
|---|---|
| 1000 | `rule_type`: `PROMO` > `SEASONAL` > `BASE` |
| 500 | Season match specificity: destination-scoped > country-scoped > global |
| 200 | Season `priority` (higher wins) |
| 100 | `occupancy` exact match (1) vs `NULL` wildcard (0) |
| 10 | Rule `priority` |
| 1 | Higher `id` (newest) — final deterministic tie-break |

**Guarantee:** for identical inputs the engine returns identical output. There is no
"whichever row MySQL returned first". This is verified by a property test that shuffles row
insertion order and asserts equal output (`TESTING_STRATEGY.md` §5.3).

If no rule matches for ADULT, the engine raises `PriceUnavailable` — it never falls back to
zero or to another currency.

### 6.3 The formula

```
package_lines   = Σ over (pax_type, occupancy):  chosen_rule.sell_amount × pax_count
addon_lines     = Σ over selected add-ons:       addon_price × quantity(pax_type, nights, units)
subtotal        = package_lines + addon_lines
discount        = coupon_amount(subtotal, coupon)          # 0 if none
taxable_base    = subtotal − discount
tax             = Σ tax_rules(taxable_base)                # exclusive: added; inclusive: extracted
service_fee     = configured fee (flat or percent of taxable_base)
grand_total     = taxable_base + tax + service_fee
```

**`PriceRule.tax_amount` is informational only.** It records the tax embedded in that line
at price-book build time, for margin reporting. The authoritative tax at checkout comes from
`TaxRule` applied to `taxable_base`. The engine never adds both. This is stated explicitly
because it is the most likely source of double-taxation bugs.

### 6.4 Rounding policy

| Rule | Detail |
|---|---|
| Precision | Each **line** is rounded to the currency's `decimal_places` (2 for BDT/USD) using `ROUND_HALF_UP` |
| Aggregation | Totals are the **sum of already-rounded lines**; totals are never re-rounded |
| FX | Conversion happens **once**, at the final total, from book currency to charge currency; the rounded result is stored with the rate used |
| Display | Prices are shown exactly as stored; no client-side arithmetic on money (JS uses integer minor units) |
| Storage | `Decimal` end-to-end; `float` is forbidden in pricing code and rejected in review |

### 6.5 Currency and FX

- Base/reporting currency: **BDT**. `ExchangeRate` holds `(base, quote, date) → rate`.
- Resolution: the latest `effective_date <= departure_date`; if none, the most recent row
  overall, with `fx_effective_date` recorded on the snapshot.
- The rate is captured **at snapshot creation** and never re-read for that booking.
- The customer sees: the price in their currency, the rate used, and the base-currency
  equivalent when the two differ (`BUSINESS_RULES.md` BR-PRC-12).
- Refunds are issued in the **original payment currency** at the **original rate** — never
  re-converted.

### 6.6 Taxes

| Case | Behaviour |
|---|---|
| `TaxRule.is_inclusive = False` | Tax is added on top of `taxable_base` |
| `TaxRule.is_inclusive = True` | Tax is extracted: `tax = taxable_base × r / (1 + r)`; `grand_total` unchanged |
| Multiple rules | Applied in `code` order, each on `taxable_base` (not cascading) |
| No matching rule | Tax is zero, and the snapshot records `tax_rules: []` for auditability |

### 6.7 Coupons

Validation order (all must pass, first failure returns a specific error code):

1. Exists and `is_active`.
2. `valid_from <= as_of <= valid_to`.
3. Market matches (`ALL` or the booking market).
4. Package/destination scope matches (empty scope = all).
5. `min_order_amount <= subtotal`.
6. `used_count < usage_limit_total` (when set).
7. User's redemptions `< usage_limit_per_user`.
8. Discount computed; for `PERCENT`, capped at `max_discount_amount`.

Redemption is recorded only on **booking creation**, inside the booking transaction, with a
unique `(coupon_id, booking_id)` constraint making double redemption impossible. A coupon is
**not** consumed by an abandoned checkout.

### 6.8 B2B pricing — two billing modes

`Agency.billing_mode` selects the model. Both are supported because Bangladeshi agencies
work both ways, and forcing one would exclude real partners.

**RESELLER** (default): Atlas sells to the agency at a net rate; the agency marks up.

```
net_rate        = list_price × (1 − trade_discount)      # or OVERRIDE_PRICE rule
agency_sell     = net_rate + agency_markup               # agency's own decision
atlas_revenue   = net_rate − cost_amount
invoice         = Atlas → agency, at net_rate
```

**AGENT**: the client pays Atlas list price; Atlas pays the agency commission.

```
client_price    = list_price
agency_commission = list_price × commission_rate
atlas_revenue   = list_price − commission − cost_amount
invoice         = Atlas → client; commission settled to agency per statement
```

Rule resolution order for both modes (first match wins):

1. `AgencyPriceRule` scoped to this exact package (`OVERRIDE_PRICE` / `MARKUP_*`).
2. `AgencyPriceRule` scoped to destination.
3. `AgencyPriceRule` scoped `GLOBAL` for the agency.
4. `CommissionRule` scoped `AGENCY`.
5. `CommissionRule` scoped `TIER` (agency tier).
6. `CommissionRule` scoped `GLOBAL`.

Within a scope, higher `priority` wins, then the later `valid_from`.

**Floor guard (BR-PRC-15).** `net_rate` may never fall below `cost_amount` unless
`Agency.allow_below_cost = True` (a finance-only toggle). A rule that would breach the floor
is rejected at save time, not at booking time.

### 6.9 Service fee

Configured once in `SiteSetting` (`service_fee_type = FLAT | PERCENT`, `service_fee_value`).
It is **non-refundable** and excluded from cancellation penalty computation. Default at GA:
`FLAT 0` — the capability exists, the business decision to charge is deferred
(`DECISIONS.md` Q-07).

---

### 6.10 Hotel nightly pricing (BD-01)

Hotel pricing is **per night**, not per departure. It reuses the same tax, discount, coupon
and service-fee tail as package pricing, and replaces only the line-generation step.

```
for each night N in [check_in, check_out):
    rate = resolve_room_rate(room_type, meal_plan, N, adults, currency)
    night_line = rate.price × rooms_count
subtotal_rooms   = Σ night_line
subtotal_extra   = Σ (extra_bed_rate × extra_beds × nights)
subtotal_child   = child_policy(rate, children, nights)   # free | percent | flat per night
taxable_base     = subtotal_rooms + subtotal_extra + subtotal_child − discount
tax              = Σ tax_rules(taxable_base)
grand_total      = taxable_base + tax + service_fee
```

**Rate resolution per night (`RR-01`…`RR-06`):**

| ID | Rule |
|---|---|
| RR-01 | Candidates are active `RoomRate` rows for the room type and meal plan whose `valid_from <= N <= valid_to`, and whose optional season covers `N`. |
| RR-02 | Rank by `priority` descending, then narrower date window wins, then higher `id`. Deterministic, like §6.2. |
| RR-03 | `closed_to_arrival` on the first night rejects the stay; `closed_to_departure` on the last night rejects it. |
| RR-04 | `min_nights`/`max_nights` are evaluated against the **stay**, unless `min_stay_through` is set, in which case every night must satisfy it. |
| RR-05 | Occupancy: the rate must cover `adults` via `occupancy_basis`; exceeding `max_occupancy` (or `max_extra_beds`) is a validation error, not a silent price increase. |
| RR-06 | No matching rate for any night → `RateUnavailable` for the whole stay. The engine never prices a partial stay. |

Because a stay can straddle seasons, the customer-facing breakdown **must** list every night.
A guest who sees one blended line cannot verify a date change, and a dispute becomes
unanswerable.

**Meal plans are rate variants, not add-ons.** `BB`, `HB`, `FB` and `AI` are separate
`RoomRate` rows for the same room type; selecting a board basis changes which rate is chosen,
which keeps the nightly price honest and comparable.

### 6.11 Cost aggregation, markup and margin (BD-02)

Pricing now runs in two layers that must not be confused:

| Layer | Answers | Stored in | Visible to |
|---|---|---|---|
| **Costing** | What does this cost us? | `PackageCostSheet` + `PackageCostComponent` | Staff with `pricing.view_cost_breakdown` only |
| **Selling** | What do we charge, and what margin does that leave? | `PackagePricing` → `PriceBook` / `PriceRule` | Selling price: everyone. Cost and margin: nobody outside pricing/finance |

**Waterfall (binding, in this order):**

```
calculated_cost        = Σ component.calculated_amount
component_override_delta = Σ (override_amount − calculated_amount)   # overridden lines only
computed_cost_total    = calculated_cost + component_override_delta
final_cost_total       = COALESCE(manual_total_cost_override, computed_cost_total)

markup_amount          = PERCENT → final_cost_total × markup_value / 100
                         AMOUNT  → markup_value
                         NONE    → 0
computed_selling_price = final_cost_total + markup_amount
b2c_selling_price      = COALESCE(selling_price_override, computed_selling_price)

net_revenue            = b2c_selling_price − discount_amount
expected_gross_profit  = net_revenue − final_cost_total
expected_margin_pct    = expected_gross_profit / net_revenue × 100
final_customer_price   = net_revenue + tax_amount + service_fee_amount
```

**Rules that make the waterfall safe:**

1. **Three cost figures are stored, never one.** Original calculated cost, the sum of manual
   adjustments, and the final approved cost (`DATABASE_DESIGN.md` §6.11). A single figure
   cannot prove whether the engine or a person set the price.
2. **Every override is logged.** `PricingOverrideLog` records previous value, new value, actor,
   timestamp and a mandatory reason of at least 10 characters. There is no silent edit path:
   the admin field is a service call, and the service refuses without a reason.
3. **Margin is measured before tax.** Tax is a pass-through liability, not revenue. Service fee
   is reported separately and excluded from margin (`BR-PRC-27`).
4. **Negative or thin margin blocks publication.** `expected_margin_pct < 0` requires
   `pricing.approve_negative_margin` and a written reason; `< SiteSetting.margin_warning_threshold_pct`
   (default 8) raises a blocking warning at publish time (`VR-25`).
5. **B2C price must reconcile with the price book.** Publishing requires that the sum of the
   version's base `PriceRule` lines for 2 adults equals `b2c_selling_price` (tolerance 0).
   `pricing.services.derive_price_rules(version)` proposes the rules from the approved price;
   a mismatch is `PRICE_RULE_MISMATCH` and blocks publication (`VR-26`). This is what stops
   the cost sheet and the storefront drifting apart.
6. **B2B floors use cost, not margin guesswork.** `b2b_floor_amount` defaults to
   `final_cost_total`; an `AgencyPriceRule` below it is rejected unless the agency has
   `allow_below_cost` (`BR-PRC-15`).

**Draft versus published.** Recalculating a `DRAFT` version updates its cost sheet in place
(`revision += 1`) and logs a `COST_RECALCULATED` audit event. A `PUBLISHED` version's cost
sheet and pricing are frozen with the version (VR-04): changing a cost or a selling price on a
live package means **cloning to a new version** (VR-05). It is impossible to re-cost a package
that someone has already bought, and existing bookings keep their `PriceSnapshot` in every case.

---

## 7. Worked example (authoritative reference case)

**Package:** Bali 7D/6N · `PackageVersion#412` · departure `2026-03-14` · season
`PEAK-WINTER` (priority 20, destination-scoped).
**Pax:** 2 adults, 1 child aged 7. **Market:** B2C. **Currency:** BDT.

**Price rules selected**

| Line | Rule | Unit | Qty | Total |
|---|---|---|---|---|
| Adult | `SEASONAL` PEAK-WINTER, occupancy 2 | 74,500.00 | 2 | 149,000.00 |
| Child | `SEASONAL` PEAK-WINTER, age 2–11 | 46,000.00 | 1 | 46,000.00 |

**Add-ons**

| Add-on | Basis | Unit | Qty | Total |
|---|---|---|---|---|
| Airport fast-track | `PER_PERSON`, ADULT only | 2,500.00 | 2 | 5,000.00 |
| Travel insurance | `PER_PERSON`, ALL | 1,800.00 | 3 | 5,400.00 |

**Totals**

| Step | Amount |
|---|---|
| Package lines | 195,000.00 |
| Add-on lines | 10,400.00 |
| **Subtotal** | **205,400.00** |
| Coupon `EID10` (10%, cap 15,000, min 100,000) | −15,000.00 |
| **Taxable base** | **190,400.00** |
| Tax `BD-SERVICE` (5%, exclusive) | +9,520.00 |
| Service fee (flat) | +500.00 |
| **Grand total** | **200,420.00** |

If the customer pays in USD at `1 BDT = 0.009100 USD` (10 dp stored, 6 dp displayed):
`200,420.00 × 0.0091 = 1,823.82 USD` (rounded once, at the total).

This exact case is a required fixture in the pricing test suite
(`TESTING_STRATEGY.md` §5.1). Any change to the engine must keep it passing.

### 7.1 Cost waterfall for the same version (BD-02)

`PackageVersion#412` has an approved cost sheet. Costs are **supplier net**, never shown to a
customer or an agency.

| Component | Type | Basis | Qty | Unit cost | Calculated |
|---|---|---|---|---|---|
| Deluxe room, 6 nights, BB | HOTEL | `PER_ROOM_NIGHT` | 6 | 8,500.00 | 51,000.00 |
| 4 dinners | MEAL | `PER_PERSON` | 2 | 1,000.00 | 8,000.00 |
| Airport transfers + 2 day vehicles | TRANSPORT | `PER_GROUP` | 1 | 24,000.00 | 24,000.00 |
| 3 activities | ACTIVITY | `PER_PERSON` | 6 | 2,000.00 | 12,000.00 |
| Guide, 3 days | GUIDE | `PER_GROUP` | 3 | 4,500.00 | 13,500.00 |
| DMC service fee | SUPPLIER | `PER_BOOKING` | 1 | 7,700.00 | 7,700.00 |
| Travel insurance | OTHER | `PER_PERSON` | 2 | 1,500.00 | 3,000.00 |
| **Calculated cost** | | | | | **119,200.00** |

| Step | Amount |
|---|---|
| Calculated cost | 119,200.00 |
| Manual component override — transport, peak airport surcharge | +1,500.00 |
| **Final approved cost** | **120,700.00** |
| Markup 24% of cost | +28,968.00 |
| Computed selling price | 149,668.00 |
| Selling-price override (market price point) | −668.00 |
| **B2C selling price (2 adults)** | **149,000.00** |
| Discount at quote time (coupon `EID10`) | −15,000.00 |
| Net revenue | 134,000.00 |
| Expected gross profit (`134,000 − 120,700`) | 13,300.00 |
| Expected margin (`13,300 / 134,000`) | 9.93% |

The version-level margin before a coupon is `(149,000 − 120,700) / 149,000 = 18.99%`. Both
figures are correct and both are reported: the cost sheet holds the *catalogue* margin, the
snapshot holds the *transaction* margin after discount. Confusing the two is how margin
reporting goes wrong, so they are separate columns (`PackagePricing.expected_margin_pct` and
`PriceSnapshot.margin_pct`).

### 7.2 Hotel reference case (BD-01)

**Hotel:** Bali Beach Resort · Deluxe Garden View · `BB` · 1 room · 2 adults + 1 child (7).
**Stay:** check-in 2026-03-14, check-out 2026-03-18 (4 nights). **Currency:** BDT.
`free_child_age_limit = 11`, so the child stays free in existing bedding; no extra bed.

| Night | Rate selected | Rooms | Amount |
|---|---|---|---|
| 2026-03-14 | `PEAK-WINTER` 9,500.00 | 1 | 9,500.00 |
| 2026-03-15 | `PEAK-WINTER` 9,500.00 | 1 | 9,500.00 |
| 2026-03-16 | `SHOULDER` 8,200.00 | 1 | 8,200.00 |
| 2026-03-17 | `SHOULDER` 8,200.00 | 1 | 8,200.00 |
| **Room total** | | | **35,400.00** |

| Step | Amount |
|---|---|
| Room total (4 nights) | 35,400.00 |
| Extra bed (not requested) | 0.00 |
| Child supplement (free under 11 in existing bedding) | 0.00 |
| **Subtotal** | **35,400.00** |
| Discount | 0.00 |
| Tax `BD-SERVICE` 5%, exclusive | +1,770.00 |
| Service fee (flat) | +500.00 |
| **Grand total** | **37,670.00** |

If one extra bed is added at 1,500.00 per night, the subtotal becomes `35,400 + 6,000 =
41,400.00`, tax `2,070.00`, and the grand total `43,970.00`.

This case is the hotel counterpart of §7 and is a required fixture (`TESTING_STRATEGY.md`
§5.5). It deliberately spans **two different rates inside one stay**, because a single-rate
assumption is the most common hotel-pricing bug.

---

## 8. Price snapshot and reproducibility

### 8.1 What is stored

`PriceSnapshot` is written **once**, in the same transaction as the booking (or quote), and
is never updated. It stores the currency, FX rate and date, pax counts, every total column,
the full itemized `breakdown` JSON, the engine version and an `input_hash`.

### 8.2 Breakdown schema (v1)

```json
{
  "schema": 1,
  "engine_version": "1.0.0",
  "market": "B2C",
  "agency_code": null,
  "billing_mode": null,
  "currency": "BDT",
  "base_currency": "BDT",
  "fx_rate": "1.0000000000",
  "fx_effective_date": "2026-02-01",
  "departure_date": "2026-03-14",
  "pax": { "adults": 2, "children": 1, "infants": 0 },
  "price_book_id": 77,
  "package_lines": [
    {
      "code": "PKG-ADULT",
      "label": "Package price — Adult",
      "pax_type": "ADULT",
      "quantity": 2,
      "unit_amount": "74500.00",
      "total_amount": "149000.00",
      "rule_id": 812,
      "rule_type": "SEASONAL",
      "season_code": "PEAK-WINTER",
      "cost_amount": "58000.00",
      "margin_amount": "13000.00"
    },
    {
      "code": "PKG-CHILD",
      "label": "Package price — Child (2-11)",
      "pax_type": "CHILD",
      "quantity": 1,
      "unit_amount": "46000.00",
      "total_amount": "46000.00",
      "rule_id": 813,
      "rule_type": "SEASONAL",
      "season_code": "PEAK-WINTER",
      "cost_amount": "33000.00",
      "margin_amount": "7000.00"
    }
  ],
  "addon_lines": [
    { "addon_id": 88, "label": "Airport fast-track", "basis": "PER_PERSON",
      "quantity": 2, "unit_amount": "2500.00", "total_amount": "5000.00" },
    { "addon_id": 91, "label": "Travel insurance", "basis": "PER_PERSON",
      "quantity": 3, "unit_amount": "1800.00", "total_amount": "5400.00" }
  ],
  "discounts": [
    { "code": "EID10", "type": "PERCENT", "value": "10.0000",
      "uncapped_amount": "20540.00", "applied_amount": "15000.00", "coupon_id": 7 }
  ],
  "taxes": [
    { "code": "BD-SERVICE", "rate": "5.0000", "base": "190400.00",
      "amount": "9520.00", "inclusive": false }
  ],
  "service_fee": { "label": "Service fee", "amount": "500.00" },
  "totals": {
    "subtotal": "205400.00",
    "discount": "15000.00",
    "tax": "9520.00",
    "service_fee": "500.00",
    "grand_total": "200420.00",
    "base_grand_total": "200420.00"
  },
  "internal": {
    "cost_total": "129800.00",
    "margin_amount": "60600.00",
    "margin_pct": "31.83",
    "cost_sheet_revision": 3,
    "cost_source": "APPROVED_COST_SHEET",
    "override_count": 1
  },
  "computed_at": "2026-02-01T10:22:31Z",
  "input_hash": "sha256:9f2c…"
}
```

The `internal` block is the cost and margin evidence for **this** booking, computed at quote
time from the approved cost sheet at the booked quantities. It is written to the snapshot and
**never serialised by any public, customer or agency endpoint** (`BR-CST-09`). Its presence is
what makes margin reporting answerable years later without re-deriving today's costs.

### 8.3 `input_hash` definition

`sha256` over a canonical JSON encoding (sorted keys, no whitespace, `Decimal` as string) of:
`version_id`, `departure_date`, `pax`, `addon_ids+quantities`, `currency`, `market`,
`agency_id`, `coupon_code`, `price_book_id`, `engine_version`.

**Use:** at payment initiation the engine recomputes the hash. If it differs from the
booking's snapshot hash, checkout is halted with `PRICE_CHANGED` and the customer must
re-confirm. This is the guard against a price edit slipping between checkout and payment
(R-02 in `ARCHITECTURE.md`).

### 8.4 Rendering historical bookings

Booking pages, invoices and vouchers render **from the snapshot only**. They never call the
pricing engine. A package deleted, archived or re-priced cannot change what a past customer
sees or what an invoice states.

---

## 9. Availability and capacity

### 9.1 Model

A `PackageAvailability` row is one dated departure of one package version, with `capacity`,
`booked_count` and `held_count`.

```
sellable = capacity − booked_count − held_count
```

A departure is sellable when `status = OPEN`, `sellable >= requested_pax`,
`departure_date >= today + booking_cutoff_days`, and no blocking `BlackoutDate` applies.

### 9.2 Holds

A hold reserves capacity for a fixed window while the customer completes checkout.

| Property | Value |
|---|---|
| Default TTL | 20 minutes (`SiteSetting.hold_ttl_minutes`) |
| Creation | Same transaction as booking creation |
| Conversion | On payment verification → `booked_count += pax`, `held_count −= pax` |
| Release | Explicit cancel, expiry sweep, or payment failure |
| Idempotency | One active hold per booking (`booking_id` unique among unreleased holds) |

### 9.3 Reservation algorithm (must be implemented exactly)

```
BEGIN
  SELECT * FROM package_availability WHERE id = %s FOR UPDATE      -- row lock
  IF status != 'OPEN'                       → error DEPARTURE_CLOSED
  IF today + cutoff_days > departure_date   → error CUTOFF_PASSED
  IF capacity - booked_count - held_count < pax → error SOLD_OUT
  UPDATE package_availability SET held_count = held_count + pax
  INSERT availability_hold (... expires_at = now + ttl)
COMMIT
```

The `CHECK (booked_count + held_count <= capacity)` constraint is the last line of defense:
if the application logic is ever wrong, the database refuses the write rather than
overselling.

### 9.4 Min-pax and on-request departures

- `min_pax_to_operate > 1` marks a departure as *guaranteed only at threshold*. Bookings are
  accepted normally; a daily task flags departures below threshold `T-14` for ops action.
  Cancelling for min-pax follows the `OPERATOR_CANCELLED` path (full refund, no penalty).
- `status = ON_REQUEST` accepts quote-style requests but never instant bookings.

### 9.5 Dual capacity constraint (seats **and** rooms)

A package departure is sellable only when **both** constraints allow it. Seats are counted in
passengers and rooms in rooms, so both are first normalised to **parties** — the package's
occupancy profile `(adults, children, rooms)` — and only comparable units are compared
(Rev 1.2 §3, normative):

```
party_pax     = party.adults + party.children
seat_parties  = floor( (capacity − booked_count − held_count) / party_pax )
room_parties  = min over every hotel night of floor( sellable_rooms(room_type, night) / party.rooms )
sellable_parties    = min(seat_parties, room_parties)
sellable_passengers = sellable_parties × party_pax
```

Worked reference case (Rev 1.2 §3.4): seats 20, party 2A+1C+1 room, Hotel A nights with 7/7/6
sellable rooms, Hotel B one night with 4 rooms → `seat_parties=6`, `room_parties=min(6,4)=4`,
so **12 passengers**, not `min(20, 6) = 6`.

Room availability for a departure comes from `RoomReservation`/`RoomInventoryDay`, exactly the
same ledger standalone hotel bookings use (`DATABASE_DESIGN.md` §4.15–§4.18). There is no
separate package-only room pool, so a room sold to a package and a room sold to a walk-in
customer compete for the same physical inventory — which is the point.

| `hotel_allocation_mode` | Behaviour |
|---|---|
| `ALLOTMENT` | Rooms are pre-held by `RoomAllotment` for the departure. Bookings consume the allotment. Unused rooms are released at `release_days_before` and become generally sellable. |
| `LIVE` | No pre-held block; each booking takes rooms from general inventory at booking time. |
| `ON_REQUEST` | Departure never sells instantly; rooms are confirmed by ops before a quote is sent. |

A departure whose rooms cannot be secured fails with `HOTEL_UNAVAILABLE`, not a silent
substitution. Ops may still substitute a hotel manually, but that is an explicit audited
action that produces a new booking revision and a new price snapshot — never a quiet swap.

### 9.6 Room reservation algorithm (must be implemented exactly)

```
BEGIN
  nights = [check_in .. check_out)
  SELECT * FROM room_inventory_day
   WHERE room_type_id = %s AND stay_date IN nights
   ORDER BY stay_date ASC
   FOR UPDATE                                  -- one row per night, ascending order
  IF count(rows) < len(nights)      → create missing days, retry once
  FOR each night:
      IF stop_sell OR blocked           → error ROOM_CLOSED
      IF total − blocked − sold − held < rooms → error ROOM_SOLD_OUT
  UPDATE room_inventory_day SET held_rooms = held_rooms + rooms  for every night
  INSERT room_reservation (status = HELD, expires_at = now + ttl)
COMMIT
```

**Why rows instead of a range lock.** MySQL cannot express "no overlapping range" as a
constraint. Locking the per-night ledger rows in ascending date order gives a real mutex,
prevents the classic phantom-overlap race, and cannot deadlock as long as every caller locks
in the same order (`(room_type_id, stay_date)` ascending).

**Conversion and release:**

| Event | Ledger effect | Reservation status |
|---|---|---|
| Booking created | `held_rooms += rooms` | `HELD` |
| Payment verified | `held_rooms −= rooms`, `sold_rooms += rooms` | `CONFIRMED` |
| Hold TTL elapsed / payment failed | `held_rooms −= rooms` | `EXPIRED` / `RELEASED` |
| Confirmed booking cancelled | `sold_rooms −= rooms` | `CANCELLED` |
| Allotment released at T−N | `held_rooms −= rooms` | `RELEASED` (`ALLOTMENT_RELEASED`) |
| Guest does not arrive | `sold_rooms −= rooms` after night audit | `NO_SHOW` |

`reconcile_room_inventory` recomputes both counters from reservations nightly and **alerts**
on drift before repairing anything. A silent auto-repair would destroy the evidence needed to
find the bug that caused it.

### 9.7 Documented limitation that remains

`ActivitySchedule.capacity` is still not enforced inside package bookings; activities are
sold standalone with their own capacity. Hotel rooms **are** now enforced per night, which
closes the previous limitation (old Q-04). Supplier-side inventory sync remains out of scope
(A-01): an operator can still sell a room the hotel has already given to someone else, and the
system cannot detect that until a supplier integration exists.

---

## 10. Cancellation policy model

Policies are versioned with the package so a booking always computes against the policy that
was in force when it was sold. A snapshot of the resolved tiers is also copied onto
`Booking.cancellation_policy_snapshot`.

```mermaid
graph LR
    A[days before departure] --> B{tier match}
    B -->|>= 30| C[free cancellation]
    B -->|15..29| D[25% penalty]
    B -->|7..14| E[50% penalty]
    B -->|0..6| F[100% penalty]
```

**Computation (BR-CAN-04):**

```
penalty_base   = subtotal − discount            # travel value, excludes tax and fees
penalty        = tier.penalty_amount(penalty_base)
tax_refund     = tax × (1 − penalty / penalty_base)   # proportional, unless non-refundable
refund         = amount_paid − penalty − service_fee − (tax − tax_refund)
```

Guards: `0 <= refund <= amount_paid`; `penalty <= penalty_base`. Tiers must be contiguous
and non-overlapping — validated at save time.

---

## 11. Package cloning and duplication

`packages.services.clone_version(source_version)` produces a new `DRAFT` version that copies
days, components, terms, add-ons and cancellation policy, and copies price books as `DRAFT`
with `valid_from = today`.

Not copied: availability (departures are deliberate), reviews, view counters, publish
metadata. Cloning is the primary mechanism for catalogue growth and for editing a published
package (VR-05).

---

## 12. Admin builder experience

The Django admin (Jazzmin) is the package builder. Requirements:

| Requirement | Implementation note |
|---|---|
| Day-wise editing | `PackageDay` as stacked inline under the version, with nested component inlines |
| Reordering | `display_order` / `day_no` with drag-and-drop admin (`admin-sortable` style) or numeric fields |
| Inventory picking | `raw_id_fields` + search on hotel/room/activity (never a 60k-row `<select>`) |
| Live total preview | Read-only panel calling `pricing.preview_cost(version)`, not a template calculation |
| Cost component table | `PackageCostComponent` inline grouped by type, with calculated vs effective columns |
| Component override | Service-backed field with a mandatory reason; writes `PricingOverrideLog` |
| Total cost override | Separate, permission-gated action; shows the delta against the computed total |
| Markup and margin | Markup type/value inputs with live computed selling price and margin percentage |
| B2C / B2B price | B2C selling price and B2B floor shown side by side, never cost |
| Discount and tax preview | Standing discount and computed tax displayed before the final customer price |
| Recalculate | Explicit button; never automatic on save, because it can wipe manual overrides |
| Approve pricing | Requires `pricing.approve_pricing`; locks the sheet until a new version is cloned |
| Negative-margin warning | Blocking banner with the exact shortfall, not a colour change |
| Validation feedback | `ValidationError` on the inline formset, not a 500 |
| Publish guard | Publish action runs VR-07 checks and lists every failure |
| Price book editing | Separate page, currency + market selectors, rules in a tabular inline |
| Usage warning | Before deleting/archiving inventory, show the referencing package count |
| Audit | Every save writes `AuditEvent` with changed fields |

Admin UX specifics belong to `UI_UX_SPECIFICATION.md` §9; the architectural rule is that
**admin never contains business logic** — it calls the same services the storefront uses.

---

## 13. Validation rules catalogue

| ID | Rule | Enforced at |
|---|---|---|
| VR-01…10 | Version lifecycle (§3.1) | Service |
| VR-11 | `Σ PackageDestination.nights == Package.duration_nights` | Publish |
| VR-12 | Exactly one `is_primary` destination | Publish |
| VR-13 | `PackageDay.day_no` contiguous 1..N | Publish |
| VR-14 | Every day has ≥1 activity **or** transport **or** free-text summary | Publish |
| VR-15 | `nights` on a `PackageDayHotel` ≤ remaining nights in the itinerary | Save |
| VR-16 | Room occupancy: `adults <= room_type.max_adults × rooms_count` | Save |
| VR-17 | `PackageAddOn.price_basis = PER_NIGHT` requires `nights` context | Save |
| VR-18 | Price book must contain a `BASE` ADULT rule per occupancy offered | Publish |
| VR-19 | `sell_amount >= cost_amount` unless margin override is authorized | Save |
| VR-20 | Cancellation tiers contiguous, non-overlapping, cover 0..∞ | Save |
| VR-21 | `min_pax <= max_pax`; `capacity >= min_pax` | Save |
| VR-22 | Add-on linked inventory must belong to the same destination (warning, not error) | Save |
| VR-23 | Meals declared on `PackageDay` must match the day's `PackageDayMeal` rows | Publish |
| VR-24 | B2B-only package requires at least one `CommissionRule` or `AgencyPriceRule` | Publish |
| VR-25 | `expected_margin_pct >= SiteSetting.margin_warning_threshold_pct`, unless `allow_negative_margin` with an approval reason | Publish |
| VR-26 | Σ base `PriceRule` lines for 2 adults equals `PackagePricing.b2c_selling_price` (tolerance 0) | Publish |
| VR-27 | `PackageCostSheet.computed_cost_total == Σ PackageCostComponent.effective_amount` (included lines) | Publish |
| VR-28 | Every component with `is_overridden = True` has `override_reason` ≥ 10 chars and `overridden_by` | Save |
| VR-29 | `RoomAllotment.rooms_per_night` for a departure never exceeds that room type's `total_rooms` on any night | Save |
| VR-30 | A hotel rate's `min_nights <= max_nights` and its season covers `valid_from..valid_to` | Save |
| VR-31 | Every `PackageDayHotel` room type's `max_occupancy` covers the day's declared occupancy | Publish |
| VR-32 | A published version's `PackageCostSheet` and `PackagePricing` are `APPROVED`, not `DRAFT` | Publish |

---

## 14. Performance considerations

| Concern | Approach |
|---|---|
| Package detail render | One query set with `prefetch_related` for days → components → inventory; target ≤ 40 queries |
| Price widget | Called on every date/pax change; pure computation + cached price book; target ≤ 40 ms |
| Listing pages | Denormalized `Package` columns (duration, primary destination, featured) avoid joining versions |
| Publishing | Bumps catalogue cache version; no eager re-render of all pages |
| Bulk price updates | Admin action runs a service that updates rules in batches of 500 inside a transaction, with audit summary |
| Snapshot writing | One row per booking; JSON payload ~3–8 KB |

---

## 15. Deferred to later phases

| Item | Phase | Note |
|---|---|---|
| `PackageBundle` (combo packages) | 04 | Table planned, not built |
| Supplier-side inventory sync (channel manager) | post-integration | Not planned; per-night inventory is operator-maintained |
| Automated yield / dynamic room pricing | not planned | Out of scope; markup is manual |
| Dynamic/yield pricing | not planned | Out of scope |
| Multi-currency price books per package (beyond 2) | 04 | Schema supports it already |
| Add-on dependency rules (e.g. insurance requires activity) | 05 | Would need a rule table |
| Group-tier pricing (10+ pax auto-discount) | 05 | Model as a `PROMO` rule per pax band |


---

## 12. Price precedence (remediation, 2026-11-30)

The previous implementation skipped `resolve_price()` whenever a departure had
`price_override`, which could bypass an agency-specific B2B price book. The
implementation is now:

```
segment base (B2C b2c_selling_price | B2B b2b_selling_price)
  → if departure.price_override is set: replace the base with the override
  → resolve_price(segment, currency, travel_date, agency, version)
       → select active price book (agency-specific first, then priority/scope)
       → apply exactly one rule (PROMO > SEASONAL > BASE)
  → tax_pct
  → service fee
```

The resulting breakdown is what `PriceSnapshot`, invoices, agency statements and
customer totals use. `price_resolution.base_source` records
`DEPARTURE_OVERRIDE` or `COST_SHEET`. Missing book/currency configuration raises
`PriceBookNotFound`; there is no silent fallback.

## 13. Publishing gate and immutability

`PackageVersion.publish(user)` is the only draft→published transition and calls
`apps/packages/readiness.py::assert_publishable`. A version is publishable when:

- the package has a name and code;
- itinerary days exactly cover 1…`duration_days` and each has a title;
- hotel segments occupy at least one night and do not overlap or exceed the tour;
- `seat_capacity >= 1`;
- the cost sheet exists, is APPROVED, has a positive total, no unconverted
  foreign-currency components and a positive B2C price;
- margin is not below the block threshold unless the actor may approve it.

After publication every business field of the version, its itinerary, hotel /
transport / activity / meal / guide components, cost sheet, cost components and
pricing are immutable (model, queryset, service and admin layers). **ARCHIVED is
an immutable state too**: archiving a published version (the only allowed move)
freezes it and its children exactly like PUBLISHED, and ARCHIVED → DRAFT or
PUBLISHED is refused. Changes require a new `PackageVersion`, which can be
published independently while historical bookings keep pointing at their original
version. MySQL triggers in `packages.0005_archived_version_immutability` enforce
the same rules for raw SQL; see `ARCHITECTURE.md` §16.2.


## 14. Round-2 immutability hardening

- `PackageVersion.save()` has **no** `allow_published_edit` escape hatch. Only the
  private `_publishing=True` path inside the atomic `publish()` can change
  lifecycle state.
- `bulk_create`/`bulk_update` are blocked for published **and archived**
  versions, every version child (days, hotel/transport/activity/meal/guide), cost
  sheets, cost components and pricing. Draft records remain
  bulk-creatable/editable.
- `Package` customer-visible content (name/name_bn, summary, description(s),
  highlights, inclusions, exclusions, terms, cancellation policy, destinations,
  hero image, category/type, SEO text) is frozen once the package has a published
  version. Only `is_featured`, `sort_order`, `status`/`current_version`/
  `published_at` (through publish/archive) remain mutable; they are merchandising
  or lifecycle flags and do not change what a historical booking bought.
- `Package.destinations` M2M changes are blocked by a `m2m_changed` signal and the
  admin field is read-only for published packages.
- `publish()` is one transaction: `SELECT … FOR UPDATE` on the version and
  package, readiness validation, version update, package pointer/status/timestamp.
  Any failure rolls back everything; concurrent callers publish exactly once.
- Limits: raw SQL and direct database-console edits still bypass Python guards
  (no MySQL triggers); bulk operations are covered.

## 15. Commercial approval

The precedence in §12 is an engineering decision, **not** an approved commercial
policy. No owner approval record exists. It must be signed off before being
presented to agencies or customers as contractual pricing.
