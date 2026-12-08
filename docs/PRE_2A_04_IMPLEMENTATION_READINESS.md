# PRE-2A-04 — Implementation Readiness Assessment

**Project:** Atlas — International Travel Package Marketplace
**Work item:** PRE-2A-04 — reference timezone and date boundaries
**Document:** PRE-2A-04-IR
**Status:** **ASSESSMENT ONLY — IMPLEMENTATION NOT AUTHORIZED**
**Date:** 2026-12-06
**Baseline commit:** `c34df8c51785dc3cdd70f47f4284a8c2a19af3f8`
**Owner decisions:** OD-04 **APPROVED 2026-12-06**, OD-05 **APPROVED 2026-12-06**
**Verdict:** **READY** — decisions approved; implementation not yet authorized

---

## 1. Baseline verified before assessment

| Item | Verified value |
|---|---|
| `git rev-parse HEAD` | `c34df8c51785dc3cdd70f47f4284a8c2a19af3f8` |
| Previous prerequisite | PRE-2A-05 complete (`docs/API_CONTRACT_RECONCILIATION.md`, `PRE_2A_05_IMPLEMENTATION_REPORT.md`) |
| Working tree | tracked tree clean; only untracked delivery archives and `BACKUP_PRE_CLEANUP_2026-12-06/` |
| Application code changes in this task | **none** |
| Model, migration, setting, dependency changes in this task | **none** |

PRE-2A-05 is verified complete: the commit exists, the reconciliation document
exists, and `docs/API_CONTRACTS.md` is at revision 1.3.

---

## 2. Readiness by area

| Area | Readiness | Reason |
|---|---|---|
| Problem understanding | Ready | Every UTC-dependent date computation is located and listed in §3 |
| Owner policy | **Ready** | OD-04 and OD-05 approved 2026-12-06; the sub-ambiguities are resolved (§4) |
| Implementation design | Ready to execute | Helper shape, call sites, test strategy and rollback are defined in §5 |
| Data model | Ready | Date columns are `DateField`; no schema change is needed for any option |
| Migration | Ready | No migration is required under options A or B; option C needs data entry, not schema |
| Tests | Ready to write | Boundary technique needs no new dependency (§6) |
| Documentation | Ready | Statements needing correction are identified (§7) |
| Security | No new risk if scoped | The change affects eligibility dates, not access control, PII or payment |
| Business rules | Constrained | Must not implement A-06-11 cutoff, `ON_REQUEST`, allotment or rooms work |

---

## 3. Existing implementation findings (exact locations)

Settings:

| File | Line | Value |
|---|---|---|
| `atlas/settings.py` | 232 | `TIME_ZONE = "UTC"` |
| `atlas/settings.py` | 234 | `USE_TZ = True` |
| `atlas/settings.py` | 279 | `CELERY_TIMEZONE = TIME_ZONE` |

Every production date computation that uses the server date (`timezone.localdate()`),
grouped by the decision it would fall under. Paths are relative to the repository
root; migrations and `seed_demo` are excluded.

**Package discovery and eligibility — in PRE-2A-04 scope**

| File:line | Use |
|---|---|
| `apps/packages/services.py:87` | `departure_queryset` filters `departure_date__gte=today` — the single place future departures are selected |
| `apps/packages/services.py:138` | `package_capacity`: departure fallback date |
| `apps/packages/services.py:196` | `capacity_for_mix`: departure fallback date |
| `apps/packages/services.py:264` | `price_party`: departure fallback date |
| `apps/packages/views.py:129` | Package detail departure list (`departure_date__gte=today`) |

**Booking lifecycle — partly in scope (date reference only)**

| File:line | Use |
|---|---|
| `apps/bookings/transitions.py:66` | `_today()` — drives `check_in_date_reached`, `within_stay`, `no_show_window`, `departure_started` |
| `apps/bookings/services.py:644` | Cancellation penalty day count (`departure_date - today`) |
| `apps/bookings/models.py:29` | Booking number year segment |

**Inventory — date reference for release logic**

