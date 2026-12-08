# WP06.2a — Gap and Risk Report

**Project:** Atlas — International Travel Package Marketplace
**Work package:** WP06.2a — Package Accommodation Discovery
**Document:** WP06.2A-GR
**Status:** **PLANNING INVESTIGATION — NO IMPLEMENTATION AUTHORIZED**
**Date:** 2026-12-06

---

## 1. Scope of this report

This report records what the current repository can and cannot support for
package-first accommodation discovery, the risks of implementing it, and the
questions that must be resolved before G2 can be approved. It does not decide
any owner question, propose a migration as approved, or authorize code changes.

Status vocabulary:

- **DECIDED** — settled by an approved owner decision or a binding rule.
- **EXISTING BEHAVIOUR** — verified in the current repository.
- **PROPOSED** — a recommendation needing G2 approval.
- **PENDING OWNER DECISION** — an owner must decide.
- **PENDING TECHNICAL INVESTIGATION** — more evidence or design is needed
  before a decision.

---

## 2. Investigation coverage

The required repository investigation was completed against the current
implementation. The table states what was inspected and what was found.

| Investigation area | Inspected | Finding |
|---|---|---|
| Package models | `apps/packages/models.py` | Package, version, departure, hotel/transport/meal/guide/activity components, cost sheet and pricing exist; no booking-control fields |
| Destination models | `apps/destinations/models.py` | Country, region, city, destination and attraction; destination is a package M2M and a hotel FK |
| Hotel and accommodation models | `apps/hotels/models.py` | Hotel, facility, amenity, meal plan, room type and seasonal rate exist; meal plan has no Bengali name |
| Inventory models | `apps/inventory/models.py` | Per-night ledger, blocks, holds, reservations, allotments and series exist; no bulk availability read model |
| Inventory services | `apps/inventory/services.py` | Availability, holds, reservation, allotment generation and expiry exist; availability is per-night |
| Package services | `apps/packages/services.py` | Text/type/duration search, departure list, capacity, party pricing and itinerary validation exist; no date/party discovery |
| Pricing models and services | `apps/pricing/models.py`, `apps/pricing/services.py` | Price books, rules, FX and coupons exist; price resolution is per package |
| Booking models and services | `apps/bookings/models.py`, `apps/bookings/services.py` | Package instant booking, payment window, hold consumption, confirmation and cancellation exist; `ON_REQUEST` is not gated |
| Quote models and routes | `apps/quotes/models.py`, `apps/quotes/views.py` | Package-level quote request and proposals exist; no departure FK |
| Hotel routes and services | `apps/hotels/views.py`, `apps/hotels/services.py`, hotel APIs | Standalone hotel search, availability, price and booking remain intact |
| Package routes and APIs | `apps/packages/views.py`, `apps/packages/api_views.py`, `apps/packages/api_serializers.py` | List/detail/availability/price/book surfaces exist; documented filters are partly missing |
| Unified search | `apps/core/search.py`, `apps/core/views.py`, `templates/core/search.html` | WP06.1 grouped preview and autocomplete exist; no date/party input |
| Admin | `apps/packages/admin.py`, `apps/inventory/admin.py` | Publish/archive, cost/pricing, inventory, stop-sell and allotments exist; booking controls do not |
| Query budgets | `tests/test_query_budgets.py`, `tests/test_unified_search.py` | Budgets exist for current pages; no budget for date/party discovery |
| Browser QA | `scripts/browser_qa.py`, `scripts/live_qa.py`, QA evidence | Five viewports and real journeys exist; no package date/party journey |
| Bilingual | `locale/bn/LC_MESSAGES/django.po`, model `_bn` fields | Bilingual pattern exists; new labels and meal-plan name are incomplete |
| Documentation | `docs/API_CONTRACTS.md`, `docs/BUSINESS_RULES.md`, `docs/PACKAGE_ENGINE.md` | Contracts, BR-AVL-06 and §9.4 state `ON_REQUEST` is enquiry-only; implementation differs |

