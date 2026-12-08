# System Architecture

**Project:** Atlas — International Travel Package Marketplace
**Document ID:** ARCH-001
**Phase:** 00 — Planning & Architecture
**Status:** Approved for Phase 01 planning
**Version:** 1.1
**Last updated:** 2026-11-27
**Revision:** 1.1 — BD-01 hotel inventory (shared room ledger), BD-02 hybrid costing
**Related:** `PRD.md`, `DATABASE_DESIGN.md`, `PACKAGE_ENGINE.md`, `BOOKING_WORKFLOW.md`, `SECURITY.md`, `DECISIONS.md`

---

## 1. Architectural drivers

These are the forces that actually shape the design. Everything below is traceable to one
of them.

| # | Driver | Consequence |
|---|---|---|
| D1 | Money must be reproducible years later | Immutable `PackageVersion`, frozen `PriceSnapshot`, no destructive edits on financial paths |
| D2 | Two booking modes with different lifecycles | Separate `quotes` and `bookings` modules, joined by an explicit conversion service |
| D3 | Two customer populations with hard isolation needs | Tenant-scoped data layer for agencies, enforced in selectors, not templates |
| D4 | Small team, single deployable | **Modular monolith**: one Django project, strict module boundaries, no microservices |
| D5 | Supplier APIs do not exist yet | Inventory is admin-maintained; integration is an adapter seam, not a dependency |
| D6 | Bangladeshi payments are partly manual | Payment verification is a first-class domain concept with its own states and audit |
| D7 | Bilingual public content | Translation at the model layer (`django-modeltranslation`), not a parallel content tree |
| D8 | Mobile-majority traffic, thin margins | Server-rendered HTML + HTMX; no SPA; aggressive fragment caching; query budgets |
| D9 | Financial correctness under concurrency | Row-level locking, holds with expiry, idempotency keys, DB-level constraints |
| D10 | Auditability for disputes | Append-only audit trail on every financial and status mutation |

---

## 2. Architecture style and rationale

### 2.1 Chosen style: modular monolith

A single Django project, one database, one deployment unit, split into **domain modules**
(Django apps) with explicit dependency direction and no cross-module writes except through
service functions.

**Why not microservices (rejected, see `DECISIONS.md` ADR-001):**
- Team size is single-digit; service-per-domain would multiply operational surface without
  a scaling need.
- Booking, pricing and payment correctness needs *transactional* consistency across
  inventory, booking and ledger. Distributed transactions would add sagas and eventual
  consistency to the one place where they are most expensive.
- The scaling driver (D8) is read traffic on public pages — solved by caching and indexing,
  not by service decomposition.
- Module boundaries already give the *option* to extract later (pricing and search are the
  only plausible first extractions, documented in §10).

**Boundary rules (enforced in CI):**

1. A module may import another module's `models` **only** for read-only relations it must
   join (declared FKs). Cross-module *writes* must go through the owning module's
   `services/` function.
2. `selectors/` are read-only query functions. Views, API views, admin and tasks never
   build complex cross-module querysets inline.
3. `services/` own transactions and business invariants. Views are thin: validate → call
   service → render.
4. `tasks/` only orchestrate; they call the same services the web layer calls.
5. No module imports from `api/` or `admin/` of another module.
6. `core` may be imported by everyone; `core` imports no domain module.

Enforcement: `import-linter` contracts in CI (forbidden-module contract plus an
independence contract for leaf modules) — configured in Phase 01.

### 2.2 Layered structure inside every module

```
apps/<module>/
├── models.py            # persistence + invariants that must hold at DB level
├── selectors.py         # read-side queries (no writes)
├── services/            # write-side use cases, each function = one transaction
│   ├── __init__.py
│   └── <use_case>.py
├── forms.py             # admin/public forms (validation only)
├── views/               # HTML views (public, customer, partner)
├── api/                 # DRF serializers, viewsets, routers
├── admin/               # Jazzmin-configured ModelAdmin classes
├── tasks.py             # Celery tasks (thin)
├── choices.py           # enums (TextChoices) — single source of truth
├── permissions.py       # role/object permission helpers
├── urls.py
├── migrations/
└── tests/
    ├── test_models.py
    ├── test_services_<use_case>.py
    ├── test_selectors.py
    └── test_api.py
```

Rules that keep this honest:

- **No business logic in `admin.py`.** Admin calls services for anything that mutates money,
  status or capacity. Admin `save_model` is used only for audit annotation.
- **No business logic in templates.** Price breakdowns arrive pre-computed.
- **`choices.py` is the only place enum values are written.** Strings are never compared
  literally outside it.

---

## 3. System context (C4 level 1)

