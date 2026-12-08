# WP06.2a — Data, Matching and Query Design

**Project:** Atlas — International Travel Package Marketplace
**Work package:** WP06.2a — Package Accommodation Discovery
**Document:** WP06.2A-DQ
**Status:** **PROPOSED DESIGN — NO MIGRATION OR IMPLEMENTATION AUTHORIZED**
**Date:** 2026-12-06

---

## 1. Purpose

This document describes how date/party package discovery can be computed from
the **existing** models and shared inventory ledger, and where the current
schema is insufficient. It states query budgets, index expectations and
N+1 protections. It does not create a migration, model field, index,
denormalised cache or service implementation.

The model and service names below are the current repository names. Field
statements are **EXISTING BEHAVIOUR** unless marked otherwise.

---

## 2. Existing data model relevant to discovery

| Model | Fields used for discovery | Existing indexes and constraints |
|---|---|---|
| `Package` | `status`, `current_version`, `published_at`, `is_featured`, `sort_order`, `slug`, `package_type` | Unique `slug`; indexes `(status, package_type)` and `(status, is_featured)` |
| `PackageVersion` | `status`, `version_number`, `duration_days`, `seat_capacity`, `party_adults`, `party_children`, `party_rooms`, `price_book`, `tax_pct` | Unique `(package, version_number)`; index `(package, status)`; duration and room constraints |
| `PackageDeparture` | `departure_date`, `return_date`, `seat_capacity`, `booked_seats`, `held_seats`, `status`, `price_override` | `departure_date` indexed; `status` indexed; unique `(version, departure_date)`; non-negative counters; return date after departure |
| `PackageHotelComponent` | `day_from`, `day_to`, `hotel`, `room_type`, `rooms`, `meal_plan`, `cost_per_night` | No unique index; no index on `version` beyond the FK |
| `Hotel` | `status`, `star_rating`, `destination`, `city`, `facilities` | Indexes `(status, destination)` and `(status, star_rating)`; M2M facilities |
| `RoomType` | `hotel`, `is_active`, `max_adults`, `max_children`, `max_occupancy`, `default_inventory`, `base_price`, `meal_plans` | Unique `(hotel, code)`; active flag; occupancy constraints |
| `RoomRate` | `room_type`, `date_from`, `date_to`, `price_per_night`, `priority`, `is_active` | Index `(room_type, date_from, date_to)` |
| `MealPlan` | `code`, `name`, `price_per_person_per_night` | Unique `code` |
| `RoomInventoryDay` | `room_type`, `stay_date`, `total_rooms`, `blocked_rooms`, `stop_sell` | Unique `(room_type, stay_date)`; index `(room_type, stay_date)` |
| `RoomReservation` | `room_type`, `stay_date`, `status`, `rooms`, `allotment_rooms`, `is_active` | Index `(room_type, stay_date, status)`; unique `(booking_room, stay_date, is_active)` |
| `RoomAllotmentNight` | `room_type`, `stay_date`, `rooms`, `consumed`, `released`, `status`, `owner_type`, `package_version` | Index `(room_type, stay_date, status)`; unique owner/day key; positive-owner constraint |
| `PriceBook` | `segment`, `currency`, `valid_from`, `valid_to`, `date_scope`, `priority`, `agency`, `is_active` | Index `(segment, currency, is_active)`; validity and B2C/B2B constraints |
| `PriceBookRule` | `price_book`, `kind`, `package_version`, `departure_date_from`, `departure_date_to`, `adjustment_pct`, `fixed_amount`, `priority`, `is_active` | FK index only; no dedicated discovery index |
| `PackageCostSheet` | `version`, `status`, `final_cost` | One-to-one with version |
| `PackagePricing` | `cost_sheet`, `b2c_selling_price`, `b2b_selling_price`, `b2b_floor_price` | One-to-one with cost sheet |

### 2.1 Verified relationships

