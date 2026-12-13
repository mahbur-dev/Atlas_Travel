# Atlas Travel Marketplace — Master Remaining Work Backlog

**Date:** 2026-12-09  
**Mode:** Read-only audit. No implementation performed.  
**Source of truth:** current repository source, tests and database.

## Legend

- **Approved**: owner decision exists and implementation is authorized.
- **Owner approval required**: decision or authorization is still needed.
- **Deferred / rejected**: must not be implemented under current decisions.

---

## P0 — Release Blockers

No P0 blocker was confirmed by automated checks. Items below are the closest candidates and are tracked as P1/P2.

---

## P1 — Required Before Customer Delivery

### BL-001 — Implement B2B net pricing
- Module: `apps/agencies`, `apps/pricing`
- Exact incomplete feature: B2B net price is not calculated as B2C list × (1 − configured trade discount).
- Evidence: SW-08 approved; no trade discount implementation found in `apps/`.
- Current status: Approved — implementation pending.
- Customer/business impact: Agency quotes and bookings cannot use approved net pricing.
- Dependencies: Owner decision A-06-17 already recorded.
- Required owner decision: None; implementation authorization already exists.
- Recommended next action: Implement and test B2B net pricing.
- Complexity: Medium.

### BL-002 — Complete price coverage tooling
- Module: `apps/pricing`, `apps/packages`
- Exact incomplete feature: No coverage report, no seeder guardrail, no scheduled activation tooling.
- Evidence: SW-13 approved; C1 UI protection exists; coverage tooling absent.
- Current status: Approved — partially implemented.
- Customer/business impact: Unpriced departures can recur and block online sales.
- Dependencies: Owner decision A-06-16.
- Required owner decision: None for approved scope.
- Recommended next action: Implement coverage report and guardrail.
- Complexity: Medium.

### BL-003 — Add public agency registration
- Module: `apps/agencies`
- Exact incomplete feature: No public route, form or template for agency self-registration.
- Evidence: `apps/agencies/urls.py` has no register route; SW-16.
- Current status: Not implemented.
- Customer/business impact: Agencies cannot self-serve; admin must create them.
- Dependencies: Commercial decision on self-serve vs invitation.
- Required owner decision: Yes.
- Recommended next action: Obtain owner decision, then implement application flow.
- Complexity: Medium.

### BL-004 — Add legal pages
- Module: `apps/cms` or templates
- Exact incomplete feature: No About, Contact, Terms or Privacy route.
- Evidence: No legal route in URLconfs; SW-17 / F-6.
- Current status: Not implemented.
- Customer/business impact: Payments proceed without linked policy pages.
- Dependencies: Owner supplies legal text.
- Required owner decision: Yes.
- Recommended next action: Owner provides legal content; implement page model/routes.
- Complexity: Medium.

### BL-005 — Implement reviews and moderation
- Module: `apps/reviews`
- Exact incomplete feature: Empty scaffold; no models, routes, templates or admin.
- Evidence: `apps/reviews` has no models; SW-17.
- Current status: Not implemented.
- Customer/business impact: No customer reviews or ratings.
- Dependencies: Policy on verified-only reviews and moderation.
- Required owner decision: Yes.
- Recommended next action: Scope and approve review model and moderation flow.
- Complexity: Large.

### BL-006 — Complete seeded content and SEO data
- Module: `apps/destinations`, `apps/packages`, `apps/cms`
- Exact incomplete feature: Missing meta titles/descriptions, hero images and alt text on several records; no published guides.
- Evidence: Database query results in master audit.
- Current status: Content incomplete.
- Customer/business impact: Poor SEO and accessibility; weak storefront presentation.
- Dependencies: Editorial content.
- Required owner decision: No code decision; content ownership needed.
- Recommended next action: Complete editorial data entry.
- Complexity: Medium.

---

## P2 — Important Improvements

### BL-007 — Complete Bengali SEO schema enhancement (D1)
- Module: `apps/destinations`, `apps/packages`
- Exact incomplete feature: `meta_title_bn` and `meta_description_bn` not yet added.
- Evidence: Owner approved D1 on 2026-12-09; addendum created.
- Current status: Approved — implementation pending.
- Customer/business impact: Bengali pages can emit Bengali meta once implemented.
- Dependencies: Migration and view/template updates.
- Required owner decision: Already approved.
- Recommended next action: Implement D1-only scope.
- Complexity: Medium.