```mermaid
graph TB
    subgraph Actors
        B2C[B2C Traveller<br/>web, mobile browser]
        B2B[B2B Agency User<br/>web]
        STAFF[Atlas Staff<br/>admin panel]
    end

    ATLAS["Atlas Platform<br/>Django modular monolith<br/>HTML + HTMX + DRF"]

    subgraph External
        GW[Payment Gateway<br/>cards / mobile wallet]
        BANK[Bank transfer<br/>manual proof]
        MAIL[Email provider]
        SMS[SMS / WhatsApp provider<br/>planned]
        MAPS[Map tiles]
        CDN[Object storage + CDN]
    end

    B2C -->|HTTPS| ATLAS
    B2B -->|HTTPS| ATLAS
    STAFF -->|HTTPS| ATLAS

    ATLAS -->|initiate + verify| GW
    GW -->|signed webhook| ATLAS
    ATLAS -->|statement review| BANK
    ATLAS -->|transactional| MAIL
    ATLAS -.->|planned| SMS
    ATLAS -->|tiles| MAPS
    ATLAS -->|media read/write| CDN
```

**Trust boundaries.** Browser ↔ Atlas is untrusted. Gateway ↔ Atlas webhooks are
signature-verified and idempotent. Staff admin is a separate trust zone with MFA and IP
allow-listing in production. Agency users are *authenticated but not trusted* for scope —
every query is re-scoped server-side.

---

## 4. Container view (C4 level 2)

```mermaid
graph TB
    subgraph Client
        WEB[Browser<br/>Bootstrap 5 + HTMX + Alpine]
    end

    subgraph "Atlas application server (single deployable)"
        WS[WSGI/ASGI app<br/>gunicorn + uvicorn worker]
        ADMIN[Django admin<br/>Jazzmin]
        HTML[Django templates<br/>public / customer / partner]
        DRF[DRF API<br/>/api/v1]
        SVC[Service layer<br/>transactions + invariants]
    end

    subgraph "Async workers"
        CW[Celery worker<br/>default, mail, reports, media]
        CB[Celery beat<br/>schedules]
    end

    subgraph Data
        MYSQL[(MySQL 8.0<br/>InnoDB, utf8mb4)]
        REDIS[(Redis<br/>cache + broker + locks)]
        MEDIA[(Object storage<br/>private + public buckets)]
    end

    WEB -->|HTTPS| WS
    WS --> HTML
    WS --> ADMIN
    WS --> DRF
    HTML --> SVC
    DRF --> SVC
    ADMIN --> SVC
    SVC --> MYSQL
    SVC --> REDIS
    SVC -->|enqueue| REDIS
    CB -->|schedule| REDIS
    REDIS -->|consume| CW
    CW --> MYSQL
    CW --> MEDIA
    SVC --> MEDIA
```

**Deployment unit:** one Django process group (web), one worker group, one beat process,
MySQL primary, Redis, object storage. Scale-out is horizontal on web and workers.

---

## 5. Runtime view — request lifecycles

### 5.1 Public HTML page (cached)

```mermaid
sequenceDiagram
    participant B as Browser
    participant M as LocaleMiddleware
    participant V as View
    participant S as Selector
    participant C as Redis cache
    participant DB as MySQL

    B->>M: GET /en/destinations/bali
    M->>M: resolve language + timezone + currency
    M->>V: request with locale context
    V->>C: get fragment key (page, locale, currency, version)
    alt cache hit
        C-->>V: rendered fragment
    else cache miss
        V->>S: fetch destination + packages + reviews (query budget)
        S->>DB: indexed queries
        DB-->>S: rows
        S-->>V: DTOs
        V->>C: set fragment (TTL + version-stamped key)
    end
    V-->>B: HTML (no JS required to render content)
```

Cache keys are stamped with a **catalogue version counter** in Redis, incremented whenever a
package version is published or a destination/CMS page is saved. That avoids fragile
per-object key surgery.

### 5.2 HTMX interaction (price widget, filters, hold)

```mermaid
sequenceDiagram
    participant B as Browser (HTMX)
    participant V as View
    participant P as PricingService
    participant DB as MySQL

    B->>V: GET /packages/bali-7d/price?date=2026-03-14&a=2&c=1 (HX-Request)
    V->>P: quote_price(version, date, pax, addons, currency)
    P->>DB: price book + season + rules
    P-->>V: PriceBreakdown DTO
    V-->>B: HTML fragment (price panel)
```

Rules: HTMX endpoints return **HTML fragments only**, never JSON, and are excluded from
public caching. Any HTMX endpoint that mutates state requires CSRF and is rate-limited.

### 5.3 API request

