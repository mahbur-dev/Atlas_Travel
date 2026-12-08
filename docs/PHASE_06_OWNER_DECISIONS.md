# Phase 06 — Owner Decisions

**Document ID:** DEC-06-001
**Date:** 2026-12-05
**Status:** A-06-1, A-06-6, A-06-7 and A-06-8..A-06-15 APPROVED; A-06-2..A-06-5 remain PENDING; A-06-3 re-evaluated under the package-led model; **OD-04 and OD-05 APPROVED 2026-12-06 (PRE-2A-04)**; **OD-01, OD-02 and OD-06 APPROVED 2026-12-07 (PRE-2A-01)**; **A-06-16 and A-06-17 APPROVED 2026-12-08 (SW-13/SW-08 pricing)**
**Baseline:** branch `freebuff/896e1c0ba7768433881cbbf3`; Phase 05 close `4cb8c5f`; WP06.1 accepted HEAD `03dc264`; reconciliation commit `2f86c5c`
**Reconciliation:** `docs/PHASE_06_BUSINESS_MODEL_RECONCILIATION.md` (REC-06-001)
**Boundary summary:** `docs/PHASE_06_OWNER_APPROVAL_BOUNDARY.md` (BOUND-06-001)

**Approval meaning:** the owner has approved future Phase 06 scope and planning
for A-06-8..A-06-15. This is **not implementation authorization**. WP06.1
remains accepted and frozen. No work package may start without its own gate.

## 1. Decision register

| ID | Decision | Status | Blocks |
|---|---|---|---|
| A-06-1 | Approve Phase 06 scope, sequence and acceptance criteria | APPROVED 2026-12-05 | All implementation |
| A-06-2 | Approve map provider strategy (or list-only abstraction) | PENDING | WP06.2a map view (if retained) |
| A-06-3 | Approve review moderation, eligibility, ownership and photo storage policy | PENDING — re-evaluated under package-led model; separate owner clarification required | WP06.3, WP06.2b |
| A-06-4 | Approve CMS approach for destination content | PENDING | WP06.7 (FAQs, CMS-managed content) |
| A-06-5 | Approve loyalty/referral financial implications | PENDING | WP06.8 |
| A-06-6 | Confirm Phase 05 closure before Phase 06 start | SATISFIED — commit `4cb8c5f` | All implementation |
| A-06-7 | WP05.7 view-level caching disposition | APPROVED — Option A (cache helpers accepted as delivered; view-level wiring is a future enhancement) | WP05.7a corrective work (if ever requested) |
| A-06-8 | Standalone hotel results in unified search: remove, relabel as package accommodation, or retain | APPROVED — package accommodation discovery | WP06.1 revision, WP06.2a |
| A-06-9 | Package-first discovery inputs and fixed party profile versus package variants | APPROVED — destination + date + adults/children/rooms | Package discovery WP, WP06.2a |
| A-06-10 | Instant Booking vs Request a Quote and `ON_REQUEST` semantics | APPROVED — Request a Quote / Admin confirmation is mandatory for `ON_REQUEST` | Booking/discovery WP, WP06.2a |
| A-06-11 | Admin sales window, cutoff, minimum notice, maximum party and stop-new-booking controls | APPROVED — all controls | Admin/discovery work |
| A-06-12 | Supplier/component confirmation versus Admin-published availability | APPROVED — Admin-published availability is authoritative; supplier confirmation is internal | WP06.4, WP06.5, operations |
| A-06-13 | Re-scope WP06.2a/2b to package accommodation and component reviews | APPROVED — re-scope approved; implementation not authorised | WP06.2a, WP06.2b |
| A-06-14 | WP06.4 supplier boundary and component authority | APPROVED — internal vendor/cost records; no supplier inventory authority | WP06.4 |
| A-06-15 | WP06.5 package-first My Trips and WP06.6 activities as package components | APPROVED — package-first My Trips; activities are package inclusions/add-ons | WP06.5, WP06.6 |
| A-06-16 | 2027 price-book coverage strategy, seeder guardrail and unpriced-departure presentation | APPROVED 2026-12-08 — Option A (Admin-published 2027 books) + Option B (seeder guardrail) + unpriced-departure UI protection | WP07.4 implementation (separate authorization) |
| A-06-17 | B2B reseller net pricing basis | APPROVED 2026-12-08 — B2B net = B2C list × (1 − configured trade discount); verified discount 8.00% | WP07.5 implementation (separate authorization) |

## 2. Decision details

### A-06-1 — Overall Phase 06 scope and sequence

- Status: APPROVED 2026-12-05.
- The corrected WP06.2a/WP06.2b split is approved in principle; A-06-8..A-06-15
  now define the package-led scope.
