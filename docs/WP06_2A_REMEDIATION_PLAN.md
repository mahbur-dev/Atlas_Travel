# WP06.2a Pre-Implementation Remediation Plan

**Status:** Planning and investigation only. No application code, model, API, template, setting, migration or booking behaviour has been changed by this document.

**Reference commit:** `f5022ce`  
**Supersedes readiness context:** `docs/WP06_2A_IMPLEMENTATION_READINESS.md`  
**Work package:** WP06.2a — Package Accommodation Discovery  
**Investigation date:** 2026-12-06

## 1. Purpose

This plan converts the critical findings in the WP06.2a technical specification into verified root causes, remediation options, implementation boundaries and a dependency sequence. It does not authorize WP06.2a or any prerequisite implementation.

## 2. Baseline and verdict summary

| Item | Verified status |
|---|---|
| WP06.1 | Accepted and frozen; not modified by this plan |
| WP06.2a scope | Scope approved, implementation blocked, pending technical investigation |
| G2 implementation gate | Not submitted and not approved |
| Application code changed by this plan | No |
| Database records changed by this plan | No |
| Business-rule changes proposed | None; all proposals are remediation options for owner decision |

Revised readiness verdict: **NOT READY — remediation required before G2.**

## 3. Verification method and evidence limits

| Method | Used |
|---|---|
| Source-code inspection at reference commit | Yes |
| Test-file inspection | Yes |
| Django test execution | No |
| Database query execution | No |
| Production-data inspection | No |
| Browser/runtime inspection | No |

All findings below are code-evidence findings. Any statement about existing bookings is a possibility derived from code that permits that data; an inventory audit query is required before a repair is applied.

## 4. Finding register

| ID | Severity | Layer | Business impact | Classification |
|---|---|---|---|---|
| RC-01 | Critical | Booking creation, payment, admin, discovery | `ON_REQUEST` can be sold as instant | Separate prerequisite work package |
| RC-02 | Critical | Capacity, discovery, booking | Package allotment can be understated | Separate prerequisite work package |
| RC-03 | High | Discovery, quote, booking, pricing | Requested rooms may be lost or unpriceable | Separate prerequisite work package |
| RC-04 | Medium | Discovery, read model, admin | Per-night queries scale with components | WP06.2a implementation scope |
| RC-05 | High | Discovery, booking cutoff, admin dates | Date eligibility depends on UTC | Separate prerequisite work package |
| RC-06 | Medium | API contract, public clients | Documented filters are not implemented | WP06.2a prerequisite |
| RC-07 | Medium | Eligibility, admin, discovery | A-06-11 controls are absent | Future enhancement |

## 5. Root-cause analysis

### 5.1 RC-01: `ON_REQUEST` is instant-bookable

**Verified evidence**

| Item | Detail |
|---|---|
| Model property | `apps/packages/models.py:682-684` — `PackageDeparture.is_bookable` returns true for `SCHEDULED` and `ON_REQUEST` when seats are available |
| Departure queryset | `apps/packages/services.py:85-91` — `departure_queryset` filters `status__in=[SCHEDULED, ON_REQUEST]` |
| Package views | `apps/packages/views.py:129` — detail-page departure list includes both statuses |
| Package API | `apps/packages/api_views.py:170-174` and `188-191` — availability API filters both statuses and computes capacity |
| Package price API | `apps/packages/api_views.py:170-174` — `PackagePriceAPIView` accepts `ON_REQUEST` departures |
| Booking API | `apps/bookings/api_views.py:138-145` — booking creation accepts both statuses |
| Booking service | `apps/bookings/services.py:290-295` — rejects only `CANCELLED` and `SOLD_OUT`; `ON_REQUEST` proceeds to capacity, price, hold and reservation |
| Admin confirmation | `apps/bookings/admin.py:126-136` — `mark_confirmed` confirms booking and sets paid |
| Payment | `apps/payments/services.py:50-130` — `start_payment` has no booking-status guard |
| Tests | `grep -R "ON_REQUEST" tests` returns no test; no test covers `ON_REQUEST` discovery or booking behaviour |
| Business-rule source | `BUSINESS_RULES.md` BR-AVL-06 and `PACKAGE_ENGINE.md` §9.4 say `ON_REQUEST` never instant-books |

