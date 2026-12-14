# Atlas Travel — Phase 2 Owner Decision Pack

**Document:** `docs/PHASE_2_OWNER_DECISION_PACK.md`
**Date:** 2026-12-14
**Phase:** Phase 2 readiness — owner decision preparation (documentation only)
**Status:** Decision pack prepared. No implementation, commit, push or merge performed.
**Update 2026-12-14:** OD-03, OD-07 and OD-08 are now OWNER APPROVED (Option 2 / Option 1 / Option 2). Approved wording recorded in `docs/PHASE_2_OWNER_DECISION_APPROVAL_RECORD.md`. The remaining pending decisions are A-06-2, A-06-3, A-06-4, A-06-5, OD-11, OD-14, OD-15, OD-16, OD-17.
**Repository:** `mahbur-dev/Atlas_Travel`
**Branch:** `freebuff/ece2a8e4f2c60ec51861a15a`
**HEAD:** `248cd201638d0b2948d155e95dfe7d9f4a327251`

---

## 0. Purpose and scope

This pack lists every decision that is still genuinely open for Phase 2 and
WP06.2a. It is prepared from the actual project documentation and the current
implementation. It does not reimplement or change anything. It does not invent
requirements and does not assume owner approval.

Scope of this pack:

- Pending decisions: A-06-2, A-06-3, A-06-4, A-06-5, OD-03, OD-07, OD-08,
  OD-11, OD-14, OD-15, OD-16, OD-17.
- Previously approved decisions are listed for contrast only (Section 1) and
  are not reopened.
- PRE-2A-01 (ON_REQUEST instant-booking guard) is verified complete at HEAD
  `248cd201638d0b2948d155e95dfe7d9f4a327251`. It is not re-implemented.
- PRE-2A-04 (reference timezone) is implemented at `ec3d346`.
- No application code, database, settings, tests or other documentation are
  changed by this pack.

---

## 1. Decisions already approved (not pending — for contrast)

These are recorded as binding and are not reopened by this pack. They are
listed so the reader can tell them apart from the genuinely pending items in
Section 2.

| ID | Status | Source |
|---|---|---|
| A-06-1 | APPROVED 2026-12-05 (Phase 06 scope/sequence/acceptance) | `docs/PHASE_06_OWNER_DECISIONS.md` §1 |
| A-06-6 | SATISFIED at commit `4cb8c5f` (Phase 05 closure) | Same |
| A-06-7 | APPROVED — Option A (cache helpers accepted; view-level wiring future) | Same |
| A-06-8 | APPROVED 2026-12-05 (standalone hotel results become package accommodation discovery) | Same |
| A-06-9 | APPROVED 2026-12-05 (discovery inputs: destination + date + adults/children/rooms) | Same |
| A-06-10 | APPROVED 2026-12-05 (Instant Booking + Request a Quote; `ON_REQUEST` requires enquiry + Admin confirmation) | Same |
| A-06-11 | APPROVED 2026-12-05 (all booking-eligibility controls) | Same |
| A-06-12 | APPROVED 2026-12-05 (Admin-published availability authoritative) | Same |
| A-06-13 | APPROVED 2026-12-05 (WP06.2a/2b re-scope to package accommodation and component reviews) | Same |
| A-06-14 | APPROVED 2026-12-05 (supplier records internal; no supplier inventory authority) | Same |
| A-06-15 | APPROVED 2026-12-05 (package-first My Trips; activities are inclusions/add-ons) | Same |
| A-06-16 | APPROVED 2026-12-08 (2027 price-book coverage + unpriced-departure UI protection) | Same §7 |
| A-06-17 | APPROVED 2026-12-08 (B2B reseller net = B2C list × (1 − 8.00% trade discount)) | Same §7 |
| OD-01 | APPROVED 2026-12-07 (`ON_REQUEST` implementation boundary) | `docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md` §4 |
| OD-02 | APPROVED 2026-12-07 (preserve existing pending `ON_REQUEST` bookings) | Same |
| OD-04 | APPROVED 2026-12-06 (reference timezone `Asia/Dhaka`, UTC storage) | Same |
| OD-05 | APPROVED 2026-12-06 (date-boundary rule) | Same |
| OD-06 | APPROVED 2026-12-07 (payment guard for `ON_REQUEST`) | Same |
| Q8 | APPROVED 2026-12-07 (PRE-2A-01 scope confirmation) | Same |
| OD-10 | RECLASSIFIED as prerequisite PRE-2A-05 (no owner decision; documentation correction) | Same §5 |

