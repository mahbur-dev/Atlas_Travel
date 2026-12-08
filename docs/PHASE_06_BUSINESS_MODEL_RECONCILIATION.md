# Phase 06 — Package-led Business Model Reconciliation

**Document ID:** REC-06-001
**Date:** 2026-12-05
**Status:** OWNER APPROVAL RECORD — A-06-8..A-06-15 APPROVED; planning re-baselined; implementation NOT authorized
**Baseline:** branch `freebuff/896e1c0ba7768433881cbbf3`; accepted WP06.1 `03dc264`; prior reconciliation `2f86c5c`
**Scope:** reconcile Phase 06 planning and accepted WP06.1 with the owner-approved
package-led model. WP06.1 is preserved. No WP06.2a work started.

## 1a. Owner approval outcome (2026-12-05)

The owner approved all eight reconciliation decisions: **A-06-8, A-06-9,
A-06-10, A-06-11, A-06-12, A-06-13, A-06-14 and A-06-15**. Their binding
interpretations are recorded in `docs/PHASE_06_OWNER_DECISIONS.md` and repeated
with the affected findings below.

This approves **future scope and planning only**. It does not authorize
WP06.2a, WP06.2b or any other implementation. WP06.1 remains accepted and
frozen. Each future work package still requires its own gate approval and
executed acceptance evidence.

## 1. Owner-confirmed model (2026-12-05)

| Decision | Confirmed business model |
|---|---|
| Booking model | Instant Booking + Request a Quote |
| Availability and published pricing | Admin controlled |
| Primary product | Complete travel packages |
| Package components | Flight, hotel, transport, meals and activities |
| External inventory search | No live airline/GDS or hotel inventory search required for the current scope |

This model is authoritative for the reconciliation. Where the current plan or
accepted WP06.1 conflicts with it, the conflict is listed below rather than
silently changed.

## 2. Audit method and evidence

Reviewed documents: `PHASE_06_PLAN.md`, `PHASE_06_GAP_ANALYSIS.md`,
`PHASE_06_ACCEPTANCE_MATRIX.md`, `PHASE_06_DEPENDENCY_MATRIX.md`,
`PHASE_06_OWNER_DECISIONS.md`, `WP06_1_IMPLEMENTATION_REPORT.md`.

Reviewed implementation (read-only):

| Area | Evidence |
|---|---|
| Unified search includes standalone hotels | `apps/core/search.py` (`unified_hotels`, `PREVIEW_LIMIT`), `apps/core/views.py::unified_search`, `templates/core/search.html` (Hotels group and `/hotels/` view-all) |
| Package discovery inputs | `apps/packages/views.py::package_list` (q, destination, type, duration, max_price, sort); no date or traveller input |
| Package availability | `apps/packages/models.py` (`PackageDeparture` seat capacity/booked/held, status, price override); `apps/packages/services.py` (`capacity_for_mix`, `price_party`) |
| Package booking eligibility | `apps/bookings/services.py::create_package_booking` (published version; departure not CANCELLED/SOLD_OUT; capacity for mix; B2B credit) |
| Quote path | `apps/quotes/models.py` (`QuoteRequest`, `Quote`), `apps/quotes/views.py`, `apps/quotes/services.py` (`accept_and_convert_quote`) |
| Standalone hotel booking | `apps/hotels/views.py::hotel_list` (date/guest availability), `apps/bookings/views.py::create_hotel`, `apps/inventory` hold/reservation services |
| Supplier records | `apps/agencies/models.py::Supplier` (internal supplier/vendor), component costs in `apps/packages/models.py`; no supplier confirmation status |
| Activities | `apps/experiences/models.py::Activity`; package activity components `PackageActivityComponent` |
| Reviews | `apps/reviews/models.py` and `services.py` are empty |
| My Trips | `apps/bookings/views.py::my_bookings` (booking list + status filter), `BookingStatusHistory`, `Booking.itinerary_snapshot` |
| Existing commercial controls | costing/pricing, booking state machine, agency credit ledger, vouchers, invoices, payments, B2B flows |

