# PRE-2A-02 and PRE-2A-03 — Implementation Readiness Audit

**Document:** `docs/PRE_2A_02_PRE_2A_03_IMPLEMENTATION_READINESS_AUDIT.md`
**Audit date:** 2026-12-14
**Project:** Atlas Travel Marketplace
**Repository:** `mahbur-dev/Atlas_Travel`
**Branch:** `freebuff/ece2a8e4f2c60ec51861a15a`
**HEAD:** `248cd201638d0b2948d155e95dfe7d9f4a327251`
**Status:** AUDIT AND PLANNING ONLY — NO IMPLEMENTATION AUTHORIZED
**Scope:** PRE-2A-02 (B2C discovery capacity reconciliation) and PRE-2A-03 (requested-room handling)

---

## 1. Repository baseline verification

| Item | Result |
|---|---|
| Workspace path | `/workspace/chats/ece2a8e4f2c60ec51861a15a` |
| Branch | `freebuff/ece2a8e4f2c60ec51861a15a` |
| HEAD | `248cd201638d0b2948d155e95dfe7d9f4a327251` |
| Working tree | Modified tracked file: `docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md`; untracked delivery files and four `.jpg` source images (pre-existing, not from this audit) |
| Remote origin | `https://github.com/mahbur-dev/Atlas_Travel.git` |
| Remote feature HEAD | `248cd201638d0b2948d155e95dfe7d9f4a327251` (equal to local HEAD) |
| Remote `main` | `90e8abc0de2143aa0abd5c8c6e6bacdf533d14d3` (unchanged) |

No reset, checkout, stash, clean, amend or state change was performed by this audit.

### 1.1 Owner-decision documents verified

| Document | Status |
|---|---|
| `docs/PHASE_2_OWNER_DECISION_APPROVAL_RECORD.md` | Present; records OD-03 Option 2, OD-07 Option 1, OD-08 Option 2 as OWNER APPROVED on 2026-12-14 |
| `docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md` | Present; OD-03, OD-07 and OD-08 marked APPROVED 2026-12-14; OD-11, OD-14, OD-15, OD-16, OD-17 still PENDING |
| `docs/PHASE_2_OWNER_DECISION_PACK.md` | Present; updated to note OD-03, OD-07, OD-08 approved; remaining pending listed |

### 1.2 PRE-2A-01 status

PRE-2A-01 is implemented and verified at the current baseline. Evidence:

- `tests/test_on_request_gate.py` exists (23 tests referenced in prior QA).
- `apps/packages/models.py` defines `Departure.is_bookable` (line 713) returning instantly-bookable status.
- `apps/packages/api_serializers.py` exposes `is_bookable` (line 74).
- `apps/packages/views.py` line 196 uses `available=bool(selected_departure.is_bookable)`.
- `apps/bookings/services.py` rejects `ON_REQUEST` departures before any hold or reservation.
- `apps/packages/api_views.py` raises `DepartureOnRequest` for `ON_REQUEST` in the price API.
- Prior QA: 759 tests passed, 65 skipped, 0 failed at HEAD `248cd20`.

The historical commit SHAs referenced in older docs (`ec3d346` for PRE-2A-04) are not present as objects in this repository. Their implementation status was therefore verified from the actual codebase instead of from git ancestry.

### 1.3 PRE-2A-04 status

Implemented in the current codebase (commit ancestry not verifiable in this branch):

- `apps/core/business_time.py` defines `BUSINESS_TIME_ZONE = "Asia/Dhaka"` and business-date helpers.
- `tests/test_business_time.py` exists and references PRE-2A-04 (OD-04 / OD-05).
- `apps/packages/services.py` `departure_queryset` and `package_capacity` use `business_today()`.

### 1.4 PRE-2A-05 status

Reclassified prerequisite (no owner decision). API contract documentation lives in `docs/API_CONTRACTS.md` and `docs/API_CONTRACT_RECONCILIATION.md`. Status unchanged by this audit.

