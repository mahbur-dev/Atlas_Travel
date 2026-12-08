# PRE-2A-01 — Implementation Report (`ON_REQUEST` instant-booking and payment guard)

**Project:** Atlas — International Travel Package Marketplace
**Work item:** PRE-2A-01 (WP06.2a prerequisite)
**Document:** PRE-2A-01-IRPT
**Authorization:** owner implementation authorization dated 2026-12-07 (PRE-2A-01 only)
**Approved decisions implemented:** OD-01, OD-02, OD-06, Q8 (approved 2026-12-07)
**Status:** **IMPLEMENTED AND VERIFIED — NOT DEPLOYED**
**Date:** 2026-12-07

---

## 1. Starting and final HEAD

| Field | Value |
|---|---|
| Repository root | `/workspace/chats/896e1c0ba7768433881cbbf3` |
| Branch | `freebuff/896e1c0ba7768433881cbbf3` |
| Starting HEAD | `e2702e2f03dd22bfe7aeeba597208ada484733ab` (matched the authorized baseline) |
| Starting working tree | Clean; untracked delivery artifacts only |
| Implementation commit | `see §11` |
| Final HEAD | `see §11` |

The starting tree was inspected before any edit; nothing was reset, reverted or
overwritten.

## 2. Scope actually implemented

| Approved requirement | Where |
|---|---|
| One central service-level guard (OD-01 items 1–3) | `apps/bookings/services.py` — `create_package_booking` |
| `is_bookable` = instantly bookable (OD-01 item 4) | `apps/packages/models.py` |
| `409` + stable code + enquiry URL (OD-01 items 5–6) | `apps/core/exceptions.py`, both booking APIs, price API, payment API |
| No new booking state, field or migration (OD-01 item 7, Q8) | Nothing added to `BookingStatus`, models or migrations |
| A-06-10 not reopened (OD-01 item 8) | Business rule text untouched; `BR-AVL-11` records the enforcement only |
| Incorrect "Book now" CTA corrected (OD-01 item 9) | `templates/packages/detail.html`, `apps/packages/views.py` |
| Full enquiry-only presentation left to WP06.2a (OD-01 item 10) | No discovery, filter, label or i18n-copy redesign |
| Existing bookings preserved, no mutation (OD-02) | No write path added; verified by tests |
| Payment-start guard (OD-06) | `apps/payments/services.py` — `start_payment` |
| Scope limits (Q8) | No schema, migration, payment redesign, data remediation or unrelated lifecycle change |

## 3. Exact guard behaviour

### 3.1 Booking service (the single enforcement point)

`create_package_booking` now rejects `ON_REQUEST` immediately beside the existing
`CANCELLED`/`SOLD_OUT` guards:

```python
if departure.status == DepartureStatus.CANCELLED:
    raise ValidationError("This departure has been cancelled.")
if departure.status == DepartureStatus.SOLD_OUT:
    raise InsufficientInventory("This departure is sold out.")
if departure.status == DepartureStatus.ON_REQUEST:
    raise DepartureOnRequest()
```

Because it sits before `capacity_for_mix`, `price_party`,
`create_checkout_hold`, the `Booking` insert, `BookingRoom` creation,
`reserve_rooms`, `PriceSnapshot`, the `held_seats` increment and
`authorise_booking_credit`, a refusal leaves **no** booking, hold, reservation,
price snapshot, seat counter change or agency credit entry. Every instant path
inherits it: the web booking view, the customer booking API and the partner
booking API all call this one function.

### 3.2 Bookability semantics

```python
@property
def is_bookable(self) -> bool:
    return self.status == DepartureStatus.SCHEDULED and self.seats_available > 0
```

Consumers audited: the package detail JSON-LD (`apps/packages/views.py`), the
public `DepartureSerializer` (`apps/packages/api_serializers.py`, used by
`upcoming_departures` in package detail) and the availability API. `ON_REQUEST`
rows stay listed with their status visible and report `is_bookable: false`; the
availability endpoint exposes `status`/`seats_available` and makes no instant
claim. Supplier confirmation is not represented anywhere as a customer-facing
availability promise.

### 3.3 Customer-facing CTA

For an `ON_REQUEST` departure the detail page renders an explanatory notice and a
"Request this departure" button pointing at the **real** enquiry route
(`{% url 'quotes:request' %}?package=<pk>`); the instant-booking form and the
"Book now" button are not rendered at all. For a `SCHEDULED` departure the
existing form is unchanged. The JSON-LD `Product`/`Offer` block is omitted for an
`ON_REQUEST` departure, so structured data neither claims `InStock` nor
misrepresents the departure as sold out.

