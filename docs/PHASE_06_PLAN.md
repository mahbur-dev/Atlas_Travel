# Phase 06 plan — Competitor Benchmark, Marketplace Growth & UX Enhancement

**Document ID:** PLAN-06-001
**Version:** 1.3 (A-06-8..A-06-15 approved; package-led planning re-baseline)
**Status:** WP06.1 ACCEPTED. A-06-8..A-06-15 APPROVED for planning. Implementation NOT authorized; WP06.2a NOT STARTED.
**Date:** 2026-12-05
**Baseline:** branch `freebuff/896e1c0ba7768433881cbbf3`; Phase 05 close `4cb8c5f`; WP06.1 accepted HEAD `03dc264`
**Companion:** `docs/PHASE_06_GAP_ANALYSIS.md`, `docs/PHASE_06_ACCEPTANCE_MATRIX.md`,
`docs/PHASE_06_DEPENDENCY_MATRIX.md`, `docs/PHASE_06_OWNER_DECISIONS.md`,
`docs/PHASE_06_OWNER_APPROVAL_BOUNDARY.md`

## 1. Purpose

Phase 06 enhances the existing Atlas Travel Marketplace with competitor-informed
discovery, trust, partner, customer-retention and analytics improvements. It is an
enhancement of the existing modular monolith, not a rebuild. It does not replace
Django, MySQL, the ORM, or `atlas/settings.py`.

## 2. Strict phase gate

Phase 05 is **COMPLETED**: WP-05.1 to WP-05.8 are verified, including
WP-05.7 (audit, query budgets and operational visibility) and WP-05.8
(documentation and evidence reconciliation). Final commit `4cb8c5f` on branch
`freebuff/896e1c0ba7768433881cbbf3`. Full regression: 520 passed, 3 skipped.
`manage.py check`: 0 issues. `makemigrations --check --dry-run`: no changes.
`scripts/verify_docs.py`: 40 files, 0 problems. A-4 (KYC retention period) remains
not approved; automatic KYC deletion stays disabled.

Per the Phase 06 gate, **no Phase 06 implementation may begin** until Phase 05
is complete and accepted (satisfied) and the owner approves this plan and its
acceptance criteria (A-06-1). This document and its companions are planning
deliverables only. Implementation requires explicit owner approval per work
package.

## 2.1 Owner-confirmed package-led model (2026-12-05)

The owner confirmed the business model for the remaining Phase 06 planning:

- Booking model: **Instant Booking + Request a Quote**.
- Package availability and published pricing: **Admin controlled**.
- Primary product: **complete travel packages**.
- Flight, hotel, transport, meals and activities are **package components**.
- No live airline/GDS or hotel inventory search is required for the current
  scope.

This model supersedes hotel-first assumptions in the WP06.2/WP06.4/WP06.5/
WP06.6 planning. The full audit and required decisions are in
`docs/PHASE_06_BUSINESS_MODEL_RECONCILIATION.md` (REC-06-001).

**Planning re-baseline approved 2026-12-05.** The owner approved A-06-8..
A-06-15. Existing approved WP06.1 acceptance criteria remain unchanged and
WP06.1 is accepted and preserved. WP06.2a remains blocked: decision approval is
not implementation authorization, and no work package may start without its own
gate. A-06-2, A-06-3, A-06-4 and A-06-5 remain pending.

## 3. Scope

In scope: WP06.1–WP06.9 as defined below, scoped to Atlas's actual catalogue
data and business model.

Out of scope: live payment gateway, TLS/deployment, monitoring, real email/SMS
provider delivery, flight booking/GDS, microservices, settings split, MongoDB,
real supplier/OTA integrations, real availability feeds.

Unchanged: single `atlas/settings.py`, MySQL-only, modular monolith, booking state
machine, agency credit ledger, voucher semantics, coupon functionality, PII
protection, Phase 05 cache helpers (unchanged until an approved corrective WP).

## 4. Work packages and priority

