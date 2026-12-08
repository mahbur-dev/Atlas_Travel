# Implementation Roadmap

**Project:** Atlas — International Travel Package Marketplace
**Document ID:** RM-001
**Phase:** 00 — Planning & Architecture
**Status:** Approved for Phase 01 planning
**Version:** 1.2
**Last updated:** 2026-12-03
**Revision:** 1.2 — re-baselines the forward plan after the Phase 04 audit; the 2026-11-27 00–09 schedule is retained as history
**Related:** `PRD.md` §6, `ARCHITECTURE.md` §6, `TESTING_STRATEGY.md` §13, `PHASE_05_PLAN.md`

## Revision 1.2 — 2026-12-03 status reconciliation

The original 00–09 schedule below was written before implementation. What was
actually built does not follow its phase numbers:

* the catalogue, hotel and package engine shipped as the repository's Phase 01;
* booking, sandbox payments and documents shipped as Phase 02;
* quotes, the B2B agency portal and pricing precedence shipped as Phase 03;
* Bengali, SEO, accessibility and QA evidence shipped as Phase 04;
* the original "Phase 05 — Booking & Payments" and "Phase 06 — Quotes & B2B"
  are therefore **already implemented** and are not the Phase 05 in this revision.

The forward plan is re-baselined below. Phase 05 is **commerce and partner
completion**: PII protection, an enforced state machine, agency onboarding/KYC/
credit/ledger, the commerce API, vouchers, notification completion and audit/
performance gates. CMS and community move to Phase 06, analytics to Phase 07, and
launch readiness to Phase 08. This is a plan only; no Phase 05 work is approved
or started. The authoritative status is `PHASE_STATUS.md`.

---

## 1. How this roadmap works

- Work proceeds in **phases**, not sprints of unrelated tickets. Each phase ends with a
  demonstrable, tested capability.
- **A phase does not start until the owner approves its plan.** Phase 05 is planned only.
- Every phase has explicit **exit criteria**. A phase is not "mostly done"; either the criteria
  pass or the phase is not complete.
- Durations assume one experienced Django developer plus part-time design/QA. They are
  estimates, not commitments.
- The 00–09 table in §2a is the original pre-implementation schedule, retained as history.
  The re-baselined forward sequence is §2. Where the two disagree, §2 and
  `PHASE_STATUS.md` apply.

---

## 2. Re-baselined forward plan (revision 1.2)

| Phase | Name | Status on 2026-12-03 | Estimate | Outcome |
|---|---|---|---|---|
| 05 | Commerce & Partner Completion | PLANNED — not approved, not started | 9–10 calendar weeks | PII protection, enforced booking/stay state machine, agency onboarding/KYC/credit/ledger, commerce API v1, vouchers and document delivery, completed notifications, audit/performance gates |
| 06 | CMS, Community & Growth Content | NOT STARTED | 3–4 weeks | Pages, blog, reviews, FAQ, galleries, contact/enquiries, newsletter and redirects |
| 07 | Analytics & Reporting | NOT STARTED | 2 weeks | Search/event logs, funnel and revenue dashboards, exports and scheduled reports |
| 08 | Launch Readiness & Operations Hardening | NOT STARTED | 3–4 weeks | Live provider decisions, deployment/TLS, real email, monitoring, backups, load/UAT, final accessibility |

Phase 05 is specified in `PHASE_05_PLAN.md`, `PHASE_05_ACCEPTANCE_CRITERIA.md`,
`PHASE_05_RISK_REGISTER.md` and `PHASE_05_TEST_STRATEGY.md`. It does not start
Phase 05 implementation; it is a decision document for the owner.

## 2a. Historical 00–09 plan (2026-11-27)

