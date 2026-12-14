# WP06.2a — Final Owner Decision Register (Reconciled)

**Project:** Atlas — International Travel Package Marketplace
**Work package:** WP06.2a — Package Accommodation Discovery
**Document:** WP06.2A-FODR
**Status:** **DECISION REGISTER (RECONCILED) — NO IMPLEMENTATION AUTHORIZED**
**Date:** 2026-12-06 (OD-01/OD-02/OD-06 approvals recorded 2026-12-07)
**Supersedes (for decision authority):** all earlier WP06.2a planning documents, including `docs/WP06_2A_OWNER_DECISIONS_REQUIRED.md`
**Companion documents:** `docs/WP06_2A_FINAL_DEPENDENCY_SEQUENCE.md`, `docs/WP06_2A_FINAL_RECONCILIATION_REPORT.md`
**Verdict:** **WP06.2a NOT READY — G2 NOT AUTHORIZED**; **PRE-2A-01 READY FOR SEPARATE IMPLEMENTATION AUTHORIZATION (OD-01, OD-02 and OD-06 approved 2026-12-07)**

---

## 1. Purpose and authority

This register is the single authoritative source for WP06.2a owner decisions
after reconciliation with the already-approved Phase 06 business decisions.
It does not authorize implementation, a work-package gate, a schema change, a
migration, a booking change, a price change, a dependency, a deployment or a
phase completion claim.

Rules applied:

1. Previously approved business decisions (A-06-*) are **not reopened**. Their
   approved substance is preserved verbatim in §3 and is treated as binding
   input, not as a question.
2. New owner decisions (OD-*) that genuinely remain open are recorded once,
   with one authoritative ID, one status, a recommendation, dependencies and
   an implementation boundary.
3. Technical investigations (Q-2A-*) and technical-evidence prerequisites
   (T-*) are tracked separately and are not owner decisions.
4. A prerequisite that needs no owner decision (PRE-2A-05) is not recorded
   here as a pending owner decision.
5. Retired or merged OD IDs are listed in §6 and §10 so every historical
   reference can be resolved.

---

## 2. Status vocabulary

| Status | Meaning |
|---|---|
| APPROVED | Approved by the owner; binding; not reopened by this register |
| PENDING | Genuinely open owner decision; blocks the named prerequisite/work |
| RECLASSIFIED | Removed from the pending-owner-decision set; recorded as a prerequisite or as approved scope |
| MERGED | Subsumed into another OD ID; the named ID is no longer authoritative |
| RETIRED | Withdrawn; retained only as a historical alias |
| PENDING (timing/gate) | Only implementation timing or a separate work-package gate remains open |

---

## 3. Previously approved business decisions (A-06-*) — preserved, not reopened

These decisions were approved on 2026-12-05 and are recorded verbatim in
`docs/PHASE_06_OWNER_DECISIONS.md` (DEC-06-001) and summarized in
`docs/PHASE_06_OWNER_APPROVAL_BOUNDARY.md` (BOUND-06-001). They are **not**
reopened by this register. No OD-* entry below may contradict them.

| ID | Approved substance (verbatim) | Effect on WP06.2a |
|---|---|---|
| A-06-1 | Approve Phase 06 scope, sequence and acceptance criteria | All implementation gated |
| A-06-6 | Confirm Phase 05 closure before Phase 06 start (SATISFIED at `4cb8c5f`) | All implementation gated |
| A-06-7 | WP05.7 view-level caching disposition — Option A (cache helpers accepted; view-level wiring future) | No caching workaround |
| A-06-8 | Standalone hotel results become package accommodation discovery; existing standalone hotel pages and booking workflows preserved | Package-first discovery |
| A-06-9 | Package discovery inputs: destination + date + adults/children/rooms | Input contract |
| A-06-10 | Instant Booking + Request a Quote; `ON_REQUEST` requires enquiry and Admin confirmation | `ON_REQUEST` is never instant |
| A-06-11 | Admin sales window, booking cutoff, minimum notice, maximum party and stop-new-booking controls | Future scope, separate WP |
| A-06-12 | Admin-published availability is authoritative; supplier confirmation is internal | Availability authority |
| A-06-13 | WP06.2a/2b re-scope to package accommodation and component reviews | WP boundary |
| A-06-14 | Supplier records are internal vendor/cost records; no supplier inventory authority | Supplier boundary |
| A-06-15 | Package-first My Trips; activities are package inclusions/add-ons | My Trips boundary |

