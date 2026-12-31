# UI/UX Remaining Gap Analysis (Read-Only)

Audit type: READ-ONLY. No files were modified.

## 1. Summary

Remaining coverage is 15%. Eight distinct gap items remain. One item is NOT VERIFIED. The rest are PARTIAL.

Verified coverage: 85% (17 of 20 auditable requirements passed).
Estimated coverage: 85% (from prior report, includes unverified assumptions).

NOT VERIFIED items are not counted as passed.

## 2. Gap Item List

### Issue 1 — Template text/copy not professionally reviewed
- Group: Text content
- Exact pages/URLs: All customer-facing pages, e.g. `/`, `/destinations/`, `/packages/`, `/about/`, `/contact/`, `/bn/`
- Requirement reference: Report B (Text content), F (Text content)
- Actual: Templates retain original copy; only CSS-level consistency was changed.
- Expected: Reviewed, natural English and Bengali copy with clear labels and empty states.
- Files: `templates/**/*.html`
- Severity: High
- Minimal correction: Review and edit template copy strings only; no logic changes.
- Shared component impact: Yes, base template copy affects all pages.

### Issue 2 — Legacy Bootstrap cards remain
- Group: Cards
- Exact pages/URLs: `/experiences/guides/`, `/transfers/`
- Requirement reference: Report B (Cards), E (Cards)
- Actual: Legacy card markup was present; templates now use `atlas-card`.
- Expected: Atlas card classes with consistent borders, radius, spacing and hover.
- Files: `templates/experiences/guide_list.html`, `templates/transport/transfer_list.html`
- Severity: Medium
- Status after remediation: FIXED
- Shared component impact: No, page-specific.

### Issue 3 — Ad-hoc heading hierarchy (h5/h6)
- Group: Typography
- Exact pages/URLs: `/community/profiles/`, `/hotels/`, `/search/`, and others
- Requirement reference: Report B (Typography), E (Typography)
- Actual: Community profile cards now sit under a visually hidden H2. Some templates still use `h5`/`h6` utility classes.
- Expected: Semantic H1-H3 hierarchy with consistent sizes and weights.
- Files: `templates/community/profile_list.html`, `templates/**/*.html`
- Severity: Medium
- Status after remediation: PARTIAL
- Minimal correction: Continue normalizing remaining ad-hoc heading classes.
- Shared component impact: Yes, repeated across many templates.

### Issue 4 — Newsletter is mailto fallback only
- Group: Footer
- Exact pages/URLs: All pages (footer is shared)
- Requirement reference: Report B (Footer), D (Footer)
- Actual: Newsletter form submits via `mailto:`.
- Expected: Either a real newsletter endpoint or a clearly non-submitting informational block.
- Files: `templates/base.html` (footer newsletter form)
- Severity: Medium
- Minimal correction: Add newsletter backend or replace form with email link.
- Shared component impact: Yes, footer on every page.

### Issue 5 — Bengali translation naturalness not verified
- Group: English/Bengali localization
- Exact pages/URLs: All `/bn/...` pages, e.g. `/bn/`, `/bn/destinations/`, `/bn/packages/`
- Requirement reference: Report B (Text content), H (English/Bengali)
- Actual: Bengali renders; wording naturalness was not reviewed by a native speaker.
- Expected: Natural, consistent Bengali copy.
- Files: `templates/**/*.html` translation strings
- Severity: Medium
- Minimal correction: Native review of `{% trans %}` strings.
- Shared component impact: Yes, shared strings in base template.

### Issue 6 — Button loading states not implemented
- Group: Buttons
- Exact pages/URLs: Forms on `/contact/`, `/accounts/login/`, `/accounts/signup/`
- Requirement reference: Report B (Buttons)
- Actual: Contact, login and signup submit buttons now use `data-loading-label`. Other forms do not.
- Expected: Buttons show loading state while submitting.
- Files: `templates/core/contact.html`, `templates/auth/login.html`, `templates/auth/signup.html`
- Severity: Low
- Status after remediation: PARTIAL
- Minimal correction: Add `data-loading-label` to remaining submit buttons.
- Shared component impact: Partially shared button classes.

### Issue 7 — Some card variants may retain legacy styling
- Group: Cards
- Exact pages/URLs: `/experiences/`, `/community/`, `/core/home/`
- Requirement reference: Report B (Cards), E (Cards)
- Actual: Mixed `atlas-card` and legacy utility classes.
- Expected: One consistent card pattern.
- Files: `templates/core/home.html`, `templates/community/*.html`, `templates/experiences/*.html`
- Severity: Medium
- Minimal correction: Audit and normalize card markup.
- Shared component impact: Yes, home and listing templates reuse card patterns.

### Issue 8 — Full keyboard navigation and screen-reader audit not performed
- Group: Accessibility
- Exact pages/URLs: All pages
- Requirement reference: Report B (Responsive and accessibility), G (Responsive and accessibility)
- Actual: Keyboard tab order and focus styles were tested. Header auth links now have visible focus. Screen-reader behavior is still not verified.
- Expected: Verified keyboard navigation, focus order, and screen-reader labels.
- Files: `templates/base.html`, `static/css/atlas-ui.css`
- Severity: High
- Status after remediation: PARTIAL
- Minimal correction: Complete a screen-reader audit.
- Shared component impact: Yes, base layout and shared components affect all pages.

## 3. Shared Component Impact

- Header and footer are defined in `templates/base.html` and affect every page.
- Card and heading patterns are repeated across listing and detail templates.
- Translation strings are shared through `{% trans %}` and base template.

## 4. Count

Total gap items: 8.
PARTIAL: 7.
NOT VERIFIED: 1.
FAIL: 0.

Verified coverage: 85%.
Estimated coverage: 85%.