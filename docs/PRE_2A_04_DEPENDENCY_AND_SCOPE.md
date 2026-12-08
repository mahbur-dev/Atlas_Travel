# PRE-2A-04 — Dependency and Scope

**Project:** Atlas — International Travel Package Marketplace
**Work item:** PRE-2A-04 — reference timezone and date boundaries
**Document:** PRE-2A-04-DS
**Status:** **SCOPE DEFINITION — OD-04 AND OD-05 APPROVED 2026-12-06; IMPLEMENTATION NOT AUTHORIZED**
**Date:** 2026-12-06
**Baseline commit:** `c34df8c51785dc3cdd70f47f4284a8c2a19af3f8`
**Authority:** `docs/WP06_2A_FINAL_DEPENDENCY_SEQUENCE.md` (sequence), `docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md` (decisions), `docs/WP06_2A_DEPENDENCY_AND_SCOPE_MAP.md` (superseded for sequence)

---

## 1. What PRE-2A-04 owns

PRE-2A-04 exists to make one thing true: **"today" and eligibility dates are
computed in an explicitly approved reference timezone, while all storage stays
UTC.**

| Owned | Detail |
|---|---|
| One business-timezone helper | A single module/function pair that resolves the business date; no second implementation anywhere |
| Reference of in-scope date computations | Package discovery and departure-date eligibility, including the capacity/price date fallbacks — five call sites, listed in `docs/PRE_2A_04_IMPLEMENTATION_READINESS.md` §11.1. Booking-cutoff calculations adopt the same helper when that feature is implemented (A-06-11 / FUTURE-2A-01). Booking-lifecycle date checks and cancellation day counts are **outside** the approved scope and require separate authorization |
| Boundary tests | UTC midnight and business midnight, month boundary, stale-departure regression, stored-UTC unchanged |
| Documentation of the reference date | Architecture/business-rule statements that describe "today" |
| Audit evidence | A search proving no in-scope `timezone.localdate()` site was missed |

## 2. What PRE-2A-04 must not change

| Forbidden | Reason |
|---|---|
| `settings.TIME_ZONE` / `USE_TZ` | OD-04 boundary: "No global `TIME_ZONE` change" |
| Stored `DateTimeField` values or a data conversion | UTC storage is retained; converting would touch every historical row |
| Any model field or migration | No schema change is needed or authorized |
| Destination or per-city timezones, and date **display** | OD-04 boundary: "no destination time zones"; display is FUTURE-2A-02 |
| Booking cutoff, sales window, minimum notice, maximum party, stop-new-booking | A-06-11 is approved future scope with its own gate (FUTURE-2A-01); PRE-2A-04 only supplies the date reference |
| `ON_REQUEST` instant-booking gate | PRE-2A-01 |
| Package allotment in capacity | PRE-2A-02 |
| Requested-room policy, `QuoteRequest.rooms` | PRE-2A-03 |
| Discovery UI, filters, API parameters, query budgets | WP06.2A-DISC |
| Hotel booking/stay semantics | Standalone hotel workflows must remain intact |
| Pricing, finance, agency ledger semantics | Separate approved scope; only the date **reference** may change (and only if the owner answers Q4 that way) |
| Any dependency | No new package; tests use the standard library |

## 3. Dependencies

| Dependency | Type | Status | Effect |
|---|---|---|---|
| **OD-04 — reference timezone** | Owner decision | **APPROVED 2026-12-06** | Unblocked; `Asia/Dhaka`, fixed in configuration, UTC storage retained |
| **OD-05 — date-boundary rule** | Owner decision | **APPROVED 2026-12-06** | Unblocked; business date for "today", exact start-date and calendar-month matching |
| A1–A3, B4–B5 sub-ambiguities | Owner clarifications | **RESOLVED 2026-12-06** | Scope fixed: 5 in-scope call sites, no Admin setting, eligibility only, business midnight for future cutoff, no rewrite |
| **PRE-2A-04 implementation** | Authorization | **NOT AUTHORIZED** | Policy is approved; code changes need separate written authorization |
| PRE-2A-05 — API contract reconciliation | Prerequisite sibling | **COMPLETE** (`c34df8c`) | Named as PRE-2A-04's only listed dependency; satisfied |
| PRE-2A-01 — `ON_REQUEST` gate | Sibling | Blocked (OD-01/02/06) | Independent; PRE-2A-04 must not touch booking eligibility status |
| PRE-2A-02 — allotment in capacity | Sibling | Blocked (OD-07/08) | Independent; shares `apps/packages/services.py`, so changes must be sequenced, not merged |
| PRE-2A-03 — rooms and quote rooms | Sibling | Blocked (OD-03) | Independent; shares package services and quote models |
| WP06.2A-BULK | Dependent work | Blocked by PRE-2A-02 | PRE-2A-04 does not build the bulk helper |
| WP06.2A-DISC | Dependent work | Blocked; G2 not authorized | Needs PRE-2A-04 complete |
| FUTURE-2A-01 (A-06-11 controls) | Downstream | Separate gate | Consumes the cutoff date reference that PRE-2A-04 defines |
| FUTURE-2A-02 (destination timezones) | Downstream | Separate gate | Would extend or replace the display rule; PRE-2A-04 deliberately stops short |

