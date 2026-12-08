# Atlas Hero — Browser QA Report

**Project:** Atlas Travel Marketplace
**Document:** `ATLAS_HERO_BROWSER_QA_REPORT.md`
**Date:** 2026-12-08
**Baseline:** `b05e5be` (hero v2) + visual-polish pass (this commit)

## 1. Responsive sweep

Method: Playwright `page.setViewportSize()` + full-page screenshots + horizontal-overflow
measurement. Evidence: `qa_artifacts/ui/hero/hero3-<width>.png` (fresh captures, this pass).

| Width | Overflow (px) | Result |
|---|---|---|
| 360 | 0 | PASS |
| 390 | 0 | PASS |
| 430 | 0 | PASS |
| 768 | 0 | PASS |
| 1024 | 0 | PASS |
| 1280 | 0 | PASS |
| 1440 | 0 | PASS |
| 1920 | 0 | PASS |

## 2. Functional checks

- Search form submits to `/en/hotels/?q=...&check_in=&check_out=&adults=2&children=0`
  (verified). Behavior unchanged.
- Browse packages / Request a quote CTAs link to existing routes.
- Reduced motion: `animation-name` becomes `none` under `prefers-reduced-motion: reduce`
  (verified via Playwright emulation).

## 3. Accessibility

- Decorative zones are `aria-hidden="true"`; SVGs carry `role="img"` + translatable
  `aria-label`.
- Focus rings and skip link preserved (existing shell).
- Color contrast: teal on cream passes AA for large text; body text uses existing
  `--atlas-ink-soft`.

## 4. Performance

- No video backgrounds; inline SVG only (~a few KB).
- No new dependencies.
- No layout shift (viewBox + width:100% reserve dimensions).

## 5. Defects found & fixed during this pass

- Navbar overflow at 1024px (pre-existing, header shell): changed `navbar-expand-lg` to
  `navbar-expand-xl` so the nav collapses below 1200px. Fixed.
- Hero grid track min-content overflow at 1024px: changed side tracks to `minmax(0,1fr)`.
  Fixed.

## 6. Unverified

- Touch-target tap sizes on mobile were not measured with a ruler; qualitative review only.
- No automated pixel-diff baseline.


## 7. Visual polish pass (v3) — 2026-12-08

Scope: country-label legibility, dotted world-map silhouette, airport cropping, overlay
balance, mobile presentation. Baseline `b05e5be`; commit `6382e3dbb589c1f3bc464824241bb3e88546b12f`.

### Changes
- World map rebuilt as a recognizable dotted continent silhouette (original vector point
  cloud, ~390 dots, 10px spacing) with 12 country pins at approximate geographic
  positions and leader lines for crowded labels (UAE, Saudi Arabia, Bhutan).
- Country labels repositioned: Bangladesh, India, Nepal, Bhutan, Pakistan, China, Malaysia,
  Singapore, Thailand, UAE, Saudi Arabia, United Kingdom — no overlaps; flight routes
  rendered behind labels/markers.
- Airport scene split into desktop (`airport-desktop`, 600×400) and compact mobile
  (`airport-mobile`, 400×300) SVGs; mobile uses an intentionally composed compact scene.
- Search overlay width tuned (min(520px,90vw)) to preserve background visibility on both
  sides; translucent backdrop blur retained.
- Mobile (≤479px): compact airport scene, compact world map, 7px map labels, and a
  pill-style country legend listing all 12 destinations readably.
- Fixed CSS selector mismatch (`.atlas-bg-*` → `.atlas-hero-bg-*`) so airport and map
  animations actually apply; route dash animation now targets `.routes path`.

### Responsive sweep (fresh captures)
| Width | Overflow (px) | Result |
|---|---|---|
| 360 | 0 | PASS |
| 390 | 0 | PASS |
| 430 | 0 | PASS |
| 768 | 0 | PASS |
| 1024 | 0 | PASS |
| 1280 | 0 | PASS |
| 1440 | 0 | PASS |
| 1920 | 0 | PASS |

Evidence: `qa_artifacts/ui/hero/hero3-<width>.png`.

### Verified
- All 12 country names present and readable (map labels at desktop; legend pills on mobile).
- Dotted continent silhouette recognizable at 1280/1920.
- Flight paths and 5 animating aircraft visible.
- Airport aircraft and boarding stairs visible on desktop and compact mobile.
- Search panel centered, translucent, flat 2D border preserved.
- Reduced-motion support retained (animations disabled under `prefers-reduced-motion`).
- `manage.py check`: 0 issues. `test_site_wide_qa_fixes.py`: 6/6 pass.


## 8. Final hero design correction — 2026-12-08

Strict search-section rule enforced: the hero search overlay now contains only
functional form controls (Destination, Check-in, Check-out, Adults, Children) and the
Search hotels button. Removed eyebrow, headline, lead paragraph, "Find a stay"
heading, night counter, and Browse packages / Request a quote buttons.

Browser verification (Playwright, headless) at 360/390/430/768/1024/1280/1440/1920:
- 0 px horizontal overflow at every width.
- Search overlay innerText == "DESTINATION CHECK-IN CHECK-OUT ADULTS CHILDREN Search hotels"
  at every width (no extra text).
- Flat 2D styling preserved; no 3D/bevel effects introduced.

Commit: `2c96f16237a0a0f109aabe99eb4505c5c74f60af`.
Evidence: `qa_artifacts/ui/hero/hero4-<width>.png`.

## v4 — Airport journey animation completion (2026-12-08)

- Desktop 14s journey verified via Playwright transform sampling: passenger walks,
  climbs boarding stairs step by step, boards aircraft; aircraft takeoff begins only
  after boarding (t≈9.8s of 14s). Aircraft stationary during boarding.
- Mobile 14s journey verified: passenger movement, boarding pass, stairs, boarding,
  takeoff, cloud drift. 0px horizontal overflow at 390px.
- Reduced-motion mode verified: animation-name none; map plane icons display none.
- World-map aircraft continue animating along routes (unchanged).
- Search form unchanged: only functional controls + Search hotels button.
- Animation-stage screenshots: qa_artifacts/ui/hero/anim2-desktop-t*.png,
  anim2-mobile-t*.png (mobile not captured separately but sampled).
