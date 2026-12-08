# WP06.2a — Implementation Readiness Assessment

**Project:** Atlas — International Travel Package Marketplace
**Work package:** WP06.2a — Package Accommodation Discovery
**Document:** WP06.2A-IR
**Status:** **ASSESSMENT ONLY — IMPLEMENTATION NOT AUTHORIZED**
**Date:** 2026-12-06
**Verdict:** **NOT READY — OWNER AND TECHNICAL RESOLUTIONS REQUIRED**

---

## 1. Baseline

| Item | Value |
|---|---|
| Accepted work package | WP06.1 — Unified Discovery and Search |
| WP06.1 implementation commit | `9df6956` |
| Accepted repository state | `03dc264` |
| Prior reconciliation | `2f86c5c` |
| Approval documentation | `2090e2f`, `469d8f3` |
| Owner decisions for this scope | A-06-8, A-06-9, A-06-10, A-06-13 |
| Implementation gate | G2 — **NOT SUBMITTED** |
| Application code changes | **None** |
| Model or migration changes | **None** |
| Test changes | **None** |
| Deployment | **None** |

The five WP06.2a planning documents are:

| Document | Purpose | Status |
|---|---|---|
| [WP06_2A_TECHNICAL_SPEC.md](WP06_2A_TECHNICAL_SPEC.md) | Proposed discovery design and boundaries | Produced |
| [WP06_2A_ACCEPTANCE_CRITERIA.md](WP06_2A_ACCEPTANCE_CRITERIA.md) | Measurable criteria and proposed tests | Produced |
| [WP06_2A_DATA_AND_QUERY_DESIGN.md](WP06_2A_DATA_AND_QUERY_DESIGN.md) | Existing data use, matching, query budgets and schema gaps | Produced |
| [WP06_2A_GAP_AND_RISK_REPORT.md](WP06_2A_GAP_AND_RISK_REPORT.md) | Gaps, risks and unresolved questions | Produced |
| This document | Readiness verdict, prerequisites and proposed scope | Produced |

---

## 2. Readiness verdict

**WP06.2a is not implementation-ready.**

The scope is approved and the current state is understood, but the design
depends on decisions that are still pending and on a bulk availability
approach that has not been proven. Starting implementation now would force
engineering to guess at owner policy, invent a timezone rule, silently ignore
the rooms input or ship an N+1 query pattern.

The following table states readiness by area.

| Area | Readiness | Reason |
|---|---|---|
| Owner scope | Ready | A-06-8, A-06-9, A-06-10 and A-06-13 are approved for planning |
| Current-state inventory | Ready | Models, services, routes, APIs, admin, i18n and QA inspected |
| Input contract | Partly ready | Destination/date/month/adults/children are represented; rooms is unresolved |
| Date matching | Not ready | Exact-date versus month and reference timezone are unresolved |
| Party matching | Partly ready | Capacity accepts adults/children; booking and price do not persist requested rooms |
| Availability truthfulness | Not ready | `ON_REQUEST` booking behaviour contradicts the rule; availability is per-night |
| Component discovery | Partly ready | Component fields exist; filters and component-less package state are unresolved |
| Pricing truthfulness | Partly ready | From-price is not departure-specific; date-specific price is not bulk |
| Query performance | Not ready | No bulk helper and no approved budget |
| Security | Ready | Publication, visibility, B2B isolation and PII rules are known |
| Admin controls | Not ready | A-06-11 controls do not exist and are separate scope |
| API contract | Not ready | Documented filters and body do not match implementation |
| Bilingual | Partly ready | Pattern exists; new labels and meal-plan name are unresolved |
| Responsive QA | Partly ready | Harness exists; new journey is not defined |
| Regression protection | Ready | WP06.1 and standalone hotel tests exist |

---

## 3. Prerequisites before G2

### 3.1 Required owner decisions

