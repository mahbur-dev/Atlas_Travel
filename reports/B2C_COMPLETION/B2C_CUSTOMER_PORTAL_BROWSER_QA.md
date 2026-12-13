# B2C Customer Portal — Browser QA

Date: 10 December 2026
Environment: local Django dev server, sandbox payments, MySQL 8.0.40 and Redis 7.2.5 on the same VM.
Browser: Chromium through the chat preview (Playwright). Host: the current preview hostname.
Accounts: `customer@atlas.local` (main customer), `qa.customer.1796843040364@atlas.local` (second customer), plus a temporary signup account created and verified during QA.

## 1. Journeys checked

| # | Journey | Result |
|---|---|---|
| 1 | Sign up from a package page, then follow the verification e-mail link | Passed. The `next` value survived signup and verification, and the verified user landed on `/en/packages/coxs-bazar-long-weekend/`. Message: "Your email address is verified. You can book now." |
| 2 | Sign in with `next=/en/dashboard/` | Passed. Landed on the dashboard as the customer. |
| 3 | Customer dashboard | Passed. Greeting, four counters, active enquiry, recent booking, quick links, no overflow. |
| 4 | My Trips | Passed. Only the non-empty "Cancelled" group is shown; booking reference, product, destination, dates, status, payment status, amount, next action and details link are visible. |
| 5 | My Enquiries and pagination | Passed. With 12 requests: page 1 shows 10 rows, pager reads "1 / 2", Next opens `?page=2` with 2 rows. Bengali page 2 also shows 2 rows. |
| 6 | Account Settings | Passed. Language, preferred currency and timezone fields render and save; labels are translated in Bengali ("ভাষা", "পছন্দের মুদ্রা", "সময় অঞ্চল"). |
| 7 | Change password | Passed. Page renders with current password, new password and confirmation fields. The current-password requirement is covered by the focused tests. |
| 8 | Notification Preferences | Passed. Reached from the account menu, footer and settings. Channels show as E-mail, In-app, SMS, WhatsApp (Bengali: ইমেইল, অ্যাপের ভিতরে, এসএমএস, হোয়াটসঅ্যাপ); events show as human labels. |
| 9 | Bengali status labels | Passed on My Trips. Status chips showed "বাতিল হয়েছে" and "সফল" with no English status text for those chips. Dashboard heading is "আবার স্বাগতম, Rafi". |
| 10 | Logout and protected page | Passed. After logout, `/en/dashboard/` redirected to `/en/accounts/login/?next=/en/dashboard/`. |
| 11 | Anonymous booking access | Passed. `/en/booking/ATL-2026-186454/` redirected to login with `next`. |
| 12 | Cross-customer access (second signed-in customer) | Passed. Booking detail, pay page, enquiry detail and document download all returned **404**. |

## 2. Viewports

Screenshots were taken at 1440 × 900, 768 × 900 and 390 × 900 for English and Bengali.

| Page | 1440 | 768 | 390 |
|---|---|---|---|
| Dashboard | EN, BN | EN, BN | EN, BN |
| My Trips | EN, BN | EN, BN | EN, BN |
| My Enquiries | EN, BN | EN, BN | EN, BN |
| Account Settings | EN, BN | EN, BN | EN, BN |
| Change password | EN, BN | EN, BN | EN, BN |
| Notification Preferences | EN, BN | EN, BN | EN, BN |

Horizontal-overflow check: `document.documentElement.scrollWidth` equalled the viewport width on the dashboard, My Trips and My Enquiries at 768 and 390 in both languages, and on settings, password change and notifications at 768 and 390 in both languages.

## 3. Screenshots

All files are in `qa_artifacts/b2c_portal/` (40 files).

- English: `en_1440_dashboard.png`, `en_1440_my_trips.png`, `en_1440_my_enquiries.png`, `en_1440_enquiries_page1.png`, `en_1440_enquiries_page2.png`, `en_1440_settings.png`, `en_1440_password_change.png`, `en_1440_notifications.png`, `en_768_*`, `en_390_*`.
- Bengali: `bn_1440_dashboard.png`, `bn_1440_my_trips.png`, `bn_1440_my_enquiries.png`, `bn_1440_settings.png`, `bn_1440_password_change.png`, `bn_1440_notifications.png`, `bn_768_*`, `bn_390_*`, `bn_390_enquiries_page2.png`.
- Dashboard evidence: `dashboard_en_desktop.png` (earlier naming).

Note: the QA enquiry rows used to make pagination visible were deleted after the check.

## 4. Defects found and fixed during QA

1. Bengali dashboard heading rendered in English because the extractor had recorded `Welcome back, {{ name }}` instead of the interpolation msgid. The template now uses `{% trans "Welcome back" %}` with the name appended, and the stale entry was removed.
2. Account settings labels "Locale" and "Preferred currency" appeared in English on the Bengali page; explicit translated labels were added.
3. Notification channels `sms` and `whatsapp` appeared in raw lowercase; the channel label map now covers them in both languages.
4. My Trips showed empty groups with "Nothing in this group."; empty groups are now hidden.
5. The settings locale redirect leaked the active language into later requests; it now uses `translation.override()`.

## 5. Not checked in the browser

- Real payment provider redirects (sandbox only).
- Real e-mail delivery (verification links were read from the server log).
- Keyboard-only navigation, screen-reader output and colour contrast; these need a separate accessibility audit.
- Very large booking lists (My Trips has no pagination).
- Production hostnames, HTTPS certificates and CDN behaviour.
