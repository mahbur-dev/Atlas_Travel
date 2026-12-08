# Phase 06 — Owner Approval and Implementation Boundary

**Document ID:** BOUND-06-001
**Date:** 2026-12-05
**Status:** DERIVED SUMMARY — authoritative decision register is
`docs/PHASE_06_OWNER_DECISIONS.md` (DEC-06-001)
**Baseline:** accepted WP06.1 `03dc264`; prior reconciliation `2f86c5c`

This report records the boundary created by the owner's approval of A-06-8 to
A-06-15. It does not replace the decision register and does not approve any work
package.

## 1. Approved for future planning

A-06-8..A-06-15 are **APPROVED**:

| ID | Approved scope |
|---|---|
| A-06-8 | Standalone hotel results become package accommodation discovery; existing standalone hotel pages and booking workflows are preserved. |
| A-06-9 | Package discovery inputs: destination + date + adults/children/rooms. |
| A-06-10 | Instant Booking + Request a Quote; `ON_REQUEST` requires enquiry and Admin confirmation. |
| A-06-11 | Admin sales window, booking cutoff, minimum notice, maximum party and stop-new-booking controls. |
| A-06-12 | Admin-published availability is authoritative; supplier confirmation is internal. |
| A-06-13 | WP06.2a/2b re-scope to package accommodation and component reviews. |
| A-06-14 | Supplier records are internal vendor/cost records; no supplier inventory authority. |
| A-06-15 | Package-first My Trips; activities are package inclusions/add-ons. |

## 2. Not approved

- **A-06-2** map provider — PENDING.
- **A-06-3** review moderation, eligibility, ownership and photo storage —
  PENDING, re-evaluated under the package-led model; separate owner
  clarification required. A-06-13 does not approve it.
- **A-06-4** CMS/content model — PENDING.
- **A-06-5** loyalty/referral finance — PENDING.
- **G2..G9** work-package gates — NOT APPROVED.
- WP06.2a, WP06.2b and all later implementation — **BLOCKED — NOT AUTHORIZED**.

## 3. Work-package boundary

| WP | Planning status | Implementation status |
|---|---|---|
| WP06.1 | Accepted as delivered | ACCEPTED AND FROZEN |
| WP06.2a — Package Accommodation Discovery | Scope approved | BLOCKED — NOT AUTHORIZED; PENDING TECHNICAL INVESTIGATION |
| WP06.2b — Accommodation/Component Reviews | Scope approved | BLOCKED — depends on WP06.3 and A-06-3 |
| WP06.3 — Package Reviews | Scope re-evaluated | BLOCKED — A-06-3 PENDING OWNER DECISION |
| WP06.4 — Admin Supplier/Vendor Boundaries | Scope approved | BLOCKED — NOT AUTHORIZED; partner surfaces pending investigation |
| WP06.5 — Package-first My Trips | Scope approved | BLOCKED — NOT AUTHORIZED; grouping pending investigation |
| WP06.6 — Activities as Package Add-ons | Scope approved | BLOCKED — NOT AUTHORIZED; add-on mechanics pending investigation |
| WP06.7 — Package/Destination Content | Planned | BLOCKED — A-06-4 PENDING |
| WP06.8 — Retention | Planned | BLOCKED — A-06-5 PENDING |
| WP06.9 — Package-led Analytics | Planned | NOT AUTHORIZED |

## 4. WP06.2a proposed scope (planning only)

WP06.2a is now package accommodation/component discovery, not standalone hotel
discovery:

- destination, date/month, adults, children and rooms as inputs;
- published packages with eligible departures and party capacity;
- package accommodation/component discovery from the Admin-managed
  accommodation catalogue;
- accommodation comparison in package context;
- no standalone hotel rate/book CTA as the primary product;
- existing `/hotels/` pages and booking workflows preserved;
- full booking eligibility and `ON_REQUEST` confirmation rules are separate
  approved scope, not implemented in WP06.2a;
- exact date/party matching, component schema and query budgets are **PENDING
  TECHNICAL INVESTIGATION**.

This is a planning statement. It is not an implementation specification and not
authorization to start WP06.2a.

## 5. Approved dependency sequence

WP06.1 accepted → WP06.2a → WP06.3 → WP06.2b → WP06.4 → WP06.5 → WP06.6 →
WP06.7 → WP06.9; WP06.8 only if A-06-5 is separately approved.

Each arrow requires its own gate approval. A-06-8..A-06-15 do not approve any
gate.

## 6. Frozen boundaries

The approval does not change:

- WP06.1 implementation or acceptance;
- package costing/pricing, booking state machine, payments, refunds, invoices,
  credit notes, vouchers, agency credit/ledger or B2B flows;
- passport/PII security and private document handling;
- Django, DRF, MySQL, Redis, Celery or the single `atlas/settings.py`
  architecture;
- standalone hotel booking workflows.

No model, migration, API, template, setting, dependency or test was changed for
this approval.