- A package has many versions; `current_version` points at one version.
- A version has many departures, hotel components, transport components,
  activity components, meal components, guide components and itinerary days.
- A hotel component belongs to one version and points at a `Hotel`, a
  `RoomType` and optionally a `MealPlan`.
- A package has many destinations through a M2M; hotel components do not
  carry their own destination.
- Room inventory is shared by packages and standalone hotels through
  `RoomInventoryDay` and `RoomReservation`.
- A `PACKAGE`-owned allotment is identified by `owner_type = PACKAGE` and
  `package_version`; its rooms are invisible to other channels.
- A package's selling price is read from `PackagePricing`; a departure
  override is a date-specific alternative base.

---

## 3. Matching model

### 3.1 Search domain

```text
domain = publicly visible packages
         ∩ packages with at least one departure in the requested date/month
         ∩ packages matching destination, type, duration and component filters
```

Public visibility is:

```text
Package.status = PUBLISHED
AND Package.current_version IS NOT NULL
AND Package.current_version.status = PUBLISHED
```

This mirrors `package_queryset()` and `published_packages()`; discovery must
reuse one of those querysets rather than construct a weaker filter.

### 3.2 Input parsing

| Input | Parsed form | Rejection behaviour |
|---|---|---|
| `destination` | Active destination slug | Unknown slug returns no results, not all results |
| `departure_date` | ISO `date` | Malformed or past date returns a field error |
| `month` | `(first_day, next_month_first_day)` | Malformed month returns a field error; month and exact date together return a field error |
| `adults` | Integer in range | Out-of-range or non-integer returns a field error |
| `children` | Integer in range | Out-of-range or non-integer returns a field error |
| `rooms` | Integer in range or absent | See §7; absent must not be silently replaced with a different value in the response |

No filter parameter may be accepted and ignored. If a parameter cannot be
honoured, the response must say so.

### 3.3 Departure eligibility predicate

For a candidate version `v` and a requested date scope `S`:

```text
def eligible(departure, party_pax, rooms_needed):
    if departure.departure_date not in S:
        return False
    if departure.status not in {SCHEDULED, ON_REQUEST}:
        return False
    if departure.seats_available < party_pax:
        return False
    for component in v.hotel_components:
        for night in occupied_nights(component, departure.departure_date):
            available = sellable_rooms(
                component.room_type_id,
                night,
                owner_package_version=v,
            )
            if available < rooms_needed:
                return False
    return True
```

`occupied_nights` uses the same day arithmetic as
`hotels.services.nights_between` and the existing
`packages.services.hotel_stay_nights`:

```text
night = departure_date + (component.day_from - 1) + offset
offset in [0, component.nights)
```

Stop-sell is already inside `sellable_rooms`; discovery must not read
`RoomInventoryDay` directly in a way that bypasses it.

### 3.4 Party room requirement

Three definitions exist today and must not be conflated:

| Definition | Source | Used by |
|---|---|---|
| Fixed package room profile | `PackageVersion.party_rooms` | `package_capacity` and `Booking.rooms_total` |
| Party-derived room need | `RoomType.rooms_for(adults, children)` | `capacity_for_mix` when `rooms` is absent |
| Explicit requested rooms | Search input | `capacity_for_mix` room-capacity maths, but not price, booking or reservation persistence |

The current booking path stores `rooms_total = version.party_rooms * parties`
and reserves `component.rooms * parties`. It does not persist the requested
rooms. Therefore an explicit rooms input can change which departures are shown
but cannot be honoured by the booking. That is the core requested-rooms gap.

### 3.5 Price relationship

- Card price is the cost-sheet `b2c_selling_price` (or the agency `b2b`
  base when the caller is an active agency).
- `price_party` is the only authoritative party/departure price. It applies a
  `price_override`, one price-book rule, tax and the service fee.
- `resolve_price` can raise `PriceBookNotFound`; discovery must catch it and
  label the result "Price on request".