### BL-008 — Improve OpenAPI schema type hints
- Module: API serializers
- Exact incomplete feature: drf-spectacular warnings for unresolved type hints.
- Evidence: `check --deploy` output.
- Current status: Warning only.
- Customer/business impact: Weaker API documentation.
- Dependencies: None.
- Required owner decision: No.
- Recommended next action: Add type hints or `@extend_schema_field`.
- Complexity: Small.

### BL-009 — Harden production security headers
- Module: settings
- Exact incomplete feature: Optional HSTS subdomain/preload and X-Frame-Options hardening.
- Evidence: `check --deploy` warnings W005, W019, W021.
- Current status: Optional hardening.
- Customer/business impact: Stronger browser security posture.
- Dependencies: Deployment decision.
- Required owner decision: No for default; yes for preload.
- Recommended next action: Set explicit values during deployment.
- Complexity: Small.

### BL-010 — Add agency KYC document policy
- Module: `apps/agencies`
- Exact incomplete feature: KYC upload exists, but document types, retention and reviewer policy need owner definition.
- Evidence: `test_agency_kyc_portal.py`, missing feature map.
- Current status: Partially implemented.
- Customer/business impact: Compliance and operations readiness.
- Dependencies: Owner policy.
- Required owner decision: Yes.
- Recommended next action: Define and document KYC policy.
- Complexity: Medium.

### BL-011 — Add search autocomplete frontend polish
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

### BL-012 — MediaAsset central library
- Module: `apps.cms` or new media app
- Exact incomplete feature: Not implemented by decision.
- Evidence: D12 rejected.
- Current status: Rejected — must remain unimplemented.
- Customer/business impact: None required.
- Dependencies: None.
- Required owner decision: Would require reopening D12.
- Recommended next action: Do not implement.
- Complexity: Large.

### BL-013 — Author / updated-by foreign keys
- Module: `apps.destinations`, `apps.packages`
- Exact incomplete feature: Not implemented by decision.
- Evidence: D13 rejected.
- Current status: Rejected — must remain unimplemented.
- Customer/business impact: None required.
- Dependencies: `record_audit` covers audit logging.
- Required owner decision: Would require reopening D13.
- Recommended next action: Do not implement.
- Complexity: Medium.

### BL-014 — Bengali editorial-review gate
- Module: `apps.destinations`, `apps.packages`
- Exact incomplete feature: Not implemented by decision.
- Evidence: D3 deferred.
- Current status: Deferred — must remain unimplemented.
- Customer/business impact: Bengali copy renders immediately.
- Dependencies: Reviewer workflow.
- Required owner decision: Yes, before any implementation.
- Recommended next action: Do not implement until reviewer workflow is defined.
- Complexity: Medium.

### BL-015 — Package publication gate on SEO completeness
- Module: `apps.packages`
- Exact incomplete feature: Not implemented by decision.
- Evidence: D4 deferred.
- Current status: Deferred.
- Customer/business impact: SEO remains warning-only.
- Dependencies: None.
- Required owner decision: Yes.
- Recommended next action: Keep as warning; revisit later.
- Complexity: Small.

### BL-016 — Destination activation gate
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

## Approved Work vs. Work Requiring Owner Approval

### Approved and ready for implementation
- BL-001 SW-08 B2B net pricing
- BL-002 SW-13 coverage tooling
- BL-007 D1 Bengali SEO fields

### Requires owner approval before implementation
- BL-003 SW-16 public agency registration
- BL-004 legal pages
- BL-005 SW-17 reviews and moderation
- BL-010 KYC document policy
- BL-014 D3 Bengali editorial review
- BL-015 D4 SEO publication gate
- BL-016 D5 destination activation gate

### Must remain unimplemented under current decisions
- BL-012 D12 MediaAsset library
- BL-013 D13 author / updated-by foreign keys

---

**End of backlog.**