PRE-2A-01 is implemented and verified. PRE-2A-04 is implemented. These two are
no longer pending owner decisions. PRE-2A-02, PRE-2A-03 and PRE-2A-05 remain
prerequisites whose owner decisions are still open (OD-07, OD-08, OD-03, and
none for PRE-2A-05).

---

## 2. Pending decisions

### 2.1 A-06-2 — Map provider strategy

- **Decision ID:** A-06-2
- **Exact original reference:** `docs/PHASE_06_OWNER_DECISIONS.md` §1 (register row) and §2 "A-06-2 — Map provider strategy"; `docs/PHASE_06_PLAN.md` §6.1 ("no map view unless A-06-2 is separately approved"); `docs/PHASE_06_DEPENDENCY_MATRIX.md` row "A-06-2 — map provider".
- **Current status:** PENDING.
- **Problem requiring a decision:** Whether package/destination discovery should
  include a map view, and if so under which provider and cost model. The
  project has no map provider integrated today. The only map-like element is a
  decorative SVG world map in the hero (`templates/core/_hero_bg.html`); it is
  not a functional map. No fake map data may be added.
- **Available options:**
  1. Integrate a live map provider (e.g. Leaflet/OpenStreetMap, Mapbox, Google
     Maps) into discovery and meeting-point views.
  2. Provider abstraction with an honest list-only mode until a provider is
     configured (no fake map data, no placeholder map).
  3. Defer the map view entirely.
- **Recommended option:** Option 2 (provider abstraction with list-only mode).
  Reason: it keeps the UI honest, avoids invented map data and cost
  commitments, and leaves room for a real provider later without rework.
- **Consequences and risks:** Option 1 commits to a provider, API key management
  and billing before content is ready. Option 3 removes a potential UX feature
  but avoids scope creep. Option 2 keeps scope small while preserving a
  future path.
- **Dependencies:** Blocks WP06.2a map view (if retained) and WP06.6
  meeting-point map. Does not block core discovery, which is list-based.
- **Explicit owner approval required:** Yes.

### 2.2 A-06-3 — Review moderation, eligibility, ownership and photo storage

- **Decision ID:** A-06-3
- **Exact original reference:** `docs/PHASE_06_OWNER_DECISIONS.md` §1 and §2 "A-06-3"; `docs/PHASE_06_PLAN.md` §7 "WP06.3 — Reviews, Ratings and Trust"; `docs/PHASE_06_DEPENDENCY_MATRIX.md` row "A-06-3"; `docs/PHASE_06_GAP_ANALYSIS.md` §3.3.
- **Current status:** PENDING — re-evaluated under the package-led model.
  The earlier pre-moderation recommendation is NOT approved and must not be
  assumed.
- **Problem requiring a decision:** The review feature (WP06.3, WP06.2b) is
  blocked on policy choices that affect data model, storage, moderation flow
  and partner interaction. `apps/reviews/models.py` is empty (0 lines) and no
  review model, migration, view or test exists. Reviews are not implemented.
- **Available options / sub-decisions (owner must confirm each):**
  1. Review target: packages only, or packages plus their accommodation/component
     suppliers.
  2. Moderation policy: pre-approval (moderate before publication) versus
     post-publication with reporting/removal.
  3. Photo storage and retention, using the existing secure file validation
     (`apps/core/files.py`), and signed-link access.
  4. Partner (supplier) response authorization level.
  5. Treatment of standalone hotel reviews, if any.
- **Recommended option:** Pre-approval moderation, package-only reviews first,
  photos stored under the existing private storage with signed short-lived
  links (reusing the agency KYC storage pattern), and partner responses only
  at an Admin-approved level. Reason: this is the safest default for a travel
  marketplace and matches the existing private-storage and signed-link
  infrastructure; it is offered as a starting point only and requires explicit
  owner approval.
- **Consequences and risks:** The choice drives the review data model, unique
  constraints, aggregate invalidation and cache keys. A change later requires
  a migration. Post-publication moderation lowers friction but raises the risk
  of public inappropriate content.
- **Dependencies:** Blocks WP06.3 and WP06.2b. Depends on A-06-13 (approved
  re-scope) and on completed package bookings existing for eligibility.
