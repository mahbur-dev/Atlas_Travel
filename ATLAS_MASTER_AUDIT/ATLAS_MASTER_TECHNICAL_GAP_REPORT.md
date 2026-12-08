# ATLAS MASTER PROJECT — TECHNICAL GAP REPORT

**Audit date:** 2026-12-06
**Baseline commit:** `3f4561eb04a318375cd1544da888d268874a159f`

---

## 1. Verified technical baseline

- Django 5.2.19 LTS, DRF 3.15.2, Jazzmin 3.0.5, Celery 5.4.0, redis 5.3.1, PyMySQL 1.2.4, Pillow 11.3.0, ReportLab 4.5.1, cryptography 50.0.2, argon2-cffi 25.1.0, pytest 8.4.2, pytest-django 4.14.0, Playwright 1.56.0.
- Single `atlas/settings.py`; modular monolith; apps: accounts, agencies, bookings, cms, core, destinations, experiences, finance, hotels, inventory, notifications, packages, payments, pricing, quotes, reviews, transport.
- 17 model modules, 36 migrations, 43 test files, 481 test functions, 55 templates, locale bn.

## 2. Phase 05 P0 defects (resolved)

| ID | Defect | Status |
|---|---|---|
| P0-1 | Plaintext passport numbers | RESOLVED (WP-05.1) |
| P0-2 | Unenforced booking transitions | RESOLVED (WP-05.2) |
| P0-3 | Missing agency KYC/credit enforcement | RESOLVED (WP-05.3) |
| P0-4 | Missing commerce API | RESOLVED (WP-05.4) |
| P0-5 | No voucher; English-only notifications | PARTIALLY RESOLVED (WP-05.5 voucher; WP-05.6 notifications) |

## 3. Open / deferred technical gaps

| Gap | Status | Owner decision / WP |
|---|---|---|
| ON_REQUEST enquiry/Admin confirmation workflow | NOT IMPLEMENTED | OD-01, OD-07, PRE-2A-01 |
| Sales window, cutoff, min notice, max party, stop-new-booking controls | NOT IMPLEMENTED | OD-02, OD-11, PRE-2A-01 |
| Package-owned capacity calculation | NOT IMPLEMENTED | OD-06, PRE-2A-02 |
| Requested-room handling and quote rooms | NOT IMPLEMENTED | OD-03, PRE-2A-03 |
| Business timezone / date boundaries | NOT IMPLEMENTED | OD-04, OD-05, PRE-2A-04 |
| API contract reconciliation | NOT IMPLEMENTED | OD-14, PRE-2A-05 |
| Component-less display policy | NOT IMPLEMENTED | OD-15 |
| Candidate-set semantics | NOT IMPLEMENTED | OD-16 |
| Query budget approval vs performance evidence | NOT IMPLEMENTED | OD-17 vs T-01 |
| Package-first discovery inputs (destination+date+adults/children/rooms) | NOT IMPLEMENTED | A-06-9, WP06.2a |
| Package accommodation/component discovery | NOT IMPLEMENTED | A-06-8, A-06-13, WP06.2a |
| Map provider strategy | PENDING DECISION | A-06-2 |
| Review moderation, eligibility, ownership, photo storage | PENDING DECISION | A-06-3 |
| CMS approach for destination content | PENDING DECISION | A-06-4 |
| Loyalty/referral financial implications | PENDING DECISION | A-06-5 |
| View-level caching | DEFERRED (Option A) | A-06-7 |
| KYC retention period | NOT APPROVED | A-4 partial |
| Pricing policy written approval | PENDING | docs/PRICING_POLICY_APPROVAL.md |
| Production readiness (TLS, live secrets, email/SMS, monitoring, backups, load, UAT) | NOT VERIFIED | Phase 08 |
| Live payment gateway | NOT IMPLEMENTED (sandbox only) | Phase 08 |
| Statement PDF (CSV exists) | DEFERRED | WP-05.5 note |
| KYC upload UI | DEFERRED | documented limitation |

## 4. WP06.2a technical gaps T-01..T-08

Technical evidence items T-01..T-08 remain pending. T-01 (query-performance evidence) is distinct from OD-17 (query budget approval). Not independently re-verified in this audit; sourced from WP06.2a planning docs.

## 5. Missing test coverage / browser journeys

- No browser QA for WP-05.4 (no HTML page added; documented).
- No production deployment verification (none requested).
- No live payment gateway E2E (sandbox limitation).
- KYC upload UI not exercised (deferred).
- WP06.2a discovery journeys not implemented (not authorized).

## 6. Missing files / dependencies

- No standalone complete runnable project archive (trimmed source only); requires `.venv` + MySQL + Redis setup per README §3.
- WP-05.1..WP-05.4 intermediate source archives not available; only WP-05.5 snapshot and Phase 05 final state exist.
- Earliest bootstrap commits not available as separate archives.