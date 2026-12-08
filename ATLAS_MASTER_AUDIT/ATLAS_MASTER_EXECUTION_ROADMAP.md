# ATLAS MASTER PROJECT — EXECUTION ROADMAP

**Audit date:** 2026-12-06
**Baseline commit (HEAD):** `3f4561eb04a318375cd1544da888d268874a159f`
**Branch:** `freebuff/896e1c0ba7768433881cbbf3`
**Scope:** Audit and reconstruction planning only. No implementation, no source changes, no gate authorization.
**Final status:** **WP06.2a NOT READY — G2 NOT AUTHORIZED.**

---

## 1. Purpose and scope

This roadmap is a documentation-only planning artifact. It records the confirmed source baseline, accepted/frozen work packages, pending owner decisions, prerequisite sequence, conditional WP06.2a implementation stages, later-WP dependencies and gates, decision blockers, Phase 07/08 scope, and evidence/acceptance criteria for each stage. It does not authorize any implementation, gate, schema change, migration, booking change, price change, dependency, deployment, or phase completion claim.

---

## 2. Confirmed source baseline and its limitations

**Authoritative source baseline:** current repository working tree at HEAD `3f4561e` (branch `freebuff/896e1c0ba7768433881cbbf3`).

- Contains all accepted implementation through WP06.1 (Phase 01–05 complete; WP06.1 accepted and frozen).
- Contains all WP06.2a planning documentation (spec, remediation, final register, dependency sequence, reconciliation report).
- Single linear commit history (38 commits); no conflicting implementations. Source archives are delivery trims of the same HEAD.

**Limitations:**
- No `.venv`, MySQL data, or Redis in any archive; a runnable baseline requires local setup per `README.md` §3.
- No intermediate source archives for WP-05.1..WP-05.4 (only WP-05.5 snapshot and Phase 05 final state).
- Earliest bootstrap commits (`39bc59a`, `a2107c9`) are not available as separate archives.
- `atlas-phase05-wp055-source.zip` has no `.git` (standalone snapshot); origin commit not recorded.
- Companion `.sha256` files missing for 5 archives (checksums recorded in MANIFEST.txt where present).
- Test counts and browser QA figures are reported evidence, not re-executed in this audit (no DB/venv available).

---

## 3. Accepted and frozen work packages

| WP | Name | Status | Gate | Notes |
|---|---|---|---|---|
| WP-05.1..WP-05.8 | Phase 05 commerce and partner completion | ACCEPTED (COMPLETED) | G1 | 535 passed / 3 skipped (reported) |
| WP06.1 | Unified discovery and search | ACCEPTED (frozen) | G1 | Frozen at `03dc264`; do not regress |

WP06.1 remains accepted and frozen. No WP06.2a or later work is authorized.

---

## 4. Pending owner decisions

### 4.1 Phase-level pending decisions (A-06-*)

| ID | Decision | Status | Blocks |
|---|---|---|---|
| A-06-2 | Map provider strategy | PENDING | WP06.2a map view, WP06.6 meeting-point map |
| A-06-3 | Review moderation, eligibility, ownership, photo storage | PENDING (re-evaluated under package-led model) | WP06.3, WP06.2b |
| A-06-4 | CMS approach for destination content | PENDING | WP06.7 (FAQs, CMS content) |
| A-06-5 | Loyalty/referral financial implications | PENDING | WP06.8 |
| A-06-1..A-06-15 (approved subset) | Scope/sequence/criteria, Phase 05 closure, cache, package accommodation, package-first inputs, Instant+Quote, sales window, admin availability, WP06.2a/2b re-scope, internal vendor records, package-first My Trips | APPROVED (scope only) | Implementation gated; approval defines scope only, not implementation authorization |

Approval of A-06-8..A-06-15 defines scope only; it does not authorize implementation or any gate G2..G9.

### 4.2 WP06.2a owner decisions (OD-*)

Authoritative source: `docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md`.

| OD | Subject | Status |
|---|---|---|
| OD-01 | ON_REQUEST implementation/sequencing boundary | PENDING |
| OD-02 | Existing pending ON_REQUEST bookings | PENDING |
| OD-03 | Requested-room policy (consolidated from OD-03/09/12/13) | PENDING |
| OD-04 | Reference timezone | PENDING |
| OD-05 | Date-boundary rule (depends on PRE-2A-04) | PENDING |
| OD-06 | Payment guard for ON_REQUEST | PENDING |
| OD-07 | Package-owned allotment in discovery capacity | PENDING |
| OD-08 | Agency-owned allotment in B2C discovery | PENDING |
| OD-11 | A-06-11 implementation timing and gate | PENDING (timing/gate) |
| OD-14 | Package variants for arbitrary room counts | PENDING |
| OD-15 | Component-less package display (Q-2A-05) | PENDING |
| OD-16 | Candidate-set semantics (Q-2A-08) | PENDING |
| OD-17 | Query budget approval (Q-2A-10) — distinct from T-01 | PENDING |
| OD-09, OD-12, OD-13 | Retired aliases of OD-03 | RETIRED (alias) |
| OD-10 | Reclassified as prerequisite PRE-2A-05 | RECLASSIFIED |

