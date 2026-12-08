# WP06.2a — Package Accommodation Discovery Technical Specification

**Project:** Atlas — International Travel Package Marketplace
**Work package:** WP06.2a — Package Accommodation Discovery
**Document:** WP06.2A-TS
**Status:** **PROPOSED PLANNING SPECIFICATION — NOT AUTHORIZED FOR IMPLEMENTATION**
**Date:** 2026-12-06
**Owner approval basis:** A-06-8, A-06-9, A-06-10 and A-06-13 (scope only)
**Implementation gate:** G2 — **NOT SUBMITTED**

---

## 1. Purpose and authority

This document specifies how package-first accommodation discovery would work
after a separate G2 gate approval. It is a technical specification and
implementation-readiness input, not an implementation, not an owner decision
and not authorization to change code, models, migrations, APIs, templates,
settings, dependencies, tests or data.

The approved scope comes from the Phase 06 owner decisions:

| Decision | Owner-approved substance | Effect on WP06.2a |
|---|---|---|
| A-06-8 | Package-first discovery; hotels are package components; standalone hotels are not the primary result | Replaces standalone hotel discovery as the primary customer journey |
| A-06-9 | Inputs: destination + date/month + adults + children + rooms | Defines the discovery input contract, subject to the model-capability findings below |
| A-06-10 | Instant Booking and Request a Quote both preserved; `ON_REQUEST` is an enquiry/Admin confirmation, never instant confirmation | Constrains the `ON_REQUEST` CTA and state labels; full booking semantics are a separate approved scope |
| A-06-13 | WP06.2a is re-scoped to package accommodation/component discovery; approval does not authorize implementation | Sets this work package's boundary |

A-06-11 (sales window, booking cutoff, minimum notice, maximum party and
stop-new-booking), A-06-12 (Admin-published availability authority),
A-06-14 (supplier boundary) and A-06-15 (package-first My Trips) are approved
future constraints. They are referenced here; they are not implemented by
WP06.2a.

This specification preserves the accepted WP06.1 delivery (commit `9df6956`),
the accepted repository state `03dc264`, the reconciliation commit `2f86c5c`,
and the owner-approval documentation commits `2090e2f` and `469d8f3`.

---

## 2. Scope

### 2.1 In scope for this specification

- The package-first discovery journey: destination, date/month, adults,
  children and rooms.
- Eligibility of published packages and their departures for the requested
  travel requirements.
- Party and capacity matching against the shared room inventory ledger.
- Package accommodation/component discovery from the Admin-managed hotel
  accommodation catalogue already referenced by published package versions.
- Result-card content, component comparison, availability states, price
  labelling and honesty of `ON_REQUEST`.
- Filtering and sorting in the package context.
- Preservation of existing `/hotels/` pages and standalone hotel booking
  workflows.
- Server-side security, query design, bilingual labels, responsive browser QA
  and regression protection.

### 2.2 Explicitly out of scope

- WP06.2a implementation, code changes or migrations.
- WP06.2b, WP06.3 and every later package.
- A standalone hotel rate search or standalone hotel booking CTA as the
  primary discovery product.
- Airline GDS, hotel channel-manager or live supplier inventory integration.
- Supplier confirmation, supplier inventory authority or supplier pricing.
- Changes to costing, quotation, booking, payment, voucher, invoice, credit
  note or B2B behaviour.
- Review-dependent filters, review aggregation or review pages (WP06.2b/WP06.3).
- Map UI or map-provider selection (A-06-2 remains pending).
- A new search service, external search provider or search index.
- Booking-eligibility controls approved by A-06-11.
- Any extension of `ON_REQUEST` booking behaviour (A-06-10 requires a future
  approved work package).

---

## 3. Verified current implementation

The following statements are **EXISTING BEHAVIOUR**, verified in the current
repository. They are the baseline the specification must respect.

### 3.1 Package and departure model

