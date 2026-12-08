# SW-13 and SW-08 — Internal Browser QA Acceptance Plan

**Document ID:** QA-SW13-SW08-001
**Status:** Planned — **QA has NOT been performed**
**Date:** 2026-12-08
**Environment required:** internal Cloud Browser (Chromium), dev server on port 3000
**Baseline:** `ae3119a`

---

## 1. Environment, evidence and honesty rules

- QA uses the internal Cloud Browser against the dev server, never screenshots of
  source and never a static build.
- Each journey is opened, interacted with, and its result recorded; a page that merely
  loads is not a pass.
- Evidence is saved under `qa_artifacts/sw13-sw08/` with the ID in the filename, for
  example `qa_artifacts/sw13-sw08/C2-unpriced-detail-1440.png`.
- JSON-LD is read from the rendered page (`document.querySelector('script[type="application/ld+json"]').textContent`),
  not from the template.
- Any journey not executed is reported as **not run**, with the reason.
- Test data may be created in the dev database only; no production record is touched.

## 2. Test data matrix (current database)

| Dep | Package | Date | Status | Seats | B2C coverage | B2B coverage | Purpose |
|---|---|---|---|---|---|---|---|
| 7 | Cox's Bazar Long Weekend | 2026-12-29 | SCHEDULED | 10 | yes (book ends 2026-12-31) | yes | Priced, instant-bookable |
| 10 | Bangkok–Ayutthaya Five Days | 2026-12-29 | SCHEDULED | 8/8 booked | yes | yes | Sold out |
| 8 | Cox's Bazar Long Weekend | 2027-01-12 | SCHEDULED | 10 | no | no | Unpriced, scheduled |
| 11 | Bangkok–Ayutthaya Five Days | 2027-01-12 | SCHEDULED | 8 | no | no | Unpriced, scheduled (primary) |
| 13 | Bangkok–Ayutthaya Five Days | 2027-01-21 | ON_REQUEST | 8 | no | no | Unpriced + on request |
| 9 | Cox's Bazar Long Weekend | 2027-02-02 | SCHEDULED | 10 | no | no | Unpriced (Bengali check) |
| 12 | Bangkok–Ayutthaya Five Days | 2027-02-02 | SCHEDULED | 8 | no | no | Unpriced |

Price expectations, current configuration (before SW-08 implementation):

| Departure / segment | Unit | Tax 5% | Fee | Total |
|---|---|---|---|---|
| Cox's Bazar 2026, B2C | 62,868.00 | 3,143.40 | 500.00 | 66,511.40 |
| Bangkok 2026, B2C | 106,596.00 | 5,329.80 | 500.00 | 112,425.80 |
| Cox's Bazar 2026, B2B | 126,960.00 | 6,348.00 | 500.00 | 133,808.00 |
| Bangkok 2026, B2B | 154,560.00 | 7,728.00 | 500.00 | 162,788.00 |

After SW-08 implementation the B2B rows must instead read 57,838.56 / 61,230.49 and
98,068.32 / 103,471.74. These are acceptance figures derived from the formula, not
constants to hard-code.

## 3. Customer journeys

| ID | URL / entry | Preconditions | Interactions | Expected UI | Expected price and API | JSON-LD | Evidence |
|---|---|---|---|---|---|---|---|
| C1 | `/en/packages/` | none | Load, filter by destination, sort by price | Cards render; "from" price stays for priced packages; a package with no list price shows "Price on request" | No API call required; page 200 | Breadcrumb list only | `C1-list-1440.png` |
| C2 | `/en/packages/bangkok-ayutthaya-five-days/?departure=11` | anonymous | Load, read the booking card, inspect the script tag | No price, no Book form; message "This departure cannot be priced online right now."; "Request this departure" present | No price shown; price API would answer `422 PRICE_BOOK_NOT_FOUND` | Product node with **no** `offers` | `C2-unpriced-detail-1440.png`, `C2-jsonld.txt` |
| C3 | `/en/packages/coxs-bazar-long-weekend/?departure=7` | signed in as `customer@atlas.local` | Load, read the card, submit 1 party | Price 62,868.00 BDT per party; Book form with parties, coupon, lead traveller | Booking POST creates a PENDING_PAYMENT booking at 66,511.40 | `Offer` 62,868.00, `InStock` | `C3-priced-detail-1440.png`, `C3-booking.png` |
| C4 | `/en/packages/bangkok-ayutthaya-five-days/?departure=13` | signed in | Load, click the enquiry CTA | ON_REQUEST message; no price; "Request this departure" | `409 DEPARTURE_ON_REQUEST` if the booking endpoint is forged | Product node, no `offers` (PRE-2A-01 regression) | `C4-onrequest-1440.png` |
| C5 | `/en/packages/coxs-bazar-long-weekend/?departure=7` → pay | signed in, e-mail verified | Book, then pay in the sandbox | Confirmation flash and Confirmed booking | Booking total 66,511.40; payment 200 | Unchanged | `C5-paid.png` |
| C6 | `/en/packages/bangkok-ayutthaya-five-days/?departure=10` | signed in | Load, try the form | "Sold out"; no purchasable control; no Book form | Booking POST refused with an inventory message | `SoldOut` without a price, or no `offers` | `C6-soldout-1440.png` |
| C7 | `/bn/packages/bangkok-ayutthaya-five-days/?departure=11` | anonymous | Load, inspect copy | Bengali coverage message and CTA; no English leakage | Same behaviour as C2 | No `offers` | `C7-unpriced-bn-1440.png` |
| C8 | `/en/packages/bangkok-ayutthaya-five-days/?departure=11` at 390 px | anonymous | Load, scroll the card | No horizontal overflow; CTA reachable | — | — | `C8-unpriced-390.png` |

