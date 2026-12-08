# PRE-2A-01 — Implementation Readiness Assessment (`ON_REQUEST` gate)

**Project:** Atlas — International Travel Package Marketplace
**Work item:** PRE-2A-01 (WP06.2a prerequisite)
**Document:** PRE-2A-01-IR
**Baseline commit:** `ec3d3465142d326e81eec4485719e8477b4faa47` (verified, working tree clean apart from untracked delivery archives)
**Status:** **ASSESSMENT ONLY — OD-01, OD-02 AND OD-06 APPROVED 2026-12-07 (see §11); IMPLEMENTATION NOT AUTHORIZED**
**Date:** 2026-12-06 (owner decisions recorded 2026-12-07)
**Verdict:** **READY FOR SEPARATE IMPLEMENTATION AUTHORIZATION** — no owner decision remains outstanding; implementation is not authorized

---

## 1. Verdict

*Historical verdict, preserved unrewritten. Current status: §11 (2026-12-07) —
OD-01, OD-02 and OD-06 are APPROVED, so the blocker described below is cleared
and PRE-2A-01 is READY FOR SEPARATE IMPLEMENTATION AUTHORIZATION. Nothing here
authorizes implementation.*

The defect is real, broader than one function, and fully source-verified below.
The engineering plan is small and has a single natural enforcement point, but it
cannot be executed until the owner decides OD-01, OD-02 and OD-06: the three
decisions change the change set (new state or not), the rejection contract, the
payment path, and what happens to existing rows.

No code, model, migration, serializer, API, service, view, template or setting
was changed by this assessment.

---

## 2. Verified root causes

### RC-A — The booking service accepts `ON_REQUEST`

`apps/bookings/services.py:278` `create_package_booking` is the single function
that creates a package booking with seats, rooms and a price. Its only
departure-status guards are:

```
312:    if departure.status == DepartureStatus.CANCELLED:
313:        raise ValidationError("This departure has been cancelled.")
314:    if departure.status == DepartureStatus.SOLD_OUT:
315:        raise InsufficientInventory("This departure is sold out.")
```

`ON_REQUEST` therefore falls through to `capacity_for_mix`,
`price_party`, `create_checkout_hold`, the `PENDING_PAYMENT` booking insert,
room reservations, `departure.held_seats` increments and the price snapshot — a
complete instant booking for a departure the operator has not committed to.

### RC-B — The model advertises `ON_REQUEST` as bookable

`apps/packages/models.py:683-684`:

```
@property
def is_bookable(self) -> bool:
    return self.status in {DepartureStatus.SCHEDULED, DepartureStatus.ON_REQUEST} and self.seats_available > 0
```

Two public surfaces read that property, so the false claim reaches customers
without touching the booking service:

- `apps/packages/views.py:175` — the package detail page's JSON-LD `availability`.
- `apps/packages/api_serializers.py:74,79` — `is_bookable` in the public
  departure rows of the availability API.

### RC-C — Discovery lists `ON_REQUEST` alongside `SCHEDULED` with no distinction

`apps/packages/services.py:88` (`departure_queryset`) and
`apps/packages/views.py:129` both filter
`status__in=[SCHEDULED, ON_REQUEST]` and expose the rows with the same shape. The
detail template (`templates/packages/detail.html:59-71`) renders the booking form
and a **"Book now"** button for whichever departure is selected, with no status
branch at all; only the no-departure case (`{% else %}`) gets the quote message.

### RC-D — The payment path has no departure-status guard

`apps/payments/services.py:50` `start_payment` checks idempotency, outstanding
amount and the gateway — not the booking's departure. So a `PENDING_PAYMENT`
booking on an `ON_REQUEST` departure can be paid, and the payment capture path
(`apps/payments/services.py:271` → `confirm_booking`) then sets `CONFIRMED`,
`payment_status=SUCCEEDED`, consumes the hold, issues the invoice and records the
audit trail. Two callers reach it: the web pay view (`apps/bookings/views.py:219`)
and the payment API (`apps/payments/api_views.py:101`).

### RC-E — There is no test coverage

`grep -rn "ON_REQUEST" tests/` returns only `tests/test_business_time.py`
(the PRE-2A-04 discovery-listing test added at `ec3d346`). No test asserts that an
`ON_REQUEST` departure cannot be instant-booked, priced for booking, paid or
confirmed.

---

## 3. Every affected code path

`web` = customer HTML surface, `api` = public JSON API, `partner` = agency API.

