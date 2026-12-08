# Architecture & Business Decision Log

**Project:** Atlas — International Travel Package Marketplace
**Document ID:** ADR-001..044, Q-01..Q-20
**Phase:** 00 — Planning & Architecture
**Status:** Approved for implementation
**Version:** 1.2
**Last updated:** 2026-11-27
**Revision:** 1.2 — adds ADR-030…044 resolving audit items C-01…C-06 and M-01…M-06; ADR-024 amended
**Related:** all Phase 00 documents

---

## 1. How to use this log

- **ADR-xxx** — a decision already taken, with the reasoning. Changing one requires a new ADR
  that supersedes it; the old one stays.
- **Q-xx** — a decision **not yet taken**. Each has a recommended default so work can proceed,
  an owner, and the phase by which it must be resolved.
- **A-xx** — an assumption (see also `PRD.md` §10).

---

## 2. Architecture decisions

### ADR-001 — Modular monolith, not microservices

**Context.** Small team, one deployable, transactional consistency required across inventory,
booking, pricing and ledger. Traffic is read-heavy on public pages.

**Decision.** A single Django project with strict module boundaries (`ARCHITECTURE.md` §2).

**Rejected.** Microservices (operational cost without a scaling need, distributed transactions
in the money path); serverless function sprawl (poor fit for ORM-heavy domain logic).

**Consequences.** Simple operations, real transactions, easy refactoring. Extraction of
`pricing` or search remains possible later because boundaries are enforced.

---

### ADR-002 — Django + DRF for both HTML and API

**Context.** Content-heavy public site, complex admin, and a future mobile client.

**Decision.** Django templates + HTMX for the product; DRF for `/api/v1/`; one service layer
serves both.

**Rejected.** Separate SPA frontend (duplicate logic, worse SEO, higher cost); FastAPI
separate service (second runtime, second auth model, no admin).

**Consequences.** Server-rendered SEO-friendly pages, one authorization model, one place for
business rules.

---

### ADR-003 — MySQL 8.0 with InnoDB and `READ-COMMITTED`

**Context.** Confirmed stack decision. Booking correctness depends on row locking.

**Decision.** MySQL 8.0, `utf8mb4_0900_ai_ci`, InnoDB, `READ-COMMITTED`.

**Rationale.** `REPEATABLE-READ` (the MySQL default) produces stale snapshots and gap locks
that complicate capacity reasoning. `READ-COMMITTED` makes `SELECT ... FOR UPDATE` behave as
expected.

**Consequences.** Application code must not rely on repeatable reads inside a transaction.
Documented in `DATABASE_DESIGN.md` §1.1.

---

### ADR-004 — Typed component tables instead of a generic foreign key

**Context.** A package day can contain hotels, meals, transport, activities and guides.

**Decision.** Six explicit child tables (`PackageDayHotel`, `PackageDayMeal`, …) instead of one
polymorphic `PackageComponent` with `content_type`/`object_id`.

**Rejected.** `GenericForeignKey` — cannot be `PROTECT`-ed, no joins, no referential integrity
on the most financially sensitive relations.

**Consequences.** More tables and more admin inlines; full integrity and queryable relations.
Cross-model search is solved with a read-only union view for admin search only.

---

### ADR-005 — Immutable package versions with frozen price snapshots

**Context.** Administrators edit packages constantly; bookings must remain reproducible.

**Decision.** `PackageVersion` is immutable once published; bookings reference the version and
store a `PriceSnapshot` with an `input_hash`.

**Consequences.** Every edit creates a version (more rows, clean history). Historical pages
render from snapshots and never recompute.

---

### ADR-006 — Server-rendered HTML with HTMX and Alpine

**Context.** Mobile-majority, SEO-critical, small team.

**Decision.** HTML-first rendering; HTMX for partial updates; Alpine for local UI state only.

**Rejected.** React/Vue SPA (SEO and payload cost, duplicated validation); heavy jQuery-style
scripting.

**Consequences.** Small JS budget, one rendering path, progressive enhancement for free.
Interactive richness is limited to what HTMX can do — acceptable for this product.

---

### ADR-007 — Django groups as roles; no parallel Role model

**Decision.** Roles are Django `Group`s defined in code and synchronized by a management
command.

**Rejected.** A `Role` model duplicating groups — guaranteed to drift from `Permission` rows.