| Model | Relevant fields | Verified role |
|---|---|---|
| `Package` | `status`, `current_version`, `published_at`, `is_featured`, `sort_order`, `slug` | Product identity; public visibility requires `PUBLISHED` and a published current version |
| `PackageVersion` | `status`, `version_number`, `duration_days`, `seat_capacity`, `party_adults`, `party_children`, `party_rooms`, `price_book`, `tax_pct` | Immutable-once-published composition; fixed party profile and seat capacity |
| `PackageDeparture` | `departure_date`, `return_date`, `seat_capacity`, `booked_seats`, `held_seats`, `status`, `price_override`, `notes` | Date-specific inventory and optional price override; `status` includes `SCHEDULED`, `ON_REQUEST`, `SOLD_OUT`, `CANCELLED`, `COMPLETED` |
| `PackageHotelComponent` | `day_from`, `day_to`, `hotel`, `room_type`, `rooms`, `meal_plan`, `cost_per_night` | Hotel stay segment inside a version; several segments per version are allowed |
| `PackageDay` | `day_number`, `title`, `overnight_at` | Day-by-day itinerary; accommodation is not a booking unit here |
| `PackageCostSheet` | `status`, `final_cost`, `markup_pct` | Internal cost; frozen after version publication |
| `PackagePricing` | `b2c_selling_price`, `b2b_selling_price`, `b2b_floor_price` | Approved selling prices used as the segment base |

Verified supporting facts:

- `PackageDeparture.is_bookable` is `status in {SCHEDULED, ON_REQUEST}` and
  `seats_available > 0`. It does **not** check hotel room inventory, booking
  cutoffs, minimum notice, maximum party or `ON_REQUEST` semantics.
- `PackageDeparture.seats_available` is
  `max(seat_capacity - booked_seats - held_seats, 0)`.
- `PackageHotelComponent.nights` is `max(day_to - day_from, 0)`; there is no
  database constraint on the number of hotel segments or on overlapping nights
  beyond the service-level `validate_itinerary` check.
- `PackageHotelComponent.meal_plan` is optional and is the only meal-plan link
  on a package hotel segment.
- `PackageVersion` stores a fixed `party_adults`, `party_children` and
  `party_rooms` profile. There is no per-search party stored on a package.
- `PackageDeparture` has no sales-window, booking-cutoff, minimum-notice,
  maximum-party, stop-new-booking or deposit field.

### 3.2 Package discovery services and routes

| Surface | Verified behaviour |
|---|---|
| `packages:list` (`apps/packages/views.py`) | Filters by free text, destination slug, package type, duration band and maximum from-price; sorts in Python by featured, price or duration; paginates nine per page |
| `search_packages` (`apps/packages/services.py`) | Filters by text, destination, package type and duration; no date, party, room, departure, availability or accommodation-component filter |
| `core:search` (`apps/core/views.py`) | WP06.1 unified preview across destinations, packages and hotels; five results per group; no date or party input |
| `GET /api/v1/search/autocomplete/` (`api:search-autocomplete`) | Grouped suggestions for destinations, packages and hotels; minimum two characters; maximum eight suggestions; short queries return no results |
| `packages:detail` | Shows itinerary, hotel segments, inclusions/exclusions, terms and future departures; chooses the first future departure by default; computes price and capacity for that departure only |
| `packages:book` | Posts one departure, party count, adults/children, contact details and an idempotency key; redirects to payment |
| `quotes:request` | Package-level quote request form; no departure field; writes `QuoteRequest` with an optional package and travel date |

Verified limitations relevant to this work package:

- The package list has no date, adult, child or room input.
- The package list does not check whether a package has any eligible future
  departure; a published package with no departures is still listed.
- The detail page presents all future `SCHEDULED` and `ON_REQUEST` departures
  in one selector and does not distinguish instant from enquiry.
- The detail page computes capacity without the package's own
  `PACKAGE`-owned allotment rooms, so it can understate sellable parties when
  an allotment exists for the version.

### 3.3 Shared inventory and capacity

| Service | Verified behaviour |
|---|---|
| `sellable_rooms` (`apps/inventory/services.py`) | Per room type and stay date: total or `RoomType.default_inventory`, minus blocked rooms, minus active/consumed reservations, minus rooms held out by allotments; adds the requesting owner's own remaining allotment |
| `hotel_availability` | Best sellable room count per hotel across its active room types for a party |
| `package_capacity` (`apps/packages/services.py`) | Converts seats and rooms to parties using the fixed version profile; worst hotel night binds; calls `sellable_rooms` without the requesting package owner |
| `capacity_for_mix` | Party-specific variant of the same calculation; accepts adults/children and an optional room count, but the `rooms` argument is not used in the capacity result |
| `reserve_rooms` | Reserves every night under ascending `(room_type, stay_date)` locks, validates availability and consumes matching package or agency allotment rooms |
| `expire_allotments` | Releases unsold allotment rooms at T−N days before the stay |

