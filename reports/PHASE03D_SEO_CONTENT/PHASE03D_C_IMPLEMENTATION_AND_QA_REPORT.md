# Phase 03D-C Implementation and QA Report

## Scope

Phase 03D-C adds two admin-facing visibility features to Atlas Travel Marketplace,
with no schema changes:

1. A BlogPost content-completeness column in the CMS admin, reusing the existing
   `_publication_errors()` rules.
2. A Package publish-readiness column in the packages admin, reusing the existing
   `version_readiness()` logic on the latest version.

No migrations, model fields, tables, or business-rule changes were made.

## Changes

### `apps/cms/admin.py`
- Added `content_completeness` / `content_completeness_display` list column and
  readonly field on `BlogPostAdmin`.
- Reuses `BlogPost._publication_errors()`; returns `OK` when complete, otherwise
  the missing field keys.
- Added `completeness` / `completeness_display` aliases for compatibility.

### `apps/packages/admin.py`
- Added `publish_readiness` / `publish_readiness_display` list column and
  readonly field on `PackageAdmin`.
- Reuses `version_readiness()` on the latest version (by `version_number`);
  handles packages with no versions (`No versions`).
- Added `readiness` / `readiness_display` aliases for compatibility.
- `PackageAdmin` queryset now prefetches versions with days, hotel components,
  cost sheet, components, and pricing to avoid N+1 queries.

### i18n
- Added Bengali translations for new admin strings in `scripts/bn_system.py`.
- Regenerated `locale/bn/LC_MESSAGES/django.po` and `django.mo` with `polib`
  (GNU gettext tools are not installed).

### Dev data
- Seeded two BlogPost records (`QA Guide`, `Incomplete Guide`) for browser QA.

## Tests

- `tests/test_phase03d_c.py`: 17 tests, all pass.
- Full regression: 676 passed, 3 skipped, 0 failed.
- Django system check: 0 issues.
- Migration drift check: no changes detected.
- Strict i18n check: 773 strings, 773 translated.

## Browser QA

Desktop screenshots saved under `qa_artifacts/phase03d_c/`:

- `blogpost_changelist_desktop.png`, `blogpost_changelist_desktop2.png`
- `package_changelist_desktop.png`
- `blogpost_change_desktop.png`
- `blogpost_audit_tab_desktop.png`
- `package_change_desktop.png`, `package_publishing_tab_desktop.png`

Verified:
- BlogPost changelist and change form show the new completeness column/field.
- Package changelist and Publishing tab show the new readiness column/field.
- Audit tab displays `Incomplete: meta_title, meta_description` for the
  incomplete guide.
- Publishing tab displays `Ready` for the ready package.

## Commits

Local commits only; no push or deploy performed.