- Price-book resolution is not bulk; a per-card resolve would be an N+1.

---

## 4. Query design

### 4.1 Proposed list query sequence

The proposed design keeps the page to a bounded number of queries, independent
of the number of candidate packages.

| # | Query | Rows returned | Purpose |
|---|---|---|---|
| Q1 | Session/user and language context | 0–2 | Authentication and B2B segment |
| Q2 | Package base queryset with visibility, destination, type and duration filters | Matching candidate set, bounded only by the approved candidate-set semantic | Candidate packages before availability filtering |
| Q3 | Pagination count | 1 | Total result count |
| Q4 | Destination prefetch for candidates | Destinations of candidates | Card chips |
| Q5 | Departures in the requested range for candidate package IDs | Matching departures | Date/month eligibility and nearest departure |
| Q6 | Hotel components for candidates with `select_related(hotel, room_type, meal_plan)` | Components | Accommodation display and filter |
| Q7 | Hotel facilities for candidate hotels | Facility rows | Facility chips/filters |
| Q8 | `RoomInventoryDay` totals and blocked rooms for the candidate room-type/date rectangle | Superset of needed nights | Sellable maths |
| Q9 | `RoomReservation` active/consumed room sums for the same rectangle | Superset | Reservations held |
| Q10 | `RoomAllotmentNight` held rooms for the same rectangle and candidate package versions | Superset | General pool held-out and own allotment |
| Q11 | Price books for the relevant segment/currency and date | Small candidate set | Price resolution, only when a date price is requested |
| Q12 | Rules for the selected books | Small candidate set | Price rules, only when a date price is requested |

The exact count depends on whether a date/party is supplied and whether
B2B price resolution is needed. The design target is:

| Page | Proposed budget |
|---|---|
| Package list with no date/party | ≤ 12 queries (preserve current budget) |
| Package list with date/party and no B2B price rules | ≤ 18 queries |
| Package list with date/party and price rules | ≤ 22 queries |
| Autocomplete | ≤ 6 queries (preserve) |
| Package detail | ≤ 20 queries (preserve); any extra departure/availability block must be lazy or separately budgeted |
| Unified search | ≤ 15 queries (preserve) |

These budgets are **PROPOSED** and need G2 approval. They are not current
assertions.

### 4.2 Bulk inventory aggregation

The existing `sellable_rooms` is a per-night function with up to five queries
(room type lookup, inventory row, reservation aggregate, allotment held-out,
owner allotment). Calling it for every candidate night is not acceptable.

The proposed replacement is a **bulk read helper** that returns a dictionary
keyed by `(room_type_id, stay_date)`:

```text
bulk_sellable_rooms(room_type_ids, date_from, date_to, owner_versions=())
    -> {(room_type_id, stay_date): sellable_rooms}
```

Implementation shape:

1. One query for `RoomType` defaults and hotel tax context for the candidate
   room types.
2. One query for `RoomInventoryDay` rows over the candidate date range and
   room types; missing rows fall back to `RoomType.default_inventory` and
   `stop_sell = False`.
3. One aggregate query for active/consumed `RoomReservation.rooms` grouped by
   `(room_type, stay_date)`.
4. One aggregate query for `RoomAllotmentNight` held rows grouped by
   `(room_type, stay_date, package_version)` for the whole candidate
   rectangle. This must include **every** owner, not only candidate packages,
   because the general pool subtracts all held-out rooms; the owner key is
   carried so the caller's own remaining can be added back.
5. Python computes, per key:

```text
general = max(total - blocked - reservations - all_held_out, 0)
own_remaining = sum(remaining for the requesting package version, if any)
sellable = general + own_remaining
```

Important correctness rules:

- `general` must subtract **all** held-out allotment rooms, including other
  packages and agencies.
- `own_remaining` must add back only the requesting package's own
  `PACKAGE`-owned allotment, matching `sellable_rooms`.