### 4.3 Technical evidence (T-*)

T-01..T-08 remain pending (technical evidence, not owner decisions). T-01 (query-performance evidence) is distinct from OD-17 (query budget approval).

### 4.4 Additional pending approvals

- Pricing policy: implemented and tested but awaiting written owner approval (`docs/PRICING_POLICY_APPROVAL.md`).
- KYC retention period: not approved (A-4 partial); automatic deletion disabled.

---

## 5. Prerequisite sequence PRE-2A-01 through PRE-2A-05

Authoritative source: `docs/WP06_2A_FINAL_DEPENDENCY_SEQUENCE.md`.

| ID | Item | Classification | Owner decision required | Technical evidence | Exit condition |
|---|---|---|---|---|---|
| PRE-2A-01 | ON_REQUEST instant-booking rejection | Separate prerequisite work package | Yes (OD-01, OD-02, OD-06) | Booking tests | `create_package_booking`, booking API and price API reject ON_REQUEST instant booking; existing bookings preserved; payment guard per OD-06 |
| PRE-2A-02 | Package allotment in capacity | Separate prerequisite work package | Yes (OD-07, OD-08) | T-04 | `package_capacity` and `capacity_for_mix` pass `owner_package_version`; agency allotment excluded from B2C; regression tests pass |
| PRE-2A-03 | Requested-room handling and quote rooms | Separate prerequisite work package | Yes (OD-03) | T-03 | Rooms policy implemented per OD-03; `QuoteRequest.rooms` nullable added if approved; no booking/price/reservation schema change otherwise |
| PRE-2A-04 | Reference timezone and date boundaries | Separate prerequisite work package | Yes (OD-04, OD-05) | T-02 (boundary tests) | Business-timezone helper in place; UTC storage retained; boundaries tested at UTC and business midnight |
| PRE-2A-05 | API contract reconciliation | WP06.2a prerequisite | No (reclassified from OD-10) | T-06 | Documentation corrected; implemented vs documented parameters/body fields listed; contract tests pass |

### 5.1 Dependency matrix

| Item | Hard dependencies | Can run in parallel with | Blocks |
|---|---|---|---|
| PRE-2A-05 | None | PRE-2A-04 | WP06.2A-DISC |
| PRE-2A-04 | OD-04, OD-05 | PRE-2A-05 | WP06.2A-DISC |
| PRE-2A-01 | OD-01, OD-02, OD-06 | PRE-2A-02, PRE-2A-03 | WP06.2A-DISC if ON_REQUEST included |
| PRE-2A-02 | OD-07, OD-08 | PRE-2A-01, PRE-2A-03 | WP06.2A-BULK |
| PRE-2A-03 | OD-03 | PRE-2A-01, PRE-2A-02 | WP06.2A-DISC if rooms included |
| WP06.2A-BULK | PRE-2A-02 | PRE-2A-01, PRE-2A-03 (after capacity semantics) | WP06.2A-DISC |
| WP06.2A-DISC | PRE-2A-01..05, WP06.2A-BULK | None | WP06.2b and later WPs indirectly |

### 5.2 Revised implementation order (conditional on approval)

1. PRE-2A-05 — API contract documentation (no owner decision; documentation correction).
2. PRE-2A-04 — timezone decision and helper (OD-04, OD-05).
3. PRE-2A-01 — ON_REQUEST gate (OD-01, OD-02, OD-06).
4. PRE-2A-02 — package allotment (OD-07, OD-08).
5. PRE-2A-03 — requested-room handling and quote rooms (OD-03).
6. WP06.2A-BULK — bulk availability (depends on PRE-2A-02).
7. WP06.2A-DISC — discovery implementation (depends on steps 1–6).
8. Separate gate — FUTURE-2A-01, FUTURE-2A-02, FUTURE-2A-03.

Steps 1 and 2 can start in parallel. Steps 3, 4 and 5 can run in parallel after their decisions. Step 6 depends on step 4. Step 7 depends on steps 1–6.

---

## 6. WP06.2a implementation stages (conditional — NOT authorized)

No WP06.2a implementation may start until G2 is explicitly approved. If approved, the following stages apply.

### Stage 0 — Gate record
- Record G2 approval and resolved decisions. Exit: approval record.