---

## 3. Gap register

### 3.1 Discovery and model gaps

| ID | Gap | Evidence | Impact | Status |
|---|---|---|---|---|
| GAP-2A-01 | Package list has no date/month input | `package_list` reads text, destination, type, duration, max price and sort only | Cannot meet A-06-9 | **PENDING G2** |
| GAP-2A-02 | Package list has no adults/children input | `search_packages` has no party parameter | Cannot match the requested party | **PENDING G2** |
| GAP-2A-03 | Package list does not require an eligible future departure | A published package with no departures is still listed | Misleading discovery | **PROPOSED FIX** |
| GAP-2A-04 | Discovery does not check rooms across all hotel nights | Only detail/booking capacity checks the selected departure | Could surface a package that cannot take the party | **PROPOSED FIX** |
| GAP-2A-05 | Component filters are absent | No star, room type, meal-plan or facility filter in the package list | Cannot discover accommodation by component | **PROPOSED** |
| GAP-2A-06 | Component-less version has no defined discovery state | `version_readiness` permits a version with a cost sheet but no hotel components | "Accommodation discovery" may show a package with no accommodation | **PENDING OWNER DECISION** |
| GAP-2A-07 | Departure month filter exists only in the API, not the page | `PackageAvailabilityAPIView` accepts `month`; package list does not | Web and API contracts diverge | **PROPOSED FIX** |
| GAP-2A-08 | Exact-date matching is undefined | No date semantics in code or UI | Ambiguous result set | **PENDING OWNER DECISION** |
| GAP-2A-09 | Reference timezone is `UTC` | `atlas/settings.py` sets `TIME_ZONE = "UTC"`; `timezone.localdate()` is used | Bangladesh "today" differs by six hours | **PENDING OWNER DECISION** |

### 3.2 Capacity and inventory gaps

| ID | Gap | Evidence | Impact | Status |
|---|---|---|---|---|
| GAP-2A-10 | Package capacity omits its own allotment | `package_capacity` and `capacity_for_mix` call `sellable_rooms` without `owner_package_version` | A package can appear sold out while its own allotment has rooms | **EXISTING BEHAVIOUR GAP** |
| GAP-2A-11 | Availability is per-night only | `sellable_rooms` performs its own queries per night | Any discovery loop is an N+1 | **EXISTING BEHAVIOUR** |
| GAP-2A-12 | No bulk availability read model | No service returns a rectangle of nights for many room types | Cannot meet a bounded budget | **PENDING TECHNICAL INVESTIGATION** |
| GAP-2A-13 | Room need can derive from the first hotel only | `capacity_for_mix` derives rooms from the first component when `rooms` is absent | Mixed room types may be under- or over-estimated | **PENDING TECHNICAL INVESTIGATION** |
| GAP-2A-14 | `package_capacity` uses the fixed profile, not the requested party | `party_rooms` and `party_adults/children` | Discovery and booking can disagree | **PENDING OWNER DECISION** |
| GAP-2A-15 | `ON_REQUEST` departures are instant-bookable | `create_package_booking` checks only `CANCELLED`/`SOLD_OUT` | Contradicts BR-AVL-06 and PACKAGE_ENGINE §9.4 | **EXISTING DEFECT** |
| GAP-2A-16 | Stop-sell is only enforced through `sellable_rooms` | `RoomInventoryDay.stop_sell`; any custom discovery query must reproduce it | A shortcut query could bypass stop-sell | **PROPOSED CONTROL** |

### 3.3 Pricing gaps