`/api/v1/...` → DRF authentication (session for same-origin, JWT for clients) → throttling
→ permission class (role + object scope) → serializer validation → service call →
serializer response. Errors use the single envelope in `API_CONTRACTS.md` §4.

---

## 6. Django project and app structure

### 6.1 Repository layout

```
atlas/
├── manage.py
├── pyproject.toml
├── .env.example
├── docker-compose.dev.yml          # MySQL 8.0 + Redis for local dev
├── config/
│   ├── settings/
│   │   ├── base.py                 # shared
│   │   ├── local.py                # local-first defaults
│   │   ├── test.py
│   │   └── production.py           # documented, not deployed in Phase 00
│   ├── urls.py                     # root URLConf, i18n_patterns, api mount
│   ├── celery.py
│   ├── asgi.py
│   └── wsgi.py
├── apps/
│   ├── core/
│   ├── accounts/
│   ├── partners/
│   ├── geography/
│   ├── inventory/                # catalogue + rooms/ subpackage (ledger, reservations, allotments)
│   ├── packages/
│   ├── pricing/
│   ├── availability/
│   ├── bookings/
│   ├── quotes/
│   ├── payments/
│   ├── cms/
│   ├── reviews/
│   ├── notifications/
│   ├── analytics/
│   ├── audit/
│   └── api/
├── templates/
│   ├── base.html
│   ├── components/                 # reusable partials
│   ├── public/
│   ├── customer/
│   ├── partner/
│   └── emails/
├── static/
│   ├── src/                        # tailwind/scss entry if used, JS entry
│   └── dist/                       # built assets (git-ignored)
├── locale/
│   ├── en/LC_MESSAGES/
│   └── bn/LC_MESSAGES/
├── docs/                           # this Phase 00 set
└── tests/                          # cross-module integration tests
```

### 6.2 Module responsibilities

| App | Owns | Depends on | Key models |
|---|---|---|---|
| `core` | Abstract base models, enums shared across modules, audit writer, money/currency utilities, outbox, ID generation, mixins | — | `TimeStampedModel`, `SoftDeleteModel`, `UUIDModel`, `MoneyMixin`, `OutboxEvent` |
| `accounts` | Users, staff profiles, customer profiles, role registry, auth flows, sessions policy, MFA for staff | core | `User`, `CustomerProfile`, `StaffProfile`, `LoginAttempt` |
| `partners` | Agencies, members, agency price rules, agency ledger, KYC documents, invitations | accounts, core, pricing (read) | `Agency`, `AgencyMember`, `AgencyPriceRule`, `AgencyLedgerEntry`, `AgencyDocument` |
| `geography` | Countries, regions, cities, destinations, attractions | core, cms (media) | `Country`, `Region`, `City`, `Destination`, `Attraction` |
| `inventory` | Suppliers, hotels, hotel facilities, room types, room rates, meal plans, restaurants, meal packages, transport, transfers, guides, activities, activity schedules — **and the room inventory ledger**: nightly counters, blocks, reservations, allotments | core, geography, pricing (season FK only) | `Supplier`, `Hotel`, `HotelFacility`, `RoomType`, `RoomRate`, `MealPlan`, `MealPackage`, `TransportOption`, `Transfer`, `Guide`, `Activity`, `ActivitySchedule`, `RoomInventoryDay`, `RoomInventoryBlock`, `RoomReservation`, `RoomAllotment` |
| `packages` | Package, package versions, days, day components, terms, add-ons, cancellation policies, publication | geography, inventory, pricing (link only) | `Package`, `PackageVersion`, `PackageDay`, `PackageDayHotel`, `PackageDayMeal`, `PackageDayTransport`, `PackageDayActivity`, `PackageDayGuide`, `PackageTerm`, `PackageAddOn`, `CancellationPolicy` |
| `pricing` | Currencies, FX rates, seasons, price books, price rules, tax rules, commission rules, coupons, price snapshots, the pricing engine — **and costing**: cost sheets, cost components, markup/margin, override log | packages (read), partners (read), inventory (rate reads) | `Currency`, `ExchangeRate`, `Season`, `PriceBook`, `PriceRule`, `TaxRule`, `CommissionRule`, `Coupon`, `CouponRedemption`, `PriceSnapshot`, `PackageCostSheet`, `PackageCostComponent`, `PackagePricing`, `PricingOverrideLog` |
| `availability` | Departures, capacity, holds, blackout dates | packages | `PackageAvailability`, `AvailabilityHold`, `BlackoutDate` |
| `bookings` | Booking aggregate (package **and** hotel), travellers, items, hotel room lines, status history, cancellations, documents, notes | packages, pricing, availability, inventory (room reservations), payments (read) | `Booking`, `BookingTraveler`, `BookingItem`, `BookingRoom`, `BookingStatusHistory`, `Cancellation`, `BookingDocument` |
| `quotes` | Quote requests, quotes, revisions, line items, messages, conversion to booking | packages, pricing, partners | `QuoteRequest`, `Quote`, `QuoteLineItem`, `QuoteMessage` |
| `payments` | Payment providers, payments, attempts, proofs, refunds, invoices, webhook events, ledger | bookings | `PaymentProvider`, `Payment`, `PaymentAttempt`, `PaymentProof`, `Refund`, `Invoice`, `WebhookEvent`, `LedgerEntry` |
| `cms` | Media assets, pages, blog, galleries, FAQ, menus, banners, site settings, redirects, enquiries | core | `MediaAsset`, `Page`, `BlogPost`, `BlogCategory`, `Tag`, `Gallery`, `FAQ`, `MenuItem`, `Banner`, `SiteSetting`, `Redirect`, `ContactEnquiry` |
| `reviews` | Reviews, media, staff responses, moderation | bookings, packages | `Review`, `ReviewResponse` |
| `notifications` | Templates, notifications, preferences, channel adapters | accounts | `NotificationTemplate`, `Notification`, `NotificationPreference` |
| `analytics` | Event capture, search logs, daily aggregates, report exports | all (read) | `AnalyticsEvent`, `SearchQueryLog`, `DailyMetric`, `ReportExport` |
| `audit` | Append-only audit events, admin action mirror, login attempts view | core, accounts | `AuditEvent` |
| `api` | DRF router composition, versioning, shared pagination/filtering/throttle/exception handling | all `api/` packages | — (no models) |

