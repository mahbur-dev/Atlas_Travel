# B2C — Browser regression and final functional verification

Date: 10 December 2026
Scope: B2C customer portal only. No B2B, agency, KYC, reseller, pricing,
payment, cancellation, migration or legal-content changes.

## 1. Why the browser could not run before

| Symptom | Cause |
| --- | --- |
| `Host system is missing dependencies` at launch | Chromium links libraries from both `/usr/lib/x86_64-linux-gnu` and `/lib/x86_64-linux-gnu`. Only the first directory was on `LD_LIBRARY_PATH`, so `libdbus-1.so.3` stayed unresolved. |
| `Page crashed` on the first `goto` | The sandbox has no `/usr/share/fonts` and no fontconfig file. Skia aborts the renderer with `FATAL: SkFontMgr_FontConfigInterface.cpp Not implemented` as soon as a page draws text. |

Both causes are environment problems, not application defects. No system
package was installed and no root access was used.

Fix (repeatable, outside the repository tree):

```bash
.venv/bin/python scripts/browser_libs_resolve.py   # extracts the library closure
bash scripts/browser_libs_setup.sh                 # writes the path file and fonts
export LD_LIBRARY_PATH=$(cat $HOME/atlas-infra/browserlibs.path)
export FONTCONFIG_FILE=$HOME/atlas-infra/fontconfig/fonts.conf
```

`scripts/browser_libs_resolve.py` now writes both library directories to
`$ATLAS_INFRA/browserlibs.path`. `scripts/browser_libs_setup.sh` writes the same
path and extracts Liberation fonts plus a `fonts.conf`. The commands in
`scripts/browser_qa.py` and `scripts/a11y_audit.py` were corrected to use that
path file.

Verified: Chromium 141.0.7390.37 starts, renders text, and reports
`document.fonts.check("16px Liberation Sans") == true`.

## 2. Browser regression suite

File: `tests/test_browser_b2c.py` (new).

It uses pytest-django's `live_server`, so the Django test database and a real
HTTP server are used: no manual dev server, no seeded demo data, no live
inventory. The module adds `LD_LIBRARY_PATH` and `FONTCONFIG_FILE` itself when
the extracted assets exist, and it **skips with a clear message** if Chromium
cannot start or render, so a broken browser never looks like a pass.

Command:

```bash
.venv/bin/python -m pytest tests/test_browser_b2c.py -v
```

Result: **10 passed in 130 s**. Combined with the existing portal tests:

```bash
.venv/bin/python -m pytest tests/test_browser_b2c.py tests/test_customer_portal.py -q
# 61 passed in 136 s
```

Coverage, all through real clicks, form posts and redirects:

| # | Test | Journey |
| --- | --- | --- |
| 1 | `test_destination_discovery_reaches_package_detail` | Destinations list → destination detail → package card → package detail with itinerary |
| 2 | `test_scheduled_package_booking_pays_and_appears_in_my_trips` | Package detail → book → payment step → sandbox approve → booking confirmed → My Trips → booking detail |
| 3 | `test_on_request_departure_creates_enquiry_and_lists_it` | ON_REQUEST departure shows the enquiry panel, no Book now button → prefilled quote form → My Enquiries → enquiry detail with the message |
| 4 | `test_signup_verifies_email_and_then_logs_in` | Signup form → verification e-mail → verification link → logged out → login with the new password |
| 5 | `test_dashboard_links_to_my_trips_and_booking_detail` | Dashboard → View booking, My Trips quick link → group → Details |
| 6 | `test_my_trips_filter_and_group_pagination` | 25 upcoming bookings → `1 / 3` → Next → `upcoming_page=2` → status filter `CONFIRMED` → filter `REFUNDED` shows the filtered empty state → Clear filters |
| 7 | `test_account_settings_and_password_change` | Settings → save currency and timezone → Change password → login with the new password |
| 8 | `test_must_change_password_blocks_web_and_api` | Flagged user: dashboard and My Trips redirect to the change page; `/api/v1/me/` returns 403 `PASSWORD_CHANGE_REQUIRED` while `/api/v1/health/` stays 200; after the change the portal and `/api/v1/me/` return 200 |
| 9 | `test_another_customers_booking_is_not_reachable` | Another customer's booking detail and pay page return 404; the reference is absent from My Trips |
| 10 | `test_mobile_package_booking_has_no_horizontal_overflow` | 390 × 844: package detail, payment, sandbox, confirmation, My Trips; horizontal overflow 0 px on every page |