Pending out-of-scope decisions (not WP06.2a blockers unless scope expands):

| ID | Status | Blocks |
|---|---|---|
| A-06-2 | PENDING | Map provider (WP06.2a map view, if retained) |
| A-06-3 | PENDING (re-evaluated under package-led model) | WP06.3, WP06.2b |
| A-06-4 | PENDING | WP06.7 (CMS/FAQ) |
| A-06-5 | PENDING | WP06.8 (loyalty/referral) |

---

## 4. WP06.2a owner decisions (OD-*) — reconciled

Each entry has one authoritative ID, one status, a recommendation, dependencies
and an implementation boundary.

| ID | Decision | Status | Recommendation | Dependencies | Implementation boundary |
|---|---|---|---|---|---|
| OD-01 | `ON_REQUEST` implementation boundary | **APPROVED 2026-12-07** | Separate prerequisite PRE-2A-01 with one central service-level guard; `409` plus a stable code and quote/enquiry URL; `is_bookable` = instantly bookable — approved as recommended, **plus** correction of the incorrect "Book now" CTA inside PRE-2A-01 | A-06-10 (APPROVED); PRE-2A-01; OD-02; OD-06 | No new booking state, field or migration; no instant booking for `ON_REQUEST`; the full enquiry-only presentation remains WP06.2a's obligation |
| OD-02 | Existing pending `ON_REQUEST` bookings | **APPROVED 2026-12-07** | Preserve all existing pending records for customer **and** agency bookings and review manually; no auto-cancel, no auto-confirm, no reprice, no quote conversion — approved as recommended | OD-01; PRE-2A-01 | Read-only preservation and staff review; no mutation of existing rows; any record change needs a separate explicit owner decision |
| OD-03 | Requested-room handling policy (consolidated) | **APPROVED 2026-12-14** (Option 2) | Rooms as a discovery eligibility constraint; unmatched party excluded with quote CTA; `QuoteRequest.rooms` nullable; rooms input retained; no free-form override | A-06-9 (APPROVED); PRE-2A-03; OD-14 | No booking/price/reservation schema change in WP06.2a; no arbitrary room override. Approved wording recorded in `docs/PHASE_2_OWNER_DECISION_APPROVAL_RECORD.md` §2 |
| OD-04 | Reference timezone | **APPROVED 2026-12-06** | `Asia/Dhaka` business helper with UTC storage — approved as recommended; fixed in project configuration with no Admin-editable setting | PRE-2A-04 | No global `TIME_ZONE` change; no destination time zones |
| OD-05 | Date-boundary rule | **APPROVED 2026-12-06** | Business date for "today"; calendar dates for departures — approved as recommended | OD-04; PRE-2A-04 | Exact date = departure starts on that date; month = calendar month; no flexible window |
| OD-06 | Payment guard for `ON_REQUEST` | **APPROVED 2026-12-07** | Block `start_payment` for pending `ON_REQUEST` bookings at the payment-start boundary — approved as recommended | OD-01; OD-02; PRE-2A-01 | Status guard in `start_payment` only; no payment-flow redesign, no automatic refund, confirmation or cancellation |
| OD-07 | Package-owned allotment in discovery capacity | **APPROVED 2026-12-14** (Option 1) | Include the owning package version's remaining allotment | PRE-2A-02; OD-08 | Only the owning version; agency allotment not included in B2C. Approved wording recorded in `docs/PHASE_2_OWNER_DECISION_APPROVAL_RECORD.md` §3 |
| OD-08 | Agency-owned allotment in B2C discovery | **APPROVED 2026-12-14** (Option 2) | No | OD-07 (APPROVED 2026-12-14); PRE-2A-02 | B2C never sees agency allotment. Approved wording recorded in `docs/PHASE_2_OWNER_DECISION_APPROVAL_RECORD.md` §4 |
| OD-11 | A-06-11 implementation timing and gate | PENDING (timing/gate) | Do not re-approve A-06-11 (already approved). Implement as separate future work package FUTURE-2A-01 with its own gate, not before WP06.2a | A-06-11 (APPROVED); separate gate | No A-06-11 model/admin/schema change in WP06.2a |
| OD-14 | Package variants for arbitrary room counts | PENDING | No for WP06.2a; separate approved work package if ever needed | OD-03; separate gate | No variant/override product in WP06.2a |
| OD-15 | Component-less package display in accommodation discovery (Q-2A-05) | PENDING | Exclude component-less packages by default; seat-only or "accommodation to be confirmed" labelling only if the owner explicitly approves | Q-2A-05; WP06.2A-DISC | No misrepresented accommodation state; no silent inclusion |
| OD-16 | Candidate-set semantics for availability filtering (Q-2A-08) | PENDING | Exact count when availability filtering is in scope; bounded/first-page only if the owner explicitly approves it as a degradation | Q-2A-08; T-01; T-02 | No unapproved approximation presented as exact |
| OD-17 | Query budget approval above the 12 baseline (Q-2A-10) | PENDING | No increase above the approved baseline of 12 without an explicitly owner-approved number; query budget approval is distinct from query-performance evidence (T-01) | Q-2A-10; T-01 | Approved number recorded before any budget change |