## 3. Required reconciliation decisions

### 3.1 Standalone hotel results in customer-facing unified search

**Current:** WP06.1 renders a Hotels group in `/en/search/` and links to
`/hotels/`; hotel results are standalone properties with standalone booking.

**Conflict:** the owner confirms hotels are package components, not the primary
product.

**Approved direction (A-06-8):** transform the standalone Hotels presentation
into package accommodation discovery. Hotels are shown as components of
published packages and link to the packages that include them. The exact UI
treatment belongs to a future, separately gated WP; the binding requirements are
that standalone hotels are not the primary product, no standalone hotel rate or
“book hotel” call to action is presented as primary discovery, and existing
hotel pages/bookings remain preserved.

**Preservation:** keep `/hotels/` list/detail, room selection and standalone
hotel booking reachable for existing links, B2B and regression journeys. Those
pages are preserved workflows, not the primary discovery path.

**Alternative (Option B):** retain the Hotels group but relabel it “Stay as part
of a package”, remove standalone rates/book CTAs, and link each result to
packages using that hotel. This is less disruptive but still surfaces hotels as
a first-class search result.

**Decision A-06-8 — APPROVED:** transform to package accommodation discovery.
Hotels remain discoverable as package components, not as the primary product.
Existing `/hotels/` pages and standalone booking workflows are preserved and must
not be deleted or silently disabled. The accepted WP06.1 Hotels group is not
rewritten by this approval; a future, separately gated discovery revision may
change it.

**Implementation boundary:** not authorized.

### 3.2 Package-first destination/date/traveller discovery

**Current:** package list accepts query, destination, package type, duration,
maximum price and sort. Date and traveller inputs are not part of package list
discovery. Package detail shows available departures and prices for the
package version’s fixed party profile.

**Proposed journey:**

1. Customer chooses destination, travel date (or month), adults, children and
   rooms; optional duration/budget/package type.
2. Results show published packages with at least one departure that matches the
   date and has capacity for the requested party.
3. Each result shows duration, destinations, hotel component(s), from-price and
   the departure state (Instant Booking / On request / Sold out).
4. The package detail shows the departure calendar, per-date price and capacity,
   day-by-day itinerary, hotel/transport/meal/activity components, inclusions,
   exclusions and cancellation policy.
5. The customer selects a departure and either books instantly or submits a
   Request a Quote for a custom itinerary/party that the standard departure
   cannot serve.

**Schema/business gap:** `PackageVersion.party_adults`, `party_children` and
`party_rooms` define one fixed party profile per version; the current booking
service prices that profile (or a supplied mix) but there is no package variant
model. Date/traveller discovery must therefore either:

- **(A)** treat the version party profile as the product definition and require
  the selected travellers to match it (approved for Phase 06 by A-06-9); or
- **(B)** add package variants/occupancy options, which requires new models and
  a separately approved WP.

**Decision A-06-9 — APPROVED:** destination + date + adults/children/rooms.
Search must discover eligible packages that satisfy the selected travel
requirements and respect package party/occupancy rules. Do not invent package
variants. If the fixed version party profile cannot represent the approved
inputs, this is an **implementation gap for a future approved WP**, not a reason
to change models now.

**Implementation boundary:** not authorized; exact date/party matching logic is
PENDING TECHNICAL INVESTIGATION.

### 3.3 Admin-controlled availability, capacity, price and eligibility

**Current controls (all Admin-managed):**

- Package and version content: Admin creates versions; publishing requires
  readiness, and published content is frozen by service and MySQL triggers.
- Party profile and seat capacity: `PackageVersion.party_adults`,
  `party_children`, `party_rooms`, `seat_capacity`.
- Departures: `PackageDeparture` date, return date, seat capacity, status
  (SCHEDULED / ON_REQUEST / SOLD_OUT / CANCELLED / COMPLETED), booked/held
  seats, and optional `price_override`.
- Room inventory: `RoomType.default_inventory`, per-night inventory, stop-sell,
  blocked rooms, allotments and the hold/reservation ledger.
