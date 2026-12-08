# SW-13 Gate A (C1) — Implementation and Acceptance Report

**Document ID:** IMPL-SW13-C1-001
**Status:** Delivered — C1 only
**Date:** 2026-12-08
**Baseline commit:** `41e08d2` (documentation reconciliation)
**Implementation commit:** `0a19c10` — "Protect unpriced dated departures from misleading sale claims (C1)"
**Approval basis:** A-06-16, 2026-12-08

---

## 1. What was implemented

A dated package departure now has three independent, explicit states instead of
borrowing the catalogue price:

| State | Meaning | Presentation |
|---|---|---|
| Priced | An active published price book covers the travel date | Price, Book CTA, JSON-LD `Offer` when instantly bookable |
| Coverage missing | No book covers the date | No price, no Book CTA, coverage message, Request a Quote |
| `ON_REQUEST` | Enquiry-only departure | No price, no Book CTA, enquiry message and CTA |
| Sold out | No sellable parties left | No price, no Book CTA, sold-out message, other-dates enquiry |

Catalogue-level starting prices on the package list, search results and sitemap are
untouched: they describe the catalogue entry, not a dated offer.

## 2. Files changed

| File | Change | Scope justification |
|---|---|---|
| `apps/packages/views.py` | `package_detail` computes `priced`, `coverage_missing` and `sold_out`; catches only `PriceBookNotFound`; stops deriving `offer_price` from `package.from_price`; emits JSON-LD `Offer` only when priced, not `ON_REQUEST` and not sold out | The defect lives in the view's fallback and its broad exception |
| `templates/packages/detail.html` | Price and Book form render only when priced; new coverage and sold-out branches; departure selector stays visible in every state; enquiry CTA carries the departure id | The fallback and unconditional CTA live in the template |
| `scripts/bn_travel.py` | Three new Bengali strings (coverage message, sold-out message, "Request other dates") | Customer-facing text must be translated |
| `locale/bn/LC_MESSAGES/django.po`, `django.mo` | Regenerated — 569 strings, 569 translated | Compiled catalogue must match the source |
| `tests/test_unpriced_departure.py` | Nine regression tests | Proves the behaviour and protects it |

No model, migration, pricing service, API view, serializer, seed, price book,
booking, quote, invoice or payment was changed.

## 3. Behaviour before and after

| Surface | Before | After |
|---|---|---|
| Detail page, uncovered date | Cost-sheet list price, Book form, `InStock` offer | No price, coverage message, Request a Quote, no `Offer` |
| Detail page, priced and scheduled | Price + Book form | Unchanged (price, Book form, `InStock` offer) |
| Detail page, `ON_REQUEST` | Enquiry message and CTA, but a fallback price could render above it | No price, enquiry message and CTA, no `Offer` |
| Detail page, sold out by capacity | Book form rendered, booking then failed with an inventory error | Sold-out message, other-dates CTA, no `Offer` |
| Detail page, no future departures | Product JSON-LD could carry a catalogue price | Product node without `offers` |
| Booking POST, uncovered date | 302 to the quote form (fixed in `fc767a6`) | Unchanged |
| Price API | `422 PRICE_BOOK_NOT_FOUND` | Unchanged |
| Package list | "from" price | Unchanged |

## 4. Tests

New `tests/test_unpriced_departure.py` (9 tests, all passing):

1. unpriced departure shows no price and no Book CTA, and keeps the enquiry CTA
2. unpriced departure emits no JSON-LD `Offer`
3. unpriced departure keeps the departure selector usable
4. loading an unpriced page leaves an existing booking and its snapshot untouched
5. priced `SCHEDULED` departure keeps the instant-booking journey and a correct `Offer`
6. `ON_REQUEST` stays enquiry-only even when a book would price it
7. sold-out departure offers no booking form and no `Offer`
8. catalogue list keeps its starting price
9. Bengali coverage message is translated

Full suite on MySQL 8: **595 passed, 3 skipped** (the three pre-existing skips in
`tests/test_query_budgets.py`). Log: `qa_artifacts/c1/pytest-full.log`.

