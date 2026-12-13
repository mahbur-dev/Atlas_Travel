# Atlas Travel Marketplace — Corrected Remaining Work Backlog

**Date:** 2026-12-09
**Mode:** Read-only correction. No implementation performed.
**Source of truth:** current repository source, tests and database.
**Correction basis:** `reports/MASTER_COMPLETION_AUDIT/ATLAS_MASTER_AUDIT_DECISION_RECONCILIATION.md`

This backlog corrects the earlier backlog. It does not authorize implementation.

## Legend

- **Approved**: owner decision exists and implementation is authorized.
- **Approved policy only**: policy is approved; implementation authorization is not verified.
- **Owner approval required**: decision or authorization is still needed.
- **Blocked — implementation authorization not verified**: policy may be approved, but implementation authorization cannot be verified.
- **Deferred / rejected**: must not be implemented under current decisions.
- **Skipped**: owner explicitly skipped; do not implement.

---

## P0 — Release Blockers

No P0 blocker was confirmed by automated checks. Items below are the closest candidates and are tracked as P1/P2.

---

## P1 — Required Before Customer Delivery

### BL-001 — Implement B2B net pricing (SW-08)
- Module: `apps/agencies`, `apps/pricing`
- Exact incomplete feature: B2B net price is not calculated as B2C list × (1 − configured trade discount).
- Evidence: SW-08 approved (A-06-17); no trade discount implementation found in `apps/`.
- Current status: Approved policy only — implementation pending.
- Approved formula: `B2C Published List × (1 − Configured Trade Discount)`. Verified discount: 8.00%.
- Customer/business impact: Agency quotes and bookings cannot use approved net pricing.
- Preservation requirements: existing B2C pricing, booking snapshots, quotes, payments and customer-facing pricing behavior must remain unchanged. No automatic repricing of historical or pending bookings.
- Dependencies: A-06-17 policy approval recorded.
- Required owner decision: Separate implementation authorization is still recorded as NOT AUTHORISED in the owner approval register.
- Recommended next action: Obtain explicit implementation authorization, then implement and test B2B net pricing.
- Complexity: Medium.

### BL-002 — Complete price coverage tooling (SW-13)
- Module: `apps/pricing`, `apps/packages`
- Exact incomplete feature: No coverage report, no seeder guardrail, no scheduled activation tooling.
- Evidence: A-06-16 policy approval recorded; C1 UI protection implemented and tested; coverage tooling absent.
- Current status: **BLOCKED — IMPLEMENTATION AUTHORIZATION NOT VERIFIED.**
- Customer/business impact: Unpriced departures can recur and block online sales.
- Preservation requirements: C1 UI protection (SW-13a) stays implemented. Existing booking, quote, invoice, payment and price snapshot behavior stays unchanged.
- Dependencies: A-06-16 policy approval recorded. No implementation authorization record found.
- Required owner decision: Explicit implementation authorization for the coverage tooling, seeder guardrail and scheduled activation tooling.
- Recommended next action: Do not implement until authorization is verified. Record the authorization if and when the owner grants it.
- Complexity: Medium.

### BL-003 — Add public agency registration (SW-16)
- Module: `apps/agencies`
- Exact incomplete feature: No public route, form or template for agency self-registration.
- Evidence: `apps/agencies/urls.py` has no register route.
- Current status: Not implemented.
- Customer/business impact: Agencies cannot self-serve; admin must create them.
- Dependencies: Commercial decision on self-serve versus invitation.
- Required owner decision: Yes.
- Recommended next action: Obtain owner decision, then implement application flow.
- Complexity: Medium.

### BL-004 — Add legal pages
- Module: `apps/cms` or templates
- Exact incomplete feature: No About, Contact, Terms or Privacy route.
- Evidence: No legal route in URLconfs.
- Current status: Not implemented.
- Customer/business impact: Payments proceed without linked policy pages.
- Dependencies: Owner supplies legal text.
- Required owner decision: Yes.
- Recommended next action: Owner provides legal content; implement page model and routes.
- Complexity: Medium.

### BL-005 — Implement reviews and moderation (SW-17)
- Module: `apps/reviews`
- Exact incomplete feature: Empty scaffold; no models, routes, templates or admin.
- Evidence: `apps/reviews` has no models.
- Current status: Not implemented.
- Customer/business impact: No customer reviews or ratings.
- Dependencies: Policy on verified-only reviews and moderation (A-06-03 pending).
- Required owner decision: Yes.
- Recommended next action: Scope and approve review model and moderation flow.
- Complexity: Large.

### BL-006 — Complete seeded content and SEO data
- Module: `apps/destinations`, `apps/packages`, `apps/cms`
- Exact incomplete feature: Missing meta titles and descriptions, hero images and alt text on several records; no published guides.
- Evidence: Database query results in the master audit.
- Current status: Content incomplete.
- Customer/business impact: Poor SEO and accessibility; weak storefront presentation.
- Dependencies: Editorial content.
- Required owner decision: No code decision; content ownership needed.
- Recommended next action: Complete editorial data entry.
- Complexity: Medium.

---

## P2 — Important Improvements

### BL-007 — Improve OpenAPI schema type hints
- Module: API serializers
- Exact incomplete feature: drf-spectacular warnings for unresolved type hints.
- Evidence: `check --deploy` output.
- Current status: Warning only.
- Customer/business impact: Weaker API documentation.
- Dependencies: None.
- Required owner decision: No.
- Recommended next action: Add type hints or `@extend_schema_field`.
- Complexity: Small.