---

## 2. Verified owner decisions in scope

| Decision | Approved option | Binding policy summary |
|---|---|---|
| OD-03 | Option 2 | Requested rooms are a discovery eligibility constraint; unmatched parties excluded with a quote/enquiry fallback; `QuoteRequest.rooms` may be added as nullable under PRE-2A-03; no booking/price/reservation schema change; no arbitrary room pricing or variants |
| OD-07 | Option 1 | B2C discovery capacity must include the owning package version's remaining package-owned allotment via the existing `sellable_rooms` owner-package capability, passing the correct `owner_package_version`; no double-counting; inventory ownership preserved |
| OD-08 | Option 2 | Agency-owned allotment must NOT be included in B2C discovery; B2C uses general pool plus approved package-owned allotment only; B2B/B2C separation preserved |

These decisions are binding and are not reinterpreted by this audit.

---

## 3. PRE-2A-02 findings — package-owned allotment in discovery capacity

### 3.1 Current behavior and source locations

**`apps/inventory/services.py` — `sellable_rooms` (lines 88-131)**

- Signature: `sellable_rooms(room_type_id, stay_date, *, as_of=None, owner_package_version=None, owner_agency=None)`.
- General pool = `total - blocked - active_reservations - held_out` (clamped at 0). `_held_out` (lines 58-62) sums `(rooms - consumed - released)` over **all** `RoomAllotmentNight` rows with `status=HELD` for that room type and stay date, regardless of owner.
- When `owner_package_version` or `owner_agency` is provided, `owner_remaining` is summed from that owner's own `HELD` allotment nights and added to `general`.
- Therefore package-owned rooms are subtracted from the general pool (via `_held_out`) and added back only when the caller passes `owner_package_version`. Agency-owned rooms are subtracted from the general pool and never added back in B2C (because B2C never passes `owner_agency`).

**`apps/packages/services.py` — `package_capacity` (lines 130-176)**

- Calls `sellable_rooms(component.room_type_id, stay_date, as_of=as_of)` with **no** `owner_package_version`. Package-owned allotment is therefore excluded from B2C discovery capacity today. This matches GAP-2A-10.
- `package_capacity` is defined but has no call site in application code (search across `apps/`, `templates/` returned none). It is referenced only in documentation.

**`apps/packages/services.py` — `capacity_for_mix` (lines 178-215)**

- Calls `sellable_rooms(component.room_type_id, stay_date, as_of=as_of)` with **no** `owner_package_version`. Same exclusion.
- This is the function actually used by B2C/API/booking paths.

### 3.2 Call sites that must pass `owner_package_version`

| File and symbol | Current call | Required change |
|---|---|---|
| `apps/packages/services.py:package_capacity` (lines 150-156) | `sellable_rooms(component.room_type_id, stay_date, as_of=as_of)` | Add `owner_package_version=version` |
| `apps/packages/services.py:capacity_for_mix` (lines 195-198) | `sellable_rooms(component.room_type_id, stay_date, as_of=as_of)` | Add `owner_package_version=version` |
| `apps/packages/api_views.py:PackageAvailabilityAPIView` (lines 129-131, 196-197) | calls `capacity_for_mix(version, ...)` | No direct change; flows through `capacity_for_mix` |
| `apps/packages/views.py` (lines 163-165) | calls `capacity_for_mix(version, ...)` | No direct change |
| `apps/bookings/services.py` (line 323) | calls `capacity_for_mix(version, ...)` | No direct change; booking capacity check should reflect package-owned allotment |

### 3.3 Package-owned vs general inventory overlap

- General pool subtracts `_held_out`, which includes package-owned held nights. So package allotment rooms are removed from the general pool.
- When `owner_package_version` is passed, those same rooms are added back through `owner_remaining`.
- Net effect after the fix: package-owned allotment counted exactly once. No overlap, provided the allotment row's `package_version` equals the version passed.
- Risk: if a caller passes the wrong version (e.g. a non-current version or None), the allotment would be either missing or attributed to the wrong package. The fix must pass the published version actually being discovered, which is `version` in both functions.

