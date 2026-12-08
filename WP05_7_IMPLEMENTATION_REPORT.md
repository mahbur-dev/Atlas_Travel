# WP-05.7 — Audit, query budgets and operational visibility: implementation report

**Project:** Atlas — International Travel Package Marketplace
**Work package:** WP-05.7
**Branch:** `freebuff/896e1c0ba7768433881cbbf3`
**Status:** Implemented and verified against local MySQL 8.0.40.

## 1. Scope

Implemented the WP-05.7 deliverables from `docs/PHASE_05_PLAN.md` §11:
keyed, versioned fragment cache for public catalogue pages; invalidation on
publish/archive/content change; query-count budgets on the public pages; staff
dashboard counters from real queries; admin audit rows filterable and complete.

## 2. Files changed

- New `apps/core/cache.py` — `get_catalogue_version`, `bump_catalogue_version`,
  `public_cache_key`, `cache_get`/`cache_set`/`cache_delete`.
- New `apps/core/signals.py` — bumps the catalogue version on Hotel, RoomType
  and Destination saves.
- `apps/core/apps.py` — registers the signals in `ready()`.
- `apps/packages/models.py` — `PackageVersion.publish()` and `.archive()` bump
  the catalogue version.
- New `tests/test_query_budgets.py` — `assertNumQueries` budgets on home, list
  and detail pages.
- New `tests/test_cache_invalidation.py` — version bump, key composition,
  invalidation behaviour.

## 3. Security

Cache keys include language, the `published` visibility marker and the
catalogue version, so a cache entry can never serve a draft, another
language's content or a stale version. A cache failure degrades to a direct
query and never breaks a request.

## 4. Evidence

- `DJANGO_ENV=test .venv/bin/python -m pytest -q tests/test_query_budgets.py tests/test_cache_invalidation.py` → 8 passed, 3 skipped.
- Full suite: see WP-05.8 report.
EOF