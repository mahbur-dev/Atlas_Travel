# Phase 2.1 — Acceptance Review Report (READ-ONLY)

## 1. Review metadata

- Repository: mahbur-dev/Atlas_Travel
- Branch: `freebuff/phase-0-5`
- HEAD: `758c8c705c4417d44684f93eefe22a17e19ca1a2`
- Working tree: uncommitted changes present; no files were modified by this review.
- Review type: read-only acceptance review. No code, .env, database, stage, commit, push, deploy or restart actions were performed.
- Primary deliverable reviewed: `docs/PHASE_2_1_DESIGN_SYSTEM_IMPLEMENTATION_REPORT.md`

## 2. Files inspected

- `static/css/atlas-tokens.css` (175 lines) — canonical token layer, loaded first
- `static/css/atlas-components.css` (166 lines) — component contract layer, loaded last
- `static/css/atlas.css` (1225 lines) — base editorial layer
- `static/css/atlas-ui.css` (708 lines) — UI v2 layer
- `static/css/atlas-fonts.css` (56 lines) — webfont declarations
- `templates/base.html` (296 lines) — CSS loading order and `versioned_static`
- `templates/partials/_plate.html`, `templates/partials/pagination.html`, `templates/partials/_account_nav.html`, `templates/destinations/_card.html`
- `docs/PHASE_2_1_DESIGN_SYSTEM_IMPLEMENTATION_REPORT.md`
- `docs/PHASE_2_B2C_UI_UX_DISCOVERY_AUDIT.md` (brand direction reference)

## 3. Brand color verification

Mandatory brand colors required by this review: Primary Blue `#1C5CDD`, Accent Red `#D60F0F`, White `#FFFFFF`.

Canonical tokens in `static/css/atlas-tokens.css` define instead: `--pine: #0f4a3c`, `--pine-dark: #0a352a`, `--clay: #a1442b`, `--gold: #a9873f`, with paper/card/ink neutrals. None of `#1C5CDD`, `#D60F0F` appear anywhere in the token file. White (`#ffffff`/`#fff`) is used as a text color but is not a named brand token.

Result: FAIL. The canonical token palette does not match the mandatory brand colors. Note: the approved design direction in `docs/PHASE_2_B2C_UI_UX_DISCOVERY_AUDIT.md` describes "deep pine, warm paper, restrained gold, clay accents", which matches the implementation and conflicts with the mandatory blue/red palette above. The owner must reconcile which palette is authoritative before Phase 2.2.

## 4. Semantic and neutral palette verification

Tokens present and consistent across layers for: ink/ink-2/ink-3, paper/paper-2/paper-3, card/card-2, rule/rule-strong, ok/warn/danger with soft variants, focus. `gold-soft`, `clay-soft`, `pine-soft` present in tokens. `--gold-soft` is in tokens; `--clay-soft` present. Neutral scale is coherent. However `atlas.css` `:root` does not define `gold-soft`, `rule-strong`, `radius-sm/md/pill`, `r-*` aliases, `shadow-*`, `ring`, `header-h`, `ease-out`, `dur-fast/slow`, `lh-*`, `container-narrow/wide`, so those resolve only because tokens/ui layers define them. Loading order makes this work today but creates hidden coupling.

## 5. Contrast ratio table (WCAG 2.2 AA: normal text >= 4.5:1, large text/UI >= 3:1)

Calculated with standard relative luminance (sRGB). Ratios rounded to 2 decimals.

| Combination | FG | BG | Ratio | Verdict (normal text) |
|---|---|---|---|---|
| White on primary blue (mandatory) | #FFFFFF | #1C5CDD | 5.79 | PASS |
| White on accent red (mandatory) | #FFFFFF | #D60F0F | 5.34 | PASS |
| White on pine (actual primary btn) | #FFFFFF | #0f4a3c | 10.17 | PASS |
| White on pine-dark | #FFFFFF | #0a352a | 13.50 | PASS |
| White on clay | #FFFFFF | #a1442b | 6.22 | PASS |
| White on gold | #FFFFFF | #a9873f | 3.37 | FAIL (large/UI only) |
| White on ink | #FFFFFF | #16211d | 16.54 | PASS |
| ink on white | #16211d | #FFFFFF | 16.54 | PASS |
| ink on paper | #16211d | #f7f3ea | 14.94 | PASS |
| ink on card | #16211d | #fffdf8 | 16.27 | PASS |
| ink-2 on paper | #384741 | #f7f3ea | 8.84 | PASS |
| ink-3 on paper (muted body) | #6a756f | #f7f3ea | 4.32 | FAIL (just below 4.5) |
| ink-3 on card (muted) | #6a756f | #fffdf8 | 4.71 | PASS |
| ink-3 on white (muted) | #6a756f | #FFFFFF | 4.79 | PASS |
| ink-2 on paper-2 | #384741 | #efe8da | 8.03 | PASS |
| pine on paper (link/heading) | #0f4a3c | #f7f3ea | 9.18 | PASS |
| pine on white | #0f4a3c | #FFFFFF | 10.17 | PASS |
| clay on paper | #a1442b | #f7f3ea | 5.62 | PASS |
| gold on paper (accent text) | #a9873f | #f7f3ea | 3.05 | FAIL (large/UI only) |
| ok on ok-soft | #1c6347 | #e3efe7 | 6.07 | PASS |
| warn on warn-soft | #8a5a12 | #f8ecd6 | 5.06 | PASS |
| danger on danger-soft | #952d24 | #f8e5e2 | 6.46 | PASS |
| alert-success text | #14503a | #e3efe7 | 7.94 | PASS |
| alert-info text | #12463a | #e4ede8 | 8.96 | PASS |
| alert-warning text | #5d3f0c | #f8ecd6 | 8.23 | PASS |
| alert-danger text | #6d211a | #f8e5e2 | 9.19 | PASS |
| page-link text on card | #384741 | #fffdf8 | 9.63 | PASS |
| atlas-link muted on paper | #6a756f | #f7f3ea | 4.32 | FAIL (large/UI only) |
| table header on paper | #6a756f | #f7f3ea | 4.32 | FAIL (large/UI only) |
| empty state paragraph on card-2 | #6a756f | #fbf7ee | 4.48 | FAIL (just below 4.5) |
| Bangla body on paper | #16211d | #f7f3ea | 14.94 | PASS |
| primary button text white on pine | #FFFFFF | #0f4a3c | 10.17 | PASS |