### BL-008 — Harden production security headers
- Module: settings
- Exact incomplete feature: Optional HSTS subdomain and preload and X-Frame-Options hardening.
- Evidence: `check --deploy` warnings W005, W019, W021.
- Current status: Optional hardening.
- Customer/business impact: Stronger browser security posture.
- Dependencies: Deployment decision.
- Required owner decision: No for default; yes for preload.
- Recommended next action: Set explicit values during deployment.
- Complexity: Small.

### BL-009 — Add agency KYC document policy
- Module: `apps/agencies`
- Exact incomplete feature: KYC upload exists, but document types, retention and reviewer policy need owner definition.
- Evidence: `test_agency_kyc_portal.py`, missing feature map.
- Current status: Partially implemented.
- Customer/business impact: Compliance and operations readiness.
- Dependencies: Owner policy.
- Required owner decision: Yes.
- Recommended next action: Define and document KYC policy.
- Complexity: Medium.

### BL-010 — Add search autocomplete frontend polish
- Module: `apps/core`, templates, static JS
- Exact incomplete feature: Backend exists and frontend is wired, but browser QA of suggestions is not documented.
- Evidence: SW-14 tests pass.
- Current status: Implemented in code; QA incomplete.
- Customer/business impact: Better search UX.
- Dependencies: None.
- Required owner decision: No.
- Recommended next action: Run browser QA and accessibility checks.
- Complexity: Small.

---

## P3 — Optional / Future Roadmap

### BL-011 — MediaAsset central library (D12)
- Module: `apps.cms` or new media app
- Exact incomplete feature: Not implemented by decision.
- Evidence: D12 rejected.
- Current status: Rejected — must remain unimplemented.
- Customer/business impact: None required.
- Dependencies: None.
- Required owner decision: Would require reopening D12.
- Recommended next action: Do not implement.
- Complexity: Large.

### BL-012 — Author / updated-by foreign keys (D13)
- Module: `apps.destinations`, `apps.packages`
- Exact incomplete feature: Not implemented by decision.
- Evidence: D13 rejected.
- Current status: Rejected — must remain unimplemented.
- Customer/business impact: None required.
- Dependencies: `record_audit` covers audit logging.
- Required owner decision: Would require reopening D13.
- Recommended next action: Do not implement.
- Complexity: Medium.

### BL-013 — Bengali editorial-review gate (D3)
- Module: `apps.destinations`, `apps.packages`
- Exact incomplete feature: Not implemented by decision.
- Evidence: D3 deferred.
- Current status: Deferred — must remain unimplemented.
- Customer/business impact: Bengali copy renders immediately.
- Dependencies: Reviewer workflow.
- Required owner decision: Yes, before any implementation.
- Recommended next action: Do not implement until reviewer workflow is defined.
- Complexity: Medium.

### BL-014 — Package publication gate on SEO completeness (D4)
- Module: `apps.packages`
- Exact incomplete feature: Not implemented by decision.
- Evidence: D4 deferred.
- Current status: Deferred.
- Customer/business impact: SEO remains warning-only.
- Dependencies: None.
- Required owner decision: Yes.
- Recommended next action: Keep as warning; revisit later.
- Complexity: Small.

### BL-015 — Destination activation gate (D5)
- Module: `apps.destinations`
- Exact incomplete feature: Not implemented by decision.
- Evidence: D5 deferred.
- Current status: Deferred.
- Customer/business impact: No destination publish workflow.
- Dependencies: Larger workflow change.
- Required owner decision: Yes.
- Recommended next action: Keep `is_active` behavior.
- Complexity: Large.

---

## Skipped Work

### BL-016 — Bengali SEO schema enhancement (D1) — SKIPPED
- Module: `apps.destinations`, `apps.packages`
- Exact incomplete feature: `meta_title_bn` and `meta_description_bn` will not be added.
- Evidence: Owner's latest instruction skips D1.
- Current status: **SKIPPED.** Do not implement.
- Customer/business impact: Bengali pages continue to use existing meta fields with English fallback. No regression of existing SEO.
- Dependencies: None.
- Required owner decision: Reopening would require a new owner decision.
- Recommended next action: Do not implement. Preserve all existing SEO functionality.
- Complexity: Not applicable.

---

## Approved Work vs. Work Requiring Owner Approval vs. Blocked

### Approved policy only (implementation not yet authorized or done)
- BL-001 SW-08 B2B net pricing (formula approved; implementation pending)

### Blocked — implementation authorization not verified
- BL-002 SW-13 coverage tooling (policy approved; C1 UI protection implemented; coverage tooling blocked)

### Requires owner approval before implementation
- BL-003 SW-16 public agency registration
- BL-004 legal pages
- BL-005 SW-17 reviews and moderation
- BL-009 KYC document policy
- BL-013 D3 Bengali editorial review
- BL-014 D4 SEO publication gate
- BL-015 D5 destination activation gate

### Must remain unimplemented under current decisions
- BL-011 D12 MediaAsset library
- BL-012 D13 author / updated-by foreign keys

### Skipped
- BL-016 D1 Bengali SEO schema enhancement

---

**End of corrected backlog.**