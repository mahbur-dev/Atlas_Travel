# Atlas Design Foundation — Phase 1 Update

**Project:** Atlas — International Travel Package Marketplace
**Document:** `ATLAS_DESIGN_FOUNDATION.md`
**Date:** 2026-12-14
**Phase:** Phase 1 (Baseline Correction & Design Foundation)
**Status:** Living specification. Supersedes the token/component sections of
`docs/ATLAS_DESIGN_SYSTEM_SPEC.md` where they differ; the original remains the
reference for the 2D border language and the design-only guarantee.
**Scope:** Design-only. No business logic, API, database, booking, pricing, payment,
quote or availability behaviour changed.

---

## 1. Design principles (unchanged)

Destination first, price second. Total price, no surprises. Mobile first (390 px).
Works without JavaScript. Bilingual by design (Bengali tolerates 30% text growth).
Trust is a design element. Accessible by default (WCAG 2.1 AA). Flat 2D borders.
No 3D bevels, embossing or layered 3D shadows.

## 2. Implementation location (two-layer system)

- `static/css/atlas.css` — tokens + base component classes (single source of truth for
  colour, radius, elevation, typography, spacing, borders). Loaded first.
- `static/css/atlas-ui.css` — UI v2 redesign layer, loaded after `atlas.css`. Refines
  tokens (`--r-*`, `--shadow-*`, `--ring`, `--header-h`, `--ease-out`), header, nav,
  forms, cards, homepage, auth, account shell, footer, motion and responsive rules.
- `templates/base.html` — shell (topbar, sticky header, search, footer trust row).
- `templates/partials/_account_nav.html` — shared account navigation.

Bootstrap 5 remains the underlying framework and is restyled by both layers.

## 3. Colour and token summary

Core tokens live in `atlas.css` (`--atlas-ink`, `--atlas-teal`, `--atlas-amber`,
`--atlas-sand`, `--atlas-surface`, `--atlas-line`, `--atlas-border`, `--atlas-focus`,
etc.). The v2 layer adds aliases used by the new surfaces: `--pine`, `--ink`,
`--paper`, `--rule`, `--card`, `--fs-*`, `--dur`, `--container`, `--ease`. Dark surface
variant (`[data-bs-theme="dark"]`, `.atlas-dark-surface`) adapts the same geometry.

## 4. 2D border language (authoritative, unchanged)

Single 1 px line, `--atlas-radius-lg` 12 px (card/panel/modal), `--atlas-radius-sm` 8 px
(button/input), `--atlas-radius-xs` 6 px (small). Border colour `--atlas-border-strong`
`#bfc9cc` on light surfaces, `--atlas-border-on-dark` `#3a4a50` on dark. Restrained
elevation only. Focus ring `0 0 0 3px rgba(13,148,136,.28)` plus 3 px outline.
Forbidden: multi-layer bevel gradients, inset highlight lines, raised/recessed edges,
embossed text, layered 3D shadows.

## 5. Typography

Sans: `"Segoe UI", system-ui, -apple-system, "Helvetica Neue", Arial, sans-serif`
(`--atlas-font-sans`). Bengali pages use Hind Siliguri subset. Scale `--atlas-fs-xs`
.75rem to `--atlas-fs-3xl` clamp(2.1rem, …, 3.6rem). Headings weight 800,
letter-spacing -.02em. Body line-height 1.6; max prose width 68ch.

## 6. Spacing and breakpoints

Scale `--atlas-space-1` (.25rem) to `--atlas-space-8` (4rem), multiples of .25rem.
Tested widths: 360, 390, 430, 768, 1024, 1280, 1440, 1920 px. Mobile-first.
Sticky price bar on mobile; filters collapse to drawer below 992 px.

## 7. Header and navigation (Phase 1 responsive fix)