| File:line | Use |
|---|---|
| `apps/inventory/services.py:100` | `sellable_rooms` default `as_of` date |
| `apps/inventory/services.py:464` | Allotment release comparison (`now >= cutoff`) |

**Pricing and quotes — adjacent, needs an explicit scope answer (Q4)**

| File:line | Use |
|---|---|
| `apps/pricing/models.py:50` | `FxRate.effective_date` field default |
| `apps/pricing/models.py:68` | Future-rate validation |
| `apps/pricing/models.py:111` | Price-book resolution `booking_date` default |
| `apps/pricing/services.py:50` | Price-book `as_of` |
| `apps/pricing/services.py:120` | Price resolution `booking_date` |
| `apps/packages/costing.py:125` | Cost-sheet FX `as_of` |
| `apps/quotes/models.py:15` | Quote number month segment (`QT-YYYYMM`) |
| `apps/quotes/models.py:96` | Quote expiry (`valid_until < today`) |
| `apps/quotes/services.py:102` | Quote `valid_until` default |
| `apps/quotes/views.py:83` | Template "today" |
| `apps/agencies/views.py:90` | Template "today" (ISO string) |

**Payments and finance — numbering and fiscal year (adjacent; Q4)**

| File:line | Use |
|---|---|
| `apps/payments/models.py:28` | Payment reference month segment (`PAY-YYYYMM`) |
| `apps/payments/models.py:174` | Refund reference month segment (`REF-YYYYMM`) |
| `apps/finance/models.py:77` | Fiscal-year derivation for financial-document numbering (fiscal year starts in July) |

**Hotel (standalone) — must stay behaviourally identical**

| File:line | Use |
|---|---|
| `apps/hotels/views.py:119` | Hotel search date default |
| `apps/hotels/api_views.py:45` | Hotel stay guard "not in the past" |

**Existing timezone-capable fields (present, unused for eligibility)**

| File:line | Field |
|---|---|
| `apps/accounts/models.py:38` | `User.timezone`, default `Asia/Dhaka` |
| `apps/destinations/models.py:71` | `City.timezone`, blank |

**Absent by design or not yet built**

| Item | Finding |
|---|---|
| Business-timezone helper | does not exist (`business_today`, `ZoneInfo`, `pytz` absent) |
| `SiteSetting` timezone key | does not exist; only `DEFAULT_CURRENCY`, `PAYMENT_GATEWAY`, `CHECKOUT_HOLD_MINUTES` are read |
| Booking cutoff (`BR-AVL-03`, `booking_cutoff_days`) | documented, **not implemented**; part of A-06-11 future scope |
| `min_pax_to_operate` | documented, not implemented (A-06-11 future scope) |
| Destination-timezone display | `BR-I18N-07` states it; not implemented; FUTURE-2A-02 |

**Tests that compute dates from the server date (39 call sites)**

| File | Occurrences |
|---|---|
| `tests/test_hotel_lifecycle.py` | 12 |
| `tests/test_pricing.py` | 9 |
| `tests/conftest.py` | 6 |
| `tests/test_pricing_precedence.py` | 4 |
| `tests/test_quote_concurrency.py` | 2 |
| `tests/test_bookings.py` | 2 |
| `tests/test_booking_transitions.py` | 2 |
| `tests/test_api_pricing.py` | 1 |
| `tests/test_agency_credit_ledger.py` | 1 |

A business date up to six hours ahead of the UTC date can shift a fixture's
"today" by one day. Any implementation must keep these fixtures deterministic
(see §6) rather than loosening assertions.

---

## 4. Open ambiguities that block a complete plan

These are recorded in `docs/PRE_2A_04_OWNER_DECISION_BRIEF.md` §4.1 and §5.1.
They are reproduced here because they change the change-set.

