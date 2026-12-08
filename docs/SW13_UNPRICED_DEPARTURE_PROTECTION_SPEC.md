# SW-13 — Unpriced Departure Protection Specification

**Document ID:** SPEC-SW13-001
**Status:** Proposed — not implemented
**Date:** 2026-12-08
**Approval basis:** A-06-16 (2026-12-08)
**Baseline:** `ae3119a`

---

## 1. Scope and rule sources

Approved rules this specification implements:

- A departure with no valid published `PriceBook` must not display a fallback
  cost-sheet price, a misleading Book CTA, or a misleading JSON-LD `Offer`.
- A missing price must not be presented as purchasable.
- Price coverage, instant-booking eligibility and quote eligibility are three
  different things.
- Admin remains the only authority for published prices; nothing is invented or
  copied forward.
- Existing bookings, quotes, invoices and payments are never modified.

Business rules: BR-PRC-36, BR-PRC-37, BR-PRC-39 (all marked PENDING in
`BUSINESS_RULES.md` §5.2).

## 2. Current flow, traced

| Surface | Code | Current behaviour |
|---|---|---|
| Departure list | `apps/packages/views.py:129-131` | Only `SCHEDULED` and `ON_REQUEST` with `departure_date >= today` are offered |
| Price resolution | `apps/packages/services.py:219-303` | Segment base → override → `resolve_price` → tax → fee; raises `PriceBookNotFound` |
| Book selection | `apps/pricing/services.py:111-150` | Active book, segment + currency, validity on travel date, deterministic order |
| Detail view | `apps/packages/views.py:139-151` | Catches **every** exception, sets `price = None` |
| Offer price | `apps/packages/views.py:160` | `price.unit_price or package.from_price` — silently uses the list price |
| JSON-LD | `apps/packages/views.py:170-186`, `apps/core/seo.py:114-140` | Emits `Offer` with `InStock` when `is_bookable` and capacity allow |
| Detail template | `templates/packages/detail.html:52,60-77` | Shows the resolved unit price with a `default` filter falling back to `package.from_price`; Book form for every non-`ON_REQUEST` departure |
| Instant booking | `apps/packages/views.py:207-260` → `apps/bookings/services.py:278-340` | Rejects `CANCELLED`/`SOLD_OUT`/`COMPLETED`, `ON_REQUEST` (409), capacity; `PriceBookNotFound` now caught by the view and diverted to the quote form |
| Price API | `apps/packages/api_views.py:149-262` | `422 PRICE_BOOK_NOT_FOUND` |
| Availability API | `apps/packages/api_views.py:87-146` | Status and seats only; no price or coverage signal |
| Agency paths | `apps/agencies/api_views.py:205-230` (quote), `:183-205` (booking) | B2B resolution with the agency; `422` when no B2B book |
| Agency preview on detail | `apps/packages/views.py:142-148` | B2B segment **without** `agency=`, so agency-specific books are ignored |

## 3. State model

Six states, deliberately orthogonal:

| State | Determined by | Data today |
|---|---|---|
| S1 Missing coverage | No active book covers the travel date for the segment and currency | Departures 8, 9, 11, 12, 13 |
| S2 Valid coverage | An active book covers the date | Departures 7, 10 |
| S3 `ON_REQUEST` | `departure.status == ON_REQUEST` | Departure 13 |
| S4 `SCHEDULED` | `status == SCHEDULED` | Departures 7–12 |
| S5 Sold out | `seats_available == 0` (status may still be `SCHEDULED`) or `status == SOLD_OUT` | Departure 10 (8/8 booked) |
| S6 Unavailable / closed | `status` in `CANCELLED`, `COMPLETED`, or date in the past | none in the demo |

A departure can be S1+S3, S1+S4, S2+S4, S2+S5. Coverage says nothing about booking
eligibility, and booking eligibility says nothing about coverage.

## 4. Expected behaviour matrix

| Surface | S1 missing coverage | S2 valid coverage | S3 `ON_REQUEST` | S5 sold out | S6 unavailable |
|---|---|---|---|---|---|
| Detail price block | **No price.** Message: "This departure cannot be priced online right now." | Price from the resolution, with currency | No price; the enquiry message | No price; "Sold out" | Not listed at all (S6 excluded from the selector) |
| Book CTA | **None.** Only "Request this departure" (quote form, package preselected) | "Book now" when seats allow | "Request this departure" (existing behaviour) | Disabled "Sold out" label, no form | Not rendered |
| JSON-LD `Offer` | **No `Offer` node.** Product without offers | `Offer` with price, `InStock`/`SoldOut` from capacity | No `Offer` (existing PRE-2A-01 behaviour) | `SoldOut` without a price, or omit the node | Not reachable |
| Instant booking POST | Not reachable from UI; if forged, `302` + message to the quote form (already fixed) | Proceeds | `409 DEPARTURE_ON_REQUEST` | `InsufficientInventory` message | Rejected with "not open for booking" |
| Price API | `422 PRICE_BOOK_NOT_FOUND` | `200` breakdown | `200` price (quote may be priced) but booking is refused | `200` price, availability block shows zero | `404`/`422` per existing rules |
| Booking eligibility | Not instantly bookable | Instantly bookable if seats available | Quote-only | Not bookable | Not bookable |
| Quote eligibility | Yes — the only path | Yes | Yes | Yes (alternative dates) | Staff decision |