**Deliberate non-modules.** No `search` app at GA — search is `selectors` + MySQL indexes
(`DECISIONS.md` ADR-011). No `finance` app — the ledger lives in `payments` with the agency
ledger in `partners`, because both are transaction-adjacent.

### 6.3 Module dependency graph

```mermaid
graph TD
    core[core]
    accounts[accounts]
    audit[audit]
    cms[cms]
    geo[geography]
    inv[inventory]
    pkg[packages]
    prc[pricing]
    avl[availability]
    bkg[bookings]
    qts[quotes]
    pay[payments]
    prt[partners]
    rev[reviews]
    notif[notifications]
    anl[analytics]
    api[api]

    accounts --> core
    audit --> core
    audit --> accounts
    cms --> core
    geo --> core
    geo --> cms
    inv --> core
    inv --> geo
    pkg --> inv
    pkg --> geo
    prc --> pkg
    prc --> inv
    prc --> prt
    avl --> pkg
    bkg --> pkg
    bkg --> prc
    bkg --> avl
    qts --> pkg
    qts --> prc
    qts --> prt
    pay --> bkg
    prt --> accounts
    prt --> prc
    rev --> bkg
    notif --> accounts
    anl --> core
    api --> bkg
    api --> qts
    api --> pay
    api --> prc
    api --> pkg
    api --> prt
```

Cycles are forbidden. `pricing` reading `partners` and `partners` reading `pricing` is the
one risky pair: resolved by keeping **commission rules in `pricing`** and agency
*references* only (FK) in `partners`; `partners` never imports `pricing.services`.

---

## 7. Data access patterns

| Pattern | Where | Notes |
|---|---|---|
| Selectors | All read paths | Return querysets or lightweight dataclasses; `select_related`/`prefetch_related` mandatory on list views |
| Services | All write paths | One public function per use case, `@transaction.atomic`, explicit locking |
| DTOs | Pricing, booking summary | Frozen dataclasses so templates can't mutate money |
| Snapshots | Booking, quote | JSON copy of the computed breakdown, never recomputed for display |
| Soft delete | CMS, geography, inventory | `is_deleted` + filtered default manager; never soft-delete bookings or payments |
| Hard delete | Draft packages/versions only | Published versions and financial rows are never deleted |

**Query budget.** Public list pages ≤ 25 queries; package detail ≤ 40; checkout ≤ 30.
Enforced by a test helper that fails when exceeded (`TESTING_STRATEGY.md` §6).

---

## 8. Asynchronous processing

### 8.1 Why Celery + Redis

Emails, PDF rendering, exports, expiry sweeps and webhook post-processing must not block a
request. Redis serves as broker, result backend, cache and lock store — one dependency, three
roles, acceptable for this scale.

### 8.2 Queues and routing