| WP | Name | Priority | Depends on | Estimate | Complexity |
|---|---|---|---|---|---|
| WP06.1 | Unified Discovery and Search (accepted as delivered) | P1 — must | none | 2 weeks | Medium |
| WP06.2a | Package Accommodation Discovery and Admin-managed Accommodation Catalogue | P1 — must | WP06.1 | 1.5 weeks | Medium |
| WP06.2b | Package Accommodation/Component Review Integration | P1 — must | WP06.3 | 0.5 weeks | Low |
| WP06.3 | Package Reviews, Ratings and Trust | P1 — must | bookings, WP05.2, A-06-3 | 3 weeks | High |
| WP06.4 | Admin Supplier/Vendor Experience and Operational Boundaries | P2 — should | WP05.3, WP05.4, A-06-14 | 2 weeks | Medium |
| WP06.5 | Package-first Customer My Trips and Trip Planner | P2 — should | WP05.5, A-06-15 | 2 weeks | Medium |
| WP06.6 | Activities as Package Inclusions/Add-ons | P2 — should | inventory decision, A-06-15 | 3 weeks | High |
| WP06.7 | Package/Destination Content and SEO | P2 — should | CMS decision (A-06-4) | 1.5 weeks | Medium |
| WP06.8 | Customer Retention (loyalty/referral) | P3 — could | finance approval (A-06-5) | 2 weeks | High |
| WP06.9 | Package-led Admin and Business Analytics | P3 — could | WP05.7 (completed) | 2 weeks | Medium |

WP06.2 is deliberately split so that no review-dependent filter or rating
breakdown is exposed before WP06.3 ships the review aggregation. WP06.2a follows
WP06.1 subject to its gate; WP06.2b follows WP06.3.

**Approved package-led re-baseline (2026-12-05):** A-06-8..A-06-15 approve
future scope only. WP06.1 remains accepted and frozen. WP06.2a/2b, WP06.4,
WP06.5 and WP06.6 are **not authorized for implementation** and their exact
technical design is pending investigation. Each still needs its own gate.
A-06-2 (map), A-06-3 (reviews), A-06-4 (CMS) and A-06-5 (loyalty finance)
remain pending.

## 5. WP06.1 — Unified Discovery and Search

### 5.1 Objective
Provide unified discovery across destinations, tour packages, hotels and
activities, but only for entities that have published searchable data.

WP06.1 is accepted as delivered, including its current customer-facing Hotels
group. A-06-8 approves the package-first target for a future, separately gated
discovery revision; it does not rewrite the accepted implementation in this
approval record.

### 5.2 Scope split
- Destination search (existing `apps/destinations/services.search_destinations`,
  `destination_list`).
- Package search (existing `apps/packages/views.package_list`, `published_packages`).
- Hotel search (existing `apps/hotels/services.search_hotels`, `hotel_list`).
- Activity search: included only when published searchable activity data exists.
  The `experiences.Activity` model exists with admin management, but there are
  no public views/API; therefore activity search is deferred to WP06.6 and is
  NOT part of WP06.1 unless WP06.6 has shipped. WP06.1 must not display an empty
  or fabricated activity category.

### 5.3 Search indexing / query strategy
- No new search engine or external service. Reuse existing ORM querysets with
  `icontains`/filter composition and indexed columns.
- Each entity keeps its own queryset builder; a unified entry point composes
  grouped result sets (destinations, packages, hotels) in one request.
- Activity results are omitted entirely (not rendered as an empty section) until
  WP06.6 provides public activity data.
- All queries filtered by published/active visibility at the queryset level
  (see 5.6).
- Use `select_related`/`prefetch_related` already present; respect existing
  query budgets (WP05.7 baseline: home <= 12, list pages <= 12).

### 5.4 Autocomplete
- Minimum input length: 2 characters (after strip). Inputs shorter than 2
  characters return an empty result set and no DB query beyond the visibility
  filter is required to be avoided; implementation may short-circuit.
- Debounce is a frontend concern; backend endpoint is idempotent and read-only.
- Suggestions are grouped by entity type actually present in results.

### 5.5 Result limits and ordering
- Per-entity result cap on the unified page: 5 preview items per entity type,
  with a "view all" link to the existing entity list page carrying the query.
- Autocomplete suggestions: max 8 total, ordered by relevance heuristic
  (exact prefix match first, then contains), then featured flag, then name.
- Pagination applies only on the per-entity list pages (existing), not on the
  unified preview.
- Empty query on unified page shows featured content (existing home behaviour),
  not an empty state.

### 5.6 Published/active visibility
- Destinations: `is_active=True`.
- Packages: `status=PUBLISHED` and `current_version` published (existing
  `published_packages()`).
- Hotels: `status=ACTIVE` (existing `hotel_queryset`/`HotelStatus.ACTIVE`).
- No draft, archived or inactive entity may appear in any search result or
  suggestion.