**Package list and search cards keep their "from" price.** A card represents the
catalogue entry, not a dated departure, and `package.from_price` is the approved
version-level list price. The prohibition applies to a dated offer. This is stated
explicitly so the fix does not remove legitimate catalogue pricing.

## 5. Proposed changes

| # | File | Function / template | Change |
|---|---|---|---|
| C1 | `apps/packages/views.py` | `package_detail` | Replace `except Exception` with `except PriceBookNotFound`; keep `price = None` only for that case; let genuine faults raise so they are logged and alerted |
| C2 | `apps/packages/views.py` | `package_detail` | Compute `priced = price is not None`; pass `priced`, `coverage_missing`, `sold_out` to the template; never derive `offer_price` from `package.from_price` for a dated departure |
| C3 | `apps/packages/views.py` | `package_detail` | Build the JSON-LD `Offer` only when `priced` and the departure is not `ON_REQUEST`; otherwise emit the product node without `offers` |
| C4 | `templates/packages/detail.html` | price block, CTA block | Render the price and Book form only when `priced`; render the enquiry message and "Request this departure" when coverage is missing; render a sold-out label when `capacity.sellable_parties == 0` |
| C5 | `apps/packages/services.py` | `price_party` | No change proposed. It already fails loudly; the fix belongs in presentation |
| C6 | `apps/packages/api_views.py` | `PackagePriceAPIView`, `PackageAvailabilityAPIView` | No change unless the owner approves D-3 (a coverage flag). The price endpoint already returns `422` |
| C7 | `templates/packages/list.html` | card price | No change — catalogue "from" price stays (see §4) |
| C8 | `locale/bn/LC_MESSAGES/django.po`, `scripts/bn_travel.py` | new strings | Bengali copy for the new messages (2–3 strings) |

The agency preview bug in constraint 4 of the readiness document is **not** fixed
here; it is listed as a separate follow-up so this change stays a presentation fix.

## 6. What must not change

- `book_package`'s 302 to the quote form and its message.
- The `409 DEPARTURE_ON_REQUEST` guard in `create_package_booking`.
- The `422 PRICE_BOOK_NOT_FOUND` contract of the price API.
- The `ON_REQUEST` enquiry presentation (PRE-2A-01 behaviour).
- Catalogue "from" prices on list, search and sitemap.
- Any stored `PriceSnapshot`, booking, invoice, payment or quote.
- The price engine, its precedence and its tax/fee order.

## 7. Tests

New file `tests/test_unpriced_departure.py`:

| Test | Asserts |
|---|---|
| `test_detail_hides_price_when_no_book_covers_date` | 200, no `atlas-price` value for the departure, no "Book now", coverage message present |
| `test_detail_shows_price_when_book_covers_date` | 200, price equals `price_party` unit and total, Book form present |
| `test_detail_jsonld_omits_offer_when_unpriced` | Rendered JSON-LD product has no `offers` key |
| `test_detail_jsonld_offer_matches_price_when_priced` | `offers.price` equals the resolved unit price; availability `InStock` |
| `test_on_request_jsonld_still_has_no_offer` | Regression for PRE-2A-01 |
| `test_sold_out_departure_shows_no_book_form` | Seats exhausted → "Sold out", no form, no `Offer` price |
| `test_price_api_still_returns_422_for_uncovered_date` | API contract unchanged |
| `test_book_post_still_diverts_to_quote_for_uncovered_date` | SW-12 regression |
| `test_price_override_without_book_does_not_create_coverage` | Override does not bypass coverage |

Existing suites that must stay green: `tests/test_pricing.py`,
`tests/test_pricing_precedence.py`, `tests/test_seo.py`, `tests/test_packages*`,
`tests/test_site_wide_qa_fixes.py`.

## 8. Acceptance criteria

1. On a 2027 departure, the page shows no price, no Book CTA, no `Offer`, and a
   working "Request this departure" link that preselects the package.
2. On a 2026 departure, the price and Book flow are unchanged.
3. On departure 10 (sold out), the page shows no purchasable control.
4. JSON-LD is valid JSON with a Product node and, when unpriced, no offers.
5. Bengali shows translated messages; no English leakage.
6. At 390 px the card layout does not overflow.
7. No 500s, no new console errors.

## 9. Risks and edge cases

| Case | Handling |
|---|---|
| A genuine bug inside `price_party` (not `PriceBookNotFound`) | Now surfaces instead of being hidden; monitor logs after release |
| Departure has `price_override` but no book | Still unpriced — the override does not create coverage (explicit test) |
| Capacity exactly zero but status `SCHEDULED` | Sold-out presentation, no form |
| `ON_REQUEST` with a valid book | Enquiry presentation wins; no instant price offer |
| No future departures at all | Existing "No scheduled departures yet" message stays |
| Agency user viewing a package with only an agency-specific B2B book | Out of scope; noted as a follow-up (readiness constraint 4) |

## 10. Out of scope

API coverage flag (D-3), agency-preview `agency=` fix, `SOLD_OUT` status display
policy (D-4), seeder guardrail (separate document), 2027 book creation, and any change
to availability semantics.