| Prerequisite | Owner decision needed | Blocks |
|---|---|---|
| P1 — Rooms input | Is it omitted, filter-only with a warning, or supported end-to-end in a separate WP? | Input contract, price, booking, acceptance |
| P2 — `ON_REQUEST` boundary | Is the instant-booking defect fixed in WP06.2a, in a separate WP, or explicitly excluded from the WP06.2a claim? | Truthful CTA, acceptance AC-2A-09 |
| P3 — Reference timezone | `Asia/Dhaka`, a configured operating timezone or the customer timezone? | Date matching, cutoffs and "today" |
| P4 — Date semantics | Exact departure start date, a week window or "on or after"? | Search results |
| P5 — Component-less packages | Exclude, label seat-only or label "accommodation to be confirmed"? | Result eligibility and card |
| P6 — Own allotment | Include the package's own allotment in discovery capacity? | Capacity correctness |
| P7 — Price display | From-price only, bulk date price or detail-only price? | Card price and query budget |
| P8 — Candidate semantics | Exact count, bounded candidate set or no availability filter? | Pagination and performance |
| P9 — Query budgets | Approve 12 without date/party, 18 with date/party, 22 with price rules, or another number? | Performance acceptance |
| P10 — Enquiry departure | Add a structured departure reference to the quote request, or keep package-level enquiries? | `ON_REQUEST` journey |

### 3.2 Required technical evidence

| Prerequisite | Evidence needed | Blocks |
|---|---|---|
| T1 — Bulk availability prototype | Query count and values matching `sellable_rooms` for a 20-package fixture | Query budget |
| T2 — Index check | `EXPLAIN` for inventory, reservation, allotment and departure queries at realistic size | Performance |
| T3 — Party derivation | Comparison of fixed profile, `rooms_for` and requested rooms against real occupancy | Party matching |
| T4 — Allotment inclusion | Bulk arithmetic that adds the caller's own remaining and excludes others | Capacity correctness |
| T5 — Price failure | A missing price book yields "Price on request" on page and API | Price display |
| T6 — API contract correction | A precise list of implemented versus documented parameters and body fields | API scope |
| T7 — Browser QA journey | A defined package date/party journey and screenshot budget | Responsive acceptance |
| T8 — Bengali label inventory | Every new label and its fallback | Bilingual acceptance |

### 3.3 Required documentation correction

The following existing documentation statements are inaccurate and must not
be propagated by WP06.2a:

| Document | Statement | Actual behaviour |
|---|---|---|
| `docs/API_CONTRACTS.md` | Package filters `departure_from`, `departure_to`, `pax`, `price_min`, `price_max`, `star_rating` | Not implemented |
| `docs/API_CONTRACTS.md` | Package price body includes `children_ages[]`, `infants`, `addon_ids[]` | Serializer accepts `children`, `parties`, `coupon_code` |
| `docs/BUSINESS_RULES.md` BR-AVL-06 | `ON_REQUEST` accepts quote requests only | Booking path accepts instant `ON_REQUEST` |
| `docs/PACKAGE_ENGINE.md` §9.4 | `ON_REQUEST` never accepts instant bookings | Booking path accepts instant `ON_REQUEST` |

Correction of these documents is a separate documentation decision unless the
owner explicitly includes it in WP06.2a. Do not silently rewrite them to match
the implementation, and do not silently rewrite the implementation to match
them.

---

## 4. Proposed implementation scope if G2 is approved

This section is conditional. It describes what a future approved WP06.2a would
change; nothing here is authorized now.

### 4.1 Proposed application changes

| Area | Proposed change | Risk |
|---|---|---|
| Package discovery service | Add date/month, adults/children and optional rooms parsing; add departure eligibility and component filters | Medium |
| Inventory read helper | Add a bulk availability function returning `(room_type, stay_date)` results | High |
| Package views | Add inputs to the list page; add truthful departure states and enquiry CTA to detail | Medium |
| Package API | Add additive list parameters and availability fields; correct the contract only with approval | Medium |
| Unified search | Keep WP06.1 grouping; make package results package-first | Low |
| Templates | Extend package list/detail and minimal unified search; no new design system | Low |
| Bengali catalogue | Add new labels and fallbacks | Low |
| Tests | Add discovery, capacity, availability, price, security, query, i18n and regression tests | Medium |
| Browser QA | Add a date/party package journey at five viewports | Low |