### OD-01 detail — `ON_REQUEST` implementation boundary

The A-06-10 business rule is already approved and is **not** reopened here.
What remains open is purely implementation and sequencing:

- Whether the instant-booking defect is fixed inside WP06.2a or in a separate
  booking-eligibility prerequisite (PRE-2A-01). Recommendation: separate
  prerequisite.
- Whether `start_payment` is guarded (OD-06).
- Whether existing pending `ON_REQUEST` bookings are preserved (OD-02).

WP06.2a itself may only present `ON_REQUEST` departures with an enquiry CTA
and must not offer instant booking, must not show `Book now`, `Instant` or
`Confirmed`, and must not describe the booking path as fixed.

**Update 2026-12-07:** all three open points above were answered by the owner.
The approved wording is recorded in "OD-01 detail — approved decision
(2026-12-07)" below. The text above is preserved as the pre-approval record and
is not a current status.

### OD-03 detail — consolidated requested-room policy

Consolidates the former OD-03, OD-09, OD-12 and OD-13. The single policy:

1. **Input (A-06-9, already approved):** `rooms` is a discovery input.
2. **Eligibility:** rooms is a discovery eligibility constraint. A package is
   discoverable for a request only when the requested party (including rooms)
   can be represented by whole package parties.
3. **Unmatched party:** the package is excluded from that request and an
   enquiry CTA is offered (quote route).
4. **Persistence of the request:** `QuoteRequest.rooms` is added as a nullable
   field so the request is not lost (separate prerequisite PRE-2A-03).
5. **No override:** WP06.2a does not persist requested rooms on `Booking`,
   does not price arbitrary room counts, and does not change reservation
   semantics. That remains a separate, separately approved work package
   (OD-14 / FUTURE-2A-03).
6. **Honesty:** the rooms control is never accepted and silently ignored. If
   the policy is not approved, the control is absent or explicitly disabled.

Genuinely independent sub-decisions preserved: OD-07 (allotment), OD-08
(agency allotment), OD-14 (variants), OD-06 (payment guard).

### OD-11 detail — A-06-11 timing and gate

A-06-11 is already approved for future scope and is **not** reopened. What
remains open is:

- Implementation timing: before WP06.2a (not recommended) or as a separate
  future work package with its own gate (recommended).
- The separate work-package gate itself (FUTURE-2A-01).

WP06.2a does not implement, simulate or assume any A-06-11 control (sales
window, booking cutoff, minimum notice, maximum party, stop-new-booking).

---

### OD-04 detail — approved decision (2026-12-06)

**Approval authority:** project owner (owner authorization message, 2026-12-06).
**Status:** APPROVED. Approved wording, verbatim:

1. Use a single business timezone: `Asia/Dhaka`.
2. Keep Django global `TIME_ZONE="UTC"` unchanged.
3. Keep UTC database storage and `USE_TZ=True`.
4. Implement a dedicated business-date/time helper.
5. Keep the timezone fixed in project configuration for now; do not introduce an
   Admin-editable site setting.
6. Apply the business timezone to package discovery, departure-date eligibility
   and booking-cutoff calculations.
7. Do not change unrelated date computations unless separately authorized.
8. Do not implement destination-specific timezone calculations as part of this
   decision.

**Boundary.** A helper plus the in-scope date rules only. No global `TIME_ZONE`
change, no stored-timestamp conversion, no Admin-editable timezone setting, no
destination timezones, and no change to unrelated quote, finance,
payment-reference, FX or inventory date computations.

**Sub-ambiguities resolved.** A1 (fixed in configuration, items 2 and 5), A2
(scope limited to discovery, departure eligibility and booking cutoff, items 6
and 7), A3 (display remains separate, item 8 and OD-05 item 7), A4 (`Asia/Dhaka`
has no daylight saving). The questions are listed in
`docs/PRE_2A_04_OWNER_DECISION_BRIEF.md`.

### OD-05 detail — approved decision (2026-12-06)

**Approval authority:** project owner (owner authorization message, 2026-12-06).
**Status:** APPROVED. Approved wording, verbatim:

1. Interpret "today" using the `Asia/Dhaka` business date.
2. Exact departure-date search means the departure starts on that exact calendar
   date.
3. Month filtering means departures starting within that calendar month.
4. Do not introduce flexible date windows or implicit ±N-day matching.
5. Booking-cutoff boundaries must use business midnight when the cutoff feature
   is implemented.
6. Existing bookings, quotes and departures must not be rewritten or
   retrospectively re-evaluated by this timezone decision.
7. Destination-timezone display remains a separate concern under the existing
   internationalization requirements.

**Boundary.** Business midnight governs cutoff boundaries when the cutoff feature
is implemented (A-06-11 / FUTURE-2A-01); this decision does not implement cutoff.
Existing rows are neither rewritten nor retrospectively re-evaluated.
Destination-timezone display stays with `BR-I18N-07` and the separate
internationalization scope.

### OD-01 detail — approved decision (2026-12-07)

**Approval authority:** project owner (owner authorization message, 2026-12-07).
**Status:** APPROVED. Approved wording, verbatim:

1. PRE-2A-01 is a separate prerequisite work package.
2. Fix the existing instant-booking defect through a central service-level guard.
3. `ON_REQUEST` must not be instant-bookable.
4. `is_bookable` means **instantly bookable**, not merely having remaining capacity.
5. Rejected instant-booking attempts must return HTTP `409 Conflict`.
6. Rejections must contain a stable machine-readable error code and an appropriate quote/enquiry URL.
7. No new `PENDING_CONFIRMATION` booking state.
8. The existing business rule approved under A-06-10 is not reopened.
9. The current incorrect "Book now" CTA must also be corrected within PRE-2A-01. Do not leave a customer-facing instant-booking CTA for an `ON_REQUEST` departure.
10. WP06.2a may subsequently implement the complete enquiry-only presentation, but it must not be treated as the prerequisite for fixing the existing booking defect.

**Boundary.** One central service-level guard plus the entry points that expose
it, the narrowed `is_bookable` property, the corrected detail-page CTA, and the
payment-start guard under OD-06. **No** new booking state, database field or
migration; OD-01 option B (`PENDING_CONFIRMATION` plus an admin enquiry queue) is
rejected by item 7 and would need its own approval.

**Questions resolved.** Q1 → items 1–2 (separate prerequisite, central guard; not
option B, C or D). Q2 → items 5–6 (`409` with a stable code and the quote URL,
not a `404`). Q3 → item 4 (`is_bookable` narrows to instantly bookable). Item 9
resolves the CTA scope question left open in
`docs/PRE_2A_01_IMPLEMENTATION_READINESS.md` §10: the "Book now" button is
corrected inside PRE-2A-01, while the complete enquiry-only presentation stays
with WP06.2a (item 10).

