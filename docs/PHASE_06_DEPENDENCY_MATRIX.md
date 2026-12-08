# Phase 06 — Dependency Matrix

**Document ID:** DEP-06-001
**Date:** 2026-12-05
**Status:** WP06.1 ACCEPTED. A-06-8..A-06-15 APPROVED for planning. Implementation NOT authorized.
**Baseline:** branch `freebuff/896e1c0ba7768433881cbbf3`; Phase 05 close `4cb8c5f`; WP06.1 accepted HEAD `03dc264`; approval baseline `2f86c5c`
**Reconciliation:** `docs/PHASE_06_BUSINESS_MODEL_RECONCILIATION.md`

## 1. Resolved dependency conflict: WP06.2 versus WP06.3

The original conflict — WP06.2 needed reviews from WP06.3 while being ordered
before it — remains resolved by splitting WP06.2:

- **WP06.2a — Package Accommodation Discovery:** package-first discovery and
  package accommodation/component discovery. Depends on WP06.1. May proceed
  only after its own gate.
- **WP06.2b — Package Accommodation/Component Review Integration:** review
  display in package context. Depends on WP06.3 and A-06-3.

No review-dependent filter, rating filter or review score breakdown may appear
before WP06.3 is complete and its aggregate is approved.

## 2. Dependency table

| WP | Name | Depends on | Blocks | Gate |
|---|---|---|---|---|
| WP06.1 | Unified Discovery and Search | none (reuses catalogue data) | WP06.2a | G1 — accepted |
| WP06.2a | Package Accommodation Discovery | WP06.1; A-06-8, A-06-9, A-06-13; A-06-2 for map if retained | WP06.2b (indirect) | G2 — not submitted |
| WP06.3 | Package Reviews, Ratings and Trust | bookings, WP05.2, file validation, roles, A-06-3 | WP06.2b | G3 — blocked by A-06-3 |
| WP06.2b | Package Accommodation/Component Review Integration | WP06.3, A-06-3 | — | G3b — not submitted |
| WP06.4 | Admin Supplier/Vendor Experience and Operational Boundaries | WP05.3, WP05.4, roles, A-06-12, A-06-14 | — | G4 — not submitted |
| WP06.5 | Package-first My Trips and Trip Planner | WP05.5, notifications, A-06-15 | — | G5 — not submitted |
| WP06.6 | Activities as Package Inclusions/Add-ons | inventory decision, booking services, voucher, A-06-2 (map), A-06-15 | WP06.7 (things to do) | G6 — not submitted |
| WP06.7 | Package/Destination Content and SEO | activities (WP06.6), A-06-4 | — | G7 — blocked by A-06-4 |
| WP06.8 | Customer Retention | finance, pricing approval, A-06-5 | — | G8 — blocked by A-06-5 |
| WP06.9 | Package-led Admin and Business Analytics | WP05.7 (completed), roles | — | G9 — not submitted |

Phase 05 dependencies (all completed at `4cb8c5f`): WP05.1 PII/document
protection; WP05.2 booking state machine; WP05.3 agency onboarding/KYC/credit/
ledger; WP05.4 Commerce API v1; WP05.5 voucher/document delivery; WP05.6
notifications; WP05.7 audit/query budgets/cache helpers (view-level caching is a
documented future enhancement); WP05.8 documentation/evidence reconciliation.

## 3. Approved integration sequence

1. WP06.1 — accepted and frozen.
2. WP06.2a — package accommodation discovery (G2 required).
3. WP06.3 — package reviews (G3 required; A-06-3 required).
4. WP06.2b — package accommodation/component reviews (G3b required).
5. WP06.4 — Admin supplier/vendor boundaries (G4 required).
6. WP06.5 — package-first My Trips (G5 required).
7. WP06.6 — activities as package inclusions/add-ons (G6 required).
8. WP06.7 — package/destination content and SEO (G7 required; A-06-4 required).
9. WP06.8 — only if A-06-5 is separately approved (G8).
10. WP06.9 — package-led analytics (G9 required).

A-06-8..A-06-15 approve this planning sequence only. They do not approve any
gate or authorize implementation.

## 4. Integration contracts

- **WP06.1 ↔ WP06.2a:** WP06.1 is accepted as delivered. WP06.2a must not
  extend standalone hotel discovery as the primary product. It implements the
  approved package-first and package-accommodation target; a future WP06.1
  revision is separately gated under A-06-8.
- **WP06.3 ↔ WP06.2b:** WP06.3 must expose an approved review aggregate for
  package reviews and, if A-06-3 permits, accommodation/component reviews.
  WP06.2b consumes only that aggregate. Exact field/contract names are
  **PENDING TECHNICAL INVESTIGATION**.
- **WP06.6 ↔ WP06.7:** “things to do” links to activities only when WP06.6
  ships and the activity is presented in the approved package context;
  otherwise omitted (no empty section).
- **WP06.8 ↔ finance:** no implementation without A-06-5.
- **WP06.9 ↔ WP05.7:** reuse the query-budget baseline; new dashboards state
  and meet their own budgets.

## 5. Availability and supplier contract

- Admin-published package/departure availability is the customer-facing truth.
- Supplier/component confirmation is internal and never presented as live
  supplier inventory.
- `ON_REQUEST` is an enquiry/confirmation workflow, not instant confirmation.
- No airline GDS, hotel channel-manager or supplier inventory integration is
  approved.
- Existing standalone hotel booking workflows are preserved and separate.

## 6. What must not happen

- No application code, model, migration, API, template, setting or dependency
  change under this planning approval.
- No review-dependent accommodation filter before WP06.3 and A-06-3.
- No standalone hotel discovery as the primary product.
- No standalone activity marketplace or external activity inventory.
- No supplier inventory, pricing or customer-confirmation authority.
- No planner mutation of bookings.
- No real availability claim without approved inventory.
- No new destination/content models duplicating existing ones.
- No loyalty implementation without A-06-5.
- No CMS/FAQ implementation without A-06-4.
- No view-level cache wiring without approval.
- No work package start without its own gate.

## 7. Remaining decision blockers

| Decision | Status | Blocks |
|---|---|---|
| A-06-2 — map provider | PENDING | WP06.2a map view, WP06.6 meeting-point map |
| A-06-3 — review moderation, eligibility, ownership, photos | PENDING — re-evaluated; owner clarification required | WP06.3, WP06.2b |
| A-06-4 — CMS/content model | PENDING | WP06.7 CMS/FAQs |
| A-06-5 — loyalty/referral finance | PENDING | WP06.8 |
