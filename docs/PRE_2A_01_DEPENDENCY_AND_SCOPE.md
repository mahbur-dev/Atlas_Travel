# PRE-2A-01 — Dependency and Scope (`ON_REQUEST` instant-booking gate)

**Project:** Atlas — International Travel Package Marketplace
**Work item:** PRE-2A-01 (WP06.2a prerequisite)
**Baseline commit:** `ec3d3465142d326e81eec4485719e8477b4faa47`
**Status:** **SCOPE DEFINITION — OD-01, OD-02 AND OD-06 APPROVED 2026-12-07; PRE-2A-01 NOT AUTHORIZED**
**Date:** 2026-12-06 (owner decisions recorded 2026-12-07)
**Companions:** [PRE_2A_01_OWNER_DECISION_BRIEF.md](PRE_2A_01_OWNER_DECISION_BRIEF.md), [PRE_2A_01_IMPLEMENTATION_READINESS.md](PRE_2A_01_IMPLEMENTATION_READINESS.md)

---

## 1. What PRE-2A-01 owns

One thing: an `ON_REQUEST` departure can never become an instant booking, and
the surfaces that advertise or price that path must agree with the rule.

| Owns | Does not own |
|---|---|
| Rejecting `ON_REQUEST` in `create_package_booking` (the single booking-creation chokepoint) | Any new booking state, status value or transition |
| Consistent rejection from the web view, customer API and partner API | The payment gateway, refunds, invoices or finance reports |
| The price API refusing to mint a booking `input_hash` for `ON_REQUEST` | Recomputing or re-pricing existing bookings |
| A `409` rejection carrying a stable machine-readable code and a quote/enquiry URL (approved OD-01 items 5–6) | A `404` that hides the departure, or any untyped `500` |
| The public `is_bookable` meaning (approved as *instantly bookable*) and its contract note | WP06.2a's full discovery presentation, filters and labels |
| Correcting the incorrect "Book now" CTA for an `ON_REQUEST` departure (approved OD-01 item 9) | The complete enquiry-only presentation, which WP06.2a may implement later (OD-01 item 10) |
| Optionally, the `start_payment` departure-status guard (OD-06) | Availability, allotment or room-count semantics (PRE-2A-02/03) |
| Optionally, a read-only review of existing `ON_REQUEST` bookings (OD-02) | Converting those bookings to quotes or cancelling them (needs its own gate) |
| Tests for all of the above | Any deployment |

### 1.1 Reference

`docs/WP06_2A_FINAL_DEPENDENCY_SEQUENCE.md` §3 exit condition: "`create_package_booking`,
booking API and price API reject `ON_REQUEST` instant booking; existing bookings
preserved; payment guard per OD-06."

---

## 2. Dependencies

| Dependency | Type | State |
|---|---|---|
| **OD-01** — implementation boundary | Owner decision | **APPROVED 2026-12-07** (register §4, §11). Satisfied — no owner decision outstanding |
| **OD-02** — existing pending `ON_REQUEST` bookings | Owner decision | **APPROVED 2026-12-07**. Satisfied — preserve read-only, customer and agency scope, manual review |
| **OD-06** — payment guard | Owner decision | **APPROVED 2026-12-07**. Satisfied — status guard in `start_payment` only |
| **Q8** — scope confirmation | Owner decision | **APPROVED 2026-12-07**. Satisfied — no new state, schema, migration, payment redesign or data mutation |
| A-06-10 business rule | Approved 2026-12-05 | Satisfied — not reopened |
| BR-AVL-06 / `PACKAGE_ENGINE.md` §9.4 | Approved rule text | Satisfied |
| PRE-2A-04 (business date) | Sibling prerequisite | **Complete** (`ec3d346`). Not a dependency; this work is about status, not dates |
| PRE-2A-05 (API contract reconciliation) | Sibling prerequisite | **Complete** (`c34df8c`). Its contract document is the place the new rejection code and `is_bookable` semantics are recorded |
| Test environment | Technical | Available — MySQL 8.0.40, full suite 557 passed / 3 skipped at baseline |

No technical investigation is outstanding: the remediation plan's `T-01..T-08`
do not apply, and the readiness assessment already verified every code path.

---

## 3. Explicit exclusions

Not in PRE-2A-01, and not to be added to it without separate authorization:

- `apps/bookings/transitions.py` matrix changes, new `BookingStatus` values, a
  `PENDING_CONFIRMATION` state (that is OD-01 option B, its own approval).
- Quote creation, quote pricing, quote expiry, quote acceptance and
  `create_quote_booking`.
- Payment gateway behaviour, capture, webhooks, refunds, credit notes, invoices.
- Standalone hotel bookings, hotel inventory, hotel stay transitions.
- Package capacity, allotment, room packaging, seat/room counters (PRE-2A-02/03).
- Asia/Dhaka business-date rules and any other date computation (PRE-2A-04).
- Discovery ordering, filtering, labels, i18n copy and CTA design (WP06.2a).
- Admin UI redesign other than the read-only review surface OD-02 may ask for.
- Models, schema, migrations — the recommended option requires none.
- Any deployment.