| Queue | Concurrency | Tasks |
|---|---|---|
| `critical` | 4 | Payment webhook processing, booking confirmation, hold release |
| `default` | 8 | Notifications, status emails, audit fan-out |
| `documents` | 2 | Invoice/voucher PDF generation |
| `reports` | 2 | CSV/XLSX exports, scheduled reports |
| `media` | 2 | Image derivatives, checksum verification |
| `maintenance` | 1 | Expiry sweeps, metric rollups, cache version bumps |

### 8.3 Scheduled jobs (Celery beat)

| Schedule | Job |
|---|---|
| every 1 min | `availability.release_expired_holds` |
| every 5 min | `bookings.expire_unpaid_bookings` |
| every 15 min | `quotes.expire_stale_quotes` |
| hourly | `payments.reconcile_pending_payments` (queries provider status) |
| daily 02:00 | `pricing.snapshot_fx_rates` (if a rate source is configured) |
| daily 02:30 | `analytics.rollup_daily_metrics` |
| daily 03:00 | `bookings.send_departure_reminders` (T-7, T-2) |
| weekly | `partners.generate_agency_statements` |
| weekly | `core.prune_expired_idempotency_keys` |

### 8.4 Transactional outbox

Any state change that must trigger a side effect writes an `OutboxEvent` row **in the same
transaction** as the business write. A relay task drains it. This guarantees no "booking
confirmed but no email" and no "email sent for a rolled-back booking".

```mermaid
sequenceDiagram
    participant S as BookingService
    participant DB as MySQL
    participant R as Relay task
    participant Q as Celery queue
    participant W as Worker

    S->>DB: BEGIN; insert booking; insert outbox event; COMMIT
    R->>DB: poll unpublished outbox rows (SKIP LOCKED)
    R->>Q: enqueue task with event id
    R->>DB: mark published
    Q->>W: deliver
    W->>W: send email / render invoice
```

Idempotency: consumers are keyed on `OutboxEvent.id` and dedupe via
`Notification.dedupe_key` / `Invoice.booking_id`.

---

## 9. Caching strategy

| Layer | What | TTL | Invalidation |
|---|---|---|---|
| Full-page fragment cache | Public country/destination/package list fragments | 10 min | Catalogue version counter |
| Object fragment | Price widget for a package+date+pax hash | 2 min | Price book save bumps counter |
| Queryset cache | Country list, meal plans, currencies, site settings | 1 h | Model save signal |
| Session cache | Redis session backend | session | n/a |
| Rate limit counters | Redis | window | n/a |
| Distributed locks | Redis (`booking:{id}`, `hold:{id}`) | short | released in `finally` |
| Room availability | **Not cached** — read from `RoomInventoryDay` | n/a | n/a |
| Hotel search result page | Fragment cache keyed by destination + dates + occupancy | 60 s | TTL only; a stale room count is corrected at reservation |

**Never cached:** prices inside checkout, payment status, availability counts, agency-scoped
data, anything personalized. Cache keys for public pages include locale, currency and
catalogue version — never a session or user id.

---

## 10. Scalability plan

**Year 1 target:** 5,000 packages, 1,000 bookings/day, 250k inventory rows, ~150k monthly
visits. This fits comfortably on one MySQL primary with one read replica.

Ordered levers, applied only when measured:

1. **Caching and query budgets** — cheapest; done from day one.
2. **Index tuning** — composite indexes on filter+sort paths (`DATABASE_DESIGN.md` §12).
3. **Read replica** — route public selectors to a replica via a database router; admin and
   all writes stay on primary. Requires read-your-writes discipline on checkout.
4. **Separate worker pools per queue** — already modeled.
5. **Denormalized read models** — a `PackageSearchIndex` table (or materialized
   `package_listing` table) refreshed on publish, for filter-heavy listing pages.
6. **Media offload** — public media to CDN; private documents stay in a private bucket with
   signed URLs.
7. **Extraction candidates** (only if measured): `pricing` (pure, stateless, CPU-bound) and
   search. Both have clean seams; neither is needed at launch.

**Explicitly deferred:** sharding, multi-region writes, CQRS event sourcing, Kafka.

**Room inventory is the one table that grows by calendar, not by traffic.** 9,000 room types ×
730 nights ≈ 6.6M rows, which is deliberate: it converts an unsolvable range-lock problem into
an ordinary indexed row lookup. It stays cheap because each row is ~40 bytes and is touched
once per booking night. If it ever becomes hot, the lever is a narrower materialised horizon
(90 days of open counters, the rest derived), not a different model.

---

## 11. Requirement → module matrix