### OD-02 detail — approved decision (2026-12-07)

**Approval authority:** project owner (owner authorization message, 2026-12-07).
**Status:** APPROVED. Approved wording, verbatim:

1. Preserve all existing pending `ON_REQUEST` booking records.
2. No automatic cancellation.
3. No automatic confirmation.
4. No automatic repricing.
5. No automatic conversion into quotes.
6. Both customer and agency bookings are included in the manual review scope.
7. Existing records must not be mutated as part of PRE-2A-01.
8. Production data audit and staff review may identify affected records, but any remediation requiring record changes needs a separate explicit owner decision.

**Boundary.** Read-only. A staff list/filter or a documented query is permitted;
no write path, no mutating management command, no migration, no reprice and no
refund. Items 2–5 reject OD-02 options B, C and D from
`docs/PRE_2A_01_OWNER_DECISION_BRIEF.md` §5.

**Questions resolved.** Q4 → items 1–5 and 7 (preserve read-only). Q5 → item 6
(agency/B2B included) plus item 8 (production data audit and staff review may
identify records; a one-off export was not requested as a deliverable).

### OD-06 detail — approved decision (2026-12-07)

**Approval authority:** project owner (owner authorization message, 2026-12-07).
**Status:** APPROVED. Approved wording, verbatim:

1. Block `start_payment` for pending `ON_REQUEST` bookings.
2. Implement the guard at the payment-start boundary.
3. Do not redesign the payment flow.
4. Existing paid or partially processed `ON_REQUEST` bookings must be preserved for manual review.
5. No automatic refund.
6. No automatic confirmation.
7. No automatic cancellation.
8. Do not change payment behavior for unrelated booking types.

**Boundary.** One status guard inside `start_payment`, surfaced through its
existing `ValueError`-style callers. No gateway state, invoice, reporting or
refund-path change; items 4–8 reject OD-06 options B and C from
`docs/PRE_2A_01_OWNER_DECISION_BRIEF.md` §6.

**Questions resolved.** Q6 → items 1–3 (refuse payment; not "allow payment,
block confirmation"). Q7 → items 4–5 (already-paid or partially processed
bookings fall under the preservation review; no automatic refund, and any refund
requires a separate explicit owner decision).

### Q8 — approved scope confirmation (2026-12-07)

**Approval authority:** project owner (owner authorization message, 2026-12-07).
**Status:** APPROVED. Owner scope authorization, verbatim:

- No new booking state.
- No database schema changes.
- No migration.
- No payment architecture redesign.
- No automatic mutation of existing booking records.
- No unrelated booking lifecycle changes.
- No expansion into PRE-2A-02 or PRE-2A-03.
- No WP06.2a implementation.
- PRE-2A-01 implementation requires a separate subsequent authorization.

**CTA exception, explicit.** The approved correction of the existing incorrect
"Book now" CTA is part of PRE-2A-01, as explicitly selected by the owner.

### OD-15 detail — component-less package display (Q-2A-05)

Q-2A-05 is not left as an ambiguous PENDING OWNER DECISION. It is assigned
authoritative OD-15 with clear scope: whether a published package with no
hotel components is excluded, labelled seat-only, or included with
"accommodation to be confirmed" in accommodation discovery. The owner's
resolution is required before G2; the default in the recommendation is
exclusion unless an explicit label is approved.

### OD-16 detail — candidate-set semantics (Q-2A-08)

Q-2A-08 is assigned authoritative OD-16: whether availability filtering
requires an exact count or may use a bounded candidate set. The
recommendation requires exact counts whenever availability filtering is in
scope; a bounded/first-page result is acceptable only if the owner
explicitly approves it as a degradation. No unapproved approximation may be
presented as an exact count.

### OD-17 detail — query budget approval (Q-2A-10)

Q-2A-10 is assigned authoritative OD-17: the approved query budget above the
baseline of 12. Query budget approval is distinct from query-performance
evidence: OD-17 records the approved number; T-01 records the measured query
count and correctness. No budget increase may be assumed from performance
evidence alone.

