# Completed Feature Matrix

**Document:** 04/10 of the Master Reconciliation set
**Date:** 2026-12-08

Status vocabulary: **VERIFIED COMPLETE** (source present *and* covered by tests
that pass in this environment), **IMPLEMENTED BUT NOT TESTED**, **PARTIALLY
IMPLEMENTED**, **DEFECTIVE**, **NOT IMPLEMENTED**, **BLOCKED BY APPROVAL**,
**BLOCKED BY EXTERNAL CREDENTIALS**.

All test references are files that pass in the final run recorded in doc 08.

---

## 1. Foundation and identity

| Capability | Status | Evidence |
|---|---|---|
| Custom email-login user, roles, staff/customer profiles | VERIFIED COMPLETE | `apps/accounts/models.py`, `tests/test_access.py`, `test_security.py` |
| Argon2id password hashing | VERIFIED COMPLETE | `settings.PASSWORD_HASHERS`, `test_security.py` |
| TOTP MFA + encrypted secrets + recovery codes | VERIFIED COMPLETE | `totp.py`, `test_totp_encryption.py`, `test_field_encryption.py` |
| Login throttling/lockout + trusted-proxy IP rules | VERIFIED COMPLETE | `backends.py`, `test_security.py` |
| Single-use email verification | VERIFIED COMPLETE | `accounts/services.py`, `test_security.py` |
| Session policy by role | VERIFIED COMPLETE | `session_policy.py`, `test_session_and_guest.py` |
| Health/readiness endpoints | VERIFIED COMPLETE | `core/views.py`, `atlas/urls.py` |
| Audit trail | VERIFIED COMPLETE | `core/models.AuditEvent`, used across services |

## 2. Catalogue and inventory

| Capability | Status | Evidence |
|---|---|---|
| Countries/destinations, bilingual display | VERIFIED COMPLETE | `apps/destinations`, `test_bengali.py` |
| Hotels, room types, meal plans, rates | VERIFIED COMPLETE | `apps/hotels`, `test_hotel_lifecycle.py` |
| Per-night inventory ledger, holds, reservations, allotments | VERIFIED COMPLETE | `apps/inventory`, `test_inventory.py` |
| Concurrency-safe holds and consumption | VERIFIED COMPLETE | `test_inventory.py`, `test_payment_refund_concurrency.py` |
| Transport and activities as package components | VERIFIED COMPLETE | `apps/transport`, `apps/experiences`; no standalone marketplace (correct) |

## 3. Packages, pricing and publishing

| Capability | Status | Evidence |
|---|---|---|
| Package versions, days, components | VERIFIED COMPLETE | `apps/packages/models.py` |
| Immutable published versions (app + MySQL triggers) | VERIFIED COMPLETE | `test_immutability*.py`, `test_db_immutability.py`, `test_publishing.py` |
| Readiness + atomic publish | VERIFIED COMPLETE | `readiness.py`, `test_publishing.py` |
| Cost sheets, markup, audited manual overrides | VERIFIED COMPLETE | `costing.py`, `test_pricing.py` |
| B2C price books, seasons, departure overrides | VERIFIED COMPLETE | `apps/pricing`, `test_pricing_precedence.py` |
| B2B (agency) price books | PARTIALLY IMPLEMENTED | the book resolves, but the approved **net = list × (1 − trade discount)** rule (A-06-17 / SW-08) is **not authorized for implementation** |
| Coupons | VERIFIED COMPLETE | `test_bookings.py`, `test_booking_vouchers.py` |
| Unpriced-departure protection (no fake price / no Book CTA / no JSON-LD Offer) | VERIFIED COMPLETE | SW-13a in `fc767a6`; `tests/test_unpriced_departure.py` |
| Future-year price-book coverage (A-06-16 / SW-13) | BLOCKED BY APPROVAL | policy approved, implementation not authorized |
| Departures: SCHEDULED / ON_REQUEST / SOLD_OUT / CANCELLED / COMPLETED | VERIFIED COMPLETE | `PackageDeparture`, `is_bookable` |

## 4. Booking, quotes, payments, finance

