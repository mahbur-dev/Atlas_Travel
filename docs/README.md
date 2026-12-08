# Atlas — Phase 00 Documentation Set

**Project:** Atlas — International Travel Package Marketplace
**Phase:** 00 — Planning, Architecture & Documentation
**Status:** COMPLETED (revision 1.2) — approved for implementation
**Version:** 1.2
**Date:** 2026-11-27
**Revision:** 1.1 incorporated the owner-approved decisions **BD-01** (shared hotel inventory +
standalone hotel booking) and **BD-02** (hybrid package costing). **1.2** resolves every audit
item C-01…C-06 and M-01…M-06 in [REVISION_1.2_RESOLUTIONS.md](REVISION_1.2_RESOLUTIONS.md) and
amends the conflicting passages in place. Full change list: [CHANGELOG.md](CHANGELOG.md).

---

## 1. What this set is

Thirteen documents, an index and a change log, defining a commercial international travel and
stay marketplace: a destination-led discovery storefront, a relational package **and hotel**
inventory and pricing engine, three booking paths (instant package, standalone hotel, quote),
a B2B agency channel, bilingual content, and the operational and security controls behind them.

Hotels are sold inside packages **and** on their own, from one shared per-night inventory ledger
(BD-01). Package cost is calculated from components and may be adjusted by authorized staff with
a complete audit trail, then marked up to a selling price with a measured margin (BD-02).

> **Implementation note (2026-11-29).** This Phase 00 document set is now backed by a working
> implementation of Phases 01–04. The statements below about Phase 00 being planning-only
> describe the document set's original scope; see the repository [README.md](../README.md)
> for setup, test results and current phase status, and [QA_REPORT.md](QA_REPORT.md) for the
> browser QA evidence. No live payment credential or deployment is included.

---

## 2. Reading order

| Order | Document | Read it for |
|---|---|---|
| 1 | [PRD.md](PRD.md) | What is being built, for whom, and what "done" means |
| 2 | [ARCHITECTURE.md](ARCHITECTURE.md) | System shape, Django app structure, module boundaries, risks |
| 3 | [DATABASE_DESIGN.md](DATABASE_DESIGN.md) | Every table, constraint, index, deletion policy, and the ERDs |
| 4 | [PACKAGE_ENGINE.md](PACKAGE_ENGINE.md) | How packages are composed, versioned, priced and reproduced |
| 5 | [BOOKING_WORKFLOW.md](BOOKING_WORKFLOW.md) | The two booking lifecycles, states, guards and concurrency |
| 6 | [BUSINESS_RULES.md](BUSINESS_RULES.md) | The binding rule catalogue (BR-*) with enforcement points |
| 7 | [ROLES_PERMISSIONS.md](ROLES_PERMISSIONS.md) | Staff, B2C and B2B permission matrices and tenant isolation |
| 8 | [API_CONTRACTS.md](API_CONTRACTS.md) | Endpoint surface, envelopes, error codes, webhooks |
| 9 | [UI_UX_SPECIFICATION.md](UI_UX_SPECIFICATION.md) | Design tokens, page specs, accessibility, admin UX |
| 10 | [SECURITY.md](SECURITY.md) | Threat model, payment security, PII, audit, incident response |
| 11 | [TESTING_STRATEGY.md](TESTING_STRATEGY.md) | What is tested, how, and the gates that block a merge |
| 12 | [ROADMAP.md](ROADMAP.md) | Phases 01–09 and the Phase 01 implementation specification |
| 13 | [DECISIONS.md](DECISIONS.md) | ADR-001…022, open business questions Q-01…Q-14, assumptions |

---

## 3. Document map

| ID | File | Primary question it answers |
|---|---|---|
| PRD-001 | `PRD.md` | Why does this product exist and what must it do? |
| ARCH-001 | `ARCHITECTURE.md` | How is the system shaped and why? |
| DB-001 | `DATABASE_DESIGN.md` | What is stored, and how is integrity enforced? |
| PKG-001 | `PACKAGE_ENGINE.md` | How is a package composed, priced and kept reproducible? |
| BKG-001 | `BOOKING_WORKFLOW.md` | How does a booking move from intent to confirmation? |
| BR-001 | `BUSINESS_RULES.md` | What rules are binding, and where are they enforced? |
| RBAC-001 | `ROLES_PERMISSIONS.md` | Who may do what, to whose data? |
| API-001 | `API_CONTRACTS.md` | What is the external interface contract? |
| UX-001 | `UI_UX_SPECIFICATION.md` | What does the product look and feel like, and for whom? |
| SEC-001 | `SECURITY.md` | How are money, identity and PII protected? |
| QA-001 | `TESTING_STRATEGY.md` | How do we know it works? |
| RM-001 | `ROADMAP.md` | In what order is it built? |
| ADR/Q | `DECISIONS.md` | What has been decided, what is still open? |
| LOG-001 | `CHANGELOG.md` | What changed in each revision, and why? |
| REV-1.2 | `REVISION_1.2_RESOLUTIONS.md` | **Normative.** How do holds, capacity units, money, documents, FX and allotments actually work? |

---

## 4. Canonical vocabulary

These names are used identically across every document. Implementation must not invent
synonyms.