## 5. Verification

| Check | Result |
|---|---|
| `manage.py check` | No issues |
| `makemigrations --check --dry-run` | No changes detected |
| OpenAPI schema (`spectacular --validate`) | **0 errors**, 26 pre-existing enum-naming warnings (documented in `qa_artifacts/c1/openapi-validate.log`) |
| `scripts/verify_docs.py` | 80 files, 0 problems |
| `git diff --check` | clean |
| Bengali catalogue (PO parse) | 569 translatable entries, 0 untranslated, 0 fuzzy |

## 6. Internal browser QA

Performed against the running application with the restarted code, using the
internal Cloud Browser at the preview origin. Full matrix and observed values:
`qa_artifacts/c1/browser-qa-matrix.md`. Evidence images: `qa_artifacts/c1/`.

| Journey | Observed |
|---|---|
| Unpriced dated departure (dep 11) | No `.atlas-price`, no Book CTA, coverage message, enquiry CTA, 0 `Offer`s |
| Priced scheduled departure (dep 7, customer) | `62,868.00` per party, Book form with parties, `Offer` 62868.00 `InStock` |
| Priced departure seen by the agency session (dep 7) | `126,960.00` — the global B2B book (C4 remains out of scope) |
| `ON_REQUEST` (dep 13) | Enquiry message and CTA, no Book CTA, 0 `Offer`s |
| Sold out (dep 10, 0 seats) | Sold-out message, no form, 0 `Offer`s |
| Catalogue list | Both packages render their catalogue starting price |
| Bengali unpriced page (1440 and 390) | Bengali coverage message present, no price, no `Offer` |
| Widths 360, 390, 768, 1024, 1440, 1920 | No horizontal overflow (`scrollWidth - innerWidth = -15`), CTA visible at every width |

## 7. Data integrity

Read-only inspection after the change:

| Table | Count | Latest change |
|---|---|---|
| `PriceBook` | 2 | 2026-12-08 04:38:19 |
| `PackageVersion` | 2 | 2026-12-08 04:38:19 |
| `Booking` | 5 | 2026-12-08 05:18:50 |
| `QuoteRequest` | 3 | 2026-12-08 04:52:51 |
| `Quote` | 1 | 2026-12-08 04:52:52 |
| `Payment` | 5 | 2026-12-08 05:18:50 |

Every timestamp predates the implementation session (started 06:40). No price book,
published version, booking, quote, invoice or payment was modified, and no
migration was created or applied.

## 8. Known limitations

1. **C4 not implemented** (by instruction): the detail page's B2B preview still calls
   `price_party` without `agency=`, so an agency-specific book is not reflected. With
   the current global B2B book the preview matches the booking path.
2. **D-3 not implemented**: the price and availability APIs do not expose a coverage
   flag. They still answer `422` for an uncovered date.
3. **D-4 untouched**: `SOLD_OUT`, `CANCELLED` and `COMPLETED` departures remain hidden
   from the selector. "Sold out" in this report means capacity exhausted on a
   `SCHEDULED` departure.
4. **SW-02 untouched**: the selector still shows "(N seats left)" for `ON_REQUEST`.
5. **SEO consequence**: an uncovered or `ON_REQUEST` date no longer emits an `Offer`.
   That is the approved behaviour, but search engines will see fewer offers for
   those dates.
6. The quote CTA now passes `&departure=<pk>`; the quote form ignores it today. It is
   forward-compatible, not a behaviour change.
7. Browser QA is Chromium-only in the internal browser; no real devices or other
   engines were tested.

## 9. Acceptance

C1 meets the approved rules: no fallback price for an uncovered dated departure, no
misleading Book CTA, no misleading JSON-LD `Offer`, `ON_REQUEST` still enquiry-only,
priced scheduled departures unchanged, catalogue starting prices preserved, and no
existing financial record touched. **C2, C3, C4, O1, SW-14, PRE-2A-02, PRE-2A-03 and
WP06.2a were not started.**