### 3.4 Agency-owned inventory filtering

- `sellable_rooms` never adds agency remaining unless `owner_agency` is passed.
- B2C discovery does not pass `owner_agency` anywhere today. Agency allotment rooms stay subtracted from the general pool and are not added back. This already matches OD-08.
- No code change is required for exclusion; the audit requirement is to ensure the fix for OD-07 does not accidentally pass `owner_agency`. It must not.

### 3.5 Can the approved policy be implemented without changing inventory ownership semantics?

Yes. The ownership model (`AllotmentOwner.PACKAGE` / `AllotmentOwner.AGENCY`, exclusive owner check constraints, unique together on `(room_type, stay_date, owner_type, agency, package_version)`) already supports per-owner allotments. Only the read-side capacity calculation needs the owner parameter wired. No model or ownership rule changes are required.

### 3.6 Model or migration needed?

No. `RoomAllotmentNight.package_version` foreign key already exists (migration `0001_initial`). No migration is required for PRE-2A-02.

### 3.7 Race conditions, stale capacity, double counting, cross-tenant leakage

| Risk | Assessment |
|---|---|
| Stale read capacity | `sellable_rooms` reads without locks (by design, read path). Acceptable; reservations re-check under locks in `reserve_rooms`. No change needed. |
| Double counting | Prevented by `_held_out` subtracting all owners before adding the caller's own. Must verify with T-04 (bulk arithmetic test). NOT VERIFIED in this audit. |
| Cross-tenant leakage | Agency allotment is filtered by `agency=owner_agency`. Package allotment by `package_version`. No tenant scoping beyond that; agency code is trusted from membership. Out of PRE-2A-02 scope. |
| Wrong version attribution | If `version` passed is not the allotment owner, allotment missed. Must pass the published current version. Verified as the value used in both functions. |
| `package_capacity` dead code | Updating it keeps behavior consistent if it is ever called or tested. Low risk. |

### 3.8 Compatibility risks for agency/B2B discovery

- `capacity_for_mix` is also called from `apps/bookings/services.py` for instant booking capacity checks, and from `apps/packages/views.py` for the detail page. Passing `owner_package_version=version` there means an instant booking attempt for a package with its own allotment will see those rooms. This is intended (OD-07) and consistent with reservation, which already consumes the allotment via `_find_allotment` when `owner_package_version` is passed. However, the booking path currently calls `capacity_for_mix` **without** `owner_package_version`, so capacity and reservation could already disagree today. The fix aligns them.
- B2B agency bookings pass `agency` to `create_package_booking` but `capacity_for_mix` does not receive an agency owner. That is unchanged by this audit; agency-owned allotment remains excluded from B2C. If B2B discovery should see agency allotment, that is a separate decision (OD-08 scope boundary) and not authorized here.

### 3.9 Existing tests covering these behaviors

| Test | Coverage |
|---|---|
| `tests/test_inventory.py::test_allotment_rooms_are_hidden_from_the_general_pool` | Verifies agency allotment subtracted from general pool |
| `tests/test_inventory.py` (other allotment tests) | Series generation idempotency |
| `tests/test_pricing.py` | `capacity_for_mix` basic sellable passengers (line 203 asserts 12) |
| `tests/test_business_time.py` | `capacity_for_mix` with business date |
| `tests/test_query_budgets.py` | Query-count budgets for public pages |

Missing test cases (to be added in a future authorized implementation):

- Package-owned allotment included in `package_capacity` / `capacity_for_mix` when `owner_package_version` is passed.
- Package-owned allotment counted exactly once (no double count) — T-04.
- Agency-owned allotment excluded from B2C capacity.
- `capacity_for_mix` and `package_capacity` agree on the same fixtures (Q-2A-18).

