# Booking Workflow & Lifecycle

**Project:** Atlas — International Travel Package Marketplace
**Document ID:** BKG-001
**Phase:** 00 — Planning & Architecture
**Status:** Approved for Phase 01 planning
**Version:** 1.1
**Last updated:** 2026-11-27
**Revision:** 1.1 — adds BD-01 standalone hotel bookings and the hotel state machine
**Related:** `DATABASE_DESIGN.md` §8–§10, `PACKAGE_ENGINE.md` §9, `BUSINESS_RULES.md`, `ROLES_PERMISSIONS.md`, `SECURITY.md`

---

## 1. Principles

These six principles govern every flow below. Where a flow seems to violate one, the flow is
wrong.

| # | Principle |
|---|---|
| P1 | **A booking is a financial record.** It is never deleted, never re-priced in place, never re-created to "fix" it. |
| P2 | **Payment status and booking status are independent fields.** `PAID` does not imply `CONFIRMED`; `CONFIRMED` requires verified money (or an approved credit sale). |
| P3 | **Capacity is reserved before money moves**, and released the moment the attempt dies. |
| P4 | **Every transition is explicit, guarded and audited.** No status is set by a bare `save()` from a view. |
| P5 | **Every mutating endpoint is idempotent** under retry (double submit, double webhook, browser refresh). |
| P6 | **Two flows, one booking model.** Instant and quote bookings share the same `Booking` table and lifecycle after the quote is accepted. |

---

## 2. Status vocabularies

### 2.1 `Booking.status`

| Value | Meaning | Terminal? |
|---|---|---|
| `DRAFT` | Admin-created booking being prepared; not visible to the customer | No |
| `PENDING_PAYMENT` | Capacity held; awaiting payment or proof | No |
| `PAYMENT_UNDER_REVIEW` | Payment evidence received; awaiting verification | No |
| `CONFIRMED` | Paid (or credit-approved); travel is booked | No |
| `IN_PROGRESS` | Departure date reached; customer is travelling (**package only**) | No |
| `CHECKED_IN` | Guest has checked in (**hotel only**) | No |
| `CHECKED_OUT` | Guest has checked out; invoice finalised (**hotel only**) | No |
| `NO_SHOW` | Guest did not arrive; nights are consumed (**hotel only**) | Yes |
| `COMPLETED` | Return date passed / stay closed; eligible for review | Yes |
| `CANCELLED` | Cancelled by customer, agency, or operator | Yes |
| `EXPIRED` | Payment window elapsed without verified payment | Yes |
| `FAILED` | Could not be fulfilled (capacity lost, payment terminally rejected) | Yes |

**One enum, two lifecycles.** `Booking.product_type` (`PACKAGE` | `HOTEL`) decides which
states are reachable. A package booking can never enter `CHECKED_IN`/`CHECKED_OUT`/`NO_SHOW`;
a hotel booking can never enter `IN_PROGRESS`. The guard is
`guards.product_type_is("HOTEL")` — not a convention, an enforced check with a test for every
forbidden pair (`TESTING_STRATEGY.md` §5.3). Sharing the table keeps payments, invoices,
refunds, travellers and documents on one code path, which is where most of the money logic
lives.

### 2.2 `Booking.payment_status`

`UNPAID` → `PARTIALLY_PAID` → `PAID` → `REFUND_PENDING` → `PARTIALLY_REFUNDED` → `REFUNDED`.
Maintained exclusively by `payments.services`; never set from a view or admin form.

### 2.3 `Payment.status`

`INITIATED`, `PENDING`, `UNDER_REVIEW`, `VERIFIED`, `REJECTED`, `FAILED`, `CANCELLED`,
`REFUNDED`, `PARTIALLY_REFUNDED`.

**Only `VERIFIED` money counts.** `PENDING`, `UNDER_REVIEW` and `INITIATED` never move
`payment_status` to `PAID`.

### 2.4 `QuoteRequest.status` and `Quote.status`

| `QuoteRequest.status` | Meaning |
|---|---|
| `NEW` | Submitted, unassigned |
| `UNDER_REVIEW` | Assigned to an ops user |
| `OFFER_SENT` | At least one quote is `SENT` |
| `NEGOTIATION` | Customer replied or requested changes |
| `ACCEPTED` | A quote was accepted and converted |
| `DECLINED` | Customer declined all offers |
| `EXPIRED` | No acceptance before the last quote's validity ended |
| `CANCELLED` | Withdrawn by customer or staff |

| `Quote.status` | Meaning |
|---|---|
| `DRAFT` | Being prepared, invisible to customer |
| `SENT` | Visible, within validity |
| `ACCEPTED` | Customer accepted; conversion in progress or done |
| `DECLINED` | Customer rejected this revision |
| `EXPIRED` | `valid_until` passed |
| `SUPERSEDED` | A newer revision replaced it |

---

## 3. Flow A — Instant booking