| Phase | Name | Duration | Outcome |
|---|---|---|---|
| 00 | Planning & Architecture | 1 week | This document set, approved |
| 01 | Foundation & Identity | 2 weeks | Running skeleton, custom user, roles, audit, CI |
| 02 | Geography & Inventory | 4 weeks | Destinations, hotels, rooms, meals, transport, activities, **and the per-night room inventory ledger** in admin |
| 03 | Package Engine, Costing & Pricing | 5 weeks | Composable, versioned packages with automatic component costing, markup, margin approval and availability |
| 04 | Public Storefront | 4 weeks | Browsable, SEO-ready, bilingual marketplace |
| 05 | Booking & Payments | 6 weeks | Instant package **and standalone hotel** booking with verified payments, invoices, refunds |
| 06 | Quotes & B2B Portal | 4 weeks | Request-a-quote flow and agency portal with ledger |
| 07 | CMS, Blog & Reviews | 3 weeks | Editorial content and community features |
| 08 | Analytics & Reporting | 2 weeks | Dashboards, exports, operational visibility |
| 09 | Hardening & Launch Prep | 3 weeks | Performance, accessibility, security, UAT |

Total to launch readiness: **≈ 35 weeks** of development after Phase 00 approval.

This table is historical. Its Phase 05/06/07 are not the Phase 05/06/07 above:
booking, payments and the B2B portal are already implemented, and the sections
3–12 below retain the original Phase 00–09 specifications for traceability. They
are not a current instruction to build Phases 01–04 again.

---

## 3. Phase 01 — Foundation & Identity (implementation specification)

This is the specification referenced by the Phase 00 acceptance criteria. It is deliberately
narrow: infrastructure and identity only, no business modules.

### 3.1 Scope

| Area | Deliverable |
|---|---|
| Project skeleton | `config/` with split settings (`base`, `local`, `test`, `production`), `manage.py`, ASGI/WSGI |
| Dependencies | `pyproject.toml` with pinned versions; `pip-audit` clean |
| Local environment | `docker-compose.dev.yml` with MySQL 8.0 + Redis; documented setup in `README.md` |
| Configuration | `django-environ`; `.env.example` with every key documented; startup validation |
| Custom user | `accounts.User` (email login, `user_type`, language, currency, timezone) — **first migration** |
| Profiles | `CustomerProfile`, `StaffProfile`, `LoginAttempt` |
| Roles | `apps/accounts/roles.py` registry + `sync_roles` command + permission codenames |
| Core primitives | `TimeStampedModel`, `AuditableModel`, `SoftDeleteModel`, `UUIDModel`, `MoneyMixin`, `SequenceCounter`, `OutboxEvent`, `FeatureFlag` |
| Audit | `AuditEvent` model + `audit.record()` writer + admin read-only view |
| Admin shell | Jazzmin configured, branding, dashboard skeleton, role-aware menu |
| i18n scaffolding | `LocaleMiddleware`, `/en/` `/bn/` patterns, `locale/` catalogues, language switcher partial |
| Health | `/healthz`, `/readyz` |
| Logging | Structured JSON logging, request-id middleware, PII scrubbing filter |
| Security baseline | Secure headers, Argon2, session policy, CSRF, password validators |
| Test harness | pytest + pytest-django + factory_boy, MySQL test DB, coverage config, query-count helper |
| CI | Lint, type check, tests, coverage gate, dependency audit |
| Docs | `README.md` (setup), `CONTRIBUTING.md` (conventions), updated `docs/` index |

### 3.2 Explicitly out of scope for Phase 01

- Any geography, inventory, package, pricing, booking, payment, CMS or review model.
- Any public-facing page beyond a placeholder home template.
- Any payment gateway code.
- Any deployment configuration or hosting setup.
- Any demo or sample business data.

### 3.3 Acceptance criteria