| # | Surface | Entry | Reaches | `ON_REQUEST` behaviour today |
|---|---|---|---|---|
| 1 | Package detail page | `packages:detail` → `templates/packages/detail.html:59-71` + `apps/packages/views.py:129,175` | CTA + JSON-LD `is_bookable` | Shows **Book now**; JSON-LD says available |
| 2 | Web booking POST | `packages:book` → `apps/packages/views.py:204-254` | `create_package_booking` | Creates a booking; only `CANCELLED`/`SOLD_OUT`/`COMPLETED` are refused (`views.py:215`) |
| 3 | Package booking service | `apps/bookings/services.py:278-453` | capacity → price → hold → reservations | Creates a `PENDING_PAYMENT` instant booking |
| 4 | Customer booking API | `POST /api/v1/bookings/` → `apps/bookings/api_views.py:121-204` (departure lookup `:138-140`) | `create_package_booking` (`:184`) | Accepts the departure and creates the booking |
| 5 | Agency/B2B booking API | `POST /api/v1/partner/bookings/` → `apps/agencies/api_views.py:184-268` (lookup `:209-211`) | `create_package_booking` (`:245`) | Accepts and creates a B2B booking (credit locked) |
| 6 | Package price API | `POST /api/v1/packages/<slug>/price/` → `apps/packages/api_views.py:160-209` (lookup `:170-172`) | `capacity_for_mix` + `price_party` | Prices an `ON_REQUEST` departure, feeding the booking `input_hash` |
| 7 | Package availability API | `GET /api/v1/packages/<slug>/availability/` → `apps/packages/api_views.py:94-113` | `departure_queryset` | Lists `ON_REQUEST` rows with `is_bookable: true` |
| 8 | Public departure rows | `apps/packages/api_serializers.py:73-79` (`DepartureSerializer`) | `PackageDeparture.is_bookable` | Reports `is_bookable: true` |
| 9 | Payment start (web) | `bookings:pay` → `apps/bookings/views.py:219` | `start_payment` | Allowed for a pending `ON_REQUEST` booking |
| 10 | Payment start (API) | `apps/payments/api_views.py:101` | `start_payment` | Same, no departure guard |
| 11 | Confirmation | `apps/bookings/services.py:553` `confirm_booking`, called from `apps/payments/services.py:271` and the admin action `apps/bookings/admin.py:129-140` | hold consume → `CONFIRMED` + invoice | Confirms an `ON_REQUEST` booking after payment or by admin action |
| 12 | Quote enquiry | `quotes:request` → `apps/quotes/views.py:19-62` → `create_request` | `QuoteRequest` only | **Correct today** — the intended route |
| 13 | Quote acceptance | `quotes:accept` → `accept_and_convert_quote` → `apps/bookings/services.py:456` `create_quote_booking` | `Booking(booking_type=QUOTE)` | **Correct today** — requires an accepted quote, never touches departures directly |
| 14 | Standalone hotel booking | `bookings:create_hotel` → `apps/bookings/services.py:122` | `create_hotel_booking` | **Unaffected** — no departure |

### 3.1 Can any path bypass an intended enquiry?

Today, yes — paths 1–11 all lead to an instant booking or payment on an
`ON_REQUEST` departure. There is **no** bypass *of the service*: every booking
creation route except the quote conversion funnels through
`create_package_booking`, which is why a single guard there closes paths 2–5.
Paths 6–8 are advertisement/pricing surfaces that must agree with the guard.
Paths 9–11 are the separate OD-06 payment question.

### 3.2 The five stages, distinguished

| Stage | Where it happens today | State left behind |
|---|---|---|
| Enquiry submission | `QuoteRequest` via `quotes:request` / quote API | `QuoteRequest(REQUESTED)` — no booking, no seats held |
| Admin review and confirmation (quote) | Staff creates `Quote` (`services.py` in `apps/quotes`) | `Quote(PROPOSED/ACCEPTED)` |
| Instant booking | `create_package_booking` | `Booking(PENDING_PAYMENT, INSTANT)`, seats held, rooms reserved |
| Payment authorization/capture | `start_payment` → gateway → `record_payment_event` | `Payment(PENDING → SUCCEEDED)` |
| Final booking confirmation | `confirm_booking` | `Booking(CONFIRMED)`, hold consumed, invoice issued |

The defect is that stage 3 (and stage 4) is reachable for a departure whose
correct first stage is stage 1.

---

## 4. Entry-point matrix after the recommended guard

Guard = `create_package_booking` raises for `ON_REQUEST`; price API excludes it;
`is_bookable` narrowed; `start_payment` guarded (OD-06 option A).

