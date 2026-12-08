# WP06.2a — Final Dependency and Implementation Sequence (Reconciled)

**Project:** Atlas — International Travel Package Marketplace
**Work package:** WP06.2a — Package Accommodation Discovery
**Document:** WP06.2A-FDS
**Status:** **PLANNING ONLY — NO IMPLEMENTATION AUTHORIZED**
**Date:** 2026-12-06
**Supersedes (for sequence authority):** all earlier WP06.2a planning documents, including `docs/WP06_2A_DEPENDENCY_AND_SCOPE_MAP.md`
**Companion documents:** `docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md`, `docs/WP06_2A_FINAL_RECONCILIATION_REPORT.md`
**Verdict:** **WP06.2a NOT READY — G2 NOT AUTHORIZED**

---

## 1. Purpose

This document is the single authoritative dependency and implementation
sequence for WP06.2a after reconciliation. It supersedes the earlier
dependency map for sequence authority. It classifies every work item, records
its hard dependencies, owner decision, technical evidence requirement and exit
condition, and states the order in which work may proceed once approved.

---

## 2. Classification legend

| Classification | Meaning |
|---|---|
| WP06.2a prerequisite | Must be complete before WP06.2a implementation starts |
| WP06.2a implementation scope | May be implemented inside WP06.2a after prerequisites |
| Separate prerequisite work package | Required for truthful behaviour, but not part of WP06.2a feature delivery |
| Future enhancement | Approved or proposed for later scope; separate gate |
| Pending owner decision | Cannot be classified finally until the owner decides |
| Pending technical investigation | Requires evidence before classification |

---

## 3. Work item register

| ID | Item | Classification | Owner decision required | Technical evidence required | Exit condition |
|---|---|---|---|---|---|
| PRE-2A-01 | `ON_REQUEST` instant-booking rejection | Separate prerequisite work package | Yes (OD-01, OD-02, OD-06) | T-01..T-08 not applicable; booking tests | `create_package_booking`, booking API and price API reject `ON_REQUEST` instant booking; existing bookings preserved; payment guard per OD-06 |
| PRE-2A-02 | Package allotment in capacity | Separate prerequisite work package | Yes (OD-07, OD-08) | T-04 | `package_capacity` and `capacity_for_mix` pass `owner_package_version`; agency allotment excluded from B2C; regression tests pass |
| PRE-2A-03 | Requested-room handling and quote rooms | Separate prerequisite work package | Yes (OD-03) | T-03 | Rooms policy implemented per OD-03; `QuoteRequest.rooms` nullable added if approved; no booking/price/reservation schema change otherwise |
| PRE-2A-04 | Reference timezone and date boundaries | Separate prerequisite work package | Yes (OD-04, OD-05) | T-02 (boundary tests) | Business-timezone helper in place; UTC storage retained; boundaries tested at UTC and business midnight |
| PRE-2A-05 | API contract reconciliation | WP06.2a prerequisite | No (reclassified from OD-10) | T-06 | Documentation corrected; implemented vs documented parameters/body fields listed; contract tests pass |
| WP06.2A-BULK | Bulk availability helper | WP06.2a implementation scope | No | T-01, T-02, T-04 | Bulk helper equals `sellable_rooms` on fixtures; query count constant and within budget |
| WP06.2A-DISC | Package accommodation discovery | WP06.2a implementation scope | No (after prerequisites) | T-01..T-08 | Discovery read model, filters, states, i18n, QA and regression evidence |
| FUTURE-2A-01 | A-06-11 booking controls | Future enhancement | Yes (OD-11, timing/gate) | Separate gate | Separate work package with its own gate; not in WP06.2a |
| FUTURE-2A-02 | Destination time zones | Future enhancement | Yes (A-06-12 scope) | Separate gate | Not in WP06.2a |
| FUTURE-2A-03 | Package variants for arbitrary rooms | Future enhancement | Yes (OD-14) | Separate gate | Not in WP06.2a |

---

## 4. Dependency matrix (reconciled)

| Item | Hard dependencies | Can run in parallel with | Blocks | Owner decisions | Technical evidence |
|---|---|---|---|---|---|
| PRE-2A-05 | None | PRE-2A-04 | WP06.2A-DISC | None (reclassified OD-10) | T-06 |
| PRE-2A-04 | OD-04, OD-05 | PRE-2A-05 | WP06.2A-DISC | OD-04, OD-05 | Boundary tests |
| PRE-2A-01 | OD-01, OD-02, OD-06 | PRE-2A-02, PRE-2A-03 | WP06.2A-DISC if `ON_REQUEST` included | OD-01, OD-02, OD-06 | Booking tests |
| PRE-2A-02 | OD-07, OD-08 | PRE-2A-01, PRE-2A-03 | WP06.2A-BULK | OD-07, OD-08 | T-04 |
| PRE-2A-03 | OD-03 | PRE-2A-01, PRE-2A-02 | WP06.2A-DISC if rooms included | OD-03 | T-03 |
| WP06.2A-BULK | PRE-2A-02 | PRE-2A-01, PRE-2A-03 (after capacity semantics) | WP06.2A-DISC | None | T-01, T-02, T-04 |
| WP06.2A-DISC | PRE-2A-01, PRE-2A-02, PRE-2A-03, PRE-2A-04, PRE-2A-05, WP06.2A-BULK | None | WP06.2b and later WPs indirectly | None (after prerequisites) | T-01..T-08 |
| FUTURE-2A-01 | Separate gate (A-06-11 approved) | All current work | None for WP06.2a | OD-11 | Separate gate |
| FUTURE-2A-02 | Separate gate | All current work | None for WP06.2a | A-06-12 scope | Separate gate |
| FUTURE-2A-03 | Separate gate | All current work | None for WP06.2a | OD-14 | Separate gate |