| # | Criterion |
|---|---|
| AC-01 | `docker compose -f docker-compose.dev.yml up -d` starts MySQL 8.0 and Redis successfully |
| AC-02 | `python manage.py migrate` on a fresh database succeeds from zero |
| AC-03 | `python manage.py sync_roles` is idempotent (running twice changes nothing) |
| AC-04 | All eight staff roles (including `PRICING_MANAGER`) and five customer/agency roles exist as groups with the documented permissions |
| AC-05 | A user can register, log in, log out and reset a password; email is the identifier |
| AC-06 | Five failed logins lock the account for 15 minutes and create `LoginAttempt` rows |
| AC-07 | Staff login requires MFA setup (TOTP) before admin access |
| AC-08 | `/admin/` loads with Jazzmin branding and a role-aware menu |
| AC-09 | `/en/` and `/bn/` both render; the switcher preserves the path |
| AC-10 | `AuditEvent` is written for user and role changes, visible read-only in admin |
| AC-11 | `SequenceCounter.next("booking_no")` is unique under 100 concurrent calls |
| AC-12 | `OutboxEvent` relay publishes and marks rows (with a stub consumer) |
| AC-13 | `/healthz` and `/readyz` return correct status with and without database access |
| AC-14 | Security headers present on every response (asserted by test) |
| AC-15 | Test suite passes with ≥ 85% coverage; `ruff` and `mypy` clean |
| AC-16 | No secret appears in the repository; `pip-audit` reports no high/critical |
| AC-17 | `README.md` lets a new developer reach a running local instance in under 20 minutes |

### 3.4 Phase 01 task breakdown

| # | Task | Notes |
|---|---|---|
| 1 | Initialise repo structure and tooling | `pyproject.toml`, `ruff`, `mypy`, `pytest` config |
| 2 | Split settings + environment validation | Fail fast on a missing required variable |
| 3 | Docker compose for MySQL/Redis | Pin MySQL 8.0, `utf8mb4`, `READ-COMMITTED` |
| 4 | Custom user model + first migration | Must precede every other app migration |
| 5 | Profiles + login attempt tracking | Lockout logic in a service |
| 6 | Role registry + `sync_roles` | Permissions defined in one place |
| 7 | Core abstract models + sequence counter | Concurrency-tested |
| 8 | Audit writer + admin view | Read-only, filterable |
| 9 | Outbox model + relay task + Celery wiring | Stub consumer |
| 10 | Jazzmin configuration + dashboard shell | Role-aware menu |
| 11 | i18n scaffolding + language switcher | `en`, `bn` |
| 12 | Security baseline + headers middleware | Tested |
| 13 | Logging + request-id middleware | PII scrubbing |
| 14 | Test harness + factories for user/roles | Query-count helper |
| 15 | CI pipeline | All gates from `TESTING_STRATEGY.md` §12 |
| 16 | Documentation: README, CONTRIBUTING | Setup, conventions, boundaries |

### 3.5 Definition of done for Phase 01

All sixteen acceptance criteria pass, the suite is green on a fresh clone, and the repository
contains no business-domain code. A reviewer can read `apps/accounts/roles.py` and understand
exactly who can do what.

---

## 4. Phase 02 — Geography & Inventory (3 weeks)

**Scope**

- `geography`: `Country`, `Region`, `City`, `Destination`, `Attraction` with translations.
- `inventory`: `Supplier`, `Hotel`, `HotelFacility`, `HotelFacilityLink`, `Amenity`, `RoomType`,
  `RoomTypeAmenity`, `RoomRate`, `MealPlan`, `Restaurant`, `MealPackage`, `MealPackageItem`,
  `TransportOption`, `Transfer`, `Guide`, `Activity`, `ActivitySchedule`.
- `inventory.rooms`: `RoomInventoryDay`, `RoomInventoryBlock`, `RoomReservation`,
  `RoomAllotment` — the per-night ledger, its blocks, and the reservations that consume it.
- `cms.MediaAsset` (needed by every catalogue model) with upload validation.
- Admin: raw-id pickers, inlines, search, filters, usage report, import/export.
- Reference data migrations: currencies, meal plans, amenities, countries seed list.

**Exit criteria**

- An operator can create a country → city → destination → hotel → room type → room rate, and
  an activity, entirely in admin, in both languages.
- Deleting an inventory item used anywhere is blocked with a readable message.
- CSV import of room rates validates and previews before committing.
- Query budgets met on the admin usage report.
- Room inventory can be materialised for a 730-day horizon, blocked, and stop-sold from the
  admin calendar; `held + sold + blocked <= total` holds after randomized operations.
- A room allotment can be attached to a departure and released automatically at T−N days.

---

## 5. Phase 03 — Package Engine & Pricing (4 weeks)

**Scope**

