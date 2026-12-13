# Atlas Travel — Hero V5 Restoration & Customer-Ready QA

Date: 2026-12-13
Repository: https://github.com/mahbur-dev/Atlas_Travel
Branch: `main`
Base commit: `46e4e1e0946051ce4a05c0d6b1e314049e26b584`
This report is committed as the final normal child commit of `46e4e1e`. No history rewrite and no force-push were used.

## 1. Result

The approved Hero V5 airport + dotted world map hero is restored.

Only two product files changed:

- `templates/core/home.html`
- `static/css/atlas.css`

No Python, model, migration, view, service, API, payment, booking, pricing or admin code changed. The homepage search still submits `GET /en/hotels/` (`hotels:list`) with exactly `q`, `check_in`, `check_out`, `adults` and `children`.

## 2. Restoration detail

- The editorial home hero was replaced with the approved `b571e75` section: `atlas-hero-premium`, `{% include "core/_hero_bg.html" %}`, the left airport scene, the right dotted map (Bangladesh origin, country pins, routes, moving planes), the centered search overlay, the mobile country legend and the illustrative-routes note.
- The Hero V5 CSS block was appended to `static/css/atlas.css` (187 lines) so it overrides the editorial `.atlas-hero` base. Old `--atlas-*` tokens were mapped to the current design system: `--ink`, `--ink-2`, `--pine`, `--rule-strong`, `--fs-5`, `--fs-6`, `12px` radius and the soft shadow.
- `templates/core/_hero_bg.html` is unchanged since `b571e75` (`git diff b571e75 -- templates/core/_hero_bg.html` is empty).
- The overlay contains only Destination, Check-in, Check-out, Adults, Children and the "Search hotels" submit button.

## 3. Browser QA

Chromium/Playwright was provisioned in the restored workspace (Chromium 1194). The application was driven with real Chromium against the dev server.

### Hero at eight widths

| Width | Airport / map | Side-by-side | Overflow | Controls | Reduced motion | Console | Failed requests |
|---|---|---|---|---|---|---|---|
| 360 | 180×190 / 180×190 | yes | 0 | 6 | `none` | none | none |
| 390 | 195×190 / 195×190 | yes | 0 | 6 | `none` | none | none |
| 430 | 215×190 / 215×190 | yes | 0 | 6 | `none` | none | none |
| 768 | 384×560 / 384×560 | yes | 0 | 6 | `none` | none | none |
| 1024 | 532×720 / 532×720 | yes | 0 | 6 | `none` | none | none |
| 1280 | 666×720 / 666×720 | yes | 0 | 6 | `none` | none | none |
| 1440 | 749×720 / 749×720 | yes | 0 | 6 | `none` | none | none |
| 1920 | 998×720 / 998×720 | yes | 0 | 6 | `none` | none | none |

The airport is always left of the map; the two scenes never stack. Mobile keeps the 50/50 side-by-side scenes, the overlay and the 12-country "Routes from Bangladesh to" legend.

Functional search: filling Bangkok, 2026-12-20 → 2026-12-22, 2 adults, 0 children and submitting reached
`/en/hotels/?q=Bangkok&check_in=2026-12-20&check_out=2026-12-22&adults=2&children=0` with no console errors or failed requests.

### Section sweep

51 page visits covered:

- 12 public routes at 1440 and 390: home, destinations, destination detail, hotels, hotel detail, packages, package detail, search, guides, login, signup, quote request.
- 7 customer routes at 1440 and 390: dashboard, My Trips, My Enquiries, account settings, profile, notifications inbox, notification preferences.
- Agency portal: dashboard, all bookings, statement, KYC.
- Django admin: index, packages, bookings, hotels, destinations, users, price books; plus the staff dashboard.

Every visit returned HTTP 200 with no horizontal overflow, no broken images, no console errors and no failed network requests. No broken navigation was found. The mobile nav toggler opens the full navigation at 360, 390 and 768; the full nav is visible at 1280.

MFA was verified live for privileged roles: agency and admin logins correctly redirect to `/en/accounts/mfa/verify/`; a valid TOTP code reached the agency portal and staff dashboard. Temporary QA TOTP devices were removed afterwards, restoring the original demo-user state.

No in-scope application defect was found after the restoration, so no fix beyond the restoration was required. The inspect → test → recheck sequence was run for the hero and for each section group.

## 4. Verification

- Non-browser suite, run in three balanced shards to stay within the command limit: **789 passed, 3 skipped** (261 passed + 3 skipped; 263 passed; 265 passed).
- Browser regression suite `tests/test_browser_b2c.py`: **18 passed** in 143.77 s.
- Combined: **807 passed, 3 skipped**. The 3 skips are pre-existing.
- `manage.py check`: no issues (0 silenced).
- `makemigrations --check --dry-run`: no changes detected.
- The focused booking, payment, pricing, ON_REQUEST, security, production-settings and itinerary tests are inside the shards above and passed.

## 5. Business rules preserved

The diff is limited to the two presentation files. Package-led booking, Instant Booking, Request a Quote, ON_REQUEST enquiry-only, payment guards, admin-controlled availability and pricing, package-first My Trips and all API contracts are untouched. Their regression tests pass.

## 6. Security review

- `tests/test_security.py` (20) and `tests/test_production_settings.py` (23) passed.
- MFA is enforced for staff and AGENCY_OWNER/AGENCY_FINANCE; this was confirmed in the browser, not only in unit tests.
- No secret, key, certificate or `.env` was added. The diff contains only template and CSS text.
- No new dependency, endpoint, background job or external call was introduced.
- The temporary GitHub deploy key used for the push is deleted after the push.

## 7. Evidence

- `qa_artifacts/final_hero_2026-12-13/hero-{360,390,430,768,1024,1280,1440,1920}.png`
- `qa_artifacts/final_hero_2026-12-13/home-full-{390,1440}.png`
- `qa_artifacts/final_pages_2026-12-13/*.png` (public, customer, agency, admin, nav-open)
- `qa_artifacts/final_qa_2026-12-13/final_qa_report.json`
- `qa_artifacts/final_qa_2026-12-13/final_admin_agency_qa.json`

## 8. Delivery archives

The source and QA evidence ZIPs are generated from this final commit with `git archive`. Their SHA-256 checksums are written next to them in `DELIVERY/ATLAS_TRAVEL_SHA256SUMS_<shortsha>.txt` and reported in the delivery message. The archives are not committed, so their contents match the final commit exactly.

## 9. Remaining production blockers

- Approved legal text and public URLs.
- Meta WhatsApp credentials, approved templates and real delivery.
- Live payment gateway; payments remain sandbox-only.
- Production hosting, TLS, database, Redis, SMTP and backups.
- Real content and photography.

No production deployment, live payment, real email delivery or real WhatsApp delivery was performed or is claimed.