**Impact matrix**

| Area | Affected |
|---|---|
| Discovery | Yes — CTA and status labels must distinguish request from instant booking |
| Booking creation | Yes — instant package booking currently succeeds |
| Pricing | Yes — price endpoint accepts `ON_REQUEST` |
| Payment | Yes — a pending `ON_REQUEST` booking can start payment |
| Confirmed bookings | Possible — existing pending or confirmed `ON_REQUEST` bookings may exist; no runtime audit was performed |
| Standalone hotels | No |

**Remediation options**

| Option | Correction | Model/API impact | Data migration | Compatibility/concurrency | Recommendation |
|---|---|---|---|---|---|
| A | Reject instant creation for `ON_REQUEST`; route to quote request | API and service guard only | None | Existing pending bookings remain as-is | Recommended for WP06.2a |
| B | Add a `PENDING_CONFIRMATION` booking state and Admin confirmation action | State machine, API, admin, tests | Existing rows remain | More concurrency and transition surface | Separate prerequisite |
| C | Leave `ON_REQUEST` instant-bookable | None | None | Contradicts BR-AVL-06 | Rejected |

**Recommended correction**

1. WP06.2a may present `ON_REQUEST` departures only with a Request-a-Quote CTA and may not offer instant booking.
2. A separate prerequisite must make `create_package_booking`, the booking API and the price API enforce the same rule.
3. Existing pending `ON_REQUEST` bookings must not be auto-cancelled, confirmed or repriced.
4. `start_payment` needs a status guard only if the owner decides to freeze payment on pending `ON_REQUEST` bookings.
5. Admin `mark_confirmed` must not be used as the enquiry-confirmation mechanism without a distinct action and audit reason.

**Required regression tests**

- `ON_REQUEST` departure returns 404/409 for instant booking.
- `ON_REQUEST` departure still returns a quote request.
- Existing confirmed `ON_REQUEST` bookings remain readable and are not changed.
- Payment cannot be started for a pending `ON_REQUEST` booking if the owner chooses that policy.

**Classification:** Separate prerequisite work package plus pending owner decision.

### 5.2 RC-02: package allotment is omitted from capacity

**Verified evidence**

| Item | Detail |
|---|---|
| General pool | `apps/inventory/services.py:87-127` — `sellable_rooms` subtracts `_held_out` for all `HELD` allotments |
| Owner add-back | `sellable_rooms` adds only the caller's own remaining allotment when `owner_package_version` or `owner_agency` is supplied |
| Package capacity | `apps/packages/services.py:129-176` — `package_capacity` calls `sellable_rooms(component.room_type_id, stay_date, as_of=as_of)` without an owner |
| Party capacity | `apps/packages/services.py:177-218` — `capacity_for_mix` calls `sellable_rooms` without an owner |
| Booking reservation | `apps/bookings/services.py:372-385` — reserves component rooms with `owner_package_version=version` |
| Tests | `tests/test_pricing.py:179-214` cover seat and hotel-night limits but not package-owned allotment |

**Impact matrix**

| Area | Affected |
|---|---|
| Discovery | Yes — sellable party count can be understated |
| Booking creation | Yes — an instant booking can be rejected although package allotment remains |
| Pricing | No — price does not depend on allotment |
| Payment | No |
| Confirmed bookings | No — existing bookings remain valid |
| Standalone hotels | No |

**Remediation options**

| Option | Correction | Model/API impact | Data migration | Compatibility/concurrency | Recommendation |
|---|---|---|---|---|---|
| A | Pass `owner_package_version=version` to `sellable_rooms` in both capacity functions | Service only | None | Discovery becomes more permissive for package owners | Recommended |
| B | Reimplement capacity against allotment rows directly | Service only | None | More query complexity | Not needed |
| C | Leave general-pool behaviour | None | None | Understates availability | Rejected |

**Recommended correction**

1. Both `package_capacity` and `capacity_for_mix` must pass the package version as owner.
2. Agency-owned allotment must remain invisible unless an agency owner is explicitly supplied.
3. Released or expired allotments must not be added back.
4. Discovery labels must remain indicative; reservation remains authoritative.

