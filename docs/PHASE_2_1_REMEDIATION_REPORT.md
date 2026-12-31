# Phase 2.1 — Remediation Report

## 1. Branch and HEAD

- Branch: `freebuff/phase-0-5`
- HEAD: `758c8c705c4417d44684f93eefe22a17e19ca1a2` (working tree uncommitted)

## 2. Exact files changed

- `static/css/atlas-tokens.css` — rewrote canonical tokens with approved brand palette.
- `static/css/atlas.css` — variable renames, hex updates, radius-lg fix, btn sizes align.
- `static/css/atlas-ui.css` — variable renames, hex/rgba updates, body typography override removed, focus offset aligned.
- `static/css/atlas-components.css` — variable renames, hex/rgba updates, .btn-link min-height fix.
- `templates/base.html` — theme-color updated to #1C5CDD.

No SEO, package, admin or business modules changed. No .env or production data touched.

## 3. Defect-by-defect remediation results

### 3.1 Brand color remediation

Canonical tokens now define:
- `--primary: #1C5CDD` (primary blue)
- `--primary-dark: #1447b8`
- `--primary-soft: #e8eeff`
- `--accent: #D60F0F` (accent red)
- `--accent-dark: #a80c0c`
- `--accent-soft: #fde8e8`
- `--surface: #FFFFFF`
- `--focus: var(--primary)`

Removed `--pine`, `--pine-dark`, `--pine-soft`, `--clay`, `--clay-soft` from the canonical token identity. All references across `atlas.css`, `atlas-ui.css`, `atlas-components.css` renamed to `--primary*` / `--accent*`. Hardcoded pine/clay hex and rgba values replaced with primary/accent RGB equivalents. `--gold` retained as a decorative (non-brand) accent, darkened to `#836931` for contrast. Neutrals and semantic state colors retained (compatible).

### 3.2 Contrast remediation

Before/after for reported failures:

| Combination | Before | After | Threshold | Result |
|---|---|---|---|---|
| muted ink-3 on paper | 4.32 | 4.51 | 4.5 | PASS |
| empty-state p on card-2 | 4.48 | 4.68 | 4.5 | PASS |
| gold accent on paper | 3.05 | 4.71 | 4.5 | PASS |
| white on gold | 3.37 | 5.21 | 4.5 | PASS |

Other verified combinations (all PASS): white on primary blue 5.79, white on accent red 5.34, ink on paper 14.94, ink-2 on paper 8.84, primary on paper 5.23, accent on paper 4.82, primary btn text 5.79, accent btn text 5.34.

`--ink-3` changed from `#6a756f` to `#67726c`. `--gold` changed from `#a9873f` to `#836931`.

### 3.3 CSS conflict remediation

- `--radius-lg`: changed atlas.css value from 3px to 14px to match canonical tokens. Now resolves to 14px.
- Body typography: removed atlas-ui.css override (`font-size: 1rem; line-height: 1.62`) so atlas.css base applies (`var(--fs-4)`, 1.65).
- Duplicate `:root`: values aligned across layers (radius-lg, ink-3, gold, focus); token ownership preserved by load order.
- Duplicate button definitions: btn-sm/btn-lg min-heights in atlas.css aligned to atlas-ui values (34px/50px).
- `.btn-link` min-height: added `.btn-link { min-height: 0; }` in components.css to override the 44px `.btn` rule.
- Mixed focus offsets: atlas-ui focus-visible offset changed from 2px to 3px to match components.css.

### 3.4 Accessibility and responsiveness

- focus-visible: 2px outline, 3px offset (consistent).
- hover/active/selected/disabled/error states preserved.
- reduced-motion rules retained in all four layers.
- Breakpoints unchanged; documented set retained.
- English/Bangla typography and font fallback unchanged (Noto Sans Bengali 400/600).

## 4. Regression test results

- `python manage.py check`: passed (0 issues).
- `git diff --check`: passed.
- `pytest tests/test_static_asset_versioning.py tests/test_site_wide_qa_fixes.py`: 18 passed.
- Test client `/en/` and `/bn/`: HTTP 200, both new CSS files present.
- No remaining old brand hex/rgba values in static or templates.

## 5. Remaining issues

- Noto Sans Bengali declares only weights 400 and 600; 700 not available as a file.
- Duplicate `:root` and button definitions remain across layers (consolidation deferred to later phases).
- Extra undocumented breakpoints (419.98, 479, 767, 1023, 1600) remain.
- `_plate.html` and `_account_nav.html` component classes not in contract.

## 6. Final status

READY FOR RE-REVIEW
