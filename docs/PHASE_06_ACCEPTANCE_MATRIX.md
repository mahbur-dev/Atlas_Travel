# Phase 06 — Acceptance Matrix (measurable criteria)

**Document ID:** ACC-06-001
**Date:** 2026-12-05
**Status:** WP06.1 ACCEPTED 2026-12-05. A-06-8..A-06-15 APPROVED for future scope. Implementation NOT authorized.
**Baseline:** branch `freebuff/896e1c0ba7768433881cbbf3`; Phase 05 close `4cb8c5f`; WP06.1 accepted HEAD `03dc264`; approval baseline `2f86c5c`
**Companions:** `docs/PHASE_06_PLAN.md`, `docs/PHASE_06_DEPENDENCY_MATRIX.md`,
`docs/PHASE_06_OWNER_DECISIONS.md`, `docs/PHASE_06_BUSINESS_MODEL_RECONCILIATION.md`

WP06.1's criteria below are the accepted criteria and are **preserved verbatim**.
The WP06.2a, WP06.2b, WP06.4, WP06.5 and WP06.6 criteria are explicitly
re-baselined under A-06-8..A-06-15; they were not previously approved. No
unapproved criterion has been presented as approved. Each work package still
requires its own gate and executed evidence.

**Package-led baseline:** complete travel packages are the primary product;
hotels, transport, meals and activities are package components. Admin controls
availability and published pricing. Booking is Instant Booking + Request a Quote.
No live airline/GDS or hotel inventory search is required.

---

## Common (all WPs)

- **Functional:** each listed requirement has a passing automated test or a
  documented manual check with evidence.
- **Security:** auth/permission checks pass; object-level isolation tests pass;
  no PII leak; CSRF on all POST; rate limiting on public endpoints.
- **Database/migration:** `makemigrations --check --dry-run` reports no changes
  after commit; fresh MySQL migration applies cleanly; no migration modifies
  Phase 05 tables destructively.
- **API (where applicable):** OpenAPI schema validates (`spectacular --validate`);
  response envelope preserved; idempotency on writes.
- **Query/performance:** stated budget met (queries counted via
  `CaptureQueriesContext`); no N+1 (verified by budget + review).
- **EN/BN:** all new user-facing strings extracted (`extract_i18n.py`);
  0 untranslated in both locales; Bengali render verified on at least 3 pages.
- **Browser QA:** journeys pass at 360/390/768/1024/1440; no horizontal
  overflow; no console errors; axe violations count recorded.
- **Regression:** full suite passes (`DJANGO_ENV=test ... pytest -q`) with 0
  failures; current accepted baseline 535 passed / 3 skipped must not decrease.
- **Known exclusions:** listed and respected.
- **Dependencies:** only approved, completed dependencies used.
- **Completion evidence:** implementation report, changed file list, migration
  list, test results, browser QA evidence, commit hash, ZIPs at phase end.

---

## WP06.1 — Unified Discovery and Search

- Functional: unified page renders grouped results for destinations, packages
  and hotels; activity section absent unless WP06.6 shipped (no empty
  placeholder); autocomplete endpoint returns suggestions for input >= 2 chars;
  filters (query, destination, type, duration, max price, star, property type,
  facilities) compose correctly; pagination on per-entity pages.
- Security: autocomplete throttled; no PII; all querysets scoped to published/
  active; no client-supplied filter bypasses visibility.
- DB/migration: no new models in WP06.1 (reuse existing). `makemigrations`
  no changes.
- API: autocomplete endpoint documented in OpenAPI; returns JSON envelope.
- Query/performance: unified page <= 15 queries; autocomplete <= 6 queries.
- EN/BN: search matches both name/name_bn; empty-state copy translated;
  language switch preserves query.
- Browser QA: filter drawer usable at 360px; no horizontal overflow; empty
  state renders.
- Regression: full suite green.
- Exclusions: no review filters; no activity search; no map; no external search.
- Dependencies: none.
- Evidence: test module `tests/test_unified_search.py` (to be created in WP)
  with filter, pagination, URL state, empty state, i18n, budget tests.

**Accepted implementation is not changed by this matrix.** The package-first
target for the customer-facing Hotels group is a future revision under A-06-8.

## WP06.2a — Package Accommodation Discovery

**Status:** BLOCKED — NOT AUTHORIZED FOR IMPLEMENTATION. Scope approved by
A-06-8, A-06-9 and A-06-13. Exact design is PENDING TECHNICAL INVESTIGATION.