- **Explicit owner approval required:** Yes.

### 2.3 A-06-4 — CMS approach for destination content

- **Decision ID:** A-06-4
- **Exact original reference:** `docs/PHASE_06_OWNER_DECISIONS.md` §1 and §2 "A-06-4"; `docs/PHASE_06_PLAN.md` §11 "WP06.7"; `docs/PHASE_06_DEPENDENCY_MATRIX.md` row "A-06-4".
- **Current status:** PENDING.
- **Problem requiring a decision:** Whether destination content should keep
  using the existing `Destination` fields, activate the existing `apps/cms`
  (currently used for travel guides only), or use an external CMS. WP06.7
  (package/destination content and SEO) depends on this.
- **Current implemented behavior:** `apps/cms` exists with `BlogCategory`,
  `Tag`, and guide models, and is routed under `guides/`. Destination content
  uses existing `Destination`, `Attraction` and `DestinationCategory` fields.
  No page builder, media library or second content app exists.
- **Available options:**
  1. Reuse existing `Destination` fields (no new model).
  2. Activate `apps/cms` for destination content (extend the existing CMS).
  3. Use an external CMS.
- **Recommended option:** Option 1 (reuse existing `Destination` fields) until
  a content bottleneck is proven. Reason: it avoids a parallel content model,
  matches the documented "must reuse" rule, and keeps migrations and
  maintenance small. FAQs and CMS-managed content stay deferred.
- **Consequences and risks:** Option 2 adds a content model and admin surface
  that must be maintained and translated. Option 3 adds an external dependency
  and sync complexity. Option 1 limits editorial flexibility.
- **Dependencies:** Blocks WP06.7 (FAQs, CMS-managed content). Does not block
  SEO verification work that reuses existing models.
- **Explicit owner approval required:** Yes.

### 2.4 A-06-5 — Loyalty/referral financial implications

- **Decision ID:** A-06-5
- **Exact original reference:** `docs/PHASE_06_OWNER_DECISIONS.md` §1 and §2 "A-06-5"; `docs/PHASE_06_PLAN.md` §12 "WP06.8"; `docs/PHASE_06_DEPENDENCY_MATRIX.md` row "A-06-5".
- **Current status:** PENDING.
- **Problem requiring a decision:** Whether to introduce a loyalty/referral
  programme, and on what financial basis (points liability, redemption
  accounting, referral attribution). WP06.8 is blocked until finance approves.
- **Current implemented behavior:** A `loyalty_points` field exists on the
  customer profile (`apps/accounts/models.py`), but no ledger, redemption,
  expiration or referral logic exists. It is display-only storage with no
  accounting.
- **Available options:**
  1. Approve a loyalty/referral programme with a defined points liability,
     redemption and expiration policy.
  2. Defer the programme (keep the field display-only, no ledger).
- **Recommended option:** Option 2 (defer) until finance approves the
  liability and accounting rules. Reason: a loyalty ledger without approved
  accounting creates an uncontrolled financial obligation; the agency credit
  ledger pattern can be reused later.
- **Consequences and risks:** Option 1 requires append-only ledger design,
  concurrency control, and financial reporting. Option 2 leaves the existing
  `loyalty_points` field unused but harmless.
- **Dependencies:** Blocks WP06.8. Depends on finance/pricing approval.
- **Explicit owner approval required:** Yes.

### 2.5 OD-03 — Requested-room handling policy

- **Decision ID:** OD-03
- **Exact original reference:** `docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md` §4 (row and detail); `docs/WP06_2A_OWNER_DECISIONS_REQUIRED.md` (OD-03, OD-09, OD-12, OD-13 merged); `docs/WP06_2A_FINAL_DEPENDENCY_SEQUENCE.md` (PRE-2A-03).
- **Current status:** PENDING.
- **Problem requiring a decision:** How package discovery should handle a
  requested room count that does not match the package's fixed party profile.
  The policy must be honest: rooms input must not be silently ignored.
- **Current implemented behavior:** `capacity_for_mix` in
  `apps/packages/services.py` derives rooms from the first component's
  `rooms_for(adults, children)` when `rooms` is not supplied, or uses the
  supplied `rooms`. `QuoteRequest` has no `rooms` field today. `PRE-2A-03`
  would add it as nullable if approved.