**Consequences.** Permissions are standard Django objects, work in admin and templates, and are
testable by generating the matrix from the registry.

---

### ADR-008 — `django-modeltranslation` for content localization

**Decision.** Translated columns (`name`, `name_bn`) via `django-modeltranslation`; UI strings
via `gettext`; language-prefixed URLs.

**Rejected.** `django-parler` (extra joins per query, heavier admin); separate translated
content tables (query complexity, duplicated relations).

**Consequences.** Simple queries and admin; the cost is a fixed set of languages, which is
acceptable (EN + BN at GA).

---

### ADR-009 — Tenant isolation by queryset scoping, not database RLS

**Decision.** Every read goes through a selector that requires an actor and derives agency
scope from `AgencyMember`. No client-supplied agency id is trusted.

**Rejected.** `django-guardian` object permissions (per-row overhead for a simple tenant
predicate); MySQL row-level security (not available as in PostgreSQL).

**Consequences.** Fast, simple, testable. The risk is a developer forgetting the selector —
mitigated by making the default manager scoped and by endpoint-level cross-tenant tests.

---

### ADR-010 — Decimal everywhere; money as strings over the API

**Decision.** `DecimalField` in the database, `Decimal` in Python, JSON **string** amounts with
an explicit currency.

**Rejected.** Floats (rounding errors), integer minor units only (painful with multi-currency
decimal places), JSON numbers (JavaScript precision).

**Consequences.** Slightly more verbose payloads; no silent cent drift.

---

### ADR-011 — MySQL full-text search at GA; external search deferred

**Context.** Search must work from day one; Bengali relevance in MySQL is weak.

**Decision.** `django-filter` + indexed queries + MySQL `FULLTEXT` with the `ngram` parser.
Log zero-result queries. Revisit with a dedicated search engine when volume justifies it.

**Rejected.** Elasticsearch/Meilisearch at launch (an extra service to run and secure before
there is traffic to justify it).

**Consequences.** Search quality is "good enough" for a curated catalogue; the limitation is
documented, measured, and has an upgrade path.

---

### ADR-012 — Celery + Redis with a transactional outbox

**Decision.** Celery for async work; Redis as broker/cache/lock; side effects triggered via
`OutboxEvent` written in the same transaction as the business change.

**Rejected.** Direct `.delay()` inside the request (loses events on rollback); database polling
without an outbox (misses events on crash).

**Consequences.** One extra table and relay task; no "confirmed but no email" incidents.

---

### ADR-013 — Django admin is a UI, never a business-logic home

**Decision.** Admin classes call services. No `save_model` business logic, no status mutation
in admin actions without a service.

**Consequences.** More service functions; admin stays replaceable and the same rules apply to
API, admin and tasks.

---

### ADR-014 — No supplier integrations; adapter seam only

**Context.** No hotel/flight/DMC API is contracted.

**Decision.** Inventory is operator-maintained. Integration points are defined as interfaces
but not implemented. No integration is assumed in any workflow.

**Consequences.** The product is honest about what it does. Adding an adapter later is additive
and does not change the domain model.

---

### ADR-015 — Manual payment verification is a first-class feature

**Decision.** `Payment` models manual and online methods identically; `PaymentProof` carries
evidence; verification is a finance action with audit.

**Rationale.** Bangladeshi travel commerce relies heavily on bank transfer and mobile wallet
proofs. Treating it as an edge case would break the business.

**Consequences.** More states in the payment lifecycle; correctness and auditability instead of
a "mark as paid" checkbox.

---

### ADR-016 — Two agency billing modes (`RESELLER`, `AGENT`)

**Decision.** Support both, selected per agency. Reseller: Atlas invoices the agency at net
rate. Agent: client pays list price, Atlas pays commission.

**Rationale.** Both models are used in the market; supporting one would exclude real partners.

**Consequences.** Two pricing paths to test; `Agency.billing_mode` drives resolution
(`PACKAGE_ENGINE.md` §6.8).

---

### ADR-017 — Quotes and bookings are separate modules

**Decision.** `quotes` owns the request/offer lifecycle; `bookings` owns fulfilment. Conversion
is an explicit service that copies the quote into a booking snapshot.

**Rejected.** One "order" table with a type flag — the two lifecycles have different states,
different actors and different expiry rules.