**Required regression tests**

- Package capacity includes the package's own remaining allotment.
- Another package's allotment is not included.
- Agency allotment is not included for a B2C discovery request.
- Released allotment returns to the general pool.

**Classification:** Separate prerequisite work package.

### 5.3 RC-03: requested rooms cannot be honoured end-to-end

**Verified evidence**

| Item | Detail |
|---|---|
| Booking model | `apps/bookings/models.py:74-80` — `rooms_total` exists; no `requested_rooms` field |
| Booking service | `apps/bookings/services.py:360` — `rooms_total=version.party_rooms * parties` |
| Booking room service | `apps/bookings/services.py:372-385` — physical rooms are `component.rooms * parties` |
| Capacity API | `apps/packages/services.py:177-218` — `capacity_for_mix` accepts `rooms`, but defaults to `room_type.rooms_for(adults, children)` or `version.party_rooms` |
| Price request serializer | `apps/packages/api_serializers.py:179-185` — no `rooms` field |
| Price API | `apps/packages/api_views.py:195-206` — price does not accept or persist rooms |
| Booking API serializer | `apps/bookings/api_serializers.py:78-92` — no `rooms` field |
| Booking API | `apps/bookings/api_views.py:125-190` — no `rooms` parameter |
| Quote request model | `apps/quotes/models.py:40-47` — no `rooms` field |
| Quote serializer | `apps/quotes/api_serializers.py:18-40` — no `rooms` field |
| Tests | No test persists or asserts requested rooms through booking |

**Impact matrix**

| Area | Affected |
|---|---|
| Discovery | Yes — rooms input can influence capacity but not the sold product |
| Quote | Yes — quote request cannot retain rooms |
| Booking | Yes — sold room count is derived from package components |
| Pricing | Yes — `price_party` prices parties, not arbitrary rooms |
| Payment | Indirectly |
| Confirmed bookings | No — existing bookings remain valid |
| Standalone hotels | No |

**Remediation options**

| Option | Correction | Model/API impact | Data migration | Compatibility/concurrency | Recommendation |
|---|---|---|---|---|---|
| A | Add `requested_rooms` and price arbitrarily | Booking, quote, price and capacity changes; package variants needed | Additive nullable field | High complexity and product ambiguity | Not recommended without owner approval |
| B | Use rooms as a discovery eligibility constraint; require a matching package party count; otherwise route to quote and add `QuoteRequest.rooms` | Quote model and service changes; no booking schema change | Additive nullable field | Lower risk | Recommended |
| C | Remove rooms from package discovery | API/docs change only | None | Changes A-06-9 inputs | Pending owner decision |

**Recommended correction**

1. WP06.2a should not override package composition with a free-form room count.
2. Rooms should be used to determine whether the requested party can be represented by whole package parties; if not, the package is not discoverable for that request and a quote CTA is shown.
3. The quote request must carry `rooms` so the request is not lost; this requires a separate quote-schema change.
4. If the owner wants arbitrary room overrides, that is a package-variant product and must be a separate approved work package.

**Required regression tests**

- A request that matches the package profile returns a bookable package.
- A request that cannot be represented by whole package parties does not produce an instant booking.
- Quote request retains `rooms`.
- Price and booking room counts remain derived from package components.

**Classification:** Separate prerequisite work package plus pending owner decision.

### 5.4 RC-04: `sellable_rooms` is per-night and query-heavy

**Verified evidence**

| Item | Detail |
|---|---|
| Single-night function | `apps/inventory/services.py:87-127` — one `RoomType` lookup, one inventory row, one reservation aggregate, one allotment sum and optional owner query |
| Room availability | `apps/inventory/services.py:129-137` — loops room types and nights |
| Hotel availability | `apps/inventory/services.py:139-167` — loops hotels, room types and nights |
| Package capacity | `apps/packages/services.py:147-173` and `195-205` — loops components and nights |
| Inventory calendar | `apps/inventory/services.py:481+` — loops nights |
| Query-budget tests | `tests/test_query_budgets.py` covers public list/detail pages but not package discovery or bulk availability |