### 5.7 English/Bengali behaviour
- Search matches both `name`/`name_bn` (and summary/description where already
  searched) using `icontains` on both columns.
- Result display uses existing `localized()` helpers and `display_*` properties.
- Empty-state copy and "no results" messages are translated (EN/BN).
- URL query state is language-independent (slugs/ids), so language switching
  preserves the search.

### 5.8 Empty-state behaviour
- Unified page with zero matches across all entities: show a single empty state
  with links to browse destinations/packages/hotels; no fabricated suggestions.
- Per-entity list page empty state: existing behaviour plus "you may also like"
  limited to real featured items of that entity type (max 3).
- Autocomplete with no matches: empty list, no error.

### 5.9 URL state preservation
- All filters remain query parameters (existing convention).
- Unified search uses `?q=` and optional `?type=`; per-entity deep links carry
  the full filter set.
- Back/forward navigation restores results without re-submitting forms.

### 5.10 Query budgets (WP05.7 baseline)
- Unified preview page: <= 15 queries (3 entity types x ~5).
- Autocomplete endpoint: <= 6 queries.
- No N+1 on related destination/city images (use prefetch).

### 5.11 Security
- No PII in search queries or results beyond already public catalogue fields.
- Throttling on autocomplete endpoint (reuse existing throttle classes).
- No unscoped queryset; all filters applied server-side.

### 5.12 Tests
- Filter correctness per entity; pagination; URL state; empty states; EN/BN
  rendering; query budgets; visibility (no draft appears).

### 5.13 Dependencies
- None (reuses existing catalogue data and services).

### 5.14 Known exclusions
- No review-dependent filters (deferred to WP06.2b/WP06.3).
- No activity search until WP06.6.
- No map-based search (WP06.2).
- No external search provider.

## 6. WP06.2 — Package Accommodation Discovery

### 6.1 WP06.2a — Package accommodation/component discovery

**Decision basis:** A-06-8, A-06-9 and A-06-13 approved. **Implementation
status:** BLOCKED — NOT AUTHORIZED. Exact design is PENDING TECHNICAL
INVESTIGATION.

Approved planning scope:
- package-first discovery: destination + date/month + adults/children/rooms;
- discover published packages with eligible departures and capacity for the
  requested party;
- package accommodation/component discovery from the Admin-managed hotel
  accommodation catalogue used by published packages;
- filtering/comparison of hotel components within packages (room type, meal
  plan, board, facilities and stay nights) where the data exists;
- package result cards show duration, destinations, accommodation component(s),
  from-price and availability state;
- preserve existing standalone hotel pages and booking workflows; do not delete
  or disable them;
- no standalone hotel rates or standalone booking CTA as the primary discovery
  product;
- no map view unless A-06-2 is separately approved; if retained, use a provider
  abstraction with an honest list-only mode and no fake map data.

Unresolved technical questions (PENDING TECHNICAL INVESTIGATION):
- whether the fixed version party profile is sufficient for the approved
  date/traveller inputs or a future model extension is required;
- how date/party matching is expressed against departures and capacity;
- query budgets and accommodation catalogue schema for component discovery.

### 6.2 WP06.2b — Accommodation/component review integration

**Decision basis:** A-06-13 approved. **Implementation status:** BLOCKED —
depends on WP06.3 and pending A-06-3. **Not authorized.**

Planning scope: applicable accommodation/component reviews are shown in the
package context after WP06.3 ships approved review aggregation. No standalone
hotel review marketplace is approved. Moderation, eligibility, ownership, photo
storage and partner-response policy remain **PENDING OWNER DECISION (A-06-3)**.

### 6.3 Tests (future)
- Date/party matching, capacity and availability truthfulness; package
  accommodation/component filtering; no standalone hotel CTA; responsive
  templates; review controls absent until WP06.3 and A-06-3 are approved.
- No test implementation is authorized now.

## 7. WP06.3 — Reviews, Ratings and Trust

### 7.1 Objective
Genuine review system tied to real completed package bookings, with
accommodation/component reviews displayed in the package context where
applicable.

**Decision basis:** A-06-13 approved the re-scope. A-06-3 remains **PENDING
OWNER DECISION** and must be separately re-evaluated under the package-led
model. No review implementation is authorized.

