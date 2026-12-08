# Phase 05 readiness audit — Atlas Travel Marketplace

**Document ID:** AUD-05-001
**Status:** Audit complete. Phase 05 is **NOT APPROVED** and **NOT STARTED**.
**Date:** 2026-12-03
**Baseline:** branch `freebuff/896e1c0ba7768433881cbbf3`, commit `3004180`,
tracked working tree clean. No tags exist.
**Method:** source inspection, document inspection and inspection of the existing
QA artifacts. No new test run, migration or database operation was performed for
this audit; runtime figures quoted below are the Phase 04 evidence already in the
repository, not fresh measurements.

---

## 1. Repository state

| Item | Observed |
| --- | --- |
| Branch | `freebuff/896e1c0ba7768433881cbbf3` |
| HEAD | `3004180` — "Freeze archived package versions exactly like published ones" |
| Tracked changes | none (`git status --porcelain` shows only untracked ZIPs from earlier phases) |
| Tags | none |
| Base of the implementation | `3004180` and its parents `d5484b8`, `e52973e`, `95f8fee`, `8d810f8` |
| Phase label in repository docs | Phase 00–04 complete, Phase 05 "NOT STARTED" |

The repository is still exactly on the commit reported by the previous phase. No
later commit exists and no tracked work is uncommitted.

## 2. What was actually built

The implementation is a Django 5.2.19 / MySQL 8 modular monolith:

* `accounts`, `agencies`, `destinations`, `hotels`, `inventory`, `transport`,
  `experiences`, `packages`, `pricing`, `quotes`, `bookings`, `payments`,
  `finance`, `notifications`, `core`; `cms` and `reviews` are registered apps
  with **empty** `models.py`, `services.py` and `admin.py`.
* 34 public and account-facing HTML pages, 34 templates, HTMX 1.9.12, Jazzmin
  admin, sandbox payment gateway, ReportLab PDF documents.
* 250 test functions (292 collected tests) in 20 test modules, plus MySQL
  trigger scripts and Playwright/axe/Lighthouse QA harnesses.

## 3. Capability audit

Legend: **VERIFIED** = code and existing evidence agree; **PARTIAL** = some of
the requirement exists; **MISSING** = no implementation; **RISK** = implemented
but unsafe, inconsistent or contradicted by its own documentation.

### 3.1 Identity, accounts and security

| Requirement | Actual implementation | Status |
| --- | --- | --- |
| Customer registration/login/profile | Email-login user, signup, profile, password reset views and templates | VERIFIED |
| Email verification | Single-use hashed token, 48 h TTL, resend, booking gate | VERIFIED |
| MFA for staff and agency finance | RFC 6238 TOTP, replay rejection, 8 recovery codes, encrypted secret, middleware enforcement | VERIFIED |
| Login throttling | 5 failures/15 min per account with escalation, 20/15 min per IP, audited attempts | VERIFIED |
| Session policy | Staff 8 h idle/12 h absolute, customers 30 days, middlewares | VERIFIED |
| Production settings fail closed | `_validate_production()` refuses dev secrets, console email, unsafe cookies, localhost origin | VERIFIED |
| Passport and identity-document protection | Passport is a plain `CharField` in `accounts.CustomerProfile` and `bookings.BookingTraveler`; only TOTP secrets are encrypted | **RISK** — contradicts `SECURITY.md` §6.1 |
| KYC document upload, private storage, retention | No `AgencyDocument` model, no KYC upload, no private bucket; media is local disk (`MEDIA_ROOT`) | **MISSING** |
| PII redaction in logs and admin | No PII scrubbing filter (`logging.py` only adds a request id); booking admin lists the raw passport number | **RISK** |
| WebAuthn/passkeys, SMS fallback, breach-list check | Not implemented; documented as limitations | MISSING (accepted) |

### 3.2 Discovery and storefront