Each test also fails on an uncaught JavaScript error in the page.

Two test-harness decisions, both documented in the file:

- The login form is submitted from the password field. Every page header has
  its own search form whose submit button is also `button[type=submit]`, so
  clicking the first submit button on the page does not sign in.
- The API test signs a token with `apps.core.tokens.issue_token_pair` instead of
  calling `/api/v1/auth/login/`, because login is rate limited per client IP and
  the suite shares one. The endpoint throttle itself is unchanged and already
  covered by `tests/test_api_auth.py`.

## 3. Final page-level verification

Every in-scope customer route was requested as a signed-in customer. All
returned 200 except the two expected cases below.

| Route | Status |
| --- | --- |
| `/en/` home | 200 |
| `/en/search/` | 200 |
| `/en/dashboard/` | 200 |
| `/en/packages/`, `/en/packages/<slug>/` | 200 |
| `/en/destinations/`, `/en/destinations/<slug>/` | 200 |
| `/en/hotels/`, `/en/hotels/<slug>/` | 200 |
| `/en/guides/` | 200 |
| `/en/quotes/request/`, `/en/quotes/mine/`, `/en/quotes/<ref>/` | 200 |
| `/en/booking/my/`, `/en/portal/bookings/` | 200 |
| `/en/booking/<ref>/`, `/en/booking/<ref>/pay/` | 200 |
| `/en/accounts/profile/`, `/settings/`, `/password/change/`, `/password/reset/` | 200 |
| `/en/notifications/inbox/`, `/preferences/` | 200 |
| `/en/accounts/signup/` | 302 to the dashboard (already signed in — correct) |
| `/en/booking/hotel/` | 405 (POST-only endpoint, reached by the room-selection form — correct) |
| Bengali: `/bn/`, `/bn/search/`, `/bn/dashboard/`, `/bn/booking/my/`, `/bn/accounts/settings/`, `/bn/quotes/mine/` | 200 |

No new incomplete or non-functional customer page was found. No 5xx response
and no missing page appeared.

## 4. Accessibility and keyboard review

Checked in the browser at 1440 × 900 and 390 × 844 on My Trips:

- Skip link is the first tab stop, visible on focus, targets `#main`, outline
  `solid 3px`.
- One `h1` per page; matching `lang` attribute (`en`, `bn` verified earlier).
- No unlabelled `input`, `select` or `textarea` on the audited pages.
- Horizontal overflow: 0 px on dashboard, My Trips, packages, settings and
  quote request at both widths.

No confirmed defect. Optional enhancements (not defects, not implemented):
richer focus styling on card links and a visible reduced-motion preference note.

## 5. Evidence

Screenshots (untracked QA folder, excluded from Git):

- `qa_artifacts/b2c_browser_2026-12-10/desktop-1440__{dashboard,my-trips,packages,settings,quote-request}.png`
- `qa_artifacts/b2c_browser_2026-12-10/mobile-390__{dashboard,my-trips,packages,settings,quote-request}.png`

Screenshots were inspected: navigation, status chips, prices and the mobile
menu render correctly with real fonts.

## 6. Files changed

| File | Change |
| --- | --- |
| `tests/test_browser_b2c.py` | New: 10 Playwright journeys against `live_server` |
| `scripts/browser_libs_resolve.py` | Records both library directories in `browserlibs.path` |
| `scripts/browser_libs_setup.sh` | Writes both library directories, extracts fonts, writes `fonts.conf` |
| `scripts/browser_qa.py` | Run command uses the recorded library path |
| `scripts/a11y_audit.py` | Run command uses the recorded library path |

No application code, template, model, migration, pricing, payment or legal
content was touched. Nothing is staged, committed, pushed or deployed.

## 7. Remaining blockers (unchanged)

1. **Terms of Service and Privacy Policy** content and URLs are still not
   supplied by the owner. No placeholder text was published.
2. Browser regression runs in this environment need the extracted libraries and
   fonts. A CI runner with `playwright install-deps` available does not need
   them.
3. Firefox and WebKit were not exercised; only Chromium is installed.
4. Currency and timezone remain display-only preferences, by design.