---

## 4. PRE-2A-03 findings — requested-room handling

### 4.1 Current interpretation of requested rooms

- Package discovery does not accept a `rooms` input today. `search_packages` has no rooms parameter. The package detail availability API (`PackageAvailabilityAPIView`) accepts `date`, `adults`, `children` but not `rooms`.
- `capacity_for_mix` accepts an optional `rooms` parameter (line 178) and defaults it to `first_component.room_type.rooms_for(adults, children)` when not supplied (lines 186-190), or `version.party_rooms` for seat-only packages.
- The quote request form (`templates/quotes/request.html`) collects adults and children only; no rooms field. `QuoteRequest` has no `rooms` field.
- The package detail page shows the fixed party profile (`party_adults`, `party_children`, `party_rooms`) but does not let the customer request a different room count.

### 4.2 Where room counts are derived or defaulted

| Location | Behavior |
|---|---|
| `apps/packages/services.py:capacity_for_mix` (lines 186-190) | Derives `rooms` from `first_component.room_type.rooms_for(adults, children)` when `rooms is None` |
| `apps/packages/services.py:capacity_for_mix` (lines 190) | Falls back to `version.party_rooms` when no hotel components |
| `apps/packages/services.py:package_capacity` | Uses `version.party_rooms` (fixed profile) |
| `apps/bookings/services.py:book_package` | Does not take a rooms input; adults/children only; rooms derived downstream |

### 4.3 Can discovery distinguish requested-room eligibility from package capacity?

Not yet implemented. OD-03 requires that a package is discoverable for a request only when the requested party (including rooms) can be represented by whole package parties. Today `capacity_for_mix` computes `parties = available // rooms` for the requested room count, but does not exclude packages whose fixed profile cannot represent the requested rooms. No eligibility gate exists. This must be added in WP06.2A-DISC, gated on OD-03.

### 4.4 How unmatched parties should be excluded

- OD-03 Option 2: exclude the package from matching results for that request and offer a quote/enquiry CTA (using `quote_request_url` from `apps/quotes/services.py`, already used by the `ON_REQUEST` rejection path).
- No silent inclusion. If the policy is not approved, the rooms control must be absent or explicitly disabled.

### 4.5 Quote/enquiry fallback without misleading users

- The existing quote request route (`quotes:request`) and `quote_request_url(package=...)` already provide the fallback. The unmatched party is routed there with the package context.
- The quote request must not imply the package matches; it is an enquiry.

### 4.6 Is `QuoteRequest.rooms` required, and exact nullable field design?

Required by OD-03 (persist the request so it is not lost). Exact proposed design:

- Model: `QuoteRequest.rooms = models.PositiveSmallIntegerField(null=True, blank=True)` (nullable, no default, blank allowed).
- Rationale: nullable so existing rows and requests without a room value remain valid; `PositiveSmallIntegerField` matches `adults`/`children` field style; max 99 is sufficient for a travel party.
- Location: `apps/quotes/models.py`, added to `QuoteRequest`.
- Service: `create_request` reads `data.get("rooms")` and passes it. Existing rows default to NULL.

### 4.7 Migration and backward compatibility

- A new migration is required (e.g. `0003_quoterequest_rooms`).
- The field is nullable, so existing rows remain valid with NULL. No data backfill needed.
- The API serializer must accept `rooms` as optional and return it. Additive and backward compatible.

### 4.8 API request/response contract adjustments

| Location | Change |
|---|---|
| `apps/quotes/api_serializers.py:QuoteRequestCreateSerializer` | Add `rooms = serializers.IntegerField(min_value=1, max_value=99, required=False, allow_null=True)` |
| `apps/quotes/api_serializers.py:QuoteRequestSerializer` | Add `"rooms"` to `fields` |
| `apps/quotes/views.py:quote_request` | Read `rooms` from POST and include in `data` |
| `apps/quotes/api_views.py:QuoteRequestCreateAPIView` | Pass `rooms` through to `create_request` |
| `apps/quotes/services.py:create_request` | Read `data.get("rooms")` and set on `QuoteRequest` |
| `templates/quotes/request.html` | Add a rooms input (optional, consistent with adults/children) |