- `packages`: `Package`, `PackageVersion`, `PackageDestination`, `PackageDay`,
  `PackageDayHotel`, `PackageDayMeal`, `PackageDayTransport`, `PackageDayActivity`,
  `PackageDayGuide`, `PackageTerm`, `PackageAddOn`, `CancellationPolicy`,
  `CancellationPolicyTier`.
- `pricing`: `Currency`, `ExchangeRate`, `Season`, `PriceBook`, `PriceRule`, `TaxRule`,
  `CommissionRule`, `Coupon`, `CouponRedemption`, `PriceSnapshot`, and the engine itself.
- `pricing.costing` (BD-02): `PackageCostSheet`, `PackageCostComponent`, `PackagePricing`,
  `PricingOverrideLog`; component aggregation, overrides with reasons, markup, margin, approval,
  and `derive_price_rules(version)`.
- `pricing.hotel`: nightly rate resolution and stay pricing (`PACKAGE_ENGINE.md` §6.10).
- `availability`: `PackageAvailability`, `AvailabilityHold`, `BlackoutDate`.
- Version lifecycle, immutability guards, publish validation, cloning.
- The complete pricing test suite including the reference case.

**Exit criteria**

- The reference pricing case returns `200420.00` exactly.
- Property tests pass (no drift, no negatives, deterministic ordering).
- A published version cannot be mutated through any path.
- Capacity locking prevents oversell under 20 parallel reservations.
- Admin can build a 7-day, 2-destination package with hotels, meals, activities and add-ons
  and publish it.
- Cost aggregation matches the component sum; every override is logged with a reason; a
  published version's cost sheet cannot be mutated through service, model or admin.
- Publishing is blocked on a negative margin, on a `PriceRule` mismatch and on an unapproved
  cost sheet (CS-01…CS-15 pass).
- The hotel reference case returns `37,670.00`, and a stay spanning two seasons prices each
  night separately (HT-01…HT-14 pass).

---

## 6. Phase 04 — Public Storefront (4 weeks)

**Scope**

- Base layout, design tokens, component partials, responsive behaviour.
- Home, country, destination, attraction, hotel, activity, package listing, package detail.
- Search and filtering with HTMX, URL-synced state.
- Price widget with live breakdown.
- SEO: metadata, hreflang, sitemaps, structured data, redirects.
- Both languages with fallback behaviour.
- Caching layer with catalogue version invalidation.

**Exit criteria**

- Every page passes the query budget and the accessibility checklist.
- Lighthouse: performance ≥ 85 mobile, accessibility ≥ 95.
- Both languages render; hreflang correct; sitemap valid.
- Price widget returns correct breakdowns for all defined states.
- Works with JavaScript disabled for browsing and reading package details.

---

## 7. Phase 05 — Booking & Payments (5 weeks)

**Scope**

- `bookings`: `Booking`, `BookingTraveler`, `BookingItem`, `BookingStatusHistory`,
  `Cancellation`, `BookingDocument`, `BookingNote`.
- `payments`: `PaymentProvider`, `Payment`, `PaymentAttempt`, `PaymentProof`, `Refund`,
  `Invoice`, `WebhookEvent`, `LedgerEntry`.
- Checkout (4 steps), customer dashboard basics (guest checkout deferred; disabled in round 2).
- **Standalone hotel booking (BD-01):** hotel availability search, room/rate selection, nightly
  breakdown, multi-room checkout, hotel voucher, check-in/check-out/no-show lifecycle, hotel
  cancellation with `NIGHTS` penalties, and allotment consumption for package departures.
- Hotel quote requests (QR-09) sharing the quote model.
- Payment adapter interface with a manual provider and a gateway sandbox adapter.
- Webhook handler with signature verification and idempotency.
- Expiry tasks, cancellation, refunds, invoice PDFs, notification templates for booking events.

**Exit criteria**

- The full instant-booking journey completes against a sandbox gateway.
- An unverified payment cannot confirm a booking (test proves it).
- Duplicate webhooks are ignored.
- Concurrency test: 20 parallel checkouts on 10 seats → 10 bookings, no oversell.
- A cancellation produces a correct penalty, refund and credit note.
- Ledger balances after a randomized payment/refund sequence.
- A standalone hotel booking completes end to end, and 20 parallel bookings for the last room
  on overlapping nights produce exactly one booking (HC-01…HC-08 pass).