**Consequences.** Clear ownership; a small amount of shared pricing code, which is desirable.

---

### ADR-018 — Soft delete for catalogue, hard-forbidden delete for financial rows

**Decision.** `is_deleted` on catalogue/CMS models with identifier rewriting; `PROTECT` and no
delete permissions on bookings, payments, invoices, ledger.

**Consequences.** Slugs can be reused after deletion without breaking history; financial
records are immutable.

---

### ADR-019 — UUID public identifiers alongside integer primary keys

**Decision.** Internal `BigAutoField` PKs for joins; `public_id` UUID for anything in a URL.

**Rationale.** Prevents enumeration and id-guessing without sacrificing index efficiency.

---

### ADR-020 — `AuditEvent` as the audit source of truth

**Decision.** A custom append-only `AuditEvent` records business actions with actor, role,
before/after and request context. Django admin's built-in log is kept but is not the primary
record.

**Rejected.** `django-simple-history` alone (field history without business intent, no actor
context for non-admin paths).

**Consequences.** One audit table to query and retain; deliberate recording at service level.
`django-simple-history` may be added later for catalogue field diffs if needed.

---

### ADR-021 — Jazzmin for the admin theme, no custom admin framework

**Decision.** Django Jazzmin with minimal custom CSS and no custom JavaScript beyond its own.

**Rationale.** The admin is an internal tool; effort belongs in domain correctness.

---

### ADR-022 — No search app, no finance app

**Decision.** Search lives in `selectors` + indexes; the ledger lives in `payments` (booking
money) and `partners` (agency money).

**Rationale.** Both would be thin wrappers around existing tables, adding indirection without
ownership clarity.

---

### ADR-023 — One shared hotel and room inventory, consumed through a single reservation ledger

**Context.** Approved decision BD-01 requires hotels both inside packages and as standalone
products, with no duplicated inventory.

**Decision.** `Hotel`, `RoomType` and `RoomRate` are single catalogue rows. Availability lives in
`RoomInventoryDay` (one row per room type per night). Every consumer — standalone booking,
package departure, agency block, allotment — holds rooms through `RoomReservation`.

**Rejected.** Separate package-hotel and standalone-hotel tables (two inventories always
diverge, and the divergence surfaces as a guest with no room); a per-departure room counter
(the old model, which cannot express a three-night stay in a five-night departure).

**Consequences.** One availability algorithm, one set of concurrency tests, one calendar in
admin. ~6.6M inventory rows at year 1, which is cheap because each row is tiny and touched only
when a booking spans it. Supplier-side sync remains out of scope (ADR-014).

---

### ADR-024 — Per-night availability is authoritative; package capacity is dual-constrained

**Context.** A departure has seats *and* rooms. Selling a seat without a room is a failed
holiday.

**Decision.** A departure is sellable only when both constraints allow. Because seats are
passengers and rooms are rooms, both are normalised to **parties** first (Rev 1.2 §3):
`party_pax = adults + children`; `seat_parties = floor(seats / party_pax)`;
`room_parties = min over every hotel night of floor(sellable_rooms / party.rooms)`;
`sellable_passengers = min(seat_parties, room_parties) × party_pax`. Rooms come from the
departure's allotment when it has one, otherwise from general inventory. A departure whose
rooms cannot be secured fails with `HOTEL_UNAVAILABLE`.

**Amended in Rev 1.2.** The original wording (`min(seat_sellable, room_sellable)`) compared
incompatible units and is withdrawn (audit item C-02).

**Rejected.** Treating rooms as an operational afterthought (the previous documented
limitation), which allowed a "sellable" departure with no accommodation.

**Consequences.** Availability queries join two ledgers; the admin must maintain allotments for
high-volume departures. Substitution remains possible but is an explicit, audited action.

---

### ADR-025 — Standalone hotel bookings share the `Booking` aggregate via `product_type`

**Context.** Hotel and package bookings differ in what they sell and in three lifecycle states,
but share payments, refunds, invoices, travellers, documents and notifications — the expensive,
risky half.

**Decision.** One `Booking` table. `product_type` (`PACKAGE` | `HOTEL`) declares what was sold;
`booking_type` still declares how it was created (`INSTANT` | `QUOTE` | `MANUAL`). Hotel
bookings have `version_id = NULL`, a `hotel_id`, and one or more `BookingRoom` lines each backed
by a `RoomReservation`.

