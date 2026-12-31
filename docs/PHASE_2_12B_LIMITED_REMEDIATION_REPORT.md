# Phase 2.12B — Limited Remediation Report

## 1. Exact files changed

- `static/css/atlas-components.css` — border widths: buttons/cards 1px → 2px; table outer 1px → 2px (internal separators remain 1px).
- `templates/core/home.html` — added one visible `<h1>` to the hero overlay (English and Bengali via existing translation).

No other files changed.

## 2. Exact changes

### Item 1 — Button and card borders
- `.btn { border-width: 1px }` → `2px`.
- `.atlas-entry, .atlas-card, .atlas-plate, .atlas-summary, .atlas-summary-panel, .atlas-auth-wrap, .atlas-search-panel { border: 1px solid ... }` → `2px solid`.
- `.atlas-card` earlier definition (line 51) remains 1px but is overridden by the later rule (2px).
- Internal separators (`.atlas-card-img` bottom, `.atlas-card-img` border) left at 1px.
- Colors preserved: primary blue #1C5CDD (`.btn-atlas-primary`), gray rules for cards; no gradients or new shadows added.

### Item 2 — Table borders
- `.atlas-table { border: 1px solid ... }` → `2px solid` (outer).
- `.atlas-table th { border-bottom: 1px solid ... }` unchanged (internal separator).
- `.atlas-table td { border-bottom: 1px solid ... }` unchanged (internal separator).
- `.atlas-table tr:last-child td { border-bottom: 0 }` unchanged.

### Item 3 — Homepage semantic H1
- Added `<h1>{% trans "Travel packages, destinations and custom itineraries" %}</h1>` inside `.atlas-hero-overlay`, before the search form.
- Uses an already-translated string (Bengali: "ভ্রমণ প্যাকেজ, গন্তব্য ও কাস্টম ভ্রমণসূচি").
- Styled by existing `.atlas-hero-overlay h1` rule; no CSS or metadata changes.

## 3. Before/after border measurements

Computed via Playwright `getComputedStyle` (desktop, 1440px):

| Element | Before | After |
|---|---|---|
| `.btn-atlas-primary` | 1px solid rgb(28,92,221) | 2px solid rgb(28,92,221) |
| `.btn-atlas-secondary` | 1px solid rgb(209,213,219) | 2px solid rgb(209,213,219) |
| `.btn-light` | 1px | 2px |
| `.btn-outline-light` | 1px | 2px |
| `.btn-link` | 1px | 2px |
| `.atlas-card` | 1px solid rgb(229,231,235) | 2px solid rgb(229,231,235) |
| `.atlas-table` outer | 1px | 2px |
| `.atlas-table th` bottom | 1px | 1px (unchanged) |
| `.atlas-table td` bottom | 1px | 1px (unchanged) |

## 4. English and Bengali H1 verification

- English homepage: exactly 1 `<h1>`, text "Travel packages, destinations and custom itineraries".
- Bengali homepage: exactly 1 `<h1>`, text "ভ্রমণ প্যাকেজ, গন্তব্য ও কাস্টম ভ্রমণসূচি".
- Verified at 1440, 1024, 768, 390, 360 px (no horizontal overflow).

## 5. Tests and browser audit

- `manage.py check`: pass (only pre-existing caches.W003).
- `tests/test_bengali.py`: 10 passed.
- `tests/test_guides.py`: 12 passed.
- `git diff --check`: pass.
- Browser: homepage EN/BN at 5 viewports, 0 overflow, 0 console/page errors.
- Table borders verified via isolated HTML render with the live stylesheet: outer 2px, th bottom 1px, td bottom 1px.

## 6. Remaining issues

- None within approved scope. The 1px internal table separators are retained by design.

## 7. Confirmation that unrelated changes were preserved

- All pre-existing tracked and untracked changes (including Phase 2.12 community module, CMS, migrations, docs, audit screenshots) remain untouched. Only the two files above were modified.

## 8. Confirmation of no restricted actions

- No `.env` access or modification.
- No database data changes; no migrations run or created.
- No production actions, commits, pushes, merges, or deployments.

Final status: PASS
PYEOF
echo done