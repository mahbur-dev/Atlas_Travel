# SW-13 — Missing 2027 B2C Price Book: Owner Decision Brief

**Document ID:** QA-SW13-001
**Status:** OWNER APPROVED 2026-12-08 — Option A, Option B and unpriced-departure UI protection. Implementation NOT authorised.
**Date:** 2026-12-08 (decisions recorded; approval date 2026-12-08)
**Baseline:** commit `fc767a6` (site-wide audit fixes) on `d12c0f8`
**Related:** [site-wide QA register](ATLAS_SITE_WIDE_BROWSER_QA_REGISTER.md) · [package engine](PACKAGE_ENGINE.md) §6 · [business rules](BUSINESS_RULES.md) §5

---

## 1. Decision requested

Atlas pricing is Admin-controlled. Nothing in this document proposes that a price be
invented, copied forward, or published automatically. The owner recorded decisions on
2026-12-08; the original analysis is preserved unchanged below.

| ID | Decision | Status | Consequence if deferred |
|---|---|---|---|
| D1 | How the 2027 B2C and B2B price books are created before 1 January 2027 | **APPROVED — Option A** (Admin-published books), 2026-12-08 | Every departure after 2026-12-31 stays unbookable online; the demo and any live sale in that window fail |
| D2 | Whether the demo seeder must refuse to create a departure that no active book covers | **APPROVED — Option B** (seeder guardrail), 2026-12-08 | The same gap reappears every December, silently |
| D3 | Whether staff get a coverage view or warning for departures outside every book | **DEFERRED** — not part of this approval | Staff discover the gap only when a customer cannot book |
| D4 | Unpriced-departure UI protection (fallback price, Book CTA, JSON-LD `Offer`) | **APPROVED**, 2026-12-08 | A customer sees a purchasable offer the server will refuse |

No code, data, price, migration or configuration was changed to produce this brief,
and none was changed when recording the approvals.

### 1.1 Approval record — 2026-12-08

**Original audit finding (SW-13, audit at `fc767a6`).** Five of seven departures had
no covering B2C or B2B price book: 8, 9, 11 and 12 (seeded 2027 dates) and 13 (the
manual `ON_REQUEST` row). The only purchasable scheduled departure was dep 7, a single
Cox's Bazar date with 10 seats, because dep 10 was sold out at 8/8.

**Owner decision (2026-12-08).** Approved verbatim:

1. **Option A approved** — Admin-controlled publication of the required 2027 B2C and
   B2B PriceBooks.
2. **Option B approved** — add a future seeder guardrail so missing future-year
   price-book coverage is detected and cannot silently recur.
3. **Unpriced-departure UI protection approved** — a departure without a valid
   published PriceBook must not display a fallback cost-sheet price, a misleading
   Book CTA, or a misleading JSON-LD Offer.
4. Admin remains authoritative for published prices.
5. 2026 prices are never automatically copied into 2027.
6. No price is invented or automatically published.
7. Existing bookings, quotes, invoices and payment records must remain unchanged.

**Approved policy — four states that must be distinguished.**

| State | Meaning | Customer presentation |
|---|---|---|
| Missing price coverage | No active book for the segment, currency and travel date | Not purchasable at any price; Request a Quote only |
| Admin-published valid coverage | An active book covers the date | Price may be shown from the resolution |
| Instant-booking eligibility | Published price **and** the departure is instantly bookable (`SCHEDULED`, seats available, not `ON_REQUEST`) | Price + Book CTA |
| Request-a-Quote eligibility | The departure may be sold through staff pricing | Enquiry CTA, no invented price |

A departure with no valid published price must not be presented as purchasable at an
invented or fallback price.

**Future implementation status: NOT STARTED.** No 2027 book was created, no seeder
was changed, no view or template was touched, and no price was published. The
approval authorises the policy only; implementation needs a separate execution
instruction.

## 2. What the pricing engine actually does

A package price is resolved in one path (`apps/packages/services.py::price_party` →
`apps/pricing/services.py::resolve_price` → `select_price_book`):

1. **Segment base** — B2C uses `PackagePricing.b2c_selling_price`; B2B uses
   `b2b_selling_price`, from the version's approved cost sheet.
2. **Departure override** — a `price_override` on the departure replaces the base
   only; the price book still applies.