| Requirement | Actual implementation | Status |
| --- | --- | --- |
| Countries, regions, cities, destinations, attractions | Models, admin, destination list/detail, sitemap entries | VERIFIED |
| Public attraction pages | No URL, view or template for an attraction | **MISSING** |
| Hotel search with dates, occupancy and room types | Search, availability service, tests, bilingual detail and room selection | VERIFIED |
| Package search, filters and detail | Search/filter view, detail with itinerary, pricing widget, reviews absent | VERIFIED |
| Package comparison, unified search and zero-result logging | No comparison view, no cross-entity search, no search log | **MISSING** |
| English/Bengali storefront and language switch | 458 Bengali strings, `/en/` `/bn/`, fallback; verified live | VERIFIED |
| Accessibility and responsive layout | axe 0 serious/critical, Lighthouse accessibility 100 on five public pages | VERIFIED (public only) |

### 3.3 Inventory and package engine

| Requirement | Actual implementation | Status |
| --- | --- | --- |
| Per-night room ledger, blocks, holds, reservations | `RoomInventoryDay`, `RoomInventoryBlock`, `InventoryHold`, `RoomReservation`, tests | VERIFIED |
| Allotments for departures and agencies | `AllotmentSeries`, `RoomAllotmentNight`, release task, tests | VERIFIED |
| Oversell prevention under concurrency | Row locks, hold consumption, 20 parallel tests | VERIFIED |
| Inventory reconciliation/alerting | No reconciliation task or alert; only expiry tasks | **MISSING** |
| Admin availability calendar and blocking UI | Ledger and release actions exist; no calendar drill-down or stop-sell action | **PARTIAL** |
| Package composition, day-wise itinerary, components | `Package`, `PackageVersion`, `PackageDay`, hotel/meal/transport/activity/guide components | VERIFIED |
| Immutable versions and publish readiness | One policy for PUBLISHED and ARCHIVED, 34 MySQL triggers, readiness gate, tests | VERIFIED |
| Variants, bundles, compare | No variant or bundle model; comparison absent | MISSING (deferred) |

### 3.4 Pricing, costing and quotes

| Requirement | Actual implementation | Status |
| --- | --- | --- |
| Automatic component cost sheet, overrides, markup, margin | `packages/costing.py`, cost components, override log, approval readiness, tests | VERIFIED |
| Cost override audit trail | `PricingOverrideLog` with actor, old/new value and reason | VERIFIED |
| Price books, FX snapshots, B2B agency books, coupons | `PriceBook`, `PriceBookRule`, `FxRate`, `Coupon`, precedence tests | VERIFIED |
| Seasonal per-night hotel pricing | Nightly `RoomRate` with date ranges; no package season model | PARTIAL |
| Published-price reproducibility | `PriceSnapshot` frozen on booking | VERIFIED |
| Quote request, proposal, versions, messages, accept and convert | Quote views and services; one conversion lock; concurrency tests | VERIFIED |
| Staff quote builder outside Django admin | No staff-facing quote creation page; admin inlines are the only builder | **PARTIAL** |
| Negotiation and quote expiry automation | Versioned quotes and messages exist, but no counter-offer state or Celery expiry task; admin action only | **PARTIAL** |

### 3.5 Booking, payments and finance

| Requirement | Actual implementation | Status |
| --- | --- | --- |
| Package and standalone hotel booking | Both services, holds, multi-room lines, price snapshot, tests | VERIFIED |
| Explicit, enforced status machine | `Booking.set_status()` writes history but accepts **any** status; admin can edit `status` directly | **RISK** — contradicts `BOOKING_WORKFLOW.md` and API `INVALID_TRANSITION` |
| Check-in, check-out, no-show lifecycle | Status values exist, but no transition rules, views, actions or tests | **MISSING** |
| Cancellation, penalty, refund and credit note | Cancellation policy by hotel/package, refund creation, credit note, tests | VERIFIED |
| Voucher with booking documents | No voucher model, generation or download; only financial PDFs are downloadable | **MISSING** |
| Reschedule, partial payment, instalments, group booking | Only a `rescheduled_from` field; no workflow or instalment/group support | MISSING (deferred) |
| Sandbox gateway, signed webhook, idempotency, allocation | Sandbox adapter, HMAC over five fields, unique event id, allocation/deallocation, tests | VERIFIED (sandbox) |
| Live gateway, refund rejection, webhook replay window | No live adapter; no `reject_refund`; signature has no timestamp window and covers canonical fields rather than the raw body | **PARTIAL/RISK** |
| Invoice, credit note, receipt PDFs | ReportLab documents, fiscal-year sequence, download authorization | VERIFIED |
| Reconciliation and ledger repair | `reconcile_payments()` returns counters; no automated repair or operator workflow | PARTIAL |

