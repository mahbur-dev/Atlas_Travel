# PHASE 2.11D — FINAL B2C BROWSER VISUAL & RESPONSIVE ACCEPTANCE AUDIT REPORT

**Project:** Atlas Travel Marketplace  
**Branch:** `freebuff/bdc2441bbbe2116719f56778`  
**Mode:** Read-only audit  
**Date:** 2026-12-31  
**Final status:** CONDITIONALLY READY FOR REVIEW

---

## 1. Audit scope and method

This audit was read-only. No application source, template, CSS, SVG, database, or environment file was changed. The only new files are this report and screenshot evidence under `docs/phase2_11d_*.png`.

Runtime verification used the local Django development server on `0.0.0.0:3002` with `DJANGO_ENV=dev`, `REDIS_URL=""`, and `DJANGO_ALLOWED_HOSTS="*"`. Pages were opened in the cloud browser and inspected through snapshots, screenshots, console logs, and network logs.

The development database was empty. No records were created and no authentication was bypassed.

---

## 2. Environment and viewport evidence

- Browser: Chromium 158 (cloud browser user agent: `Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36`)
- Actual viewport used for all screenshots: **432 x 518 CSS pixels** (`devicePixelRatio: 1.25`)
- `window.resizeTo(1440, 900)` was attempted and did not change the viewport. The internal browser did not provide viewport emulation.

Requested responsive sizes:

| Requested size | Status | Evidence |
|---|---|---|
| 1440 px desktop | NOT TESTED | Browser viewport could not be changed |
| 1024 px tablet/compact desktop | NOT TESTED | Browser viewport could not be changed |
| 768 px tablet | NOT TESTED | Browser viewport could not be changed |
| 390 px mobile | NOT TESTED | Browser viewport could not be changed |
| 360 px small mobile | NOT TESTED | Browser viewport could not be changed |

The only layout evidence is the actual 432 x 518 px viewport, which exercises the mobile layout.

---

## 3. Page coverage

Statuses: PASS = page rendered without application errors in the tested viewport; NOT TESTED = could not be verified with the available data or access.

| Page | URL tested | Status | Notes |
|---|---|---|---|
| Homepage (EN) | `/en/` | PASS | Screenshot: `phase2_11d_home_en.png` |
| Homepage (BN) | `/bn/` | PASS | Bengali rendering observed; screenshot: `phase2_11d_home_bn.png` |
| About | `/en/about/` | PASS | Screenshot: `phase2_11d_about_en.png` |
| Contact | `/en/contact/` | PASS | Screenshot: `phase2_11d_contact_en.png` |
| Search | `/en/search/` | PASS | Rendered with empty/no-data state; screenshot: `phase2_11d_search_en.png` |
| Discover | `/en/discover/` | PASS | Screenshot: `phase2_11d_discover_en.png` |
| Destinations list | `/en/destinations/` | PASS | Empty state rendered; screenshot: `phase2_11d_destinations_en.png` |
| Packages list | `/en/packages/` | PASS | Empty state rendered; screenshot: `phase2_11d_packages_en.png` |
| Hotels list | `/en/hotels/` | PASS | Empty state rendered; screenshot: `phase2_11d_hotels_en.png` |
| Activities | `/en/experiences/activities/` | PASS | Empty state rendered; screenshot: `phase2_11d_activities_en.png` |
| Experiences | `/en/experiences/experiences/` | PASS | Empty state rendered; screenshot: `phase2_11d_experiences_en.png` |
| Excursions | `/en/experiences/excursions/` | PASS | Empty state rendered; screenshot: `phase2_11d_excursions_en.png` |
| Guides (experience) | `/en/experiences/guides/` | PASS | Empty state rendered; screenshot: `phase2_11d_guides_en.png` |
| Guides (CMS) | `/en/guides/` | PASS | Screenshot: `phase2_11d_guides_cms_en.png` |
| Transfers | `/en/transfers/` | PASS | Empty state rendered; screenshot: `phase2_11d_transfers_en.png` |
| Quote request | `/en/quotes/request/` | PASS | Form rendered; screenshot: `phase2_11d_quote_request_en.png` |
| Login | `/en/accounts/login/` | PASS | Screenshot: `phase2_11d_login_en.png` |
| Signup | `/en/accounts/signup/` | PASS | Screenshot: `phase2_11d_signup_en.png` |
| Password reset | `/en/accounts/password/reset/` | PASS | Screenshot: `phase2_11d_password_reset_en.png` |
| 404 page | `/en/this-page-does-not-exist/` | PASS | Screenshot: `phase2_11d_404_en.png` |
| Dashboard | `/en/dashboard/` | NOT TESTED | Redirects to login as expected; no test account available |
| My Trips | `/en/booking/my/` | NOT TESTED | Redirects to login as expected; no test account available |
| Catalogue detail pages | Various detail URLs | NOT TESTED | Development database has no catalogue records |
| Booking detail / pay / cancel | Booking reference URLs | NOT TESTED | Requires booking data and authentication |
| Authenticated account pages | Settings, password change, profile, MFA | NOT TESTED | Requires an authenticated account |
| Other Bengali pages | `/bn/about/`, `/bn/contact/`, etc. | NOT TESTED | Only `/bn/` home was verified |