```mermaid
sequenceDiagram
    autonumber
    participant C as Customer (browser)
    participant W as Web layer
    participant PR as PricingService
    participant AV as AvailabilityService
    participant BK as BookingService
    participant PAY as PaymentService
    participant GW as Gateway
    participant N as Notifications

    C->>W: Select date + travellers
    W->>PR: quote(version, date, pax, addons, currency, coupon)
    PR-->>W: PriceBreakdown + input_hash
    W-->>C: Price panel (HTMX fragment)

    C->>W: Submit traveller details (POST, idempotency key)
    W->>BK: create_booking(...)
    BK->>PR: recompute + compare input_hash
    alt price changed
        PR-->>BK: PRICE_CHANGED
        BK-->>C: Re-confirm with new price
    else price stable
        BK->>AV: reserve(pax) with row lock
        AV-->>BK: hold (expires in 20 min)
        BK->>BK: insert Booking (PENDING_PAYMENT) + snapshot + items
        BK-->>W: booking_no
        W-->>C: Checkout / payment page
    end

    C->>W: Choose payment method
    W->>PAY: initiate(booking, provider)
    PAY->>GW: create payment session
    GW-->>PAY: redirect / reference
    PAY-->>C: Redirect to gateway

    GW->>PAY: webhook (signed)
    PAY->>PAY: verify signature + dedupe event_id
    PAY->>PAY: Payment = VERIFIED, payment_status = PAID
    PAY->>BK: confirm(booking)
    BK->>BK: guard: payment verified OR credit-approved
    BK->>AV: convert hold → booked_count
    BK->>BK: status = CONFIRMED, confirmed_at = now
    BK->>N: outbox → confirmation email + invoice + voucher
    N-->>C: Email with documents
```

### 3.1 Step specification

| # | Step | Service | Guards | Side effects |
|---|---|---|---|---|
| 1 | Price preview | `pricing.quote` | version published, departure sellable | none |
| 2 | Create booking | `bookings.create_instant` | idempotency key unused; hash matches; hold acquired; traveller counts match pax | Booking, snapshot, items, travellers, hold, `AuditEvent`, outbox |
| 3 | Initiate payment | `payments.initiate` | booking `PENDING_PAYMENT`; amount > 0; provider active | Payment `INITIATED`, `PaymentAttempt` |
| 4 | Gateway callback | `payments.handle_webhook` | signature valid; `event_id` unseen; amount matches; currency matches | Payment `VERIFIED`, ledger entries, `WebhookEvent` |
| 5 | Confirm booking | `bookings.confirm` | `payment_status = PAID` **or** `settlement_type = CREDIT` with available credit; departure still valid | status `CONFIRMED`, hold converted, invoice issued, outbox events |
| 6 | Notify | `notifications.dispatch` | template active for locale | email/SMS, `Notification` rows |

**Amount tampering guard.** The webhook handler compares the gateway amount and currency to
the `Payment.amount`/`currency`. A mismatch sets `Payment.REJECTED` with
`reason = AMOUNT_MISMATCH` and raises a finance alert; it never confirms.

### 3.2 Flow C — Standalone hotel booking (BD-01)

The hotel flow is shorter than a package booking because there is no itinerary to compose, but
it is **stricter on inventory**: rooms are locked per night, and a stay that cannot be secured
for every night is rejected outright.

```mermaid
sequenceDiagram
    autonumber
    participant C as Customer / Agency
    participant W as Web layer
    participant HS as HotelService
    participant PR as PricingService (hotel)
    participant RS as ReservationService
    participant BK as BookingService
    participant PAY as PaymentService

    C->>W: Destination + check-in/out + adults/children/rooms
    W->>HS: search_available_rooms(...)
    HS->>RS: availability per night (RoomInventoryDay)
    RS-->>HS: sellable room types
    HS-->>W: room cards with nightly rates + meal plans
    C->>W: select room type + meal plan + rooms
    W->>PR: price_stay(room_type, meal_plan, dates, pax, rooms)
    PR-->>W: per-night lines + totals + input_hash
    C->>W: guest details (idempotency key)
    W->>BK: create_hotel_booking(...)
    BK->>PR: recompute + compare hash
    alt price changed
        BK-->>C: PRICE_CHANGED, re-confirm
    else stable
        BK->>RS: reserve_nights() with per-night row locks
        RS-->>BK: RoomReservation (HELD, expires_at)
        BK->>BK: Booking(product_type=HOTEL, PENDING_PAYMENT) + BookingRoom + snapshot
        BK-->>C: checkout / payment page
    end
    C->>PAY: pay
    PAY->>BK: verified → CONFIRMED
    BK->>RS: convert HELD → CONFIRMED per night
    BK-->>C: voucher + invoice
```

| # | Step | Service | Guards |
|---|---|---|---|
| 1 | Availability search | `inventory.search_rooms` | dates valid, `check_out > check_in`, rooms ≥ 1, adults ≥ 1 |
| 2 | Price stay | `pricing.price_hotel_stay` | a rate exists for **every** night; occupancy within limits |
| 3 | Create booking | `bookings.create_hotel_booking` | idempotency key unused; hash matches; every night reserved; traveller counts match |
| 4 | Pay and confirm | Flow A steps 3–6 | verified payment or approved credit |
| 5 | Issue documents | `bookings.issue_documents` | booking `CONFIRMED`; hotel voucher and invoice rendered from the snapshot |

The same flow serves B2C customers and a B2B agency (the agency is derived from the session,
never from the request body). An agency booking additionally resolves agency pricing and posts
to the agency ledger, exactly like a package booking.

**Guest checkout is disabled** (`ALLOW_GUEST_CHECKOUT=False`): every booking starts from an
authenticated, email-verified account. The setting and the previous "claim by reference" claim
were removed because no such flow was implemented; product decision Q-10 remains open for a
future phase.

---

## 4. Flow B — Request a quote

```mermaid
sequenceDiagram
    autonumber
    participant C as Customer / Agency
    participant W as Web layer
    participant Q as QuoteService
    participant O as Ops (admin)
    participant BK as BookingService
    participant PAY as PaymentService

    C->>W: Submit quote request (destination, dates, pax, budget, requirements)
    W->>Q: create_request(...)
    Q-->>C: reference ATL-Q-2026-000045 + acknowledgement email
    Q->>O: assign to ops queue (SLA 4 business hours)

    O->>Q: build quote (revision 1) — package or fully custom line items
    Q->>Q: price + validity window (default 7 days)
    O->>Q: send quote
    Q-->>C: offer email + in-app view

    alt customer negotiates
        C->>Q: message / change request
        Q->>O: status NEGOTIATION
        O->>Q: revision 2 (supersedes revision 1)
        Q-->>C: updated offer
    end

    C->>Q: accept quote
    Q->>Q: guard: quote SENT, within valid_until, not superseded
    Q->>BK: convert_to_booking(quote)
    BK->>BK: reserve capacity + create Booking (PENDING_PAYMENT) with quote snapshot
    BK-->>C: booking created, payment requested

    C->>PAY: pay
    PAY->>BK: verified → CONFIRMED
```