| ID | Ambiguity | Effect on the change-set |
|---|---|---|
| A1 | Fixed `Asia/Dhaka` or configurable operating timezone | fixed → constant in code; configurable → `SiteSetting` read, admin-visible value, validation, cache invalidation |
| A2 | Scope: package/discovery/eligibility only, or every date computation | narrow → 7 call sites (package discovery/eligibility plus booking date checks); wide → 26 call sites plus fixture review in 9 test files |
| A3 | Eligibility only, or display too (`BR-I18N-07`) | display work would require the destination timezone scope (FUTURE-2A-02) and is out of this prerequisite |
| A4 | Daylight-saving boundaries if a non-Dhaka zone is chosen | extra boundary tests; `Asia/Dhaka` needs none |
| B4 | Cutoff flip instant (business midnight or configured hour) | affects FUTURE-2A-01, not PRE-2A-04 code, but must be stated |
| B5 | Re-evaluation of existing rows | must be "no"; otherwise a data migration would be implied, which is out of scope |

**Resolved by the 2026-12-06 approval.** A1 → fixed `Asia/Dhaka` in project
configuration, no Admin-editable setting (OD-04 items 2 and 5). A2 → scope is
package discovery, departure-date eligibility and booking-cutoff calculations
only; unrelated date computations are unchanged unless separately authorized
(OD-04 items 6 and 7). A3 → eligibility only; destination-timezone display stays
with `BR-I18N-07` and separate internationalization scope (OD-04 item 8, OD-05
item 7). A4 → `Asia/Dhaka` has no daylight saving, so no DST boundary test is
required. B4 → cutoff boundaries use business midnight when cutoff is
implemented; PRE-2A-04 does not implement cutoff (OD-05 item 5). B5 → existing
bookings, quotes and departures are not rewritten or retrospectively
re-evaluated (OD-05 item 6).

---

## 5. Required changes, per decision option

No option requires a model, schema or migration change. Every option is a code
change plus tests plus documentation.

### 5.1 Option A (keep UTC)

**Change-set:** none. **Effect:** AC-2A-04 stays blocked; the six-hour stale-offer
window remains; this option must be recorded as an accepted limitation, not as a
fix. PRE-2A-04 would close with "no change, limitation documented".

### 5.2 Option B (business-timezone helper, UTC storage) — recommended

Proposed shape (not implemented):

| Item | Proposal |
|---|---|
| New module | `apps/core/business_time.py` |
| Functions | `business_timezone()` (returns the configured `ZoneInfo`), `business_now(now=None)`, `business_today(now=None)` (date in the business zone) |
| Source of the zone | a module constant `BUSINESS_TIME_ZONE = "Asia/Dhaka"` in project configuration — **approved**; no `SiteSetting`, no Admin field (OD-04 items 2 and 5) |
| Contract | accepts an optional `now` so tests are deterministic; never returns an aware datetime to callers that expect a date; never changes `settings.TIME_ZONE` or `USE_TZ` |
| Replacement scope | the call sites in §3 marked "in scope" (and the Q4 answer if wider) |
| Kept as-is | every stored `DateTimeField` stays UTC; `timezone.now()` keeps its meaning; `DateField` values are unchanged |

Files that would change under the recommended narrow scope:

| File | Change |
|---|---|
| `apps/core/business_time.py` | **new** helper |
| `apps/packages/services.py` | 4 date sites use `business_today()` |
| `apps/packages/views.py` | 1 date site |
| `apps/bookings/transitions.py` | `_today()` delegates to the helper |
| `apps/bookings/services.py` | cancellation day count uses the helper |
| `tests/test_business_time.py` | **new** boundary tests |
| affected existing tests | only if a fixture becomes non-deterministic; assertions must not be weakened |
| `docs/ARCHITECTURE.md`, `docs/BUSINESS_RULES.md`, `docs/WP06_2A_…` | document the reference date |

Files that must not change: `atlas/settings.py` (`TIME_ZONE`, `USE_TZ`),
`apps/packages/models.py`, `apps/bookings/models.py`, any migration,
`apps/quotes/*`, `apps/pricing/*` (unless Q4 says otherwise), hotels, templates.

### 5.3 Option C (destination time zones)

**Not implementable inside PRE-2A-04.** It requires: a source of truth per
destination (`City.timezone` is blank today), a rule for departures that span
destinations, per-row eligibility and reporting, and an owner decision on which
zone wins when a trip crosses zones. It is already classified FUTURE-2A-02 with
its own gate. PRE-2A-04 would record the decision and stop.

