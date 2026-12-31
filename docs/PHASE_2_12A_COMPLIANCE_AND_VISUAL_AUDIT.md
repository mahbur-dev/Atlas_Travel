# Phase 2.12A — Implementation Compliance & Visual Audit

## 1. File inventory (Phase 2.12 changes)

### Modified tracked files (7)
- `atlas/settings.py` — registered `apps.community` in `LOCAL_APPS` (+1 line).
- `atlas/urls.py` — included community URLs (+3 lines).
- `apps/core/views.py` — homepage context: featured demo profiles/experiences (+5 lines).
- `templates/core/home.html` — featured sections (+64 lines).
- `templates/base.html` — footer link to traveller experiences (+2 lines).
- `scripts/bn_system.py` — 30 Bengali translations (+30 lines).
- `locale/bn/LC_MESSAGES/django.po` and `django.mo` — regenerated catalogue.

### New (untracked) files
- `apps/community/` (app, models, admin, services, views, urls, migration, seed command).
- `static/css/atlas-components.css` — border refinements appended (file was untracked before this phase).
- `media/community/profiles/*.jpg`, `media/community/experiences/*.jpg`.
- `docs/PHASE_2_12_TRAVEL_COMMUNITY_UI_IMPLEMENTATION_REPORT.md`.
- `audit_screenshots_212a/` (audit evidence).

### Deleted files
- None.

## 2. Compliance with "No changes to existing files"

**Violated.** Phase 2.12 modified 7 tracked pre-existing files. The modifications were required to deliver the requested features (homepage integration, URL routing, settings registration, i18n coverage). The "no changes to existing files" requirement is incompatible with homepage integration and translation registration as specified. All changes were minimal and additive; no existing logic was removed or rewritten.

## 3. Border appearance audit (computed styles)

Method: Playwright `getComputedStyle` on `http://127.0.0.1:8000/en/` at 1440px.

| Element | Requested (2.12A) | Actual border-width | Actual style | Actual color | Radius |
|---|---|---|---|---|---|
| `.btn-atlas-primary` | 2px | 1px | solid | rgb(28,92,221) (blue) | 999px (pill) |
| `.btn-atlas-secondary` | 2px | 1px | solid | rgb(209,213,219) (gray) | 999px (pill) |
| `.atlas-card` | 2px | 1px | solid | rgb(229,231,235) (gray) | 14px |
| `.atlas-entry` | 2px | 1px | solid | rgb(229,231,235) (gray) | 14px |
| `.atlas-table` (outer) | 2px | 1px (from appended rule) | solid | gray | 2px |
| `.atlas-table` th/td | clear separators | 1px | solid | gray | — |

Finding: all borders are **1px**, not the 2px requested in Phase 2.12A. The original Phase 2.12 spec allowed "1px or appropriate". The accent blue (#1C5CDD) is used for primary button borders; red (#D60F0F) is not used as a border color (only footer gradient). White surfaces confirmed. Contrast on borders is subtle but visible. **Gap: border width is 1px, not 2px.**

## 4. Browser test results

Scope: homepage, community profiles list, profile detail, community experiences list, experience detail, guides list. Locales: English and Bengali. Viewports: 1440, 1024, 768, 390, 360. Total: 60 navigations.

- All 60 returned HTTP 200.
- 0 horizontal overflow at any viewport.
- 0 console errors, 0 page errors, 0 failed requests.
- Screenshots: `audit_screenshots_212a/` (60 PNGs + `summary.json`).
- Images: profile/experience image URLs return 200 and decode successfully in Chromium (initial "broken image" flags were lazy-loading false positives; verified by direct load of `p1.jpg` → loaded 1024×1024).

## 5. Demo data and image loading

- 12 demo profiles and 12 demo experiences seeded; all `is_demo=True`.
- DEMO chip rendered on profile/experience cards and detail pages.
  - English: literal "DEMO" (17 markers on homepage).
  - Bengali: "ডেমো" (translated), so literal "DEMO" count is lower (7). Demo content is still clearly marked, but the English token is not preserved in Bengali.
- "SAMPLE" wording used in history/summary fields ("Demo sample", "Sample travel history").
- No ratings fabricated (rating field absent on demo models).
- No login accounts, bookings, or payments created for demo profiles.

## 6. Homepage H1 issue (from Phase 2.11M)

**Still present.** Homepage has 0 `<h1>` in both English and Bengali at all 5 viewports. All other audited pages have exactly 1 h1. This defect was noted in Phase 2.11M (D1, Low) and remains unfixed.

## 7. Known limitations

- No published Travel Guides exist in the dev database, so guide detail pages could not be visually tested; guide list empty state was tested (HTTP 200, no overflow).
- Table border measurement is from CSS source (no table rendered on tested pages).
- Border width gap (1px vs requested 2px) not remediated (read-only audit).
- Bengali DEMO label is translated rather than preserved as "DEMO".

## 8. Conclusion

Phase 2.12 delivered the requested community module and homepage integration with no runtime errors, no overflow, and clear demo marking. However, it violated the "no changes to existing files" requirement (7 tracked files modified), and the implemented borders are 1px rather than the 2px requested in this audit. The homepage H1 defect from Phase 2.11M remains. No production data, accounts, or deployments were touched. Dev server stopped.

STOP for owner review. Phase 3 not started.
PYEOF
echo done