### 4.1 Step specification

| # | Step | Service | Guards | Notes |
|---|---|---|---|---|
| 1 | Submit request | `quotes.create_request` | rate limit; contact valid; pax ≥ 1 | Works for guests (no account required) |
| 2 | Assign | `quotes.assign` | staff role `BOOKING_MANAGER`+ | Round-robin or manual |
| 3 | Draft quote | `quotes.create_revision` | request not closed | Line items may be package-derived or free-form |
| 4 | Send | `quotes.send` | total > 0; validity in future | Marks prior revision `SUPERSEDED` |
| 5 | Accept | `quotes.accept` | `SENT`, `now <= valid_until` | Writes `accepted_at`, locks further edits |
| 6 | Convert | `quotes.convert_to_booking` | no existing booking; capacity available | Copies quote totals into `PriceSnapshot`; `booking_type = QUOTE` |
| 7 | Pay & confirm | as Flow A steps 3–6 | | |

### 4.2 Quote rules

- **QR-01** A quote request is never deleted; it ends in `ACCEPTED`, `DECLINED`, `EXPIRED` or
  `CANCELLED`.
- **QR-02** Only one quote per request may be `SENT` at a time; sending a revision supersedes
  the previous one.
- **QR-03** Acceptance is atomic: the first accepted revision wins; concurrent accepts fail
  with `QUOTE_ALREADY_ACCEPTED`.
- **QR-04** An accepted quote is immutable.
- **QR-05** Quote validity is stored per quote (`valid_until`), default 7 days, max 30.
- **QR-06** A quote request with no offer for 30 days auto-expires with a notification.
- **QR-07** Conversion reserves capacity at conversion time; if capacity is gone, the
  customer is offered alternatives — the quote is **not** silently cancelled.
- **QR-08** Fully custom quotes may have `version_id = NULL`; their line items carry the
  whole price and no `PackageVersion` is referenced. Such bookings are flagged
  `is_custom = True` for reporting.
- **QR-09** A hotel quote request carries `check_in`, `check_out`, room type and pax instead of
  a package and departure. On acceptance it converts to a `product_type = HOTEL` booking and
  reserves rooms at conversion time, with the same `ROOM_SOLD_OUT` alternative-offer rule as
  QR-07. A quote never holds rooms, so a quote accepted three days later can legitimately fail
  on availability — that is why QR-07 exists.

---

## 5. Booking state machine

```mermaid
stateDiagram-v2
    [*] --> DRAFT : admin creates draft
    [*] --> PENDING_PAYMENT : instant checkout

    DRAFT --> PENDING_PAYMENT : submit for payment
    DRAFT --> CANCELLED : discarded

    PENDING_PAYMENT --> PAYMENT_UNDER_REVIEW : proof submitted / gateway pending
    PENDING_PAYMENT --> CONFIRMED : payment auto-verified
    PENDING_PAYMENT --> EXPIRED : payment window elapsed
    PENDING_PAYMENT --> CANCELLED : customer or staff cancels
    PENDING_PAYMENT --> FAILED : terminal payment failure / capacity lost

    PAYMENT_UNDER_REVIEW --> CONFIRMED : finance verifies
    PAYMENT_UNDER_REVIEW --> PENDING_PAYMENT : proof rejected (retry allowed)
    PAYMENT_UNDER_REVIEW --> EXPIRED : window elapsed
    PAYMENT_UNDER_REVIEW --> CANCELLED : customer or staff cancels

    CONFIRMED --> IN_PROGRESS : departure date reached
    CONFIRMED --> CANCELLED : cancellation approved
    IN_PROGRESS --> COMPLETED : return date passed
    IN_PROGRESS --> CANCELLED : force majeure / operator cancellation

    COMPLETED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
    FAILED --> [*]
```

### 5.1 Transition matrix

| From | To | Actor | Guard | Side effects |
|---|---|---|---|---|
| `DRAFT` | `PENDING_PAYMENT` | Staff | traveller counts valid; capacity reserved | hold, snapshot |
| `DRAFT` | `CANCELLED` | Staff | — | release hold if any |
| `PENDING_PAYMENT` | `PAYMENT_UNDER_REVIEW` | Customer/Staff | a `Payment` exists with `UNDER_REVIEW` | notify finance |
| `PENDING_PAYMENT` | `CONFIRMED` | System | `payment_status = PAID` **or** credit approved | convert hold, invoice, notify |
| `PENDING_PAYMENT` | `EXPIRED` | System | `now > expires_at` and `payment_status != PAID` | release hold, notify |
| `PENDING_PAYMENT` | `CANCELLED` | Customer/Staff | — | release hold, notify |
| `PENDING_PAYMENT` | `FAILED` | System | terminal gateway failure or capacity invalidated | release hold, notify |
| `PAYMENT_UNDER_REVIEW` | `CONFIRMED` | Finance | verified payment covers total (or credit) | convert hold, invoice |
| `PAYMENT_UNDER_REVIEW` | `PENDING_PAYMENT` | Finance | rejection reason recorded | notify customer to retry |
| `PAYMENT_UNDER_REVIEW` | `EXPIRED` | System | window elapsed | release hold |
| `PAYMENT_UNDER_REVIEW` | `CANCELLED` | Customer/Staff | — | release hold |
| `CONFIRMED` | `IN_PROGRESS` | System | `today >= departure_date` | review invitation scheduled |
| `CONFIRMED` | `CANCELLED` | Staff | cancellation record with `APPROVED` | refund workflow, release capacity |
| `IN_PROGRESS` | `COMPLETED` | System | `today > return_date` | enable review, close ledger |
| `IN_PROGRESS` | `CANCELLED` | Staff | operator cancellation reason | full refund, no penalty |

