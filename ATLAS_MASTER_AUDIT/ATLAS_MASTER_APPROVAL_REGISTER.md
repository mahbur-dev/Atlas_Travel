# ATLAS MASTER PROJECT — APPROVAL REGISTER

**Audit date:** 2026-12-06
**Baseline commit:** `3f4561eb04a318375cd1544da888d268874a159f`

---

## 1. Phase 05 approvals (G0)

| ID | Decision | Status | Evidence |
|---|---|---|---|
| A-1..A-7 | Phase 05 plan and criteria | GRANTED 2026-12-03 | `docs/PHASE_05_EXECUTION_PLAN.md` §5, §7 |
| A-3 | PII key custodian and rotation window | APPROVED (platform security admin, 12 months, 30-day overlap) | §7.1 |
| A-4 | KYC retention, storage, reviewers | PARTIALLY APPROVED (storage/access/audit approved; retention period NOT approved) | §7.2 |
| A-5 | Agency credit policy | APPROVED (per-agency admin limit, immutable ledger, refuse before hold) | §7.3 |

## 2. Phase 06 decisions (A-06-*)

| ID | Decision | Status | Blocks |
|---|---|---|---|
| A-06-1 | Phase 06 scope, sequence, acceptance criteria | APPROVED 2026-12-05 | All implementation |
| A-06-2 | Map provider strategy | PENDING | WP06.2a map view, WP06.6 meeting-point map |
| A-06-3 | Review moderation, eligibility, ownership, photo storage | PENDING (re-evaluated under package-led model) | WP06.3, WP06.2b |
| A-06-4 | CMS approach for destination content | PENDING | WP06.7 (FAQs, CMS content) |
| A-06-5 | Loyalty/referral financial implications | PENDING | WP06.8 |
| A-06-6 | Phase 05 closure confirmation | SATISFIED at `4cb8c5f` | All implementation |
| A-06-7 | WP05.7 view-level caching disposition (Option A) | APPROVED 2026-12-05 | WP05.7a (if requested) |
| A-06-8 | Standalone hotel results → package accommodation discovery | APPROVED 2026-12-05 (scope only) | WP06.1 revision, WP06.2a |
| A-06-9 | Package-first inputs: destination + date + adults/children/rooms | APPROVED 2026-12-05 (scope only) | WP06.2a |
| A-06-10 | Instant Booking + Request a Quote; ON_REQUEST enquiry/Admin confirmation | APPROVED 2026-12-05 (scope only) | Booking/discovery WP, WP06.2a |
| A-06-11 | Sales window, cutoff, minimum notice, max party, stop-new-booking | APPROVED 2026-12-05 (scope only) | Admin/discovery work |
| A-06-12 | Admin-published availability authoritative; supplier confirmation internal | APPROVED 2026-12-05 (scope only) | WP06.4, WP06.5, operations |
| A-06-13 | Re-scope WP06.2a/2b to package accommodation and component reviews | APPROVED 2026-12-05 (scope only) | WP06.2a, WP06.2b |
| A-06-14 | Internal vendor/cost records; no supplier inventory authority | APPROVED 2026-12-05 (scope only) | WP06.4 |
| A-06-15 | Package-first My Trips; activities as package inclusions/add-ons | APPROVED 2026-12-05 (scope only) | WP06.5, WP06.6 |

Note: Approval of A-06-8..A-06-15 defines scope only; it does not authorize implementation or any gate G2..G9. WP06.1 remains accepted and frozen.

## 3. WP06.2a owner decisions (OD-*)

Authority: `docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md`. Statuses per that register and the final reconciliation report.

| OD | Subject | Status |
|---|---|---|
| OD-01 | ON_REQUEST implementation/sequencing boundary (A-06-10 preserved as approved rule) | PENDING OWNER DECISION |
| OD-02 | Sales window / cutoff / minimum notice / max party / stop-new-booking implementation timing | PENDING OWNER DECISION |
| OD-03 | Requested-room policy (consolidated from OD-03/09/12/13) | PENDING OWNER DECISION |
| OD-04 | Date-boundary / timezone rule | PENDING OWNER DECISION |
| OD-05 | Date-boundary rule dependency on PRE-2A-04 (alongside OD-04) | PENDING OWNER DECISION |
| OD-06 | Package-owned capacity calculation | PENDING OWNER DECISION |
| OD-07 | ON_REQUEST booking eligibility | PENDING OWNER DECISION |
| OD-08 | Existing booking/payment restrictions | PENDING OWNER DECISION |
| OD-09 | Retired alias of OD-03 | RETIRED (alias) |
| OD-10 | Reclassified as prerequisite PRE-2A-05 (no owner decision required) | RECLASSIFIED |
| OD-11 | A-06-11 booking eligibility controls implementation timing / separate WP gate (FUTURE-2A-01) | PENDING OWNER DECISION |
| OD-12 | Retired alias of OD-03 | RETIRED (alias) |
| OD-13 | Retired alias of OD-03 | RETIRED (alias) |
| OD-14 | API contract reconciliation | PENDING OWNER DECISION |
| OD-15 | Component-less display policy (Q-2A-05) | PENDING OWNER DECISION |
| OD-16 | Candidate-set semantics (Q-2A-08) | PENDING OWNER DECISION |
| OD-17 | Query budget approval (Q-2A-10) — distinct from performance evidence T-01 | PENDING OWNER DECISION |

## 4. Prerequisites (PRE-2A-*)

| ID | Subject | Status | Depends on |
|---|---|---|---|
| PRE-2A-01 | ON_REQUEST gate | NOT STARTED | OD-01, OD-02, OD-06 |
| PRE-2A-02 | Package allotment | NOT STARTED | — |
| PRE-2A-03 | Requested-room handling and quote rooms | NOT STARTED | OD-03 only (OD-04 removed) |
| PRE-2A-04 | Timezone helper | NOT STARTED | — |
| PRE-2A-05 | API contract docs (OD-10 reclassified) | NOT STARTED | OD-14 |

## 5. Technical evidence (T-*)

T-01..T-08 remain pending (technical evidence, not owner decisions). T-01 (query-performance evidence) is distinct from OD-17 (query budget approval).

## 6. Other approvals

- Pricing policy: implemented and tested but awaiting written owner approval (`docs/PRICING_POLICY_APPROVAL.md`).
- KYC retention period: not approved (A-4 partial); automatic deletion disabled.
- A-06-2, A-06-3, A-06-4, A-06-5: pending (see §2).

## 7. G2 readiness

G2 is **NOT AUTHORIZED**. WP06.2a remains "WP06.2a NOT READY — G2 NOT AUTHORIZED." No prerequisite or work package may start without explicit owner authorization.