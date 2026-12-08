# WP06.1 — Unified Discovery and Search: Implementation Report

**Date:** 2026-12-05
**Branch:** `freebuff/896e1c0ba7768433881cbbf3`
**Work package:** WP06.1 only (A-06-1 APPROVED). **Owner accepted WP06.1 on 2026-12-05.** WP06.2a and later remain blocked.

## Summary

Implemented unified discovery across destinations, packages and hotels using
existing catalogue data only. No new models or migrations. No review filters,
activity search, map or external search provider.

## Changes

- `apps/core/search.py` (new): `unified_destinations`, `unified_packages`,
  `unified_hotels` (5 preview items each) and `autocomplete_suggestions`
  (max 8, min 2 chars, relevance ordering).
- `apps/core/views.py`: `unified_search` view (`core:search`).
- `apps/core/urls.py`: `search/` route.
- `apps/core/api_search.py` (new): `AutocompleteAPIView` at
  `/api/v1/search/autocomplete/` (throttled `search` scope, AllowAny).
- `apps/core/api_urls.py`: route registration.
- `templates/core/search.html` (new): responsive grouped results, empty state,
  view-all links carrying query, featured content on empty query.
- `apps/destinations/services.py`, `apps/packages/services.py`,
  `apps/hotels/services.py`: extended `icontains` filters to `name_bn` and
  related BN fields.
- `scripts/bn_ui.py`: 10 new Bengali translations; regenerated `.po`/`.mo`.
- `tests/test_unified_search.py` (new): 15 tests.
- Docs: `PHASE_STATUS.md`, `README.md`, `PHASE_06_PLAN.md` updated.

## Acceptance criteria verification

- Unified page grouped results: yes (test_unified_page_renders_grouped_results).
- Preview cap 5: slicing in helpers.
- Autocomplete min 2 chars: yes (test_autocomplete_min_length_two).
- Autocomplete max 8: yes (test_autocomplete_max_eight).
- Unified page <= 15 queries: yes (test_unified_page_query_budget).
- Autocomplete <= 6 queries: yes (test_autocomplete_query_budget).
- URL state preserved: yes (test_url_state_preserved).
- Empty states: yes (test_unified_no_results_empty_state).
- Visibility (no drafts/inactive): yes (test_visibility_*).
- EN/BN: yes (test_bengali_search_page_renders; Bengali test suite).

## Final QA completion (2026-12-05)

Implementation commit remains `9df6956`. Focused QA fix commit: `d979d9c`.

### Full regression

- `DJANGO_ENV=test .venv/bin/python -m pytest -q`: **535 passed,
  3 skipped in 110.38s**, exit 0. Baseline before WP06.1 was 520 passed,
  3 skipped; the 15 new tests account for the delta.
- `manage.py check`: no issues.
- `makemigrations --check --dry-run`: no changes.
- `spectacular --validate`: **0 errors** (26 warnings, pre-existing enum/type
  hints), exit 0.
- `scripts/verify_docs.py docs`: **0 problems** (44 files).
- Bengali test suite: passes, 0 untranslated strings.

### Full browser QA harness

`FONTCONFIG_FILE=... LD_LIBRARY_PATH=... PLAYWRIGHT_BROWSERS_PATH=...
.venv/bin/python scripts/browser_qa.py` on a cleanly seeded dev database:

| Result | Value |
| --- | --- |
| Journeys | **32/32 passed, 0 failed** |
| Checks/assertions | **212/212 passed** |
| Screenshots | **130** |
| Max horizontal overflow | **0 px** |
| Console errors | **0** |
| Viewports | 360, 390, 768, 1024, 1440 |

Journey coverage: J1 admin creates property; J2 admin creates and publishes
package; J3 customer search; J4 package booking + sandbox payment + invoice PDF;
J5 hotel booking, cancellation and refund; J6 quote request → staff price →
acceptance → booking; J7 agency B2B price and booking; J8 admin verification of
bookings, payments, refunds, reservations, invoices, credit notes. The same run
exercises authentication, customer portal (`/booking/my/`, `/quotes/mine/`) and
agency dashboard.

### EN/BN search responsiveness re-check

20 page checks on final code (5 widths × EN search, BN search, empty query and no
match): **0 px overflow, 0 console errors**. Language switching and fallback are
covered by the full pytest suite.

### QA fixes made during final review

1. **J7 fixture isolation (`scripts/browser_qa.py`).** The five viewports each
   created an agency booking of 116,033.60 against one shared 500,000 limit; the
   fifth viewport exceeded the limit (4 × 116,033.60 = 464,134.40 outstanding).
   The harness now deactivates the previous QA membership and creates a uniquely
   named QA agency with the same 500,000 limit for each J7 viewport. Credit is
   still authorised for every booking, and `tests/test_agencies.py` still covers
   limit enforcement. This is fixture isolation, not a relaxed assertion.
2. **OpenAPI annotations (`apps/core/api_search.py`,
   `apps/notifications/api_views.py`).** The autocomplete response now has
   explicit serializer classes; the two notification POST views declare
   `request=None`. This removed 3 schema errors (1 new, 2 pre-existing) without
   changing runtime behaviour. No test was skipped, hidden or weakened.

## Not tested / not implemented / environment notes

- No broken-link crawl of every page was run; every internal link used by the 32
  journeys resolved, and the harness reported no broken navigation.
- No separate Bengali browser journey beyond the 20 EN/BN search-page checks;
  Bengali catalogue/booking behaviour is covered by the full pytest suite.
- WP06.2a and later not implemented. A-06-8..A-06-15 are approved for future
  planning only; implementation is not authorized. A-06-2..A-06-5 remain
  pending where applicable.
- No autocomplete debouncing (frontend concern, not implemented).
- Activity search deliberately omitted.
- Playwright required the repository's vendored fontconfig/browser libraries and
  `PLAYWRIGHT_BROWSERS_PATH`; without them Chromium fails to launch. The exact
  command is in `README.md`.
- The harness creates uniquely named QA rows in the dev database, so the dev
  database was flushed and reseeded before the final run and must be reset before
  a repeat full run.

## Acceptance and reconciliation

- Owner accepted WP06.1 on 2026-12-05 based on the final QA report above.
- The package-led business-model reconciliation
  (`docs/PHASE_06_BUSINESS_MODEL_RECONCILIATION.md`) changes no WP06.1 code
  and does not rewrite this accepted implementation.
- A-06-8 is approved for package accommodation discovery, but the accepted
  customer-facing Hotels group is unchanged. Any future removal or relabelling
  requires a separately approved discovery revision and its own gate.
- A-06-9..A-06-15 approve future scope only; no implementation is authorized.

## Strict stop

WP06.1 accepted and preserved. A-06-8..A-06-15 are recorded as approved scope,
not implementation. Stopping; no WP06.2a work has started and no code or scope
change is authorised by this report.