---

## 6. Test and acceptance plan

### 6.1 Boundary technique (no new dependency)

`requirements.txt` has no time freezing library and none may be added. Tests can:

- pass an explicit `now` to `business_today(now=...)` (the helper contract in
  §5.2 is designed for this), and/or
- patch `django.utils.timezone.now` around a call, which also affects
  `timezone.localdate()`.

Both are standard-library only.

### 6.2 Required tests

| Test | Assertion |
|---|---|
| Business date at 23:59:59 UTC / 00:00:01 UTC | Returns the Dhaka date, one day ahead of UTC for 00:00–05:59 UTC |
| Departure "today" in the business zone is eligible at 23:59 Dhaka | `departure_queryset` includes a departure dated business today |
| Departure "yesterday" in the business zone is **not** eligible at 00:01 Dhaka | The stale-offer defect is closed |
| Month boundary at 00:01 Dhaka on the 1st | The business month is the new month, not the UTC month |
| Stored datetimes unchanged | A booking created before/after the change keeps the same stored UTC `created_at`; no row is rewritten |
| Existing departures valid | A published departure dated business today + 30 remains visible |
| UTC block tests still pass | `tests/test_bookings.py`, `tests/test_booking_transitions.py`, `tests/test_pricing*.py`, `tests/test_hotel_lifecycle.py` stay green |

### 6.3 Acceptance criteria mapping

| Criterion | Effect |
|---|---|
| AC-2A-04 (exact date / month matching) | Becomes passable once OD-04/OD-05 are decided and the helper is used |
| AC-2A-01 (date input accepted) | Unaffected by PRE-2A-04 |
| AC-2A-23 (indexes) | Unaffected; no query-shape change |
| WP06.1 and standalone hotel regression | Must stay green |

---

## 7. Documentation that would need correction on implementation

| Document | Statement | Status |
|---|---|---|
| `docs/DATABASE_DESIGN.md:25` | "UTC at connection level; `USE_TZ=True`" | Still true; add the business reference date |
| `docs/ARCHITECTURE.md:551`, `:575` (R-14) | Store UTC, convert at render, tests around midnight | Needs the eligibility/reporting rule added |
| `docs/BUSINESS_RULES.md` BR-I18N-07 | Display uses destination/user timezone | **Contradicts** the OD-04 boundary; must not be rewritten until A3 is answered |
| `docs/BUSINESS_RULES.md` BR-AVL-03 | Cutoff `today + booking_cutoff_days` | Rule documented, rule unimplemented (A-06-11). PRE-2A-04 must not implement it |
| `docs/WP06_2A_ACCEPTANCE_CRITERIA.md` §8 | AC-2A-04 blocked by timezone | Update only when the decision is approved |
| `docs/KNOWN_LIMITATIONS.md` | no timezone entry | Add an entry if option A is chosen |

---

## 8. Documentation inconsistency to disclose

`docs/WP06_2A_FINAL_DEPENDENCY_SEQUENCE.md` §3 lists PRE-2A-04's technical
evidence as "T-02 (boundary tests)", while
`docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md` §8 defines T-02 as the index
check. Boundary tests are an exit condition of PRE-2A-04, not a T-* item. This
collision is recorded, not silently reconciled, because both documents are
approved baselines. It does not block implementation; it must be named correctly
in the completion evidence (for example "PRE-2A-04 boundary tests" rather than
"T-02").

---

## 9. Risks

| Risk | Likelihood / impact | Mitigation |
|---|---|---|
| A business date one day ahead makes an existing fixture flaky near midnight | Medium / low | Helper takes `now`; fixtures derive from the business date, not the UTC date |
| Applying the helper to only some call sites yields two "todays" in one request | Medium / medium | Q4 answer fixes the scope; a code search for `timezone.localdate` is part of the completion check |
| A configurable zone gets a value Django cannot load | Low / medium | Validate against `zoneinfo.available_timezones()` at write time; fall back to `Asia/Dhaka` and log |
| Someone "fixes" the offset by changing `TIME_ZONE` | Low / high | Explicitly forbidden by OD-04's boundary; tests assert `settings.TIME_ZONE == "UTC"` |
| The change silently widens into cutoff or `ON_REQUEST` logic | Medium / high | Both are separate prerequisites; review scope against §3 of the dependency document |
| A destination-timezone option is implemented piecemeal | Low / high | Option C is FUTURE-2A-02; PRE-2A-04 stops at the decision |
| Boundary tests pass in UTC-only CI but fail in a Dhaka-local shell | Medium / low | Tests must construct instants in UTC explicitly, never rely on the machine's zone |