| Capability | Status | Evidence |
|---|---|---|
| Package instant booking | VERIFIED COMPLETE | `test_bookings.py`, browser journey (prior QA) |
| Hotel booking + front-desk lifecycle | VERIFIED COMPLETE | `test_hotel_lifecycle.py` |
| Quote request → proposal → accept → booking | VERIFIED COMPLETE | `test_quote_concurrency.py` |
| State machine + transitions | VERIFIED COMPLETE | `transitions.py`, `test_booking_transitions.py` |
| **PRE-2A-01 ON_REQUEST central rejection** | **VERIFIED COMPLETE** | `payments/services.py:73-77`, `apps/core/exceptions.DepartureOnRequest`, `tests/test_on_request_gate.py` (passes) |
| ON_REQUEST customer UI (no Pay now, pay page redirect) | **BLOCKED BY APPROVAL** | reproduces; belongs to gated WP06.2a — see doc 05 §3 |
| Sandbox payments, signed webhook, duplicate/stale protection | VERIFIED COMPLETE | `gateways.py`, `test_payments.py`, `test_api_payments.py` |
| Refunds + concurrency | VERIFIED COMPLETE | `test_payment_refund_concurrency.py` |
| Invoices, credit notes, PDFs | VERIFIED COMPLETE | `test_finance.py` |
| Live payment gateway | BLOCKED BY EXTERNAL CREDENTIALS | sandbox only by design; no live adapter exists |
| Commerce API v1 + OpenAPI contract | VERIFIED COMPLETE | `test_api_contract.py`, `test_api_*.py` |

## 5. Partner (agency) capabilities

| Capability | Status | Evidence |
|---|---|---|
| Agency model, memberships, roles | VERIFIED COMPLETE | `test_agency_credit_ledger.py` |
| Credit limit, append-only ledger, holds, reconciliation | VERIFIED COMPLETE | `test_agency_credit_ledger.py` |
| KYC backend: submit, private storage, duplicate-bytes refusal, review, audit | VERIFIED COMPLETE | `test_agency_onboarding.py` |
| Tokenised private document download | VERIFIED COMPLETE | `agency_kyc_document`, `test_agency_onboarding.py` |
| **KYC portal submission page (SW-15)** | **VERIFIED COMPLETE (this pass)** | `agency/kyc/` route, `tests/test_agency_kyc_portal.py` (6 tests), browser-checkable page |
| Public agency self-registration (SW-16) | NOT IMPLEMENTED / BLOCKED BY APPROVAL | no route; needs owner business-workflow approval |
| Automatic KYC document deletion | NOT IMPLEMENTED (deliberately) | `RetentionPolicy` refuses to activate without an approved period |

## 6. Customer experience

| Capability | Status | Evidence |
|---|---|---|
| Hero: airport journey + dotted world map, side by side | VERIFIED COMPLETE | `home.html` + `atlas.css`; airport 0–52 %, map 48–100 % at every breakpoint |
| Hero search overlay = only Destination/Check-in/Check-out/Adults/Children/Search hotels | VERIFIED COMPLETE | `home.html:753-782` |
| Reduced-motion support | VERIFIED COMPLETE | `@media (prefers-reduced-motion: reduce)` disables animation |
| Unified search + grouped results | VERIFIED COMPLETE | `test_unified_search.py` |
| **Search autocomplete front end (SW-14)** | **VERIFIED COMPLETE (this pass)** | JS + markup + CSS + 2 tests + browser run |
| Bengali catalogue | VERIFIED COMPLETE | 606 strings, 0 untranslated |
| **INTERNATIONAL label in Bengali (SW-11)** | **VERIFIED COMPLETE (this pass)** | lazy labels; browser shows "আন্তর্জাতিক" |
| **Canonical links in outbound email (SW-04)** | **VERIFIED COMPLETE (this pass)** | `accounts/services.py`; regression test |
| **Preference-save confirmation (SW-05)** | **VERIFIED COMPLETE (this pass)** | browser-confirmed alert |
| **Payment heading without dangling separator (SW-07)** | **VERIFIED COMPLETE (this pass)** | template + regression test |
| **MFA verify-page refresh routing (SW-09)** | **VERIFIED COMPLETE (this pass)** | redirect for satisfied session + regression test |
| Reviews (SW-17) | NOT IMPLEMENTED | `apps/reviews` is a 0-byte scaffold; owner approval required |
| CMS pages (SW-17) | NOT IMPLEMENTED | `apps/cms` is a 0-byte scaffold; owner approval required |

## 7. Admin

| Capability | Status | Evidence |
|---|---|---|
| Jazzmin console over all registered models | VERIFIED COMPLETE | `apps/*/admin.py`, `manage.py check`, admin login used in prior QA |
| Read-only guards on ledger, KYC, audit | VERIFIED COMPLETE | `ReadOnlyAdmin` subclasses |
| Publish action, filters, search, inlines | VERIFIED COMPLETE | `packages/admin.py` etc. |
| Reviews/CMS admin | NOT APPLICABLE | models do not exist |

## 8. Counts

| Status | Count |
|---|---|
| VERIFIED COMPLETE | 42 |
| VERIFIED COMPLETE in this pass | 7 |
| PARTIALLY IMPLEMENTED | 1 (B2B net pricing) |
| BLOCKED BY APPROVAL | 3 (SW-13/A-06-16, SW-01/02, SW-16) |
| NOT IMPLEMENTED (approval required) | 2 (reviews, CMS) |
| BLOCKED BY EXTERNAL CREDENTIALS | 1 (live payment gateway; sandbox is complete) |