### Stage 1 — Bulk availability helper
- Implement bulk availability function returning `(room_type, stay_date)` results; prove query count. Exit: query comparison test vs `sellable_rooms`.

### Stage 2 — Date/party/component filtering and eligibility
- Add date/month, adults/children and optional rooms parsing; departure eligibility and component filters. Exit: service tests.

### Stage 3 — List/detail UI with truthful states
- Add inputs to list page; add truthful departure states and enquiry CTA to detail. Exit: view/template tests.

### Stage 4 — Additive API parameters and states
- Add additive list/availability parameters and states. Exit: contract test and OpenAPI diff.

### Stage 5 — Bengali strings and fallbacks
- Add new labels and fallbacks. Exit: i18n test.

### Stage 6 — Regression tests
- Add discovery, capacity, availability, price, security, query, i18n and regression tests. Exit: full-suite result.

### Stage 7 — Browser QA
- Add date/party package journey at five viewports. Exit: screenshots, overflow and console evidence.

### Stage 8 — Archive and checksums
- Produce source and QA archives with SHA256. Exit: verified archive.

### 6.1 What WP06.2a may contain if approved

- Package accommodation discovery read model.
- Bulk availability helper.
- Package-first search and filtering within approved inputs.
- Status and availability display.
- Empty, unavailable and ON_REQUEST states.
- English and Bengali labels.
- Responsive browser QA.
- Regression protection for standalone hotel workflows.

### 6.2 What WP06.2a must not contain

- No booking-state changes.
- No ON_REQUEST booking-state transition implementation.
- No A-06-11 controls.
- No package variants or arbitrary room overrides.
- No global timezone change.
- No standalone hotel workflow changes.
- No live inventory integration.
- No WP06.2b, WP06.3 or later work.

---

## 7. Dependencies and separate approval gates for later WPs

| WP | Name | Status | Gate | Depends on |
|---|---|---|---|---|
| WP06.2b | Package accommodation/component review integration | PENDING / BLOCKED | G3b — not submitted | Depends on WP06.3 and A-06-3 |
| WP06.3 | Package reviews, ratings, trust | PENDING / BLOCKED | G3 — blocked by A-06-3 | A-06-3 PENDING OWNER DECISION |
| WP06.4 | Admin supplier/vendor experience and boundaries | PENDING / SCOPE APPROVED | G4 — not submitted | A-06-12, A-06-14 approved for scope |
| WP06.5 | Package-first My Trips and trip planner | PENDING / SCOPE APPROVED | G5 — not submitted | A-06-15 approved for scope |
| WP06.6 | Activities as package inclusions/add-ons | PENDING / SCOPE APPROVED | G6 — not submitted | A-06-15 approved for scope |
| WP06.7 | Package/destination content and SEO | PENDING / BLOCKED | G7 — blocked by A-06-4 | A-06-4 PENDING |
| WP06.8 | Customer retention (loyalty/referral) | PENDING / BLOCKED | G8 — blocked by A-06-5 | A-06-5 PENDING |
| WP06.9 | Package-led admin and business analytics | PENDING | G9 — not submitted | Depends on WP05.7 (completed) |

Future enhancements outside WP06.2a (separate gates):
- FUTURE-2A-01 — A-06-11 booking controls (separate work package, separate gate).
- FUTURE-2A-02 — Destination time zones.
- FUTURE-2A-03 — Package variants for arbitrary rooms.

---

## 8. A-06-2, A-06-3, A-06-4 and A-06-5 decision blockers

These four pending decisions block later work packages but are not WP06.2a blockers unless scope expands:

- **A-06-2 (map provider strategy):** PENDING. Blocks WP06.2a map view (if retained) and WP06.6 meeting-point map. No map provider selected; no integration authorized.
- **A-06-3 (review moderation, eligibility, ownership, photo storage):** PENDING (re-evaluated under package-led model). Blocks WP06.3 and WP06.2b. No review system implementation authorized.
- **A-06-4 (CMS approach for destination content):** PENDING. Blocks WP06.7 (FAQs, CMS content). No CMS implementation authorized.
- **A-06-5 (loyalty/referral financial implications):** PENDING. Blocks WP06.8. No loyalty/referral implementation authorized.

These remain pending owner decisions; no implementation, selection, or integration is authorized by this roadmap.

---

## 9. Phase 07 and Phase 08 future scope

- **Phase 07 — Analytics and reporting:** NOT STARTED. Depends on WP06.9 (package-led admin/business analytics) and completed WP05.7 (audit/query budgets). No implementation authorized.
- **Phase 08 — Launch readiness and operations hardening:** NOT STARTED. Includes production readiness (TLS, live secrets, email/SMS, monitoring, backups, load, UAT), live payment gateway verification (sandbox only currently), and operational hardening. No production deployment verified or authorized.

