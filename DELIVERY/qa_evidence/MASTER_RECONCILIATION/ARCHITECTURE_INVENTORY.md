# Architecture Inventory

**Document:** 03/10 of the Master Reconciliation set
**Date:** 2026-12-08
**Method:** direct inspection of `atlas/settings.py`, `atlas/urls.py`, every
`apps/*` package, `templates/`, `static/`, `locale/`, `tests/`, `scripts/`.

---

## 1. Confirmed stack (no substitutions made)

| Layer | Implementation | Evidence |
|---|---|---|
| Language | Python 3.12 | `requirements.txt` header; runtime 3.12.3 |
| Framework | Django 5.2.19 LTS | `requirements.txt`, `manage.py`, settings |
| Database | MySQL 8.0 via `django.db.backends.mysql`, utf8mb4, strict sql_mode, READ COMMITTED | `settings.py` DATABASES |
| API | DRF 3.15 + drf-spectacular 0.30 (OpenAPI 3.1) | `REST_FRAMEWORK`, `SPECTACULAR_SETTINGS` |
| Templates | Django templates + Bootstrap 5 + HTMX + Alpine.js | `templates/base.html` |
| Admin | Jazzmin 3.0.5 | `JAZZMIN_SETTINGS`, `JAZZMIN_UI_TWEAKS` |
| Cache/queue | Redis 7 + Celery 5.4 (4 beat tasks) | `CELERY_BEAT_SCHEDULE` |
| PDF | ReportLab | `requirements.txt`, `apps/finance` |
| Auth | Custom user, email login, Argon2id, TOTP MFA, single-use email verification | `apps/accounts` |
| Money | Decimal strings with a sibling currency; `apps/core/money.py` | API serializers |

A **single** `atlas/settings.py` is retained with `DJANGO_ENV` branches and a
production fail-closed validator — the architecture the project documents and the
one this pass preserved.

## 2. Application map

| App | Responsibilities (from source) | Key modules |
|---|---|---|
| `core` | Enums, money, business dates (Asia/Dhaka), audit, permissions/roles, SEO, sitemaps, health, unified search + autocomplete, encrypted fields, idempotency, throttling, pagination, file validation | `api_search.py`, `search.py`, `seo.py`, `files.py`, `business_time.py` |
| `accounts` | User, roles, staff/customer profiles, TOTP + recovery codes, email verification, login throttling/lockout, session policy, API tokens | `services.py`, `totp.py`, `backends.py`, `session_policy.py` |
| `agencies` | Agency, memberships, B2B portal, KYC submission/review, invitations, credit limit + append-only ledger, credit holds, retention policy | `kyc.py`, `services.py`, `views.py` |
| `destinations` | Countries, destinations | `models.py`, `views.py` |
| `hotels` | Hotels, room types, meal plans, rates, property types | `models.py`, `services.py` |
| `inventory` | Per-night ledger, holds, room reservations, allotments, expiry tasks | `services.py`, `tasks.py` |
| `transport` | Transport services | `models.py`, `services.py` |
| `experiences` | Activities, guides, restaurants (package components) | `models.py` |
| `packages` | Packages, immutable versions, days, hotel/transport/activity components, departures (SCHEDULED/ON_REQUEST/…), cost sheets, publishing, readiness, immutability guards | `models.py`, `services.py`, `immutability.py`, `readiness.py` |
| `pricing` | B2C/B2B price books, segments, FX, coupons, price snapshots, price input hashing | `services.py`, `api_utils.py` |
| `quotes` | Quote requests, proposals, acceptance → booking conversion | `services.py`, `views.py` |
| `bookings` | Package/hotel/quote-converted bookings, lifecycle transitions, holds consumption, vouchers, documents, portal | `services.py`, `transitions.py`, `tasks.py` |
| `payments` | Sandbox gateway abstraction, signed webhooks, allocations, refunds | `gateways.py`, `services.py` |
| `finance` | Invoices, credit notes, numbering, PDF attachment | `services.py`, `models.py` |
| `notifications` | Outbox, channels, preferences, dispatch task, in-app centre | `tasks.py`, `channels.py` |
| `cms` | **Scaffold only** — `models.py` is 0 bytes, no URLs, no templates | — |
| `reviews` | **Scaffold only** — `models.py` is 0 bytes, no URLs, no templates | — |

## 3. URL surface (root)

* Unprefixed: `healthz/`, `readyz/`, `sitemap.xml`, `robots.txt`, `i18n/`, `admin/`, `api/v1/`.
* `i18n_patterns` with `prefix_default_language=True` under `/en/` and `/bn/`:
  `""` (core), `accounts/`, `destinations/`, `hotels/`, `packages/`, `booking/`,
  `payments/`, `portal/`, `agency/`, `quotes/`, `notifications/`.
* API v1 mounts auth, catalogue, commerce, partner, inventory, notifications,
  `search/autocomplete/`, OpenAPI schema, and (non-production only) Swagger/Redoc.

## 4. Data and integrity mechanisms

* **UUID public identifiers** on exposed models; sequential PKs never appear in URLs for commerce objects that expose one.
* **Generated column + unique index** for "one open KYC submission per agency" (MySQL has no partial unique index).
* **MySQL triggers** for published-package immutability (migrations `0004`, `0005`), verified by `tests/test_db_immutability*.py`.
* **Append-only credit ledger** with a manager/queryset that refuses `update()`/`delete()`.
* **Business dates** in Asia/Dhaka via `apps.core.business_time`, not UTC day boundaries.
* **Idempotency keys** on booking/payment/quote creation.

## 5. Front end

* `templates/` — 37 templates: hero home, search, destinations, hotels, packages,
  booking detail/pay/my-bookings, quotes, agency dashboard/bookings/statement/KYC,
  notifications, auth (login/signup/MFA/recovery/password reset), errors.
* `static/js/atlas.js` — progressive enhancement only (language auto-submit, HTMX
  CSRF, confirm dialogs, night counter, and **new** search autocomplete).
* `static/css/atlas.css` — design system incl. the hero; `admin.css` for Jazzmin.
* Bengali catalogue: `locale/bn/…` generated by `scripts/extract_i18n.py` from
  `scripts/bn_ui.py`, `bn_travel.py`, `bn_system.py`.

## 6. What this pass added (architecture-neutral)

| Addition | Layer | Note |
|---|---|---|
| `apps/agencies/forms.py` | form | KYC file collection only |
| `agency_kyc` view + `agency/kyc/` route + template | portal | uses existing `submit_kyc` service |
| Autocomplete block in `atlas.js` + markup in `search.html` + CSS | front end | calls the **existing** API |
| `tests/test_sw_remediation.py`, `tests/test_agency_kyc_portal.py` | tests | 15 new tests |

No new app, no new dependency, no new migration, no changed API contract.