| # | Surface | After the guard |
|---|---|---|
| 1 | Detail page CTA | Enquiry CTA (WP06.2a presents it; PRE-2A-01 only makes the truth available) |
| 2 | Web booking POST | `ValidationError` → friendly message → departure page |
| 3 | Service | Refuses before any hold, price, reservation or seat counter |
| 4 | Customer API | `409 DEPARTURE_ON_REQUEST` with quote URL |
| 5 | Agency API | Same code, mapped like its existing `SOLD_OUT`/`VALIDATION_ERROR` handling |
| 6 | Price API | Refuses (no `input_hash` can be produced for a non-bookable departure) |
| 7–8 | Availability/departure rows | Listed with status visible, `is_bookable: false` (per Q3) |
| 9–10 | Payment start | Refused while the booking is `PENDING_PAYMENT` on an `ON_REQUEST` departure (OD-06) |
| 11 | Confirmation | Unreachable for new bookings; pre-existing rows per OD-02 |
| 12–13 | Quote route | Unchanged — this is the supported path |
| 14 | Hotel booking | Unchanged |

---

## 5. Existing tests and missing coverage

### 5.1 Existing coverage (relevant files)

| File | What it pins today |
|---|---|
| `tests/test_bookings.py` | Instant package booking happy path, capacity failures, idempotency |
| `tests/test_api_bookings.py` | Customer booking API creation, auth, idempotency, error codes |
| `tests/test_agencies.py` / `tests/test_api_agency.py` / `tests/test_agency_credit_ledger.py` | Partner booking creation and credit locking |
| `tests/test_booking_transitions.py` | Transition matrix and date guards |
| `tests/test_api_pricing.py`, `tests/test_pricing*.py` | Price endpoint and precedence |
| `tests/test_api_catalogue.py` | Availability endpoint shape |
| `tests/test_payments.py`, `tests/test_api_payments.py` | Payment start and capture |
| `tests/test_publishing.py` | Booking refused for unpublished versions |
| `tests/test_business_time.py` | PRE-2A-04 discovery listing of `ON_REQUEST` (not booking) |

### 5.2 Missing coverage — required by PRE-2A-01

| Test | Assertion |
|---|---|
| Service guard | `create_package_booking` on an `ON_REQUEST` departure raises, and creates **no** booking, hold, reservation or `held_seats` change |
| Web guard | `POST packages:book` on `ON_REQUEST` shows an error and creates nothing |
| Customer API guard | `409` + stable code + quote URL; no booking row |
| Agency API guard | Same for the partner endpoint; agency credit not locked |
| Price API guard | Refused or explicitly flagged; no `input_hash` issued |
| `is_bookable` semantics | `ON_REQUEST` → `False`; `SCHEDULED` with seats → `True`; `SCHEDULED` with 0 seats → `False` |
| Availability listing | `ON_REQUEST` still listed (enquiry discovery preserved) |
| Payment guard (OD-06) | `start_payment` refuses for a pending `ON_REQUEST` booking; no `Payment` row created |
| Existing rows (OD-02) | A pre-existing confirmed `ON_REQUEST` booking stays readable and unmodified |
| No regression | Instant booking on a `SCHEDULED` departure still works; quote acceptance still creates a `QUOTE` booking |
| Hotel regression | Standalone hotel booking unchanged |

---

## 6. Required code changes by owner decision

### 6.1 If OD-01 = Option A (recommended)

| File | Change |
|---|---|
| `apps/bookings/services.py` | Add the `ON_REQUEST` guard beside the `CANCELLED`/`SOLD_OUT` guards, before any capacity, price or hold work; raise a typed error carrying the quote route |
| `apps/packages/views.py` | `book_package`: map the error to a message; (CTA rendering itself is WP06.2a unless the owner also wants the immediate fix) |
| `apps/bookings/api_views.py` | Map the error to `409` with a stable code and `quote_request_url` |
| `apps/agencies/api_views.py` | Same mapping in the partner create view |
| `apps/packages/api_views.py` | Price API refuses `ON_REQUEST`; availability keeps listing it |
| `apps/packages/models.py` | `is_bookable` narrowed to instant-bookable (per Q3) |
| `docs/API_CONTRACTS.md`, `docs/API_CONTRACT_RECONCILIATION.md` | Contract note for the new code and the narrowed `is_bookable` |
| `docs/BUSINESS_RULES.md` | Only if a rule wording is added for the rejection code |

Estimated: ~6 code files, 1–2 docs, 10–12 tests.

### 6.2 If OD-01 = Option B (new state)

Everything above, plus: `apps/core/enums.py` (`BookingStatus`), the transition
matrix, expiry task, admin, booking detail template, notification templates,
finance/reporting filters, and a data-migration review. Materially larger and it
re-implements what `QuoteRequest`/`Quote` already do.