**Impact matrix**

| Area | Affected |
|---|---|
| Discovery | Yes — a new package discovery page would multiply per-night queries |
| Read model | Yes |
| Admin | Indirectly |
| Booking correctness | No — arithmetic is unchanged |
| Confirmed bookings | No |
| Standalone hotels | Indirectly — same helper is used |

**Remediation options**

| Option | Correction | Model/API impact | Data migration | Compatibility/concurrency | Recommendation |
|---|---|---|---|---|---|
| A | Add a bulk helper that batches nights and room types | Service only | None | Read-only; no locking | Recommended |
| B | Cache per-night results | Cache invalidation risk | None | Stale availability risk | Not recommended as primary |
| C | Materialise availability rows | Schema change | Migration | Higher complexity | Future option |

**Recommended correction**

1. Add a bulk read helper in WP06.2a implementation scope.
2. Preserve exact `sellable_rooms` arithmetic, including owner add-back and stop-sell.
3. Keep bulk reads outside transactions and non-locking.
4. Define and test a query budget before adding the discovery route.

**Required regression tests**

- Bulk result equals repeated single-night calls for every tested night.
- Stop-sell, blocked rooms, reservations, allotment and owner add-back parity.
- Query count stays within the approved budget.

**Classification:** WP06.2a implementation scope.

### 5.5 RC-05: `TIME_ZONE` is UTC

**Verified evidence**

| Item | Detail |
|---|---|
| Setting | `atlas/settings.py:232` — `TIME_ZONE = "UTC"`; `USE_TZ` remains enabled |
| Package capacity | `apps/packages/services.py:146` and `194` — `timezone.localdate()` when no departure |
| Price party | `apps/packages/services.py:245` — `timezone.localdate()` fallback |
| Views | `apps/packages/views.py:129` — departure list uses `timezone.localdate()` |
| Tests | `tests/test_pricing.py:37-98` and `tests/test_bookings.py:82` use `timezone.localdate()` |

**Impact matrix**

| Area | Affected |
|---|---|
| Discovery | Yes — month/date eligibility and "today" |
| Booking creation | Yes — cutoff and hold expiry interpretation |
| Admin | Yes — date defaults and reporting |
| Payment | Indirectly |
| Confirmed bookings | No — existing rows remain valid |
| Standalone hotels | Indirectly — availability and dates |

**Remediation options**

| Option | Correction | Model/API impact | Data migration | Compatibility/concurrency | Recommendation |
|---|---|---|---|---|---|
| A | Introduce a business-timezone helper and audit all package date rules | Helper only | None | Requires tests at UTC midnight | Recommended |
| B | Change global `TIME_ZONE` | Broad behaviour change | None | Can alter other apps and tests | Not recommended |
| C | Store destination time zones | Schema and UI changes | Migration | High complexity | Future enhancement |

**Recommended correction**

1. Keep the database in UTC.
2. Add a single helper, for example `business_today()`, for package discovery, departure eligibility and booking cutoff.
3. Audit all `timezone.localdate()` calls in package, booking, inventory and admin paths.
4. Test date boundaries at UTC midnight and business midnight.

**Required regression tests**

- Eligibility at business midnight.
- No change to stored UTC datetimes.
- Existing departure dates remain valid.

**Classification:** Separate prerequisite work package plus pending owner decision.

### 5.6 RC-06: API contract documents unsupported package filters

**Verified evidence**

| Item | Detail |
|---|---|
| Documentation | `docs/API_CONTRACTS.md:135-137` documents `star_rating`, `departure_from`, `departure_to` and `pax` for packages |
| Package list API | `apps/packages/api_views.py:43-56` — supports `q`, `destination`, `theme/package_type`, `duration_min`, `duration_max`, `ordering/sort` only |
| Search service | `apps/packages/services.py:45-84` — supports destination, type, days, ordering only |
| Package price serializer | `apps/packages/api_serializers.py:179-185` — no `rooms`, `infants`, `addon_ids` or `market` |
| Price API | `apps/packages/api_views.py:150-210` — does not implement documented addon, market or room fields |
| OpenAPI tests | `tests/test_api_contract.py` validates schema generation and envelope but not package filter completeness |