| Requirement group | Modules |
|---|---|
| FR-GEO-01…07 | `geography`, `cms`, `api` |
| FR-INV-01…22 | `inventory`, `geography`, `pricing`, `api` |
| FR-HTL-01…16 | `inventory`, `pricing`, `bookings`, `quotes`, `api` |
| FR-PKG-01…14 | `packages`, `inventory`, `pricing`, `availability` |
| FR-PRC-01…20 | `pricing`, `payments`, `partners`, `inventory` |
| FR-BKG-01…12 | `bookings`, `availability`, `payments`, `quotes`, `notifications` |
| FR-B2B-01…10 | `partners`, `pricing`, `bookings`, `quotes` |
| FR-CMS-01…10 | `cms`, `reviews` |
| FR-I18N-01…08 | cross-cutting (`config`, `core`, `cms`, `geography`, all translatable models) |
| FR-NOT-01…03 | `notifications` |
| FR-ANL-01…04 | `analytics` |
| FR-OPS-01…04 | `audit`, all `admin/`, `analytics` |

---

## 12. Cross-cutting concerns

| Concern | Implementation |
|---|---|
| Configuration | `django-environ`; no secrets in repo; `.env.example` documents every key |
| Static files | Manifest storage in production, plain in dev |
| Media | `django-storages` (S3-compatible) in production, filesystem in dev; public vs private buckets |
| Logging | Structured JSON logs, request id correlation, separate `audit` and `security` loggers |
| Error tracking | Sentry SDK, optional DSN, PII scrubbing configured |
| Health checks | `/healthz` (process), `/readyz` (DB + Redis), `/status/` (staff-only detail) |
| Feature flags | DB-backed `FeatureFlag` in `core` (simple boolean + rollout note), no third-party dependency |
| Time | Store UTC (`USE_TZ=True`) and keep `TIME_ZONE = "UTC"`; convert at render using destination or customer timezone. **Business eligibility** (package discovery, departure dates, future booking cutoff) uses the single fixed `Asia/Dhaka` business date from `apps/core/business_time.py` |
| Money | `Decimal` only; currency code on every amount; no floats anywhere, including JS (use integer minor units in the browser) |
| IDs | Internal `BigAutoField` PKs; `public_id` UUID for anything exposed in a URL |
| Localization | `django-modeltranslation` for content, `gettext` for UI strings, `/en/` `/bn/` prefixes |

---

## 13. Technical risk register

| ID | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| R-01 | Overselling a departure under concurrent checkout | Medium | High | `select_for_update()` on availability rows; `booked + held <= capacity` CHECK; holds with expiry; concurrency tests with parallel transactions |
| R-02 | Pricing drift — displayed price ≠ charged price | Medium | High | Server-side recompute at hold creation; snapshot frozen at payment initiation; checkout rejects if snapshot hash changes |
| R-03 | Cross-agency data leakage | Low | Critical | Mandatory agency scoping in selectors; object-permission tests for every partner endpoint; no client-supplied agency ids accepted |
| R-04 | Unverified payment confirms a booking | Medium | Critical | Separate `payment_status` and `booking_status`; confirmation guard requires `VERIFIED` payment or explicit finance approval with audit row |
| R-05 | Package edits corrupt historical bookings | Medium | High | Immutable published versions; bookings FK to version, not package; snapshots for price |
| R-06 | MySQL full-text search weak for Bengali | High | Medium | Use DB filtering + curated synonyms for GA; log zero-results; plan external search engine later (`DECISIONS.md` ADR-011) |
| R-07 | Decimal/FX rounding disputes | Medium | Medium | Single rounding policy, line-level rounding, FX rate stored at 10 dp and disclosed with 6 dp, breakdown shown to customer |
| R-08 | Celery/Redis outage loses notifications | Medium | Medium | Outbox pattern; retries with backoff; dead-letter queue; booking confirmation never depends on email delivery |
| R-09 | Manual payment fraud (forged proof) | Medium | High | Finance-only verification, mandatory proof file, duplicate-transaction detection, audit trail, bank statement reconciliation task |
| R-10 | Webhook replay / duplicate credit | Medium | High | Signature verification + `WebhookEvent.event_id` unique + idempotency keys |
| R-11 | Admin panel becomes a business-logic swamp | High | Medium | Services-only mutation rule; admin code review checklist; no `save()` side effects |
| R-12 | i18n content gaps (BN missing) | High | Medium | Publication guard requires required translated fields; fallback to EN with a visible notice; translation coverage report |
| R-13 | N+1 queries degrade listing pages | High | Medium | Query budget tests; `select_related`/`prefetch_related` conventions; `django-debug-toolbar` in local |
| R-14 | Timezone errors on departure dates | Medium | Medium | Store dates as `DateField` (no TZ), datetimes as UTC; display via destination TZ; eligibility uses the fixed `Asia/Dhaka` business date (`business_today()`); tests around midnight boundaries |
| R-15 | Media/private document exposure | Low | High | Private bucket, signed URLs, content-type validation, no direct `/media/` serving in production |
| R-16 | Scope creep into supplier integrations | High | Medium | Explicit out-of-scope list; adapter seam documented; no supplier API assumed |
| R-17 | Single-database write bottleneck at peak | Low (yr 1) | Medium | Read replica path ready; hot tables (availability, bookings) are narrow; measure before splitting |
| R-18 | Regulatory/tax changes (BD VAT, withholding) | Medium | Medium | Tax rules data-driven per country, not hard-coded; finance owns rule data |
| R-19 | Double-booking a room across package and standalone channels | Medium | Critical | One room ledger for both channels; per-night rows locked in ascending date order; CHECK constraint; reconciliation with alerting (`PACKAGE_ENGINE.md` §9.6) |
| R-20 | Room counter drift after partial failures | Medium | High | Counters changed only inside the reservation transaction; nightly reconciliation compares against reservations and alerts before repairing |
| R-21 | Unreleased allotment silently blocks sellable rooms | Medium | Medium | Release task at T−N, drift check on active allotments past their release window, admin calendar shows held vs consumed |
| R-22 | Cost or margin leaking to customers or agencies | Low | Critical | Serializer allow-lists, contract tests asserting key absence, permission-gated cost views, no cost columns in any export except finance |
| R-23 | Cost sheet and storefront price drift | Medium | High | Publication requires `PriceRule` reconciliation with `PackagePricing.b2c_selling_price` (`VR-26`); derived rules generated from the approved price, never hand-typed twice |
| R-24 | Override abuse / unaudited manual pricing | Medium | High | Append-only `PricingOverrideLog` with mandatory reason, segregation of duties, approval permission, negative-margin block |