### 4.2 Proposed files that would be touched

| File | Proposed change |
|---|---|
| `apps/packages/services.py` | Date/party/component filtering and eligibility helpers |
| `apps/inventory/services.py` | Bulk availability read helper; no change to reservation semantics |
| `apps/packages/views.py` | List inputs, detail state labels and enquiry CTA |
| `apps/packages/api_views.py` | Additive list/availability parameters and states |
| `apps/packages/api_serializers.py` | Additive state fields; no price-body change without approval |
| `apps/core/search.py` | Package-first preview composition; no WP06.1 regression |
| `apps/core/views.py` | Preserve unified route; pass package-first context |
| `templates/packages/list.html` | Date/month, party and component controls |
| `templates/packages/detail.html` | Departure state labels and enquiry CTA |
| `templates/core/search.html` | Package-first ordering only |
| `locale/bn/LC_MESSAGES/django.po` | New Bengali strings |
| `tests/test_package_discovery.py` | New WP06.2a tests |
| `tests/test_query_budgets.py` | Preserve current budgets; add new approved budgets |
| `tests/test_unified_search.py` | Preserve accepted tests; add package-first assertions only if approved |
| `scripts/browser_qa.py` | Add the package date/party journey |

### 4.3 Files that must not be touched

| File or area | Reason |
|---|---|
| `apps/bookings/*` | Booking and payment behaviour is separate approved scope |
| `apps/pricing/*` | Price rules, precedence and FX are preserved |
| `apps/finance/*` | Invoice, credit note and payment records are preserved |
| `apps/quotes/*` | A departure enquiry reference is a separate decision |
| `apps/agencies/*` | B2B credit, ledger and agency behaviour are preserved |
| `apps/reviews/*` | WP06.3/A-06-3 remain pending |
| `apps/packages/models.py` | No model change is authorized |
| Any migration | No schema change is authorized |
| `apps/hotels/views.py` and hotel booking | Standalone hotel workflows are preserved |
| `atlas/settings.py` | No timezone/dependency/throttle change without approval |
| `requirements.txt` | No new dependency |

### 4.4 Proposed sequence after approval

| Step | Work | Exit evidence |
|---|---|---|
| 1 | Record G2 approval and resolved decisions | Approval record |
| 2 | Implement bulk availability helper and prove query count | Query comparison test |
| 3 | Implement date/party/component filtering and eligibility | Service tests |
| 4 | Wire list and detail UI with truthful states | View/template tests |
| 5 | Add additive API parameters and states | Contract test and OpenAPI diff |
| 6 | Add Bengali strings and fallbacks | i18n test |
| 7 | Add regression tests for WP06.1 and standalone hotels | Full-suite result |
| 8 | Add browser QA journey and run five viewports | Screenshots, overflow and console evidence |
| 9 | Produce source and QA archives with SHA256 | Verified archive |

No step may be skipped because a later step is easier. In particular, the
bulk helper must be proven before the list view loops over packages, and the
`ON_REQUEST` claim must be resolved before the enquiry CTA is called compliant.

---

## 5. Go and no-go conditions

### 5.1 Go conditions

Implementation may start only when:

1. The owner has explicitly approved G2 for WP06.2a.
2. P1 through P10 are either decided or explicitly deferred with a narrowed,
   truthful scope.
3. T1 through T8 have produced evidence acceptable to the owner.
4. The API contract discrepancy is corrected or explicitly scoped out.
5. The `ON_REQUEST` claim is limited honestly or its booking fix is approved.
6. The query budgets are approved as numbers.
7. The standalone hotel and WP06.1 regression protections are agreed.

### 5.2 No-go conditions

Implementation must not start if:

- approval is inferred from A-06-8..A-06-15;
- the rooms control would be shipped while its end-to-end behaviour is unknown;
- the `ON_REQUEST` CTA would be called compliant while the instant-booking
  path remains;
