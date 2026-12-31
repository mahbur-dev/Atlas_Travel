# Atlas — Travel Package Marketplace

A Django 5 marketplace for international travel packages and hotel stays, deployed on
SQLite (MySQL-ready): package
authoring and versioning, cost sheets with audited manual overrides, a shared per-night room
inventory ledger, B2C and agency (B2B) pricing, package/hotel/quote booking paths, a sandbox
payment gateway with signed webhooks, invoices, refunds and credit notes.

This repository contains the Phase 00 documentation set (`docs/`) plus the working
implementation built through Phase 05. Phase 05 is **complete** (WP-05.1 to
WP-05.8 verified). Phase 06 planning is approved under the package-led model
(A-06-8..A-06-15); WP06.1 is **accepted** and later work is **not authorized for
implementation**. See `docs/PHASE_06_PLAN.md`, `docs/PHASE_06_OWNER_DECISIONS.md`
and `docs/PHASE_STATUS.md`.

---

## 1. Stack

| Layer | Choice |
|---|---|
| Language | Python 3.12 |
| Framework | Django 5.2.19 LTS (single `atlas/settings.py`, env-driven; i18n under `/en/` and `/bn/`) |
| Database | SQLite for the cPanel deployment; MySQL 8.0 when it moves (`docs/SQLITE_TO_MYSQL_MIGRATION.md`) |
| Cache / queue | Redis 7 + Celery 5.4 (`kombu==5.4.2`, `redis==5.3.1`) |
| Admin | django-jazzmin |
| Payments | Local sandbox gateway and SSLCommerz sandbox adapter — live payments not activated |
| Documents | ReportLab PDFs (invoices, credit notes) |
| Tests | pytest + pytest-django (535 passed, 3 skipped at WP06.1 acceptance) and a Playwright browser QA harness |

No deployment target, secret or live payment credential is part of this repository.

---

## 2. Layout

```
atlas/               settings (base/dev/test), Celery app, URLs, WSGI/ASGI
apps/
  accounts/          email-login user, roles, staff/customer profiles, audit
  destinations/      countries, destinations
  hotels/            hotels, room types, rates, meal plans
  inventory/         per-night ledger, holds, reservations, allotments
  packages/          package versions, days, departures, cost sheets, publishing
  pricing/           price books, FX, coupons, B2B segment pricing
  bookings/          package, hotel and quote-converted bookings; lifecycle
  quotes/            quote requests and proposals
  payments/          sandbox and SSLCommerz gateway adapters, webhooks, refunds
  finance/           invoices, credit notes, numbering
  agencies/          agencies, memberships, B2B portal
  notifications/     outbox and dispatch task
  core/              enums, audit, health checks, shared models
scripts/             dev infra + browser QA harness
tests/               pytest suite
static/, templates/  storefront, booking and admin assets
docs/                Phase 00 documents and QA report
artifacts/qa/        browser QA report + screenshots
```

---

## 3. Local setup

Requirements: Python 3.12, and the browser libraries for Playwright Chromium. SQLite
needs nothing else. MySQL 8.0 and Redis 5+ are optional: set `DJANGO_DB_ENGINE=mysql`
and `REDIS_URL` if you have them.

**Production deployment:** see [`docs/CPANEL_DEPLOYMENT.md`](docs/CPANEL_DEPLOYMENT.md). Payment gateway and launch configuration: [`docs/SSLCOMMERZ_INTEGRATION.md`](docs/SSLCOMMERZ_INTEGRATION.md).

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt      # includes kombu==5.4.2 for redis-py 5.x
cp .env.example .env                            # adjust MySQL/Redis if needed
.venv/bin/python manage.py migrate
.venv/bin/python manage.py createsuperuser
.venv/bin/python manage.py runserver 0.0.0.0:8000
```

`.env` is git-ignored. The default local database is the SQLite file `db.sqlite3` in the
project root. The full key list, with comments, is in `.env.example`.

### Background worker

```bash
.venv/bin/celery -A atlas worker -l info
```

Celery owns hold expiry, unpaid-booking expiry and notification dispatch. It uses Redis DBs
1 (broker) and 2 (results).

---

## 4. Verification

```bash
# Django checks and migration drift
.venv/bin/python manage.py check
.venv/bin/python manage.py makemigrations --check --dry-run