Verified gaps:

- Discovery and detail capacity calls do not pass `owner_package_version`, so a
  package that relies on its own allotment is measured against the general pool
  only.
- There is no bulk availability API; each `sellable_rooms` call performs its own
  queries. Looping over packages, departures, components and nights would be an
  N+1 pattern far outside any current budget.

### 3.4 Pricing

| Surface | Verified behaviour |
|---|---|
| `Package.from_price` | Reads the current published version's cost sheet `b2c_selling_price`; it is not departure-specific, party-specific or date-book-specific |
| `price_party` | Uses the segment base from `PackagePricing`, replaces it with `PackageDeparture.price_override` when present, then applies one price-book rule (PROMO > SEASONAL > BASE), tax and the service fee |
| `resolve_price` | Loads the selected price book and its active rules; a missing eligible price book raises `PriceBookNotFound` |
| Detail page | Catches a pricing exception and renders no price instead of failing the page |
| List page | Uses `Package.from_price` only; no departure or party price is resolved |

Consequences:

- A list-card "from" price is the cost-sheet B2C price, not the cheapest
  eligible departure price. It must be labelled as a from-price, not as a
  confirmed price for the requested date or party.
- A departure `price_override` is applied only on the detail/price path, never
  on list cards.
- Price-book resolution is per package and is not bulk; resolving it for every
  card would be another N+1.

### 3.5 Booking eligibility and `ON_REQUEST`

Verified current behaviour:

- `create_package_booking` rejects only `CANCELLED` and `SOLD_OUT`
  departures. It accepts `ON_REQUEST` through the same instant package
  booking path as `SCHEDULED`.
- `book_package` rejects only `CANCELLED`, `SOLD_OUT` and `COMPLETED`, then
  calls `create_package_booking`.
- The package booking API accepts both `SCHEDULED` and `ON_REQUEST` departure
  dates and creates a booking with `PENDING_PAYMENT`.
- `BUSINESS_RULES.md` BR-AVL-06 states that `ON_REQUEST` departures accept
  quote requests only and never instant bookings.
- `PACKAGE_ENGINE.md` §9.4 states that `ON_REQUEST` accepts quote-style
  requests but never instant bookings.
- `QuoteRequest` has a package foreign key and a travel date, but no departure
  foreign key; the quote request form does not collect a departure.

This is a pre-existing contradiction between the documented rule and the
implemented instant-booking path. WP06.2a must not present `ON_REQUEST` as
instant, but repairing the booking path is a separate work package.

### 3.6 Admin surface

| Admin object | Verified controls |
|---|---|
| `PackageVersionAdmin` | Version fields, party profile, duration, seat capacity, price book, tax; publish and archive actions; immutability once published |
| `PackageDepartureAdmin` | Departure and return dates, status, seat capacity, booked/held counters, price override, notes |
| `PackageCostSheetAdmin` | Recalculate and approve cost components |
| `PackagePricingAdmin` | B2C/B2B selling prices, B2B floor and margin readout |
| `RoomInventoryDayAdmin` | Per-night total, blocked rooms, stop-sell; explicit permission to manage inventory and override stop-sell |
| `RoomAllotmentNightAdmin` | Allotment rooms, owner, release window, consume/release actions |
| `AllotmentSeriesAdmin` | Generate nightly allotments |

Missing Admin controls (approved future scope, not implemented):

- sales opening and closing window;
- booking cutoff;
- minimum advance notice;
- maximum party size;
- stop-new-booking;
- a structured departure-level enquiry/confirmation state.

### 3.7 API and documented contract

Implemented package endpoints:

| Endpoint | Implementation |
|---|---|
| `GET /api/v1/packages/` | Text, destination, theme/package type, duration bounds and ordering; no date, party, room, departure, price or component filter |
| `GET /api/v1/packages/{slug}/` | Detail, itinerary, hotel segments, upcoming departures and quote-request URL |
| `GET /api/v1/packages/{slug}/availability/?month=YYYY-MM` | Future departures for a month; a `date`/`adults` parameter only toggles capacity calculation, it does not filter by date |
| `POST /api/v1/packages/{slug}/price/` | Body: `departure_date`, `adults`, `children`, `parties`, `coupon_code`, `currency` |
| `POST /api/v1/bookings/` | Creates an instant package booking for a departure date; requires `Idempotency-Key` |