Full mitigations and acceptance tests: `SECURITY.md` §10 and `TESTING_STRATEGY.md` §8.

---

## 14. Environments and local-first workflow

| Environment | Purpose | Data |
|---|---|---|
| `local` | Developer machine, docker-compose MySQL 8.0 + Redis | Seeded reference data only (currencies, countries, meal plans, roles) — **no fake bookings** |
| `test` | CI, MySQL test database (never SQLite) | Factories per test |
| `staging` | Pre-release verification (Phase 07+) | Anonymized subset |
| `production` | Live | Real |

`local` settings: `DEBUG=True`, emails to console, Celery eager mode optional,
`django-debug-toolbar`, storage on filesystem, no external network calls required.

Deployment is **not** part of Phase 00 and is not configured here.

---

## 15. What Phase 00 deliberately does not decide

Recorded so Phase 01 does not silently assume them — see `DECISIONS.md` §5 (open questions):

- Exact payment gateway provider and its webhook contract.
- Whether Bengali content is authored in admin or imported from a CMS export.
- Whether agencies pay per booking or on statement (credit terms).
- Final search backend (deferred; DB-first).
- Whether child pricing is age-banded per package or globally configured.

Each has a recommended default in `DECISIONS.md` so implementation can proceed without
blocking, but each needs business sign-off before the relevant phase.


---

## 16. Audit remediation architecture notes (2026-11-30)

### 16.1 One settings module
`atlas/settings.py` is the only settings module. `DJANGO_ENV` (`dev`/`test`/`prod`)
selects small explicit branches (debug defaults, cache backend, session backend,
email backend, Celery eager mode, cookie security). There is no settings package
and no split module, so deployment configuration is auditable in one file.

### 16.2 Package-version immutability (defence in depth)
`apps/packages/immutability.py` provides the shared guard:

One policy covers both frozen states: `IMMUTABLE_VERSION_STATUSES` is
`("PUBLISHED", "ARCHIVED")` and every guard below reads it.

1. `PackageVersion.save()` compares every business column with the stored row and
   refuses changes in either state. PUBLISHED → ARCHIVED is allowed; a direct
   DRAFT→PUBLISHED save and ARCHIVED → DRAFT/PUBLISHED are refused. Only
   `publish()` and `archive()` perform lifecycle moves.
2. `PackageVersionQuerySet` refuses bulk deletes, any bulk `status` write and
   writes to immutable columns for both states; `bulk_create()` cannot create a
   version directly as PUBLISHED/ARCHIVED.
3. `PublishedVersionChild` (days, hotel/transport/activity/meal/guide components)
   blocks `save`, `delete`, `queryset.update`, `queryset.delete`,
   `bulk_create` and `bulk_update` while the parent version is PUBLISHED or
   ARCHIVED.
4. Cost sheet, cost components and pricing are frozen by the same
   `version_is_immutable()` database check (never a cached relation), including
   their queryset and bulk paths.