- WP06.1 acceptance is preserved.
- Approval of the overall plan does not approve any individual work package for
  implementation.

### A-06-2 — Map provider strategy

- Status: PENDING.
- Options remain: (A) integrate a provider; (B) provider abstraction with
  list-only mode until configured; (C) defer map view.
- No live map or fake map data may be added.
- A-06-8/A-06-9 approval does not approve this decision.

### A-06-3 — Review moderation, eligibility, ownership and photo storage

- Status: PENDING OWNER DECISION.
- This decision was **re-evaluated under the approved package-led model** and is
  not approved by A-06-13.
- The owner must explicitly confirm:
  - whether reviews target packages only, or packages and their accommodation/
    component suppliers;
  - moderation policy (pre-approval versus post-publication reporting);
  - photo storage/retention and signed-link access;
  - partner response authorization level;
  - how standalone hotel reviews, if any, are treated.
- Until clarified, WP06.3 and WP06.2b remain blocked. Do not assume the earlier
  pre-moderation recommendation is approved.
- Existing review models remain empty; no review feature is implemented.

### A-06-4 — CMS/content model decision

- Status: PENDING.
- Options remain: reuse existing Destination fields; activate `apps/cms`;
  external CMS.
- Phase 06 destination content must reuse existing fields until this is approved.
- A-06-8/A-06-9 do not approve CMS work.

### A-06-5 — Loyalty/referral financial approval

- Status: PENDING.
- WP06.8 remains blocked until finance approves points liability, redemption
  accounting and referral attribution.
- No loyalty/referral implementation is authorized.

### A-06-6 — Phase 05 closure confirmation

- Status: SATISFIED at commit `4cb8c5f`.
- Phase 05 WP-05.1 to WP-05.8 are complete; WP05.7 view-level caching remains
  a documented future enhancement.

### A-06-7 — WP05.7 view-level caching disposition

- Status: APPROVED — Option A.
- Accept the delivered cache primitives and query-budget work. Public view-level
  caching is a future enhancement. Do not reopen Phase 05 or wire caching without
  a separately approved corrective WP.

### A-06-8 — Standalone hotel results

- Status: APPROVED 2026-12-05.
- Owner decision: **transform to package accommodation discovery**.
- Required interpretation:
  - package-first discovery is the primary customer-facing model;
  - hotels are discoverable as components of travel packages;
  - standalone hotels are not presented as the primary product in unified
    package discovery;
  - existing standalone hotel pages and booking workflows are preserved unless a
    separately approved change modifies them;
  - do not delete, disable or break existing hotel functionality.
- WP06.1 is accepted as delivered and is not rewritten by this decision. A
  future, separately approved WP may revise the customer-facing Hotels group in
  unified search.
- Implementation is not authorized.

### A-06-9 — Package search inputs

- Status: APPROVED 2026-12-05.
- Owner decision: **destination + date + adults/children/rooms**.
- Approved inputs:
  - destination;
  - travel date or applicable date/month;
  - number of adults;
  - number of children;
  - number of rooms where applicable.
- Required interpretation:
  - discovery returns eligible packages matching the travel requirements;
  - package-specific party and occupancy rules must be respected;
  - do not invent package variants or additional product definitions;
  - if the fixed version party profile cannot represent the approved inputs,
    record the implementation gap for a future approved WP rather than
    silently changing models.
- WP06.2a implementation is not authorized.

### A-06-10 — Instant Booking and Request a Quote

- Status: APPROVED 2026-12-05.
- Owner decision: **Request a Quote / Admin confirmation is mandatory**.
- Required interpretation:
  - preserve both Instant Booking and Request a Quote capabilities;
  - a package in `ON_REQUEST` status must not be represented as immediately
    confirmed or instant-bookable merely because seats or rooms appear available;
  - `ON_REQUEST` must enter an enquiry/confirmation workflow;
  - Admin confirmation is required before the requested package booking is
    represented as confirmed;
  - distinguish enquiry, pending confirmation, booking, payment and confirmed
    states;
  - do not make unsupported availability or confirmation promises.
- Existing booking, payment and state-machine semantics are preserved; the
  `ON_REQUEST` gap must be addressed only in a future approved WP.

### A-06-11 — Booking eligibility controls

- Status: APPROVED 2026-12-05.
- Owner decision: **all controls**.
- Required future package/departure controls:
  1. sales opening and closing window;
  2. booking cutoff;
  3. minimum advance notice;
  4. maximum party size;
  5. stop-new-booking control.