**Rejected.** A separate `HotelBooking` model (duplicated payment, refund and invoice paths,
two sets of financial invariants to keep in sync).

**Consequences.** Every financial control is written once. The price of sharing is a nullable
`version_id` and guards that check `product_type` — both enforced by CHECK constraints and
exhaustive transition tests.

---

### ADR-026 — Hotel lifecycle states live in the shared enum, guarded by product type

**Context.** A hotel stay has check-in, check-out and no-show; a package has a departure and a
return.

**Decision.** Add `CHECKED_IN`, `CHECKED_OUT` and `NO_SHOW` to `Booking.status`, reachable only
when `product_type = HOTEL`. `IN_PROGRESS` is reachable only for packages. Guards enforce this
in the service layer; the transition matrix is tested exhaustively.

**Rejected.** A second status field, or a hotel-only state machine in a separate table
(status duplication is how bookings end up in two contradictory states).

**Consequences.** One status vocabulary to report on; two documented state machines
(`BOOKING_WORKFLOW.md` §5 and §5.3).

---

### ADR-027 — Hybrid costing: automatic component aggregation with authorized, audited overrides

**Context.** Approved decision BD-02. Real packages are priced from supplier costs, but real
operators also need to correct a stale rate, add a surcharge, or set a price point.

**Decision.** A `PackageCostSheet` aggregates typed `PackageCostComponent` rows from inventory.
Authorized staff may override a component or the total, set markup, and override the selling
price. Every manual change writes an append-only `PricingOverrideLog` with previous value, new
value, actor, timestamp and a mandatory reason. Three cost figures are stored: calculated,
override delta, final approved. Margin is computed before tax and frozen onto each sale's
snapshot.

**Rejected.** Cost as a single hand-typed number (no provenance, no margin history);
auto-only costing (operators would keep a shadow spreadsheet, which is worse); overriding
without a reason field (unattributable financial changes).

**Consequences.** More tables and a real pricing workspace to build; in exchange, "why is this
package priced like this" has an answer that survives staff turnover.

---

### ADR-028 — Cost, margin and supplier rates are internal data, enforced by absence

**Context.** Cost data reveals supplier contracts. Agencies are commercial counterparties, not
staff.

**Decision.** No customer, public or agency endpoint, export or PDF contains cost or margin
fields. Serializers are allow-lists; contract tests assert the keys are absent. Access requires
`pricing.view_cost_breakdown`.

**Rejected.** Hiding the fields in templates only (one serializer change leaks them); trusting
agency contracts (unenforceable at scale).

**Consequences.** Some reporting requires a staff-only path; the confidentiality boundary is
machine-checked rather than promised.

---

### ADR-029 — `HotelFacility` is separate from `Amenity`

**Context.** "Pool" and "minibar" are different facts. Conflating them makes search filters
lie and makes hotel comparison meaningless.

**Decision.** `Amenity` is room-level (M2M with `RoomType`); `HotelFacility` is property-level
(M2M with `Hotel` through `HotelFacilityLink`), with `is_filterable` driving search facets.

**Rejected.** One `Amenity` table with a category flag (every query must remember to filter,
and one forgotten filter produces "hotel with private pool" lies).

**Consequences.** Two admin sections instead of one; correct filters and honest comparison.

---

### ADR-030 — One `InventoryHold` object owns every reservation

**Context.** Audit C-01: a 20-minute inventory hold and a 24-hour payment window existed as
unrelated timers, leaving late and duplicate payment callbacks undefined.

**Decision.** Inventory is reserved only through `InventoryHold`, in two kinds: `CHECKOUT`
(20 min, pre-booking, keyed by cart token) and `BOOKING` (24 h from booking creation). Payment
initiation extends a booking hold once per attempt up to a configured maximum and never past
the payment window. Confirmation requires an active, unexpired hold inside the locking
transaction; a successful payment against an expired hold produces
`PAYMENT_RECEIVED_UNFULFILLED` plus an automatic full refund (Rev 1.2 §2).

**Rejected.** Independent reservation expiry per row (two sources of truth, and reconciliation
can never decide which is right).

**Consequences.** One expiry job, one consistency check (Q-04), and a state the business can
actually reconcile.

---