| Concept | Meaning |
|---|---|
| **Package** | The sellable product identity (title, destination, duration, visibility) |
| **PackageVersion** | Immutable composition of a package; bookings reference this, never `Package` |
| **Departure** | A `PackageAvailability` row: one dated instance with capacity |
| **Hold** | Temporary capacity reservation during checkout, with expiry |
| **PriceBook / PriceRule** | Currency- and market-scoped pricing for a version |
| **PriceSnapshot** | Frozen itemized price evidence stored on a booking or quote |
| **Net rate** | Price to an agency before its own markup (RESELLER mode) |
| **Commission** | Atlas's payment to an agency (AGENT mode) |
| **Verified payment** | Payment with a valid gateway signature or finance-approved proof |
| **Quote** | A priced, time-limited offer produced from a quote request |
| **Room inventory** | Per-night ledger of total/blocked/held/sold rooms for one room type |
| **Room reservation** | The record that holds or consumes rooms for specific nights, for any channel |
| **Allotment** | A room block pre-held for a package departure or an agency, released at T−N |
| **Hotel booking** | A `Booking` with `product_type = HOTEL` and one or more `BookingRoom` lines |
| **Cost sheet** | Approved component-level cost of one package version |
| **Selling price** | Cost plus authorized markup, reconciled with the price book before publication |
| **Margin** | `(net revenue − final cost) / net revenue`, measured before tax |

**Status vocabularies** (single source of truth):

- Booking: `DRAFT`, `PENDING_PAYMENT`, `PAYMENT_UNDER_REVIEW`, `CONFIRMED`, `IN_PROGRESS`,
  `COMPLETED`, `CANCELLED`, `EXPIRED`, `FAILED`
- Payment status (booking level): `UNPAID`, `PARTIALLY_PAID`, `PAID`, `REFUND_PENDING`,
  `PARTIALLY_REFUNDED`, `REFUNDED`
- Payment (row level): `INITIATED`, `PENDING`, `UNDER_REVIEW`, `VERIFIED`, `REJECTED`,
  `FAILED`, `CANCELLED`, `REFUNDED`, `PARTIALLY_REFUNDED`
- Quote request: `NEW`, `UNDER_REVIEW`, `OFFER_SENT`, `NEGOTIATION`, `ACCEPTED`, `DECLINED`,
  `EXPIRED`, `CANCELLED`
- Quote: `DRAFT`, `SENT`, `ACCEPTED`, `DECLINED`, `EXPIRED`, `SUPERSEDED`

---

## 5. Non-negotiable invariants

If any of these is violated, the system is wrong regardless of what else works.

1. An unverified payment never confirms a paid booking.
2. A published package version is immutable; bookings keep their version and price snapshot.
3. Seats can never be oversold: `booked + held ≤ capacity`, enforced by the database.
4. Rooms can never be double-booked: `held + sold + blocked ≤ total` **per night**, enforced by
   the database, with per-night row locks as the mutex.
5. A package departure is sellable only when **both** seats and rooms allow it.
6. Agency data isolation is absolute and enforced server-side.
7. Every monetary value is `Decimal` with an explicit currency.
8. Every financial mutation — including every cost and price override — is audited with a reason.
9. Cost, supplier rates and margin are internal; they never appear in a customer, public or
   agency response, export or PDF.
10. A published package version's composition, cost sheet and selling price are all immutable;
    bookings keep their version, snapshot and margin evidence.
11. No business logic in views, templates or admin classes.

---

## 6. Scope boundaries

**In Phase 00:** planning, architecture, data design, workflows, rules, permissions, security,
testing, roadmap.

**Not in Phase 00:** any implementation, payment integration, deployment, hosting, demo
content, or business module.

**Not in the product at GA:** supplier API integrations, native apps, microservices, dynamic
yield pricing, loyalty programme, channel manager.

---

## 7. Open items before later phases

Nineteen business decisions remain open (`DECISIONS.md` §3), each with a recommended default and
a blocking phase (Q-04 is resolved and recorded in §6). The four new ones introduced by BD-01/BD-02
affect delivery soonest:

| Question | Blocks | Recommended default |
|---|---|---|
| Q-15 Allotment release window | Phase 02/05 | 21 days before check-in, overridable |
| Q-16 Default hotel cancellation shape | Phase 05 | Free to 7 days, 50% 3–6, 100% <72h, no-show 1 night |
| Q-18 Margin threshold / negative-margin approval | Phase 03 | Warn <8%, block <0%, PRICING_MANAGER approves thin |
| Q-19 Hotel tax per night vs stay subtotal | Phase 03/05 | On the stay subtotal, one rounding |

The three pre-existing questions that most affect delivery:

| Question | Blocks | Recommended default |
|---|---|---|
| Q-01 Payment gateway selection | Phase 05 | One local gateway + bank transfer |
| Q-02 Agency billing mode and credit terms | Phase 06 | RESELLER, prepaid, credit by exception |
| Q-03 Cancellation penalty base | Phase 05 | Penalty on travel value, tax refunded proportionally |

---

## 8. Approval gate

Phase 00 is complete as documentation, at revision 1.1. **Phase 01 does not start without
explicit user approval.** On approval, Phase 01 begins with the repository skeleton and the
custom user model, per `ROADMAP.md` §3.4 — which now also includes the eighth staff role
(`PRICING_MANAGER`) and the extended permission codenames.

No implementation, payment integration, deployment or demo data exists in this workspace, and
none may be created before that approval.
