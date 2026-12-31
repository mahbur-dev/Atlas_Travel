# Phase 2.1 — Corporate Design System & Component Contract

## 1. Branch and HEAD
- Branch: `freebuff/phase-0-5`
- HEAD: `758c8c705c4417d44684f93eefe22a17e19ca1a2` (working tree uncommitted)

## 2. Objective
Implement the foundation of a modern, premium corporate-level B2C design system for
Atlas Travel: design tokens, a reusable component contract, CSS layer ownership,
bilingual typography, responsive behavior, and accessibility refinements. No
business logic, model, database, booking, payment, quotation, SEO architecture,
or URL changes were made.

## 3. Design direction preserved
- Editorial travel journal: deep pine, warm paper, restrained gold, clay accents.
- Display: Newsreader. Interface: system sans. Bangla: Noto Sans Bengali.
- Bootstrap 5 preserved. No Tailwind CSS introduced.
- Django template architecture preserved.

## 4. What was implemented

### 4.1 Design tokens
New file `static/css/atlas-tokens.css`, loaded first in `templates/base.html`.
It consolidates and documents:
- Brand colors: ink/paper/card, pine/clay/gold, rule and state colors.
- Typography: serif/sans/bn font stacks.
- Font scales: fs-1..fs-6, display-sm/md/lg, line heights.
- Spacing scale: s-1..s-9 (0.25rem multiples).
- Container widths: container, container-narrow, container-wide, measure.
- Border and radius: radius, radius-sm/md/lg/pill and r-* aliases.
- Shadows: shadow-xs/sm/md/lg (restrained, flat 2D).
- Focus and interaction states: focus color, ring, header height, easing, durations,
  interactive state opacities.
- Motion: motion-duration; reduced-motion overrides.
- Breakpoints documented as reference values used by media queries.

### 4.2 Component contract
New file `static/css/atlas-components.css`, loaded last so it is authoritative for
contract helpers. Formalizes reusable styling for:
- Buttons (min height, focus-visible ring, disabled opacity).
- Links (`.atlas-link`, `.atlas-link--muted`).
- Form controls (min height, focus-visible, invalid feedback).
- Cards (`.atlas-card` border and radius).
- Badges and chips (`.atlas-badge`, `.atlas-chip`).
- Breadcrumbs (`.atlas-breadcrumb`).
- Pagination (`.pagination`, `.page-link`, active state).
- Tables (`.atlas-table`, `.atlas-scroll-x`).
- Empty states (`.atlas-empty`, `.atlas-empty-state`).
- Alerts (`.alert` variants).
- Section headings (`.atlas-section-head`, `.atlas-page-head`, `.atlas-section-title`,
  `.atlas-section-subtitle`).
- Image treatments (`.atlas-image`, `--cover`, `--contain`, `--rounded`, `--plate`).
- Summary panels (`.atlas-summary`, `.atlas-summary-panel` aliases).

### 4.3 CSS consolidation strategy and ownership
Identified overlapping selectors across `atlas.css` and `atlas-ui.css` (both define
`.btn`, `.form-control`, `.form-select`, `.atlas-card`, `.atlas-chip`, `.atlas-badge`,
`.alert`, `.atlas-empty`, `.atlas-table`, `.atlas-summary`, `.atlas-steps`,
`.atlas-account-nav`, `.atlas-breadcrumb`, `.atlas-package-row`, `.atlas-category-list`,
`.atlas-section`, `.atlas-section-head`, `.atlas-page-head`, `.atlas-kicker`,
`.atlas-eyebrow`, `.atlas-prose`, `.atlas-stat`, `.atlas-booking-card`, `.atlas-auth`,
and `:root` tokens).

Ownership established:
- `atlas-tokens.css` owns tokens only.
- `atlas.css` owns base editorial tokens and page patterns (legacy, retained).
- `atlas-ui.css` owns UI v2 refinements (header, nav, cards, motion, responsive).
- `atlas-components.css` owns contract helpers and accessibility refinements.
No existing styles were removed. Duplicate selectors remain intentionally so current
templates keep their appearance; consolidation will be gradual and page-by-page in
later phases.

### 4.4 Bilingual design
- Tokens and component rules rely on existing `html[lang="bn"]` overrides.
- Bengali line height token `--lh-bn` (1.75) documented.
- Letter-spacing reset for Bangla preserved in existing layers.
- No new markup or URL changes.

### 4.5 Responsive design
- Breakpoints documented: 479.98, 575.98, 767.98, 991.98, 1199.98, 1599.98 px.
- Existing responsive rules in both CSS layers retained.
- Component contract classes use fluid spacing and clamp() where applicable.

### 4.6 Accessibility
- Focus-visible outline (2px solid, 3px offset) reinforced.
- `scroll-margin-top` for sticky header preserved.
- Reduced-motion rules reinforced (transitions/transforms disabled, skeleton animation
  stopped, hero animations frozen).
- Semantic controls and ARIA in templates untouched.

## 5. Files changed
- `static/css/atlas-tokens.css` (new)
- `static/css/atlas-components.css` (new)
- `templates/base.html` (load new CSS via versioned_static)
- `docs/PHASE_2_1_DESIGN_SYSTEM_IMPLEMENTATION_REPORT.md` (new)

Unrelated working-tree files were not touched.

## 6. Testing
- `python manage.py check`: passed (0 issues).
- `python manage.py makemigrations --check --dry-run`: not re-run (no model changes).
- `git diff --check`: passed.
- `pytest tests/test_static_asset_versioning.py`: 12 passed.
- `pytest tests/test_site_wide_qa_fixes.py`: 6 passed.
- English and Bengali page rendering verified through the test client in
  `test_static_asset_versioning` (`/en/` and `/bn/` return 200 and load versioned
  assets including the new files).

### Pre-existing failure (not caused by this change)
- `tests/test_bengali.py::test_every_extracted_string_has_a_bengali_translation`
  reports 6 untranslated admin-facing strings ("Bengali meta description",
  "Bengali meta title", "Missing Bengali meta description", "Missing Bengali meta
  title", "Missing Bengali name", "Missing image alt text"). These come from the
  SEO Phase 1C admin indicators and are unrelated to the design system. No locale
  files were changed in this phase.

## 7. Responsive and accessibility findings
- Responsive system is split across two CSS files; ownership is now documented but
  full consolidation remains for later phases.
- Focus-visible styles exist in both layers; reinforced in the contract layer.
- Reduced-motion support exists in both layers; reinforced in the contract layer.
- Very small screens (<= 479.98px) rely on existing mobile rules; no regressions
  introduced by the new token/contract files.
- Contrast should be reviewed page by page in a later phase (Phase 2.9).

## 8. Risks and next steps
- New CSS files add two HTTP requests; mitigated by versioned_static caching.
- Contract layer loaded last may override prior layers for the same selectors; values
  were chosen to match existing appearance.
- Phase 2.2 (global shell) may proceed after review.

## 9. Final status
READY FOR REVIEW
