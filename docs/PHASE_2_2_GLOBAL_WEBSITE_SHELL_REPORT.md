# Phase 2.2 — Global Website Shell Report

## 1. Branch and HEAD

- Branch: `freebuff/phase-0-5`
- HEAD: `758c8c705c4417d44684f93eefe22a17e19ca1a2` (working tree uncommitted)

## 2. Files changed

- `templates/base.html` — added active state for the Discover nav link (desktop and mobile) and added Discover to the mobile navigation drawer.

No other files changed. Existing header/footer shell, tokens and component contracts reused.

## 3. Components reused

- `templates/base.html` global shell (header, mobile drawer, footer) — already present.
- Canonical tokens (`atlas-tokens.css`) and component contract (`atlas-components.css`).
- Bootstrap 5 (offcanvas drawer, dropdown account menu, bundle JS).
- Existing URL names: `core:home`, `core:about`, `core:contact`, `core:search`, `core:discovery`, `core:dashboard`, `destinations:list`, `packages:list`, `hotels:list`, `guides:list`, `quotes:request`, `accounts:login`, `accounts:signup`, `accounts:logout`, `accounts:profile`, `accounts:settings`, `bookings:my_bookings`, `quotes:my_quotes`, `notifications:inbox`, `notifications:preferences`, `set_language`, `core:staff_dashboard`, `admin:index`.
- Existing partials: `_plate.html`, `pagination.html`, `_account_nav.html`, `destinations/_card.html`.

## 4. Shell coverage

A. Global header: brand mark and name, desktop primary nav (Destinations, Packages, Discover, Stays, Travel guides, About, Contact), responsive search (desktop + mobile), account/login entry, language switcher (desktop + mobile), active nav states with `aria-current="page"`, sticky header, skip link, keyboard focus-visible.
B. Mobile navigation: Bootstrap offcanvas drawer with `aria-labelledby`, escape and focus handling by Bootstrap, body scroll handling, language and account access, no desktop nav overflow on mobile (desktop nav `d-none d-xl-flex`).
C. Global footer: brand presentation, Explore links, Account links, Company links, policy links (only when configured URLs exist), trust row, responsive columns, localized strings.
D. Social links: omitted because no configured social URLs exist in the project (no invented links).
E. Design: approved brand colors via tokens, WCAG 2.2 AA, bilingual typography, responsive desktop/tablet/mobile.

## 5. Tests and results

- `python manage.py check`: passed (0 issues).
- `git diff --check`: passed.
- `pytest tests/test_static_asset_versioning.py tests/test_site_wide_qa_fixes.py`: 18 passed.
- Test client `/en/` and `/bn/`: HTTP 200.

## 6. Accessibility findings

- Skip link present.
- `aria-current="page"` on active nav items.
- Mobile toggler has `aria-controls` and `aria-label`.
- Drawer has `aria-labelledby="mobileNavLabel"`.
- Focus-visible outline consistent (3px offset from Phase 2.1 remediation).
- Reduced-motion rules present.
- Language switcher labels use visually-hidden labels.

## 7. Remaining issues

- No social links (none configured; correct to omit).
- Footer Account column links to dashboard for anonymous users (redirects to login).
- No "back to top" control.
- Mobile drawer does not include the sandbox bar or messages (those render above main content, outside drawer).

## 8. Final status

READY FOR REVIEW