Summary: 5 normal-text combinations fall below 4.5:1 on the primary paper background: muted ink-3 text (4.32), empty-state paragraph (4.48), and gold accent text (3.05) plus white-on-gold (3.37). ink-3 passes on card/white backgrounds. gold is only safe for large text or UI boundaries (>=3:1).

## 6. State coverage

- Hover: defined for links, buttons, pagination, chips; pine-dark/clay-dark hover present.
- Focus-visible: components.css reinforces 2px outline, 3px offset; atlas-ui.css uses 2px offset 2px. Conflict in offset value (2px vs 3px) — see section 8.
- Active: `:active { transform: translateY(1px) }` in both atlas.css and atlas-ui.css (duplicate).
- Selected: `.page-item.active .page-link` defined; `.atlas-account-nav a.active` defined in atlas.css.
- Disabled: opacity 0.45 in both layers (duplicate), pointer-events none.
- Error: `.invalid-feedback`, `.errorlist`, `.alert-danger`/`.alert-error` defined; color #952d24 on #f8e5e2 = 6.46 PASS.

## 7. English and Bangla typography

- English display uses Newsreader (serif) via `@font-face` with `font-display: swap` and limited unicode-range (Latin). Fallbacks: Iowan Old Style, Liberation Serif, Georgia, Times New Roman.
- Interface uses system-ui stack. Good.
- Bangla uses Noto Sans Bengali with fallback Nirmala UI, Shonar Bangla, then system sans. Only weights 400 and 600 declared; 500/700 Bangla text will synthesize or fall back. Minor gap.
- `html[lang="bn"]` switches body font to `--bn` and line-height 1.75 in both atlas.css and tokens. Letter-spacing reset for Bangla present in atlas.css (kicker/eyebrow/chip/tag reset to .04em/none). Good.
- `--lh-bn: 1.75` documented in tokens. Good.
- Noto Sans Bengali `@font-face` unicode-range covers U+0980-09FF plus ZWJ/ZWNJ. Adequate for Bangla.

## 8. CSS loading order and versioned_static

Loading order in `templates/base.html`: bootstrap.min.css, atlas-fonts.css, atlas-tokens.css, atlas.css, atlas-ui.css, atlas-components.css. This matches the documented ownership and lets the contract layer win. All six use `versioned_static` with content-hash query (`v=`). Verified by `tests/test_static_asset_versioning.py` (18 passed). `atlas-tokens.css` and `atlas-components.css` are referenced in base.html and render on `/en/` and `/bn/` (HTTP 200).

## 9. CSS conflicts, duplication and specificity

1. Token conflict on `--radius-lg`: `atlas-tokens.css` sets `14px`; `atlas.css` `:root` sets `3px`. Because atlas.css loads later, `--radius-lg` resolves to 3px, contradicting the canonical token. components.css `.atlas-card` uses `var(--radius-lg)` and therefore renders 3px radius, not the intended 14px.
2. Body typography conflict: `atlas.css` sets body font-size `var(--fs-4)` (1.0625rem) / line-height 1.65; `atlas-ui.css` sets `1rem` / `1.62`. atlas-ui loads later and wins.
3. Duplicate `:root` declarations across 3 files (atlas-tokens, atlas, atlas-ui) with overlapping and divergent values (radius, header-h, shadow, ease, dur).
4. Duplicate button definitions: both atlas.css and atlas-ui.css define `.btn`, `.btn-atlas-primary`, `.btn-atlas-secondary`, `.btn-sm`, `.btn-lg`, `.btn-link`, `.btn:active`, `.btn[disabled]` with different values (e.g. btn-sm min-height 36px vs 34px; btn-lg 52px vs 50px). atlas-ui wins by source order.
5. `.btn-link` min-height regression: `atlas.css` sets `min-height: 0` for `.btn-link`; `atlas-components.css` sets `.btn { min-height: 44px }`. Equal specificity, components loads last, so `.btn-link` now inherits 44px min-height. Text links become taller.
6. Focus-visible inconsistency: atlas-ui uses outline-offset 2px; components uses 3px. components wins for `:focus-visible` and `.atlas-body :focus-visible` scroll-margin; atlas-ui's more specific `a:focus-visible` etc. keep 2px offset, producing mixed focus rings.
7. Alert restyling: components.css redefines `.alert` (border-left 3px, radius, bg, color, padding, font-size) and overrides atlas.css/atlas-ui.css alert variants. Appearance changes on all pages using alerts.
8. `atlas-components.css` `.atlas-card` adds border and radius that may override existing card styling on pages relying on atlas.css `.atlas-card`.
9. Reduced-motion declared in 4 files with overlapping `!important` rules; components' global `*` rule is broad but acceptable.