---

## 10. Evidence and acceptance criteria per stage

| Stage / Item | Evidence required | Acceptance criterion |
|---|---|---|
| PRE-2A-01 | Booking tests | ON_REQUEST instant booking rejected; existing bookings preserved; payment guard per OD-06 |
| PRE-2A-02 | T-04 | `package_capacity` and `capacity_for_mix` pass `owner_package_version`; agency allotment excluded from B2C; regression tests pass |
| PRE-2A-03 | T-03 | Rooms policy implemented per OD-03; `QuoteRequest.rooms` nullable if approved; no schema change otherwise |
| PRE-2A-04 | T-02 (boundary tests) | Business-timezone helper in place; UTC storage retained; boundaries tested at UTC and business midnight |
| PRE-2A-05 | T-06 | Documentation corrected; implemented vs documented parameters/body fields listed; contract tests pass |
| WP06.2A-BULK | T-01, T-02, T-04 | Bulk helper equals `sellable_rooms` on fixtures; query count constant and within budget |
| WP06.2A-DISC | T-01..T-08 | Discovery read model, filters, states, i18n, QA and regression evidence |
| G2 gate (8 criteria) | See §11 | All 8 criteria satisfied and explicitly recorded |

WP06.2a acceptance criteria (AC-2A-*, TC-2A-*) are defined in `docs/WP06_2A_ACCEPTANCE_CRITERIA.md` and remain unchanged; blockers recorded in the decision register and dependency sequence.

---

## 11. G2 gate criteria (for reference only — not authorized)

G2 is **NOT SUBMITTED** and **NOT AUTHORIZED**. The criteria below are recorded for future evaluation only:

1. All owner decisions in the final register recorded (OD-01, OD-02, OD-03, OD-04, OD-05, OD-06, OD-07, OD-08, OD-11, OD-14, OD-15, OD-16, OD-17 resolved or explicitly deferred in writing).
2. PRE-2A-01, PRE-2A-02 and PRE-2A-03 either implemented or explicitly excluded from WP06.2a scope by owner decision.
3. PRE-2A-04 and PRE-2A-05 complete.
4. Bulk availability query budget defined and tested (T-01, T-02, T-04).
5. Existing WP06.1 tests remain green.
6. No application code changed by planning work.
7. Technical evidence T-01..T-08 produced and accepted.
8. OD-15, OD-16, OD-17 and Q-2A-07 resolved or deferred.

---

## 12. Explicit distinction: approved scope vs implementation authorization

- Approval of A-06-8..A-06-15 defines **scope only**. It does not authorize implementation, any gate (G2..G9), any schema change, any migration, any booking/price/finance change, any dependency, any deployment, or any phase completion claim.
- WP06.2a is **DOCUMENTATION COMPLETE / BLOCKED (not authorized)**. G2 is not submitted.
- No prerequisite (PRE-2A-01..PRE-2A-05) is implemented.
- No application code, model, migration, API, template, setting, dependency, test, or database record has been changed by this audit or by the planning documents.
- This roadmap does not authorize implementation. It is a planning artifact only.

---

## 13. Archive classification reconciliation (reference)

The 17 supplied archives are classified by primary content. One archive is dual-classified/bundled: `atlas-phase05-wp056-source.zip` is primarily a **Source** archive that also bundles prior QA zips (`atlas-phase05-final-audit-source.zip`, `atlas-phase05-final-audit-qa-evidence.zip` and their `.sha256` files). Its nested copies are identical artifacts, not independent versions, and must not be double-counted.

Primary classification counts (unique archives = 17):
- Source: 5 (items 1–5)
- QA evidence: 5 (items 6–10)
- Planning / documentation: 7 (items 11–17)

Category memberships (non-unique, because item 4 is counted in both Source and QA-evidence due to bundling): Source 5, QA-evidence 6, Planning 7 → 18 memberships for 17 unique archives. The original Archive Inventory summary table recorded QA evidence as 6 and Planning as 6 (undercounting Planning by 1); the correct reconciled counts are QA evidence 5 (dedicated) / 6 (including the bundled wp056-source) and Planning 7. See `ATLAS_MASTER_AUDIT_SUMMARY.md` §9 for the full reconciliation. The original `ATLAS_MASTER_ARCHIVE_INVENTORY.md` is not modified.

---

**Final status:** **WP06.2a NOT READY — G2 NOT AUTHORIZED.**

No application implementation. No prerequisite implementation. No WP06.2a implementation. No deployment. No owner approval assumed.

**END OF EXECUTION ROADMAP — STOP; WAIT FOR OWNER GATE APPROVAL.**
