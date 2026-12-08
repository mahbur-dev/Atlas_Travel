# PRE-2A-01 — Owner Decision Brief: `ON_REQUEST` booking boundary

**Project:** Atlas — International Travel Package Marketplace
**Work item:** PRE-2A-01 (`ON_REQUEST` instant-booking rejection), WP06.2a prerequisite
**Baseline commit:** `ec3d3465142d326e81eec4485719e8477b4faa47` (verified at preparation)
**Status:** **OD-01, OD-02 AND OD-06 APPROVED 2026-12-07 (see §2.6). PRE-2A-01 IMPLEMENTATION NOT AUTHORIZED.** The option analysis, recommendations and questions in §4–§7 are preserved as the pre-approval record.
**Date:** 2026-12-06 (owner decisions recorded 2026-12-07)
**Authorities:** `docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md` §4 and §5, `docs/PHASE_06_OWNER_DECISIONS.md` A-06-10, `docs/WP06_2A_REMEDIATION_PLAN.md` §5.1 (RC-01), `docs/BUSINESS_RULES.md` BR-AVL-06, `docs/PACKAGE_ENGINE.md` §9.4

---

## 1. Why this brief exists

The business rule is already approved: a departure with `status = ON_REQUEST`
accepts quote requests only and never instant bookings. The implementation does
the opposite. A customer or agency can book such a departure today through the
web form or either API, receive a `PENDING_PAYMENT` booking, pay for it, and end
up with a `CONFIRMED` booking for a departure that operations has not committed
to operating.

This is not a WP06.2a discovery concern. It is a booking-creation defect, and
the decision register classifies its repair as the separate prerequisite
PRE-2A-01. Three things remain open, all implementation-and-policy rather than
business-rule questions:

- **OD-01** — where and how the rejection is implemented, and what the
  prerequisite is allowed to change.
- **OD-02** — what happens to `ON_REQUEST` bookings that already exist.
- **OD-06** — whether payment can be started on such a booking.

This brief states the exact question, the options, their operational
consequences and one engineering recommendation per decision. **The
recommendations are not owner decisions and must not be implemented as such.**

---

## 2. Authoritative wording

### 2.1 The approved business rule (not reopened)

`docs/PHASE_06_OWNER_DECISIONS.md` §A-06-10 — APPROVED 2026-12-05:

> Owner decision: **Request a Quote / Admin confirmation is mandatory**.
> - preserve both Instant Booking and Request a Quote capabilities;
> - a package in `ON_REQUEST` status must not be represented as immediately
>   confirmed or instant-bookable merely because seats or rooms appear available;
> - `ON_REQUEST` must enter an enquiry/confirmation workflow;
> - Admin confirmation is required before the requested package booking is
>   represented as confirmed;
> - distinguish enquiry, pending confirmation, booking, payment and confirmed
>   states;
> - do not make unsupported availability or confirmation promises.
> - Existing booking, payment and state-machine semantics are preserved; the
>   `ON_REQUEST` gap must be addressed only in a future approved WP.

`docs/BUSINESS_RULES.md` BR-AVL-06: "`status = ON_REQUEST` departures accept
quote requests only, never instant bookings."

`docs/PACKAGE_ENGINE.md` §9.4: "`status = ON_REQUEST` accepts quote-style requests
but never instant bookings."

### 2.2 OD-01 — `ON_REQUEST` implementation boundary

Decision register §4, verbatim row **as recorded before any approval**:

| ID | Decision | Status | Recommendation | Dependencies | Implementation boundary |
|---|---|---|---|---|---|
| OD-01 | `ON_REQUEST` implementation boundary | PENDING | Do not re-approve the A-06-10 business rule. Fix the instant-booking defect in separate prerequisite PRE-2A-01; WP06.2a presents `ON_REQUEST` as enquiry-only CTA only | A-06-10 (APPROVED); PRE-2A-01; OD-02; OD-06 | No new booking state in WP06.2a; no instant booking for `ON_REQUEST`; no CTA change claiming compliance |

Register §5 (OD-01 detail), verbatim:

> The A-06-10 business rule is already approved and is **not** reopened here.
> What remains open is purely implementation and sequencing:
>
> - Whether the instant-booking defect is fixed inside WP06.2a or in a separate
>   booking-eligibility prerequisite (PRE-2A-01). Recommendation: separate
>   prerequisite.
> - Whether `start_payment` is guarded (OD-06).
> - Whether existing pending `ON_REQUEST` bookings are preserved (OD-02).
>
> WP06.2a itself may only present `ON_REQUEST` departures with an enquiry CTA
> and must not offer instant booking, must not show `Book now`, `Instant` or
> `Confirmed`, and must not describe the booking path as fixed.

### 2.3 OD-02 — Existing pending `ON_REQUEST` bookings

*Pre-approval record. OD-02 was **approved 2026-12-07**; see §2.6 for the
approved wording.*

| ID | Decision | Status | Recommendation | Dependencies | Implementation boundary |
|---|---|---|---|---|---|
| OD-02 | Existing pending `ON_REQUEST` bookings | PENDING | Preserve and manually review; no auto-cancel, no auto-confirm, no reprice | OD-01; PRE-2A-01 | Read-only preservation; no mutation of existing rows |

### 2.4 OD-06 — Payment guard for `ON_REQUEST`

*Pre-approval record. OD-06 was **approved 2026-12-07**; see §2.6 for the
approved wording.*

| ID | Decision | Status | Recommendation | Dependencies | Implementation boundary |
|---|---|---|---|---|---|
| OD-06 | Payment guard for `ON_REQUEST` | PENDING | Block `start_payment` for pending `ON_REQUEST` bookings when OD-01 chooses enquiry-only | OD-01; OD-02; PRE-2A-01 | Status guard in `start_payment` only; no payment-flow redesign |

### 2.5 What PRE-2A-01 is authorized to deliver once decided

`docs/WP06_2A_FINAL_DEPENDENCY_SEQUENCE.md` §3 exit condition, verbatim:

> `create_package_booking`, booking API and price API reject `ON_REQUEST`
> instant booking; existing bookings preserved; payment guard per OD-06

---

### 2.6 Owner decisions — approved 2026-12-07 (authoritative)

Recorded in `docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md` §4 and §11 and
acknowledged in `docs/PHASE_06_OWNER_DECISIONS.md` §6. These approved decisions
supersede the recommendations in §4–§6 below; the recommendations remain as the
pre-approval engineering record.

**OD-01 — `ON_REQUEST` implementation boundary. Status: APPROVED.**

1. PRE-2A-01 is a separate prerequisite work package.
2. Fix the existing instant-booking defect through a central service-level guard.
3. `ON_REQUEST` must not be instant-bookable.
4. `is_bookable` means **instantly bookable**, not merely having remaining capacity.
5. Rejected instant-booking attempts must return HTTP `409 Conflict`.
6. Rejections must contain a stable machine-readable error code and an appropriate quote/enquiry URL.
7. No new `PENDING_CONFIRMATION` booking state.
8. The existing business rule approved under A-06-10 is not reopened.
9. The current incorrect "Book now" CTA must also be corrected within PRE-2A-01. Do not leave a customer-facing instant-booking CTA for an `ON_REQUEST` departure.
10. WP06.2a may subsequently implement the complete enquiry-only presentation, but it must not be treated as the prerequisite for fixing the existing booking defect.

Do not create new booking states, database fields or migrations.

**OD-02 — Existing pending `ON_REQUEST` bookings. Status: APPROVED.**

1. Preserve all existing pending `ON_REQUEST` booking records.
2. No automatic cancellation.
3. No automatic confirmation.
4. No automatic repricing.
5. No automatic conversion into quotes.
6. Both customer and agency bookings are included in the manual review scope.
7. Existing records must not be mutated as part of PRE-2A-01.
8. Production data audit and staff review may identify affected records, but any remediation requiring record changes needs a separate explicit owner decision.

**OD-06 — Payment guard for `ON_REQUEST`. Status: APPROVED.**

1. Block `start_payment` for pending `ON_REQUEST` bookings.
2. Implement the guard at the payment-start boundary.
3. Do not redesign the payment flow.
4. Existing paid or partially processed `ON_REQUEST` bookings must be preserved for manual review.
5. No automatic refund.
6. No automatic confirmation.
7. No automatic cancellation.
8. Do not change payment behavior for unrelated booking types.

**Q8 — Scope. Status: APPROVED.**