- Price: approved cost sheet and pricing, B2C/B2B selling prices, price-book
  rules, departure override and tax/service fee.

**Booking eligibility enforced today:** published version; departure not
CANCELLED or SOLD_OUT; `capacity_for_mix` has enough party seats and room
inventory; customer email verified; B2B credit authorised for agency bookings.
Payment confirmation drives the existing booking state machine.

**Gaps to decide, not implement now:**

- no explicit departure sales window/booking cutoff or minimum notice;
- `ON_REQUEST` currently behaves as instant bookable when seats exist, rather
  than as a quote/enquiry state;
- no explicit maximum party per booking beyond capacity;
- no Admin “stop new bookings but keep existing” state beyond SOLD_OUT/CANCELLED;
- no per-departure component confirmation state.

**Approved outcome (A-06-10/A-06-11):** Admin-published package/departure availability is the
authoritative sell signal. Use the existing fields for capacity, stop-sell and
departure state; treat any new cutoff/notice/stop-new-booking rule as a business
rule for a later approved WP, not a schema change in this reconciliation.

**Decision A-06-10 — APPROVED:** preserve Instant Booking and Request a Quote.
A package in `ON_REQUEST` status must **not** be treated as immediately
confirmed or instant-bookable just because seats/rooms appear available. It must
enter an enquiry/confirmation workflow, and Admin confirmation is required before
representing the booking as confirmed. Enquiry, pending confirmation, booking,
payment and confirmed states must be distinguishable.

**Decision A-06-11 — APPROVED:** implement all five future controls: sales
opening/closing window, booking cutoff, minimum advance notice, maximum party
size and stop-new-booking. Admin controls them. Existing confirmed bookings
must not be silently cancelled or altered when new bookings stop. Boundary
conditions and timezone handling are **PENDING TECHNICAL INVESTIGATION**.

**Implementation boundary:** not authorized. Existing booking/payment/state-
machine behaviour is preserved until a future approved WP.

### 3.4 Supplier/component confirmation versus Admin-published availability

**Current:** `Supplier` is an internal vendor/cost record used by hotels,
transport, guides, activities and restaurants. Package components store supplier
costs; there is no supplier confirmation status, supplier portal, supplier
inventory or component confirmation workflow. Admin-published departures are the
only customer-facing availability source.

**Approved outcome (A-06-12):** Admin-published package availability remains authoritative.
Supplier/component confirmation is an internal operations concern and must not be
presented as live supplier inventory. Do not add supplier confirmation to the
customer journey in Phase 06. If component confirmation becomes an operational
requirement, model it in a future approved WP as an internal status/task with
audit, not as a customer availability feed.

**Decision A-06-12 — APPROVED:** Admin-published availability is the
customer-facing authority; supplier/component confirmation is an **internal**
operational workflow. Suppliers do not control customer availability. Never
claim real-time supplier availability without an approved integration and
verified confirmation. Do not add airline GDS, hotel channel-manager or live
supplier inventory integrations. Customer booking/enquiry state must stay
truthful during any internal intervention.

**Implementation boundary:** not authorized; internal component-confirmation
mechanics remain PENDING TECHNICAL INVESTIGATION.

### 3.5 WP06.2a and WP06.2b

**Current plan:** WP06.2a is standalone hotel discovery (price range, distance,
room comparison, map abstraction); WP06.2b adds standalone hotel guest-rating
filters/breakdown after reviews.

**Conflict:** standalone hotel discovery would strengthen the non-primary
product and duplicate package accommodation.

**Approved outcome (A-06-13):**

- Re-scope **WP06.2a** to package accommodation discovery: filter/compare the
  hotel components already inside published packages (hotel, room type, meal
  plan, facilities, board, stay nights), with package-level results and no
  standalone hotel booking CTA. Existing `/hotels/` filters remain legacy.
- Re-scope **WP06.2b** to package/component review display: aggregate reviews
  for the package and its accommodation components, not a separate standalone
  hotel rating marketplace.
