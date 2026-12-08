# Business Rule Preservation Report

**Document:** 06/10 of the Master Reconciliation set
**Date:** 2026-12-08

---

## 1. The package-led model is intact

Atlas still sells travel **packages as the primary product**, with hotels
available as a preserved standalone path. No flight-only or hotel-first
marketplace was introduced, and no new inventory authority was added.

* Packages own versions, itineraries, components, departures, cost sheets and pricing.
* Hotels keep their own pages, booking and front-desk lifecycle.
* Activities/transport remain package components/add-ons (`apps/experiences`,
  `apps/transport`); there is no standalone activities marketplace.

## 2. Booking modes

| Rule | State | Evidence |
|---|---|---|
| SCHEDULED + priced + available ⇒ instant booking allowed | preserved | `PackageDeparture.is_bookable` |
| ON_REQUEST ⇒ enquiry-only | preserved at the service layer | `payments/services.start_payment` raises `DepartureOnRequest` |
| ON_REQUEST never creates a hold/seat/room or a price hash | preserved | `test_on_request_gate.py` asserts no booking/room/reservation/hold/payment rows and unchanged `held_seats` |
| Payment cannot start on a pending ON_REQUEST booking | preserved | guard at `payments/services.py:73-77`; test passes |
| Existing bookings are never mutated by the rule | preserved | `test_on_request_gate.py` OD-02 cases |
| Customer/agency/price APIs reject ON_REQUEST instant purchase | preserved | API tests in `test_on_request_gate.py` |
| UI still offers "Pay now" for a pending ON_REQUEST booking | **known gap, approval-gated** | doc 05 §3 |

**No part of PRE-2A-01 was weakened.** This pass did not touch
`payments/services.py`, `core/exceptions.py`, the booking API or the price API.

## 3. Pricing and availability

Unchanged by this pass:

* Admin-published package pricing/availability remain authoritative.
* Sales window, booking cutoff, minimum notice, max party size, stop-booking and
  published departures are enforced where they were.
* Package-owned capacity and agency allotment boundaries are untouched.
* No GDS/airline/channel-manager integration was added; supplier confirmation
  remains internal.
* SW-13a's protection (no price, no Book CTA, no JSON-LD `Offer` without a valid
  price) remains in place and its tests pass.

## 4. Approved policies preserved

| Policy | State |
|---|---|
| Package-first My Trips | preserved (`bookings:my_bookings`) |
| Package accommodation/component reviews | not implemented (WP06.2b / approval) |
| Activities as package components | preserved |
| Internal vendor/cost records | preserved (`pricing.PriceSnapshot`, cost sheets) |
| Asia/Dhaka business-date boundaries | preserved (`core/business_time.py`, `test_business_time.py`) |
| Existing API contracts | preserved — no serializer, route, field or status changed |
| Booking state machine | preserved (`transitions.py`, `test_booking_transitions.py`) |
| Payment/financial safeguards | preserved (webhook signature, idempotency, allocations, ledger immutability) |

## 5. Money and financial integrity

* Nothing in this pass writes to any money field, ledger entry, invoice, refund or
  price snapshot.
* The credit ledger remains append-only (manager refuses `update`/`delete`).
* Booking totals, tax, fees and currency handling are untouched.
* No existing booking was modified, cancelled or refunded.

## 6. Data-safety review of this pass

| Change | Data risk | Mitigation |
|---|---|---|
| Lazy `PackageType` labels | none | values are the same strings; `makemigrations --check` reports no changes; labels are presentation only |
| `accounts/services.py` email link | none | only the host in the outgoing URL changes; token generation unchanged |
| `notifications/views.py` message | none | adds a flash message; a shadowed `_` loop variable was renamed (`_channel_label`) so `gettext` is not clobbered |
| `bookings/pay.html` heading | none | display-only conditional |
| `accounts/views.py` MFA redirect | none | only when `session[MFA_SESSION_KEY] == user.pk`; never bypasses the factor |
| `agencies` KYC portal | writes only via `submit_kyc` | service retains validation, private storage, duplicate-bytes refusal, one-open-submission rule and audit |
| Autocomplete front end | none | reads the existing public endpoint |

## 7. Verdict

Every approved business rule, financial safeguard, permission boundary, API
contract and accepted behaviour was preserved. The only behavioural additions are
the seven authorized remediations and the KYC portal, each of which uses an
existing service or endpoint.
