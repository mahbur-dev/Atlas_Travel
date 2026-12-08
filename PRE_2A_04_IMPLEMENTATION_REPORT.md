# PRE-2A-04 — Business Timezone & Date Boundaries — Implementation Report

**Project:** Atlas — International Travel Package Marketplace
**Work item:** PRE-2A-04 (WP06.2a prerequisite; OD-04 and OD-05 approved 2026-12-06)
**Authorization:** Owner message "ATLAS — PRE-2A-04: Business Timezone & Date-Boundary Implementation" (2026-12-06)
**Status:** COMPLETE — server-side eligibility change with focused tests
**Report date:** 2026-12-06

---

## 1. Commits

| Item | Value |
|---|---|
| Starting commit (HEAD at authorization) | `5fa43284f1ff0fcc97731af1efb688eac9e6c06c` |
| Branch | `freebuff/896e1c0ba7768433881cbbf3` |
| Implementation commit | Recorded in `ATLAS_PRE_2A_04_SHA256SUMS.txt` (written after the commit) |
| Commit message | `PRE-2A-04: implement Asia/Dhaka business date boundaries` |

The commit hash and the archive checksums are written to
`ATLAS_PRE_2A_04_SHA256SUMS.txt` after the commit, because a document cannot
contain the hash of the commit that introduces it. Both delivery archives are
built from that commit with `git archive`, so they contain this report.

## 2. Authorized scope

OD-04 (reference timezone): one business timezone `Asia/Dhaka`, fixed in project
configuration; Django `TIME_ZONE` stays `UTC`, `USE_TZ` stays `True`, storage
stays UTC; a dedicated helper; no Admin-editable setting; no destination-specific
zones; applies to package discovery, departure-date eligibility and
booking-cutoff calculation only.

OD-05 (date boundary): "today" is the `Asia/Dhaka` calendar date; an exact date
matches the departure starting that day; a month matches departures starting in
that calendar month; no ±N window; cutoff (when built) flips at business
midnight; existing bookings, quotes and departures are never rewritten.

No expiry, finance, FX, inventory-release, hotel-default or user-timezone
calculation was touched, and the missing booking-cutoff feature was **not**
invented.

## 3. Files

### Added

| File | Purpose |
|---|---|
| `apps/core/business_time.py` | The business reference zone and date helper (OD-04 item 4) |
| `tests/test_business_time.py` | 15 focused PRE-2A-04 tests |
| `PRE_2A_04_IMPLEMENTATION_REPORT.md` | This report |

### Modified

| File | Change |
|---|---|
| `apps/packages/services.py` | Four eligibility/capacity/pricing call sites now use `business_today()` |
| `apps/packages/views.py` | Package-detail departure list now uses `business_today()` |
| `docs/ARCHITECTURE.md` | §12 "Time" row and risk R-14 name the fixed business date |
| `docs/BUSINESS_RULES.md` | New `BR-I18N-11` records the business-date rule; `BR-I18N-07` display untouched |

### Deleted

None. No model, migration, serializer, API contract, template, setting or
dependency file was changed.

## 4. The five call sites, verified against source

All five were located in the source before editing; the line numbers from the
readiness report were still exact.

| # | Location | Before | After |
|---|---|---|---|
| 1 | `apps/packages/services.py:85-89` `departure_queryset` | `departure_date__gte=timezone.localdate()` | `departure_date__gte=business_today()` |
| 2 | `apps/packages/services.py:138` `package_capacity` | `departure.departure_date if departure else timezone.localdate()` | `… else business_today()` |
| 3 | `apps/packages/services.py:196` `capacity_for_mix` | `departure.departure_date if departure else timezone.localdate()` | `… else business_today()` |
| 4 | `apps/packages/services.py:264` `price_party` | `travel_date or (departure.departure_date if departure else timezone.localdate())` | `… else business_today()` |
| 5 | `apps/packages/views.py:129` `package_detail` | `departure_date__gte=timezone.localdate()` | `departure_date__gte=business_today()` |

`departure_queryset` is also used by `apps/packages/api_views.py` (availability
endpoint and `?month=` filter) and `apps/packages/api_serializers.py`; those
consumers inherit the fix without their own edit, which is why no API file
appears in the change set.

`from django.utils import timezone` was removed from both files because these
were their only uses — leaving an unused import would have been dead code.

## 5. Helper API (`apps/core/business_time.py`)