- A package departure with seats but no rooms is not sellable, and consuming allotment first is
  proven by test (IT-11).

---

## 8. Phase 06 — Quotes & B2B Portal (4 weeks)

**Scope**

- `quotes`: `QuoteRequest`, `Quote`, `QuoteLineItem`, `QuoteMessage`.
- `partners`: `Agency`, `AgencyMember`, `AgencyPriceRule`, `AgencyLedgerEntry`,
  `AgencyDocument`, `AgencyInvitation`.
- Quote request → offer → acceptance → conversion flow.
- Agency registration, KYC, approval, members, price list, bookings, ledger, statements.
- Tenant isolation across every partner endpoint.

**Exit criteria**

- A quote request can be submitted as a guest, offered, negotiated, accepted and converted.
- An agency can register, be approved, and book at net rates.
- Cross-agency access tests pass for every partner endpoint.
- Agency ledger balances and statements are correct.
- Credit limit blocks an over-limit booking.

---

## 9. Phase 07 — CMS, Blog & Reviews (3 weeks)

**Scope**

- `cms`: `Page`, `BlogPost`, `BlogCategory`, `Tag`, `Gallery`, `GalleryImage`, `FAQ`,
  `MenuItem`, `Banner`, `SiteSetting`, `Redirect`, `ContactEnquiry`.
- `reviews`: `Review`, `ReviewResponse` with moderation and verified-purchase linking.
- `notifications`: templates, preferences, email channel; SMS adapter stub.

**Exit criteria**

- Content team can publish a bilingual destination guide with gallery and SEO fields.
- Reviews require moderation; verified badges appear only for completed bookings.
- Menus, banners and settings are editable without code.
- Every notification code has EN and BN templates.

---

## 10. Phase 08 — Analytics & Reporting (2 weeks)

**Scope**

- `analytics`: `AnalyticsEvent`, `SearchQueryLog`, `DailyMetric`, `ReportExport`.
- Funnel and revenue dashboards, zero-result report, CSV/XLSX exports.
- Scheduled report emails.

**Exit criteria**

- Conversion funnel matches raw booking data for a test window.
- Exports respect permissions and are audited.
- Dashboards load within the query budget.

---

## 11. Phase 09 — Hardening & Launch Preparation (3 weeks)

**Scope**

- Performance pass: caching, indexes, image pipeline, bundle budget.
- Accessibility audit and fixes.
- Security review, penetration test, dependency audit.
- Backup and restore drill, alerting verification, runbooks.
- UAT with real operators on real workflows.
- Deployment configuration (only when explicitly requested).

**Exit criteria**

- Load test: 200 concurrent checkouts/minute, no oversell, p95 within NFR targets.
- Penetration test findings resolved or accepted with a written rationale.
- Restore drill completed within RTO.
- UAT sign-off from operations and finance.
- All Phase 00 documents updated to match what was built.

---

## 12. Sequencing rationale

| Decision | Reason |
|---|---|
| Identity before anything | The custom user model cannot be swapped later without pain |
| Geography and inventory before packages | Packages compose inventory; building them first would force rework |
| Pricing before storefront | The storefront must render real prices, not placeholders |
| Storefront before booking | Booking needs a package page to start from |
| Booking before B2B | Agencies book the same aggregate; building B2B first would duplicate logic |
| Room ledger inside Phase 02 | Packages and standalone bookings both consume it; building it later would force a package-inventory rewrite |
| Costing inside Phase 03 | The cost sheet is an input to the selling price and to publish validation; a separate costing phase would allow publishing packages whose cost is unknown |
| Hotel booking inside Phase 05 | It reuses payments, invoices, refunds and documents; a separate phase would duplicate the money path |
| Quotes alongside B2B | Both are request-based flows sharing the offer model |
| CMS late | Content is valuable but not blocking commerce |
| Analytics late | Needs real data to be meaningful |

---

## 13. Approval gates