- Sticky header, height `--header-h` 68 px, blurred background.
- Brand: full name (`.atlas-brand-name`) on widths >= 420 px; short word
  (`.atlas-brand-short`) on phones <= 419.98 px, so the header never truncates or
  crowds. No ellipsis truncation on the brand.
- Primary nav links carry `aria-current="page"` on the active route.
- Mobile drawer links carry `aria-current="page"` on the active route.
- Header search is a pill container, max 260 px, collapses gracefully.
- No horizontal overflow at any tested width (verified in browser).

## 8. Account navigation

- Shared partial `templates/partials/_account_nav.html`, rendered on dashboard, profile,
  settings, bookings, quotes and notifications pages.
- Links: Dashboard, My Trips, My Enquiries, Notifications, Profile, Settings.
- Active link gets `.active` and `aria-current="page"`.
- On phones (max-width 419.98 px) the nav becomes a single horizontal scroll row
  (`flex-wrap: nowrap; overflow-x: auto`, hidden scrollbar, `white-space: nowrap`,
  `flex: 0 0 auto` per link) instead of wrapping or clipping.

## 9. Section heads

- `.atlas-section-head` uses `flex-wrap: wrap` with `row-gap: .5rem` and
  `align-items: flex-end`, so long titles (especially in Bengali) wrap instead of
  overflowing.

## 10. Footer

- Footer brand (`.atlas-footer-brand`) wraps on narrow widths instead of clipping.

## 11. Component inventory

Inherits the inventory from `ATLAS_DESIGN_SYSTEM_SPEC.md` §8, plus:
- Account shell: `.atlas-account-nav` (scroll row on phones).
- Auth shell: `.atlas-auth` (+ wide), pages wrapped in `<div class="atlas-auth-page">`.
- Short brand: `.atlas-brand-name`, `.atlas-brand-short`.

## 12. Motion and accessibility

- Durations 120/180/280 ms; easing `cubic-bezier(.22,.61,.36,1)`.
- `prefers-reduced-motion` disables transitions and transforms.
- Skip link, landmarks, one h1, labelled forms, `aria-invalid`, visible focus ring,
  `lang` per page, reduced motion, tables with scope/captions, modals focus-trapped.
- Bengali translation coverage: 1085/1085 strings translated (strict check passes).

## 13. Auth pages

Auth templates (`login.html`, `signup.html`) wrap their content in
`<div class="atlas-auth-page">` so the page-level class is applied without a
hardcoded body class. The body_class block was removed.

## 14. About and Contact

- Routes: `core:about`, `core:contact` (real views in `apps/core/views.py`).
- `ContactForm` in `apps/core/forms.py` validates and sanitises; delivery via Django
  email backend to `ATLAS["SUPPORT_EMAIL"]`. Honeypot field `company` blocks bots.
- About page shows only verified, repository-backed facts; company-specific facts are
  listed as owner input required (registered name, registration number, address,
  founding year, team size, trade licences, memberships, insurance, brand story,
  photography, press assets). No invented company facts.
- Support is via the existing contact form and verified email only; no phone or
  WhatsApp details are invented.

## 15. Verification (Phase 1)

- Translation strict check: `python scripts/extract_i18n.py --check` -> 1085 strings,
  1085 translated, 0 missing.
- Test suite: 759 passed, 65 skipped, 0 failed (run without `DJANGO_ENV`).
- Responsive: no horizontal overflow at 360/390/430/768/1024/1280/1440/1920 on public
  pages; off-canvas drawer false positives excluded.
- Screenshots: `qa_artifacts/phase1/` (header-home-*, about-360-full.png,
  contact-390-full.png, dashboard-390-full.png, profile-360-full.png, etc.).

## 16. Design-only guarantee

This work touches presentation only: CSS (`atlas.css`, `atlas-ui.css`), templates
(markup/class changes) and documentation. No models, migrations, views' business logic,
API contracts, booking/quote/payment/availability logic or data were modified.
Hero V5 structure preserved.