- No new booking state.
- No database schema changes.
- No migration.
- No payment architecture redesign.
- No automatic mutation of existing booking records.
- No unrelated booking lifecycle changes.
- No expansion into PRE-2A-02 or PRE-2A-03.
- No WP06.2a implementation.
- PRE-2A-01 implementation requires a separate subsequent authorization.

The approved correction of the existing incorrect "Book now" CTA is part of
PRE-2A-01, as explicitly selected by the owner.

**Effect on the change set.** OD-01 item 9 removes the "CTA scope ambiguity"
recorded in `docs/PRE_2A_01_IMPLEMENTATION_READINESS.md` §10: `PRE-2A-01` now
also edits `templates/packages/detail.html` and the departure branch in
`apps/packages/views.py`. Nothing else in the scope changes.

## 3. Verified defect (evidence summary)

Full source citations are in `docs/PRE_2A_01_IMPLEMENTATION_READINESS.md` §2–§4.
In short, verified at `ec3d346`:

- `apps/bookings/services.py:312-315` rejects only `CANCELLED` and `SOLD_OUT`;
  `ON_REQUEST` proceeds to capacity, price, inventory hold, room reservation and
  a `PENDING_PAYMENT` booking.
- Five entry points reach that function or advertise that path: the web
  `book_package` view, the customer booking API, the agency booking API, the
  package price API, and the package detail page CTA.
- `PackageDeparture.is_bookable` (`apps/packages/models.py:683`) returns `True`
  for `ON_REQUEST`, and that property drives both the detail-page JSON-LD
  availability flag and the `is_bookable` field in the public departures API.
- `start_payment` (`apps/payments/services.py:50`) has no departure-status
  guard, so a pending `ON_REQUEST` booking can be paid and then confirmed by the
  payment webhook through `confirm_booking`.
- No test in `tests/` covers `ON_REQUEST` booking behaviour.

---

## 4. OD-01 — options

### Option A — One service-level guard, consistent rejection, enquiry CTA (single prerequisite)

`create_package_booking` rejects `ON_REQUEST` departures with a typed error; the
web view, both booking APIs and the price API surface it as one machine-readable
rejection carrying the quote-request route; `is_bookable` becomes
*instant-bookable only*.

- **Advantages:** one enforcement point that every caller (present and future,
  including admin scripts) inherits; no new booking state, so the transition
  matrix, payment flow, invoice and reporting are untouched; smallest change
  set; fully testable; reversible.
- **Disadvantages:** requires an API contract note — `is_bookable` narrows its
  meaning, and the departures API gains a rejection code; existing consumers
  that read `is_bookable` as "seats left" must switch to `seats_available`.
- **Business consequence:** `ON_REQUEST` can only be sold through Request a
  Quote, exactly as A-06-10 requires. Discovery keeps listing the departure with
  an enquiry CTA.
- **Data effect:** none. No migration, no row rewritten.

### Option B — New `PENDING_CONFIRMATION` booking state plus an admin enquiry action

Adds a booking state and a dedicated admin confirmation action, so that an
enquiry becomes a booking row that operations confirms.

- **Advantages:** models the enquiry as a first-class record; gives operations a
  queue.
- **Disadvantages:** touches the shared `BookingStatus` enum, the transition
  matrix, booking detail templates, emails, finance reports, and every status
  filter (including expiry); introduces a second confirmation path next to
  `confirm_booking`; far larger surface and more concurrency risk.
- **Business consequence:** stronger operational tooling, but it re-implements a
  capability `QuoteRequest`/`Quote` already provides (enquiry → designer →
  accepted quote → booking).
- **Data effect:** new status value; existing rows unaffected but any status
  filter needs review.

### Option C — Fix inside WP06.2a

- **Disadvantages:** mixes a booking-state repair into a discovery work package,
  exactly what the register's implementation boundary forbids; makes the
  discovery changeset carry payment and booking risk.