## 5. Reclassified decision: OD-10 (API contract reconciliation)

OD-10 is **not** a pending owner decision. It is reclassified as a
prerequisite:

| Item | Value |
|---|---|
| Former ID | OD-10 |
| New classification | Prerequisite (PRE-2A-05) |
| Owner decision required | No |
| Recommendation | Correct documentation now; add filters only with implementation and tests (additive, under a separate gate) |
| Dependencies | None |
| Blocks | WP06.2A-DISC |
| Evidence required | T-06 (precise list of implemented vs documented parameters and body fields) |

The owner's stance is recorded as the recommendation above; no separate
business approval is required because the action is a documentation
correction plus additive, versioned implementation. The dependency map and
this register now agree: PRE-2A-05 is a prerequisite with no owner decision.

---

## 6. Retired / merged decision IDs

| Former ID | Disposition | Authoritative replacement |
|---|---|---|
| OD-09 | MERGED into OD-03 (QuoteRequest.rooms is a sub-clause of the requested-room policy) | OD-03 |
| OD-12 | MERGED into OD-03 (rooms as a discovery input is a sub-clause) | OD-03 |
| OD-13 | MERGED into OD-03 (exclusion of unmatched parties is a sub-clause) | OD-03 |
| OD-10 | RECLASSIFIED as prerequisite PRE-2A-05 | PRE-2A-05 (no OD ID) |

These IDs are retained as historical aliases only. New documents must use the
authoritative replacement.

---

## 7. Technical investigations (Q-2A-*) — evidence required, not owner decisions

These are technical, not owner, decisions. Each requires evidence before G2.

| ID | Question (summary) | Status | Evidence needed |
|---|---|---|---|
| Q-2A-01 | Is rooms end-to-end or omitted? | Subsumed by OD-03 | OD-03 resolution |
| Q-2A-02 | `ON_REQUEST` fix inside WP06.2a or separate WP? | Subsumed by OD-01 | OD-01 resolution |
| Q-2A-03 | Reference timezone | Subsumed by OD-04 | OD-04 resolution |
| Q-2A-04 | Exact date vs travel window | Subsumed by OD-05 | OD-05 resolution |
| Q-2A-05 | Component-less package state | Subsumed by OD-15 | OD-15 resolution |
| Q-2A-06 | Package own allotment in capacity | Subsumed by OD-07 | OD-07 resolution |
| Q-2A-07 | Date/party-specific card price | PENDING TECHNICAL INVESTIGATION | Bulk price prototype |
| Q-2A-08 | Bounded candidate set vs exact count | Subsumed by OD-16 | OD-16 resolution |
| Q-2A-09 | Structured departure reference on quote request | Subsumed by OD-03 | OD-03 resolution |
| Q-2A-10 | Query budget above 12 | Subsumed by OD-17 | OD-17 resolution (distinct from T-01 performance evidence) |
| Q-2A-11 | Bulk availability helper correctness | PENDING TECHNICAL INVESTIGATION | Prototype vs `sellable_rooms` |
| Q-2A-12 | Index coverage at realistic size | PENDING TECHNICAL INVESTIGATION | `EXPLAIN` evidence |
| Q-2A-13 | Mixed room-type party derivation | PENDING TECHNICAL INVESTIGATION | Comparison evidence |
| Q-2A-14 | Allotment inclusion without double counting | PENDING TECHNICAL INVESTIGATION | Bulk arithmetic test |
| Q-2A-15 | API error codes for no departure/capacity/price | PENDING TECHNICAL INVESTIGATION | Contract review |
| Q-2A-16 | Bengali meal-plan labels without model change | PENDING TECHNICAL INVESTIGATION | Translation-map check |
| Q-2A-17 | Browser QA journey and screenshot budget | PENDING TECHNICAL INVESTIGATION | Harness extension |
| Q-2A-18 | `capacity_for_mix` vs `package_capacity` divergence | PENDING TECHNICAL INVESTIGATION | Comparison on fixtures |