### 7.2 Review business rules (package-led target)
- Package reviews require an eligible completed package booking.
- Accommodation/component reviews, if implemented, require an eligible completed
  package booking and target an accommodation component of that booking. A
  standalone hotel review customer surface is not approved.
- A customer cannot review another customer's booking (ownership check on
  Booking.customer == request.user).
- Duplicate reviews for the same booking and target must be prevented by a
  DB-level unique constraint. The exact models/constraints are PENDING
  TECHNICAL INVESTIGATION; prefer explicit package/accommodation foreign keys
  over generic content-type relationships.
- Only approved reviews contribute to public aggregates (status field with
  PENDING/APPROVED/REJECTED; aggregate filters status=APPROVED).
- Moderation actions are audited, but the moderation policy is PENDING
  (A-06-3).
- Review photos use existing secure file validation (`apps/core/files.py`);
  photo retention/storage policy is PENDING (A-06-3).
- Partner responses require explicit authorization; the authorization level is
  PENDING (A-06-3).

### 7.3 Target relationships
- Package reviews are the primary target.
- Accommodation/component reviews are secondary and attached to the package
  context, subject to A-06-3.
- Prefer explicit FKs to Booking and the package/accommodation target over a
  generic content-type. Exact model names and relationships are **PENDING
  TECHNICAL INVESTIGATION** and require a separately approved WP.
- Booking eligibility: booking status must be in a completed/fulfilled state
  (existing booking status machine); the booking's package/accommodation must
  match the review target.

### 7.4 Unique constraints
- A review must be unique per booking and target at DB level, not just app
  level, so concurrent submissions cannot bypass it.
- Exact constraint composition is **PENDING TECHNICAL INVESTIGATION** with the
  model design above.

### 7.5 Aggregation invalidation
- Aggregates (average rating, count, category averages) are computed on read
  with caching, or maintained incrementally. Any approach must invalidate on
  approval/rejection/edit/deletion of a review.
- Reuse the WP05.7 cache version bump pattern OR a dedicated review aggregate
  cache key that is bumped on moderation. Decision recorded in A-06-3.
- Aggregates must never include non-approved reviews.

### 7.6 Security
- Users cannot review another customer's booking; cannot alter another's
  review; admin moderation audited; uploads protected (private storage, magic
  bytes, size limits).
- Rate limiting on review submission.
- No PII in review content beyond what the user submits; moderation notes are
  staff-only.

### 7.7 Dependencies
- bookings, WP05.2 (status), file validation (`core/files.py`), roles.

### 7.8 Tests
- Eligibility (completed booking required; non-completed refused), ownership,
  duplicate constraint (DB-level), moderation (approve/reject audit), upload
  validation, PII, aggregation (only approved), partner response authorization.

### 7.9 Known exclusions
- No seeded/fake reviews.
- No external review import.

## 8. WP06.4 — Admin Supplier/Vendor Experience and Operational Boundaries

**Decision basis:** A-06-12 and A-06-14 approved. **Implementation status:**
SCOPE APPROVED; NOT AUTHORIZED FOR IMPLEMENTATION. Exact read-only partner
surfaces are PENDING TECHNICAL INVESTIGATION.

### 8.1 Objective
Keep supplier records as internal vendor/cost and operational records, preserve
Admin control of package components, prices, availability and customer booking
eligibility, and keep partner/supplier views read-only within approved scope.

### 8.2 In scope (reuse existing)
- Internal supplier/vendor cost and operational records.
- Admin management of package components, published prices, availability and
  customer eligibility.
- Partner profile/verification display where already approved (existing Agency
  KYC), read-only.
- Partner-scoped enquiry/quote views and history (existing QuoteRequest/Quote),
  read-only; no new write authority.
- Existing activity logs (AuditEvent).
- Existing roles; no new supplier portal distinct from agency.

### 8.3 Explicitly out of scope / must not
- Suppliers must not publish inventory, change package prices, confirm
  customer bookings or control customer-facing availability.
- No supplier inventory management or supplier confirmation authority.
- No unrestricted supplier management platform, supplier onboarding beyond
  existing agency KYC, supplier-side inventory editing or supplier billing.
- No self-approval of verification; no supplier access to unrelated agency
  financials; no new financial write surfaces.
- No airline GDS, hotel channel-manager or live supplier inventory
  integration.

### 8.4 Dependencies
- WP05.3 (KYC/credit), WP05.4 (commerce API), roles.

### 8.5 Tests
- Cross-tenant isolation; permission; financial isolation; no new mutation
  surfaces untested.