Documented-but-missing package filters in `docs/API_CONTRACTS.md`:

| Documented filter | Implementation status |
|---|---|
| `departure_from` / `departure_to` | **NOT IMPLEMENTED** |
| `pax` | **NOT IMPLEMENTED** |
| `price_min` / `price_max` | **NOT IMPLEMENTED** (hotel list has `min_price`/`max_price`) |
| `star_rating` for packages | **NOT IMPLEMENTED** |

The documented price body also names `children_ages[]`, `infants` and
`addon_ids[]`; the implemented serializer accepts `children`, `parties` and
`coupon_code` instead. This specification must not silently re-document the
contract as if those fields existed.

### 3.8 Bilingual, responsive and QA baseline

- UI strings are translated with `{% trans %}` in templates; the Bengali
  catalogue is `locale/bn/LC_MESSAGES/django.po`.
- Package, version, day, hotel, destination, room type and facility models
  carry `_bn` display fields; `MealPlan` has no `_bn` field.
- The browser QA harness (`scripts/browser_qa.py`) records eight real
  journeys at `360`, `390`, `768`, `1024` and `1440` pixels, with screenshots
  and horizontal-overflow measurements.
- The WP06.1 acceptance evidence records 535 passed, 3 skipped, 32/32
  journeys, 212/212 checks, 130 screenshots, no overflow and no console
  errors.
- Query budgets currently asserted: home and public list pages at most 12
  queries, package detail at most 20, hotel detail at most 25, unified search
  at most 15 and autocomplete at most 6.

---

## 4. Proposed customer journey

The following journey is **PROPOSED** and takes effect only after G2 approval.

### 4.1 Entry points

| Entry point | Proposed behaviour |
|---|---|
| `/packages/` | Primary package-first discovery page with destination, date/month and party inputs |
| `core:search` unified page | Package results become package-first; hotels remain as a secondary group and link to the preserved `/hotels/` storefront |
| Home page | Keeps the featured-package module; no new search form is required by WP06.2a |
| Destination detail | Links to `/packages/?destination=<slug>`; no second package engine |

### 4.2 Discovery inputs

| Input | Type | Proposed default | Validation |
|---|---|---|---|
| `destination` | Slug select | empty = anywhere | Must match an active destination slug; unknown values are ignored or return an empty state |
| `departure_date` | ISO date | empty | Must be today or later in the agreed reference timezone; a past date returns a validation message |
| `month` | `YYYY-MM` | empty | Mutually exclusive with an exact date; must be a valid month no earlier than the current month |
| `adults` | Integer | `2` | `1..12`; required when any date or party input is supplied |
| `children` | Integer | `0` | `0..8` |
| `rooms` | Integer | empty | See the unresolved rooms decision in §10; not silently substituted |
| `sort` | Choice | `recommended` | `recommended`, `price_low`, `price_high`, `duration`, `departure_soon` |

If no date/party input is supplied, the page keeps the existing published
package catalogue behaviour and its 12-query budget. Date/party matching is
applied only when a date or month plus a valid party is supplied.

**PROPOSED:** exact `departure_date` means the package departure starts on that
date. A month means a departure in that calendar month. No "flexible ±N days"
window is proposed; adding one would need a separate owner decision.

### 4.3 Eligibility rules

A package may appear in a date/party result only when all of the following are
true:

1. The package row is `PUBLISHED`, has a current version, and that version is
   `PUBLISHED` (`package_queryset` / `published_packages`).
2. It has at least one departure matching the requested date or month and
   satisfying the departure eligibility rules in §5.2.
3. The requested party fits the package's seat and room capacity on that
   departure.
4. Every hotel night of the package stay has enough sellable rooms for the
   requested party, after the package's own allotment is included.
5. The requested destination matches one of the package's destinations.

A package with no eligible departure in the requested date/month is excluded,
not shown with a misleading "available" label.

### 4.4 Result-card anatomy

Each result card is **PROPOSED** to show:

| Element | Content | Truthfulness rule |
|---|---|---|
| Title and summary | Localized package name and summary | Published content only |
| Duration | Days and nights from the current published version | No estimated duration |
| Destinations | Localized destination chips | Only actual M2M destinations |
| Accommodation | Each hotel segment: hotel, star rating, room type, nights, meal-plan code | Actual `PackageHotelComponent` data; no invented facilities |
| Departure | Matching departure date and return date | The actual matched departure, not a guessed date |
| Availability | `Available`, `On request` or `Sold out` | Derived from the ledger and departure status; never a live supplier claim |
| Price | From-price with currency and an explicit "from" qualifier | Cost-sheet B2C base, or "Price on request"; never a confirmed party price |
| CTA | `View trip` for scheduled departures; `Request this trip` for `ON_REQUEST` | No `Book now` on `ON_REQUEST` |

### 4.5 Filters and sorting

**PROPOSED** package-context filters, applied only where the data exists:

| Filter | Data source | Notes |
|---|---|---|
| Destination | `Package.destinations` | Existing |
| Date/month | `PackageDeparture.departure_date` | New discovery behaviour |
| Party | Explicit adults/children; rooms pending decision | New discovery behaviour |
| Duration | `PackageVersion.duration_days` | Existing list bands |
| Package type | `Package.package_type` | Existing |
| Accommodation star rating | `PackageHotelComponent.hotel.star_rating` | New component filter |
| Room type | `PackageHotelComponent.room_type` | New component filter |
| Meal plan / board | `PackageHotelComponent.meal_plan.code` | New component filter; meal plan has no Bengali name |
| Facilities | `Hotel.facilities` M2M | New component filter; M2M filters must use `distinct()` |
| Stay nights | `PackageHotelComponent.nights` | New component filter |
| Price ceiling | Cost-sheet from-price | Display-level filter; must not pretend to be a date/party price |

Sorting is server-side and deterministic: recommendation (featured, sort order,
published date, name), price ascending/descending on the from-price, longest
duration and soonest eligible departure.

### 4.6 Detail-page changes

**PROPOSED**, and only after G2:

- Keep the existing day-by-day itinerary, accommodation, inclusion and term
  modules.
- Keep the departure selector but label each departure:
  `Available`, `On request — confirmation required`, `Sold out` or
  `Cancelled`.
- For a scheduled departure with live inventory, keep `Book now`.
- For `ON_REQUEST`, replace `Book now` with `Request this trip` and route to
  the existing package-level quote request with the package prefilled. The
  existing form accepts a package but not a departure, and it does not prefill
  travel date from the URL; a departure-specific enquiry is a separate
  unresolved decision.
- Show a "requested party" summary derived from the discovery inputs.
- Show the from-price and, when a departure is selected, the existing priced
  breakdown.

The detail page must not add a review module, a map, a supplier confirmation
promise or a live-availability badge.

### 4.7 Empty, unavailable and `ON_REQUEST` states

| State | Trigger | Proposed customer-facing treatment |
|---|---|---|
| No filter match | No published package matches text/destination/type/duration | Existing empty state plus a clear-filters action |
| No eligible departure | Packages exist but none has a departure in the date/month | "No departures match those dates"; suggest another month or a quote request |
| Party too large | No package has seat or room capacity for the party | "No packages can take that party size"; show the nearest supported profile, never a false availability |
| Rooms unavailable | At least one hotel night has too few sellable rooms | Exclude the package, or show `Sold out` for that departure on detail |
| On request | The only eligible departure is `ON_REQUEST` | `On request — confirmation required`; enquiry CTA only |
| Stop-sell | `RoomInventoryDay.stop_sell` is true on any required night | Treat the stay as not sellable; do not override stop-sell in discovery |
| Price missing | No approved `PackagePricing` or no eligible price book | "Price on request"; never render zero or a guessed amount |
| Component data missing | Version has no hotel components | Exclude from "accommodation discovery" results or show an explicit "accommodation to be confirmed" state, pending the owner decision in §10 |

### 4.8 Standalone hotel preservation

- `/hotels/`, hotel detail, hotel availability, hotel price and standalone
  hotel booking remain reachable and unchanged.
- The package-first result card does not link to a standalone hotel booking
  CTA as the primary action; it may link to the hotel page as accommodation
  information, clearly secondary.