Q-2A-01, Q-2A-02, Q-2A-03, Q-2A-04, Q-2A-06 and Q-2A-09 are subsumed
by OD-03/OD-01/OD-04/OD-05/OD-07/OD-03 respectively and are not separate
decisions. Q-2A-05, Q-2A-08 and Q-2A-10 are subsumed by OD-15, OD-16 and
OD-17 respectively and are not separate decisions. They are retained only as
historical cross-references.

---

## 8. Technical-evidence prerequisites (T-*)

| ID | Evidence needed | Blocks |
|---|---|---|
| T-01 | Bulk availability prototype: query count and values vs `sellable_rooms` for a 20-package fixture | Query performance evidence (distinct from budget approval OD-17) |
| T-02 | Index check: `EXPLAIN` for inventory/reservation/allotment/departure at realistic size | Performance |
| T-03 | Party derivation: fixed profile vs `rooms_for` vs requested rooms on real occupancy | Party matching |
| T-04 | Allotment inclusion: bulk arithmetic adding caller's own remaining, excluding others | Capacity correctness |
| T-05 | Price failure: missing price book yields "Price on request" on page and API | Price display |
| T-06 | API contract correction: precise list of implemented vs documented parameters/body fields | API scope |
| T-07 | Browser QA journey: defined package date/party journey and screenshot budget | Responsive acceptance |
| T-08 | Bengali label inventory: every new label and fallback | Bilingual acceptance |

---

## 9. ID reconciliation summary

| Source document | IDs used | Reconciliation result |
|---|---|---|
| `PHASE_06_OWNER_DECISIONS.md` | A-06-1..A-06-15 | Preserved verbatim as approved/pending business decisions (§3) |
| `WP06_2A_OWNER_DECISIONS_REQUIRED.md` | OD-01..OD-14, OD-15..OD-17 (new) | OD-03/09/12/13 merged; OD-10 reclassified; OD-01/OD-11 reconciled with A-06-10/A-06-11; Q-2A-05/08/10 assigned OD-15/16/17; aliases retired (§6, §10) |
| `WP06_2A_DEPENDENCY_AND_SCOPE_MAP.md` | PRE-2A-01..05, WP06.2A-*, FUTURE-2A-01..03 | Updated in companion `WP06_2A_FINAL_DEPENDENCY_SEQUENCE.md` |
| `WP06_2A_IMPLEMENTATION_READINESS.md` | P1..P10, T-01..T-08 | Mapped to OD-* and T-* above |
| `WP06_2A_GAP_AND_RISK_REPORT.md` | Q-2A-01..Q-2A-18, GAP-2A-*, RISK-2A-* | Subsumption recorded in §7 |
| `WP06_2A_TECHNICAL_SPEC.md` | §10 unresolved items | Mapped to OD-* / Q-2A-* |
| `WP06_2A_ACCEPTANCE_CRITERIA.md` | AC-2A-*, TC-2A-* | Unchanged; blockers recorded in §7/§8 |
| `WP06_2A_DATA_AND_QUERY_DESIGN.md` | Schema gaps | Mapped to OD-* / PRE-2A-* |

---

## 10. ID alias / retirement table (for historical references)

| Historical ID | Resolve to | Note |
|---|---|---|
| OD-09 | OD-03 | Merged |
| OD-12 | OD-03 | Merged |
| OD-13 | OD-03 | Merged |
| OD-10 | PRE-2A-05 (no OD ID) | Reclassified as prerequisite |
| Q-2A-01 | OD-03 | Subsumed |
| Q-2A-02 | OD-01 | Subsumed |
| Q-2A-03 | OD-04 | Subsumed |
| Q-2A-04 | OD-05 | Subsumed |
| Q-2A-06 | OD-07 | Subsumed |
| Q-2A-09 | OD-03 | Subsumed |
| Q-2A-05 | OD-15 | Subsumed |
| Q-2A-08 | OD-16 | Subsumed |
| Q-2A-10 | OD-17 | Subsumed |
| P1 | OD-03 (rooms input) | Readiness prerequisite P1 |
| P2 | OD-01 (`ON_REQUEST` boundary) | Readiness prerequisite P2 |
| P3 | OD-04 (reference timezone) | Readiness prerequisite P3 |
| P4 | OD-05 (date semantics) | Readiness prerequisite P4 |
| P5 | OD-15 (component-less packages) | Readiness prerequisite P5 |
| P6 | OD-07 (own allotment) | Readiness prerequisite P6 |
| P7 | Q-2A-07 (price display) | Readiness prerequisite P7 |
| P8 | OD-16 (candidate semantics) | Readiness prerequisite P8 |
| P9 | OD-17 (query budget approval) | Readiness prerequisite P9 |
| P10 | Q-2A-09 (enquiry departure) | Readiness prerequisite P10 |