- availability would be computed by looping `sellable_rooms`;
- the date reference timezone would be silently taken from `UTC`;
- a model, migration, booking, pricing, finance or quotes change would be
  needed;
- the API contract would be extended while its existing filters are false;
- a map, review, activity marketplace or supplier integration would be needed;
- standalone hotel pages, booking or WP06.1 evidence would be changed.

---

## 6. Decision summary

| Decision | Status | Next action |
|---|---|---|
| WP06.1 accepted and frozen | Preserved | No action |
| A-06-8, A-06-9, A-06-10, A-06-13 | Approved for planning | Use as specification basis |
| WP06.2a implementation | **NOT AUTHORIZED** | Wait for explicit G2 approval |
| WP06.2a readiness | **NOT READY** | Resolve section 3 prerequisites |
| WP06.2b, WP06.3 | **BLOCKED** | A-06-3 and WP06.3 remain unresolved |
| WP06.4, WP06.5, WP06.6, WP06.7, WP06.9 | **BLOCKED** | Separate gate approvals required |
| WP06.8 | **BLOCKED** | A-06-5 remains pending |
| Phase 06 implementation generally | **NOT AUTHORIZED** | Owner gate required |

---

## 7. Non-authorization statement

This assessment does not authorize implementation, a work-package gate, a
schema change, a migration, a booking change, a price change, a dependency, a
deployment or a phase completion claim.


## 8. Remediation reassessment (2026-12-06)

This assessment has been re-examined against the actual source and tests. The
following root causes are code-verified:

| Finding | Verified location | Effect |
|---|---|---|
| `ON_REQUEST` instant booking | `apps/packages/models.py:682-684`, `apps/bookings/services.py:290-295`, `apps/bookings/api_views.py:138-145` | Discovery CTA and instant booking contradict BR-AVL-06 |
| Package allotment omitted | `apps/packages/services.py:129-218`, `apps/inventory/services.py:87-127` | Discovery can understate package capacity |
| Requested rooms not persisted | `apps/bookings/models.py:74-80`, `apps/bookings/services.py:360`, `apps/quotes/models.py:40-47` | Room input does not survive quote or booking |
| Per-night availability | `apps/inventory/services.py:87-167`, `apps/packages/services.py:147-205` | Query count scales with components and nights |
| UTC reference timezone | `atlas/settings.py:232`, `apps/packages/services.py:146,194,245` | Date eligibility depends on UTC |
| Unsupported API filters | `docs/API_CONTRACTS.md:135-137`, `apps/packages/api_views.py:43-56` | Public contract exceeds implementation |
| Missing A-06-11 controls | Package models, services and admin | Eligibility controls are absent |

Remediation documents:

- [WP06_2A_REMEDIATION_PLAN.md](WP06_2A_REMEDIATION_PLAN.md)
- [WP06_2A_DEPENDENCY_AND_SCOPE_MAP.md](WP06_2A_DEPENDENCY_AND_SCOPE_MAP.md)
- [WP06_2A_OWNER_DECISIONS_REQUIRED.md](WP06_2A_OWNER_DECISIONS_REQUIRED.md)

Revised verdict: **NOT READY — remediation required before G2.** The root causes
above are verified, but their repair remains unimplemented and five owner
decisions remain pending. WP06.2a implementation is still not authorized.


## 9. Status addendum — 2026-12-06 (status only; sections 1–8 preserved)

This addendum records current status. It does not alter the historical
assessment above and does not authorize anything.