### 4.9 Existing booking and pricing behavior

Unchanged. Booking creation (`create_package_booking`) does not take a rooms input; rooms are derived from the party mix via `capacity_for_mix` and the room type's `rooms_for`. No booking, price, reservation or package-variant schema change is authorized by OD-03. PRE-2A-03 must not touch booking or pricing.

### 4.10 Validation and regression tests needed

- Quote request creation with and without `rooms` succeeds.
- Existing quote requests with NULL `rooms` remain valid and serializable.
- `create_request` idempotency still works with `rooms`.
- Capacity eligibility excludes unmatched room configurations (once discovery is implemented).
- No booking or pricing contract change (regression: `test_pricing`, `test_api_quotes`, `test_api_bookings`).

---

## 5. Cross-work-package dependency reconciliation

| Dependency | Classification | Reason |
|---|---|---|
| PRE-2A-02 ↔ OD-07 | Blocking (owner decision) | OD-07 approved 2026-12-14; satisfies the owner-decision gate for PRE-2A-02 |
| PRE-2A-02 ↔ OD-08 | Blocking (owner decision) | OD-08 approved 2026-12-14 |
| PRE-2A-02 ↔ PRE-2A-03 | Can run in parallel | Independent code paths (inventory capacity vs. quote rooms). Dependency sequence lists them as parallel after their decisions |
| PRE-2A-02 ↔ PRE-2A-01 | Can run in parallel | Disjoint: PRE-2A-01 rejects departure status before capacity is computed; PRE-2A-02 changes what capacity counts |
| PRE-2A-02 ↔ PRE-2A-04 | Can run in parallel | PRE-2A-04 touches date arguments only; no collision |
| PRE-2A-02 ↔ T-04 | Required before acceptance | T-04 verifies allotment inclusion without double counting. Not yet produced (NOT VERIFIED) |
| PRE-2A-03 ↔ OD-03 | Blocking (owner decision) | OD-03 approved 2026-12-14 |
| PRE-2A-03 ↔ A-06-9 | Required (approved) | A-06-9 approved 2026-12-05; defines discovery inputs including rooms |
| PRE-2A-03 ↔ OD-14 | Can be deferred | OD-14 (package variants for arbitrary rooms) remains PENDING. PRE-2A-03 must not implement variants; OD-14 is a separate future gate |
| PRE-2A-03 ↔ PRE-2A-05 | Can run in parallel | PRE-2A-05 is documentation/contract reconciliation; no code collision |
| PRE-2A-02/03 ↔ WP06.2a discovery | Blocks WP06.2A-DISC | Discovery depends on capacity semantics and rooms policy being settled |
| PRE-2A-02 ↔ WP06.2A-BULK | Blocks WP06.2A-BULK | Bulk availability helper depends on settled capacity semantics |
| OD-11 (A-06-11 timing) | Not applicable to PRE-2A-02/03 | Separate future gate (FUTURE-2A-01); must not be pulled into these scopes |
| OD-15, OD-16, OD-17 | Required before acceptance (G2) | Discovery semantics and query budget; not blocking PRE-2A-02/03 implementation, but required for G2 |
| A-06-11 | Not applicable | Already approved for future scope; not implemented in PRE-2A-02/03 |

---

## 6. Implementation plan proposals

### 6.1 PRE-2A-02 plan

**Expected files/symbols to change:**

| File | Symbol | Change |
|---|---|---|
| `apps/packages/services.py` | `package_capacity` (line 130) | Pass `owner_package_version=version` to `sellable_rooms` |
| `apps/packages/services.py` | `capacity_for_mix` (line 178) | Pass `owner_package_version=version` to `sellable_rooms` |

