# Accessibility report

Measured 2026-12-02 with axe-core 4.14.1 in headless Chromium against the running
server. Evidence: `artifacts/qa/a11y/axe.json` and
`artifacts/qa/a11y/axe-summary.md`.

## 1. Automated audit

| Item | Value |
| --- | --- |
| Rules | `wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa` |
| Page views | 26 (13 English and 13 Bengali) |
| Violations | 0 |
| Serious or critical violations | 0 |
| Exit code | 0 |

Pages covered: home, destinations, packages, hotels, hotel search, destination
search, login, signup, quote request, destination detail, package detail, hotel
detail, and their Bengali equivalents.

## 2. Manual checks

Every page is also checked for the things axe cannot judge:

| Check | Result |
| --- | --- |
| Form fields have a programmatic label | pass on every page |
| Exactly one `h1` per page | pass |
| Bengali pages declare `lang="bn"` | pass |
| A skip-to-content link exists and is the first focusable element | pass |
| Visible focus styling on interactive elements | pass (`:focus-visible` outline in `static/css/atlas.css`) |

## 3. Fixes made in Round 3

| Problem | Fix |
| --- | --- |
| Muted body text `#6b7c82` was below 4.5:1 on the page background | `.atlas-muted` changed to `#5c6d73` |
| Amber CTA `#d97706` was below 4.5:1 for white text | `--atlas-amber` changed to `#b45309`, hover `--atlas-amber-dark` `#92400e` |
| Outline buttons inherited a low-contrast border and label | dedicated `.btn-outline-secondary` token overrides |
| Footer link lists were smaller than the WCAG 2.2 target size (2.5.8) | `.atlas-footer .list-unstyled li a` now has a 24 px minimum target and vertical padding |

Lighthouse accessibility went from 96 to 100 on all five audited pages after the
target-size fix.

## 4. Keyboard and focus

* The first tab stop is the skip link, which jumps to `#main`.
* The navigation collapse button exposes `aria-expanded`, `aria-controls` and an
  accessible name.
* Forms submit with the keyboard; the language selector auto-submits on change
  and also works with Enter.
* Tables and financial documents use real table markup with header cells.

## 5. Limits

Automated tooling cannot prove that every flow is usable with a screen reader.
The manual checks above cover structure, labelling, language and focus, not the
full reading order of every page. A screen-reader walkthrough by a human tester
remains outstanding and is listed in `docs/KNOWN_LIMITATIONS.md`.
