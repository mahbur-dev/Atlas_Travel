# Phase 2.11C-R — Atlas Official Brand Color Remediation Report

**Project:** Atlas Travel Marketplace (Django 5.2 + Bootstrap 5, Atlas design tokens)
**Branch:** `freebuff/bdc2441bbbe2116719f56778`
**Type:** Brand color remediation (follows read-only audit `docs/PHASE_2_11C_BRAND_COLOR_COMPLIANCE_AUDIT_REPORT.md`)
**Date:** 2026-12-31
**Status:** READY FOR REVIEW

No business logic, URLs, API contracts, DB records or migrations were changed. No commit/push/deploy performed.

## 1. Approved palette (source of truth)

| Role | Name | Hex |
|---|---|---|
| Primary | Blue | `#1C5CDD` |
| Accent | Red | `#D60F0F` |
| Surface | White | `#FFFFFF` |

## 2. Finding IDs resolved

| ID | Severity | Finding | Resolution |
|---|---|---|---|
| H-01 | High | Warm-paper surfaces dominate UI | `--paper/--card/--rule` redefined to white/neutral grays across canonical + duplicate tokens and fallbacks |
| H-02 | High | `--ink-3` contrast borderline (4.51:1) | Darkened to `#5f6368` (6.05:1 on white) |
| M-01 | Medium | Pine ink neutrals define all text | `--ink/--ink-2/--ink-3` converted to neutral grays |
| M-02 | Medium | Non-approved blues in hero premium gradient | Rebuilt from `#1447b8`/`#1C5CDD`/`#3b7ddd` |
| M-03 | Medium | Inline template hues (pine-derived) | Replaced in `destinations/detail.html`, `auth/login.html`, `auth/signup.html` |
| M-04 | Medium | Gold decorative accent retained | `--gold` neutralised to `#6b7280`; `--gold-soft` to `#f3f4f6` |
| M-05 | Medium | Bootstrap `text-danger` for required markers | `.text-danger` overridden to `--accent` `#D60F0F` |
| M-06 | Medium | Unused red classes | Retained; colors already `--accent` |
| M-07 | Medium | Red accent under-applied | Required markers now red; existing red surfaces retained |
| M-08 | Medium | Auth aside kicker contrast | Kicker set to `#ffffff` (high contrast) |
| M-09 | Medium | Stale fallback hexes | Updated in all four CSS layers |
| L-01 | Low | Old teal leftover | Replaced with `--primary`/`rgba(28,92,221)` |
| L-03 | Low | Unused red classes (dup) | Retained (merged) |

L-02 (missing `/favicon.ico`) is **not** addressed in this remediation (out of color scope; documented as remaining).

## 3. Files changed

| File | Change |
|---|---|
| `static/css/atlas-tokens.css` | Canonical token redefinition (ink, paper, card, rule, gold) |
| `static/css/atlas.css` | Duplicate `:root` redefinition; inline hex fallbacks; hero gradients; plate-mark; footer/topbar/auth surfaces; placeholders |
| `static/css/atlas-ui.css` | Header/footer/topbar/auth surfaces; plate-mark gradient; promo/editorial overlays; cta-band kicker |
| `static/css/atlas-components.css` | Fallback hexes; `.text-danger` override to `--accent` |
| `templates/destinations/detail.html` | Inline pine chip colors → `atlas-chip-brand` |
| `templates/auth/login.html` | Inline kicker color → `#ffffff` |
| `templates/auth/signup.html` | Inline kicker color → `#ffffff` |

Screenshots captured: `docs/phase2_11c_r_home_en.png`, `docs/phase2_11c_r_login_en.png`, `docs/phase2_11c_r_contact_en.png`, `docs/phase2_11c_r_hotels_en.png`, `docs/phase2_11c_r_packages_en.png`, `docs/phase2_11c_r_home_bn.png`.

## 4. Updated token definitions

`static/css/atlas-tokens.css` and `static/css/atlas.css` (duplicate) `:root`:

```css
--ink: #1a1a1a;
--ink-2: #4b5563;
--ink-3: #5f6368;   /* darkened for WCAG AA on white */
--paper: #FFFFFF;
--paper-2: #f3f4f6;
--paper-3: #e5e7eb;
--card: #FFFFFF;
--card-2: #f9fafb;
--gold: #6b7280;
--gold-soft: #f3f4f6;
--rule: #e5e7eb;
--rule-strong: #d1d5db;
```

Brand tokens unchanged: `--primary #1C5CDD`, `--primary-dark #1447b8`, `--primary-soft #e8eeff`, `--accent #D60F0F`, `--accent-dark #a80c0c`, `--accent-soft #fde8e8`, `--surface #FFFFFF`.

## 5. Red accent placements

- Required-field asterisks in `templates/core/contact.html` and `templates/quotes/request.html` now render in official red via `.text-danger { color: var(--accent); }`.
- Existing red surfaces retained: `btn-atlas-amber` (hotel search, package quote buttons), `.atlas-search-row-icon--activity`, `.atlas-chip-clay`, `.atlas-kicker--accent`.
- Blue remains the primary action color.

## 6. Neutral palette decisions

- Text: `#1a1a1a` (primary), `#4b5563` (secondary), `#5f6368` (muted).
- Surfaces: white `#FFFFFF` primary; `#f3f4f6`/`#f9fafb` secondary; `#e5e7eb` tertiary.
- Borders: `#e5e7eb` (rule), `#d1d5db` (rule-strong).
- Footer/topbar/header backgrounds converted from pine `#0c2f26`/`#0e2a32` to `--primary-dark` `#1447b8`.
- Hero/premium gradients rebuilt from approved blue variants.

## 7. Contrast results (WCAG 2.2 AA)

| Combination | Ratio | Threshold | Result |
|---|---|---|---|
| `--ink #1a1a1a` on white | 17.40:1 | 4.5 | PASS |
| `--ink-2 #4b5563` on white | 7.56:1 | 4.5 | PASS |
| `--ink-3 #5f6368` on white | 6.05:1 | 4.5 | PASS |
| `--ink-3 #5f6368` on `#f3f4f6` | 5.50:1 | 4.5 | PASS |
| `--ink-3 #5f6368` on `#f9fafb` | 5.79:1 | 4.5 | PASS |
| White on `--primary #1C5CDD` | 5.79:1 | 4.5 | PASS |
| White on `--accent #D60F0F` | 5.34:1 | 4.5 | PASS |
| White on `--primary-dark #1447b8` | 8.01:1 | 4.5 | PASS |
| White on `--accent-dark #a80c0c` | 7.71:1 | 4.5 | PASS |
| Auth kicker `#ffffff` on `--primary-dark` | 8.01:1 | 4.5 | PASS |

## 8. Semantic color preservation

Legitimate semantic tokens retained unchanged: `--ok/--ok-soft`, `--warn/--warn-soft`, `--danger/--danger-soft`, Bootstrap `bg-success/bg-warning/bg-info`, alert variants. Bootstrap `text-danger` aligned to official red (was `#dc3545`, now `#D60F0F`) for required markers only.

## 9. Verification

- Django system check: passed (only pre-existing cache path warning).
- Tests: `tests/test_browser_b2c.py`, `tests/test_bengali.py`, `tests/test_static_asset_versioning.py` → 22 passed, 18 skipped.
- `git diff --check`: passed (no whitespace errors).
- Internal browser: pages rendered without console errors; screenshots captured for EN home, login, contact, hotels, packages, BN home.

## 10. Remaining issues

- L-02: `/favicon.ico` 404 remains (out of color scope).
- Hero SVG partial `templates/core/_hero_bg.html` retains non-brand illustration hues; only CSS-level hero gradients and plate-mark were converted. Full SVG recolor is a larger illustration task left for a follow-up.
- Responsive breakpoints and catalogue detail/booking/portal/authenticated screens were not visually verified (no seeded data / no test account / no viewport emulation), consistent with prior phases.
- `--gold` token name retained for compatibility but value neutralised; consider renaming in a future cleanup.

## 11. Final status

**READY FOR REVIEW.**

No Phase 2.12 work started. No commit or push performed.