5. Admin: immutable versions render read-only, inlines lose add/change/delete,
   cost sheets and pricing become read-only, and `Package.status`/
   `current_version` are not hand-editable.
6. Migration `packages.0005_archived_version_immutability` installs MySQL
   triggers that refuse INSERT/UPDATE/DELETE for children of PUBLISHED and
   ARCHIVED versions, so raw SQL and database-console edits are blocked too.

Deliberate exception: `PackageDeparture` rows stay operational (seats are booked,
held, released, cancelled) and the package's merchandising flags
(`is_featured`, `sort_order`) remain writable. Those fields are not part of what
a historical booking bought.

### 16.3 Quote acceptance
`accept_and_convert_quote()` is the single entry point: `select_for_update` on the
quote, re-check state/expiry under the lock, accept, then create the booking,
snapshot, hold and travellers inside the same transaction. `Booking.quote` is a
`OneToOneField`, so MySQL itself rejects a second booking. A retry returns the
existing booking instead of double-charging inventory.

### 16.4 Public visibility
Only `Package.status=PUBLISHED` **and** `current_version.status=PUBLISHED` is
public. The catalogue queryset, package detail and booking service all enforce
both conditions; a package row flipped to PUBLISHED without a published version
stays invisible.

### 16.5 On-request departures (PRE-2A-01)
`PackageDeparture.is_bookable` means **instantly bookable**: a departure is
bookable only when its status is `SCHEDULED` and seats remain, so an `ON_REQUEST`
departure is discoverable but never instantly bookable. `create_package_booking`
holds the single enforcement point: it rejects `ON_REQUEST` beside the
`CANCELLED`/`SOLD_OUT` guards, before any capacity read, price snapshot, hold,
room reservation, `held_seats` increment or `Booking` row, and raises
`DepartureOnRequest` (`409 DEPARTURE_ON_REQUEST`). The web booking view, the
customer booking API, the partner booking API and the package price API all map
that one exception — the APIs adding `quote_request_url` — so a customer or
agency is routed to the enquiry form instead of a dead end. The pay view and
payment API surface the same guard from `start_payment`, which refuses a pending
booking on an `ON_REQUEST` departure before any payment row or gateway call.
Existing `ON_REQUEST` bookings are never rewritten: no automatic cancellation,
confirmation, repricing or quote conversion (OD-02), and any remediation needs a
separate owner decision. There is no new booking state, column or migration.

### 16.6 MFA middleware
`apps.accounts.middleware.MFAEnforcementMiddleware` runs after
`AuthenticationMiddleware`. For roles in `User.requires_mfa` (all staff roles plus
`AGENCY_OWNER`/`AGENCY_FINANCE`) every request except the MFA/logout/verify/static
fragments requires `session["mfa_verified_user_id"] == user.pk`. Unenrolled users
are redirected to setup; enrolled users to verification.


## 17. Round-2 security and publication architecture

- **Publishing transaction.** `PackageVersion.publish()` uses
  `transaction.atomic()` and `SELECT … FOR UPDATE` on both the version and its
  package. Readiness runs against the locked version; the version status,
  publication timestamp/actor, `Package.current_version`, `Package.status` and
  `Package.published_at` commit together. A failure rolls back the whole
  publication; a concurrent attempt waits and then observes PUBLISHED.
- **TOTP encryption.** `apps/accounts/crypto.py` wraps
  `cryptography.fernet.MultiFernet`. `TOTPDevice.secret` holds prefixed
  ciphertext; `raw_secret` decrypts only in memory. `TOTP_ENCRYPTION_KEY` is the
  primary key, `TOTP_ENCRYPTION_KEY_OLD` supports rotation, and
  `manage.py encrypt_totp_secrets` migrates legacy plaintext rows. Production
  startup requires an explicit key; development/test derive a deterministic key
  from `SECRET_KEY` and never claim production safety.
- **Production validation.** `atlas/settings.py::_validate_production` runs at
  import for `DJANGO_ENV=prod` and raises `ImproperlyConfigured` for development
  secrets/passwords, missing hosts, HTTP CSRF origins, missing TOTP key, console
  email, insecure cookies, or an inconsistent HTTPS/HSTS configuration.
- **Session policy.** `apps/accounts/session_policy.py` applies 8 h idle to
  staff/agency-finance and 30 d idle to customers at login, and logs sensitive
  roles out after 12 h absolute. The global `SESSION_COOKIE_AGE` is only a
  fallback for sessions created outside the login views.
- **Guest checkout.** Disabled. `ALLOW_GUEST_CHECKOUT=False`,
  `assert_email_verified(None)` raises, and checkout views are `login_required`.