## 9. WP06.5 — Customer My Trips and Trip Planner

### 9.1 Objective
Make My Trips package-first while keeping personal trip planning strictly
separate from confirmed booking records. Standalone hotel booking records and
workflows are preserved separately where they already exist.

**Decision basis:** A-06-15 approved. **Implementation status:** SCOPE
APPROVED; NOT AUTHORIZED FOR IMPLEMENTATION. Grouping and add-on details are
PENDING TECHNICAL INVESTIGATION.

### 9.2 In scope (package-first target)
- Package-first My Trips dashboard: package bookings and their itinerary,
  components, status, documents and travel information.
- Status timeline (reuse BookingStatusHistory).
- Package itinerary timeline from the existing itinerary snapshot, read-only.
- Package accommodation/component information (existing BookingRoom).
- Traveller masking (existing PII protection).
- Voucher/document centre (existing download_document).
- Payment/refund status and cancellation request (existing).
- Support request (link to existing quote/message flow; no new ticketing system
  unless approved).
- Standalone hotel bookings are preserved in a separate existing grouping;
  no standalone hotel workflow is removed or disabled.
- Wishlist/saved items, if pursued, are limited to saved destinations,
  packages and hotels with explicit user FKs; no generic polymorphism.
- Trip planner: personal notes/day-wise itinerary as a separate layer that
  references bookings but never mutates them.

### 9.3 Strict separation rule
- Personal itinerary edits (reorder, notes, grouping) operate only on the
  planner's own tables and never write to Booking, BookingRoom, departure
  seats, or any confirmed record.
- All booking changes (cancel, modify) use existing authorized services and
  state machine.
- Planner items reference bookings by FK (read-only) and are deleted
  independently.

### 9.4 Dependencies
- WP05.5 (vouchers), notifications.

### 9.5 Tests
- Ownership; no booking mutation on planner edit (assert booking row unchanged);
  masking; wishlist CRUD permission.

## 10. WP06.6 — Activities and Experiences Marketplace

### 10.1 Objective
Treat activities as package inclusions or optional package add-ons. Do not create
an independent live activity marketplace or external activity inventory
integration. Never claim real availability without actual inventory or supplier
integration.

**Decision basis:** A-06-15 approved. **Implementation status:** SCOPE
APPROVED; NOT AUTHORIZED FOR IMPLEMENTATION. Add-on presentation and capacity
mechanics are PENDING TECHNICAL INVESTIGATION.

### 10.2 In scope (package components/add-ons, reuse existing)
- Attach existing `experiences.Activity` records to packages as inclusions or
  optional add-ons, using the existing package component data.
- Destination association, duration, meeting point (new field only if needed),
  includes/excludes, traveller categories, group pricing and schedule/capacity
  remain subject to technical investigation.
- Admin management remains Admin-controlled; no independent partner marketplace.
- Informational public activity content may support package detail/SEO, but
  availability and booking belong to the package/departure.
- A standalone activity booking flow is NOT approved.

### 10.3 Availability honesty rule
- If no real inventory/supplier integration exists, activities are presented as
  "on request" / enquiry-based, never as live bookable inventory.
- Booking/confirmation flow is implemented only behind an adapter boundary
  with a documented contract; no fabricated supplier confirmation.
- Voucher reuse only after a real booking exists.

### 10.4 New models (minimize)
- `ActivitySchedule` (FK to Activity, date/time, capacity) only if scheduling
  is required; otherwise reuse GuideAvailability.
- Avoid new pricing models; reuse existing price fields.

### 10.5 Dependencies
- Inventory decision, booking services, voucher, A-06-2 (if map/meeting point).

### 10.6 Tests
- Availability (real or honestly "on request"), booking (if implemented),
  cancellation, adapter contract, no fake inventory.

## 11. WP06.7 — Package/Destination Content and SEO

### 11.1 Objective
Improve package and destination discovery by reusing existing destination
content and SEO models; do not duplicate them. Package content remains the
primary discovery surface; hotels and activities are components.

### 11.2 In scope (reuse existing)
- Destination guide (reuse `Destination.description`, `description_bn`, and
  existing fields; CMS-managed content only after A-06-4 decision).
- Best time to visit (existing `best_season`, `average_temp_c`).
- Attractions (existing `Attraction`).
- Things to do: link to Activity (WP06.6) when available; otherwise omit.
- Travel information: extend existing fields minimally; no new content model
  unless A-06-4 approves CMS.