### 3.6 Agency and B2B

| Requirement | Actual implementation | Status |
| --- | --- | --- |
| Agency model, tiers, commission, memberships | `Agency`, `AgencyMembership`, `AgencyTier`, agency price book | VERIFIED |
| Agency self-registration, KYC and admin approval | Agencies are created in admin; no registration page, no KYC documents, no approval action | **MISSING** |
| Member invitation and self-service | Membership inline in admin only; no invitation token or member page | **MISSING** |
| Credit limit enforcement | `Agency.can_book()` exists but is **never called**; `credit_used` is never incremented | **RISK** |
| Agency ledger and statements | Statement is computed from `PaymentAllocation` on request; no ledger model, no export, no PDF | **PARTIAL** |
| Cross-agency data isolation | Booking/quote/portal views scope by owner or membership; no partner API to test | VERIFIED (HTML only) |
| Agency dashboard reporting | Counters on dashboard/bookings/statement | PARTIAL |

### 3.7 Admin, content, notifications and analytics

| Requirement | Actual implementation | Status |
| --- | --- | --- |
| Admin workflows and actions | Publish/archive, cost approval, refunds, holds, hotel verification, quote status | VERIFIED |
| Append-only audit log | `AuditEvent` refuses update/delete and is read-only in admin | VERIFIED |
| CMS pages, blog, FAQ, galleries, menus, banners, redirects | `cms` app is empty; only `SiteSetting` exists | **MISSING** |
| Reviews, moderation and verified-stay badges | `reviews` app is empty; no model, view or template | **MISSING** |
| Contact/enquiry capture and newsletter | No model, route or form | **MISSING** |
| Transactional email outbox | Eight English templates, Celery dispatch, retry counters | PARTIAL |
| In-app notifications, preferences, SMS/WhatsApp | No in-app centre, preferences or SMS adapter | **MISSING** |
| Search analytics, funnels, exports and reports | No `analytics` app, no event/search log, no export | **MISSING** |

### 3.8 API

| Requirement | Actual implementation | Status |
| --- | --- | --- |
| Public catalogue read API | Destination and hotel list/detail/availability endpoints with DRF throttles | VERIFIED |
| Package API | `packages/api_urls.py` has an empty `urlpatterns` | **MISSING** |
| Booking, payment, quote and inventory APIs | Those `api_urls.py` files are empty | **MISSING** |
| Token authentication, refresh and revocation | Only session authentication is configured | **MISSING** |
| OpenAPI 3.1 schema and generated docs | `drf-spectacular` is not a dependency | **MISSING** |
| Idempotency-Key, stable error envelope, API tests | No header handling and no API tests; `API_CONTRACTS.md` promises both | **RISK** |

### 3.9 Operations and performance

| Requirement | Actual implementation | Status |
| --- | --- | --- |
| Health and readiness | `/healthz`, `/readyz` with database, cache and broker probes | VERIFIED |
| Redis and Celery scheduled work | Four beat tasks executed by a real worker in Phase 04 | VERIFIED |
| Structured logging and request correlation | JSON/console logging, request id middleware | PARTIAL — no PII scrub |
| Public-page caching and query budgets | No view/fragment cache, no query-count tests | **MISSING** |
| Backups, restore drill, monitoring and error tracking | Commands documented, never executed here; no Sentry/metrics/alerting | **MISSING** |
| Deployment configuration | No Dockerfile, compose file or server configuration in the repository | **MISSING** (by design so far) |
| CSP and browser hardening | Headers present, but CSP allows `script-src 'unsafe-inline'` and `style-src 'unsafe-inline'`; HSTS is opt-in | PARTIAL/RISK |
| Load and concurrency beyond unit tests | No load test; only inventory/quote concurrency tests | MISSING |