### ADR-031 — Package capacity is computed in parties, not mixed units

**Context.** Audit C-02: `min(seat_sellable, room_sellable)` compared passengers with rooms.

**Decision.** Both constraints are normalised to parties: `party_pax = adults + children`,
`seat_parties = floor(seats / party_pax)`, `room_parties = min over every hotel night of
floor(sellable_rooms / party.rooms)`, `sellable_passengers = min(seat_parties, room_parties) ×
party_pax`. Every hotel and every occupied night participates; checkout night is excluded.

**Rejected.** Average occupancy across nights (hides the sold-out night); per-passenger
room division (produces fractional rooms).

**Consequences.** Capacity is conservative and explainable; the binding night can be named in
the UI.

---

### ADR-032 — `Booking.is_custom` discriminates custom quotes, enforced by CHECK

**Context.** Audit C-03: `version_id` was nullable in one section and required for package
bookings in another; a custom quote has no published version.

**Decision.** `Booking` carries `product_type`, `is_custom`, nullable `package_version_id` and
`quote_id`, with `ck_booking_version_consistency` enforcing exactly one coherent combination
(Rev 1.2 §4.3). Conversion writes one immutable `CustomPackageSnapshot` in the same
transaction.

**Rejected.** A synthetic "custom" `PackageVersion` per quote (pollutes the published
version catalogue and its immutability guarantees).

**Consequences.** Publishers and customs are both representable without lies; the constraint,
not the application, guarantees it.

---

### ADR-033 — Money is recorded on `Payment`, applied via `PaymentAllocation`

**Context.** Audit C-04: `amount_paid <= total_amount` made overpayment unrepresentable while
the business requires refunding overpayments.

**Decision.** `Payment` records gross verified money and is immutable; `PaymentAllocation`
applies it to a booking; `unapplied = payment.amount − Σ allocations` is the overpayment and
triggers an automatic `Refund(reason='OVERPAYMENT')`. `amount_paid` is a cache of the applied
total. The CHECK is removed (Rev 1.2 §5).

**Rejected.** Allowing `amount_paid > total_amount` on the booking (loses the distinction
between "received" and "applied", and makes reconciliation arithmetic ambiguous).

**Consequences.** Partial payment, overpayment, transfer between bookings and refunds all use
one shape.

---

### ADR-034 — Financial documents are a set, not a singleton

**Context.** Audit C-05: a unique booking↔invoice relationship blocked revisions and credit
notes.

**Decision.** `FinancialDocument` (INVOICE, CREDIT_NOTE, REFUND_NOTE, RECEIPT, ADJUSTMENT) with
`(document_type, number)` unique, `(booking, document_type, revision)` unique, `supersedes_id`,
and immutable `ISSUED` rows. Numbers come from a per-type, per-fiscal-year sequence (Rev 1.2 §6).

**Consequences.** Voiding and revision never destroy history; the audit trail is the document
set itself.

---

### ADR-035 — Every cost component stores its converted amount and FX snapshot

**Context.** Audit C-06: components in different currencies were summed directly.

**Decision.** `PackageCostComponent` stores `amount`, `currency`, `converted_amount`,
`fx_rate_id`, `fx_rate_value`, `fx_rate_date`. Aggregation sums `converted_amount` only.
Publishing requires complete conversion (Rev 1.2 §7).

**Consequences.** Cost sheets are reproducible and auditable; the multi-currency case stops
being a silent bug.

---

### ADR-036 — PriceBook selection is an ordered filter, not a score

**Context.** Audit M-01: price-book validity was described as "pick the active one".

**Decision.** Filter by active, segment, currency, scope date within `[valid_from, valid_to]`,
agency eligibility; order by `priority DESC`, agency specificity, `valid_from DESC`, `id ASC`;
take the first; store the chosen id in the snapshot. No fallback to expired books (Rev 1.2 §8).

---

### ADR-037 — FX resolution is deterministic and never uses future rates

**Context.** Audit M-02.

**Decision.** `resolve_fx` takes the latest rate with `effective_date <= as_of`, tries the
inverse pair if the direct pair is missing, and otherwise raises `FX_RATE_MISSING` — never
defaults to 1.0. Manual rates require `pricing.change_fxrate` and are audited (Rev 1.2 §9).

---

### ADR-038 — Room reservations are traceable to a hotel component