# Application test suite (pytest; the tests are pytest-style functions, so
# `manage.py test` reports "Found 0 test(s)" by design)
PYTHONPATH=. .venv/bin/python -m pytest tests/ -q
```

Latest results (2026-12-05, WP06.1 final):

| Check | Result |
|---|---|
| `manage.py check` | no issues |
| `makemigrations --check --dry-run` | no changes detected |
| `pytest tests/ -q` | **535 passed, 3 skipped** |
| Fresh database migration (empty `atlas_test`) | all migrations applied |
| MySQL 8.0 / Redis / Celery worker | connected; `debug_ping` → `pong`, `expire_holds` executed |

### Browser QA

```bash
export FONTCONFIG_FILE="$HOME/atlas-infra/fontconfig/fonts.conf"
export LD_LIBRARY_PATH="$HOME/atlas-infra/browserlibs/usr/lib/x86_64-linux-gnu:$HOME/atlas-infra/browserlibs/lib/x86_64-linux-gnu"
export PLAYWRIGHT_BROWSERS_PATH="$HOME/.cache/ms-playwright"
.venv/bin/python scripts/browser_qa.py
```

The harness drives eight real journeys (admin authoring, package publishing and audit,
search, package booking + sandbox payment, hotel booking + cancellation/refund, quote
conversion, agency B2B booking, admin verification) at 360×800, 390×844, 768×1024, 1024×768
and 1440×900. Results and screenshots are written to `artifacts/qa/`; the full report is in
[docs/QA_REPORT.md](docs/QA_REPORT.md).

Latest run: **32/32 journeys passed, 0 failures, 0 console errors, 0 horizontal overflow**
(130 screenshots, 212 assertions).

---

## 5. Business rules added or repaired in this pass

| Rule | Implementation |
|---|---|
| Package publishing flips the package live | `PackageVersion.publish()` / `save()` no longer leak the `allow_published_edit` kwarg into `Model.save()`; admin publish action updates `Package.status` and `current_version_id` |
| Manual cost overrides are audited | Cost component overrides write `PricingOverrideLog` with actor, field, old/new value and reason; admin is read-only for the log |
| Agencies see B2B pricing | `price_party(..., segment="B2B", agency=...)` resolves the agency price book; bookings store the B2B total and agency link |
| Custom quotes become real bookings | Accepting a quote creates a `Booking` with `is_custom`, `quote`, custom snapshot, hold and payment step; sandbox payment confirms it |
| Hold consumption is safe | Empty (no-hotel) package holds consume cleanly; released, expired and already-consumed holds cannot double-consume; a hotel package consumes every required nightly reservation; concurrent confirmations issue one invoice and one consumption |

Regression coverage for the hold rules lives in `tests/test_inventory.py`
(`test_consuming_an_empty_hold_is_allowed`, `test_consuming_a_released_hold_is_refused`,
`test_consuming_an_expired_hold_is_refused`,
`test_consuming_a_consumed_hold_does_not_double_consume`,
`test_concurrent_confirmation_cannot_double_consume`) and
`tests/test_bookings.py::test_package_booking_reserves_the_hotel_component`.

---

## 6. Phase status

| Phase | Scope | Status |
|---|---|---|
| 00 | Planning, architecture, data and business-rule documents | **COMPLETED** |
| 01 | Foundation and identity: custom user, roles, audit, admin shell, i18n, health checks, test harness | **COMPLETED** |
| 02 | Geography and inventory: destinations, hotels, room types, per-night ledger, holds, allotments, concurrency | **COMPLETED** |
| 03 | Package engine and pricing: versions, itineraries, cost sheets, overrides, price books, B2B, publishing | **COMPLETED** |
| 04 | Public storefront and booking flows: search, detail, package/hotel/quote checkout, agency portal, admin verification | **COMPLETED** — see `docs/ROUND3_FINAL_REPORT.md`: 32/32 browser journeys at five viewports, Lighthouse accessibility/SEO 100 on five pages, 100% Bengali coverage of the seeded catalogue, sitemap and hreflang verified on live responses |
| 05 | Commerce and partner completion: PII protection, enforced state machine, agency onboarding/KYC/credit/ledger, commerce API, vouchers, notifications, audit/query budgets, documentation | **COMPLETED — WP-05.1 to WP-05.8 verified** — see `docs/PHASE_05_EXECUTION_PLAN.md` §6 |
| 06 | Package-led growth, trust and partner experience | **WP06.1 ACCEPTED; A-06-8..A-06-15 APPROVED for planning; WP06.2a not started; implementation not authorized** |
| 07 | Analytics and reporting | **NOT STARTED** |
| 08 | Launch readiness and operations hardening | **NOT STARTED** |

---

## 7. Known limitations

- Payments are sandbox-only and clearly labelled. The SSLCommerz adapter supports sandbox/live endpoint selection, but live mode is not activated and no live credentials exist.
- `manage.py test` discovers no tests because the suite is written for pytest; use the pytest
  command above.
- Published package **departures** stay mutable by design (seats and status are operational);
  every other published-package content row is frozen by 34 MySQL triggers.
- Pricing policy is implemented and tested but still awaits written owner approval:
  `docs/PRICING_POLICY_APPROVAL.md`.
- Production readiness is not claimed; TLS, live secrets, real email delivery and monitoring
  were not verified here.
- Browser QA is a test harness, not product code; it creates uniquely named fixtures on each
  run and leaves them in the development database. The Round 3 audits were run against a
  clean seeded database instead.
- The full list is in `docs/KNOWN_LIMITATIONS.md`.


---

## 9. Audit remediation (2026-11-30)

This revision is the corrective work for the independent source audit of
`atlas-travel-marketplace-final-20261129.zip`. It is not Phase 05.

| Area | What changed |
|---|---|
| Framework | Django 5.0.14 → **5.2.19 LTS**; `argon2-cffi` added; `CheckConstraint(check=…)` migrated to `condition=…`; all deprecation warnings cleared. Settings are consolidated into one `atlas/settings.py`. |
| Package versions | Published `PackageVersion` rows and every itinerary/component/cost/pricing child are immutable. Publishing requires readiness and can only happen through `PackageVersion.publish()`. |
| Quotes | Acceptance + conversion is one locked transaction; `Booking.quote` is unique in MySQL; retries return the existing booking. |
| Pricing | A departure override replaces only the segment base; the B2B/agency price book is still resolved. Precedence is documented in `PACKAGE_ENGINE.md` §12. |
| Security | Argon2id, TOTP MFA (staff + agency OWNER/FINANCE), single-use email verification, account/IP login throttling with trusted-proxy rules. See `SECURITY.md` §0a. |

### Required environment additions

```dotenv
# Optional overrides — defaults are safe for local development
MFA_ENFORCED=true                     # set false only for a controlled demo
EMAIL_VERIFICATION_ENFORCED=true
MFA_ISSUER=Atlas Travel Marketplace
DJANGO_TRUSTED_PROXIES=127.0.0.1,::1  # peers allowed to send X-Forwarded-For
SESSION_COOKIE_SECURE=false           # defaults to true when DEBUG=false
DJANGO_SECURE_SSL_REDIRECT=false      # enable behind TLS-terminating proxy
DJANGO_TRUST_PROXY_SSL_HEADER=false
```

### Operating MFA locally

Staff and agency OWNER/FINANCE accounts are sent to `/en/accounts/mfa/setup/`
after their first password login. Scan/copy the shown secret into an
authenticator app, enter the 6-digit code, and store the recovery codes shown
once. `seed_demo` marks demo users' email as verified but deliberately does not
pre-enrol MFA, so the enrolment flow is exercised.

If an operator loses the authenticator, an administrator with shell access can
reset the factor (a deliberate break-glass path, audited by the action itself):

```bash
.venv/bin/python manage.py shell -c "from apps.accounts.models import TOTPDevice, RecoveryCode; from apps.accounts.models import User; u=User.objects.get(email='admin@atlas.local'); TOTPDevice.objects.filter(user=u).delete(); RecoveryCode.objects.filter(user=u).delete()"
```


---

## 10. Round-2 audit hardening (2026-11-30)

The second independent audit found remaining gaps. This revision fixes them in
source and tests:

- **Dependency reproducibility.** `requirements.txt` pins **PyMySQL 1.2.4**, which
  is the installed distribution version. The earlier report printed
  `pymysql.__version__` (an internal legacy string, `2.2.8`) instead of the
  package metadata; reports now use `importlib.metadata.version()`. A brand-new
  virtual environment installed only from `requirements.txt` was used for the
  authoritative checks, migrations and 200-test run.
- **No immutability escape hatch.** `save(allow_published_edit=True)` is gone.
  `bulk_create`/`bulk_update` are guarded on versions, every version child, cost
  sheets, cost components and pricing. Package customer-visible content
  (name, descriptions, highlights, inclusions, terms, cancellation policy,
  destinations, SEO text, etc.) freezes once a version is published; only
  merchandising flags and the lifecycle remain mutable.
- **Atomic publishing.** `PackageVersion.publish()` locks the version and package
  rows and writes readiness, status, `current_version` and timestamps in one
  transaction. Failure rolls everything back; concurrent publishers publish once.
- **Production fails closed.** `DJANGO_ENV=prod` refuses to start with a missing
  or development secret key, development DB password, no explicit hosts, non-HTTPS
  CSRF origins, missing TOTP key, unsafe HSTS/redirect combination, console email
  backend or insecure cookies. See the required variables below.
- **TOTP secrets encrypted at rest** with Fernet from `cryptography`; key
  rotation via `TOTP_ENCRYPTION_KEY_OLD`; legacy plaintext rows migrated with
  `manage.py encrypt_totp_secrets`.
- **Sessions.** Staff/agency-finance sessions are 8 h idle / 12 h absolute;
  customers 30 days idle. Set per session at login and enforced by middleware.
- **Guest checkout disabled.** `ALLOW_GUEST_CHECKOUT=False`; every booking needs
  an authenticated, email-verified account. The unimplemented claim-by-reference
  claims were removed from the documentation.

### Production environment (required when `DJANGO_ENV=prod`)

```dotenv
# The live domain. Production derives the host list, CSRF origin and canonical
# site URL from this value when they are not set.
ATLAS_PUBLIC_DOMAIN=atlastravel.mahburrahman.online
DJANGO_ENV=prod
DJANGO_SECRET_KEY=<at least 50 random characters>
DJANGO_ALLOWED_HOSTS=atlastravel.mahburrahman.online
DJANGO_CSRF_TRUSTED_ORIGINS=https://atlastravel.mahburrahman.online
ATLAS_SITE_URL=https://atlastravel.mahburrahman.online
# SQLite (current) or MySQL (later)
DJANGO_DB_ENGINE=sqlite
DJANGO_DB_PATH=/home/mahburra/repositories/Atlas_Travel/db.sqlite3
MYSQL_PASSWORD=<strong, not the dev password>   # MySQL engine only
DJANGO_SECURE_SSL_REDIRECT=true          # default true in production
DJANGO_SECURE_HSTS_SECONDS=31536000      # must be >=3600 when redirect is true
DJANGO_TRUST_PROXY_SSL_HEADER=true       # or false, but explicitly set
DJANGO_TRUSTED_PROXIES=10.0.0.10         # required when trusting the proxy header
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
TOTP_ENCRYPTION_KEY=<Fernet key>
PII_ENCRYPTION_KEY=<Fernet key>
```

Startup validation cannot prove that TLS is actually terminated correctly; it
only enforces that the deployment made an explicit, internally consistent choice.
Do not enable HSTS before HTTPS works.

### TOTP key rotation

```bash
# new key primary, old key still accepted for decryption
export TOTP_ENCRYPTION_KEY=<new>
export TOTP_ENCRYPTION_KEY_OLD=<old>
.venv/bin/python manage.py encrypt_totp_secrets --dry-run
.venv/bin/python manage.py encrypt_totp_secrets
# remove TOTP_ENCRYPTION_KEY_OLD, redeploy
```

Losing both keys makes existing enrolments unrecoverable; reset affected factors
with the break-glass command in §9.

---

## 11a. Site-wide remediation round (2026-12-08)

Seven authorized defects were fixed on top of `fc767a6`. Full reconciliation,
approval state and evidence are in
[`reports/MASTER_RECONCILIATION/`](reports/MASTER_RECONCILIATION/).

| ID | Fix | Files |
|---|---|---|
| SW-04 | Verification e-mail links use `ATLAS_SITE_URL`, never the request host | `apps/accounts/services.py` |
| SW-05 | Saving notification preferences shows a success message | `apps/notifications/views.py` |
| SW-07 | Payment heading no longer renders a dangling "·" for quote-converted bookings | `templates/bookings/pay.html` |
| SW-09 | A session that already passed MFA is redirected instead of shown the verify form again | `apps/accounts/views.py` |
| SW-11 | `PackageType` labels are lazy-translated, so `INTERNATIONAL` renders as `আন্তর্জাতিক` | `apps/packages/models.py` (no migration required) |
| SW-14 | Search page wired to the existing `/api/v1/search/autocomplete/` with a debounced, keyboard-accessible, bilingual dropdown | `static/js/atlas.js`, `templates/core/search.html`, `static/css/atlas.css` |
| SW-15 | Agency portal KYC submission page (upload, status, private storage via the existing service) | `apps/agencies/forms.py`, `views.py`, `urls.py`, `templates/agencies/kyc.html` |

Verification: `manage.py check` clean, `makemigrations --check` no changes,
**610 passed / 3 skipped**, `verify_docs` 0 problems, Bengali catalogue 606/606
translated. 15 new tests: `tests/test_sw_remediation.py`,
`tests/test_agency_kyc_portal.py`.

Still blocked on owner approval: **SW-01/SW-02** (WP06.2a — ON_REQUEST UI; the
service guard already refuses the payment), **SW-08** (A-06-17), **SW-13**
(A-06-16), **SW-16** (agency registration), **SW-17** (reviews and CMS).

---

## 11. Round 3 completion (2026-12-02)

Round 3 closed the Phase 04 exit criteria and produced the evidence set. Nothing
in this section is a projection: every figure comes from a command executed in
this round. Full detail is in the linked documents.

| Area | Result | Document |
| --- | --- | --- |
| Test suite | 292 passed, 0 failed, 0 skipped | `docs/QA_REPORT.md` |
| Browser journeys | 32 of 32, 212 assertions, 0 overflow, 0 console errors, 360/390/768/1024/1440 | `docs/QA_REPORT.md` |
| Bengali catalogue | 458 strings; 100% of seeded destinations, hotels, room types, packages and itinerary days rendered in Bengali | `docs/BENGALI_COMPLETENESS.md` |
| Language switching and fallback | POST switch redirects and renders Bengali; blank Bengali field falls back to English | `docs/BENGALI_COMPLETENESS.md` |
| SEO | canonical, reciprocal hreflang, sitemap with xhtml alternates, robots rules, Open Graph, JSON-LD, private pages noindex | `docs/SEO_VERIFICATION.md` |
| Accessibility | axe 0 serious/critical on 26 views; Lighthouse accessibility 100 | `docs/ACCESSIBILITY_REPORT.md` |
| Lighthouse | performance 86–90, accessibility 100, best practices 100, SEO 100 on five pages | `docs/LIGHTHOUSE_REPORT.md` |
| MySQL immutability | 34 triggers, 26 of 26 raw-SQL checks pass (PUBLISHED and ARCHIVED) on a from-zero database | `docs/MYSQL_TRIGGER_VERIFICATION.md` |
| Redis and Celery | worker executed all four beat tasks, zero errors | `docs/ROUND3_FINAL_REPORT.md` |
| Phase state | Phase 04 COMPLETED, Phase 05 PARTIAL (WP-05.1 to WP-05.3 verified) | `docs/PHASE_STATUS.md` |
| Operations | install, database, worker, deployment, backup and restore | `docs/OPERATIONS.md` |
| Open risks | sandbox payments, mutable departures, no production readiness | `docs/KNOWN_LIMITATIONS.md` |