- The unified search page may keep a hotel group; WP06.1 is not rewritten.
- No standalone-hotel test, route, permission or booking workflow is removed
  or disabled.

---

## 5. Matching and availability semantics

### 5.1 Terms

| Term | Meaning in this specification |
|---|---|
| Eligible package | A publicly visible package with at least one eligible departure for the requested date/month and party |
| Eligible departure | A future departure with a usable status, at least one sellable seat party and every hotel night sellable for the requested rooms |
| Party | Adults + children as entered; rooms as a separate constraint pending §10 |
| Room need | Rooms required for the party by the package's room type, or the requested rooms if that decision is approved |
| Availability state | A truthful label derived from the shared ledger: `AVAILABLE`, `ON_REQUEST`, `SOLD_OUT`, `NO_DEPARTURE`, `PRICE_ON_REQUEST` |
| Indicative availability | A discovery computation from the same ledger; only a successful reservation at checkout makes inventory authoritative |

### 5.2 Proposed departure eligibility

A departure is eligible when:

```text
departure_date >= today (reference timezone)
status in {SCHEDULED, ON_REQUEST}
status not in {CANCELLED, SOLD_OUT, COMPLETED}
seats_available >= party_pax
for every package hotel night:
    sellable_rooms(room_type, stay_date, owner_package_version=version)
        >= requested_rooms
```

This is the **PROPOSED** interpretation. It is stricter than the current
`is_bookable` because it includes rooms, stop-sell and the package's own
allotment. It does not add booking-cutoff, minimum-notice, sales-window or
maximum-party controls, which belong to A-06-11 and a separately approved
work package.

`ON_REQUEST` remains eligible for discovery but is not instant-bookable. The
booking path's current acceptance of `ON_REQUEST` is a separate defect and
must not be described as compliant.

### 5.3 Proposed capacity calculation

```text
party_pax  = adults + children
seat_parties = floor((seat_capacity - booked_seats - held_seats) / party_pax)
room_parties = min over each occupied hotel night of
               floor(sellable_rooms(room_type, night,
                                    owner_package_version=version) / rooms_needed)
sellable_parties = min(seat_parties, room_parties)
```

- If the version has no hotel components, the package is seat-only and
  `room_parties` is not binding; its accommodation-discovery state must be
  explicit rather than claiming hotel availability.
- The package's own `PACKAGE`-owned allotment must be included, unlike the
  current `package_capacity`/`capacity_for_mix` calls.
- `rooms_needed` is the party's room requirement. It is derived from the
  room type when no rooms input is accepted, and from the requested rooms only
  after the unresolved rooms decision is approved.

### 5.4 Proposed availability state derivation

| Condition | State |
|---|---|
| No future departure in scope | `NO_DEPARTURE` |
| Departure is `CANCELLED`, `COMPLETED` or `SOLD_OUT` | `SOLD_OUT` |
| Stop-sell on any required night, or no sellable room on any required night | `SOLD_OUT` |
| Seat capacity or room capacity cannot take the party | `SOLD_OUT` |
| Departure is `ON_REQUEST` and capacity is otherwise sufficient | `ON_REQUEST` |
| Departure is `SCHEDULED`, capacity is sufficient, but no approved price | `PRICE_ON_REQUEST` |
| Departure is `SCHEDULED`, capacity and price are sufficient | `AVAILABLE` |

These labels are **PROPOSED**. They must not be presented as live supplier
availability, and they must not promise that inventory will still exist at
checkout.

### 5.5 Price display rules

- A list card shows the cost-sheet B2C from-price with an explicit "from"
  qualifier.
- A departure-level override is shown only on detail or the price response,
  never on a list card as if it were the general from-price.
- A party-specific total is shown only after a server-authoritative price call
  for the selected departure and party.
- Price-book failure yields "Price on request", not a zero and not the
  cost-sheet price.
- Tax and service-fee treatment remains exactly the existing `price_party`
  behaviour; WP06.2a does not change pricing rules.
- B2B discovery must continue to use the caller's agency price book; a B2C
  from-price must not leak an agency-specific price.

### 5.6 `ON_REQUEST` treatment in discovery

- Label: `On request — confirmation required`.
- CTA: `Request this trip`, linking to the existing package-level quote
  request with the package prefilled; the existing form has no departure
  field and does not receive a prefilled travel date from the URL.