| ID | Gap | Evidence | Impact | Status |
|---|---|---|---|---|
| GAP-2A-17 | Card price is not departure- or party-specific | `Package.from_price` reads cost-sheet B2C price | "From" price can differ from the visible departure | **EXISTING BEHAVIOUR** |
| GAP-2A-18 | Price-book scope is ignored by the card | `Package.from_price` does not resolve a price book | B2B card may show a B2C price | **EXISTING BEHAVIOUR RISK** |
| GAP-2A-19 | Missing price book raises on the detail path | `resolve_price` raises `PriceBookNotFound`, caught by the detail view | Price can disappear; discovery must label it honestly | **EXISTING BEHAVIOUR** |
| GAP-2A-20 | Per-card price resolution is not bulk | `select_price_book` and rule loading run per package | N+1 if used on cards | **PENDING TECHNICAL INVESTIGATION** |
| GAP-2A-21 | Departure override is invisible on the list | `price_override` is applied only in `price_party` | Card and detail can disagree | **EXISTING BEHAVIOUR** |
| GAP-2A-22 | `price_party` ignores requested rooms | It uses `version.party_rooms` implicitly through booking totals | Requested rooms cannot be priced | **PENDING OWNER DECISION** |

### 3.4 API and contract gaps

| ID | Gap | Evidence | Impact | Status |
|---|---|---|---|---|
| GAP-2A-23 | Documented package filters are unimplemented | `API_CONTRACTS.md` lists `departure_from`, `departure_to`, `pax`, `price_min`, `price_max` and package `star_rating`; `search_packages` does not implement them | Contract promises filters that do not work | **EXISTING CONTRACT DEFECT** |
| GAP-2A-24 | Documented price body differs from the serializer | Contract names `children_ages[]`, `infants`, `addon_ids[]`; serializer accepts `children`, `parties`, `coupon_code` | Client integration mismatch | **EXISTING CONTRACT DEFECT** |
| GAP-2A-25 | Availability `date` parameter is not a filter | `PackageAvailabilityAPIView` uses `date` only to trigger capacity | API semantics are surprising | **EXISTING BEHAVIOUR** |
| GAP-2A-26 | Availability rows have no truthful status/reason | Rows expose status, seats and optional capacity only | Client cannot distinguish sold out reasons | **PROPOSED ADDITIVE FIELD** |
| GAP-2A-27 | `quote_request_url` is a fixed API path | Serializer returns `/api/v1/quote-requests/` | No departure-specific enquiry URL | **PENDING TECHNICAL INVESTIGATION** |
| GAP-2A-28 | No agreed error code for "no eligible departure" | Existing errors cover malformed input and not-found | Empty date result has no documented contract | **PROPOSED** |

### 3.5 Booking and enquiry gaps

| ID | Gap | Evidence | Impact | Status |
|---|---|---|---|---|
| GAP-2A-29 | `ON_REQUEST` uses the instant booking path | `book_package`, package booking API and `create_package_booking` | A customer can be treated as instantly booked when the rule says enquiry only | **EXISTING DEFECT / PENDING OWNER DECISION** |
| GAP-2A-30 | Quote request has no departure reference | `QuoteRequest.package` and `travel_date` only; form has no departure | Enquiry cannot identify the requested departure | **PENDING OWNER DECISION** |
| GAP-2A-31 | No structured enquiry/confirmation state | Booking statuses have no `ENQUIRY` or `PENDING_CONFIRMATION` | A future Admin confirmation flow has no model state | **PENDING OWNER DECISION** |
| GAP-2A-32 | Sales window, cutoff, notice, maximum party and stop-new-booking do not exist | No fields in package, departure or admin | A-06-11 cannot be enforced | **PENDING OWNER DECISION** |
| GAP-2A-33 | Existing confirmed bookings have no protection policy for new controls | No cutoff/stop-new fields | A naive control could affect confirmed bookings | **PENDING OWNER DECISION** |

### 3.6 Review, map and other deferred gaps