**Context.** Audit M-03: a package with several hotels had ambiguous component links.

**Decision.** `RoomReservation → BookingRoom → Booking` and `BookingRoom.hotel_component_id →
PackageHotelComponent` (NULL for standalone hotel bookings). The chain booking → component →
hotel → room type → dates → rooms → guests is always resolvable (Rev 1.2 §10).

---

### ADR-039 — Allotments hold rooms per night, never as a parallel pool

**Context.** Audit M-04: package and agency allotments could double-count the same room.

**Decision.** `RoomAllotmentNight` (room type + date + owner) is the only allotment row;
`sellable_general = pool_rooms − sold − held_out`, `sellable_for_owner = remaining allotment`.
Consumption is transactional with reservation creation; release and expiry are audited
(Rev 1.2 §11).

---

### ADR-040 — `SERIES` allotments are a generator, not a type

**Context.** Audit M-05: `SERIES` named neither dates nor owner.

**Decision.** `AllotmentSeries` (room type, date range, weekday mask, rooms per night, owner)
generates idempotent `RoomAllotmentNight` rows and has no runtime role afterwards. Owner
identity is a CHECK constraint, not a convention (Rev 1.2 §12).

---

### ADR-041 — Missing inventory days are created under a unique constraint

**Context.** Audit M-06: two concurrent requests could both insert the same inventory day.

**Decision.** `UNIQUE (room_type_id, stay_date)` plus create-on-IntegrityError-reread. Rows for
the whole stay are created before locking; locks are taken in ascending
`(room_type_id, stay_date)` order in one query (Rev 1.2 §13, ID-01…ID-05).

---

### ADR-042 — Payment callbacks are persisted before they are interpreted

**Context.** Gateways deliver duplicates and out-of-order events.

**Decision.** `PaymentEvent` with `UNIQUE (gateway, event_id)` is the idempotency gate; state
changes use conditional updates keyed on the expected current status; unprocessable-but-paid
events land in reconciliation instead of being dropped (Rev 1.2 §2.5).

---

### ADR-043 — Configurable business defaults live in settings, not code

**Context.** Audit §4.2 requires defaults for child bands, hotel cancellation, tax basis, agency
billing, margin thresholds, allotment release, package penalties, coupons, guest checkout,
fiscal year and gateway behaviour.

**Decision.** Each gets a conservative default in `core.SiteSetting` with an admin editor, and
the default is recorded in Rev 1.2 §15. Finance-affecting changes are audit-logged.

---

### ADR-044 — Sandbox payment adapter is the only gateway in scope

**Context.** No live gateway credentials exist and none may be invented.

**Decision.** `payments.gateways.SandboxGateway` implements the adapter interface (initiate,
verify, refund, webhook signature). A live adapter is added later behind the same interface. The
UI labels sandbox transactions as sandbox; no screen claims a real charge (Rev 1.2 §15).

---

## 3. Open business decisions

Each item blocks a specific phase. Recommended defaults are chosen so implementation can start
without waiting, but the owner must confirm before the blocking phase exits.

### Q-01 — Which payment gateway(s) at launch?
**Why it matters:** determines the adapter, webhook contract, refund capability and fees.
**Recommended:** one local card/wallet gateway plus bank transfer with proof upload; add a
second provider only when volume justifies it.
**Owner:** Business + Finance. **Blocks:** Phase 05.

### Q-02 — Default agency billing mode and credit terms?
**Why it matters:** changes pricing resolution, invoicing and risk.
**Recommended:** default `RESELLER`, prepaid (`payment_terms_days = 0`); credit terms granted
only to vetted `GOLD`+ agencies with a limit.
**Owner:** Business. **Blocks:** Phase 06.

### Q-03 — Cancellation penalty base?
**Why it matters:** a few percent of the wrong base is a recurring customer-service dispute.
**Recommended:** penalty on `subtotal − discount` (travel value), tax refunded proportionally,
service fee never refunded (`BUSINESS_RULES.md` BR-CAN-04).
**Owner:** Business. **Blocks:** Phase 05.

### Q-04 — Will hotel-level inventory be tracked? — **RESOLVED**
**Resolved by:** BD-01 and ADR-023/ADR-024. Per-night room inventory **is** tracked, shared by
package and standalone bookings, with allotments and transactional double-booking prevention.
The previous "capacity per departure only" limitation no longer applies and has been removed
from `PACKAGE_ENGINE.md` §9.7. Historical note retained in §6.

