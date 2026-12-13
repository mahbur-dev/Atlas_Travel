# Atlas — Phase B2C Browser QA Report

**Date:** 2026-12-09
**Git HEAD:** `c486bdb846b3b9d16e2acfc1ec5185b138a8da36`
**Build tested:** local Django development server, MySQL 8.0.40, Redis 7.2.5, `seed_demo` data plus the QA fixtures listed in the implementation report.
**Browser:** Playwright Chromium (cloud browser), real navigation and real form input.
**Languages:** English (`/en/`) and Bengali (`/bn/`).
**Viewports:** 1440×900 (desktop), 768×1024 (tablet), 390×844 (mobile).

---

## 1. Pages inspected

| Page | URL checked | EN | BN |
|---|---|---|---|
| Homepage | `/` | 200 | 200 |
| Unified search | `/search/?q=…` | 200 | 200 |
| Destination listing | `/destinations/` | 200 | 200 |
| Destination detail | `/destinations/coxs-bazar/` | 200 | 200 |
| Package listing + filters | `/packages/` | 200 | 200 |
| Package detail | `/packages/coxs-bazar-long-weekend/` | 200 | 200 |
| Package detail, ON_REQUEST departure | `?departure=7` | 200 | 200 |
| Travel guide listing | `/guides/` | 200 | not separately captured |
| Customer registration | `/accounts/signup/` | 200 | — |
| Login | `/accounts/login/` | 200 | — |
| Email verification | `/accounts/verify-email/<token>/` | 200 | — |
| Customer profile | `/accounts/profile/` | 200 | 200 |
| Checkout / payment step 1 | `/booking/<ref>/pay/` | 200 | — |
| Sandbox gateway | `/payments/sandbox/<ref>/` | 200 | — |
| Booking detail | `/booking/<ref>/` | 200 | 200 |
| My Trips | `/booking/my/` | 200 | 200 |
| Quote request | `/quotes/request/` | 200 | 200 |
| My quotes | `/quotes/mine/` | — | 200 |
| Notification preferences | `/notifications/preferences/` | 200 | 200 |
| Notification inbox | `/notifications/inbox/` | 200 | — |
| 404 page | `/this-page-does-not-exist/` | 404 (correct) | — |

Console errors and failed network requests: **zero** on all 200 responses. The only console entry was on the deliberate 404 page.

Horizontal overflow measured as `documentElement.scrollWidth − clientWidth`: **0 px at 390, 768 and 1440** on every page above. No off-screen element was found at 390 px. The mobile hamburger opens the navigation panel and all links are reachable.

---

## 2. Journeys

### Journey A — SCHEDULED instant booking (passed)
Visitor → login (`customer@atlas.local`) → package → SCHEDULED departure 30 Dec 2026 → Book now → payment page → sandbox "Approve payment" → confirmation → My Trips.

Observed:
- Detail page showed "From 62,868.00 BDT per party" and 10 seats left.
- Booking `ATL-2026-186454` was created and redirected to `/booking/ATL-2026-186454/pay/`.
- Checkout showed subtotal 62,868.00 + tax 3,143.40 + service fee 500.00 = **due 66,511.40 BDT**.
- Sandbox payment `PAY-202612-62B27490` succeeded, the booking became **Confirmed**, and a voucher (`ATL-VCH-2026-000001`) and invoice (`ATL-INV-2026-000001`) appeared.
- My Trips listed the booking with the same total.

No Pay Now action was exposed for an ON_REQUEST departure at any step.

### Journey B — ON_REQUEST enquiry (passed)
Visitor → package with ON_REQUEST departure → "Request this departure" → quote form → "Send request" → confirmation.

Observed:
- The departure select showed "10 Mar 2027 – 13 Mar 2027 — On request — confirmation required".
- The detail page showed the on-request notice and the "Request this departure" button; **no Pay Now**.
- The quote form pre-filled the package and, after the D-B2C-02 fix, the travel and return dates.
- Submission created `QT-202612-AFFDF9` (English) and `QT-202612-04C156` (Bengali, now with a Bengali success message).
- The quote request appears on `/quotes/mine/`.

### Journey C — Existing booking, status and cancellation (passed)
Customer → My Trips → booking detail → "Request cancellation".

Observed:
- Booking detail showed the confirmed status, payment row, documents and history.
- Cancellation returned "Cancelled. Penalty 18860.40 BDT, refund 47651.00 BDT queued."; the status changed to **Cancelled**, a pending refund and a credit note (`ATL-CRN-2026-000001`) appeared.
- Bengali cancellation showed the translated message.
- The second (unpaid) booking was also cancellable and produced a zero refund, as expected.

### Registration and account (passed)
Signup with a new e-mail → welcome message and My Trips empty state → verification link from the console e-mail backend → "Your email address is verified. You can book now." → profile page edits and account security panel.