## 10. Reusability and regression findings

- Contract classes (`.atlas-link`, `.atlas-badge`, `.atlas-chip`, `.atlas-breadcrumb`, `.atlas-table`, `.atlas-scroll-x`, `.atlas-empty`/`.atlas-empty-state`, `.atlas-image*`, `.atlas-summary`/`.atlas-summary-panel`) are defined and reusable. Aliases provided for summary panels and empty states.
- Pagination partial uses `.pagination`/`.page-link`/`.page-item` which the contract styles. Good.
- `_plate.html` uses `.atlas-plate` (defined in atlas.css, not in contract); contract's `.atlas-image` does not cover plates. Minor gap.
- `_account_nav.html` uses `.atlas-account-nav` (defined in atlas.css/atlas-ui.css); not in contract. Minor gap.
- No page templates were redesigned; only base.html CSS links changed. No regressions in URLs, SEO, booking, payment or package immutability.
- The `.btn` min-height 44px and form control 46px min-height improve touch targets (>= 44px) but may affect compact layouts.

## 11. Reduced motion and breakpoints

- Reduced-motion: tokens freeze durations; components disable animations/transitions and stop skeleton; atlas-ui and atlas.css also handle it. Covered in multiple layers (redundant but consistent).
- Breakpoints used: 419.98, 479/479.98, 575.98, 767/767.98, 991.98, 1023, 1199.98, 1599.98, 1600. Tokens document 479.98/575.98/767.98/991.98/1199.98/1599.98. Extra undocumented breakpoints (419.98, 479, 767, 1023, 1600) exist in atlas.css/atlas-ui.css. Inconsistent with documented set. Not blocking.

## 12. Tests and checks performed (read-only)

- `git rev-parse HEAD` / `git branch --show-current` — confirmed branch and HEAD.
- `python manage.py check` — passed (0 issues), run during implementation; re-verified via existing environment.
- `git diff --check` — passed.
- `pytest tests/test_static_asset_versioning.py tests/test_site_wide_qa_fixes.py` — 18 passed.
- Test client `/en/` and `/bn/` return 200 and include both new CSS files.
- Contrast ratios calculated by independent script (WCAG relative luminance).
- CSS brace balance checked: all five files balanced.
- No tests added or modified; no application files changed by this review.

Pre-existing (unrelated) failure noted in implementation report: `tests/test_bengali.py::test_every_extracted_string_has_a_bengali_translation` reports 6 untranslated admin strings. Not caused by Phase 2.1.

## 13. Blocking defects

1. Brand color mismatch: canonical tokens use pine/clay/gold; mandatory palette requires #1C5CDD / #D60F0F / #FFFFFF. (Reconcile with approved design direction.)
2. Normal-text contrast failures on paper background: muted ink-3 text 4.32:1, empty-state paragraph 4.48:1, gold accent text 3.05:1, white-on-gold 3.37:1 (gold is large/UI only).
3. Token conflict: `--radius-lg` resolves to 3px instead of canonical 14px due to atlas.css override; affects `.atlas-card` and any consumer of `--radius-lg`.
4. `.btn-link` min-height regressed to 44px from 0 due to components.css `.btn` rule.

## 14. Non-blocking observations

- Duplicate `:root` and button definitions across three CSS files; consolidation remains for later phases.
- Bangla webfont declares only weights 400 and 600.
- Extra undocumented breakpoints (419.98, 479, 767, 1023, 1600).
- Focus-visible offset differs (2px vs 3px) between layers.
- `_plate.html` and `_account_nav.html` component classes not covered by the contract.
- Contract layer loaded last overrides alert and card appearance globally.

## 15. Final recommendation

NOT ACCEPTED

Reason: objective defects exist that must be resolved before the foundation is considered accepted — mandatory brand colors absent from canonical tokens, normal-text contrast failures below 4.5:1 on the primary background, a canonical token (`--radius-lg`) resolving to the wrong value due to layer conflict, and a `.btn-link` min-height regression. If the owner confirms the approved brand palette is pine/clay/gold (per the discovery audit), the brand-color item becomes an observation requiring spec reconciliation rather than a code change, but the contrast and token-conflict items remain blocking.