- Never show `Book now`, `Instant confirmation`, `Confirmed` or a live
  availability badge for `ON_REQUEST`.
- The enquiry is not a booking and does not reserve inventory.
- Admin confirmation is the only path that may later represent the request as
  confirmed; that workflow is outside WP06.2a.
- Existing instant booking for `SCHEDULED` departures remains available.

---

## 6. Admin responsibilities

WP06.2a adds no Admin model or screen. It reads the Admin-managed catalogue
and inventory as the authority.

| Admin responsibility | Existing control | Proposed discovery use |
|---|---|---|
| Publish a package version | `PackageVersion.publish()` with readiness checks | Public visibility |
| Archive a version | `PackageVersion.archive()` | Hidden from discovery |
| Set seat capacity | Version and departure `seat_capacity` | Seat capacity |
| Add departures | `PackageDepartureAdmin` | Date/month matching |
| Set departure status | `PackageDeparture.status` | `ON_REQUEST`/sold-out states |
| Set departure price override | `PackageDeparture.price_override` | Detail/price path only |
| Manage nightly rooms | `RoomInventoryDayAdmin` | Sellable room counts |
| Stop-sell a night | `RoomInventoryDay.stop_sell` | `SOLD_OUT` for the stay |
| Manage allotments | `RoomAllotmentNightAdmin`, `AllotmentSeries` | Package allotment capacity and expiry |
| Set component hotel/room/meal | `PackageHotelComponent` inlines | Component discovery |
| Set selling prices | `PackagePricingAdmin` | From-price and authoritative price |
| Approve cost sheet | `PackageCostSheetAdmin` | Publish readiness and price base |

The following approved controls are **not implemented** and must not be
simulated by WP06.2a:

- sales window;
- booking cutoff;
- minimum advance notice;
- maximum party size;
- stop-new-booking;
- structured supplier confirmation.

---

## 7. Security and permissions

| Requirement | Proposed control |
|---|---|
| Public discovery | Only published packages with a published current version are visible |
| Inactive hotels | Accommodation components referencing non-active hotels do not create a public hotel result |
| Draft data | No draft version, draft cost sheet, unpublished price or internal cost is exposed |
| Internal cost | `cost_per_night`, `final_cost`, markup, margin and B2B floor are never serialized or rendered |
| Partner data | Supplier/vendor records remain internal; no supplier identity or confirmation state is exposed |
| B2B isolation | Agency price resolution uses the caller's agency only; one agency's price book or allotment must not affect another's response |
| PII | Discovery uses public catalogue fields only; no traveller, passport, contact or booking PII is read |
| Server-side enforcement | Every filter is applied server-side; no client parameter can bypass visibility |
| Throttling | Public list/availability uses the existing search/quote scopes; no new unthrottled endpoint |
| Error handling | Unknown slugs and malformed dates return the existing envelope errors, not partial data or stack traces |

---

## 8. API and template integration

### 8.1 API proposal

WP06.2a would extend the existing package list contract, not add a parallel
search service:

| Endpoint | Proposed additive parameters |
|---|---|
| `GET /api/v1/packages/` | `departure_date`, `month`, `adults`, `children`, `rooms` (pending decision), plus existing `destination`, `theme`, duration and sort |
| `GET /api/v1/packages/{slug}/availability/` | Keep `month`; add party inputs and a documented `date` filter rather than using `date` only as a capacity toggle |
| `POST /api/v1/packages/{slug}/price/` | No schema change in WP06.2a; existing body remains authoritative |

Rules:

- New parameters are additive; existing WP06.1 and Phase 05 contract tests
  must continue to pass.
- Invalid party/date input returns the standard validation envelope with
  field-level details.
- Availability rows must include a truthful status and reason code, not just a
  boolean.
- `ON_REQUEST` rows must be distinguishable from `SCHEDULED` rows.
- No new endpoint is added for map, reviews, supplier inventory or booking
  eligibility.

### 8.2 Template proposal

- Extend `templates/packages/list.html` with the date/month and party fields,
  preserving the existing destination/type/duration/price/sort fields.
- Extend `templates/packages/detail.html` with departure-state labels and the
  `ON_REQUEST` enquiry CTA.
- Extend `templates/core/search.html` only to make package results
  package-first; WP06.1 grouping and hotel links remain.