**Expected behavior changes:**

- B2C discovery and booking capacity checks include the owning package version's remaining package-owned allotment.
- Agency-owned allotment remains excluded (no `owner_agency` passed).
- No double counting: general pool already subtracts all owners' held rooms.

**Migrations:** None.

**Test cases and regression suites:**

- Existing: `tests/test_inventory.py`, `tests/test_pricing.py`, `tests/test_business_time.py`, `tests/test_query_budgets.py`.
- New (to be added only under implementation authorization): package-owned allotment included once; agency excluded; no double count; B2B not regressed.

**Inventory ownership and double-counting safeguards:**

- Verify T-04 (bulk arithmetic) before acceptance.
- Pass only the published current version as owner.
- Never pass `owner_agency` in B2C paths.

**API and UI impact:** Higher reported capacity for packages with held allotments. No schema or contract change. Query count unchanged (same `sellable_rooms` calls).

**Rollback:** Revert the two `owner_package_version` arguments. No migration to roll back.

**Acceptance criteria:**

1. `package_capacity` and `capacity_for_mix` pass `owner_package_version=version`.
2. Package-owned remaining allotment included exactly once (T-04 evidence).
3. Agency-owned allotment excluded from B2C.
4. No double counting.
5. Reservations and releases unchanged.
6. Existing inventory, booking, pricing and query-budget tests pass.

### 6.2 PRE-2A-03 plan

**Expected files/symbols to change:**

| File | Symbol | Change |
|---|---|---|
| `apps/quotes/models.py` | `QuoteRequest` | Add `rooms = PositiveSmallIntegerField(null=True, blank=True)` |
| `apps/quotes/migrations/` | new migration | Add nullable `rooms` column |
| `apps/quotes/services.py` | `create_request` | Read `data.get("rooms")` and persist |
| `apps/quotes/api_serializers.py` | `QuoteRequestCreateSerializer`, `QuoteRequestSerializer` | Add `rooms` field and to `fields` |
| `apps/quotes/api_views.py` | `QuoteRequestCreateAPIView` | Pass `rooms` through |
| `apps/quotes/views.py` | `quote_request` | Read `rooms` from POST into `data` |
| `templates/quotes/request.html` | form | Add rooms input |

**Whether `QuoteRequest.rooms` is necessary:** Yes, per OD-03 (persist the request so it is not lost). Nullable.

**Exact proposed field type, nullability, default, validation:**

- Type: `PositiveSmallIntegerField`
- Nullability: `null=True, blank=True`
- Default: none (NULL)
- Validation: `min_value=1, max_value=99` in serializer; model allows NULL.

**Migration and backward-compatibility strategy:**

- One additive migration adding a nullable column. Existing rows receive NULL. No data backfill. Reversible.

**Discovery and quote fallback behavior:**

- Eligibility check (to be implemented in WP06.2A-DISC) excludes packages whose fixed profile cannot represent the requested rooms, offering `quote_request_url(package=...)`.
- Quote request persists `rooms` for designer context.

**API and UI impact:** Additive `rooms` field in request/response. Form gains a rooms input. No breaking change.

**Regression tests:**

- Existing: `tests/test_api_quotes.py`, `tests/test_quote_concurrency.py`.
- New: quote request with/without rooms; NULL rooms remains valid; idempotency with rooms.

**Rollback:** Revert code and migration (migration is reversible, drops column).

**Acceptance criteria:**

1. `QuoteRequest.rooms` nullable field added via migration.
2. Existing rows remain valid (NULL).
3. Quote request form/API accept and persist `rooms`.
4. Quote requests without `rooms` remain valid.
5. No booking, price, reservation or package-variant schema change.
6. Existing quote and booking tests pass.

### 6.3 Sequencing

PRE-2A-02 and PRE-2A-03 can run in parallel (independent code paths). PRE-2A-02 should land before WP06.2A-BULK. PRE-2A-03 should land before WP06.2A-DISC if rooms are in discovery scope. Neither is authorized by this audit.