**Forbidden transitions** (raise `InvalidTransition`): any move out of a terminal state;
`CONFIRMED` without verified payment or credit; `PENDING_PAYMENT → COMPLETED`;
`EXPIRED → CONFIRMED` (a late payment must be refunded or rebooked, see §12 E-04).

### 5.2 Guard implementation shape

```python
ALLOWED = {
    ("PENDING_PAYMENT", "CONFIRMED"): {"payment_verified", "credit_approved"},
    ("PENDING_PAYMENT", "EXPIRED"):   {"payment_window_elapsed"},
    # ... one entry per row of the matrix
}

def transition(booking, to_status, *, actor, reason=None):
    guard_names = ALLOWED.get((booking.status, to_status))
    if guard_names is None:
        raise InvalidTransition(booking.status, to_status)
    for name in guard_names:
        if not GUARDS[name](booking):
            raise GuardFailed(name)
    with transaction.atomic():
        Booking.objects.select_for_update().get(pk=booking.pk)
        BookingStatusHistory.objects.create(...)
        booking.status = to_status
        booking.save(update_fields=["status", "updated_at"])
        audit.record(...)
```

Every guard is a named, individually testable function. A transition without a guard is a
review failure.

### 5.3 Hotel booking state machine (BD-01)

The hotel lifecycle differs from a package in exactly three places: arrival and departure
replace "in progress", a no-show is a real terminal state, and there is no departure date to
cancel against — cancellation counts back from **check-in**.

```mermaid
stateDiagram-v2
    [*] --> DRAFT : staff creates draft
    [*] --> PENDING_PAYMENT : hotel checkout

    DRAFT --> PENDING_PAYMENT : submit for payment
    DRAFT --> CANCELLED

    PENDING_PAYMENT --> PAYMENT_UNDER_REVIEW : proof submitted
    PENDING_PAYMENT --> CONFIRMED : payment verified
    PENDING_PAYMENT --> EXPIRED : payment window elapsed
    PENDING_PAYMENT --> CANCELLED
    PENDING_PAYMENT --> FAILED : rooms lost

    PAYMENT_UNDER_REVIEW --> CONFIRMED : finance verifies
    PAYMENT_UNDER_REVIEW --> PENDING_PAYMENT : proof rejected
    PAYMENT_UNDER_REVIEW --> EXPIRED

    CONFIRMED --> CHECKED_IN : check-in date reached
    CONFIRMED --> CANCELLED : cancellation approved
    CONFIRMED --> NO_SHOW : night audit, guest absent
    CHECKED_IN --> CHECKED_OUT : check-out date reached
    CHECKED_OUT --> COMPLETED : folio closed

    COMPLETED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
    FAILED --> [*]
    NO_SHOW --> [*]
```

| From | To | Actor | Guard | Inventory effect |
|---|---|---|---|---|
| `PENDING_PAYMENT` | `CONFIRMED` | System | `payment_verified` **or** `credit_approved` | `held → sold` per room line |
| `PENDING_PAYMENT` | `EXPIRED` | System | `payment_window_elapsed` | `held −= rooms` |
| `PENDING_PAYMENT` | `FAILED` | System | `rooms_lost` (a night became unsellable) | `held −= rooms` |
| `CONFIRMED` | `CHECKED_IN` | Staff/System | `product_type_is("HOTEL")` and `today >= check_in` | none |
| `CONFIRMED` | `NO_SHOW` | Staff | `product_type_is("HOTEL")`, `today > check_in`, no check-in recorded, **and** the hotel's no-show policy was applied | `sold −= rooms` (nights consumed, not resold) |
| `CHECKED_IN` | `CHECKED_OUT` | Staff/System | `today >= check_out` | none |
| `CHECKED_OUT` | `COMPLETED` | System | folio closed, invoice issued | none |
| `CONFIRMED` | `CANCELLED` | Staff | `cancellation_approved` | `sold −= rooms` |

**Forbidden:** `CONFIRMED → CHECKED_IN` when `check_in` is in the future (early check-in is a
front-desk courtesy, not a system state); `NO_SHOW` on a refundable rate before the hotel's
no-show deadline; `CHECKED_IN → CANCELLED` (a guest already in the room is a folio adjustment,
not a cancellation); and any hotel state on a `PACKAGE` booking.

**Partial stays.** A guest who leaves early or extends is handled as an **amendment**: the
affected `BookingRoom` is cancelled and rebooked, producing a new snapshot and an inventory
delta. The original room line is never edited, so the folio and the invoice always reconcile.

---

## 6. Capacity reservation and release

| Event | Capacity effect |
|---|---|
| Booking created (`PENDING_PAYMENT`) | `held_count += pax` |
| Payment verified → `CONFIRMED` | `held_count −= pax`, `booked_count += pax` |
| Booking expired / cancelled / failed | `held_count −= pax` |
| Confirmed booking cancelled | `booked_count −= pax` |
| Hold TTL elapsed (sweep) | `held_count −= pax` |

All four operations run inside `transaction.atomic()` with
`select_for_update()` on the `PackageAvailability` row, and are **idempotent**: releasing an
already-released hold is a no-op recorded in the log, not an error.

### 6.1 Hotel room capacity

