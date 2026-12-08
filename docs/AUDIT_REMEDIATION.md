# Audit Remediation — Round 2 (2026-11-30)

Repository: Atlas Travel Marketplace (Django 5.2.19 / MySQL 8). This is the
corrective work for the second independent source audit. It is **not** Phase 05
and does **not** declare production readiness. Phase 04 remains PARTIALLY
COMPLETED.

## 1. Findings and status

| Round-2 issue | Status | Files changed | Tests proving it | Remaining risk |
|---|---|---|---|---|
| **1. Dependency reproducibility** (`PyMySQL` report mismatch) | **VERIFIED FIXED** | `requirements.txt` (added `cryptography==50.0.2`), `docs/*`, verification tooling | Fresh venv from `requirements.txt`: `PyMySQL==1.2.4` read via `importlib.metadata`; 200 tests, checks and migrations pass in that env | The old report used `pymysql.__version__` (legacy string); tooling now uses distribution metadata |
| **2A. `allow_published_edit` escape hatch** | **VERIFIED FIXED** | `apps/packages/models.py` | `test_allow_published_edit_keyword_no_longer_exists` | None |
| **2B. Bulk create/update bypasses** | **VERIFIED FIXED** | `apps/packages/immutability.py`, `apps/packages/models.py` | `test_bulk_create_cannot_insert_a_published_version`, `test_bulk_update_cannot_rewrite_a_published_version`, child/cost/pricing bulk tests | Python-level only; raw SQL still bypasses (documented) |
| **2C. Parent Package content mutable** | **VERIFIED FIXED** | `apps/packages/models.py` (`PackageQuerySet`, content freeze), `apps/packages/signals.py`, `apps/packages/admin.py`, `apps/packages/apps.py` | `test_package_content_is_frozen_after_publication`, `test_package_destinations_cannot_change_after_publication`, `test_package_admin_renders_content_read_only`, `test_draft_package_and_children_remain_editable` | Content is frozen once any version is published; a new version is required (documented strategy) |
| **2D. Missing bypass tests** | **VERIFIED FIXED** | `tests/test_immutability_round2.py` | 19 tests incl. historical snapshot survival and admin read-only | None |
| **3. Publishing not atomic / concurrent** | **VERIFIED FIXED** | `apps/packages/models.py` (`publish`, `_sync_from`) | `test_publish_rolls_back_when_package_update_fails`, `test_concurrent_publication_publishes_exactly_once` (real MySQL threads) | MySQL row locks serialise publishers; no distributed lock across databases (single DB deployment) |
| **4A. Production secrets fail-open** | **VERIFIED FIXED** | `atlas/settings.py::_validate_production` | `tests/test_production_settings.py` (missing/dev/short secret, dev DB password, hosts, CSRF) | Validation is import-time configuration, not a TLS probe |
| **4B. Production defaults** | **VERIFIED FIXED** | `atlas/settings.py` (DEBUG forced false, explicit HTTPS/HSTS/proxy/email/cookies), `.env.example` | 15 subprocess tests for unsafe configurations | Operator still chooses redirect/HSTS explicitly; HSTS cannot be validated against live HTTPS here |
| **4C. Session policy** | **VERIFIED FIXED** | `apps/accounts/session_policy.py` (new), `apps/accounts/views.py`, `atlas/settings.py`, `docs/SECURITY.md` | `tests/test_session_and_guest.py` (8 h staff, 30 d customer, 12 h absolute logout) | Global `SESSION_COOKIE_AGE` remains a 12 h fallback for sessions not created via login |
| **4D. TOTP secrets plaintext** | **VERIFIED FIXED** | `apps/accounts/crypto.py` (new), `apps/accounts/models.py`, `apps/accounts/services.py`, migration `accounts.0004`, `manage.py encrypt_totp_secrets`, `requirements.txt` | `tests/test_totp_encryption.py` (round-trip, wrong key, rotation, invalid key, legacy plaintext, command/dry-run) | Key is in process env; losing all keys forces factor reset. No HSM/KMS integration |
| **5. Guest checkout contradiction** | **VERIFIED FIXED** (option B: disabled) | `atlas/settings.py`, `apps/accounts/services.py`, `docs/SECURITY.md`, `BUSINESS_RULES.md`, `BOOKING_WORKFLOW.md`, `UI_UX_SPECIFICATION.md`, `REVISION_1.2_RESOLUTIONS.md`, `ROADMAP.md`, `seed_settings.py` | `tests/test_session_and_guest.py` (setting false, `None` refused, login required) | Guest checkout/product decision Q-10 remains open for a future phase |
| **6. Pricing precedence sign-off** | **PARTIALLY FIXED** | `docs/BUSINESS_RULES.md`, `docs/PACKAGE_ENGINE.md` | Existing `tests/test_pricing_precedence.py` still passes | Commercial precedence is implemented but **no owner approval record exists**; it is marked pending sign-off |
| **7. Full verification / deliverables** | **VERIFIED FIXED** | Reports, ZIP scripts, docs | Fresh venv, 200 tests, fresh DB, Celery/Redis, 32/32 browser journeys, ZIP extraction check | ZIPs are not code-signed; verify SHA256 after transfer |

## 2. Exact dependency report (fresh environment)