---

## 4. Relationship with the other prerequisites

| Item | Relationship |
|---|---|
| **PRE-2A-02** — package allotment in capacity | Both touch the booking-creation path, but disjointly: PRE-2A-01 rejects a departure **status** before capacity is computed; PRE-2A-02 changes what capacity counts. Either can land first; if both are in flight, land PRE-2A-01 first so capacity work is not built on a path that must then be closed |
| **PRE-2A-03** — requested-room handling and quote rooms | Independent of the status gate. The quote route this gate points customers to is PRE-2A-03's surface, so PRE-2A-03 may later add `QuoteRequest.rooms`; PRE-2A-01 must not depend on it |
| **PRE-2A-04** — reference timezone and date boundaries | Complete and untouched. `departure_queryset` uses the business date; this work does not change which departures are **listed**, only which can be **booked** |
| **PRE-2A-05** — API contract reconciliation | Complete. `docs/API_CONTRACTS.md` must gain the new rejection code and the narrowed `is_bookable` meaning; that is a contract update, not a re-run of PRE-2A-05 |
| **WP06.2a — discovery** | Blocked by PRE-2A-01 per the dependency matrix ("Blocks: WP06.2A-DISC if `ON_REQUEST` included"). WP06.2a owns presenting `ON_REQUEST` with an enquiry CTA; PRE-2A-01 owns making that claim true in the model, price API and booking APIs |
| **WP06.2A-BULK** | Unaffected — bulk availability equality is a read path |
| **FUTURE-2A-01** — A-06-11 booking controls | Separate future gate; booking cutoff/sales windows are not implemented here |

---

## 5. Overlap and conflict check

| Potential overlap | Resolution |
|---|---|
| `apps/packages/services.py` (PRE-2A-04 call sites) | PRE-2A-04 changed the date arguments only. This work does not touch those lines except, if Q3 says so, `is_bookable` in `models.py` |
| `apps/packages/api_views.py` (PRE-2A-05 contract) | PRE-2A-05 changed documentation and tests, not the price/availability view logic. This work adds a status check to the price view |
| `apps/bookings/services.py` | PRE-2A-04 touched only `apps/packages/*`; no booking-service collision |
| Quote flow | Shared customer journey, disjoint code. No quote file is edited |

---

## 6. Expected change set (recommended option, for sizing only)

| Area | Files |
|---|---|
| Booking service | `apps/bookings/services.py` |
| Web entry | `apps/packages/views.py` |
| Detail-page CTA (OD-01 item 9) | `templates/packages/detail.html` (+ the departure-status branch in `apps/packages/views.py`) |
| Booking APIs | `apps/bookings/api_views.py`, `apps/agencies/api_views.py` |
| Package APIs | `apps/packages/api_views.py`, `apps/packages/api_serializers.py` |
| Model property | `apps/packages/models.py` (`is_bookable`) |
| Payment (OD-06 only) | `apps/payments/services.py` |
| Docs | `docs/API_CONTRACTS.md`, `docs/API_CONTRACT_RECONCILIATION.md` |
| Tests | `tests/test_on_request_gate.py` (new) plus any adjusted expectation in existing booking/pricing tests |
| Migrations | **none** |

---

## 7. Completion conditions

1. **Satisfied 2026-12-07:** OD-01, OD-02 and OD-06 are answered and recorded in
the decision register (§4 and §11), and Q8 scope is confirmed. PRE-2A-01
implementation still requires its own separate authorization.
2. `create_package_booking`, the customer booking API, the partner booking API
   and the price API reject `ON_REQUEST` instant booking with a documented code.
3. `is_bookable` matches the Q3 answer on every surface that exposes it.
4. Existing bookings preserved according to OD-02, with no mutation.
5. If OD-06 is approved, payment cannot start for a pending `ON_REQUEST` booking.
6. Instant booking on `SCHEDULED` departures, quote acceptance and standalone
   hotel booking still pass; full suite green; no migration generated.
7. The detail page no longer renders an instant-booking CTA for an `ON_REQUEST`
   departure (OD-01 item 9); the complete enquiry-only presentation remains
   WP06.2a's obligation (OD-01 item 10).

---

## 8. What this document does not authorize

It does not authorize implementation and does not change any application code.
OD-01, OD-02 and OD-06 are APPROVED (2026-12-07) and their approved wording is
recorded in the register §4/§11; this document governs scope only. Implementation
still waits for a separate implementation authorization.

**END OF PRE-2A-01 DEPENDENCY AND SCOPE — OD-01, OD-02 AND OD-06 APPROVED 2026-12-07; IMPLEMENTATION NOT AUTHORIZED; STOP.**