3. **Price book** — exactly one active book for the segment and currency whose
   window covers the date, then exactly one rule (PROMO > SEASONAL > BASE).
4. **Tax** — `version.tax_pct` (5.00 on both published packages).
5. **Service fee** — 500.00 BDT, from `settings.ATLAS["SERVICE_FEE"]`.

If no active book covers the date, `select_price_book` raises `PriceBookNotFound`.
There is **no silent fallback** in the engine (`PACKAGE_ENGINE.md` §12,
`BUSINESS_RULES.md` BR-PRC-05): the engine never guesses, zeroes or borrows a price.

Date matching is explicit (`apps/pricing/models.py::is_valid_on`): with
`date_scope = TRAVEL_DATE` the **travel date** must fall inside
`valid_from … valid_to`; with `BOOKING_DATE` the booking date must. Both seeded
books use `TRAVEL_DATE`, which is the correct choice for seasonal package pricing.

## 3. Current price-book coverage

| Book | Segment | Currency | Valid from | Valid to | Scope | Priority | Agency | Active | Rules |
|---|---|---|---|---|---|---|---|---|---|
| `B2C default 2026` (id 3) | B2C | BDT | 2026-01-01 | 2026-12-31 | TRAVEL_DATE | 10 | none | yes | none (base price as-is) |
| `B2B agency 2026` (id 4) | B2B | BDT | 2026-01-01 | 2026-12-31 | TRAVEL_DATE | 10 | none (global) | yes | one `BASE` rule, −8.00% |

So the authoritative coverage today is **1 January 2026 → 31 December 2026**, for
both segments, in BDT. There is no 2027 book, no 2025 book, and no second currency.

## 4. Departures with no covering price book

Verified by calling `price_party` for every departure, both segments, on the live
database at `fc767a6`:

| Dep | Package | Travel date | Status | Seats | B2C book | B2B book | Resolution |
|---|---|---|---|---|---|---|---|
| 7 | Cox's Bazar Long Weekend | 2026-12-29 | SCHEDULED | 10 | covers | covers | B2C 62,868.00 → total 66,511.40; B2B 126,960.00 → total 133,808.00 |
| 10 | Bangkok–Ayutthaya Five Days | 2026-12-29 | SCHEDULED | 8 (all booked) | covers | covers | B2C 106,596.00 → total 112,425.80; B2B 154,560.00 → total 162,788.00 |
| 8 | Cox's Bazar Long Weekend | 2027-01-12 | SCHEDULED | 10 | **none** | **none** | `PriceBookNotFound` |
| 11 | Bangkok–Ayutthaya Five Days | 2027-01-12 | SCHEDULED | 8 | **none** | **none** | `PriceBookNotFound` |
| 13 | Bangkok–Ayutthaya Five Days | 2027-01-21 | ON_REQUEST | 8 | **none** | **none** | `PriceBookNotFound` |
| 9 | Cox's Bazar Long Weekend | 2027-02-02 | SCHEDULED | 10 | **none** | **none** | `PriceBookNotFound` |
| 12 | Bangkok–Ayutthaya Five Days | 2027-02-02 | SCHEDULED | 8 | **none** | **none** | `PriceBookNotFound` |

**Five of seven departures (71%) have no price at all.** Four of those five are
created by the demo seeder (8, 9, 11, 12); departure 13 is the manual `ON_REQUEST`
row created during the PRE-2A-01 verification. Of the two covered departures, one
(dep 10, 2026-12-29) is sold out at 8/8, so **the only purchasable scheduled
departure in the whole database is dep 7 — a single Cox's Bazar date with 10 seats**.

## 5. Why it happened

The seeder derives departures from *today*, but price books from the *calendar*:

- `seed_demo._departures` (`apps/core/management/commands/seed_demo.py:584-596`)
  creates departures at `today + 3, 5 and 8 weeks`.
- The two price books are seeded once with a fixed `2026-01-01 … 2026-12-31` window.

On 2026-12-08 those offsets land on 2026-12-29, 2027-01-12 and 2027-02-02. The last
two are outside the book. The gap therefore appears every year in the final eight
weeks, and it grows as the seed is re-run: the two 2027 dates are now permanently in
the demo dataset and will never be covered by the 2026 book.