---

## 11. Approval record

| Field | Value |
|---|---|
| OD-04 approved by | Project owner (owner authorization message) |
| OD-05 approved by | Project owner (owner authorization message) |
| OD-04 / OD-05 approval date | 2026-12-06 |
| OD-01, OD-02, OD-06 and Q8 scope confirmation approved by | Project owner (owner authorization message) |
| OD-01 / OD-02 / OD-06 / Q8 approval date | 2026-12-07 |
| OD-01 / OD-02 / OD-06 recording | Documentation only — see `docs/PRE_2A_01_OWNER_DECISION_RECORDING_REPORT.md` |
| Remaining decision set (OD-03, OD-07, OD-08, OD-11, OD-14, OD-15, OD-16, OD-17) approved by | OD-03, OD-07 and OD-08 approved by the project owner on 2026-12-14 (`docs/PHASE_2_OWNER_DECISION_APPROVAL_RECORD.md`); OD-11, OD-14, OD-15, OD-16, OD-17 still PENDING |
| Date | 2026-12-14 (partial — OD-03, OD-07, OD-08) |
| PRE-2A-01 implementation authorized | **No — separate subsequent authorization required** |
| G2 submitted | No |
| WP06.2a authorized | No |

No implementation may start until this register is completed, the prerequisites
in `docs/WP06_2A_FINAL_DEPENDENCY_SEQUENCE.md` are satisfied, and G2 is
explicitly approved.

---

## 12. Verdict

**WP06.2a NOT READY — G2 NOT AUTHORIZED.**

The A-06-10 and A-06-11 business rules are preserved and not reopened. The
requested-room decisions are consolidated into OD-03. OD-10 is reclassified as
a prerequisite. OD-05 is connected to PRE-2A-04. OD-06 and OD-02 are added
to the dependency map. All decision IDs are reconciled across the eight
planning documents. WP06.1 remains accepted and frozen. No application code,
model, migration, API, template, setting, dependency, test or database record
has been changed.

On 2026-12-06 the project owner approved **OD-04** and **OD-05** (detail blocks
in §4 and approval record in §11). PRE-2A-04 is therefore READY to implement,
but no implementation is authorized by this register: the remaining decisions,
G2 and every work-package gate are unchanged and still required.

On 2026-12-07 the project owner approved **OD-01**, **OD-02** and **OD-06**, and
confirmed the **Q8** scope (detail blocks in §4, approval record in §11).
PRE-2A-01 is therefore **READY FOR SEPARATE IMPLEMENTATION AUTHORIZATION**: no
owner decision blocking it remains outstanding. This register still authorizes
nothing — PRE-2A-01 is not implemented and needs its own implementation
authorization, and the unaffected decisions (OD-03, OD-07, OD-08, OD-11, OD-14,
OD-15, OD-16, OD-17), G2 and every work-package gate are unchanged. WP06.2a
remains **NOT READY** and G2 remains **NOT AUTHORIZED**.

**Update 2026-12-14:** The project owner approved OD-03 (Option 2), OD-07 (Option 1) and OD-08 (Option 2). The approved wording is recorded in `docs/PHASE_2_OWNER_DECISION_APPROVAL_RECORD.md`. OD-11, OD-14, OD-15, OD-16 and OD-17 remain PENDING. PRE-2A-02 and PRE-2A-03 remain separately gated; no implementation is authorized by this record.

**END OF FINAL OWNER DECISION REGISTER — STOP; WAIT FOR OWNER GATE APPROVAL.**