Rooms are reserved against `RoomInventoryDay` rows, not against a departure. The effect table
is in `PACKAGE_ENGINE.md` §9.6; the booking-side obligations are:

| Event | Room ledger effect |
|---|---|
| Hotel booking created (`PENDING_PAYMENT`) | `held_rooms += rooms` on every night of the stay |
| Payment verified → `CONFIRMED` | `held_rooms −= rooms`, `sold_rooms += rooms` |
| Booking expired / failed | `held_rooms −= rooms` |
| Confirmed booking cancelled before check-in | `sold_rooms −= rooms` |
| `NO_SHOW` | `sold_rooms −= rooms`; the nights are consumed and not resold |
| Early departure / amendment | Rebook the affected nights; never edit the original reservation |

Every one of these runs in a single transaction that locks **all nights of the stay** (ordered
by `stay_date`) before writing, and writes exactly one `BookingStatusHistory` row. A booking
that spans five nights is one logical lock acquisition, not five independent ones — otherwise a
concurrent booking can take four nights and leave the fifth stranded.

---

## 7. Payment verification — the hard rule

> **An unverified payment must never confirm a paid booking.**

### 7.1 What counts as verified

| Evidence | Verified by | Recorded as |
|---|---|---|
| Gateway callback with valid signature, matching amount/currency/reference | `payments.handle_webhook` (automatic) | `Payment.VERIFIED`, `verified_at`, `gateway_transaction_id` |
| Gateway status poll confirming success | `payments.reconcile_pending_payments` (Celery) | same |
| Bank transfer / deposit slip reviewed by finance | `payments.verify_manual` (human) | `Payment.VERIFIED`, `verified_by_id` |
| Cash at office | `payments.verify_manual` with `CASH` provider | same |
| Approved credit sale | `partners.reserve_credit` + `bookings.confirm` | `settlement_type = CREDIT`, ledger charge |

### 7.2 What does not count

- A customer claim of payment ("I have sent it").
- A screenshot without a matching bank reference.
- A gateway "pending"/"processing" status.
- A signature that failed verification.
- A payment whose amount or currency differs from the booking.

### 7.3 Enforcement

1. `bookings.confirm()` calls `payments.is_verified_for(booking)`; it does not read a flag set
   by the UI.
2. `is_verified_for` requires `Σ Payment(VERIFIED, INBOUND) >= Booking.total_amount` in the
   booking currency, unless `settlement_type = CREDIT`.
3. Admin has **no** "mark as paid" checkbox. Finance performs `verify_manual`, which creates
   a `Payment` row, requires a proof file for bank transfers, and writes an `AuditEvent`
   with `is_sensitive = True`.
4. The confirmation guard is covered by an explicit negative test: a booking with a
   `PENDING` payment cannot reach `CONFIRMED` through any code path
   (`TESTING_STRATEGY.md` §6.2).

### 7.4 Partial payment

If `0 < paid < total`, `payment_status = PARTIALLY_PAID` and the booking stays
`PENDING_PAYMENT` (or moves to `PAYMENT_UNDER_REVIEW` for finance review). Confirmation
requires either the full amount or an explicit finance override
(`bookings.confirm(allow_partial=True, actor=<finance>)`), which is audited and only
permitted for roles holding `bookings.override_payment_guard`.

---

## 8. Expiry and timers

| Timer | Default | Scope | Action on expiry |
|---|---|---|---|
| Hold TTL | 20 min | `AvailabilityHold.expires_at` | Release capacity; booking → `EXPIRED` if still `PENDING_PAYMENT` |
| Payment window | 24 h | `Booking.expires_at` | Booking → `EXPIRED`; notify customer |
| Quote validity | 7 days | `Quote.valid_until` | Quote → `EXPIRED`; request → `EXPIRED` if no other open quote |
| Quote request stale | 30 days | `QuoteRequest.created_at` | Request → `EXPIRED`; notify |
| Payment reconciliation | hourly | `Payment.PENDING` older than 30 min | Poll provider; resolve or flag |
| Departure reminder | T-7, T-2 | `CONFIRMED` bookings | Send reminder + documents |

All timers are enforced **server-side by scheduled tasks**, never by client-side countdowns.
The UI countdown is cosmetic.