- Required interpretation:
  - Admin controls these settings;
  - package/departure eligibility is evaluated against them;
  - new bookings are refused outside the sales window, after cutoff, or when
    minimum notice or maximum party rules are not met;
  - existing confirmed bookings are not silently cancelled or altered merely
    because new bookings are stopped;
  - boundary conditions and timezone handling must be defined in future
    acceptance criteria.
- No model or admin implementation is authorized.

### A-06-12 — Availability authority

- Status: APPROVED 2026-12-05.
- Owner decision: **Admin-published availability; supplier confirmation is
  internal**.
- Required interpretation:
  - Admin-published package/departure availability is the customer-facing
    availability authority;
  - supplier/component confirmation is an internal operational workflow;
  - suppliers do not independently control customer-facing availability;
  - never claim real-time supplier availability without an approved integration
    and verified confirmation;
  - customer booking/enquiry state must remain truthful during internal
    intervention;
  - do not add airline GDS, hotel channel-manager or live supplier inventory
    integrations under this decision.

### A-06-13 — WP06.2a/2b rescope

- Status: APPROVED 2026-12-05.
- Owner decision: **approve re-scope as package accommodation and component
  reviews**.
- Required interpretation:
  - WP06.2a is re-scoped around package accommodation/component discovery and
    the Admin-managed hotel accommodation catalogue;
  - WP06.2b is re-scoped around applicable accommodation/component reviews in
    the package context;
  - the previously established review dependency on WP06.3 is preserved;
  - this approval does **not** authorize starting WP06.2a or WP06.2b;
  - A-06-3 must be separately re-evaluated and clarified under the package-led
    model; do not assume approval.

### A-06-14 — Supplier boundary

- Status: APPROVED 2026-12-05.
- Owner decision: **internal vendor/cost records; no supplier inventory
  authority**.
- Required interpretation:
  - supplier records remain internal vendor, cost and operational records;
  - Admin retains control of package components, published prices, availability
    and customer booking eligibility;
  - partner/supplier views, where applicable, remain read-only within approved
    scope;
  - suppliers do not publish inventory, change package prices, confirm customer
    bookings or control customer availability;
  - no supplier inventory or confirmation authority may be introduced.

### A-06-15 — My Trips and activities

- Status: APPROVED 2026-12-05.
- Owner decision: **package-first My Trips; activities are package components
  and add-ons**.
- Required interpretation:
  - My Trips primarily represents package bookings, itinerary, components,
    booking status and travel documents;
  - standalone hotel booking records and workflows are preserved separately
    where they already exist;
  - activities are package inclusions or optional package add-ons;
  - no independent live activity marketplace or external activity inventory
    integration is approved;
  - existing booking, voucher, invoice and payment rules are preserved.

## 3. Implementation boundary

- A-06-8..A-06-15 approve future scope and planning only.
- WP06.1 is accepted and frozen; its implementation and acceptance criteria
  are preserved.
- WP06.2a, WP06.2b and all later work remain **BLOCKED — NOT AUTHORIZED FOR
  IMPLEMENTATION**.
- No application code, model, migration, API, template, setting, dependency or
  test may change for this approval record.
- Every future work package still requires its own approved gate and executed
  acceptance evidence.

## 4. Rules

- Approval of A-06-1 does not approve any individual work package.
- Approval of A-06-8..A-06-15 defines scope; it does not approve G2..G9.
- No WP may start without its blocking decisions marked APPROVED **and** its own
  gate approved.
- WP06.8 cannot start without A-06-5.
- WP06.7 cannot start without A-06-4.
- WP06.3 and WP06.2b cannot start without A-06-3.
- No migration or application code may be created during planning or approval
  recording.

## 5. Approved WP06.2a prerequisite decisions — OD-04 and OD-05 (2026-12-06)

**Approval authority:** Project owner (owner authorization message dated
2026-12-06). No personal signature is recorded.
**Recording:** documentation only. No application code, model, migration, API,
template, setting, dependency or test was changed by recording these approvals.
**Authoritative decision register:** `docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md`
§4 (rows and detail blocks) and §11. This section acknowledges the same
approvals in the Phase 06 decision record; it does not create a second source.

### OD-04 — Reference timezone (APPROVED 2026-12-06)

Approved decision, verbatim:

1. Use a single business timezone: `Asia/Dhaka`.
2. Keep Django global `TIME_ZONE="UTC"` unchanged.
3. Keep UTC database storage and `USE_TZ=True`.
4. Implement a dedicated business-date/time helper.
5. Keep the timezone fixed in project configuration for now; do not introduce
   an Admin-editable site setting.
6. Apply the business timezone to package discovery, departure-date eligibility
   and booking-cutoff calculations.