### Q-05 — Child age bands: global or per package?
**Why it matters:** hotel and airline rules differ by property and route.
**Recommended:** global default bands (0–1 infant, 2–11 child, 12+ adult) with a per-package
override.
**Owner:** Product. **Blocks:** Phase 03.

### Q-06 — Tax treatment for outbound packages?
**Why it matters:** VAT/service-charge treatment differs by product type and jurisdiction.
**Recommended:** data-driven `TaxRule` rows per country, defaulting to a single service charge;
finance confirms the rate table before launch.
**Owner:** Finance. **Blocks:** Phase 03 (rule data), Phase 05 (display).

### Q-07 — Is a service fee charged?
**Why it matters:** it changes the displayed total and the refund calculation.
**Recommended:** capability built, value `0` at launch; enable later per market.
**Owner:** Business. **Blocks:** none.

### Q-08 — Bengali numerals in the interface?
**Why it matters:** readability versus authenticity for prices and dates.
**Recommended:** Bengali numerals for dates and counts, Latin digits for prices (clearer for
comparison), configurable.
**Owner:** Product. **Blocks:** Phase 04.

### Q-09 — Fiscal year and invoice numbering?
**Why it matters:** invoice numbers must be sequential and legally defensible.
**Recommended:** July–June fiscal year, `ATL-INV-{YYYY}-{NNNNNN}`, never reused.
**Owner:** Finance. **Blocks:** Phase 05.

### Q-10 — Is guest checkout allowed?
**Why it matters:** conversion versus account-based support and reviews.
**Recommended:** yes, with claim-by-email-and-reference afterwards.
**Owner:** Product. **Blocks:** Phase 05.

### Q-11 — When is a dedicated search engine introduced?
**Why it matters:** Bengali relevance in MySQL is weak.
**Recommended:** after 5,000 packages or a measured zero-result rate above 15%; keep the
selector interface stable so the swap is contained.
**Owner:** Engineering. **Blocks:** none.

### Q-12 — Review moderation SLA?
**Why it matters:** unmoderated reviews are a trust and legal risk; slow moderation loses
value.
**Recommended:** 24 business hours; auto-approve verified-purchase reviews without flagged
content.
**Owner:** Content. **Blocks:** Phase 07.

### Q-13 — How are refunds executed?
**Why it matters:** gateway refunds may not be available for all methods.
**Recommended:** gateway refund where supported, otherwise manual bank transfer with proof and
an audited finance action.
**Owner:** Finance. **Blocks:** Phase 05.

### Q-14 — Additional languages?
**Why it matters:** URL and content design already supports more, but each adds translation and
QA cost.
**Recommended:** EN + BN for GA; add a third only with a content owner in place.
**Owner:** Business. **Blocks:** none.

### Q-15 — Room allotment release window, and who carries unsold-allotment risk?
**Why it matters:** releasing too late locks rooms that could have been sold; releasing too
early loses guaranteed rooms during peak dates.
**Recommended:** 21 days before check-in as the global default, overridable per departure
(`room_release_days`) and per contract. Atlas carries the risk until release; after release the
rooms return to general sale and package bookings compete for them like any other booking.
**Owner:** Operations. **Blocks:** Phase 02 (ledger) and Phase 05 (allotment consumption).

### Q-16 — Default hotel cancellation policy shape?
**Why it matters:** the penalty shape determines refunds, disputes and the nightly snapshot's
role in calculation.
**Recommended:** free cancellation until 7 days before check-in; 50% between 3 and 6 days;
100% within 72 hours; no-show charges one night. Per-property overrides allowed; non-refundable
rates exist as an explicit rate variant.
**Owner:** Business. **Blocks:** Phase 05.

### Q-17 — Do agency hotel bookings use the same two billing modes as packages?
**Why it matters:** if not, a second B2B pricing path must be built and tested.
**Recommended:** yes — `RESELLER` and `AGENT` apply identically to hotel bookings, resolved by
the same `AgencyPriceRule` / `CommissionRule` chain with `b2b_floor_amount` from the cost sheet.
**Owner:** Business. **Blocks:** Phase 06.