---

## 7. Test and quality strategy

### Already present

| Test file | Relevant coverage |
|---|---|
| `tests/test_inventory.py` | General pool arithmetic, allotment hidden from general pool, holds, reservations, releases |
| `tests/test_pricing.py` | `capacity_for_mix` basic sellable passengers |
| `tests/test_business_time.py` | `capacity_for_mix` with business date |
| `tests/test_query_budgets.py` | Query-count budgets for public pages (12-query baseline) |
| `tests/test_api_quotes.py` | Quote request API |
| `tests/test_quote_concurrency.py` | Quote concurrency |
| `tests/test_on_request_gate.py` | ON_REQUEST gate (PRE-2A-01) |

### Proposed new tests (future implementation only)

- `sellable_rooms(..., owner_package_version=version)` includes package-owned remaining allotment.
- Package-owned allotment counted exactly once (T-04).
- Agency-owned allotment excluded from B2C capacity.
- `capacity_for_mix` and `package_capacity` agree on same fixtures.
- Quote request creation with and without `rooms`.
- Existing quote requests with NULL `rooms` remain valid and serializable.
- Instant booking on `SCHEDULED` departures still passes after capacity change.
- Query budget remains within 12 for public pages.

---

## 8. Dependency matrix

See section 5.

---

## 9. Migration assessment

| Scope | Migration required? | Details |
|---|---|---|
| PRE-2A-02 | No | Only read-side capacity calculation changes; no model or schema change |
| PRE-2A-03 | Yes | Add nullable `rooms` column to `QuoteRequest`; one additive, reversible migration |

---

## 10. Test coverage gap analysis

| Gap | Status |
|---|---|
| Package-owned allotment in capacity | No test exists (NOT VERIFIED) |
| Agency exclusion from B2C capacity | Only general-pool subtraction tested; no B2C capacity-level test |
| Double-counting (T-04) | Not produced (NOT VERIFIED) |
| Rooms eligibility exclusion | Not implemented; no test |
| `QuoteRequest.rooms` persistence | Field does not exist; no test |

---

## 11. Security and inventory integrity assessment

- Allotment ownership is enforced by database check constraints (`ck_allotment_owner_exclusive`, `ck_series_owner_exclusive`) and a unique constraint on `(room_type, stay_date, owner_type, agency, package_version)`.
- `sellable_rooms` is a read path; reservations re-validate under locks in `reserve_rooms`. No new concurrency risk is introduced by wiring `owner_package_version`.
- Cross-tenant risk: agency allotment is filtered by `agency=owner_agency`. The fix must not pass an agency owner in B2C paths. Package allotment is filtered by `package_version`, which is trusted from the published version. No change to trust boundaries.
- `QuoteRequest.rooms` is a nullable integer with bounded validation; no injection risk beyond existing fields.

---

## 12. Performance and query-budget assessment

- PRE-2A-02 adds no new queries: `sellable_rooms` already queries `RoomAllotmentNight` when an owner is passed; the general path already queries `_held_out` over the same table. Passing `owner_package_version` adds one filtered aggregate on the same table, potentially increasing query count per night.
- OD-17 (query budget) remains PENDING. Any increase must be approved under OD-17 before implementation. The baseline is 12 queries for public list pages.
- T-01 (measured query count) is separate from budget approval and must be produced.
- PRE-2A-03 adds one nullable column to `QuoteRequest`; no query-count impact on public pages.

---

## 13. Risks and unresolved questions