**Impact matrix**

| Area | Affected |
|---|---|
| Discovery | Yes — clients may send unsupported parameters |
| API | Yes |
| Booking | Indirectly |
| Confirmed bookings | No |
| Standalone hotels | No |

**Remediation options**

| Option | Correction | Model/API impact | Data migration | Compatibility/concurrency | Recommendation |
|---|---|---|---|---|---|
| A | Correct documentation now; add filters only with implementation and tests | Docs now; code later | None | Backward compatible if additive | Recommended |
| B | Implement all documented filters immediately | Service and API changes | None | Scope expansion | Not now |
| C | Remove the documented filters without implementation | Docs only | None | Loses planned capability | Not recommended |

**Recommended correction**

1. Reconcile `API_CONTRACTS.md` before WP06.2a implementation.
2. Mark unsupported filters as planned or remove them.
3. Add new discovery filters only with schema, tests and versioning review.
4. Keep public API changes additive.

**Required regression tests**

- OpenAPI schema contains only implemented package filters.
- Unknown query parameters remain ignored.
- Contract tests cover any new WP06.2a parameters.

**Classification:** WP06.2a prerequisite.

### 5.7 RC-07: A-06-11 controls are absent

**Verified evidence**

| Item | Detail |
|---|---|
| Approval boundary | `docs/PHASE_06_OWNER_APPROVAL_BOUNDARY.md:21` — A-06-11 approved for future scope |
| Models | No sales window, booking cutoff, minimum notice, maximum party or stop-new-booking fields were found in package models |
| Services | No corresponding validation was found in package services |
| Admin | No corresponding controls were found in package admin |
| Tests | No tests cover these controls |

**Impact matrix**

| Area | Affected |
|---|---|
| Discovery | Yes — eligibility cannot honour these controls |
| Booking | Yes |
| Admin | Yes |
| Confirmed bookings | No — if implemented as new-booking rules only |
| Standalone hotels | No |

**Remediation options**

| Option | Correction | Model/API impact | Data migration | Compatibility/concurrency | Recommendation |
|---|---|---|---|---|---|
| A | Implement A-06-11 as a separate future work package | Schema and admin changes | Migration | Moderate | Recommended |
| B | Fold A-06-11 into WP06.2a | Scope expansion | Migration | Moderate | Not recommended |
| C | Keep controls in Admin policy only | No schema change | None | Cannot enforce consistently | Not recommended |

**Recommended correction**

1. Do not fold A-06-11 into WP06.2a.
2. Implement it as a separate work package with its own gate.
3. If included later, apply it only to new bookings and departures.
4. WP06.2a documentation must state that these controls are absent.

**Required regression tests**

- Sales window, cutoff, minimum notice, maximum party and stop-new-booking behaviour.
- Existing confirmed bookings are unaffected.

**Classification:** Future enhancement.

## 6. Design recommendations

### 6.1 Package-owned and supplier-owned allotment calculations

Recommendation: use the existing general-pool formula, then add the caller's own remaining allotment. Package capacity must identify the package version as owner. Agency-owned allotment remains invisible unless an agency owner is supplied. Do not treat supplier records as inventory authority; A-06-14 keeps supplier confirmation internal. Released or expired allotments must not be added back. Discovery remains indicative even when allotment is included.

### 6.2 Room occupancy and requested-room persistence

Recommendation: do not add free-form requested rooms to package bookings in WP06.2a. Use rooms as a discovery eligibility constraint that must be representable by whole package parties; otherwise route to a quote. Add `rooms` to `QuoteRequest` so the request is not lost. If the owner requires arbitrary room overrides, open a separate package-variant work package.

### 6.3 Reference timezone and date boundary handling

Recommendation: keep UTC storage and introduce one business-timezone helper for package discovery, eligibility, cutoff and reporting. Do not change global `TIME_ZONE` without a separate impact review. Test all boundaries at UTC midnight and business midnight.

### 6.4 Atomic availability validation and concurrent booking protection