Changes from the earlier dependency map:

- PRE-2A-04 now explicitly depends on OD-04 **and** OD-05 (date-boundary rule
  connected to PRE-2A-04).
- PRE-2A-01 now depends on OD-01, OD-02 and OD-06 (payment restrictions and
  existing-booking handling added).
- PRE-2A-03 now depends on consolidated OD-03 only. The earlier "OD-03 and
  OD-04" wording is corrected: requested-room handling and quote rooms do not
  depend on the timezone prerequisite; OD-09, OD-12 and OD-13 are merged into
  OD-03.
- PRE-2A-05 owner decision changed from "Yes (OD-10)" to "No" (reclassified).
- PRE-2A-03 owner decision changed from "OD-03 and OD-04" to "OD-03".

---

## 5. Revised implementation order

1. PRE-2A-05 — API contract documentation (no owner decision; documentation correction).
2. PRE-2A-04 — timezone decision and helper (OD-04, OD-05).
3. PRE-2A-01 — `ON_REQUEST` gate (OD-01, OD-02, OD-06).
4. PRE-2A-02 — package allotment (OD-07, OD-08).
5. PRE-2A-03 — requested-room handling and quote rooms (OD-03).
6. WP06.2A-BULK — bulk availability (depends on PRE-2A-02).
7. WP06.2A-DISC — discovery implementation (depends on steps 1–6).
8. Separate gate — FUTURE-2A-01, FUTURE-2A-02, FUTURE-2A-03.

Steps 1 and 2 can start in parallel. Steps 3, 4 and 5 can run in parallel
after their decisions. Step 6 depends on step 4 because capacity semantics
must be settled first. Step 7 depends on steps 1–6.

---

## 6. What WP06.2a may contain if approved

- Package accommodation discovery read model.
- Bulk availability helper.
- Package-first search and filtering within approved inputs.
- Status and availability display.
- Empty, unavailable and `ON_REQUEST` states.
- English and Bengali labels.
- Responsive browser QA.
- Regression protection for standalone hotel workflows.

## 7. What WP06.2a must not contain

- No booking-state changes.
- No `ON_REQUEST` booking-state transition implementation.
- No A-06-11 controls.
- No package variants or arbitrary room overrides.
- No global timezone change.
- No standalone hotel workflow changes.
- No live inventory integration.
- No WP06.2b, WP06.3 or later work.

---

## 8. Gate criteria for G2

1. All owner decisions in `docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md`
   are recorded (OD-01, OD-02, OD-03, OD-04, OD-05, OD-06, OD-07, OD-08,
   OD-11, OD-14, OD-15, OD-16, OD-17 resolved or explicitly deferred in
   writing).
2. PRE-2A-01, PRE-2A-02 and PRE-2A-03 are either implemented or explicitly
   excluded from WP06.2a scope by owner decision.
3. PRE-2A-04 and PRE-2A-05 are complete.
4. Bulk availability query budget is defined and tested (T-01, T-02, T-04).
5. Existing WP06.1 tests remain green.
6. No application code has been changed by planning work.
7. Technical evidence T-01..T-08 produced and accepted.
8. OD-15, OD-16, OD-17 (formerly Q-2A-05, Q-2A-08, Q-2A-10) and Q-2A-07
   resolved or explicitly deferred.

---

## 8a. G2 blocker resolution authority

Every G2 blocker below has one clear resolution authority and one evidence
requirement. Query budget approval (OD-17) is tracked separately from
query-performance evidence (T-01).

| # | Blocker | Resolution authority | Evidence required |
|---|---|---|---|
| 1 | Owner decisions recorded | Owner | Completed register (`docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md`) |
| 2 | PRE-2A-01/02/03 implemented or excluded | Owner / implementation | Tests and scope decision record |
| 3 | PRE-2A-04/05 complete | Engineering | T-06 and boundary tests |
| 4 | Bulk availability query budget defined and tested | Engineering + Owner (OD-17) | T-01 measured query count; OD-17 approved number |
| 5 | WP06.1 tests remain green | QA | Test run evidence |
| 6 | No application code changed by planning | Repository audit | `git status` / `git diff --stat` |
| 7 | Technical evidence T-01..T-08 produced and accepted | Engineering | Evidence reports T-01..T-08 |
| 8 | OD-15, OD-16, OD-17 and Q-2A-07 resolved or deferred | Owner | Decision record |

## 9. Readiness verdict

WP06.2a remains **NOT READY**. The prerequisite set must be completed before
implementation. No implementation is authorized by this document.

**END OF FINAL DEPENDENCY SEQUENCE — STOP; WAIT FOR OWNER GATE APPROVAL.**