- **Verdict in the register:** not permitted ("No instant booking for
  `ON_REQUEST`" is a WP06.2a *presentation* rule only).

### Option D — Leave `ON_REQUEST` instant-bookable

- **Consequence:** contradicts the approved A-06-10 and BR-AVL-06; keeps selling
  departures operations has not committed to. The remediation plan records this
  as rejected.

### 4.1 Recommended option (engineering recommendation, not an owner decision)

**Option A**, with three specifics the owner is being asked to confirm:

1. The rejection lives in `create_package_booking` as the single chokepoint.
2. Callers return `409` with a stable code (for example `DEPARTURE_ON_REQUEST`)
   and the quote-request URL, rather than a silent `404`, so a customer is
   routed to the enquiry form instead of shown a dead end.
3. `is_bookable` is redefined as *instantly bookable* (`SCHEDULED` with seats),
   and the public API keeps `seats_available` for availability; the departure
   keeps its `ON_REQUEST` status value, so discovery can still list it with an
   enquiry CTA.

No new booking state, no payment redesign, no schema change.

---

## 5. OD-02 — options

### Option A — Preserve read-only and review manually (recommended)

Existing `ON_REQUEST` bookings are left exactly as they are: no status change,
no cancellation, no reprice, no payment taken automatically. A read-only query
(or staff filter) lists them so operations can contact each customer and convert
the booking into a quote or cancel it deliberately.

- **Advantages:** no data mutation, no refunds triggered by automation, no
  customer-facing surprise; honours "never rewrite historical rows".
- **Disadvantages:** manual work; the count is unknown until the query runs (no
  runtime audit has been performed); some rows may be `CONFIRMED` and paid.
- **Business consequence:** operations owns each decision; Atlas keeps evidence.

### Option B — Auto-cancel pending `ON_REQUEST` bookings

- **Disadvantages:** destroys customer commitments without consent; a paid
  booking would need an automatic refund path that does not exist for this case;
  violates the preserve rule.
- **Verdict:** not recommended.

### Option C — Auto-confirm them

- **Disadvantages:** makes unconfirmed departures look guaranteed; the exact
  defect being fixed, applied retroactively.
- **Verdict:** not recommended.

### Option D — Convert them to quote requests

- **Advantages:** consistent with the target flow.
- **Disadvantages:** rewrites rows, changes references customers already hold,
  and creates quote records nobody asked for; needs its own data-migration gate.
- **Verdict:** separate work package if ever wanted.

### 5.1 Recommended option (engineering recommendation, not an owner decision)

**Option A.** PRE-2A-01 ships a read-only report/filter and changes no existing
row. Any conversion to quote or cancellation is a per-booking operational
decision, recorded with its existing audit trail.

---

## 6. OD-06 — options

### Option A — Block `start_payment` for a pending booking on an `ON_REQUEST` departure (recommended)

`start_payment` refuses when the booking is `PENDING_PAYMENT` and its departure
status is `ON_REQUEST`, with the existing `ValueError`-style surfaced message
used by the pay view.

- **Advantages:** the money step is closed before the customer can pay for an
  unconfirmed departure; complements the creation guard as a second line (a
  booking created before the fix cannot be paid after it); single status check,
  no payment-flow redesign, no gateway change.
- **Disadvantages:** a customer holding such a booking must be handled
  operationally (OD-02); the refusal must read as a real explanation, not a
  generic error.
- **Business consequence:** no payment is captured for a departure the operator
  has not committed to operate — which is what makes A-06-10 meaningful.

### Option B — Allow payment, block confirmation

- **Disadvantages:** takes the customer's money and then refuses to confirm;
  creates a guaranteed refund obligation and a support burden. Not recommended.

### Option C — No guard

- **Disadvantages:** the creation guard alone leaves every pre-existing booking
  payable and confirmable through the webhook; the defect survives in the data.

### 6.1 Recommended option (engineering recommendation, not an owner decision)

**Option A**, scoped exactly as the register's implementation boundary says: a
status guard inside `start_payment`, no payment-flow redesign, no new gateway
state.

---

## 7. Precise owner questions

**Answered 2026-12-07 — see §7.1.** The questions and recommendations below are
preserved as the record of what was asked.

Answer each with a decision; the register's recommendation is shown only as
context.

**OD-01**

- **Q1.** Where is the `ON_REQUEST` rejection implemented: separate prerequisite
  PRE-2A-01 as a single `create_package_booking` guard (A), a new
  `PENDING_CONFIRMATION` booking state and admin enquiry queue (B), inside
  WP06.2a (C), or no change (D)? *(register recommendation: separate
  prerequisite)*
- **Q2.** What should a blocked attempt return — `409` with a stable code and
  the quote-request URL (recommended), or a `404` that hides the departure?
- **Q3.** Should `is_bookable` in the public departures API mean
  *instantly bookable* (recommended, with `seats_available` kept for
  availability), or keep its current seats-based meaning and add a separate
  field? This is a visible API contract change and PRE-2A-05's contract document
  would need updating either way.

**OD-02**

- **Q4.** Confirm that existing pending and confirmed `ON_REQUEST` bookings are
  preserved read-only and reviewed manually (recommended), rather than
  auto-cancelled, auto-confirmed or converted to quotes.
- **Q5.** Should the manual review cover agency/B2B bookings as well as B2C, and
  is a read-only staff list sufficient, or is a one-off export wanted?

**OD-06**

- **Q6.** Should `start_payment` refuse a pending booking whose departure is
  `ON_REQUEST` (recommended), or is payment allowed with confirmation blocked?
- **Q7.** If a pre-existing `ON_REQUEST` booking has already been paid (and may
  already be confirmed), is it covered by Q4's manual review, or does the owner
  want a distinct refund instruction?

**Scope**

- **Q8.** Confirm that PRE-2A-01 touches no other booking state, no payment
  redesign, no schema or migration, and no WP06.2a discovery presentation — the
  discovery CTA rule remains WP06.2a's own obligation.

---

### 7.1 Owner answers recorded 2026-12-07

| Q | Question (summary) | Owner answer |
|---|---|---|
| Q1 | Where is the rejection implemented? | **Separate prerequisite PRE-2A-01, one central service-level guard** (OD-01 items 1–2). Not option B, C or D; no `PENDING_CONFIRMATION` state (item 7) |
| Q2 | What does a blocked attempt return? | **HTTP `409 Conflict`** with a **stable machine-readable error code** and an **appropriate quote/enquiry URL** (items 5–6) — not a silent `404` |
| Q3 | What does `is_bookable` mean? | **Instantly bookable**, not merely having remaining capacity (item 4) |
| Q4 | Preserve existing bookings read-only? | **Yes** — preserve all existing pending records; no auto-cancel, auto-confirm, repricing or quote conversion (OD-02 items 1–5, 7) |
| Q5 | Customer and agency scope; is a read-only list enough? | **Both customer and agency bookings are in scope** (OD-02 item 6). Production data audit and staff review may identify affected records; any remediation needing record changes needs a separate explicit owner decision (item 8). A one-off export was **not** specified as a deliverable |
| Q6 | Does `start_payment` refuse? | **Yes** — block `start_payment` for pending `ON_REQUEST` bookings at the payment-start boundary (OD-06 items 1–3). Not "allow payment, block confirmation" |
| Q7 | Already-paid or partially processed bookings? | **Preserved for manual review**; **no automatic refund**, confirmation or cancellation (OD-06 items 4–7). Any refund needs its own explicit owner decision |
| Q8 | Scope confirmation | **Approved** as listed in §2.6, with the explicit exception that correcting the incorrect "Book now" CTA is **inside** PRE-2A-01 (OD-01 item 9) |

These answers authorize no implementation. PRE-2A-01 requires a separate
implementation authorization; PRE-2A-02 and PRE-2A-03 remain blocked on OD-07/08
and OD-03; WP06.2a remains **NOT AUTHORIZED**.

## 8. What approval would authorize (and what it would not)

**Would authorize:** a booking-eligibility change limited to rejecting
`ON_REQUEST` instant bookings at the service chokepoint and the entry points
that expose it, the `is_bookable` semantics decision in Q3, the optional payment
guard, a read-only review of existing rows, and the tests for all of it.

**Would not authorize:** any new booking state or status value (option B needs
its own approval), any payment-flow, gateway, refund or invoice redesign, any
schema, model, serializer-shape or migration change, any reprice or cancellation
of existing bookings, any WP06.2a discovery implementation, PRE-2A-02, PRE-2A-03
or any change to the approved A-06-10/A-06-11 rules.

---

## 9. Preserved and out of scope

The approved Asia/Dhaka business-date rules (OD-04/OD-05, implemented at
`ec3d346`) are untouched: this decision is about departure **status**, not which
date is "today". Standalone hotel booking, quote creation and quote acceptance,
supplier confirmation as an internal step, and Admin-published pricing and
availability all remain as they are.

**END OF PRE-2A-01 OWNER DECISION BRIEF — OD-01, OD-02 AND OD-06 APPROVED 2026-12-07; STOP; WAIT FOR SEPARATE IMPLEMENTATION AUTHORIZATION.**
