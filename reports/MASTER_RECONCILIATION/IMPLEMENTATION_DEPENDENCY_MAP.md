# Implementation Dependency Map

**Document:** 09/10 of the Master Reconciliation set
**Date:** 2026-12-08

---

## 1. Dependency graph of the open items

```
PRE-2A-01 (service guard)            [DONE — do not touch]
   └── WP06.2a  SW-01 (no Pay action)  + SW-02 (selector copy)
          requires: owner authorization for WP06.2a
          affects:  bookings/views.py, bookings/detail.html, packages/detail.html
          blocks nothing else

A-06-16 (price coverage policy)      [APPROVED, NOT AUTHORISED]
   └── SW-13  seed/price-book coverage
          requires: authorization (+ chosen option)
          interacts with: SW-13a (already delivered UI protection)

A-06-17 (B2B net pricing policy)     [APPROVED, NOT AUTHORISED]
   └── SW-08  price_party(segment=B2B) calculation
          requires: authorization, discount storage decision, rounding decision
          interacts with: agency ledger (must not retro-change posted bookings)

SW-15 (KYC portal)                   [DONE]
   └── SW-16 (public registration)
          requires: owner approval of the business workflow
          reuses: apply_agency, email verification, KYC submission, admin approval

WP06.3 package reviews               [NOT AUTHORISED]
   ├── SW-17 reviews app (models, eligibility, moderation)
   └── WP06.2b component reviews (depends on WP06.3)

WP06.7 CMS / destination content     [NOT AUTHORISED]
   └── SW-17 cms app (pages, FAQs, SEO, drafts, bilingual)

WP06.4 admin supplier experience     [NOT AUTHORISED]
WP06.5 package-first My Trips        [PARTIAL — standalone hotel My Trips exists]
WP06.6 activities as add-ons         [PRESERVED as components; no standalone market]
WP06.8 retention/loyalty/referral    [NOT AUTHORISED]
WP06.9 admin analytics               [NOT AUTHORISED]
```

## 2. Ordering constraints

| Constraint | Reason |
|---|---|
| SW-01 after WP06.2a authorization | Gate is explicit; UI change touches a sale surface |
| SW-08 before any B2B price display change | One calculation is authoritative; UI must not preview a different number |
| SW-13 before seeding future-year books | Seed data must follow the approved coverage policy |
| WP06.3 before WP06.2b | Component reviews need the review model/moderation from WP06.3 |
| Reviews before "verified review" badges anywhere | A badge without eligibility logic is a trust defect |
| CMS before destination page rewrites | Content must come from an approved model, not hard-coded copy |
| Any schema change: labels-only where possible | This pass proved SW-11 needed **no** migration |

## 3. What this pass changed, and what it depends on

| Change | Depends on | Could break |
|---|---|---|
| SW-04 email link | `settings.ATLAS_SITE_URL` | Email tests that assert a host; updated tests assert the canonical URL |
| SW-05 message | `django.contrib.messages` in base template | none (it already renders messages) |
| SW-07 heading | `Booking.is_custom`, `package_version_id`, `departure_id` | none (display only) |
| SW-09 redirect | `MFA_SESSION_KEY` and `_safe_next` | MFA tests; all still pass |
| SW-11 lazy labels | translation catalogue | migration autodetector (reports no change); immutability fields (label-only) |
| SW-14 autocomplete | existing `api:search-autocomplete` contract | the plain form still submits; JS is additive |
| SW-15 KYC portal | `submit_kyc`, `validate_document_upload`, private storage, membership resolution | existing KYC tests still pass |

## 4. Safe parallelisation

* SW-04, SW-05, SW-07, SW-09, SW-11, SW-14 are independent of each other.
* SW-15 depends on no other open item; SW-16 depends on SW-15 plus approval.
* SW-08 and SW-13 must be sequenced after their approvals and before any
  presentation change that would expose their numbers.
* SW-01/02 is independent of everything above but gated on its own work package.
