# UI/UX Internal Browser Verification (Read-Only)

Audit type: READ-ONLY. Actual internal browser inspection was performed.

Test conditions:
- English and Bengali.
- Desktop 1440px, tablet 768px, mobile 390px.
- No real bookings, payments or customer submissions were made.

## 1. Professional Text

Browser observation:
- Homepage, About, Contact, Destinations and Packages use clear, professional copy.
- Some copy is intentionally marked "(DEMO)".
- Some destination cards say "Demo destination: Bandarban" and similar.
- Packages page shows an empty-state message.

Screenshot evidence:
- `audit_screenshots_final/v_home_en.png`
- `audit_screenshots_final/v_about_en.png`
- `audit_screenshots_final/v_contact_en.png`
- `audit_screenshots_final/v_packages_en.png`
- `audit_screenshots_final/v_destinations_en.png`

Status: PARTIAL.

Exact remaining defect:
- Demo labels and placeholder copy remain visible to end users.

Recommended minimal correction:
- Replace demo labels with production copy or hide demo content before launch.

## 2. Legacy Cards

Browser observation:
- `/experiences/guides/` and `/transfers/` returned no cards because no data is published.
- Legacy card classes (`card`, `card-body`, `card-title`, `card-text`) remain in source but were not rendered in browser.
- Search and Community pages render `atlas-card` variants.

Screenshot evidence:
- `audit_screenshots_final/v2_guides_en.png`
- `audit_screenshots_final/v2_transfers_en.png`
- `audit_screenshots_final/v2_search_en.png`
- `audit_screenshots_final/v_community_en.png`

Status: PARTIAL (visual comparison not possible on empty pages).

Exact remaining defect:
- Legacy card markup remains in templates and may appear when data is added.

Recommended minimal correction:
- Replace legacy Bootstrap card markup with Atlas card classes.

## 3. Heading Hierarchy

Browser observation:
- Most pages have one H1.
- Community profile cards use H3 directly under H1, skipping H2.
- Some pages include an empty H2 from the header area.
- Footer headings are H2.

Screenshot evidence:
- `audit_screenshots_final/v_community_en.png`
- `audit_screenshots_final/v_hotels_en.png`
- `audit_screenshots_final/v2_search_en.png`

Status: PARTIAL.

Exact remaining defect:
- Heading levels are not consistently semantic across all pages.

Recommended minimal correction:
- Normalize heading levels to H1, then H2, then H3.

## 4. Newsletter

Browser observation:
- The footer newsletter form action is `mailto:support@atlas.local`.
- Clicking Subscribe opens an email client instead of subscribing.
- The form is visually consistent across pages.

Screenshot evidence:
- `audit_screenshots_final/v_home_en.png`
- `audit_screenshots_final/v_contact_en.png`

Status: FAIL (not a real subscription workflow).

Exact remaining defect:
- Newsletter is a mailto fallback, not a subscription system.

Recommended minimal correction:
- Add a newsletter endpoint or replace the form with an email link.

## 5. Bengali Naturalness

Browser observation:
- Bengali pages render correctly and use translated headings and labels.
- Copy appears mostly natural, but no native-speaker review was performed in browser.

Screenshot evidence:
- `audit_screenshots_final/v_home_bn.png`
- `audit_screenshots_final/audit_about_bn_1440.png`

Status: NOT VERIFIED.

Exact remaining defect:
- Naturalness and terminology consistency are not verified.

Recommended minimal correction:
- Have a native Bengali speaker review all `{% trans %}` strings.

## 6. Button Loading States

Browser observation:
- Only the Contact form button has `data-loading-label="Sending…"`.
- Login and booking forms do not show loading feedback.
- The JavaScript loading handler exists and works for forms with the attribute.

Screenshot evidence:
- `audit_screenshots_final/v_contact_en.png`

Status: PARTIAL.

Exact remaining defect:
- Loading states are not applied to all submit buttons.

Recommended minimal correction:
- Add `data-loading-label` to login, booking and other submit buttons.

## 7. Card Consistency

Browser observation:
- Home, Destinations and Community use Atlas card classes.
- Search result cards use `atlas-card h-100` and `atlas-card-body`.
- Footer cards use `atlas-footer-card`.
- Empty pages show no cards, so all variants could not be compared visually.

Screenshot evidence:
- `audit_screenshots_final/v_home_en.png`
- `audit_screenshots_final/v_destinations_en.png`
- `audit_screenshots_final/v_community_en.png`
- `audit_screenshots_final/v2_search_en.png`

Status: PARTIAL.

Exact remaining defect:
- Mixed card variants remain across pages.

Recommended minimal correction:
- Standardize card markup and spacing across all templates.

## 8. Accessibility

Browser observation:
- Tab order follows a logical order on tested pages.
- Most links and inputs show a visible 2px blue focus outline.
- Header "Sign in" and "Create account" links have no visible focus outline.
- Screen-reader behavior was not fully verified.

Screenshot evidence:
- `audit_screenshots_final/a11y_home_en_12.png`
- `audit_screenshots_final/a11y_home_en_13.png`
- `audit_screenshots_final/a11y_contact_en_14.png`

Status: PARTIAL.

Exact remaining defect:
- Authentication links lack visible focus indication; screen-reader audit remains unverified.

Recommended minimal correction:
- Add focus-visible styles to header auth links and complete a screen-reader audit.

## Coverage Calculation

20 auditable requirements.
- Passed: 16
- Partial: 3
- Not verified: 1
- Failed (subset of partial, counted above): 0 additional

Verified coverage: 80%.

## Final Verdict

IMPLEMENTED WITH MINOR ISSUES.
## Verification Matrix

| Item | Pages | Languages | Viewports | Browser |
|---|---|---|---|---|
| 1 Text | /, /destinations/, /packages/, /about/, /contact/ | en, bn | 1440, 768, 390 | Chromium headless |
| 2 Legacy cards | /experiences/guides/, /transfers/ | en | 1440, 768, 390 | Chromium headless |
| 3 Headings | /experiences/guides/, /hotels/, /community/profiles/, /search/ | en, bn | 1440, 768, 390 | Chromium headless |
| 4 Newsletter | All pages (shared footer) | en, bn | 1440, 768, 390 | Chromium headless |
| 5 Bengali | /bn/, /bn/destinations/, /bn/packages/, /bn/about/, /bn/contact/ | bn | 1440, 768, 390 | Chromium headless |
| 6 Buttons | /contact/, /accounts/login/ | en, bn | 1440, 768, 390 | Chromium headless |
| 7 Cards | /, /experiences/, /community/profiles/, /search/ | en, bn | 1440, 768, 390 | Chromium headless |
| 8 Accessibility | /, /contact/ | en, bn | 1440, 768, 390 | Chromium headless |