- Keep the dependency on WP06.3; no review-dependent filter before reviews ship.

The acceptance criteria for WP06.2a/2b are **not changed** in this audit. They
must be revised only after A-06-13 is approved.

**Decision A-06-13 — APPROVED:** WP06.2a is re-scoped to package
accommodation/component discovery and the Admin-managed accommodation
catalogue. WP06.2b is re-scoped to applicable accommodation/component reviews
in the package context. The WP06.3 review dependency is preserved.

This approval does **not** authorize starting WP06.2a or WP06.2b. A-06-3 remains
pending and must be separately re-evaluated under the package-led model.

**Implementation boundary:** BLOCKED — NOT AUTHORIZED FOR IMPLEMENTATION.

### 3.6 WP06.4 supplier operations

**Current plan:** scoped partner experience, read-first catalogue, enquiry inbox,
response metrics; explicit exclusion of a supplier platform.

**Reconciliation:** this remains compatible if “supplier operations” means Admin
management of package components and agency partner operations, not a supplier
inventory portal. Supplier records stay internal cost data. Package
hotel/transport/meal/activity/guide components are created and priced by Admin;
partners may see their own bookings, quotes and permitted financials.

**Approved outcome (A-06-14):** preserve WP06.4 read-only/partner scope; add an explicit
exclusion that supplier records do not receive inventory, pricing or
confirmation authority. No supplier confirmation surface in Phase 06.

**Decision A-06-14 — APPROVED:** supplier records remain internal vendor/cost
and operational records. Admin retains package components, published prices,
availability and customer eligibility. Partner/supplier views remain read-only
within approved scope. Suppliers gain no authority to publish inventory, change
package prices, confirm customer bookings or control availability. No supplier
inventory or confirmation authority may be introduced.

**Implementation boundary:** not authorized; exact read-only partner surfaces are
PENDING TECHNICAL INVESTIGATION.

### 3.7 WP06.5 My Trips and WP06.6 activities

**WP06.5:** make My Trips package-first: package itinerary and components,
departure, status timeline, vouchers/documents, payment/refund, cancellation,
and read-only component information. Preserve standalone hotel bookings in a
separate “Hotel stays” grouping for existing customers; do not mutate bookings
from planner edits. Quote requests remain a separate flow. Add component
confirmation display only after A-06-12 is decided.

**WP06.6:** activities are package components, not a standalone marketplace.
Public activity content may be informational for package detail/SEO, but
availability and booking belong to the published package/departure. Do not claim
live activity inventory or standalone activity booking unless the owner
explicitly approves a separate model.

**Decision A-06-15 — APPROVED:** My Trips is package-first (package itinerary,
components, status and travel documents). Standalone hotel booking records and
workflows are preserved separately where they exist. Activities are package
inclusions or optional package add-ons. No independent live activity marketplace
or external activity inventory integration is approved. Existing booking,
voucher, invoice and payment rules are preserved.

**Implementation boundary:** not authorized; grouping, add-on pricing and
capacity presentation are PENDING TECHNICAL INVESTIGATION.

### 3.8 Preservation of existing commercial controls

This reconciliation does not change:

- costing, cost sheets, pricing precedence, B2C/B2B prices or price snapshots;
- instant booking, quote conversion, payment, refund, invoice or voucher flows;
- booking state machine, cancellation rules or inventory holds/reservations;
- agency credit ledger, agency onboarding/KYC, B2B statements;
- authentication, permissions, CSRF, PII protection or auditing;
- any model, migration, API, template, setting or dependency.

Any future change to these areas requires its own approved WP.

## 4. Approved Phase 06 re-baseline (planning only, 2026-12-05)

A-06-8..A-06-15 are approved. The re-baseline is:

1. Revise the Phase 06 plan scope and the affected WP acceptance criteria.
2. Plan a package-first discovery work package before WP06.2a.
3. Reduce/replace standalone hotel discovery with package accommodation
   discovery.
4. Keep WP06.1 accepted implementation intact until a separately approved
   discovery revision changes its customer-facing hotel group.