## 4. Agency journeys

| ID | URL / entry | Preconditions | Interactions | Expected UI | Expected price and API | JSON-LD | Evidence |
|---|---|---|---|---|---|---|---|
| G1 | `/en/packages/bangkok-ayutthaya-five-days/?departure=11` | signed in as `agency@atlas.local` (active membership) | Load, inspect the card | No price, no Book form, enquiry CTA — coverage is missing for B2B too | Partner quote `422 PRICE_BOOK_NOT_FOUND` | No `offers` | `G1-agency-unpriced.png` |
| G2 | `/en/packages/bangkok-ayutthaya-five-days/?departure=10` | agency signed in | Load | B2B price 154,560.00 → after SW-08 98,068.32; total 162,788.00 → 103,471.74 | Same figures through the partner quote API | `Offer` at the B2B unit | `G2-agency-priced.png` |
| G3 | Agency booking on dep 7 | agency signed in, credit available | Book 1 party through the detail form | Booking created for the agency; credit consumed | Total 61,230.49 after SW-08 (133,808.00 → 61,230.49 for CXB) | — | `G3-agency-booking.png` |
| G4 | `/api/v1/partner/bookings/` (GET) and `/en/agency/` | agency signed in | Load the portal, open the booking, check the statement | Booking shows the B2B total; snapshot segment is B2B | `PriceSnapshot` stores B2B net, tax, fee | — | `G4-agency-snapshot.txt` |

Note: `G2`/`G3` compare pre- and post-SW-08 figures; only one set applies depending on
whether the configuration correction has been executed. Both must be recorded, not
blended.

## 5. Admin journeys

| ID | URL / entry | Preconditions | Interactions | Expected UI | Expected behaviour | Evidence |
|---|---|---|---|---|---|---|
| AD1 | `/admin/pricing/pricebook/` | super admin | Load, filter by segment, open a book | Two 2026 books listed with windows and priority | No error; inline rules visible on the change form | `AD1-book-list.png` |
| AD2 | `/admin/pricing/pricebook/add/` | super admin | Load the form, submit `valid_to` before `valid_from` | Validation error, no row created | `ck_pricebook_validity` or form validation blocks it | `AD2-invalid-window.png` |
| AD3 | `/admin/pricing/pricebook/add/` | super admin | Create a B2C book with an agency selected | Validation error | `ck_pricebook_b2c_has_no_agency` | `AD3-b2c-agency-rejected.png` |
| AD4 | `/admin/pricing/pricebook/add/` | super admin, owner values available | Create `B2C default 2027`, save **inactive** | Book saved, coverage unchanged | Coverage command still lists 2027 as uncovered | `AD4-created-inactive.png` |
| AD5 | same book | super admin | Activate, save | Saved, no deploy needed | Next request prices 2027; coverage command reports zero gaps | `AD5-activated.png` |
| AD6 | `/admin/packages/packagedeparture/` and `/en/packages/…?departure=11` | after AD5 | Inspect departures, then load the storefront | Departures unchanged; storefront now shows a price and Book CTA | Price equals the approved 2027 basis, not a copied 2026 book rule | `AD6-2027-priced.png` |

AD4–AD6 are **operational** journeys and require the owner's 2027 values. They must
not be executed during a code-QA pass with invented numbers.

## 6. Regression checks (every implementation pass)

| Check | Method |
|---|---|
| Priced 2026 departure still books and pays | C3, C5 |
| `ON_REQUEST` still refused and still quote-only | C4, plus a forged POST expecting `409` |
| Price API still `422` for an uncovered date | `curl -X POST /api/v1/packages/bangkok-ayutthaya-five-days/price/` with `departure_date=2027-01-12` |
| Availability API shape unchanged | `GET /api/v1/packages/…/availability/` returns the same keys |
| Catalogue "from" prices unchanged | C1, compare with the audit screenshots |
| No console errors on any journey | Browser console log per journey |
| No horizontal overflow at 390 px | C8 and the list page |
| Bengali strings translated | C7 and the package list |
| Existing booking totals unchanged | Read a booking created before the change; total and snapshot identical |

## 7. QA status and exit criteria

**Status: NOT PERFORMED.** No journey in this plan has been executed against the
implementation, because no implementation exists. The previous audit's results remain
valid only for the code at `fc767a6`.

A pass requires, for each journey: the expected UI observed, the expected API response
recorded, the expected amount matched exactly, the JSON-LD inspected, evidence saved,
and the regression checks run in the same pass. Any journey not executed is reported
as such — never as a pass.

## 8. Known limitations of this plan

- The dev database has no priced 2027 departure until the owner supplies values, so
  AD5–AD6 and the post-publication half of C2 cannot be executed before that.
- The agency booking UI is the public detail form plus the partner API; there is no
  separate agency storefront to exercise.
- Payment is the sandbox provider only.
- Only Chromium is available in the internal browser.