| Item | Status at `c34df8c` |
|---|---|
| PRE-2A-05 — API contract reconciliation | **COMPLETE** (`c34df8c`). `docs/API_CONTRACTS.md` revision 1.3; T-06 evidence in `docs/API_CONTRACT_RECONCILIATION.md`; 7 contract tests; full suite 542 passed, 3 skipped |
| PRE-2A-04 — reference timezone and date boundaries | **READY — OD-04 and OD-05 APPROVED 2026-12-06; implementation not yet authorized.** Five in-scope call sites, no migration; see `docs/PRE_2A_04_IMPLEMENTATION_READINESS.md` §11. No implementation |
| PRE-2A-01, PRE-2A-02, PRE-2A-03 | Still blocked on OD-01/02/06, OD-07/08 and OD-03 |
| G2 / WP06.2a implementation | Still **NOT AUTHORIZED** |
| Application code changed by planning | **None** |

The §3.3 row "API contract — Documented filters and body do not match implementation"
is resolved for the package and hotel catalogue endpoints (PRE-2A-05); the
`ON_REQUEST` row remains open as PRE-2A-01.

**END OF STATUS ADDENDUM — OD-04 AND OD-05 APPROVED 2026-12-06; WAIT FOR IMPLEMENTATION AUTHORIZATION.**


## 10. Status addendum — 2026-12-06 (at `ec3d346`; sections 1–9 preserved)

Status only. It does not alter the historical assessment above and does not
authorize anything.

| Item | Status at `ec3d346` |
|---|---|
| PRE-2A-04 — reference timezone and date boundaries | **COMPLETE** (`ec3d346`). `apps/core/business_time.py`; five package call sites; 15 focused tests; full suite 557 passed, 3 skipped; no migration. `docs/PRE_2A_04_IMPLEMENTATION_REPORT.md` |
| PRE-2A-01 — `ON_REQUEST` instant-booking gate | **NOT READY — OD-01, OD-02 and OD-06 undecided.** Preparation documents produced: `docs/PRE_2A_01_OWNER_DECISION_BRIEF.md`, `docs/PRE_2A_01_IMPLEMENTATION_READINESS.md` (defect verified across 14 surfaces), `docs/PRE_2A_01_DEPENDENCY_AND_SCOPE.md`. No implementation |
| PRE-2A-02, PRE-2A-03 | Still blocked on OD-07/08 and OD-03 |
| G2 / WP06.2a implementation | Still **NOT AUTHORIZED** |
| Application code changed by this planning round | **None** |

The §3.3 `ON_REQUEST` row remains open and is now scoped as PRE-2A-01: the
booking service, the model property, three entry points, the price API and the
payment path all still permit the instant path until the owner decides.

**END OF STATUS ADDENDUM — PRE-2A-01 AWAITS OD-01, OD-02 AND OD-06.**

## 11. Status addendum — 2026-12-07 (sections 1–10 preserved)

Status only. It does not alter the historical assessment above and does not
authorize anything.

| Item | Status at `3f9dd7d` |
|---|---|
| PRE-2A-01 — `ON_REQUEST` instant-booking gate | **READY FOR SEPARATE IMPLEMENTATION AUTHORIZATION.** OD-01, OD-02, OD-06 and the Q8 scope were **APPROVED 2026-12-07**; no owner decision blocking it remains. Implementation **NOT YET AUTHORIZED**. Approved wording: `docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md` §4/§11, `docs/PHASE_06_OWNER_DECISIONS.md` §6, `docs/PRE_2A_01_OWNER_DECISION_BRIEF.md` §2.6 |
| PRE-2A-04 — reference timezone and date boundaries | **COMPLETE** (`ec3d346`), unchanged |
| PRE-2A-02, PRE-2A-03 | Still blocked on OD-07/08 and OD-03 |
| G2 / WP06.2a implementation | Still **NOT AUTHORIZED** |
| Application code changed by this recording round | **None** |

The §3.3 `ON_REQUEST` row is now decision-complete but still unimplemented: the
booking service, the model property, three entry points, the price API, the
detail-page CTA and the payment path continue to permit the instant path until
PRE-2A-01 is separately authorized and implemented.

**END OF STATUS ADDENDUM — PRE-2A-01 READY FOR SEPARATE IMPLEMENTATION AUTHORIZATION.**

**END OF IMPLEMENTATION READINESS — STOP; WAIT FOR OWNER GATE APPROVAL.**