## 4. Documentation drift found in this audit

| # | Document | Claim | Actual state |
| --- | --- | --- | --- |
| D-1 | `ROADMAP.md` | Phase 05 is Booking & Payments, Phase 06 Quotes & B2B | Both are already implemented; `PHASE_STATUS.md` places booking/payments in Phase 02 and quotes/B2B in Phase 03 |
| D-2 | `SECURITY.md` §6.1 | Passport and medical notes are encrypted at rest | Passport is plaintext; no medical-note field exists |
| D-3 | `API_CONTRACTS.md` | Package, booking, payment, quote and inventory APIs, tokens, OpenAPI, idempotency | Only destination and hotel read endpoints exist |
| D-4 | `SECURITY.md` §0a and `README.md` | PII scrubbing filter and CSP without unsafe inline script | No scrub filter; CSP allows inline script and style |
| D-5 | `PRD.md` §6 | Agency KYC, invitations, ledger, CMS, reviews, FAQ, analytics are **M** | None of those are implemented |
| D-6 | `README.md` §4 | 200 tests, 32 journeys, 208 assertions, 129 screenshots | 292 tests, 212 assertions, 130 screenshots in `QA_REPORT.md` |
| D-7 | `PHASE_STATUS.md` | Phase 05 "NOT STARTED", no Phase 05 scope | Correct status, but no plan, criteria or risk register existed before this audit |

## 5. Security and architecture assessment

**Verified strengths.** Argon2id passwords, single authentication backend,
TOTP MFA with encrypted secrets and rotation, single-use email tokens, account
and IP lockout, per-role session expiry, append-only audit rows, production
fail-closed settings, MySQL triggers for immutable versions, row-locked holds and
refunds, signed sandbox webhooks with idempotent event storage, ownership checks
on booking/payment/document pages, and no supplier cost on public pages.

**Open security risks.**

1. Passport numbers are stored and displayed in plaintext. This is the highest
   severity finding: the documentation says the opposite and the field is exposed
   in booking admin lists.
2. KYC, proof-of-payment and identity documents have no private storage,
   validation or retention policy. Hotel images are raw `ImageField` uploads with
   no magic-byte, dimension or re-encode validation.
3. `Booking.set_status()` has no legal-transition guard, so a cancelled or
   expired booking can be moved to any state by code or admin edit. There is no
   `INVALID_TRANSITION` rejection despite the contract.
4. Agency credit is not enforced; a B2B booking can exceed the credit limit and
   `credit_used` never moves.
5. The sandbox webhook signs a five-field canonical string rather than the raw
   body and has no timestamp freshness check. Acceptable only because no live
   gateway exists; it must not be carried to production unchanged.
6. The CSP permits inline scripts and styles, so its XSS mitigation is weaker
   than `SECURITY.md` implies.
7. There is no error tracking, no metrics, no backup execution and no restore
   drill in this environment. Production readiness is not claimed.

**Architecture.** The modular monolith, single settings module and MySQL-only
design are intact. No MongoDB, Prisma, Node backend or split settings were
introduced. New Phase 05 work must stay inside these boundaries.

## 6. Assumptions and non-claims

* Runtime evidence is the Phase 04 evidence already committed; this audit did not
  re-execute the 292 tests or browser QA.
* "Verified" means the code and existing tests agree, not that the behaviour was
  re-observed on 2026-12-03.
* No production readiness is claimed. No live payment, email, SMS or deployment
  credential exists in this repository.
* Phase 05 is a plan only. Nothing in this audit authorizes implementation.