| Name | Behaviour |
|---|---|
| `BUSINESS_TIME_ZONE = "Asia/Dhaka"` | The single approved zone, fixed in code (OD-04 item 5: no `SiteSetting`, no Admin field) |
| `business_timezone() -> ZoneInfo` | The `zoneinfo.ZoneInfo` instance |
| `to_business_timezone(moment) -> datetime` | Converts an **aware** datetime; raises `ValueError` on a naive one rather than guessing |
| `business_now(*, now=None) -> datetime` | Current instant in Dhaka; `now` injects a fixed instant for tests |
| `business_today(*, now=None) -> date` | The business calendar date used for eligibility |

Standard library `zoneinfo` only — no new dependency. The module never converts
or rewrites a stored value: conversion is a rendering step on values already in
memory, so no extra query and no per-record lookup is introduced (OD-04 item 3,
approved scope).

## 6. Test evidence (`tests/test_business_time.py`, 15 tests)

| Concern | Test | Evidence |
|---|---|---|
| UTC → Dhaka conversion | `test_utc_aware_datetime_converts_to_the_business_zone` | 12:00 UTC renders as 18:00 (+06:00) and still compares equal to the same instant |
| Fixed zone | `test_business_timezone_is_fixed_dhaka_in_project_configuration` | `Asia/Dhaka`, no settings indirection |
| Naive input | `test_naive_datetime_is_rejected_not_guessed` | `ValueError`, never a silent assumption |
| Clock default | `test_business_now_reads_the_django_clock` | Follows `django.utils.timezone.now` |
| 23:59 UTC boundary | `test_late_utc_evening_is_already_the_next_business_date` | 2026-03-14 23:59 UTC → business date 2026-03-15 |
| 18:00 UTC boundary | `test_business_midnight_flips_at_1800_utc` | 17:59 UTC → 03-14; 18:00 UTC → 03-15 |
| Month boundary | `test_month_boundary_uses_the_business_calendar_month` | 2026-02-28 18:00 UTC → 2026-03-01 |
| Stale departure | `test_yesterday_in_dhaka_is_not_eligible_while_utc_is_still_yesterday` | At 18:30 UTC (`timezone.localdate()` = 03-14, the old rule) the 03-14 departure is excluded and the 03-15 one is listed |
| Today in Dhaka | `test_departure_starting_today_in_dhaka_is_eligible` | At exactly 18:00 UTC the departure dated business-today is listed |
| ON_REQUEST discovery | `test_on_request_departure_stays_visible_as_an_enquiry` | Still listed; no new gate added |
| Exact date | `test_exact_date_selects_only_the_departure_starting_that_day` | Only the 2026-03-20 row; +1 and +5 day rows excluded (no ±N window) |
| Month filter | `test_month_filter_covers_the_calendar_month_and_nothing_else` | `?month=2026-04` returns 04-01 and 04-30 only; 03-31 and 05-01 excluded |
| Fallback sites | `test_capacity_and_price_fall_back_to_the_business_date` | `capacity_for_mix(version, None, …)` and `price_party(version, …)` still resolve |
| Settings invariant | `test_global_timezone_settings_are_unchanged` | `TIME_ZONE == "UTC"`, `USE_TZ is True` |
| No rewrite | `test_no_stored_departure_dates_were_rewritten` | Stored `departure_date` and `created_at` unchanged after a queryset call under a shifted clock |

Result: `15 passed in 16.27s`.

## 7. Verification results

All commands were run with `DJANGO_ENV=test` (the dev profile raises production
throttle rates and fails TOTP setup, so it is not a valid test profile).

| Check | Command | Result |
|---|---|---|
| New tests | `pytest tests/test_business_time.py -q` | **15 passed** |
| Package/search/booking regression | `pytest tests/test_api_catalogue.py tests/test_publishing.py tests/test_pricing.py tests/test_api_pricing.py tests/test_bookings.py tests/test_unified_search.py tests/test_query_budgets.py -q` | **83 passed, 3 skipped** |
| Full suite | `DJANGO_ENV=test pytest -q` | **557 passed, 3 skipped in 104.07s** |
| Django system check | `manage.py check` | `System check identified no issues (0 silenced).` |
| Migration drift | `manage.py makemigrations --check --dry-run` | `No changes detected` (exit 0) |
| Global timezone | settings probe | `TIME_ZONE= UTC USE_TZ= True` |
| Whitespace | `git diff --check` | clean (exit 0) |
| Documentation | `scripts/verify_docs.py` | 61 files, 21 750 lines, **0 problems** |
| Working tree | `git status --short` | only the intended files before commit |