The web `book_package` POST maps the refusal to a message and a redirect to the
same enquiry URL, so a stale form or hand-crafted POST cannot create a booking.

### 3.4 Package price API

`POST /api/v1/packages/{slug}/price/` returns `409 DEPARTURE_ON_REQUEST` for an
`ON_REQUEST` departure and never issues an `input_hash`, which closes the
`input_hash`-based instant-booking contract at its source. Scheduling, coupons,
FX and other package pricing are untouched.

## 4. Error code and response contract

Single code for the condition: **`DEPARTURE_ON_REQUEST`**, HTTP **409**.

```json
{
  "error": {
    "code": "DEPARTURE_ON_REQUEST",
    "message": "This departure is available on request only. Request a quote and our travel designers will confirm availability before any payment.",
    "quote_request_url": "/quotes/request/?package=12",
    "request_id": "0f3a…"
  }
}
```

- The code and status live on one exception class, `DepartureOnRequest`, in
  `apps/core/exceptions.py`, so every surface returns the same thing.
- `quote_request_url` is a new optional top-level member of the error envelope,
  produced by `AtlasError.extra`; `fields` keeps its per-field meaning. The URL is
  built by `apps.quotes.services.quote_request_url()` from the real
  `quotes:request` route — no invented path.
- Internal exception text and stack traces are never exposed.
- Endpoints returning it: customer booking API (`POST /api/v1/bookings/`), partner
  booking API (`POST /api/v1/partner/bookings/`), package price API
  (`POST /api/v1/packages/{slug}/price/`) and the payment-initiate API
  (`POST /api/v1/bookings/{reference}/payments/`).
- Documented in `docs/API_CONTRACTS.md` revision 1.4 (§3.3, §4.2, §4.3).

## 5. Payment guard behaviour

`start_payment` refuses before any `Payment` row or gateway call:

```python
if booking.status == BookingStatus.PENDING_PAYMENT and booking.departure_id:
    if booking.departure.status == DepartureStatus.ON_REQUEST:
        raise DepartureOnRequest()
```

- Both entry points — the web pay view (`apps/bookings/views.py`) and the payment
  API (`apps/payments/api_views.py`) — sit behind this one service boundary; the
  web view shows the message and returns to the booking, the API returns the 409
  contract with `quote_request_url`.
- Standalone hotel bookings have no departure, so they are unaffected; scheduled
  package bookings remain payable.
- Confirmed or paid `ON_REQUEST` rows are not blocked or altered by this branch:
  they are preserved for manual review (OD-02, OD-06 items 4–7). No refund,
  cancellation, confirmation or reprice was added.

## 6. Changed files and rationale

| File | Change |
|---|---|
| `apps/core/exceptions.py` | `DepartureOnRequest` (409, `DEPARTURE_ON_REQUEST`); optional `extra` member on `AtlasError` for `quote_request_url` |
| `apps/quotes/services.py` | `quote_request_url()` — the real enquiry URL used by every rejection |
| `apps/bookings/services.py` | The central `ON_REQUEST` guard in `create_package_booking` |
| `apps/packages/models.py` | `is_bookable` narrowed to instantly bookable |
| `apps/packages/views.py` | Web booking refusal → enquiry redirect; JSON-LD offer omitted for `ON_REQUEST` |
| `apps/packages/api_views.py` | Price API refuses `ON_REQUEST` |
| `apps/bookings/api_views.py` | `_service_errors` maps the guard to 409 + enquiry URL |
| `apps/agencies/api_views.py` | Partner create maps the guard to 409 + enquiry URL |
| `apps/bookings/views.py` | Pay view surfaces the guard |
| `apps/payments/services.py` | Payment-start guard |
| `apps/payments/api_views.py` | Payment API maps the guard to 409 + enquiry URL |
| `templates/packages/detail.html` | Enquiry CTA instead of the instant form for `ON_REQUEST` |
| `scripts/bn_travel.py`, `locale/bn/LC_MESSAGES/django.{po,mo}` | Bengali copy for the two new strings (563 strings, 0 untranslated) |
| `tests/test_on_request_gate.py` | New focused suite (23 tests) |
| `docs/BUSINESS_RULES.md` | `BR-AVL-11` (enforcement rule, not a reopening of A-06-10) |
| `docs/API_CONTRACTS.md` | Revision 1.4 — code, envelope member, `is_bookable` meaning, price-endpoint note |
| `docs/ARCHITECTURE.md` | New §16.5 describing the guard, semantics and preservation rule |
| `docs/PRE_2A_01_IMPLEMENTATION_READINESS.md`, this report | Status and evidence |