This is a **data/seed design gap, not an engine defect**. The engine correctly
refuses to price what it cannot price; the seed created sellable inventory without
matching price coverage.

## 6. Which dates and booking journeys are affected

| Journey | Surface | Behaviour today | Verdict |
|---|---|---|---|
| Instant booking, web | `POST /en/packages/<slug>/book/` | 302 to the quote form with "This departure cannot be priced online right now…" (fixed in `fc767a6`); no booking created | Safe, but the sale is lost to a manual quote |
| Package detail, web | `GET /en/packages/<slug>/?departure=<id>` | Renders the **cost-sheet list price** (106,596.00) as the offer, shows a **Book** button, and emits a structured-data `Offer` for a date that cannot be sold | **Unsafe display** — see SW-13a |
| Package list / search | `/en/packages/`, `/en/search/` | Lists the package "from" price from the cost sheet; no date is implied | Acceptable, but the "from" price is not purchasable on those dates |
| Public API price | `POST /api/v1/packages/<slug>/price/` | `422 PRICE_BOOK_NOT_FOUND` | Safe |
| Public API booking | `POST /api/v1/bookings/` | `422 PRICE_BOOK_NOT_FOUND` | Safe |
| Agency portal quote | `POST /api/v1/agency/quote/` (B2B) | `422 PRICE_BOOK_NOT_FOUND` — no B2B 2027 book either | Safe, blocked |
| Quote request → staff quote | `/en/quotes/request/`, staff quote form | Works: staff type the amount, no book needed; acceptance converts at the quoted total | **The only working path to a 2027 sale** |
| Admin departure list | `/admin/packages/packagedeparture/` | Shows the departure as `SCHEDULED`, no warning that it is unpriced | Silent gap |

**SW-13a (companion finding, new in this follow-up).** The package detail view wraps
`price_party` in a broad `except Exception` and falls back to
`package.from_price` (`apps/packages/views.py:139-160`). The page therefore advertises
a price and a Book button for a departure the server will refuse to book, and the
same fallback feeds the JSON-LD `Offer`. This contradicts BR-PRC-05's "never guesses"
intent at the presentation layer. It is a small, contained UI fix, not a pricing
change: when no book covers the selected departure, show the enquiry path instead of
a price and a Book button. It is recorded under SW-13 in
[the remaining defect register](ATLAS_SITE_WIDE_REMAINING_DEFECT_REGISTER.md) and
needs approval because it changes a customer-facing offer.

## 7. What happens when an Admin publishes a new PriceBook

Verified in `apps/pricing/services.py::select_price_book` and
`apps/pricing/admin.py::PriceBookAdmin`:

1. **There is no separate "publish" action.** A book is live when `is_active = True`
   and its window covers the date. The admin creates the book, adds its rules inline,
   and saves.
2. **Effect is immediate.** The pricing path has no cache layer and no signal-driven
   snapshot; every resolution queries `PriceBook` and `PriceBookRule`. The next
   request after the save uses the new book. There is no restart, rebuild or
   invalidation step.
3. **A future-dated book is inert until its window arrives.** Creating a book with
   `valid_from = 2027-01-01` changes nothing for 2026 travel dates, because
   `is_valid_on` compares the travel date to the window. Staff can therefore prepare
   next year's book in advance without touching this year's prices.
4. **Overlap is resolved deterministically**: highest `priority`, then
   agency-specific before global (B2B), then the book whose window actually matches
   the date, then the latest `valid_from`, then primary key.
5. **Constraints that apply**: `valid_to ≥ valid_from`; a B2C book must have no
   agency (DB check `ck_pricebook_b2c_has_no_agency`); a B2B book may be global or
   agency-specific.
6. **What a new book does *not* do**: it does not reprice existing bookings. Bookings
   keep their `PriceSnapshot` (BR-PRC-20), so publishing 2027 prices cannot alter a
   past sale, invoice or agency statement.
7. **What is missing operationally**: there is no draft state, no scheduled
   activation, no "copy last year" action, no coverage report and no warning when a
   departure is outside every book. A book saved with a wrong window simply never
   matches, and nothing tells staff.

## 8. Can the application safely handle a departure with no published price?