- Functional: package discovery accepts destination, date/month, adults,
  children and rooms; returns only published packages with eligible
  departures and capacity for the requested party; package accommodation/
  component discovery uses the Admin-managed accommodation catalogue;
  standalone hotels are not the primary result or CTA; existing `/hotels/`
  pages and booking workflows remain reachable and unchanged.
- Availability truthfulness: no live hotel/airline inventory claim; do not
  fabricate availability; `ON_REQUEST` is an enquiry, not instant
  confirmation (A-06-10).
- Security: all filters applied server-side against published/active data; no
  PII beyond public catalogue fields; no client bypass of visibility.
- DB/migration: no model change is authorized now. If date/party matching or
  accommodation components require a schema change, stop and record
  `PENDING TECHNICAL INVESTIGATION` for a separately approved WP.
- Query/performance: package list/detail budgets must be stated and met; no
  N+1; accommodation components must use bounded queries/prefetch.
- EN/BN: new filter and availability-state labels translated; EN/BN parity.
- Browser QA: responsive at 360/390/768/1024/1440; no overflow; no console
  errors; no fake map without A-06-2.
- Exclusions: no standalone hotel rate search or booking CTA; no live
  supplier/GDS inventory; no map UI without A-02; no review-dependent filter
  before WP06.3.
- Dependencies: WP06.1 accepted; A-06-2 pending for map; A-06-3/WP06.3 for
  reviews.

## WP06.2b — Package Accommodation/Component Review Integration

**Status:** BLOCKED — depends on WP06.3 and A-06-3. NOT AUTHORIZED.

- Functional: accommodation/component reviews appear only in the package
  context after WP06.3 exposes approved aggregates; filters/sorts using the
  aggregate are permitted only then; no standalone hotel review marketplace.
- Security: aggregates include approved reviews only; eligibility/ownership
  enforced; moderation policy and photo storage approved under A-06-3.
- Query/performance: package detail budget <= 25 or a documented new budget;
  no N+1.
- Exclusions: cannot ship before WP06.3; no standalone hotel rating filter.
- Dependencies: WP06.3 and A-06-3.

## WP06.3 — Package Reviews, Ratings and Trust

**Status:** BLOCKED — PENDING OWNER DECISION (A-06-3). Re-evaluated under the
package-led model; A-06-13 does not approve A-06-3.

- Functional: package reviews require an eligible completed package booking;
  accommodation/component reviews, if approved, require an eligible completed
  package booking and target an accommodation component of that booking;
  duplicate review prevented at DB level; moderation approve/reject; only
  approved reviews contribute to aggregates; partner response authorized.