| Risk / question | Status |
|---|---|
| OD-14 (package variants for arbitrary rooms) remains PENDING | Must not be pulled into PRE-2A-03; variants remain a separate gate |
| OD-15, OD-16, OD-17 remain PENDING | Required for G2; not blocking PRE-2A-02/03 implementation |
| T-04 (double-counting evidence) not produced | Required before acceptance of PRE-2A-02 |
| T-03 (party derivation evidence) not produced | Required before acceptance of PRE-2A-03 |
| `package_capacity` is dead code (no call site) | Updating it is low-risk but should be verified; may be removed only under separate authorization |
| Historical commit SHAs (ec3d346, c34df8c) not present in this branch | Implementation status verified from code instead; documentation references may be stale |
| `capacity_for_mix` and `package_capacity` divergence (Q-2A-18) | NOT VERIFIED; must be compared on fixtures |

---

## 14. Separate acceptance criteria

### PRE-2A-02 acceptance criteria

1. `package_capacity` and `capacity_for_mix` pass `owner_package_version=version` to `sellable_rooms`.
2. Package-owned remaining allotment is included exactly once (T-04 evidence).
3. Agency-owned allotment is not included in B2C capacity.
4. No double counting between package-owned and general pool.
5. Inventory reservations, releases and ownership semantics unchanged.
6. B2B/agency behavior not regressed.
7. No migration generated.
8. Existing inventory, booking, pricing and query-budget tests pass.

### PRE-2A-03 acceptance criteria

1. `QuoteRequest.rooms` nullable field added via a reversible migration.
2. Existing rows remain valid (NULL).
3. Quote request form and API accept and persist `rooms`.
4. Quote requests without `rooms` remain valid.
5. No booking, price, reservation or package-variant schema change.
6. Unmatched room configurations are excluded from matching results with a quote fallback (in WP06.2A-DISC, gated on OD-03).
7. Existing quote and booking tests pass.

---

## 15. Final readiness recommendation

| Prerequisite | Readiness |
|---|---|
| PRE-2A-02 | CONDITIONALLY READY — owner decisions OD-07 and OD-08 are approved; implementation requires T-04 evidence and separate implementation authorization |
| PRE-2A-03 | CONDITIONALLY READY — owner decision OD-03 is approved; implementation requires T-03 evidence and a migration; separate implementation authorization required |

Neither prerequisite is authorized for implementation by this audit. WP06.2a remains NOT READY and G2 remains NOT AUTHORIZED.

---

## 16. Final report to owner

- **Verified repository baseline:** branch `freebuff/ece2a8e4f2c60ec51861a15a`, HEAD `248cd201638d0b2948d155e95dfe7d9f4a327251`, remote feature HEAD equal, remote `main` unchanged at `90e8abc0de2143aa0abd5c8c6e6bacdf533d14d3`.
- **Documentation file created:** `docs/PRE_2A_02_PRE_2A_03_IMPLEMENTATION_READINESS_AUDIT.md`.
- **PRE-2A-02 readiness:** CONDITIONALLY READY.
- **PRE-2A-03 readiness:** CONDITIONALLY READY.
- **Migration required:** None for PRE-2A-02; one additive nullable migration for PRE-2A-03 (`QuoteRequest.rooms`).
- **Expected application files to change (future authorized implementation):**
  - PRE-2A-02: `apps/packages/services.py` (`package_capacity`, `capacity_for_mix`).
  - PRE-2A-03: `apps/quotes/models.py`, a new migration under `apps/quotes/migrations/`, `apps/quotes/services.py`, `apps/quotes/api_serializers.py`, `apps/quotes/api_views.py`, `apps/quotes/views.py`, `templates/quotes/request.html`.
- **Important risks and unresolved owner decisions:** OD-14, OD-15, OD-16, OD-17 remain PENDING; T-03 and T-04 not yet produced; Q-2A-18 divergence not verified.
- **Test strategy and expected regression scope:** inventory, pricing, business-time, query-budget, quote API, quote concurrency, booking tests.
- **Confirmation:** No application files were changed. No commit, push, PR, merge or deployment occurred.

**END OF AUDIT — STOP; WAIT FOR OWNER REVIEW AND SEPARATE IMPLEMENTATION AUTHORIZATION.**