---

## 3. Search and discovery

| Check | Result |
|---|---|
| Destination/package search results | Pass |
| Package filters (destination, type, duration, budget, sort) | Pass |
| Autocomplete API + list on `/search/` | Pass: typing "cox" showed "Cox's Bazar / DESTINATION" and "Cox's Bazar Long Weekend / PACKAGE" |
| Keyboard navigation | Pass: ArrowDown + Enter opened the destination result |
| Empty query / no results | Pass: empty state renders, no error |
| Bengali labels | Pass on listing/search pages |

No autocomplete defect was found. The homepage search form intentionally has no autocomplete panel; the search page does.

---

## 4. Defects found in browser QA

| ID | Page | Severity | Status |
|---|---|---|---|
| D-B2C-01 | Homepage | Accessibility / SEO — no `h1` | Fixed; verified in EN and BN |
| D-B2C-02 | Quote request from ON_REQUEST departure | Usability — chosen dates lost | Fixed; verified |
| D-B2C-03 | Package checkout | Copy — "Rooms held until" on a package | Fixed; verified |
| D-B2C-04 | Quotes / cancellation messages on Bengali pages | Localisation — English text | Fixed; verified |
| D-B2C-05 | Booking detail, My Trips, payment status, documents | Localisation — English enum labels on Bengali pages | Verified, not fixed (needs migration; see implementation report §4) |
| D-B2C-06 | Package detail, booking detail | Copy — "1 nights", "1 room(s)", "1 children" | Verified, not fixed |
| D-B2C-07 | Notification preferences | Copy — raw `email / booking.created` identifiers | Verified, not fixed |

---

## 5. Accessibility spot checks

- Skip link present; landmark navigation present.
- One `h1` per page after the homepage fix; heading order on listing pages is h1 → h2 → h3.
- Form labels are associated with their inputs on login, signup, profile, quote and booking forms.
- Buttons have accessible text; the mobile menu toggle is a real `<button>`.
- No image is missing `alt`: the tested pages render zero `<img>` elements because the demo records have no hero images. Alt-text rendering could therefore not be exercised in this run.
- Not performed: automated axe-core scan (the local Chromium libraries and the axe-core npm package are not installed in this environment), screen-reader testing, colour-contrast measurement, zoom to 200 %. These remain outstanding.

---

## 6. Evidence

All screenshots are under `qa_artifacts/b2c/` (34 files).

| Evidence | Path |
|---|---|
| Home EN desktop (after h1 fix) | `final_home_en_desktop.png` |
| Home BN desktop (after h1 fix) | `final_home_bn_desktop.png` |
| Mobile 390 home EN / BN | `mobile390__en_.png`, `mobile390__bn_.png` |
| Mobile 390 package list / detail / destination / login | `mobile390__en_packages_.png`, `mobile390__en_packages_coxs-bazar-long-weekend_.png`, `mobile390__en_destinations_coxs-bazar_.png`, `mobile390__en_accounts_login_.png` |
| Mobile navigation open | `mobile390_menu_open.png` |
| Search autocomplete | `search_autocomplete.png` |
| Journey A: detail → pay → sandbox → confirmation | `journeyA_1_detail.png`, `journeyA_2_pay_after_fix.png`, `journeyA_3_sandbox.png`, `journeyA_4_confirmation.png` |
| Journey B: ON_REQUEST detail, quote form, sent | `journeyB_1_on_request_detail.png`, `journeyB_2_quote_form.png`, `journeyB_3_quote_sent.png` |
| Journey C: My Trips, detail, cancelled | `journeyC_1_my_trips.png`, `booking_detail.png`, `journeyC_3_cancelled.png` |
| Registration form / after | `signup_form.png`, `signup_after.png` |
| Profile | `profile_en.png` |
| Notification preferences | `notification_prefs.png` |
| Bengali booking, My Trips, profile, prefs, quotes | `bn_bn_booking_ATL-2026-186454_.png`, `bn_bn_booking_my_.png`, `bn_bn_accounts_profile_.png`, `bn_bn_notifications_preferences_.png`, `bn_bn_quotes_mine_.png` |
| Bengali cancellation after fix | `bn_cancel_after_fix.png` |
| Bengali ON_REQUEST package | `bn_bn_packages_coxs-bazar-long-weekend__departure_7.png` |

---

## 7. Not covered

- Real payment provider (sandbox gateway only, by instruction).
- Real SMTP delivery and Bengali transactional e-mails.
- Celery worker / asynchronous notification dispatch.
- Production HTTPS, proxy headers and secure-cookie behaviour.
- Tablet 768 px was measured for overflow on the main pages but only the desktop and mobile screenshots were kept.
- Hotels were outside the requested B2C page list and were not re-tested beyond the package booking's room line.