- Related destinations/packages/hotels (existing).
- FAQs: only if A-06-4 approves a CMS/content model; otherwise defer.
- Internal linking, breadcrumbs, structured data, SEO metadata, canonical URLs,
  EN/BN metadata, sitemap consistency (all existing; verify, don't rebuild).

### 11.3 Must reuse
- `apps/destinations/models.Destination`, `Attraction`, `DestinationCategory`.
- `apps/core/seo.py` (breadcrumbs, jsonld, site_url).
- `apps/core/sitemaps.py`.
- Do not create parallel destination/content models.

### 11.4 Dependencies
- Activities (for "things to do"), A-06-4 (CMS decision).

### 11.5 Tests
- SEO (meta, canonical, JSON-LD), sitemap inclusion, i18n (EN/BN metadata),
  no duplicate models.

## 12. WP06.8 — Customer Retention (gated by finance approval)

### 12.1 Status
Blocked by explicit financial approval (A-06-5). No implementation until
approved.

### 12.2 If approved
- Loyalty points ledger (auditable, append-only, reuse ledger pattern from
  agency credit).
- Booking-based reward rules (admin-controlled).
- Balance/history, redemption, expiration, referral programme, attribution.
- Must not confuse vouchers (WP05.5) with coupons (pricing); must not modify
  voucher documents or financial documents incorrectly.
- Prevent duplicate issuance, negative balances, unauthorized redemption.

### 12.3 Dependencies
- Finance, pricing approval, A-06-5.

### 12.4 Tests
- Ledger integrity, concurrency, redemption, expiration.

## 13. WP06.9 — Package-led Admin and Business Analytics

### 13.1 Objective
Improve package-led admin operational visibility using the existing WP05.7
query-budget baseline and role-based permissions.

**Decision basis:** A-06-8..A-06-15 approved planning scope. **Status:**
PLANNED; NOT AUTHORIZED FOR IMPLEMENTATION.

### 13.2 In scope
- Package booking overview, package revenue/refund summary, package departure
  and destination performance, enquiry-to-booking conversion, agency/partner
  performance, customer acquisition, cancellation trends, pending tasks and
  notification delivery failures.
- Accommodation/component performance is secondary and viewed in package
  context; no standalone hotel performance claim as the primary product.
- Role-based access (reuse roles; finer than staff/non-staff where roles exist).
- Date filters, export permissions (CSV with permission).
- Efficient queries (respect WP05.7 budgets; add indexes in owning apps if
  needed).

### 13.3 Constraints
- No test/demo data as business performance.
- No PII in analytics output.
- Reuse WP05.7 query budgets as baseline; new dashboards must state and meet
  their own budgets.
- Use existing roles/permissions; no new auth model.

### 13.4 Dependencies
- WP05.7 (completed), roles.

### 13.5 Tests
- Count correctness, permission, performance (query budgets), PII scan.

## 14. Design and UX

Modern, responsive, mobile-first, accessible, consistent design system,
loading/empty/error/confirmation states, optimized images, no horizontal
overflow, EN/BN parity. Preserve Atlas visual identity unless approved change.
Measurable: responsive at 360/390/768/1024/1440; no console errors; axe
violations count documented.

## 15. Security and business rules

All new functionality must respect existing controls: auth/authorization,
object-level permissions, CSRF, validation, upload validation, PII masking,
audit logging, rate limiting, idempotency, transaction safety, MySQL constraints,
booking state machine, agency credit authorization, voucher ownership, refund
consistency. No bypass of service-layer rules.

## 16. API and integration rules

Preserve API v1 versioning, response envelopes, auth/permissions; update OpenAPI;
add idempotency for writes; throttling; API tests. External integrations use
clear adapters; no live integration claims without credentials/tests.

## 17. Implementation order and gates

1. Phase 05 closed (WP05.1–WP05.8) — SATISFIED (commit `4cb8c5f`).
2. Gate G0 — owner approved this plan and acceptance criteria (A-06-1).
   **A-06-8..A-06-15 are approved for scope; this is not G2..G9 approval.**
3. WP06.1 → G1 (accepted and frozen)
4. WP06.2a → G2 (not submitted)
5. WP06.3 → G3
6. WP06.2b (review integration) → G3b
7. WP06.4 → G4
8. WP06.5 → G5
9. WP06.6 → G6
10. WP06.7 → G7
11. WP06.8 → G8 (only if A-06-5 approved)
12. WP06.9 → G9
13. Gate G10 — final regression, browser QA, docs, ZIPs, clean tree.

Before each WP: read plan, identify dependencies, define acceptance criteria and
regression risks, implement only that WP, run targeted + regression tests,
provide evidence, commit, stop at boundary. Do not start a WP without its gate
approval.

## 18. Testing and QA

Django system checks, migration drift, fresh MySQL migration, model/service/
permission/API/idempotency/concurrency/security tests, full regression, EN/BN
tests, responsive browser tests (360/390/768/1024/1440), accessibility, console
errors, query/performance checks.

## 19. Performance

Review N+1, indexes, pagination, caching, search efficiency, image optimization,
static assets, Celery, dashboard queries, slow endpoints. No private data in shared
cache keys. View-level caching is NOT wired in Phase 06: A-06-7 approved
Option A (2026-12-05) accepts the WP05.7 cache implementation as delivered and
documents view-level caching as a future enhancement. Any wiring requires a
separately approved corrective WP (WP05.7a). See
`docs/PHASE_06_GAP_ANALYSIS.md` §6.

## 20. Documentation and delivery

Per WP: implementation report, changed files, migrations, API changes, security
considerations, test results, browser QA evidence, limitations, deferred
integrations, commit hash.

Final Phase 06: `atlas-phase06-source.zip`, `atlas-phase06-qa-evidence.zip`,
`PHASE_06_IMPLEMENTATION_REPORT.md`, `PHASE_06_GAP_ANALYSIS.md`,
`PHASE_06_TEST_MATRIX.md`, `PHASE_06_DEPLOYMENT_NOTES.md`, `SHA256SUMS.txt`,
validated ZIPs, clean tree.

## 21. Strict exclusions

No rebuild, no framework/DB/settings replacement, no breaking existing journeys,
no voucher semantic changes, no coupon removal, no bypass of state transitions or
credit authorization, no invented supplier integrations/reviews/inventory, no PII
exposure, no fake analytics, no production deployment claims, no unapproved WPs,
no undocumented module changes, no view-level cache wiring without approval.

## 22. Approvals required

| ID | Decision | Blocks |
|---|---|---|
| A-06-1 | Approve Phase 06 scope, sequence, acceptance criteria | All implementation — APPROVED 2026-12-05 |
| A-06-2 | Approve map provider strategy (or list-only abstraction) | WP06.2a map view — PENDING |
| A-06-3 | Approve review moderation, eligibility, ownership and photo storage | WP06.3 — PENDING OWNER DECISION; re-evaluated under package-led model |
| A-06-4 | Approve CMS approach for destination content | WP06.7 — PENDING |
| A-06-5 | Approve loyalty/referral financial implications | WP06.8 — PENDING |
| A-06-8 | Package accommodation discovery replaces standalone hotel discovery in unified search | WP06.1 revision, WP06.2a — APPROVED (scope only) |
| A-06-9 | Package-first inputs: destination + date + adults/children/rooms | WP06.2a — APPROVED (scope only) |
| A-06-10 | Instant Booking + Request a Quote; `ON_REQUEST` enquiry/Admin confirmation | Booking/discovery WP — APPROVED (scope only) |
| A-06-11 | Sales window, cutoff, minimum notice, maximum party, stop-new-booking | Admin/discovery work — APPROVED (scope only) |
| A-06-12 | Admin-published availability authoritative; supplier confirmation internal | WP06.4, WP06.5 — APPROVED (scope only) |
| A-06-13 | Re-scope WP06.2a/2b to package accommodation and component reviews | WP06.2a, WP06.2b — APPROVED (scope only) |
| A-06-14 | Internal vendor/cost records; no supplier inventory authority | WP06.4 — APPROVED (scope only) |
| A-06-15 | Package-first My Trips; activities as package inclusions/add-ons | WP06.5, WP06.6 — APPROVED (scope only) |
| A-06-6 | Confirm Phase 05 (WP05.7/05.8) closure before Phase 06 start | All implementation (SATISFIED) |
| A-06-7 | WP05.7 view-level caching disposition (Option A accepted) | WP05.7a corrective work (if ever requested) — SATISFIED (Option A, 2026-12-05) |

Approval of a future WP is NOT implied by approval of the overall plan. Each WP
requires its own gate.