- Reuse the existing `atlas-search`, `atlas-card`, `atlas-chip` and form
  classes; no new design system is introduced.
- Keep forms GET-based with URL state so a result page is shareable and
  back/forward navigation works.

---

## 9. Data and query summary

The detailed design is in [WP06_2A_DATA_AND_QUERY_DESIGN.md](WP06_2A_DATA_AND_QUERY_DESIGN.md).

Summary:

- No database migration is authorized.
- Existing indexed fields can filter departures by date and status.
- A bulk availability aggregation is required to avoid N+1 across packages,
  departures, components and nights.
- Existing `sellable_rooms` is a per-night function and must not be called in
  a loop for discovery.
- Requested rooms, booking controls and any per-departure sellable cache
  cannot be represented safely without a separately approved schema or
  booking change.

---

## 10. Unresolved matters carried into design

| Matter | Status | Effect |
|---|---|---|
| Requested rooms input cannot be persisted in `Booking` or honoured by `price_party` | **PENDING OWNER DECISION** | The rooms control cannot ship as a working constraint until a separately approved schema/booking change or an owner-approved restriction |
| `ON_REQUEST` is currently instant-bookable, contrary to BR-AVL-06 and PACKAGE_ENGINE §9.4 | **EXISTING BEHAVIOUR / PENDING OWNER DECISION** | Discovery can label it as an enquiry but cannot make the booking path truthful without a separate booking-eligibility change |
| Fixed party profile versus variable search party | **PENDING TECHNICAL INVESTIGATION** | `capacity_for_mix` accepts variable adults/children, but price and booking still use `party_rooms` and `party_adults/children`; the full end-to-end behaviour is unresolved |
| Exact-date versus month matching and reference timezone | **PROPOSED / PENDING OWNER DECISION** | Current `TIME_ZONE` is `UTC`; a "today" cutoff for Bangladesh may be six hours wrong |
| Date-specific price on cards | **PENDING TECHNICAL INVESTIGATION** | Resolving a price book per card is an N+1; cost-sheet from-price is not departure-specific |
| Component filters and missing component data | **PENDING OWNER DECISION** | A version may have no hotel components; "accommodation discovery" must define whether it is excluded or labelled |
| Whether a package's own allotment is included in capacity | **EXISTING BEHAVIOUR GAP** | Current detail capacity omits it; proposed calculation includes it |
| Map provider | **PENDING OWNER DECISION (A-06-2)** | No map UI is proposed |

These matters are not invented requirements. They are recorded so the G2 gate
can decide them before implementation.

---

## 11. Implementation plan after G2 approval

This plan is **NOT AUTHORIZED** and is included only to show the proposed
order if the owner later approves G2.

| Step | Proposed work | Gate |
|---|---|---|
| 1 | Add server-side date/month/party parsing and validation to the existing package discovery service | G2 |
| 2 | Add bulk availability and capacity helpers with query budgets | G2 |
| 3 | Add component filters and truthful availability states | G2 |
| 4 | Update list card, detail state labels and `ON_REQUEST` CTA | G2 |
| 5 | Add additive API parameters and envelope fields | G2 |
| 6 | Add bilingual strings and browser QA journeys | G2 |
| 7 | Add regression tests for WP06.1, hotel pages, hotel booking and immutability | G2 |
| 8 | Run full suite, query budgets and five-viewport browser QA | G2 |
| 9 | Produce a fresh source and QA evidence archive with SHA256 | G2 |

Any schema change, booking-eligibility change, price-rule change or review
integration would need its own separately approved work package and must not
be smuggled into these steps.

---

## 12. Stop conditions

Stop and return to the owner if implementation would require:

- a model or migration change, including requested rooms, booking cutoffs or a
  sellable-parties cache;
- a change to booking creation, payment, invoice, voucher, agency credit or
  the booking state machine;
- a change to `ON_REQUEST` behaviour beyond discovery labelling;
- a change to pricing rules, price precedence, tax or service fee;
- a supplier/GDS/channel-manager integration;
- a review model or review-dependent filter;
- a map provider decision;
- weakening or removing standalone hotel pages, booking workflows or accepted
  WP06.1 tests;
- inventing availability, price, confirmation or supplier data.

**END OF SPECIFICATION — NO IMPLEMENTATION AUTHORIZED.**