- **Available options (consolidated policy):**
  1. Persist requested rooms end-to-end and price arbitrary room counts
     (implies package variants and pricing changes).
  2. Use rooms as a discovery eligibility constraint; exclude unmatched parties
     and offer a quote CTA; persist `QuoteRequest.rooms` as nullable; no
     booking/price/reservation schema change in WP06.2a.
  3. Remove rooms from package discovery.
- **Recommended option:** Option 2. Reason: it respects A-06-9 (fixed party
  profile) without inventing variants, and keeps the request honest via a
  quote fallback. Option 1 is a separate, separately approved work package
  (OD-14 / FUTURE-2A-03).
- **Consequences and risks:** Option 2 excludes some parties from instant
  discovery but offers a quote path. Option 1 requires schema and pricing
  changes not authorized now. Option 3 removes a required input (A-06-9).
- **Dependencies:** Depends on A-06-9 (approved) and PRE-2A-03. Blocks
  PRE-2A-03 and WP06.2A-DISC if rooms are in scope. Related to OD-14.
- **Explicit owner approval required:** Yes.

### 2.6 OD-07 — Package-owned allotment in discovery capacity

- **Decision ID:** OD-07
- **Exact original reference:** `docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md` §4 (row); `docs/WP06_2A_FINAL_DEPENDENCY_SEQUENCE.md` (PRE-2A-02).
- **Current status:** PENDING.
- **Problem requiring a decision:** Whether package discovery capacity should
  include the owning package version's remaining allotment (rooms held back for
  that package) in addition to the general pool.
- **Current implemented behavior:** `sellable_rooms` in `apps/inventory/services.py`
  supports an `owner_package_version` parameter that adds the owner's remaining
  allotment. However, `package_capacity` and `capacity_for_mix` in
  `apps/packages/services.py` do not pass `owner_package_version=version`, so
  only the general pool is counted today. Package-owned allotment is therefore
  not included in B2C discovery capacity.
- **Available options:**
  1. Include the owning package version's remaining allotment in capacity.
  2. Exclude it (general pool only).
- **Recommended option:** Option 1. Reason: it reflects inventory actually held
  for that package and avoids under-reporting capacity; the code path already
  exists and only needs the parameter wired after approval.
- **Consequences and risks:** Option 1 increases reported capacity for packages
  with held allotments. Option 2 is more conservative but may understate
  availability. Either way, the allotment must not be double-counted (T-04).
- **Dependencies:** Depends on PRE-2A-02. Paired with OD-08. Blocks
  PRE-2A-02 and WP06.2A-BULK.
- **Explicit owner approval required:** Yes.

### 2.7 OD-08 — Agency-owned allotment in B2C discovery

- **Decision ID:** OD-08
- **Exact original reference:** `docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md` §4 (row); `docs/WP06_2A_FINAL_DEPENDENCY_SEQUENCE.md` (PRE-2A-02).
- **Current status:** PENDING.
- **Problem requiring a decision:** Whether B2C discovery may show capacity
  drawn from agency (B2B) allotments.
- **Current implemented behavior:** `sellable_rooms` supports an
  `owner_agency` parameter, but B2C discovery does not pass it. Agency allotment
  is therefore not visible in B2C today.
- **Available options:**
  1. Show agency allotment in B2C discovery.
  2. Do not show it (B2C sees general pool plus package-owned only).
- **Recommended option:** Option 2 (No). Reason: B2C must not consume
  inventory held for resellers; A-06-14 keeps supplier/agency records internal
  and out of customer-facing availability.
- **Consequences and risks:** Option 1 would blur B2B/B2C inventory boundaries
  and could oversell reseller stock. Option 2 keeps the channels separate.
- **Dependencies:** Depends on OD-07 and PRE-2A-02. Blocks PRE-2A-02.
- **Explicit owner approval required:** Yes.

### 2.8 OD-11 — A-06-11 implementation timing and gate

- **Decision ID:** OD-11
- **Exact original reference:** `docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md` §4 (row and detail); `docs/PHASE_06_OWNER_DECISIONS.md` §1 (A-06-11 approved).
- **Current status:** PENDING (timing/gate only). A-06-11 itself is already
  approved for future scope; this decision is about when and how to implement it.
- **Problem requiring a decision:** Whether the approved booking-eligibility
  controls (sales window, cutoff, minimum notice, maximum party, stop-new-booking)
  are implemented before WP06.2a or as a separate future work package with its
  own gate.