### Skipped tests — exact reasons

3 skipped, all pre-existing and identical to the baseline count before this
change (the earlier suite was 542 passed / 3 skipped; 542 + 15 new = 557):

```
SKIPPED [1] tests/test_query_budgets.py:45: no published package in the test database
SKIPPED [1] tests/test_query_budgets.py:57: no active hotel in the test database
SKIPPED [1] tests/test_query_budgets.py:69: no active destination in the test database
```

They are self-selecting budget probes inside their own isolated fixtures, not
failures, and this change neither added nor removed a skip.

### Database

MySQL **8.0.40** (`SELECT VERSION()`), engine `django.db.backends.mysql`,
database `atlas`, InnoDB — all database-dependent verification ran on MySQL, not
SQLite. No test was skipped or weakened to make the suite pass.

## 8. No migration was created

`makemigrations --check --dry-run` reports `No changes detected`. The change adds
no model, field, index, constraint or seeded row; `DateField` values are not
reinterpreted; `SiteSetting` is not used, so no data migration exists. No stored
UTC timestamp or stored date was modified (asserted in
`test_no_stored_departure_dates_were_rewritten`).

## 9. Global timezone settings unchanged

`atlas/settings.py` is not in the change set: `TIME_ZONE = "UTC"` and
`USE_TZ = True` remain, asserted both by `test_global_timezone_settings_are_unchanged`
and by the settings probe above. Storage and comparison stay UTC; only the
eligibility calendar date is Dhaka.

## 10. Excluded call sites were not touched

`git diff --name-only` for this commit lists only the four modified files in §3.
Confirmed by grep after the change:

- `apps/bookings/transitions.py` and `apps/bookings/services.py` — unmodified.
- `apps/packages/costing.py:125` still uses `timezone.localdate()`: its `as_of`
  is a costing/FX effective date, not eligibility, and OD-04 item 7 keeps
  unrelated date computations unchanged. It is recorded here deliberately so the
  remaining UTC-based date is a documented decision, not an omission.
- No other `timezone.localdate()` call in `apps/packages/` remains.
- The 21 remaining date sites project-wide are unchanged.

## 11. Business-rule regression

The full suite covers these; the checks below are the specific guarantees the
authorization named.

| Guarantee | Evidence |
|---|---|
| ON_REQUEST stays an enquiry, not instant-bookable | Discovery still lists ON_REQUEST departures (test above); the booking path's status guards are untouched |
| Instant Booking and Request a Quote unchanged | `test_bookings.py`, `test_api_bookings.py`, `test_api_quotes.py`, `test_booking_transitions.py` all pass in the full suite |
| Admin-published availability stays authoritative | No availability, capacity-rule or inventory code changed; `test_inventory.py`, `test_hotel_lifecycle.py` pass |
| Standalone hotel workflows unchanged | `test_hotel_lifecycle.py` passes; no hotel or booking code touched |
| No historical row rewritten | No migration, no data manipulation; asserted by test |

## 12. Remaining limitations and risks

1. **Booking cutoff does not exist yet** (A-06-11 / FUTURE-2A-01). The helper can
   serve it — `business_now()` gives the boundary instant — but implementing
   cutoff remains a separate authorized work item.
2. **`Asia/Dhaka` is fixed in code.** Changing the business zone is a code change
   with review, by design (OD-04 item 5). There is no operational toggle.
3. **Destination-local display is unchanged** and still owed under `BR-I18N-07`
   (OD-05 item 7). This change deliberately alters no rendered time.
4. **Eligibility is a lower bound.** `departure_queryset` excludes departures
   before the business date; exact-date matching is done by the caller's filter,
   which the new tests pin. No ±N window was introduced.
5. **Booking-lifecycle date checks and cancellation day counts** still use the
   UTC date. They were excluded from the approved scope; adopting the helper
   there needs separate authorization.
6. **No live browser verification.** This is a server-side date-boundary change
   with no template or API-contract change; the package-detail and API paths were
   exercised by the automated tests, not by clicking through a running site.

## 13. Stop point

PRE-2A-04 is implemented, tested, committed and packaged. No other work item was
started: PRE-2A-01, PRE-2A-02, PRE-2A-03, PRE-2A-05 and WP06.2a remain
untouched, and nothing was deployed.

**END OF PRE-2A-04 IMPLEMENTATION REPORT.**