Installed from `requirements.txt` into `.venv-fresh`:

| Package | Version |
|---|---|
| Python | 3.12.3 |
| Django | 5.2.19 |
| argon2-cffi | 25.1.0 |
| djangorestframework | 3.15.2 |
| django-jazzmin | 3.0.5 |
| celery | 5.4.0 |
| kombu | 5.4.2 |
| redis | 5.3.1 |
| **PyMySQL** | **1.2.4** |
| Pillow | 11.3.0 |
| python-dotenv | 1.2.4 |
| reportlab | 4.5.1 |
| **cryptography** | **50.0.2** |
| pytest / pytest-django | 8.4.2 / 4.14.0 |
| playwright | 1.56.0 |

`pymysql.__version__` returns the legacy compatibility string `2.2.8` and is not
the distribution version; all reports now use `importlib.metadata.version()`.

## 3. What changed technically

### 3.1 Immutability
- Removed the public `allow_published_edit` keyword. Only the private
  `_publishing=True` path inside `publish()` changes lifecycle state.
- `PackageVersionQuerySet`: `bulk_create` rejects PUBLISHED rows; `bulk_update`
  rejects status changes and immutable columns on published rows.
- `PublishedChildQuerySet`: `bulk_create`/`bulk_update` reject rows pointing at a
  published version (days, hotel, transport, activity, meal, guide).
- `PackageCostSheetQuerySet`, `PackageCostComponentQuerySet`,
  `PackagePricingQuerySet`: update/delete/bulk paths frozen with the version.
- `Package`: content fields (name/name_bn, category, type, slug, summary,
  descriptions, highlights, inclusions, exclusions, terms, cancellation policy,
  hero image, SEO text) are frozen when any version is published; merchandising
  flags (`is_featured`, `sort_order`) and lifecycle remain mutable. Destinations
  are protected by an `m2m_changed` signal and admin read-only rendering.
- Admin: `PackageAdmin` content becomes read-only; existing version/cost/pricing
  admin guards remain.

### 3.2 Atomic publishing
`publish()` selects the version and package `FOR UPDATE` inside
`transaction.atomic()`, validates readiness against locked data, then updates the
version, `Package.current_version`, package status and `published_at` together.
Tests cover rollback and concurrent publication on MySQL.

### 3.3 Security
- `DJANGO_ENV=prod` validation refuses development secrets/passwords, missing
  hosts, HTTP CSRF origins, missing TOTP key, inconsistent HTTPS/HSTS, console
  email and insecure cookies.
- Fernet encryption for TOTP secrets with `TOTP_ENCRYPTION_KEY`,
  `TOTP_ENCRYPTION_KEY_OLD`, automatic legacy-row migration on save and
  `manage.py encrypt_totp_secrets` (dry-run supported). 2 legacy dev rows were
  migrated successfully.
- Per-role session expiry + staff absolute logout; SECURITY.md matches code.
- Guest checkout disabled; anonymous booking verification raises.

## 4. Migrations

- New: `apps/accounts/migrations/0004_alter_totpdevice_secret_length.py`
  (secret 64 → 255 for ciphertext).
- Previously existing from round 1: `accounts.0003`, `bookings.0002`.
- Dev DB migrated (`0004` applied); a from-zero `atlas_fresh3` database migrated
  cleanly and was dropped.
- After production deploy with `TOTP_ENCRYPTION_KEY`, run
  `manage.py encrypt_totp_secrets` once.

## 5. Verification actually executed (fresh `.venv-fresh`)

| Check | Result |
|---|---|
| Install from `requirements.txt` | exit 0; exact pins above |
| `manage.py check` | 0 issues |
| `makemigrations --check --dry-run` | No changes detected |
| Full pytest | **200 passed in 58.13s** |
| Production-settings fail-safe | 16 subprocess cases passed (1 good, 15 unsafe) |
| Fresh MySQL DB migrate | exit 0; check clean; DB dropped |
| MySQL concurrency | quote + publication thread tests passed |
| Redis | `PONG` |
| Celery worker + real tasks | `debug_ping` → `pong`; `expire_holds` → 9 |
| Browser QA (5 viewports) | 32/32 journeys, 212/212 checks, 130 screens, 0 px overflow, 0 console errors |
| Clean ZIP extraction | `unzip -t` + extracted `manage.py check` |

## 6. Unresolved risks

1. Commercial pricing precedence is implemented but **not owner-approved**.
2. TOTP encryption keys live in the process environment; no KMS/HSM integration.
   Losing all keys requires resetting factors.
3. Guest checkout remains unimplemented/disabled; Q-10 is still open.
4. Raw SQL and direct DB edits bypass Python immutability guards (no triggers).
5. Production validation cannot prove TLS is correctly terminated; it only
   enforces explicit, consistent configuration.
6. Bengali catalogue, sitemap/`hreflang`, automated accessibility/Lighthouse
   checks remain outstanding (Phase 04).
7. Payments remain sandbox-only; no real gateway integration.

## 7. Phase status

| Phase | Status |
|---|---|
| 00–03 | **COMPLETED** (requirements still pass) |
| 04 | **PARTIALLY COMPLETED** (Bengali, sitemap/hreflang, accessibility verification outstanding) |
| 05 | **NOT STARTED** |

Not production-ready.