---

## 10. Verdict

**PRE-2A-04 is READY to implement** as of the OD-04/OD-05 approval on 2026-12-06,
subject to a separate implementation authorization. Every blocking question is
answered (§4), the call sites are identified, the test plan needs no new
dependency, and no schema change or migration is required. No code, model,
migration, serializer, API, service, view, template, setting or dependency was
changed by this assessment.

## 11. Ready-to-implement plan (not authorized by this document)

### 11.1 Exact in-scope call sites — 5

| # | File:line | Change |
|---|---|---|
| 1 | `apps/packages/services.py:87` | `departure_queryset` compares `departure_date` with the business date |
| 2 | `apps/packages/services.py:138` | `package_capacity` fallback date uses `business_today()` |
| 3 | `apps/packages/services.py:196` | `capacity_for_mix` fallback date uses `business_today()` |
| 4 | `apps/packages/services.py:264` | `price_party` fallback date uses `business_today()` |
| 5 | `apps/packages/views.py:129` | Package detail departure list uses `business_today()` |

Plus the new helper module (`apps/core/business_time.py`) and its tests.

**Correction to the earlier estimate.** The brief and this assessment previously
estimated a narrow scope of seven call sites by including
`apps/bookings/transitions.py:66` and `apps/bookings/services.py:644`. The
approved decision names package discovery, departure-date eligibility and
booking-cutoff calculations; booking-lifecycle date checks and cancellation
penalty day counts are not in that list, and booking-cutoff code does not exist
yet (A-06-11). Adopting the helper there requires separate authorization, so the
in-scope count is **5** — the package call sites above. The remaining 21 of the
26 sites stay unchanged.

### 11.2 Exact tests required

| Test | Setup | Assertion |
|---|---|---|
| UTC midnight | `now` = 23:59 UTC | `business_today()` returns the same calendar date |
| Dhaka midnight | `now` = 18:00 UTC (= 00:00 Asia/Dhaka next day) | `business_today()` returns the next calendar date; a departure dated the Dhaka "today" is eligible |
| Stale departure closed | `now` = 18:30 UTC (= 00:30 Dhaka); departure dated Dhaka yesterday | `departure_queryset` excludes it (the pre-change UTC comparison would include it) |
| Month boundary | `now` = 18:00 UTC on the last UTC day of a month | The business month is the new month |
| Settings unchanged | default test settings | `settings.TIME_ZONE == "UTC"` and `settings.USE_TZ is True` |
| No rewrite | booking created before the change | stored UTC timestamps and existing departures unchanged |
| Regression | full suite | WP06.1, standalone hotel and pricing tests stay green |

Determinism uses the helper's optional `now` argument and/or patching
`django.utils.timezone.now`; no new dependency is needed.

### 11.3 Migration position

**None required.** No model field, index or constraint changes. `DateField`
values are stored as dates and are not reinterpreted. `SiteSetting` is not used,
so no seeded row or data migration is needed. `TIME_ZONE` and `USE_TZ` are
unchanged, so no stored `DateTimeField` is converted.

### 11.4 Documentation that must change with the implementation

`docs/ARCHITECTURE.md` (the store-UTC/convert-at-render statement gains the
business reference date) and `docs/BUSINESS_RULES.md` (a reference-date rule that
does not rewrite `BR-I18N-07` display). `docs/KNOWN_LIMITATIONS.md` needs no entry
unless the owner later defers implementation.

**END OF PRE-2A-04 IMPLEMENTATION READINESS — WAIT FOR OWNER DECISIONS.**