**Historical Phase 00 gate.** Phase 00 ended with the 2026-11-27 document set. The
original Phase 01 began only after that approval; it is recorded in `PHASE_STATUS.md`.

**Current Phase 05 gate.**

> **Phase 05 is planning only. No Phase 05 implementation, migration, test or data change
> may begin until the owner explicitly approves `PHASE_05_PLAN.md`,
> `PHASE_05_ACCEPTANCE_CRITERIA.md` and `PHASE_05_RISK_REGISTER.md`, and answers
> approvals A-1 to A-7 in the plan.**

On approval, the first action is WP-05.1 (PII and document protection), because it
carries the highest privacy risk and provides the storage primitive that WP-05.3 and
WP-05.5 need. WP-05.2 may run in parallel. WP-05.4 does not begin until WP-05.1–05.3
pass their gates.

---

## 14. Phase risks

| Phase | Main risk | Mitigation |
|---|---|---|
| 01 | User model defined too late | It is task 4, before any business app |
| 02 | Inventory modelled per package instead of shared | Reviewed against `PACKAGE_ENGINE.md` §4.2 before merge |
| 03 | Pricing engine grows ambiguous rules | Scored resolution + property tests + reference case |
| 04 | Storefront tempts business logic into templates | Review rule: templates receive DTOs only |
| 05 | Payment verification shortcuts under deadline pressure | Negative tests are a merge gate, not a nice-to-have |
| 06 | Tenant isolation gaps | Endpoint-by-endpoint cross-tenant tests |
| 07 | Rich-text XSS | Constrained renderer + allow-list |
| 08 | Reporting queries slowing production | Read-only reporting paths, indexes, cached metrics |
| 09 | Launch pressure skipping hardening | Exit criteria are binary |
| 02 | Room ledger modelled per package instead of shared | Reviewed against `BR-INV-11` and `PACKAGE_ENGINE.md` §4.2 before merge |
| 03 | Cost drift between cost sheet and price book | `VR-26` reconciliation gate + derived price rules |
| 05 | Overbooking across package and standalone channels | Single ledger, per-night row locks, HC-01…HC-08 as merge gates |
| 05 | Hotel scope expanding into supplier integration | Explicitly out of scope (A-01); operator-maintained inventory only |

---

## 15. Phase 00 completion (Revision 1.2)

**Status: COMPLETED.** All six critical and six major audit items are resolved in
[REVISION_1.2_RESOLUTIONS.md](REVISION_1.2_RESOLUTIONS.md); the contradictory passages in
`PACKAGE_ENGINE.md`, `DATABASE_DESIGN.md`, `BUSINESS_RULES.md`, `DECISIONS.md` and
`BOOKING_WORKFLOW.md` were amended in place and are listed in `CHANGELOG.md` §1a.3.

Exit criteria:

| Criterion | Evidence |
|---|---|
| All critical and major issues resolved | Rev 1.2 §2–§13, one clause per audit item |
| No conflicting schema rules | `CHANGELOG.md` §1a.3 withdrawal table; each is replaced by a named clause |
| No undefined critical workflow | §14 configurable defaults table covers every item in the audit list |
| ERDs and relationships consistent | Rev 1.2 §14 schema delta; new tables carry unique constraints |
| API contracts match models | `API_CONTRACTS.md` §12 |
| Business rules match workflows | BR-AVL-14/BR-BKG-11/BR-PAY-02/BR-CAN-05 rewritten |
| Tests cover documented edge cases | `TESTING_STRATEGY.md` §16 |

Phase 01 begins from this revision. Implementation phases 01–04 are authorised.


---

## Audit remediation checkpoint — 2026-11-30

Phases 01–03 remain **COMPLETED** after remediation (their requirements still
pass). Phase 04 remains **PARTIALLY COMPLETED**: the storefront journeys,
responsive layouts and the draft→published admin workflow are verified, but the
Bengali catalogue/translation, Lighthouse/automated WCAG checks and
sitemap/`hreflang` output are still not verified. **Phase 05 has not started.**
The project is not declared production-ready: MFA secret storage, real email
delivery, TLS termination and a production WAF/reverse proxy remain deployment
prerequisites (see `SECURITY.md` §0a).