### 6.3 OD-06 (either way, if approved)

| File | Change |
|---|---|
| `apps/payments/services.py` | Status guard in `start_payment` before the payment insert and before any hold extension |
| `apps/bookings/views.py`, `apps/payments/api_views.py` | Surface the refusal message/code (they already handle `ValueError`) |

### 6.4 OD-02 (if preserve + review)

Read-only only: a staff list/filter or a documented query. **No** write path, no
management command that mutates, no migration.

---

## 7. Security, payment, availability and booking-state risks

| Risk | Detail | Mitigation in the recommended option |
|---|---|---|
| Revenue on an unconfirmed departure | Seats held, rooms reserved, agency credit locked, invoice issued for a departure that may never operate | Service-level rejection before any side effect |
| Money captured for a non-guaranteed trip | Payment succeeds and the webhook confirms the booking | OD-06 guard in `start_payment` |
| Partner/agency bypass | The partner API is a separate route with its own serializer | Guard is in the shared service, so both APIs inherit it |
| False availability claims | `is_bookable` and JSON-LD advertise instant availability | Property narrowed; API contract updated |
| Stale inventory | `held_seats` incremented on an `ON_REQUEST` departure that may be cancelled by ops | No hold created once the guard exists |
| Silent dead end | A `404` leaves the customer with no route forward | `409` + quote URL (Q2) |
| Existing data | Paid/confirmed `ON_REQUEST` bookings may exist; count unknown | OD-02 read-only review before any decision |
| State machine | `PENDING_PAYMENT → CONFIRMED` has no guards, so admin `mark_confirmed` can confirm anything | Out of scope here; recorded so it is not mistaken for protection |
| i18n | New error text must be translatable | Add to `locale/` through the existing `gettext` path |

---

## 8. Migration and data compatibility

- **Recommended option: no migration.** No model field, index, constraint or
  enum value changes; `BookingStatus` and the transition matrix are untouched;
  `is_bookable` is a Python property, not a stored column.
- **Existing rows:** untouched. Existing `ON_REQUEST` bookings remain valid rows
  with their current status, payment state and invoices. Their bookings are
  discoverable with `Booking.objects.filter(departure__status="ON_REQUEST")`
  (no new index needed for a one-off review query; `departure` is already an FK).
- **Option B only:** a new enum value would need a data review of every status
  filter; still no column change.
- **Rollback:** deleting the guard restores today's behaviour; no data to undo.

---

## 9. Acceptance criteria (for the implementing commit)

| ID | Criterion |
|---|---|
| AC-2A-01-01 | `create_package_booking` refuses an `ON_REQUEST` departure before any hold, reservation, price snapshot, `held_seats` increment or `Booking` row |
| AC-2A-01-02 | The web booking POST, customer booking API and agency booking API all refuse with a stable, documented code and a quote-request route (no silent success, no `500`) |
| AC-2A-01-03 | The package price API cannot produce a booking `input_hash` for an `ON_REQUEST` departure |
| AC-2A-01-04 | Public `is_bookable` is `true` only for instantly bookable departures (per Q3); `ON_REQUEST` rows stay listed with their status visible |
| AC-2A-01-05 | If OD-06 is approved: `start_payment` refuses a pending booking on an `ON_REQUEST` departure and creates no `Payment` |
| AC-2A-01-06 | If OD-02 is approved: no existing booking is created, cancelled, confirmed, repriced or re-statused by this change (asserted) |
| AC-2A-01-07 | Instant booking on a `SCHEDULED` departure, quote acceptance and standalone hotel booking all still pass |
| AC-2A-01-08 | No migration is generated; `makemigrations --check` reports no changes; full suite green |

---

## 10. Remaining blockers

1. **OD-01, OD-02, OD-06 are undecided** (register §4 still `PENDING`). This
   assessment does not decide them.
2. **No production data audit.** The number of existing `ON_REQUEST` bookings is
   unknown; OD-02's answer may depend on it.
3. **CTA scope ambiguity.** `ON_REQUEST` presented with an enquiry CTA is
   WP06.2a's presentation obligation; PRE-2A-01 only makes the model and APIs
   truthful. If the owner wants the immediate "Book now" button changed too,
   that must be stated, because it changes the change set (template + view).
4. **The state machine's unguarded `PENDING_PAYMENT → CONFIRMED`** remains; it is
   an admin/ops capability, not part of this prerequisite, and is recorded as a
   risk rather than silently relied on.

## 11. Owner decisions recorded — addendum 2026-12-07 (status only; §1–§10 preserved)

