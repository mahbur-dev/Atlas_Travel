# ATLAS MASTER PROJECT — BUSINESS LOGIC PRESERVATION AUDIT

**Audit date:** 2026-12-06
**Baseline commit:** `3f4561eb04a318375cd1544da888d268874a159f`

Classification: PRESERVED / PARTIALLY IMPLEMENTED / NOT IMPLEMENTED / CONFLICTING / NOT VERIFIABLE.

---

## 1. Core business model (package-led marketplace)

| Approved decision | Classification | Evidence |
|---|---|---|
| Atlas is a package-led travel marketplace; main product is a complete travel package, not live flight/hotel search | PRESERVED | README §1; `apps/packages`; docs/PHASE_06_BUSINESS_MODEL_RECONCILIATION.md; Phase 06 plan §2.1 |
| Package may contain flight, hotel, transport, meals, sightseeing, activities, other services | PRESERVED (as package components) | `apps/packages` models (days, components); `apps/inventory`; `apps/experiences` |
| Both Instant Booking and Request a Quote required; ON_REQUEST not instant-bookable | PARTIALLY IMPLEMENTED | Booking model supports quotes (`apps/quotes`, `apps/bookings` is_custom); ON_REQUEST enquiry/Admin confirmation workflow not yet implemented (OD-01/OD-07, PRE-2A-01) |
| Admin controls published packages, prices, departures/availability, sales config, component config, supplier assignment, internal supplier confirmation, booking/quote approval | PRESERVED | Jazzmin admin; `PackageVersion.publish()`; `apps/packages/admin.py`; `docs/BUSINESS_RULES.md` |
| Admin-published availability and supplier-confirmed component availability are separate | PRESERVED (conceptually) | A-06-12 approved; implementation of supplier confirmation boundary pending (WP06.4) |
| No mandatory live airline/GDS or hotel channel-manager integration | PRESERVED | No GDS/channel-manager code; docs explicitly exclude |
| Standalone hotel pages/workflows preserved; package-first discovery | PRESERVED (existing hotel workflows intact) | `apps/hotels`, `hotel_list`; A-06-8 approved for future re-scope |
| Activities are package inclusions/add-ons; no standalone activities marketplace | PRESERVED (no standalone activity booking) | `apps/experiences` has Activity model + admin only; no public views (deferred to WP06.6) |
| Customer journey Destination+Date+Adults/Children/Rooms → discovery → details → components → Instant/Quote → confirmation → payment → voucher → My Trips | PARTIALLY IMPLEMENTED | Discovery inputs (date/party) not yet implemented (A-06-9 approved for scope; WP06.2a not authorized) |
| Package-first My Trips; preserve standalone hotel booking management | PARTIALLY IMPLEMENTED (My Trips package-first re-scope pending) | `apps/bookings` My Trips exists; package-first grouping pending WP06.5 |
| Preserve approved decisions A-06-1..A-06-15 | PRESERVED | `docs/PHASE_06_OWNER_DECISIONS.md` |

## 2. Approved decisions vs implementation (A-*)

| Decision | Classification | Notes |
|---|---|---|
| A-06-1 (Phase 06 scope/sequence/criteria) | PRESERVED (planning) | Approved; implementation gated |
| A-06-6 (Phase 05 closure) | PRESERVED | `4cb8c5f` |
| A-06-7 (cache primitives accepted; view-level caching deferred) | PRESERVED | Option A approved; documented future enhancement |
| A-06-8 (package accommodation discovery) | NOT IMPLEMENTED (scope approved only) | No implementation authorized |
| A-06-9 (destination+date+adults/children/rooms) | NOT IMPLEMENTED (scope approved only) | WP06.2a not authorized |
| A-06-10 (Instant+Quote; ON_REQUEST enquiry/Admin confirmation) | PARTIALLY IMPLEMENTED | Quote flow exists; ON_REQUEST gate not implemented |
| A-06-11 (sales window, cutoff, min notice, max party, stop-new-booking) | NOT IMPLEMENTED | Admin controls not implemented |
| A-06-12 (Admin-published availability authoritative) | PRESERVED (concept) | Enforced in current availability logic; supplier confirmation not yet modeled |
| A-06-13 (WP06.2a/2b re-scope) | PRESERVED (planning) | Approved |
| A-06-14 (internal vendor/cost records) | PRESERVED (concept) | Existing cost sheets; supplier boundary pending WP06.4 |
| A-06-15 (package-first My Trips; activities as inclusions/add-ons) | PARTIALLY IMPLEMENTED | Activities model exists; My Trips re-scope pending |