Not changed: no model, column, index, enum, migration, setting, `TIME_ZONE`,
`USE_TZ`, Asia/Dhaka helper, quote-acceptance flow, hotel booking flow, admin
workflow, payment gateway, refund path, or unrelated API shape.

## 7. Tests added (`tests/test_on_request_gate.py`, 23 tests)

| Area | Coverage |
|---|---|
| Service | Refusal before any side effect (booking/room/reservation/hold counters and `held_seats` all unchanged); no seats held, no rooms reserved; `SCHEDULED` still books; quote conversion never passes through the guard |
| Bookability | `ON_REQUEST` false; `SCHEDULED` with seats true; `SCHEDULED` sold out false |
| Public output | `DepartureSerializer.is_bookable` false; package detail API `upcoming_departures` false; availability API publishes no instant claim |
| Web | Enquiry CTA present, instant form and "Book now" absent, no `InStock`; `SCHEDULED` page keeps the form and `InStock`; booking POST redirects to the enquiry URL and creates nothing |
| Customer API | 409, `DEPARTURE_ON_REQUEST`, exact `quote_request_url`, no booking, no stack trace |
| Agency API | 409, same code, enquiry URL, no booking, no credit-ledger entry |
| Price API | 409 + enquiry URL and no `input_hash`; `SCHEDULED` still prices |
| Payment | Service refuses with no `Payment`; web pay refused; API 409 + URL; scheduled booking payable; hotel booking payable |
| OD-02 preservation | Confirmed/paid `ON_REQUEST` row byte-for-byte unchanged (full row comparison); pending row unchanged after both guards |

## 8. Test and verification results

Environment: MySQL **8.0.40** (server `utf8mb4_0900_ai_ci`, `READ-COMMITTED`
session isolation as configured), test database `atlas_test`, Python 3.12.3,
Django 5.2.19, `DJANGO_ENV=test`.

| Check | Result |
|---|---|
| Focused suite `tests/test_on_request_gate.py` | **23 passed** (5.17 s) |
| Booking/package/agency/quote/payment regression subset (15 files) | **184 passed** (95.77 s) |
| Full suite `pytest -q` | **580 passed, 3 skipped** (193.98 s) |
| `manage.py check` | `System check identified no issues (0 silenced)` |
| `makemigrations --check --dry-run` | `No changes detected` |
| `manage.py spectacular --validate` | **0 errors**, 26 pre-existing warnings (enum naming collisions and unresolved serializer type hints in `apps/agencies`; none introduced here) |
| `scripts/verify_docs.py` | 0 problems |
| `git diff --check` | clean |
| `scripts/extract_i18n.py` | 563 strings, 0 untranslated |

The 3 skips are the pre-existing `tests/test_query_budgets.py` cases that need a
published package, an active hotel and an active destination in the test
database; they skip identically on the baseline and are unrelated to this work.

Tooling note: the workspace checkpoint did not restore `.venv` or MySQL, so this
round created a virtualenv from the pinned `requirements.txt` and ran MySQL
8.0.40 from an official rootless minimal tarball (no system package, nothing
written to the repository). No dependency version was changed and the lockfile
inputs (`requirements.txt`) are unmodified.

## 9. Internal browser QA — run (details in the register)

`scripts/browser_qa.py` cannot run here (host shared libraries for the local
Playwright Chromium are missing and `playwright install-deps` needs root), so the
site was driven instead in this chat's **internal cloud browser** (Chromium 158)
against a real dev server: MySQL 8.0.40, Redis 7.0.15, `DJANGO_ENV=dev`,
`seed_demo` data and the preview origin.

What was actually exercised and observed:

- **`ON_REQUEST` detail page** — renders the enquiry notice and
  "Request this departure", with **no** booking form, no "Book now" and no
  `InStock` in the JSON-LD; the `SCHEDULED` page still renders the instant form and
  `InStock`. Clicking the CTA lands on the real enquiry form with the package
  preselected.
- **Bengali** — `/bn/` detail page shows both new strings translated, with no
  English left in the booking card and no overflow.