OD-01, OD-02 and OD-06 were approved on 2026-12-07; the **Q8** scope was
confirmed in the same authorization. Approved wording lives in
`docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md` §4/§11,
`docs/PHASE_06_OWNER_DECISIONS.md` §6 and
`docs/PRE_2A_01_OWNER_DECISION_BRIEF.md` §2.6. This addendum changes status only.
No application code was changed by recording the approvals.

| Item | Status |
|---|---|
| OD-01 — implementation boundary | **APPROVED 2026-12-07** |
| OD-02 — existing pending `ON_REQUEST` bookings | **APPROVED 2026-12-07** |
| OD-06 — payment guard | **APPROVED 2026-12-07** |
| Q8 — scope confirmation | **APPROVED 2026-12-07** |
| PRE-2A-01 implementation | **NOT YET AUTHORIZED** — needs a separate subsequent authorization |
| PRE-2A-01 readiness | **READY FOR SEPARATE IMPLEMENTATION AUTHORIZATION** |
| WP06.2a / G2 | Unchanged — **NOT AUTHORIZED** |

### 11.1 Resolution of §10's remaining blockers

| §10 blocker | Resolution |
|---|---|
| 1. OD-01/OD-02/OD-06 undecided | **Closed 2026-12-07** — all three approved and recorded |
| 2. No production data audit | **Unchanged and not a blocker for implementation.** OD-02 item 8 permits a data audit and staff review to identify affected records, and forbids mutating them; the exact count is still unknown and is an operational, not a coding, input |
| 3. CTA scope ambiguity | **Closed** — OD-01 item 9 puts the correction of the incorrect "Book now" CTA inside PRE-2A-01; the complete enquiry-only presentation stays with WP06.2a (item 10) |
| 4. Unguarded `PENDING_PAYMENT → CONFIRMED` | **Deliberately still out of scope.** It remains an admin/ops capability, recorded as a risk; OD-06 only guards `start_payment` |

### 11.2 Confirmed change set

§6.1 still applies, with one addition required by OD-01 item 9:

| File | Change |
|---|---|
| `templates/packages/detail.html` | Replace the instant-booking "Book now" CTA with an enquiry/quote CTA when the selected departure is `ON_REQUEST` (full enquiry-only presentation remains WP06.2a's) |
| `apps/packages/views.py` | Expose the selected departure status to the template (beyond §6.1's `book_package` error mapping) |

Requirements that are now fixed rather than optional: the rejection contract is
`409` + a stable machine-readable code + a quote/enquiry URL (OD-01 items 5–6),
and `is_bookable` means instantly bookable (item 4). The OD-06 guard is in scope
(not optional), and OD-02 is read-only. No new booking state, database field or
migration (OD-01 item 7, Q8).

`docs/API_CONTRACTS.md` must record the `409` code and the narrowed `is_bookable`
meaning when the implementation lands (PRE-2A-05 contract update, not a re-run of
PRE-2A-05).

## 12. Implementation status — 2026-12-07 (sections 1–11 preserved)

The owner authorized implementation of PRE-2A-01 on 2026-12-07 and it has been
implemented and verified. **PRE-2A-01 is IMPLEMENTED; it is not deployed and
WP06.2a/G2 remain unauthorized.**

| Item | Status |
|---|---|
| Central guard in `create_package_booking` | Implemented — `DepartureOnRequest`, before any side effect |
| `is_bookable` semantics | Implemented — `SCHEDULED` with seats only |
| `409 DEPARTURE_ON_REQUEST` + `quote_request_url` | Implemented on both booking APIs, the price API and the payment API; documented in `docs/API_CONTRACTS.md` revision 1.4 |
| Enquiry CTA replacing "Book now" | Implemented for `ON_REQUEST`; scheduled pages unchanged; JSON-LD offer omitted |
| Payment-start guard (OD-06) | Implemented in `start_payment`; web and API both covered |
| OD-02 preservation | Implemented as read-only; asserted by tests, no write path added |
| Migration | None — `makemigrations --check` reports no changes |
| Full suite | 580 passed, 3 skipped (pre-existing) |
| Evidence | `docs/PRE_2A_01_IMPLEMENTATION_REPORT.md` |

§10's CTA ambiguity is closed by OD-01 item 9 and is no longer an open question;
§10 item 4 (the unguarded `PENDING_PAYMENT → CONFIRMED` transition) remains
deliberately out of scope and unchanged.

**END OF PRE-2A-01 IMPLEMENTATION READINESS — PRE-2A-01 IMPLEMENTED AND VERIFIED; NOT DEPLOYED; STOP.**