| ID | Gap | Status | Impact on WP06.2a |
|---|---|---|---|
| GAP-2A-34 | Review model and moderation policy unresolved | **PENDING OWNER DECISION (A-06-3)** | No review filter or aggregate in this work package |
| GAP-2A-35 | Review target scope (package vs component vs standalone hotel) unresolved | **PENDING OWNER DECISION (A-06-3)** | Cannot design review-dependent discovery |
| GAP-2A-36 | Photo storage, retention, partner response and moderation unresolved | **PENDING OWNER DECISION (A-06-3)** | No review/photo surface |
| GAP-2A-37 | Map provider not approved | **PENDING OWNER DECISION (A-06-2)** | No map view; list-only mode only |
| GAP-2A-38 | CMS/FAQ scope unresolved | **PENDING OWNER DECISION (A-06-4)** | No CMS/FAQ work here |
| GAP-2A-39 | Retention/analytics scope unresolved | **PENDING OWNER DECISION (A-06-5)** | No retention or analytics work here |

---

## 4. Risk register

Likelihood and impact are qualitative: L = low, M = medium, H = high.

| ID | Risk | Likelihood | Impact | Proposed mitigation | Owner |
|---|---|---|---|---|---|
| RISK-2A-01 | Discovery claims availability that the ledger does not have | H | H | Reuse `sellable_rooms` semantics; label availability as indicative; no supplier claim | Engineering |
| RISK-2A-02 | `ON_REQUEST` is presented or booked as instant | H | H | Discovery enquiry CTA only; separate approved booking-eligibility WP before claiming compliance | Owner |
| RISK-2A-03 | Requested rooms is accepted but ignored at booking | H | H | Do not ship the rooms control until persistence is approved; or approve a separate rooms work package | Owner |
| RISK-2A-04 | Per-night availability loop times out | H | H | Bulk aggregate helper, constant query count and explicit budgets | Engineering |
| RISK-2A-05 | Filtering after pagination returns wrong counts | M | H | Filter before pagination or bound the candidate set with an owner-approved semantic | Engineering |
| RISK-2A-06 | Package's own allotment omitted from capacity | H | M | Include `owner_package_version` in capacity and bulk aggregation; add regression test | Engineering |
| RISK-2A-07 | Another agency's or package's allotment is included | M | H | General held-out excludes all; add only caller's own remaining | Engineering |
| RISK-2A-08 | Timezone makes a same-day departure disappear | M | M | Decide reference timezone; test both sides of midnight | Owner/Engineering |
| RISK-2A-09 | B2B price or floor leaks into a B2C card | M | H | Resolve segment from the authenticated agency only; test isolation | Engineering |
| RISK-2A-10 | Missing price book causes 500 or zero price | M | H | Catch and render "Price on request"; test missing pricing | Engineering |
| RISK-2A-11 | Card "from" price is mistaken for a confirmed date price | H | M | Explicit "from" label; detail shows authoritative departure price | Product |
| RISK-2A-12 | Component filters return duplicate packages | M | M | `distinct()` on M2M filters; test shared facility | Engineering |
| RISK-2A-13 | Standalone hotel pages or booking regress | M | H | Keep routes and tests; add explicit regression journey | Engineering |
| RISK-2A-14 | WP06.1 acceptance evidence is lost or rewritten | L | H | Preserve tests and evidence; additive changes only | Engineering |
| RISK-2A-15 | A schema change is smuggled into discovery | M | H | Stop condition; separate approved migration WP | Owner |
| RISK-2A-16 | Review or map work is smuggled into discovery | M | H | Scope guard; A-06-2/A-06-3 remain pending | Owner |
| RISK-2A-17 | Query budget is met by an unapproved cache | M | M | No view-level caching without a separately approved decision | Owner |
| RISK-2A-18 | Bengali labels or fallback are incomplete | M | M | Update catalogue; test language switch with URL state | Engineering |
| RISK-2A-19 | Mobile date/party controls overflow or are unusable | M | M | Five-viewport browser QA; no overflow and operable controls | Engineering |
| RISK-2A-20 | A package with no hotel components is misrepresented | M | M | Owner decision on seat-only state; test fixture | Owner |

---

## 5. Explicit unresolved questions

The following questions are **not answered** by this report. They must be
resolved in writing before G2.

### 5.1 Owner decisions

