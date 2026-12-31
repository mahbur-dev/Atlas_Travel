# Phase 2.2 — Global Website Shell Acceptance Review Report (READ-ONLY)

## 1. Review metadata

- Branch: `freebuff/phase-0-5`
- HEAD: `758c8c705c4417d44684f93eefe22a17e19ca1a2`
- Review type: read-only. No files modified.

## 2. Files inspected

- `templates/base.html`
- `static/css/atlas-tokens.css`, `atlas.css`, `atlas-ui.css`, `atlas-components.css`
- `docs/PHASE_2_2_GLOBAL_WEBSITE_SHELL_REPORT.md`

## 3. Desktop header and primary navigation (PASS)

Desktop nav (`d-none d-xl-flex`) contains Destinations, Packages, Discover, Stays, Travel guides, About, Contact with active state via `ns`/`name` and `aria-current="page"`. Sticky header (`position: sticky`) from atlas-ui.css. Brand mark and name present with home link and aria-label.

## 4. Discover active state (PASS)

Discover link now has `{% if name == 'discovery' %} active{% endif %}` and `aria-current="page"` when active. Verified on `/en/discover/` and `/bn/discover/` (HTTP 200).

## 5. Mobile header and navigation drawer (PASS)

Mobile toggler (`d-xl-none`) opens Bootstrap offcanvas drawer (`#mobileNav`). Drawer has `aria-labelledby`, focus handling and escape by Bootstrap, body scroll handling. Navigation links include Destinations, Packages, Discover, Hotel stays, Travel guides, About, Contact, plus account section and language switcher. Discover was added in this phase (previously missing).

## 6. Logo and brand presentation (PASS)

Brand mark "A" with `aria-hidden`, brand name, short brand variant for very small screens. Footer repeats brand mark and tagline.

## 7. English/Bangla language switching (PASS)

Desktop and mobile language switchers use `set_language` form with CSRF, `next` hidden field, and `js-autosubmit`. `language_switch_urls` drives options. Verified `/en/` and `/bn/` render 200 with localized strings.

## 8. Authentication-aware account navigation (PASS)

Header shows account dropdown (Dashboard, My Trips, My Enquiries, Notifications, Profile, Settings, staff/admin links, sign out) when authenticated; Sign in / Create account buttons otherwise. Mobile drawer mirrors account links. Footer Account column links present.

## 9. Django URL names and route behavior (PASS)

All URL names used in base.html resolve; `/en/`, `/bn/`, `/en/discover/`, `/bn/discover/` return 200. SEO metadata (canonical, hreflang, og, twitter) preserved. Language prefixes preserved.

## 10. Footer content and responsive layout (PASS)

Footer columns: brand (col-lg-4), Explore (col-6 col-lg-2), Account (col-6 col-lg-3), Company (col-lg-3). Trust row, policy links (conditional on configured URLs), version/request footer. Responsive breakpoints handled by Bootstrap grid. No social links added (none configured).

## 11. Keyboard navigation and focus management (PASS)

Skip link to `#main`. Focus-visible outline (2px, 3px offset) consistent. Bootstrap offcanvas manages focus trap and escape. Dropdown and form controls keyboard operable.

## 12. Responsiveness (PASS)

Desktop nav hidden below xl; mobile toggler shown. Header uses flex with gap clamping. Footer stacks on small screens. Topbar hides secondary items on small screens.

## 13. WCAG 2.2 AA contrast (PASS)

Approved brand colors in use: primary blue #1C5CDD (white on it 5.79), accent red #D60F0F (white on it 5.34). All component combinations verified in Phase 2.1 final review (>=4.5:1 normal text, >=3:1 UI/large).

## 14. CSS conflicts or regressions (PASS)

No new CSS conflicts introduced. Phase 2.1 token/contract layers unchanged in this phase. Focus offsets remain 3px. `--radius-lg` 14px.

## 15. Unrelated working-tree changes (PASS)

No reset/clean/stash performed. Unrelated tracked and untracked files remain present. Only `templates/base.html` modified (plus docs) for this phase.

## 16. Tests and checks

- `python manage.py check`: 0 issues.
- `git diff --check`: passed.
- `pytest tests/test_static_asset_versioning.py tests/test_site_wide_qa_fixes.py`: 18 passed.
- Test client `/en/`, `/bn/`, `/en/discover/`, `/bn/discover/`: 200.

## 17. Blocking issues

None.

## 18. Non-blocking issues

- Footer Account column links to dashboard for anonymous users (redirects to login).
- No social links (none configured; correct to omit).
- No "back to top" control.
- Mobile drawer omits sandbox bar and messages (rendered outside drawer by design).

## 19. Final recommendation

ACCEPTED WITH MINOR ISSUES