---

## 4. Visual component check

| Component | Result | Evidence |
|---|---|---|
| Header and navigation | PASS in tested viewport | Mobile header renders; menu opens and closes |
| Mobile navigation | PASS | Snapshot after opening menu showed all navigation links and close button |
| Footer | PASS | Footer links and legal text render in screenshots |
| Cards and image ratios | NOT FULLY TESTED | Cards render; no pixel measurement was performed |
| Buttons and CTA hierarchy | PASS in tested viewport | Primary actions use blue; secondary links use neutral styling |
| Form controls and validation | PASS | Login, signup, password reset, quote request, and search forms render |
| Badges and status indicators | PASS | Semantic status colours remain separate from brand colours |
| Icons | PASS | SVG favicon and Bootstrap icons render |
| Empty states | PASS | Destination, package, hotel, activity, experience, excursion, guide, and transfer lists show empty states |
| Language switcher | PASS | Mobile menu contains English / বাংলা selector |
| Hero section | PASS in tested viewport | Hero renders with search overlay; screenshot: `phase2_11d_hero_viewport.png` |

---

## 5. Browser console and network findings

- Console messages: two errors, both `Failed to load resource: the server responded with a status of 404 ()`.
- Network log: one failed request: `GET .../favicon.ico → 404 (Other)`.
- All application HTML, CSS, JavaScript, font, and image requests returned 200. RUM/XHR requests returned 204.
- No JavaScript exceptions were observed.
- Earlier 401 responses from the `5tnz...agent37.app` hostname were environment access artifacts, not application defects. The application hostname used for this audit returned 200 for tested pages.

---

## 6. Favicon diagnosis

### Configuration inspected

`templates/base.html` contains:

```html
<link rel="icon" href="{% static 'img/favicon.svg' %}" type="image/svg+xml">
```

No `/favicon.ico` route, redirect, or static file is configured.

### Reproduction

- `GET /favicon.ico` returns `404 text/html; charset=utf-8` (4085 bytes).
- `GET /static/img/favicon.svg` returns `200 image/svg+xml` (325 bytes).
- The browser still requests `/favicon.ico`, producing a 404 in the console on page loads.

### Cause

The application serves an SVG favicon only. Browsers also request `/favicon.ico` automatically. Because no ICO file or route exists, that request returns the Django 404 page.

### Smallest safe correction (not applied in this audit)

Add a static `favicon.ico` fallback, or add a lightweight redirect/route from `/favicon.ico` to the SVG favicon. If the favicon is regenerated, use the approved brand colour `#1C5CDD` for the background and `#FFFFFF` for the glyph; remove the current teal `#0f6f6c`, warm paper `#f7f4ee`, and gold `#e09e36`.

---

## 7. Hero SVG assessment

### Source inspected

- File: `templates/core/_hero_bg.html`
- Included by: `templates/core/home.html` line 8
- Size: 355 lines
- Unique colours: many non-brand illustration hues, including sky blues, warm paper, browns, and orange/red pins.

### Assessment

The hero partial is a decorative illustration, not UI chrome. Its colours are illustration colours, not approved Atlas brand UI colours. The approved brand colours remain:

- Primary Blue: `#1C5CDD`
- Accent Red: `#D60F0F`
- Surface White: `#FFFFFF`

The illustration contains warm/orange-red accents such as `#e05a3a`, `#d94f3d`, and `#ff8c1a`. These are not `--accent` (`#D60F0F`) and should not be treated as brand red in UI components.

### Screenshot-based assessment

The hero rendered at the tested 432 x 518 px viewport with the search overlay visible. No JavaScript or network error was caused by the hero. This audit did not measure horizontal overflow or perform breakpoint testing, so layout performance at other widths is not claimed.

### Recommendation

Leave the illustration unchanged unless a separate illustration recolour task is approved. If brand strictness is required, recolour the SVG in a dedicated task rather than mixing it into CSS remediation.

---

## 8. Skipped tests

Phase 2.11C-R verification ran:

```text
tests/test_browser_b2c.py tests/test_bengali.py tests/test_static_asset_versioning.py
```

Result: **22 passed, 18 skipped**.

All 18 skips are in `tests/test_browser_b2c.py`. Each skip has the same reason:

```text
Chromium cannot start in this environment: BrowserType.launch:
Executable doesn't exist at .../chromium_headless_shell-1194/chrome-linux/headless_shell
```

These are environment limitations, not intentional skips and not product failures.

| # | Test name | Line | Skip reason |
|---|---|---|---|
| 1 | `test_destination_discovery_reaches_package_detail` | 253 | Chromium executable missing |
| 2 | `test_scheduled_package_booking_pays_and_appears_in_my_trips` | 273 | Chromium executable missing |
| 3 | `test_on_request_departure_creates_enquiry_and_lists_it` | 293 | Chromium executable missing |
| 4 | `test_signup_verifies_email_and_then_logs_in` | 336 | Chromium executable missing |
| 5 | `test_dashboard_links_to_my_trips_and_booking_detail` | 373 | Chromium executable missing |
| 6 | `test_my_trips_filter_and_group_pagination` | 404 | Chromium executable missing |
| 7 | `test_account_settings_and_password_change` | 438 | Chromium executable missing |
| 8 | `test_must_change_password_blocks_web_and_api` | 471 | Chromium executable missing |
| 9 | `test_another_customers_booking_is_not_reachable` | 512 | Chromium executable missing |
| 10 | `test_mobile_package_booking_has_no_horizontal_overflow` | 530 | Chromium executable missing |
| 11 | `test_whatsapp_number_verification_and_opt_in` | 610 | Chromium executable missing |
| 12 | `test_whatsapp_wrong_code_stays_on_the_page` | 651 | Chromium executable missing |
| 13 | `test_whatsapp_disabled_state_is_explained` | 673 | Chromium executable missing |
| 14 | `test_whatsapp_recovery_falls_back_to_email_when_disabled` | 683 | Chromium executable missing |
| 15 | `test_whatsapp_pages_render_in_bengali` | 689 | Chromium executable missing |
| 16 | `test_quote_detail_and_enquiry_list` | 701 | Chromium executable missing |
| 17 | `test_notification_inbox_renders` | 714 | Chromium executable missing |
| 18 | `test_branded_pages_have_no_mobile_overflow` | 731 | Chromium executable missing |

`test_bengali.py` and `test_static_asset_versioning.py` passed.

---

## 9. Brand compliance

Confirmed from `static/css/atlas-tokens.css`:

| Token | Value | Status |
|---|---|---|
| `--primary` | `#1C5CDD` | Approved |
| `--accent` | `#D60F0F` | Approved |
| `--surface` | `#FFFFFF` | Approved |
| `--paper` | `#FFFFFF` | Approved |
| `--ink` | `#1a1a1a` | Neutral gray |
| `--ink-2` | `#4b5563` | Neutral gray |
| `--ink-3` | `#5f6368` | Neutral gray; 6.05:1 on white |
| `--gold` | `#6b7280` | Neutralised |
| `--ok` | `#1c6347` | Semantic status colour |
| `--warn` | `#8a5a12` | Semantic status colour |
| `--danger` | `#952d24` | Semantic status colour |

Contrast values carried from Phase 2.11C-R:

- `#5f6368` on white: 6.05:1
- `#5f6368` on `#f3f4f6`: 5.50:1
- `#5f6368` on `#f9fafb`: 5.79:1
- White on `#1C5CDD`: 5.79:1
- White on `#D60F0F`: 5.34:1

Rejected Pine/Clay/Gold/Warm Paper hues were not found in CSS or templates except `static/img/favicon.svg`, which still uses teal `#0f6f6c`, warm paper `#f7f4ee`, and gold `#e09e36`.

---

## 10. Remaining defects and severity

| ID | Defect | Severity | Status |
|---|---|---|---|
| D-01 | `/favicon.ico` returns 404 on every page | Low | Open |
| D-02 | Favicon SVG uses rejected teal/warm-paper/gold hues | Low | Open |
| D-03 | Hero SVG uses a non-brand illustration palette | Low | Open; decorative only |
| D-04 | Responsive breakpoints at 1440/1024/768/390/360 px were not tested | High (audit gap) | NOT TESTED |
| D-05 | Authenticated and data-dependent flows were not tested | High (audit gap) | NOT TESTED |
| D-06 | Playwright browser tests cannot run because Chromium is not installed | Medium (CI gap) | Open |

---

## 11. Final recommendation

The public B2C pages render correctly in the tested mobile viewport, and the brand CSS complies with the approved palette and contrast requirements. The main open items are the favicon 404, the favicon SVG palette, the hero illustration palette, and the untested responsive breakpoints and authenticated flows.

**Recommendation:** Mark Phase 2.11D as conditionally ready for review. Do not start Phase 2.12 until the favicon correction and responsive/authenticated coverage gaps are either fixed or explicitly accepted.