| ID | Question | Options | Status |
|---|---|---|---|
| Q-2A-01 | Is the rooms input a real end-to-end constraint or should it be omitted until a later work package? | (a) omit now; (b) filter-only with an explicit warning; (c) add requested rooms to price/booking/reservation in a separate WP | **PENDING OWNER DECISION** |
| Q-2A-02 | Should `ON_REQUEST` instant booking be fixed inside WP06.2a, or in a separate booking-eligibility WP? | (a) separate WP; (b) amend WP06.2a to include a booking guard; (c) leave the defect and limit discovery to a CTA label | **PENDING OWNER DECISION** |
| Q-2A-03 | What reference timezone defines "today" and a past date? | (a) `Asia/Dhaka`; (b) site-configured operating timezone; (c) customer timezone | **PENDING OWNER DECISION** |
| Q-2A-04 | Does an exact date mean the departure starts on that date, or a travel window? | (a) exact start date; (b) departure within a week; (c) departure on or after the date | **PENDING OWNER DECISION** |
| Q-2A-05 | What should a published package with no hotel components show in accommodation discovery? | (a) exclude; (b) label seat-only; (c) include with "accommodation to be confirmed" | **PENDING OWNER DECISION** |
| Q-2A-06 | Is a package's own allotment included in customer-facing capacity? | (a) yes, include; (b) no, general pool only | **PENDING OWNER DECISION** |
| Q-2A-07 | Is a date-specific or party-specific card price required in WP06.2a? | (a) from-price only; (b) bulk date price; (c) detail only | **PENDING OWNER DECISION** |
| Q-2A-08 | Is the candidate set bounded for availability filtering, or must the exact count be computed? | (a) exact count; (b) bounded first page; (c) no availability filter in this WP | **PENDING OWNER DECISION** |
| Q-2A-09 | Does WP06.2a need a structured departure reference on a quote request? | (a) yes, separate quotes WP; (b) no, package-level enquiry only | **PENDING OWNER DECISION** |
| Q-2A-10 | May WP06.2a add a query budget for the package list above 12? | (a) up to 18 without price rules; (b) up to 22 with price rules; (c) another approved number | **PENDING OWNER DECISION** |

### 5.2 Technical investigations

| ID | Question | Needed evidence | Status |
|---|---|---|---|
| Q-2A-11 | Can a bulk availability helper return correct results for many packages in a fixed query count? | Prototype query count and correctness against `sellable_rooms` for a fixture | **PENDING TECHNICAL INVESTIGATION** |
| Q-2A-12 | Do existing indexes cover the candidate rectangle at realistic size? | `EXPLAIN` on inventory, reservation and allotment queries with a realistic number of room types/dates | **PENDING TECHNICAL INVESTIGATION** |
| Q-2A-13 | How should mixed room types derive a party's room requirement? | Compare `rooms_for` per component and the fixed profile against real occupancy rules | **PENDING TECHNICAL INVESTIGATION** |
| Q-2A-14 | Can package allotments be included without double counting or cross-owner leakage? | Bulk arithmetic test against `sellable_rooms` with package and agency allotments | **PENDING TECHNICAL INVESTIGATION** |
| Q-2A-15 | Does the API contract need new error codes for no departure, no party capacity and no price? | Contract review and OpenAPI diff | **PENDING TECHNICAL INVESTIGATION** |
| Q-2A-16 | Can Bengali meal-plan labels be added without a model change? | Check whether a translation map or `MealPlan` display helper is acceptable | **PENDING TECHNICAL INVESTIGATION** |
| Q-2A-17 | What is the exact browser QA journey and screenshot budget for package date/party discovery? | Extend the QA harness and measure at five viewports | **PENDING TECHNICAL INVESTIGATION** |
| Q-2A-18 | Does `capacity_for_mix` and `package_capacity` divergence cause a booking/discovery mismatch? | Compare both on the same fixtures and record the difference | **PENDING TECHNICAL INVESTIGATION** |

---