7. Do not change unrelated date computations unless separately authorized.
8. Do not implement destination-specific timezone calculations as part of this
   decision.

### OD-05 — Date-boundary rule (APPROVED 2026-12-06)

Approved decision, verbatim:

1. Interpret "today" using the `Asia/Dhaka` business date.
2. Exact departure-date search means the departure starts on that exact
   calendar date.
3. Month filtering means departures starting within that calendar month.
4. Do not introduce flexible date windows or implicit ±N-day matching.
5. Booking-cutoff boundaries must use business midnight when the cutoff feature
   is implemented.
6. Existing bookings, quotes and departures must not be rewritten or
   retrospectively re-evaluated by this timezone decision.
7. Destination-timezone display remains a separate concern under the existing
   internationalization requirements.

**Scope boundary of these approvals.** They authorize the policy decisions only.
They do **not** authorize: a global Django timezone change; a database or
stored-timestamp conversion; destination-specific timezone implementation; an
Admin-editable timezone setting; unrelated quote-expiry, finance,
payment-reference, FX or inventory date changes; PRE-2A-01, PRE-2A-02 or
PRE-2A-03 implementation; WP06.2a implementation; a website redesign; or a
deployment.

**Approval is not implementation authorization.** PRE-2A-04 (reference timezone
and date boundaries) remains unimplemented and requires its own implementation
authorization. WP06.2a remains **NOT READY** and G2 remains **NOT AUTHORIZED**.

*(Historical note, recorded without rewriting the paragraph above: PRE-2A-04 was
subsequently implemented at `ec3d346`; see §6 for the later PRE-2A-01
approvals.)*

## 6. Approved WP06.2a prerequisite decisions — OD-01, OD-02 and OD-06 (2026-12-07)

**Approval authority:** Project owner (owner authorization message dated
2026-12-07). No personal signature is recorded.
**Recording:** documentation only. No application code, model, migration, API,
template, setting, dependency, test or database record was changed by recording
these approvals.
**Authoritative decision register:** `docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md`
§4 (rows and the approved OD-01/OD-02/OD-06 detail blocks) and §11. This section
acknowledges the same approvals in the Phase 06 decision record; it does not
create a second source.
**Recording report:** `docs/PRE_2A_01_OWNER_DECISION_RECORDING_REPORT.md`
**Implementation authorization:** NOT GRANTED. PRE-2A-01 remains unimplemented
and requires a separate subsequent implementation authorization.

### OD-01 — `ON_REQUEST` implementation boundary (APPROVED 2026-12-07)

Approved decision, verbatim:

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

**Boundary.** No new booking state, database field or migration. OD-01 option B
(`PENDING_CONFIRMATION` plus an admin enquiry queue) is rejected by item 7 and
would need its own approval. Only the full enquiry-only presentation is deferred
to WP06.2a (item 10); the existing incorrect "Book now" CTA is corrected here
(item 9).

### OD-02 — Existing pending `ON_REQUEST` bookings (APPROVED 2026-12-07)

Approved decision, verbatim:

1. Preserve all existing pending `ON_REQUEST` booking records.
2. No automatic cancellation.
3. No automatic confirmation.
4. No automatic repricing.
5. No automatic conversion into quotes.
6. Both customer and agency bookings are included in the manual review scope.
7. Existing records must not be mutated as part of PRE-2A-01.
8. Production data audit and staff review may identify affected records, but any remediation requiring record changes needs a separate explicit owner decision.

**Boundary.** Read-only preservation. A staff list/filter or a documented query
is permitted; no write path, no mutating management command, no migration.

### OD-06 — Payment guard for `ON_REQUEST` (APPROVED 2026-12-07)

Approved decision, verbatim:

1. Block `start_payment` for pending `ON_REQUEST` bookings.
2. Implement the guard at the payment-start boundary.
3. Do not redesign the payment flow.
4. Existing paid or partially processed `ON_REQUEST` bookings must be preserved for manual review.
5. No automatic refund.
6. No automatic confirmation.
7. No automatic cancellation.
8. Do not change payment behavior for unrelated booking types.

**Boundary.** One status guard in `start_payment` (and the refusal surfaced by
its existing callers). No gateway, refund, invoice or reporting redesign.

### Q8 — Scope confirmation (APPROVED 2026-12-07)

Owner scope authorization, verbatim:

- No new booking state.
- No database schema changes.
- No migration.
- No payment architecture redesign.
- No automatic mutation of existing booking records.
- No unrelated booking lifecycle changes.
- No expansion into PRE-2A-02 or PRE-2A-03.
- No WP06.2a implementation.
- PRE-2A-01 implementation requires a separate subsequent authorization.