- **Current implemented behavior:** None of the A-06-11 controls are implemented.
  No sales-window, cutoff, minimum-notice, maximum-party or stop-new-booking
  logic exists in the booking or package services.
- **Available options:**
  1. Implement A-06-11 controls before WP06.2a.
  2. Implement them as a separate future work package (FUTURE-2A-01) with its
     own gate, after WP06.2a.
- **Recommended option:** Option 2. Reason: keeps WP06.2a focused on discovery,
  avoids coupling eligibility controls to discovery delivery, and matches the
  documented boundary that WP06.2a must not implement A-06-11 controls.
- **Consequences and risks:** Option 1 delays WP06.2a and mixes two work
  packages. Option 2 defers controls but keeps scope clean.
- **Dependencies:** Depends on A-06-11 (approved). Does not block WP06.2a.
- **Explicit owner approval required:** Yes.

### 2.9 OD-14 — Package variants for arbitrary room counts

- **Decision ID:** OD-14
- **Exact original reference:** `docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md` §4 (row); `docs/WP06_2A_FINAL_DEPENDENCY_SEQUENCE.md` (FUTURE-2A-03).
- **Current status:** PENDING.
- **Problem requiring a decision:** Whether to open package variants that can
  price arbitrary room counts, beyond the fixed party profile approved under
  A-06-9.
- **Current implemented behavior:** Packages use a fixed party profile
  (`party_pax`, `party_rooms` on `PackageVersion`). `capacity_for_mix` supports
  a requested party but does not create or price variants. No variant product
  exists.
- **Available options:**
  1. Open package variants for arbitrary room counts.
  2. Do not open them in WP06.2a; keep as a separate, separately approved work
     package if ever needed.
- **Recommended option:** Option 2. Reason: A-06-9 approved a fixed party
  profile; variants imply schema, pricing and reservation changes that are out
  of scope and need their own authorization.
- **Consequences and risks:** Option 1 expands scope significantly and risks
  breaking the fixed-profile invariant. Option 2 keeps the model simple.
- **Dependencies:** Depends on OD-03. Blocks FUTURE-2A-03. Does not block
  WP06.2a if Option 2 is chosen.
- **Explicit owner approval required:** Yes.

### 2.10 OD-15 — Component-less package display

- **Decision ID:** OD-15
- **Exact original reference:** `docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md` §4 (row and detail); `docs/WP06_2A_FINAL_RECONCILIATION_REPORT.md` context.
- **Current status:** PENDING.
- **Problem requiring a decision:** How a published package with no hotel
  components should appear in accommodation discovery (seat-only packages).
- **Current implemented behavior:** `package_capacity` treats a package with no
  hotel components as seat-only (`room_parties = seat_parties`). Such packages
  currently report seat capacity with no accommodation binding.
- **Available options:**
  1. Exclude component-less packages from accommodation discovery by default.
  2. Label them "seat-only" or "accommodation to be confirmed" and include them.
- **Recommended option:** Option 1 (exclude by default), with Option 2 only if
  the owner explicitly approves the label. Reason: avoids misrepresenting an
  accommodation state that is not confirmed.
- **Consequences and risks:** Option 2 requires a clear, translated label and
  risks customer confusion. Option 1 reduces the number of discoverable
  packages.
- **Dependencies:** Depends on Q-2A-05 (technical investigation) and
  WP06.2A-DISC. Blocks G2 until resolved or explicitly deferred.
- **Explicit owner approval required:** Yes.

### 2.11 OD-16 — Candidate-set semantics for availability filtering

- **Decision ID:** OD-16
- **Exact original reference:** `docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md` §4 (row and detail).
- **Current status:** PENDING.
- **Problem requiring a decision:** Whether availability filtering must return
  an exact count or may use a bounded (first-page) candidate set.
- **Current implemented behavior:** No bounded candidate set exists. Discovery
  is not yet implemented, so no approximation is in use.
- **Available options:**
  1. Require exact counts whenever availability filtering is in scope.
  2. Allow a bounded/first-page result set as an approved degradation.
- **Recommended option:** Option 1 (exact counts). Reason: an unapproved
  approximation must not be presented as an exact count; correctness of
  availability is a trust requirement for a booking product.
- **Consequences and risks:** Option 1 may cost more queries (see OD-17).
  Option 2 is cheaper but can mislead users about availability.