## 6. Contradictions and defects to disclose

### 6.1 `ON_REQUEST` contradiction

**Verified:** `BUSINESS_RULES.md` BR-AVL-06 and `PACKAGE_ENGINE.md` §9.4 say
`ON_REQUEST` accepts quote requests only, never instant bookings. The current
`create_package_booking`, `book_package` and package booking API accept
`ON_REQUEST` as an instant booking.

**Impact:** Discovery can label `ON_REQUEST` as an enquiry, but the direct
booking path remains inconsistent. WP06.2a cannot claim end-to-end compliance
unless a separate approved change fixes the booking gate or the acceptance
criteria explicitly limit the claim to discovery presentation.

**Status:** **EXISTING DEFECT — PENDING OWNER DECISION.**

### 6.2 Documented API filters

**Verified:** `API_CONTRACTS.md` documents package filters `departure_from`,
`departure_to`, `pax`, `price_min`, `price_max` and package `star_rating`
that `search_packages` and `PackageListAPIView` do not implement. The price
body in the contract also differs from the implemented serializer.

**Impact:** A client following the documented contract receives unfiltered
results. WP06.2a must not add to a contract that is already inaccurate; the
contract needs a separate correction or an explicit scope statement.

**Status:** **EXISTING CONTRACT DEFECT — PENDING DOCUMENTATION DECISION.**

### 6.3 Package allotment omission

**Verified:** `package_capacity` and `capacity_for_mix` call `sellable_rooms`
without `owner_package_version`. The booking path passes the version when it
reserves.

**Impact:** A package that relies on its own allotment can be shown as sold
out or refused at the capacity check before the reservation path sees its
allotment.

**Status:** **EXISTING BEHAVIOUR GAP — PROPOSED FIX IN WP06.2a.**

### 6.4 TIME_ZONE is UTC

**Verified:** `atlas/settings.py` sets `TIME_ZONE = "UTC"`, and
`timezone.localdate()` is used for departures and holds.

**Impact:** A Bangladesh customer can see a same-day departure disappear or
appear a day early around midnight. Any date/cutoff work must decide the
reference timezone explicitly.

**Status:** **EXISTING BEHAVIOUR — PENDING OWNER DECISION.**

---

## 7. Recommendations

These are recommendations, not decisions.

1. **Do not implement yet.** Resolve Q-2A-01, Q-2A-02, Q-2A-03, Q-2A-04,
   Q-2A-05, Q-2A-06 and Q-2A-08 before G2.
2. **Prefer the bulk read helper** over a per-night loop; measure it against
   `sellable_rooms` before accepting any budget.
3. **Include the package's own allotment** in discovery capacity and add a
   regression test that proves the omission is fixed.
4. **Ship no rooms control** until its end-to-end behaviour is approved; an
   accepted-but-ignored rooms filter is worse than no filter.
5. **Label `ON_REQUEST` honestly** in discovery even while the separate
   booking defect remains; do not describe the booking path as fixed.
6. **Keep the card price a from-price**, with an explicit qualifier, until a
   bulk date-specific price is approved.
7. **Correct or scope the API contract** before adding parameters; do not
   document imaginary filters.
8. **Keep WP06.1 and standalone hotels frozen** and prove it with the existing
   tests and journeys.
9. **Do not add a map, review, activity marketplace or supplier integration**
   under this work package; those decisions are still pending.
10. **Measure, do not estimate,** the query counts, index use and browser QA.

---

## 8. Readiness conclusion

WP06.2a has approved **scope**, a verified current-state inventory, a
proposed journey, proposed acceptance criteria and a proposed query design.
It does **not** have an approved requested-rooms decision, an approved
`ON_REQUEST` booking boundary, an approved reference timezone, an approved
candidate-set semantic or approved query budgets.

**Implementation readiness: NOT READY — OWNER AND TECHNICAL RESOLUTIONS
REQUIRED.**

No implementation is authorized by this report.

**END OF GAP AND RISK REPORT.**