- **Instant booking** — signed in as the demo customer and booked a scheduled
  departure through the UI: booking `ATL-2026-837386` created, redirected to the
  payment page showing 106,596.00 + 5,329.80 tax + 500.00 fee = 112,425.80 BDT.
- **Payment guard (OD-06)** — that departure was then flipped to `ON_REQUEST` and
  "Pay in sandbox gateway" clicked: the POST redirected back to the booking with
  the guard message, **zero** `Payment` rows were created and the booking stayed
  `PENDING_PAYMENT`/`PENDING` with its amount unchanged.
- **Refusals under real HTTP** — the price API answered `409 DEPARTURE_ON_REQUEST`
  with `quote_request_url`, the availability API published `status: ON_REQUEST`
  with no instant claim, and a hand-crafted `POST /book/` (valid CSRF, no rendered
  form) redirected to the enquiry page and created no booking.
- **Responsive** — 1920, 1440, 1280, 1024, 768, 390 and 360 px: no horizontal
  overflow, CTA visible at every width.
- **Console/network** — no application console errors; the only 4xx seen were
  `GET /` and `favicon.ico` **400s from before** the preview host was added to
  `ALLOWED_HOSTS`, and none after the restart.

Agency/partner 409 could not be reproduced in the browser because the demo seed
has no B2B price book (the endpoint answers `422 PRICE_BOOK_NOT_FOUND` first); it
is covered by the fixture test. Full detail, evidence paths and the one recorded
defect are in `docs/PRE_2A_01_BROWSER_QA_REGISTER.md`.

Scope honesty: this was a browser QA of the **PRE-2A-01 surfaces**, not a
site-wide audit. Homepage, discovery, search, hotels, CMS, B2B portal pages and
admin modules were not inspected, because changing anything there is outside this
work package's authorization.

## 10. Migration status

- **No migration created, applied or required.** `makemigrations --check`
  reports no changes. No model field, index, constraint or enum value changed;
  `is_bookable` is a Python property, not a stored column.
- No database contents were modified; no data remediation was performed.

## 11. Commit and archives

| Field | Value |
|---|---|
| Implementation commit | `see the delivery summary / git log -1` |
| Final HEAD | `see the delivery summary` |
| Tracked working tree | Clean after the commit |
| Source archive | `ATLAS_TRAVEL_MASTER_PROJECT.zip` (zip comment = implementation commit) |
| QA evidence archive | `ATLAS_TRAVEL_MASTER_QA_EVIDENCE.zip` (`qa_artifacts/pre-2a-01/`) |
| Checksums | `ATLAS_PRE_2A_01_SHA256SUMS.txt` |
| Deployed | **No** |

Archive hashes and sizes are recorded in the owner's delivery summary and in the
checksum file; the report cannot contain the hash of its own commit.

## 12. Remaining risks and blockers

| Item | Status |
|---|---|
| Production `ON_REQUEST` booking count | **Still unknown** — no production audit was run (out of scope). OD-02 permits an audit and staff review to identify affected rows, and forbids mutating them; any remediation needs a separate owner decision |
| Pre-existing paid/partially processed `ON_REQUEST` rows | Preserved, unpayable via the guard only while pending; they need the manual review OD-02 authorises |
| `PENDING_PAYMENT → CONFIRMED` transition has no guards | **Out of scope, unchanged.** Admin `mark_confirmed` remains an ops capability; this report does not claim it is protected |
| Agency API prices before refusing | The partner endpoint computes a price to verify `input_hash` before the service guard; read-only, no row written. Recorded so it is not mistaken for a bypass |
| Browser QA | Run on the PRE-2A-01 surfaces in the internal browser (see §9 and the register); not a site-wide audit |
| Booking-detail pay action on a pending `ON_REQUEST` booking | **Out of scope, recorded (D1, low):** the button still shows and the guard rejects the click with a message; the template is outside the approved change set |
| WP06.2a enquiry-only presentation | Still WP06.2a's own obligation; PRE-2A-01 only makes the model, APIs and the existing CTA truthful |
| Python 3.12 `CACHES` note | Unchanged; test profile still uses LocMem |

## 13. Authorization boundary

Only PRE-2A-01 was implemented. **PRE-2A-02, PRE-2A-03 and WP06.2a were not
started**, nothing was deployed, and A-06-10, A-06-11 and OD-04/OD-05 remain as
approved. The work stops here for owner review.

**END OF PRE-2A-01 IMPLEMENTATION REPORT — STOP; NOT DEPLOYED.**
