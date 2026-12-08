# Phase status

Last updated: 2026-12-05.
Baseline: branch `freebuff/896e1c0ba7768433881cbbf3`; Phase 05 closed at
`4cb8c5f`; WP06.1 accepted at `03dc264`; A-06-8..A-06-15 approved for future
planning on 2026-12-05 (prior reconciliation baseline `2f86c5c`); no Phase 06
implementation authorized.

Status vocabulary: **COMPLETED** (acceptance criteria verified by executed
checks), **PARTIAL** (some criteria verified, some not), **PLANNED** (audited and
planned, not approved and not started), **NOT STARTED**, **BLOCKED**.

## 1. Current status

| Phase | Scope | Status | Evidence |
| --- | --- | --- | --- |
| 00 | Documentation set, PRD, architecture, business rules | COMPLETED | `docs/` set, `scripts/verify_docs.py` |
| 01 | Foundation, catalogue, destinations, hotels, packages, inventory | COMPLETED | `tests/test_publishing.py`, `tests/test_inventory.py` |
| 02 | Package and hotel booking, payments sandbox, documents | COMPLETED (sandbox only) | `tests/test_bookings.py`, `tests/test_payments.py`, `tests/test_finance.py` |
| 03 | Quotes, B2B agency portal, pricing precedence | COMPLETED | `tests/test_pricing.py`, `tests/test_pricing_precedence.py`, `tests/test_quote_concurrency.py` |
| 04 | Bengali localisation, SEO, accessibility, QA evidence | COMPLETED | `docs/ROUND3_FINAL_REPORT.md`, `artifacts/qa/` |
| 05 | Commerce and partner completion | **COMPLETED — WP-05.1 to WP-05.8 verified** | `docs/PHASE_05_EXECUTION_PLAN.md` §6, `tests/test_query_budgets.py`, `tests/test_cache_invalidation.py` |
| 06 | Package-led growth, trust and partner experience | **WP06.1 ACCEPTED; A-06-8..A-06-15 APPROVED for planning; WP06.2a NOT STARTED; implementation NOT AUTHORIZED** | `docs/WP06_1_IMPLEMENTATION_REPORT.md`, `docs/PHASE_06_OWNER_DECISIONS.md`, `docs/PHASE_06_BUSINESS_MODEL_RECONCILIATION.md`, `docs/PHASE_06_OWNER_APPROVAL_BOUNDARY.md` |
| 07 | Analytics and reporting | NOT STARTED | — |
| 08 | Launch readiness and operations hardening | NOT STARTED | — |

Phase 05 was approved by the owner on 2026-12-03 (A-1 to A-7; A-4 partially).
WP-05.1 to WP-05.8 are implemented and verified. WP-05.7 adds the catalogue
query budgets, keyed fragment-cache invalidation and operational visibility;
WP-05.8 reconciles the documentation. The full regression suite passes (520+
tests) and `scripts/verify_docs.py` reports 0 problems.

## 2. Phase 04 acceptance criteria

| Criterion | Status | Evidence |
| --- | --- | --- |
| Bengali catalogue content on rendered pages | COMPLETED | `docs/BENGALI_COMPLETENESS.md`, `artifacts/qa/live/live-qa.json` |
| Language switching and English fallback | COMPLETED | live QA checks 11 and 12, fallback check 10 |
| Canonical URLs and hreflang | COMPLETED | `docs/SEO_VERIFICATION.md` |
| Sitemap and robots.txt | COMPLETED | `docs/SEO_VERIFICATION.md` |
| Open Graph and JSON-LD | COMPLETED | `docs/SEO_VERIFICATION.md` |
| Accessibility (axe and Lighthouse) | COMPLETED | `docs/ACCESSIBILITY_REPORT.md`, `docs/LIGHTHOUSE_REPORT.md` |
| Full regression suite | COMPLETED | 292 pytest tests pass |
| Browser journeys on 360/390/768/1024/1440 | COMPLETED | 32 of 32 journeys, 212 assertions |
| MySQL immutability triggers on a fresh database | COMPLETED | `docs/MYSQL_TRIGGER_VERIFICATION.md` |
| Seed idempotency | COMPLETED | two identical seed runs on `atlas_final2` |
| Redis and Celery execution | COMPLETED | four beat tasks executed by a real worker |
| TOTP encryption, rotation, migration, redaction | COMPLETED | 37 security tests pass |
| Extracted-ZIP install | COMPLETED | `docs/ROUND3_FINAL_REPORT.md` §5 |
| PUBLISHED and ARCHIVED immutability (Python + MySQL) | COMPLETED | `tests/test_immutability_archived.py`, migration `packages.0005` |
| Sitemap evidence consistency | COMPLETED | 24 URLs / 72 alternates measured on `atlas_audit` |

## 3. Phase 05 readiness findings

The readiness audit in `docs/PHASE_05_AUDIT.md` found five P0 defects that
blocked commercial completion. P0-1..P0-4 are resolved; P0-5 is partially
resolved:

| ID | Defect | Status | Planned work package |
| --- | --- | --- | --- |
| P0-1 | Passport numbers are stored and shown in plaintext, contradicting `SECURITY.md` | **RESOLVED by WP-05.1** — ciphertext at rest, masked admin, PII log filter | WP-05.1 |
| P0-2 | Booking statuses accept any transition; `INVALID_TRANSITION` is not enforced | **RESOLVED by WP-05.2** — `(source, target)` guard matrix enforced in `Booking.set_status`, `INVALID_TRANSITION`/409 on every entry point | WP-05.2 |
| P0-3 | Agency KYC/onboarding, invitations and credit enforcement are missing; `can_book()` is never called | **RESOLVED by WP-05.3** — onboarding, KYC and invitations are services; the ledger is authoritative, enforced under the agency row lock before any inventory hold, and `Agency.can_book` reads it for non-racy pre-checks | WP-05.3 |
| P0-4 | The documented commerce API beyond catalogue reads does not exist | **RESOLVED by WP-05.4** — Commerce API v1 implemented and verified | WP-05.4 (done) |
| P0-5 | No voucher exists and notifications are English-email only | **PARTIALLY RESOLVED by WP-05.5** — travel voucher issued on confirmation, downloadable with ownership check; notifications remain English-email only | WP-05.5 (done), WP-05.6 |

## 4. Deferred work

| Phase | Deferred scope | Reason |
| --- | --- | --- |
| 06 | CMS pages, blog, FAQ, galleries, contact/enquiries, newsletter, redirects; standalone hotel/activity marketplaces | Deferred under the approved package-led scope. Package reviews remain in Phase 06 subject to A-06-3. |
| 07 | Search analytics, funnels, exports, scheduled reports | Needs real Phase 05 data to be meaningful |
| 08 | Live payment gateway, TLS/deployment, real email/SMS, monitoring, backups, load and UAT | Requires owner decisions, credentials and an operational environment |

## 5. What is explicitly not claimed

* Phase 05 is complete through WP-05.8. Phase 06 planning is approved, but
  WP06.2a and later are not implemented or authorized.
* WP-05.4 (Commerce API v1) is implemented and verified against local MySQL 8.0;
  the contract rows it defers are listed in `API_CONTRACTS.md` §0 and
  `WP-05.4_IMPLEMENTATION_REPORT.md` §3.2.
* No browser QA was run for WP-05.4: it adds no HTML page and no browser was
  launched in that session.
* The four mandatory findings of the independent WP-05.4 audit (idempotency
  resource scope, concurrent refund over-allocation, refresh concurrency proof,
  webhook abuse protection) are fixed in `c821bc4`; see
  `WP-05.4_IMPLEMENTATION_REPORT.md` §12. The current accepted suite is 535
  passed / 3 skipped (WP06.1).
* KYC retention is configurable but its period is not approved, so no KYC
  document is deleted automatically.
* Production readiness is not claimed. TLS, production secrets, real email
  delivery, backups in a real environment and monitoring are outside this
  workspace.
* The payment gateway is a sandbox implementation. No live gateway was
  integrated or verified.
* Pricing policy is implemented and tested but is still awaiting written owner
  approval: `docs/PRICING_POLICY_APPROVAL.md`.
* The original roadmap's Phase 05 (“Booking & Payments”) is already implemented
  under the re-baselined phases; it is not the Phase 05 described here. See
  `ROADMAP.md` revision 1.3.

## 6. G0 execution gate (2026-12-03)

`docs/PHASE_05_EXECUTION_PLAN.md` records the implementation gate.

| Gate item | Status | Evidence |
| --- | --- | --- |
| G0 owner approval of plan and criteria | **GRANTED 2026-12-03** | `PHASE_05_PLAN.md` §15, `PHASE_05_EXECUTION_PLAN.md` §5 |
| A-3 PII key custodian and rotation window | **APPROVED** — platform security administrator, 12 months, 30-day overlap | `PHASE_05_EXECUTION_PLAN.md` §7.1 |
| A-4 KYC retention, storage and reviewers | **PARTIALLY APPROVED** — storage, access and audit approved; retention period NOT YET APPROVED | `PHASE_05_EXECUTION_PLAN.md` §7.2 |
| A-5 agency credit policy | **APPROVED** — per-agency admin limit, immutable ledger, refuse before hold | `PHASE_05_EXECUTION_PLAN.md` §7.3 |
| Environment baseline (blocker E-1) | **CLEARED 2026-12-03** | MySQL 8.0.40 + Redis 7.2.5 running, `.venv` installed, `check`/`migrate`/seed green |

Gate G1 evidence for WP-05.1: `DJANGO_ENV=test .venv/bin/python -m pytest -q`
returns 323 passed (292 baseline + 31 new), `makemigrations --check` reports no
changes, and the live `atlas` database holds no plaintext identity value.

Gate G1 evidence for WP-05.2: `DJANGO_ENV=test .venv/bin/python -m pytest -q`
returns 351 passed (292 baseline + 59 new), `makemigrations --check` reports no
changes, and the matrix rejects every move it should. WP-05.3 is next; WP-05.3
must not activate automatic KYC deletion until a retention period is approved.

### WP-05.4 audit remediation (final browser audit)
- Branch: `freebuff/896e1c0ba7768433881cbbf3`
- Full suite: 496 passed in 150.88s against MySQL 8.0.40 (DJANGO_ENV=test).
- `manage.py check`: 0 issues; `makemigrations --check --dry-run`: no changes.
- Fresh DB `atlas_fresh_audit`: all migrations applied including quotes/0002.
- `verify_docs.py`: 0 problems; i18n extraction: 542 strings, 0 untranslated.
- `spectacular --validate`: schema valid.
- WP-05.5 travel voucher implemented and verified (8 new tests; full suite 504 passed).