**CTA exception, explicit.** The approved correction of the existing incorrect
"Book now" CTA is part of PRE-2A-01, as explicitly selected by the owner (OD-01
item 9).

**Scope boundary of these approvals.** They authorize the policy decisions only.
They do **not** authorize: PRE-2A-01 implementation; PRE-2A-02; PRE-2A-03;
WP06.2a; any application code, model, serializer, API, service, view, template or
setting change; any migration or database change; any data remediation; or any
deployment.

**Approval is not implementation authorization.** OD-01, OD-02 and OD-06 are
APPROVED and PRE-2A-01 is therefore **READY FOR SEPARATE IMPLEMENTATION
AUTHORIZATION**. PRE-2A-01 is **not implemented, not complete and not
authorized**. WP06.2a remains **NOT READY** and G2 remains **NOT AUTHORIZED**.
No WP may start without its blocking decisions marked APPROVED **and** its own
gate approved.

## 7. Approved pricing decisions — A-06-16 and A-06-17 (2026-12-08)

**Approval authority:** Project owner (owner authorization message dated
2026-12-08). No personal signature is recorded.
**Recording:** documentation only. No application code, model, migration, API,
template, setting, dependency, test, seed file or database record was changed by
recording these approvals.
**Authoritative detail:** `docs/ATLAS_SW13_B2C_PRICEBOOK_OWNER_DECISION.md` and
`docs/ATLAS_SW08_B2B_PRICING_OWNER_DECISION.md`. This section acknowledges the
same approvals in the Phase 06 decision record; those documents hold the full
evidence.
**Implementation authorization:** NOT GRANTED. Both decisions are policy only and
require a separate execution instruction.

### A-06-16 — 2027 price-book coverage and unpriced-departure presentation (APPROVED 2026-12-08)

Approved decision, recorded in full:

1. **Option A approved.** Admin-controlled publication of the required 2027 B2C
   and B2B PriceBooks.
2. **Option B approved.** Add a future seeder guardrail so missing future-year
   price-book coverage is detected and cannot silently recur.
3. **Unpriced-departure UI protection approved.** A departure without a valid
   published PriceBook must not display a fallback cost-sheet price, a misleading
   Book CTA or a misleading JSON-LD Offer.
4. Admin remains authoritative for published prices.
5. 2026 prices are never automatically copied into 2027.
6. No price is invented or automatically published.
7. Existing bookings, quotes, invoices and payment records must remain unchanged.
8. The implementation policy must distinguish four states: **missing price
   coverage**, **admin-published valid coverage**, **instant-booking eligibility**
   and **Request-a-Quote eligibility**.
9. A departure with no valid published price must not be presented as purchasable
   at an invented or fallback price; it may be offered through Request a Quote.

**Boundary.** Policy only. Creating the 2027 books, editing the seeder, changing
pricing services, hiding the fallback price or removing the structured-data offer
all require separate implementation authorization. The engine behaviour approved
here is the existing fail-loudly contract (`PriceBookNotFound`), not a new
fallback.

### A-06-17 — B2B reseller net pricing (APPROVED 2026-12-08)

Approved decision, recorded in full:

1. **Option A approved:** `B2B reseller net price = B2C published list price ×
   (1 − configured trade discount)`.
2. The currently verified configured trade discount is **8.00%**.
3. The discount must remain configurable through the existing approved pricing
   mechanism. It must not be hard-coded in application code.
4. Existing booking prices and financial records are preserved; historical or
   pending bookings are never repriced automatically.
5. Taxes, fees, markup calculations and unrelated pricing rules are unchanged.
6. The actual pricing engine and the documented reseller policy must be verified
   again before any implementation.

The verified examples below are **audit evidence**, not future hard-coded prices:

| Destination | B2C list | 8% trade discount | B2B net |
|---|---:|---:|---:|
| Cox's Bazar | 62,868.00 | 5,029.44 | 57,838.56 |
| Bangkok | 106,596.00 | 8,527.68 | 98,068.32 |

**Boundary.** Policy only. Changing seed data, `PackagePricing` records, the B2B
price book or any pricing code requires separate implementation authorization.

### Scope boundary of these two approvals

They authorize the business decisions and their documentation only. They do
**not** authorize: changing any PriceBook or pricing database record; publishing
2027 prices; changing seed data; changing B2B pricing code; changing templates or
UI code; changing models or migrations; repricing existing bookings; starting
unrelated work packages; or a deployment.

**SW-01 remains open.** The approvals above do not affect the `ON_REQUEST`
UI/payment journey; SW-01 stays tracked against WP06.2a and is not closed by
A-06-16 or A-06-17.