Pending decisions A-06-2, A-06-3, A-06-4, A-06-5 remain pending (not approved); no implementation claims them.

## 3. Technology baseline

| Approved baseline | Classification | Evidence |
|---|---|---|
| Python 3.12, Django 5.2 LTS, DRF, Django ORM | PRESERVED | `requirements.txt` (Django==5.2.19), README §1 |
| MySQL 8.0 / InnoDB | PRESERVED | `.env.example`, README |
| Django Templates, Bootstrap 5, HTMX, Alpine.js | PRESERVED | `templates/`, `static/` |
| Jazzmin Admin | PRESERVED | `django-jazzmin==3.0.5` |
| Redis, Celery, Celery Beat | PRESERVED | requirements, README |
| Modular monolith, single `atlas/settings.py` | PRESERVED | `atlas/settings.py` single file |
| Local-first; no production deployment during task | PRESERVED | No deploy performed |

## 4. Functional areas (verified vs reported)

| Area | Classification | Evidence |
|---|---|---|
| Models and relationships | PRESERVED (verified) | `apps/*/models.py`, 36 migrations, `makemigrations --check` clean |
| Migration consistency | PRESERVED (verified) | Fresh migration applied (reported) |
| Booking state machine | PRESERVED (verified) | `tests/test_bookings.py`, WP-05.2 |
| Package pricing and costing | PRESERVED (verified) | `tests/test_pricing*`, cost sheets, overrides audited |
| Package capacity and allotments | PRESERVED (verified) | `tests/test_inventory.py`, per-night ledger |
| Availability calculation | PRESERVED (verified) | inventory ledger, holds, reservations |
| Quote workflows | PRESERVED (verified) | `apps/quotes`, conversion to booking |
| Payment and refund handling | PRESERVED (verified, sandbox only) | `apps/payments`, sandbox gateway |
| Voucher and invoice documents | PRESERVED (verified) | WP-05.5, ReportLab PDFs |
| Customer portal | PRESERVED (verified) | storefront, My Trips, bookings |
| Agency/B2B portal | PRESERVED (verified) | `apps/agencies`, B2B pricing, KYC/credit |
| Admin/Jazzmin controls | PRESERVED (verified) | admin modules |
| Search and filters | PRESERVED (verified) | WP06.1 unified discovery |
| English/Bengali support | PRESERVED (verified) | 542 strings, 0 untranslated (reported) |
| Security and PII handling | PRESERVED (verified) | WP-05.1, encryption, MFA, throttling |
| API contracts | PRESERVED (verified) | Commerce API v1, OpenAPI validated |
| Performance and caching | PARTIALLY IMPLEMENTED | WP05.7 query budgets; view-level caching deferred (A-06-7) |
| Responsive browser journeys | PRESERVED (verified, reported) | 32/32 journeys at 5 viewports (reported) |

## 5. Standalone hotel preservation

Existing standalone hotel pages and booking workflows are preserved; no deletion or disabling. Package-first discovery is the approved future target; implementation pending separately gated WP. Classification: PRESERVED (existing), NOT IMPLEMENTED (package-first re-scope).

## 6. Limitations / not verifiable

- Test counts and browser QA figures are reported evidence, not re-executed in this audit (no DB/venv available). Classified as reported, not independently re-verified.
- Production readiness not claimed.
- Pricing policy awaits written owner approval.
- KYC retention period not approved.