Recommendation: keep reservation row locks as the authority. Discovery bulk reads must be non-locking and indicative. Booking creation must revalidate capacity under locks and roll back the whole transaction on failure. Do not hold long transactions for discovery. Add concurrency tests for the last package party.

### 6.5 API contract reconciliation

Recommendation: reconcile documentation before implementation, keep changes additive, and add contract tests for any new WP06.2a parameters. Do not implement undocumented filters in the same change without a versioning decision.

### 6.6 Safe `ON_REQUEST` booking-state transitions

Recommendation: do not introduce a new booking state in WP06.2a. Use the quote request route for `ON_REQUEST`. Preserve existing bookings. If payment must be frozen, add a status guard in `start_payment` as part of the separate prerequisite.

### 6.7 Backward compatibility for existing package bookings

Recommendation: keep `rooms_total` as the actual reserved count, make any new fields nullable and optional, do not backfill existing rows automatically, and ensure serializers and templates render legacy bookings without new fields. Existing confirmed bookings must not be cancelled, confirmed, repriced or otherwise mutated.

## 7. Business-rule preservation matrix

| Business rule | Preservation control |
|---|---|
| Complete packages remain primary | Discovery remains package-first; hotel pages remain secondary |
| Admin-published availability is authoritative | Bulk reads derive from the same rows; no new authority |
| `ON_REQUEST` requires enquiry/Admin confirmation | No instant booking for `ON_REQUEST` in WP06.2a |
| Supplier confirmation remains internal | No supplier inventory authority is introduced |
| Standalone hotel workflows remain | No change to hotel models, APIs or templates |
| Party and room information must not disappear | Rooms either match whole parties or route to quote with `rooms` retained |
| Existing confirmed bookings must not change | All repairs are new-booking or read-model only |
| No live airline/GDS or channel manager | No external inventory integration |

## 8. Remediation sequence

| Order | Work item | Classification | Depends on |
|---|---|---|---|
| 1 | Reconcile API contract documentation | WP06.2a prerequisite | None |
| 2 | Decide reference timezone | Pending owner decision | Owner approval |
| 3 | Decide `ON_REQUEST` booking gate | Pending owner decision | Owner approval |
| 4 | Implement `ON_REQUEST` instant-booking rejection | Separate prerequisite | Step 3 |
| 5 | Implement package allotment in capacity | Separate prerequisite | Owner approval |
| 6 | Decide requested-room handling | Pending owner decision | Owner approval |
| 7 | Add quote-request rooms if approved | Separate prerequisite | Step 6 |
| 8 | Add bulk availability helper | WP06.2a implementation scope | Step 5 |
| 9 | Implement WP06.2a discovery | WP06.2a implementation scope | Steps 1-8 |
| 10 | Implement A-06-11 controls | Future enhancement | Separate gate |

Steps 1 and 2 can start in parallel. Steps 4, 5 and 7 can run in parallel after their decisions. Step 8 depends on step 5 because capacity semantics must be settled first.

## 9. Verification and acceptance evidence required later

- Documentation verification passes for all docs.
- `git diff --check` passes.
- No application files changed by planning work.
- Targeted regression tests pass for every implemented prerequisite.
- Concurrency tests pass for the last package party.
- Query-budget tests pass for bulk availability.
- Existing WP06.1 tests remain green.

## 10. Revised readiness verdict

WP06.2a remains **NOT READY**. Five owner decisions and four separate prerequisite work packages must be resolved before G2. WP06.2a implementation may include the bulk availability helper and discovery work only after those prerequisites are approved and implemented.

## 11. References

- `docs/WP06_2A_TECHNICAL_SPEC.md`
- `docs/WP06_2A_ACCEPTANCE_CRITERIA.md`
- `docs/WP06_2A_DATA_AND_QUERY_DESIGN.md`
- `docs/WP06_2A_GAP_AND_RISK_REPORT.md`
- `docs/WP06_2A_IMPLEMENTATION_READINESS.md`
- `docs/PHASE_06_OWNER_APPROVAL_BOUNDARY.md`
- `docs/BUSINESS_RULES.md`
- `docs/PACKAGE_ENGINE.md`
- `docs/API_CONTRACTS.md`