The dependency sequence states PRE-2A-04 may run in parallel with PRE-2A-05 and
blocks WP06.2A-DISC. PRE-2A-05 is now complete, so PRE-2A-04 is the only item
that can next become unblocked by an owner decision.

## 4. Boundaries with the other prerequisites and WP06.2a

| Work item | What PRE-2A-04 leaves to it |
|---|---|
| **PRE-2A-01** (`ON_REQUEST`) | All booking-status eligibility: rejecting `ON_REQUEST` instant booking in service, API, price endpoint and payment guard; preservation of existing `ON_REQUEST` bookings. PRE-2A-04 only changes which **date** "today" is |
| **PRE-2A-02** (allotment) | Passing `owner_package_version` into capacity so a package's own allotment is counted; agency-allotment exclusion from B2C. PRE-2A-04 does not alter capacity arithmetic |
| **PRE-2A-03** (rooms) | The requested-room eligibility policy, exclusion of unmatched parties, `QuoteRequest.rooms` if approved. PRE-2A-04 does not touch rooms |
| **WP06.2A-BULK** | The bulk availability helper and its query count |
| **WP06.2a discovery** | Date/month/party inputs on pages and APIs, truthful departure states, enquiry CTA, i18n, browser QA, query budgets. PRE-2A-04 supplies the date reference those features will use — nothing more |
| Later work packages | Booking cutoff and A-06-11 controls; destination-timezone display; analytics time grouping |

## 5. File ownership map

| Area | PRE-2A-04 may touch | Notes |
|---|---|---|
| `apps/core/business_time.py` | Create | The only new file |
| `apps/packages/services.py`, `apps/packages/views.py` | Date computations only | Shared with PRE-2A-02/03 and WP06.2A-DISC; sequence commits |
| `apps/bookings/transitions.py`, `apps/bookings/services.py` | **No** | Booking-lifecycle date checks and cancellation day counts are outside OD-04 item 6; adopting the helper there needs separate authorization |
| `apps/inventory/services.py` | Release-cutoff date only, if Q4 includes it | No reservation semantics change |
| `apps/quotes/*`, `apps/pricing/*` | Only if Q4 says the rule applies there | Otherwise untouched |
| `atlas/settings.py` | **No** | No timezone or throttle change |
| `apps/packages/models.py`, `apps/bookings/models.py`, `apps/quotes/models.py` | **No** | No schema change |
| Any migration | **No** | None required |
| `tests/test_business_time.py` | Create | Boundary tests |
| Existing tests | Only where a fixture would otherwise be non-deterministic | Assertions must not be weakened |
| `templates/*` | **No** | No UI change in this prerequisite |

## 6. Sequencing rules

1. **Decisions before code.** No helper is written until OD-04 and OD-05 are
   answered in writing, including A1–A3 and B4–B5 or an explicit deferral.
2. **One helper, one audit.** Introduce the helper, replace the agreed call
   sites, then run a search proving no in-scope `timezone.localdate()` remains.
3. **No drive-by scope.** Cutoff, `ON_REQUEST`, allotment, rooms and discovery
   UI stay with their own work items even when the same file is open.
4. **Shared files are sequenced, not merged.** `apps/packages/services.py` is
   also touched by PRE-2A-02/03; later prerequisites rebase onto PRE-2A-04
   rather than co-editing.
5. **Evidence is a fresh run.** The completion evidence is the boundary tests
   plus a full-suite result on MySQL, not an earlier run.

## 7. Completion definition

PRE-2A-04 is complete only when all of the following hold:

| # | Condition |
|---|---|
| 1 | OD-04 and OD-05 are answered; the answers are recorded in the decision register — **SATISFIED 2026-12-06** |
| 2 | One business-timezone helper exists and is the only source of the business date |
| 3 | Every in-scope date computation uses it; the audit search returns no in-scope remainder |
| 4 | `settings.TIME_ZONE` remains `"UTC"` and `USE_TZ` remains `True`; no stored datetime is converted |
| 5 | Boundary tests pass at UTC midnight, business midnight and the month boundary |
| 6 | The stale-departure regression is covered (a departure dated business-yesterday is not eligible) |
| 7 | The full suite passes on MySQL; the recorded skip count is unchanged |
| 8 | No model, migration, API, template, setting or dependency change is included |
| 9 | Documentation states the reference date, and `BR-I18N-07` display is not silently rewritten |

## 8. Non-authorization statement

This document defines scope only. It does not approve OD-04, OD-05 or PRE-2A-04,
does not authorize implementation, a schema change, a migration, a booking
change, a price change, a dependency or a deployment, and does not authorize
WP06.2a.

**END OF PRE-2A-04 DEPENDENCY AND SCOPE — WAIT FOR OWNER DECISIONS.**