- **Dependencies:** Depends on Q-2A-08 and technical evidence T-01, T-02.
  Blocks G2 until resolved or explicitly deferred.
- **Explicit owner approval required:** Yes.

### 2.12 OD-17 — Query budget above the baseline of 12

- **Decision ID:** OD-17
- **Exact original reference:** `docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md` §4 (row and detail).
- **Current status:** PENDING.
- **Problem requiring a decision:** Whether the approved query budget of 12 may
  be exceeded, and by how much.
- **Current implemented behavior:** The baseline query budget of 12 is the
  approved target. No increase has been approved. T-01 (measured query count)
  is separate from the budget approval.
- **Available options:**
  1. Keep the budget at 12 (no increase).
  2. Approve a specific higher number.
- **Recommended option:** Option 1 (keep at 12) unless measurement shows a
  need; any increase must be an explicitly approved number, not inferred from
  performance evidence. Reason: budget approval is distinct from performance
  evidence; coupling them risks silent regressions.
- **Consequences and risks:** Option 2 requires a documented, approved number
  before any code change. Option 1 may constrain discovery features.
- **Dependencies:** Depends on Q-2A-10 and technical evidence T-01. Blocks G2
  until resolved or explicitly deferred.
- **Explicit owner approval required:** Yes.

---

## 3. Dependencies between pending decisions

| Decision | Depends on | Blocks |
|---|---|---|
| A-06-2 | None (standalone) | WP06.2a map view (if retained); WP06.6 meeting-point map |
| A-06-3 | A-06-13 (approved) | WP06.3; WP06.2b |
| A-06-4 | None (standalone) | WP06.7 (FAQs, CMS-managed content) |
| A-06-5 | Finance/pricing approval | WP06.8 |
| OD-03 | A-06-9 (approved); PRE-2A-03 | PRE-2A-03; WP06.2A-DISC (if rooms in scope); OD-14 |
| OD-07 | PRE-2A-02 | PRE-2A-02; WP06.2A-BULK; WP06.2A-DISC |
| OD-08 | OD-07; PRE-2A-02 | PRE-2A-02 |
| OD-11 | A-06-11 (approved) | FUTURE-2A-01 (separate gate) |
| OD-14 | OD-03 | FUTURE-2A-03 |
| OD-15 | Q-2A-05; WP06.2A-DISC | G2 |
| OD-16 | Q-2A-08; T-01; T-02 | G2 |
| OD-17 | Q-2A-10; T-01 | G2 |

Prerequisite status update (for context):

- PRE-2A-01: implemented and verified (HEAD `248cd20`).
- PRE-2A-04: implemented (`ec3d346`).
- PRE-2A-02: pending OD-07, OD-08.
- PRE-2A-03: pending OD-03.
- PRE-2A-05: reclassified prerequisite; no owner decision; documentation
  correction only.

---

## 4. Prioritized decision sequence

Recommended order for owner review (audit recommendation only, not
authorization):

1. **OD-03** (requested-room handling) — unblocks PRE-2A-03 and keeps rooms
   honest; depends only on the already-approved A-06-9.
2. **OD-07** and **OD-08** together (allotment in discovery) — unblocks
   PRE-2A-02; OD-08 depends on OD-07.
3. **OD-14** (package variants) — depends on OD-03; can be resolved as a
   simple "defer" to keep scope small.
4. **OD-15**, **OD-16**, **OD-17** (discovery semantics and query budget) —
   required for G2; depend on technical evidence T-01/T-02.
5. **OD-11** (A-06-11 timing) — can be resolved as "separate future gate"
   without blocking WP06.2a.
6. **A-06-3** (review policy) — unblocks WP06.3 and WP06.2b; independent
   of WP06.2a discovery.
7. **A-06-2** (map provider) — only needed if a map view is retained.
8. **A-06-4** (CMS) — only needed for WP06.7 content work.
9. **A-06-5** (loyalty finance) — only needed for WP06.8; depends on
   finance approval.

Items 1–5 are on the critical path to G2 (WP06.2a gate). Items 6–9 are
independent and can be decided in parallel or deferred.

---

## 5. Explicit statement

No implementation is authorized by this pack. Each pending decision above
requires an explicit owner approval before any code, migration, setting, test
or documentation change is made. PRE-2A-01, PRE-2A-04 and all previously
approved decisions remain as recorded. This pack stops here and waits for
owner review.