- Security: ownership check (a customer cannot review another's booking);
  cannot edit another's review; uploads validated via `core/files.py`;
  moderation audited; rate limited.
- DB/migration: new review model(s) with explicit package/accommodation FKs
  and DB-level uniqueness. Exact model/constraint design is **PENDING
  TECHNICAL INVESTIGATION** and requires approval. Fresh MySQL migration must
  apply; duplicate insert must raise an integrity error.
- API: review endpoints versioned, documented, idempotent on submission.
- Query/performance: review list <= 15 queries; aggregate query indexed.
- EN/BN: review form, moderation and empty states translated.
- Browser QA: review form/photo upload/moderation at 5 widths.
- Exclusions: no seeded reviews; no external import; no generic content-type;
  no standalone hotel review customer surface.
- Dependencies: bookings, WP05.2, file validation, roles, A-06-3.

## WP06.4 — Admin Supplier/Vendor Experience and Operational Boundaries

**Status:** SCOPE APPROVED by A-06-12/A-06-14; NOT AUTHORIZED FOR
IMPLEMENTATION. Partner surfaces PENDING TECHNICAL INVESTIGATION.

- Functional: internal supplier/vendor cost and operational records; Admin
  manages package components, prices, availability and booking eligibility;
  partner/supplier views are read-only within approved scope; existing
  enquiry/quote history and logs are preserved.
- Supplier boundary: suppliers must not publish inventory, change package
  prices, confirm customer bookings or control customer availability.
- Security: cross-tenant isolation; no supplier access to unrelated agency
  financials; no self-approval of verification; no new financial write
  surfaces.
- DB/migration: no supplier inventory/ownership model is authorized; any new
  read-only surface must not require an unapproved schema change.
- Query/performance: partner dashboard <= 20 queries.
- Exclusions: no unrestricted supplier platform; no supplier-side inventory
  editing; no supplier billing; no supplier confirmation authority.
- Dependencies: WP05.3, WP05.4, roles, A-06-12, A-06-14.

## WP06.5 — Package-first Customer My Trips and Trip Planner

**Status:** SCOPE APPROVED by A-06-15; NOT AUTHORIZED FOR IMPLEMENTATION.
Grouping/add-on details PENDING TECHNICAL INVESTIGATION.

- Functional: package-first My Trips dashboard; package itinerary/components,
  status timeline, voucher/document centre, payment/refund and cancellation;
  standalone hotel booking records preserved separately; wishlist CRUD if
  implemented; personal planner notes.
- Security: ownership on all views; PII masking preserved; planner edits do
  not mutate bookings (booking row unchanged before/after).
- DB/migration: any new saved/planner tables require a separately approved
  WP; planner references bookings read-only.
- Query/performance: My Trips page <= 15 queries.
- Exclusions: no booking mutation from planner; no new ticketing system; no
  removal of standalone hotel workflows.
- Dependencies: WP05.5, notifications, A-06-15.

## WP06.6 — Activities as Package Inclusions/Add-ons

**Status:** SCOPE APPROVED by A-06-15; NOT AUTHORIZED FOR IMPLEMENTATION.
Add-on presentation/capacity PENDING TECHNICAL INVESTIGATION.

- Functional: existing activities attach to packages as inclusions or optional
  add-ons; destination association and duration reuse existing data; meeting
  point only if a future approved field is needed; schedule/capacity only if
  approved and honestly represented.
- Security: Admin-managed package components; no independent live activity
  marketplace; no fake availability or fabricated supplier confirmation.
- DB/migration: no new activity marketplace/inventory model is authorized;
  any ActivitySchedule/meeting-point field requires a separately approved WP
  and technical investigation.
- Query/performance: package activity list <= 12; detail <= 20.
- Exclusions: no standalone activity booking marketplace; no external activity
  inventory integration; no live availability claim.
- Dependencies: inventory decision, booking services, voucher, A-06-2 (if map),
  A-06-15.

## WP06.7 — Package/Destination Content and SEO

**Status:** PLANNED; blocked by A-06-4 for CMS or FAQ work.

- Functional: destination guide renders existing fields; attractions;
  related packages and hotels; SEO metadata/canonical/JSON-LD/sitemap verified
  (not rebuilt).
- Security: no new public data exposure beyond existing.
- DB/migration: no duplicate destination/content models; reuse existing.
- Query/performance: destination detail <= 20 (existing).
- EN/BN: metadata in both languages verified.
- Exclusions: CMS-managed content and FAQs only if A-06-4 approved.
- Dependencies: activities (for "things to do"), A-06-4.

## WP06.8 — Customer Retention

- Status: BLOCKED by A-06-5. No implementation until approved.
- If approved: loyalty ledger (append-only), package-booking reward rules,
  balance/history, redemption, expiration, referral and attribution.
- Security: no negative balances; no unauthorized redemption; no duplicate
  issuance; concurrency tests.
- DB/migration: new ledger tables; reuse agency credit ledger pattern.
- Exclusions: no voucher/coupon conflation; no financial document mutation.
- Dependencies: finance, pricing approval, A-06-5.

## WP06.9 — Package-led Admin and Business Analytics

**Status:** PLANNED; implementation NOT AUTHORIZED.

- Functional: package booking overview, package revenue/refund summary,
  package departure/destination performance, enquiry-to-booking conversion,
  agency/partner metrics, cancellation trends, pending tasks, notification
  failures, date filters, CSV export with permission.
- Secondary: accommodation/component performance in package context, not
  standalone hotel performance as the primary product.
- Security: role-based access (reuse roles); no PII in output; export
  permission checked.
- DB/migration: no new reporting tables (aggregate queries); indexes in owning
  apps if needed.
- Query/performance: each dashboard states and meets its own budget; reuse
  WP05.7 baseline; no N+1.
- Exclusions: no test/demo data as business performance; no fake analytics.
- Dependencies: WP05.7 (completed), roles.

---

## Approval gate criteria

- A WP may start only when its blocking decisions are APPROVED **and** its own
  gate (G1..G9) is approved.
- A-06-8..A-06-15 approve future scope only; they do **not** approve G2..G9
  or authorize implementation.
- WP06.1 is accepted and frozen. Its criteria above are not re-opened by this
  re-baseline.
- Each WP's revised criteria must be verified with executed evidence before its
  gate is marked passed.
- A-06-2, A-06-3, A-06-4 and A-06-5 remain pending; their absence blocks
  the affected work regardless of A-06-8..A-06-15.