**Server-side money paths: yes, since `fc767a6`.** No wrong amount is charged, no 500
is returned, no booking is created, and the API answers a typed `422`. Before the
fix, the web path raised an unhandled exception (SW-12, now fixed and browser-retested).

**Presentation layer: no.** The detail page advertises a price and a Book action that
the server will refuse (SW-13a), and the structured-data offer repeats it. A customer
sees a purchasable offer that is not purchasable.

**Operationally: no.** Nothing surfaces the gap to staff before a customer hits it.

## 9. Options for maintaining future-year pricing

| Option | What it means | Effort | Risk | Assessment |
|---|---|---|---|---|
| **A. Admin publishes 2027 books manually** | Staff create `B2C default 2027` and `B2B agency 2027` with the same windows and rule structure, entering prices themselves | None in code; minutes of staff time | Prices are the owner's; no invention, no copy | **APPROVED 2026-12-08 (Option A)** — the only route by which 2027 prices are created; staff enter them |
| **B. Seeder guardrail** | `seed_demo` refuses (or loudly warns) when it would create a departure outside every active book, instead of creating unbookable inventory | Small code change + test | None commercial; may stop a demo run until a book exists | **APPROVED 2026-12-08 (Option B)** — detection must be loud; not implemented |
| **C. Constrain seeded departures** | Seed only departures that fall inside the newest book's `valid_to` | Small code change + test | 2027 departures disappear from the demo in December | Not approved — superseded by B |
| **D. Coverage tooling** | Admin view/report listing unpriced future departures; optional scheduled book activation | Feature work | Low; no price logic | **DEFERRED** — not part of this approval |
| **E. Extend the 2026 window to 2027-12-31** | One field edit on the existing books | Minutes | **Silently applies 2026 prices to 2027 dates** | **Rejected** — violates "never silently copy prices into future years" |
| **F. Auto-generate next year's book from the cost sheet** | Seeder computes 2027 prices from cost × markup and activates them | Code + a pricing policy | Publishes prices nobody approved | **Rejected** — Atlas prices are Admin-approved, not derived automatically |

**Approved position (2026-12-08):** Option A and Option B, plus the
unpriced-departure UI protection recorded in §1.1. Option D is deferred; Options E
and F remain **rejected** so they are not adopted later by accident.

## 10. Guardrails honoured in this pass

- No price was invented, copied, extrapolated or published.
- No `PriceBook`, `PriceBookRule`, `PackagePricing` or departure row was created,
  edited or deleted.
- No code, template, model or migration was changed.
- The 2026 books and their −8% B2B rule are untouched.
- The existing audit register and PRE-2A-01 evidence are preserved.

## 11. Decision record

| Decision | Options | Recommended | Owner answer |
|---|---|---|---|
| D1 — 2027 coverage now | A manual publication / E extend 2026 / F auto-generate | A | **APPROVED — Option A, 2026-12-08** |
| D2 — seeder behaviour | B guardrail / C constrain / leave as-is | B | **APPROVED — Option B, 2026-12-08** |
| D3 — staff visibility | D coverage view / leave as-is | D (later) | **DEFERRED — not part of this approval** |
| SW-13a — detail page for an unpriced departure | Fix in a UI package / leave | Fix | **APPROVED — UI protection, 2026-12-08** |
| Implementation | Separate execution instruction | — | **NOT AUTHORISED** |

## 12. How to reproduce this analysis

```bash
# coverage of every departure, both segments
.venv/bin/python manage.py shell -c "
from apps.packages.models import PackageDeparture
from apps.packages.services import price_party
from apps.core.exceptions import PriceBookNotFound
for d in PackageDeparture.objects.order_by('departure_date'):
    for seg in ('B2C','B2B'):
        try:
            p = price_party(d.version, departure=d, parties=1, segment=seg)
            print(d.pk, d.departure_date, seg, p['total_amount'])
        except PriceBookNotFound as e:
            print(d.pk, d.departure_date, seg, 'NO BOOK', e)
"
```

## 13. Scope of this document

This document records an approved policy and the analysis behind it. It does not
create the 2027 books, does not change the seeder, does not touch the detail view,
does not alter any price or database record, and does not authorise implementation.
The decisions are approved; the work is **not started** and needs a separate
execution instruction.