- A missing inventory row uses the room type default, not zero.
- A stop-sell row makes that key zero regardless of the arithmetic.
- The rectangle query may return rows outside the exact component/night pairs;
  Python must select the exact pairs and never treat a superset row as
  availability for a different date.

### 4.3 Index review

| Access path | Existing index | Expected use |
|---|---|---|
| Departure by date/status for candidate versions | `departure_date`; `status`; unique `(version, departure_date)` | Range/point filtering and joins |
| Hotel components by candidate versions | Version FK index | Join from versions |
| Inventory by room types and date range | `(room_type, stay_date)` unique and index | Range scan |
| Reservations by room types and date range | `(room_type, stay_date, status)` | Aggregate filtered by status |
| Allotments by room types and date range | `(room_type, stay_date, status)` | Aggregate filtered by held status |
| Packages by status/type/featured | `(status, package_type)`, `(status, is_featured)` | Visibility and sorting |
| Hotels by status/destination/star | `(status, destination)`, `(status, star_rating)` | Component filter and card display |

No new index is authorized. If `EXPLAIN` shows a full scan on the candidate
rectangle, that is a G2 blocker requiring a separately approved index
migration, not an in-place schema change.

### 4.4 Pagination and availability ordering

A correctness trap: filtering by availability after pagination gives a page
with fewer results and an incorrect total. The proposed design must:

1. apply date/party/component filters in the database where possible;
2. compute inventory eligibility for the candidate set **before** pagination;
3. derive the count from eligible results, not from the unfiltered queryset;
4. bound the candidate set with a documented maximum (for example the first
   N matching packages) if exact count would be unbounded.

The bounded-candidate option changes result semantics and must be an explicit
owner decision, not a hidden implementation shortcut.

---

## 5. Schema gaps

| Gap | Why current schema cannot represent it safely | Options | Status |
|---|---|---|---|
| Requested rooms | `Booking` stores `rooms_total` from the version profile; price and reservation do not accept requested rooms | (a) omit the control; (b) filter-only with honest warning; (c) add requested rooms to booking/price/reservation in a separate WP | **PENDING OWNER DECISION** |
| Sales window | No field on package or departure | Separate A-06-11 WP | **PENDING OWNER DECISION** |
| Booking cutoff | No field | Separate A-06-11 WP | **PENDING OWNER DECISION** |
| Minimum notice | No field | Separate A-06-11 WP | **PENDING OWNER DECISION** |
| Maximum party | No field; seat/room capacity only | Separate A-06-11 WP | **PENDING OWNER DECISION** |
| Stop-new-booking | No field; departure status is coarse | Separate A-06-11 WP | **PENDING OWNER DECISION** |
| Per-departure sellable-party cache | Capacity is computed live from the ledger | Denormalised field would need migration and invalidation rules | **PENDING TECHNICAL INVESTIGATION** |
| Date-specific card price | No stored per-departure/party price | Bulk price resolution or a stored minimum; either is new behaviour | **PENDING TECHNICAL INVESTIGATION** |
| Structured enquiry/departure link | `QuoteRequest` has package and travel date, no departure FK | Add a departure reference in a separate quotes/booking WP | **PENDING OWNER DECISION** |
| Component-less package state | A version may have no hotel component | Exclude from accommodation discovery or label seat-only | **PENDING OWNER DECISION** |
| Component filter indexes | Facilities is M2M; meal plan/room type are FKs | Existing joins may be sufficient; measure before proposing an index | **PENDING TECHNICAL INVESTIGATION** |

No migration is authorized by this document. A schema change would need its
own approved work package, fresh MySQL migration, integrity test and rollback
plan.

---

## 6. Query-budget verification plan

Every implementation claim must be measured, not estimated:

| Measurement | Method | Pass condition |
|---|---|---|
| Package list with/without date/party | `CaptureQueriesContext` around the view or API request | Within the approved budget |
| Autocomplete | Same, with a two-character query | ≤ 6 |
| Unified search | Same, with a real query | ≤ 15 |
| Package detail | Same, with a selected departure | ≤ 20 or the approved new budget |
| Bulk aggregation shape | Count queries for 1 vs 20 candidate packages | Constant, not proportional to candidate count |
| No N+1 | Fixture with 20 packages, 3 components and 5 nights each | Query count does not grow per package or night |
| Index use | `EXPLAIN` on the candidate rectangle and departure range | Documented index, no full scan |
| Cold cache | Run with an empty cache and then a warm cache | Budget holds on the first request; caching is not used to mask N+1 |

The measurement must include the real middleware, session, authentication and
pagination queries, because those are part of the page budget.

---

## 7. Test data design

The acceptance fixtures need enough real rows to expose N+1 and date errors:

| Fixture | Minimum content |
|---|---|
| Destinations | Two active destinations, one inactive |
| Hotels | Active 4-star and 3-star hotels in different destinations; one inactive hotel |
| Room types | Two room types per hotel with distinct occupancy and meal plans |
| Facilities | At least two filterable facilities, one shared |
| Meal plans | `CP`, `MAP`; one component without a meal plan |
| Packages | 20 published packages across both destinations; one draft; one archived; one published with no hotel components |
| Versions | Published current versions with 2–4 day itineraries and 1–2 hotel segments |
| Departures | Exact-date match, month-only match, past, cancelled, sold out, completed, on request, zero seats |
| Inventory | Full nights, one short night, stop-sell night, missing inventory row with a default |
| Reservations | Active rooms, consumed rooms, released rooms |
| Allotments | A package-owned allotment, an agency-owned allotment, an expired allotment |
| Pricing | One package with no pricing, one with a departure override, one B2B price book, one missing price book |
| B2B | Two agencies with different price books and allotments |

Fixtures must be created through model/services paths that preserve
constraints, not by bypassing them with invalid rows.

---

## 8. Risks specific to data and queries

| Risk | Consequence | Mitigation |
|---|---|---|
| Per-night `sellable_rooms` loop | Hundreds of queries and a timeout | Bulk aggregate helper with a fixed query count |
| Availability filtered after pagination | Wrong count and missing results | Filter before pagination or bound the candidate set explicitly |
| Package's own allotment omitted | Package appears sold out although it has rooms | Pass the requesting version into capacity and add its remaining allotment |
| Allotment included for all viewers | One agency or package consumes another's rooms | Filter general held-out and add only the caller's own remaining |
| Missing inventory row treated as zero | Packages wrongly sold out | Fall back to `RoomType.default_inventory` |
| Stop-sell bypass in a custom query | Unsellable stay appears available | Reuse `sellable_rooms` semantics or reproduce stop-sell exactly |
| `UTC` date boundary | A same-day Bangladesh departure disappears or appears early | Explicit reference-timezone decision; no silent use of server UTC |
| Price book per card | N+1 and price leakage | Card from-price only; bulk price only if approved |
| `PriceBookNotFound` | 500 or zero price | Catch and label "Price on request" |
| Cached result treated as live | Stale availability promise | No view-level caching without a separately approved decision; label availability as indicative |
| Requested rooms shown but ignored | Customer books a different room count | Do not ship the control until the end-to-end decision is approved |

---

## 9. Non-authorization statement

This design does not authorize:

- a model field or index;
- a migration;
- a query cache or denormalised sellable-parties field;
- a change to `sellable_rooms`, `capacity_for_mix`, `package_capacity`,
  `price_party` or `reserve_rooms`;
- a change to booking, pricing, tax, service fee or allotment behaviour;
- a new search service or external index;
- a requested-rooms booking change;
- a supplier or live-inventory integration.

**END OF DATA AND QUERY DESIGN — SCHEMA UNCHANGED.**