### Q-18 — Margin warning threshold and who may approve a negative margin?
**Why it matters:** a silent negative margin is a slow financial loss; a threshold set too high
blocks legitimate tactical pricing.
**Recommended:** warn below 8% (`SiteSetting.margin_warning_threshold_pct`), block below 0%,
`PRICING_MANAGER` may approve a thin margin, `ADMIN` must co-approve a negative one, with a
written reason in both cases.
**Owner:** Finance. **Blocks:** Phase 03 (publish gate).

### Q-19 — Is hotel tax applied per night or on the stay subtotal?
**Why it matters:** per-night rounding can differ from one rounding of the stay total by a few
paisa, and invoices must match what was quoted.
**Recommended:** tax on the stay subtotal (one line, one rounding), while nightly lines remain
pre-tax. The customer sees pre-tax nightly rates and a single tax line.
**Owner:** Finance. **Blocks:** Phase 03 (rate data) and Phase 05 (display).

### Q-20 — Child-stay policy default: global free-age or per property?
**Why it matters:** a child who is free at one hotel is chargeable at another; a global default
that contradicts the property creates check-in disputes.
**Recommended:** global default `FREE_UNDER_AGE` with a free limit of 5, overridable per hotel
(`free_child_age_limit`) and per rate; child age fixed at booking date (BR-BKG-24).
**Owner:** Product. **Blocks:** Phase 05.

---

## 4. Assumption register

| ID | Assumption | Impact if wrong | Review point |
|---|---|---|---|
| A-01 | Operators maintain all inventory; no supplier APIs | Supplier adapter workstream; room inventory already exists and would need sync, not redesign | Before any integration |
| A-02 | One company entity, July–June fiscal year | Invoice numbering and reports need multi-entity | Q-09 |
| A-03 | Payments confirmed by gateway webhook or finance verification | More manual states in checkout | Q-01 |
| A-04 | One primary region; read replicas suffice for year 1 | Partitioning/sharding pulled forward | Phase 09 |
| A-05 | Bengali content human-authored | Translation pipeline needed | Phase 07 |
| A-06 | Agencies are businesses, not consumers | KYC and credit flows simplify | Q-02 |
| A-07 | Taxes configured manually per country | Tax-engine integration | Q-06 |
| A-08 | Two languages at GA | URL/i18n design already supports more | Q-14 |
| A-09 | Departures are scheduled batches while rooms are sold per night | Both semantics already modelled separately; a shared model would have been a redesign | Resolved (ADR-024) |

---

## 5. Decision change process

1. Propose a new ADR with context, decision, alternatives and consequences.
2. Identify every document that references the superseded decision.
3. Update all of them in the same change — an ADR that contradicts `DATABASE_DESIGN.md` is a
   defect.
4. Record the supersession in both ADRs.
5. If the change affects money, capacity or permissions, add or update the corresponding tests
   before merging.

---

## 6. Resolved and superseded decisions

### Resolved business questions

| Question | Resolution | Recorded in |
|---|---|---|
| Q-04 — track hotel-level inventory? | **Yes.** Per-night room ledger shared by package and standalone bookings, with allotments and double-booking prevention. The earlier "capacity per departure only" limitation is withdrawn. | BD-01, ADR-023, ADR-024, `PACKAGE_ENGINE.md` §9.5–§9.7 |
| Package cost model | **Hybrid:** automatic component aggregation plus authorized, audited overrides; published versions immutable. | BD-02, ADR-027 |
| Package + standalone hotel booking | **Both**, on one hotel/room inventory. | BD-01, ADR-023, ADR-025 |

### Superseded ADRs

None. No ADR has been superseded; ADR-023…029 are additive.

### Withdrawn statements in earlier revisions

| Statement | Where it was | Replacement |
|---|---|---|
| "Capacity is tracked per departure, not per hotel room" | `PACKAGE_ENGINE.md` §9.5 (v1.0) | Dual capacity constraint, §9.5 (v1.1) |
| "Per-night hotel inventory tracking deferred to post-integration" | `PACKAGE_ENGINE.md` §15 (v1.0) | Built in Phase 02/05 |
| "No internal cost is modelled beyond `PriceRule.cost_amount`" | implicit in `PACKAGE_ENGINE.md` §5 (v1.0) | `PackageCostSheet` / `PackageCostComponent`, ADR-027 |