`Booking.expires_at` is set at creation: `now + payment_window_hours` (site default, or the
departure's override). A booking confirmed after `expires_at` is impossible because the guard
checks the window before confirming.

---

## 9. Concurrency

| Scenario | Risk | Control |
|---|---|---|
| Two customers book the last 2 seats | Oversell | Row lock on `PackageAvailability`; CHECK constraint as backstop |
| Double-click "Pay" | Two bookings | Idempotency key on create; unique index |
| Webhook delivered twice | Double credit | `WebhookEvent (provider, event_id)` unique; `Payment.idempotency_key` unique |
| Webhook + manual verification race | Double verification | Both paths lock the `Payment` row and no-op if already `VERIFIED` |
| Customer cancels while webhook confirms | Contradictory state | `confirm()` and `cancel()` both lock the booking; second one sees the terminal state and fails cleanly |
| Admin edits price during checkout | Charged ≠ displayed | `input_hash` comparison at payment initiation |
| Two guests book overlapping nights of the last room | Double-booking | Per-night `RoomInventoryDay` rows locked in ascending date order |
| A package departure and a walk-in book the same last room | Double-booking across channels | Both consume `RoomReservation` against the same ledger |
| Allotment release races with a booking | Room released while being sold | Release locks the same night rows; a consumed room is no longer `HELD` |
| Admin blocks rooms during checkout | Sold room disappears | Blocking checks `sold + held` and refuses to over-block |
| Extension of stay overlaps the next guest | Stranded arrival | Extension reserves the extra nights first, then amends; failure leaves the original intact |
| Two staff verify the same proof | Duplicate ledger entries | Payment row lock; ledger entry written once per `payment_id` + `account` + `direction` |

**Deadlock avoidance.** Locks are always acquired in the same order:
`Booking → Payment → PackageAvailability → Agency`. Any service touching several must follow
this order; documented in the service docstring and checked in review.

---

## 10. Idempotency

| Endpoint / operation | Key | Storage |
|---|---|---|
| Create booking | Client-generated UUID in form (`idempotency_key`) | `Booking.idempotency_key` unique |
| Initiate payment | `booking_no + attempt_no` | `Payment.idempotency_key` unique |
| Webhook | `(provider_code, event_id)` | `WebhookEvent` unique |
| Verify manual payment | `payment_no + action` | Service-level check on `Payment.status` |
| Cancel booking | `booking_no + action` | Guard: already terminal → no-op |
| Accept quote | `quote public_id + action` | Guard: `ACCEPTED` → no-op |
| Refund | `payment_no + refund_request_id` | `Refund` unique per request id |

Retries return the **same result** as the original call, with `200 OK`, not an error. This is
what makes the UI safe under flaky mobile networks.

---

## 11. Cancellation, refund, reschedule

### 11.1 Cancellation

```mermaid
stateDiagram-v2
    [*] --> REQUESTED : customer or staff requests
    REQUESTED --> APPROVED : staff approves (policy applied)
    REQUESTED --> REJECTED : outside policy / non-refundable
    APPROVED --> PROCESSED : refund executed
    PROCESSED --> [*]
    REJECTED --> [*]
```

Steps:

1. Customer requests cancellation → `Cancellation` row `REQUESTED` with the frozen
   `policy_snapshot`.
2. System computes `days_before_departure`, tier, `penalty_amount`, `refund_amount`
   (`PACKAGE_ENGINE.md` §10).
3. Staff (role `BOOKING_MANAGER`+) approves or rejects with a reason.
4. On approval: booking → `CANCELLED`, capacity released, `payment_status = REFUND_PENDING`.
5. Finance processes the refund (gateway refund or manual bank transfer), `Refund` →
   `COMPLETED`, `payment_status` → `REFUNDED`/`PARTIALLY_REFUNDED`, ledger updated.
6. Invoice gets a credit note (`Invoice.status = CREDITED`, linked `credited_by_invoice_id`).

**Operator cancellation** (`reason_code = OPERATOR_CANCELLED`) skips penalties: full refund
of all verified payments, including service fee.

### 11.2 Refund rules

| Rule | Detail |
|---|---|
| RF-01 | Refunds are always against a specific `Payment`; never a free-floating amount |
| RF-02 | `Σ completed refunds ≤ payment.amount` |
| RF-03 | Refund currency and FX rate are the original payment's — never re-converted |
| RF-04 | Gateway refunds require a gateway refund id; manual refunds require a bank reference and proof |
| RF-05 | A refund never mutates the booking's `total_amount`; it changes `amount_refunded` |
| RF-06 | Refund approval requires `FINANCE_MANAGER` (or `ADMIN`) |

### 11.3 Hotel cancellation (BD-01)

Hotel cancellation counts back from **check-in**, not departure, and the penalty tiers are
resolved from the room rate's policy (falling back to the hotel default):

```
penalty_base = Σ nightly room amounts + extra beds + child supplements   # excludes tax and fee
penalty      = tier.penalty_amount(penalty_base)     # PERCENT | FLAT | NIGHTS | FULL
tax_refund   = tax × (1 − penalty / penalty_base)
refund       = amount_paid − penalty − service_fee − (tax − tax_refund)
```

| Tier shape | Meaning for a hotel |
|---|---|
| `NIGHTS` | Penalty equals N nights at the booked nightly rate — the common hotel form |
| `PERCENT` | Percentage of the stay value |
| `FULL` | Non-refundable rate; no refund after the free window |

`NIGHTS` penalties are why the nightly snapshot exists: a "2 nights" penalty on a stay that
spans two different rates must charge the **actual** two nights, not an average.

**No-show** is not a cancellation. The booking ends `NO_SHOW`, the first night (or the full
stay, per policy) is charged, and finance may refund the remainder at its discretion. A no-show
is never converted into `CANCELLED`, because the hotel's own reporting depends on the
distinction.

### 11.4 Reschedule (date change) — Phase 05

Modelled as **cancel + rebook** internally (new booking, new snapshot, new availability),
linked by `Booking.rescheduled_from_id`. This preserves financial history instead of
mutating dates on a paid booking. Difference in price is charged or refunded through the
normal payment/refund path.

---

## 12. Edge case catalogue

Every case below must have a test. They are the situations that produce support tickets and
disputes.

| ID | Case | Required behaviour |
|---|---|---|
| E-01 | Customer double-submits checkout | Second request returns the first booking (idempotency key), no duplicate hold |
| E-02 | Price changed between preview and payment | `PRICE_CHANGED`; customer re-confirms; no charge at the old price |
| E-03 | Coupon expires mid-checkout | Booking created without the coupon discount, customer informed before payment |
| E-04 | Payment succeeds after booking `EXPIRED` | Booking stays `EXPIRED`; payment is flagged `LATE_PAYMENT`; finance refunds or rebooks with the same snapshot |
| E-05 | Payment succeeds but capacity was lost | `FAILED`; automatic full refund; ops notified |
| E-06 | Webhook arrives before the redirect returns | Booking confirms from the webhook alone; the redirect page shows the confirmed state |
| E-07 | Gateway sends a duplicate webhook | Deduped by `event_id`; second is `IGNORED` |
| E-08 | Customer pays a different amount | `AMOUNT_MISMATCH`; payment `REJECTED`; no confirmation |
| E-09 | Manual proof is a forged screenshot | Finance rejects; `LoginAttempt`-style fraud signal recorded; booking expires |
| E-10 | Agency exceeds credit limit | Conversion blocked with `CREDIT_LIMIT_EXCEEDED`; agency must prepay |
| E-11 | Agency member deactivated mid-booking | Booking remains valid; subsequent actions require another active member |
| E-12 | Departure cancelled for min-pax | All bookings `CANCELLED` with `OPERATOR_CANCELLED`; full refunds; notifications |
| E-13 | Blackout date added after hold | Hold honored if created before the blackout; new holds blocked |
| E-14 | Traveller count changed after booking | Requires cancellation + rebook (or admin adjustment with new snapshot); pax counts on travellers must always match |
| E-15 | Passport expires before travel | Validation warning at booking, hard block at T-7 reminder |
| E-16 | Customer requests cancellation 2 hours before departure | 100% penalty tier; refund only taxes if jurisdiction allows |
| E-17 | Quote accepted twice concurrently | First wins; second gets `QUOTE_ALREADY_ACCEPTED` |
| E-18 | Quote accepted after validity | Blocked; staff may issue a new revision |
| E-19 | Staff edits a package that has future confirmed bookings | Allowed (new version); existing bookings keep their version and snapshot |
| E-20 | Redis/Celery down at confirmation | Booking confirms; outbox rows remain `PENDING` and are delivered when workers return |
| E-21 | Database deadlock during concurrent booking | Transaction retried up to 3 times with jitter, then surfaced as a retryable error |
| E-22 | Refund fails at gateway | `Refund.FAILED` with reason; finance retries or refunds manually; booking stays `CANCELLED` |
| E-23 | Customer pays in USD, refunds in BDT | Refund is in USD at the original rate (RF-03) |
| E-24 | Admin creates a booking manually | `booking_type = MANUAL`, `source = ADMIN`; same guards apply; payment may be `CASH` |
| E-25 | Two agencies book the same departure | Independent bookings; isolation enforced; capacity shared (correct) |
| E-26 | Two guests book the last room for overlapping nights | Second attempt locks the same night rows and fails with `ROOM_SOLD_OUT`; no partial stay is ever sold |
| E-27 | Room rate changes between search and payment | `PRICE_CHANGED` from the nightly hash; the guest re-confirms; the old rate is never charged |
| E-28 | Stay spans a season boundary | Every night is priced by its own rate and listed separately; the total is the sum of rounded nights |
| E-29 | Guest requests an extra bed after booking | Amendment: new `BookingRoom` line, extra-bed rate applied per night, inventory unchanged; price difference charged |
| E-30 | Hotel cancels the reservation (overbooking by the property) | Ops records `OPERATOR_CANCELLED`, 100% refund, `sold_rooms` restored, and an incident note; the guest is offered a substitute at no extra cost |
| E-31 | Child turns 12 between booking and check-in | Age is fixed at booking from the date of birth; the property may charge the difference at check-in, recorded as a folio adjustment, never a silent re-price |
| E-32 | Allotment released while a package booking is mid-checkout | The booking's own rooms are already `HELD` as `PACKAGE_BOOKING`; only unconsumed allotment is released |
| E-33 | Guest checks out early | Remaining nights are released to `sold_rooms −= nights` only if the rate permits; otherwise the folio stands |
| E-34 | Agency books a hotel for a client who cancels directly with the hotel | Agency-initiated cancellation only; the hotel cannot mutate an Atlas booking, and any direct arrangement is reconciled by finance |

---

## 13. Documents and notifications

| Event | Email | SMS | Documents | Recipients |
|---|---|---|---|---|
| Booking created | Acknowledgement + pay link | — | — | Customer, agency (if B2B) |
| Proof received | "Under review" | — | — | Customer |
| Payment verified | Confirmation | Yes | Invoice PDF, voucher PDF | Customer, agency, ops |
| Payment rejected | Retry link + reason | Yes | — | Customer |
| Booking expiring (T-2h) | Reminder | Yes | — | Customer |
| Booking expired | Expired notice | — | — | Customer |
| Quote request received | Acknowledgement | — | — | Customer, ops |
| Quote sent | Offer + validity | Yes | Quote PDF | Customer, agency |
| Quote expiring (T-1d) | Reminder | — | — | Customer |
| Cancellation requested | Acknowledgement | — | — | Customer, ops |
| Cancellation approved | Confirmation + refund expectation | Yes | Credit note | Customer, finance |
| Refund completed | Refund confirmation | Yes | — | Customer |
| Departure T-7 / T-2 | Reminder + documents | Yes | Voucher re-attached | Customer |
| Hotel booking confirmed | Confirmation + check-in instructions | Yes | Hotel voucher PDF, invoice | Customer, agency, hotel ops |
| Hotel check-in tomorrow | Arrival reminder with address and times | Yes | — | Customer |
| Hotel no-show recorded | No-show notice with charge explanation | — | Updated invoice | Customer, finance |
| Post-travel | Review invitation | — | — | Customer |

All templates exist in `en` and `bn`. Every notification is written to the outbox in the same
transaction as the state change; delivery is retried with backoff.

---

## 14. Operational queues and SLAs

| Queue | Contents | Owner role | SLA |
|---|---|---|---|
| Unassigned quote requests | `NEW` | `BOOKING_MANAGER` | First response 4 business hours |
| Quotes awaiting customer | `OFFER_SENT` | — | Follow-up at T-2 days |
| Payments under review | `PAYMENT_UNDER_REVIEW` | `FINANCE_MANAGER` | Verify within 2 business hours |
| Bookings expiring today | `PENDING_PAYMENT` with `expires_at < today+1` | `BOOKING_MANAGER` | Contact customer |
| Cancellations pending | `REQUESTED` | `BOOKING_MANAGER` | Approve/reject within 24 h |
| Refunds pending | `APPROVED` | `FINANCE_MANAGER` | Process within 3 business days |
| Departures below min-pax | `T-14` | `PACKAGE_MANAGER` | Decide operate/cancel |
| Departures in 7 days | `CONFIRMED` | `BOOKING_MANAGER` | Confirm supplier bookings |

Each queue is a filtered admin list with bulk actions and a dashboard counter
(`UI_UX_SPECIFICATION.md` §9.2).

---

## 15. Required test matrix

Minimum cases that must exist before the booking module is considered complete
(`TESTING_STRATEGY.md` §6):

| # | Test | Type |
|---|---|---|
| T-01 | Happy path instant booking: hold → pay → confirm → invoice | integration |
| T-02 | Concurrency: N parallel reservations on capacity N → exactly N succeed | concurrency |
| T-03 | Unverified payment cannot confirm (direct service call) | negative |
| T-04 | Duplicate webhook is idempotent | idempotency |
| T-05 | Price change between preview and payment is rejected | negative |
| T-06 | Expiry sweep releases capacity and marks booking `EXPIRED` | scheduled task |
| T-07 | Quote → revision → accept → convert → confirm | integration |
| T-08 | Concurrent quote acceptance yields one winner | concurrency |
| T-09 | Cancellation penalty per tier matches the policy table | unit (parametrized) |
| T-10 | Refund cannot exceed payment amount | invariant |
| T-11 | Cross-agency booking access is denied (404/403) | security |
| T-12 | Booking status transition matrix — every forbidden pair raises | unit (exhaustive) |
| T-13 | Amount/currency mismatch in webhook is rejected | negative |
| T-14 | Late payment after expiry follows E-04 | integration |
| T-15 | Snapshot renders booking after package is archived and re-priced | regression |
| T-16 | Hotel happy path: search → select room → hold → pay → confirm → voucher | integration |
| T-17 | N parallel bookings for the last room on overlapping nights → exactly one succeeds | concurrency |
| T-18 | Stay spanning two seasons prices every night from its own rate | unit |
| T-19 | Allotment release returns unconsumed rooms and blocks nothing that is sold | scheduled task |
| T-20 | Package booking consumes the departure's allotment before general inventory | integration |
| T-21 | Hotel cancellation with a `NIGHTS` penalty charges the actual nights, not an average | unit (parametrized) |
| T-22 | `NO_SHOW` consumes the nights and cannot be reached on a `PACKAGE` booking | unit (exhaustive) |
| T-23 | Room counter drift is detected by reconciliation and never silently repaired | scheduled task |

---

## 16. Out of scope for this workflow

- Flight ticket issuance and PNR management (Atlas records a transport line, not a ticket).
- Visa application processing (only a `DOCUMENT_REQUIRED` term and an add-on).
- Supplier-side confirmation automation (manual/contractual, A-01).
- Instalment plans (C priority, Phase 06+).
- Multi-currency settlement netting between agencies (Phase 07).

---

## 17. Hold and payment lifecycle (Revision 1.2, normative)

§8 of this document described a 20-minute inventory hold and a 24-hour payment window as
separate timers. That is **superseded**. The authoritative model is
[REVISION_1.2_RESOLUTIONS.md](REVISION_1.2_RESOLUTIONS.md) §2:

- one `InventoryHold` (`kind = CHECKOUT | BOOKING`) owns every `RoomReservation`;
- checkout hold 20 min, booking payment window 24 h from booking creation;
- payment initiation extends once per attempt, bounded and audited (HL-05);
- confirmation requires a live hold inside the locking transaction (HL-07);
- a successful payment against a released hold becomes `PAYMENT_RECEIVED_UNFULFILLED` with an
  automatic full refund (HL-12);
- duplicate callbacks are gated by `PaymentEvent(gateway, event_id)` (HL-10, HL-11).

Custom-quote conversion (Flow B step 9) follows
[REVISION_1.2_RESOLUTIONS.md](REVISION_1.2_RESOLUTIONS.md) §4: `is_custom=1`,
`package_version=NULL`, `quote_id` set, immutable `CustomPackageSnapshot`.

Money on a booking follows §5 (ledger), and its documents follow §6 (multi-document set).


---

## Appendix Q. Quote conversion and verification (remediation, 2026-11-30)

### Q.1 Atomic acceptance
`apps.quotes.services.accept_and_convert_quote(quote, ...)` is the only supported
quote→booking path:

1. `SELECT … FOR UPDATE` on the quote row.
2. Return the existing booking if one exists (idempotent retry).
3. Re-check accepted/expired state **after** the lock is held.
4. Mark the quote and request accepted.
5. Create the booking, custom snapshot, price snapshot, booking hold and audit
   row in the same transaction; any failure rolls all of it back.

`Booking.quote` is a `OneToOneField`, so the database independently rejects a
second booking for the same quote. Exactly one conversion is recorded and no
duplicate invoice or inventory consumption can occur (invoices are only issued at
confirmation, which is separately idempotent).

### Q.2 Verification gate
`assert_email_verified(customer)` runs inside `create_hotel_booking`,
`create_package_booking` and quote conversion. An unverified customer receives a
validation error before any hold or inventory reservation is created. Staff and
agency accounts are seeded verified; the switch is
`EMAIL_VERIFICATION_ENFORCED` (default true).

### Q.3 Unpublished products
`create_package_booking` rejects a version whose status is not PUBLISHED, and the
storefront can only reach a package whose package and current version are both
published. Archived versions disappear from the catalogue immediately while their
historical bookings remain intact.