5. Keep WP06.2a blocked until the separately revised plan and its own gate
   are approved.

No work package may start from this report alone. Approval of the business model
is not implementation authorization.

## 5. Owner decisions — approved (2026-12-05)

| ID | Approved decision | Status |
|---|---|---|
| A-06-8 | Standalone hotel results become package accommodation discovery; preserved hotel pages/bookings are not removed | APPROVED |
| A-06-9 | Package inputs: destination + date + adults/children/rooms; fixed party profile used unless a gap requires a future WP | APPROVED |
| A-06-10 | Instant Booking + Request a Quote; `ON_REQUEST` requires enquiry and Admin confirmation | APPROVED |
| A-06-11 | Admin sales window, cutoff, minimum notice, maximum party and stop-new-booking controls | APPROVED |
| A-06-12 | Admin-published availability is authoritative; supplier confirmation is internal | APPROVED |
| A-06-13 | WP06.2a/2b re-scope to package accommodation and component reviews | APPROVED (scope only) |
| A-06-14 | WP06.4 supplier boundary: internal vendor/cost records; no supplier inventory authority | APPROVED |
| A-06-15 | WP06.5 package-first My Trips and WP06.6 activities as package inclusions/add-ons | APPROVED |

A-06-2 (map), A-06-3 (reviews moderation/eligibility/ownership/photos),
A-06-4 (CMS) and A-06-5 (loyalty finance) remain **PENDING**. A-06-3 has
been re-evaluated under the package-led model and still needs separate owner
clarification; A-06-13 does not approve it.

## 6. Implementation boundary and stop

This is an owner-approval and planning record only:

- WP06.1 application code and acceptance are unchanged and frozen.
- WP06.2a has not started.
- No model, migration, API, template, setting or dependency was changed.
- No existing approved acceptance criterion was silently changed.
- A-06-8..A-06-15 approve future scope, not implementation.
- WP06.2a/WP06.2b remain **BLOCKED — NOT AUTHORIZED FOR
  IMPLEMENTATION** until a revised plan and their own gates are approved.
- Implementation awaits explicit approval of the next individual work package.

## 7. Concise approval record and next boundary

| Work package | Approved planning scope | Implementation status |
|---|---|---|
| WP06.1 | Accepted unified discovery/search as delivered | ACCEPTED AND FROZEN |
| WP06.2a | Package accommodation/component discovery and Admin-managed accommodation catalogue | BLOCKED — NOT AUTHORIZED; PENDING TECHNICAL INVESTIGATION for date/party matching and accommodation data |
| WP06.2b | Accommodation/component reviews in package context | BLOCKED — depends on WP06.3 and A-06-3 |
| WP06.3 | Package reviews and ratings | BLOCKED — A-06-3 remains PENDING OWNER DECISION |
| WP06.4 | Admin supplier/vendor and operational boundary; read-only partner views | SCOPE APPROVED; IMPLEMENTATION NOT AUTHORIZED; PENDING TECHNICAL INVESTIGATION for partner surfaces |
| WP06.5 | Package-first My Trips; standalone hotel records preserved separately | SCOPE APPROVED; IMPLEMENTATION NOT AUTHORIZED; PENDING TECHNICAL INVESTIGATION |
| WP06.6 | Activities as package inclusions/add-ons | SCOPE APPROVED; IMPLEMENTATION NOT AUTHORIZED; PENDING TECHNICAL INVESTIGATION |
| WP06.7 | Package/destination content and discovery | BLOCKED — A-06-4 PENDING |
| WP06.8 | Loyalty/referral | BLOCKED — A-06-5 PENDING |
| WP06.9 | Package-led analytics and reporting | PLANNED; IMPLEMENTATION NOT AUTHORIZED |

Next expected dependency sequence (subject to gate approval): WP06.1 accepted →
WP06.2a → WP06.3 → WP06.2b → WP06.4 → WP06.5 → WP06.6 → WP06.7 → WP06.9;
WP06.8 only if A-06-5 is separately approved.
