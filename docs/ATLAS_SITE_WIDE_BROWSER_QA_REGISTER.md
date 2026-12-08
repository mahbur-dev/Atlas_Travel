# Atlas — site-wide internal browser QA register

Audit of the running Atlas Travel Marketplace application in the internal Cloud
Browser (Chromium), section by section, with each finding reproduced, triaged,
fixed where the fix was inside an authorised scope, and re-tested.

Date of pass: 2026-12-08. Application commit under test: `d12c0f8` plus the
fixes recorded in section 5 of this file.

## 1. Method and environment

| Item | Value |
|---|---|
| Browser | Internal Cloud Browser (Chromium 158), full browser mode |
| Application | `python manage.py runserver 0.0.0.0:3000`, `DJANGO_ENV=dev`, `DJANGO_DEBUG=1` |
| Preview origin | `https://pv-…-3d948cfc….freebuff.site` (chat preview proxy) |
| Database | MySQL 8.0.46 (Ubuntu package build, rootless prefix), `atlas`, `utf8mb4_0900_ai_ci` |
| Cache / queue | Redis 7.0.15 (local, `127.0.0.1:6379`) |
| Runtime | Python 3.12.3, Django 5.2.19, dependencies from the pinned `requirements.txt` |
| Seed | `manage.py seed_demo`, `manage.py seed_settings` |
| Interaction style | Real navigation, clicks, typing, form submits, wheel scrolling, viewport resizing, in-page `fetch` against the app's own endpoints |

The virtual machine was recycled between the PRE-2A-01 pass and this one, so the
runtime was rebuilt rootlessly (MySQL and Redis from distribution packages
extracted into `/tmp`, virtual environment from the unchanged lockfile). No
project dependency or lockfile was modified.

Two environment-only adjustments were needed to make the preview usable and are
not application defects: the dev server was started with the development-only
`DJANGO_ALLOW_ALL_HOSTS=1` switch (the preview proxy rewrites the `Host` header),
and `DJANGO_TRUST_PROXY_SSL_HEADER=1` with a trusted preview origin so CSRF
works behind the HTTPS proxy.

## 2. Accounts and data used

| Identity | Role | How it was used |
|---|---|---|
| anonymous | — | Public catalogue, search, quote form, login and signup pages, API endpoints |
| `customer@atlas.local` | Customer | Booking, payment, documents, notifications, profile, password reset request |
| `qa.auditor@example.com` | Customer | Created during this audit through the public signup form; e-mail verification, profile edit, quote request, quote acceptance, hotel booking and cancellation |
| `agency@atlas.local` | Agency owner | Agency portal, B2B pricing and booking, statement CSV; MFA enrolled during the audit |
| `admin@atlas.local` | Super admin | Staff dashboard, all 75 admin changelists, admin search and forms; MFA enrolled during the audit |
| `ops@atlas.local` | Booking manager | Used as the acting staff user when proposing a quote through the real service |

Records created by this audit (dev database only): bookings `ATL-2026-366470`,
`ATL-2026-195063`, `ATL-2026-535336` (cancelled), `ATL-2026-883395`,
`ATL-2026-508335`; quote requests `QT-202612-D76AC7`, `QT-202612-873600`,
`QT-202612-A5D414`; quote `QT-202612-DA2E30`; a QA departure (`pk 13`) in
`ON_REQUEST`. No pre-existing customer, booking, payment or agency record was
edited or deleted, except the deliberate, reverted `ON_REQUEST` flip of
departure `pk 10` used to reproduce SW-01 (restored to `SCHEDULED` immediately
after the test).

## 3. Section register

### 3.1 Homepage, navigation and footer

| Area | URL | Interactions | Result | Defect | Evidence |
|---|---|---|---|---|---|
| Homepage | `/en/` | Load, read sections, inspect links, console | PASS — real published destinations, packages and hotels; 0 console errors | — | `home-1440.png` |
| Homepage (Bengali) | `/bn/` | Load, compare copy | PASS — fully translated, `lang="bn"` | — | crawl log |
| Header navigation | all pages | Click every nav link; open user menu; sign out | PASS — links resolve, dropdown opens, sign-out works. The chrome is a semantic `<nav>`, not a `<header>` element | — | `mobile-nav-390.png` |
| Mobile menu | `/en/` at 390 px | Tap the toggler | PASS — menu opens, all links visible | — | `mobile-nav-390.png` |
| Footer | all pages | Inspect columns and links | PASS — Explore/Account/Support columns, real contact details | — | crawl log |
| Language switcher | all pages | Change select to Bengali and back | PASS — navigates to `/bn/…`, preserves query string | — | `package-detail-bengali-1440.png` |

### 3.2 Destination discovery

| Area | URL | Interactions | Result | Defect | Evidence |
|---|---|---|---|---|---|
| Destination list | `/en/destinations/` | Load, inspect cards and filters | PASS — both seeded destinations, filters present | — | crawl log |
| Cox's Bazar detail | `/en/destinations/coxs-bazar/` | Load, follow package and hotel links | PASS — attractions, packages and hotels listed | — | crawl log |
| Bangkok detail | `/en/destinations/bangkok/` | Load, follow links | PASS | — | crawl log |

### 3.3 Search, filters and sorting

| Area | URL | Interactions | Result | Defect | Evidence |
|---|---|---|---|---|---|
| Unified search | `/en/search/` | Type `bangkok`, press Enter | PASS — `/en/search/?q=bangkok`, results grouped by destinations, packages and hotels (7 links) | — | crawl log |
| Empty result | `/en/search/?q=zzzznothing` | Load | PASS — explicit empty state, no error | — | crawl log |
| Autocomplete | — | Search project for a suggestion endpoint, then for frontend wiring | PARTIAL — the backend endpoint `GET /api/v1/search/autocomplete/` exists (`apps/core/api_search.py`, covered by `tests/test_unified_search.py`); the search form posts normally and no frontend script calls it | SW-14 (corrected 2026-12-08) | code search, `templates/core/search.html` |
| Package filters | `/en/packages/` | Choose destination, sort, submit | PASS — `?q=&destination=bangkok&type=&duration=&max_price=&sort=price_low`, result set narrows to Bangkok | — | crawl log |
| Duration and price filters | `/en/packages/?duration=short&max_price=50000` | Load | PASS — filters applied server-side | — | crawl log |

### 3.4 Package listing and detail

| Area | URL | Interactions | Result | Defect | Evidence |
|---|---|---|---|---|---|
| Package list | `/en/packages/` | Load, open cards | PASS — both published packages, prices, duration labels | — | crawl log |
| Package detail (scheduled) | `/en/packages/bangkok-ayutthaya-five-days/?departure=10` | Load, change departure, read itinerary, hotels, inclusions | PASS — day-by-day plan, hotel component, terms, price | — | `package-detail-1440.png` |
| Package detail (Bengali) | `/bn/packages/…/?departure=10` | Load | PASS — itinerary, hotel and terms translated | SW-11 | `package-detail-bengali-1440.png` |
| Unpriced departure | `?departure=11` (Jan 2027) | Load, submit booking | FAIL then FIXED — page offered a price and a Book button; submit returned HTTP 500 | SW-12 | `2027-departure-shows-bookable.png` |

### 3.5 Departures, travellers, rooms and pricing

| Area | URL | Interactions | Result | Defect | Evidence |
|---|---|---|---|---|---|
| Departure selector | package detail | Change select, observe form and price | PASS — price and seats update per departure | SW-02 | crawl log |
| Party size | package detail | Set parties to 2, submit | PASS — party pricing applied | — | pay page |
| Price arithmetic | pay page | Compare subtotal, tax, fee, total | PASS — 2 × 106,596.00 = 213,192.00, tax 5% = 10,659.60, fee 500.00, due 224,351.60 | — | `02` pay page |
| Room lines | booking detail | Inspect room component | PASS — room type, hotel, stay dates and room count match the package | — | booking detail |

### 3.6 Instant booking and request-a-quote

| Area | URL | Interactions | Result | Defect | Evidence |
|---|---|---|---|---|---|
| Instant booking | package detail → `/book/` | Submit with real lead-traveller details | PASS — booking created, redirect to pay step | — | `ATL-2026-366470` |
| Payment page | `/en/booking/<ref>/pay/` | Read totals, hold timer | PASS — hold time, breakdown, gateway button | — | pay page |
| Sandbox gateway | `/en/payments/sandbox/<ref>/` | Approve payment | PASS — signed callback, booking confirmed | SW-03 (fixed) | sandbox page |
| Quote form | `/en/quotes/request/` | Submit with package, dates, budget, message | PASS — `QT-202612-D76AC7` created and listed | — | quote detail |
| Quote form validation | `/en/quotes/request/` | Submit return date before travel date | FAIL then FIXED — request was accepted | SW-06 | retest log |

### 3.7 ON_REQUEST behaviour and payment restrictions

| Area | URL | Interactions | Result | Defect | Evidence |
|---|---|---|---|---|---|
| On-request detail | `?departure=13` | Load, look for booking form | PASS — enquiry notice and quote CTA, no booking form, no `InStock` offer | SW-02 | crawl log |
| CTA routing | CTA click | Click the enquiry button | PASS — `/en/quotes/request/?package=4` with the package preselected | — | retest log |
| Price API | `POST /api/v1/packages/…/price/` | Post `departure_date=2027-01-21` | PASS — `409 DEPARTURE_ON_REQUEST` with `quote_request_url` | — | API log |
| Availability API | `GET /api/v1/packages/…/availability/?departure=13` | Load | PASS — `status: ON_REQUEST`, seats reported, sellable parties `null` | — | API log |
| Payment guard | booking on a flipped departure | Click pay, then gateway | PASS — guard message, no payment row, booking unchanged | SW-01 (UI) | `d1-onrequest-booking-pay-action.png` |

### 3.8 Standalone hotel pages and booking

| Area | URL | Interactions | Result | Defect | Evidence |
|---|---|---|---|---|---|
| Hotel list | `/en/hotels/` | Load, filters, open hotels | PASS — 3 hotels, star/price sorting controls | — | crawl log |
| Hotel detail | `/en/hotels/ocean-crest-resort/` | Set 10–13 Jan 2027, update | PASS — 3 nights, room availability, 30,425.00 total | — | crawl log |
| Room review | `/rooms/5/select/?check_in=…` | Read breakdown, fill guest details | PASS — 28,500.00 + 1,425.00 tax + 500.00 fee | — | review page |
| Hotel booking | `POST /en/booking/hotel/` | Submit, pay | PASS — `ATL-2026-535336` held then confirmed | — | booking detail |
| Cancellation | booking detail | Enter reason, request cancellation | PASS — Cancelled, refund 30,425.00 queued, credit note issued, actions removed | — | booking detail |

### 3.9 Registration, login and profile

| Area | URL | Interactions | Result | Defect | Evidence |
|---|---|---|---|---|---|
| Signup | `/en/accounts/signup/` | Create `qa.auditor@example.com` with terms accepted | PASS — account created, welcome and verification message | — | signup log |
| E-mail verification | verification link from console mail | Open link | PASS — verified, redirected to My bookings | — | verify log |
| Login | `/en/accounts/login/` | Sign in as each role | PASS — role routing correct | SW-09 | login log |
| MFA enrolment | MFA setup page | Enter current TOTP code | PASS — enabled, recovery codes shown once | — | MFA log |
| MFA verification | login as enrolled role | Enter TOTP code | PASS — access granted | SW-09 | dashboard |
| Profile | `/en/accounts/profile/` | Change name and phone, save | PASS — "Your profile has been updated." | — | profile log |
| Password reset | `/en/accounts/password/reset/` | Submit known address | PASS — generic "Check your email" (no account enumeration) | — | reset log |

### 3.10 Customer dashboard and My Trips

| Area | URL | Interactions | Result | Defect | Evidence |
|---|---|---|---|---|---|
| Role routing | `/en/dashboard/` | Load as customer, agency, staff | PASS — customer to My bookings, agency to portal, staff to operations | — | dashboard log |
| My bookings | `/en/booking/my/` | Load, filter by status | PASS — bookings listed newest first, filter narrows to Cancelled | — | filter log |

### 3.11 Booking details, payment, invoices and vouchers

| Area | URL | Interactions | Result | Defect | Evidence |
|---|---|---|---|---|---|
| Booking detail | `/en/booking/<ref>/` | Read summary, payments, documents, history | PASS — status, totals, payment rows, history transitions | — | booking detail |
| Voucher PDF | `/en/booking/<ref>/documents/<id>/` | Download | PASS — `200 application/pdf`, `ATL-VCH-2026-000001.pdf` | — | PDF check |
| Invoice PDF | same | Download | PASS — `200 application/pdf`, `ATL-INV-2026-000001.pdf` | — | PDF check |
| Credit note | after cancellation | Download | PASS — `ATL-CRN-2026-000001` issued and listed | — | booking detail |
| Post-payment flash | after sandbox approval | Read message | FAIL then FIXED — said "not confirmed yet" while the booking was Confirmed | SW-03 | retest log |

### 3.12 Quote submission and management

| Area | URL | Interactions | Result | Defect | Evidence |
|---|---|---|---|---|---|
| My quote requests | `/en/quotes/mine/` | Load | PASS — requests with reference, party, dates and status | — | quotes log |
| Quote detail | `/en/quotes/<ref>/` | Load before and after a proposal | PASS — brief, then proposal v1 with lines, tax, total, validity | — | quote detail |
| Proposal totals | quote detail | Compare lines and totals | PASS — 102,500.00 + 5,125.00 = 107,625.00 | — | quote detail |
| Accept and convert | quote detail → Accept | Click "Accept this quote" | PASS — booking `ATL-2026-195063` created, pay page at 107,625.00 | — | accept log |
| Pay converted quote | pay → sandbox | Approve | PASS — confirmed, voucher and invoice issued | SW-07 | booking detail |
| Reversed dates | `/en/quotes/request/` | Submit 20 Mar → 10 Mar | FAIL then FIXED — rejected with a clear message after the fix | SW-06 | retest log |

### 3.13 Agency registration, verification and portal

| Area | URL | Interactions | Result | Defect | Evidence |
|---|---|---|---|---|---|
| Agency portal | `/en/agency/` | Load as agency owner | PASS — bookings, confirmed, available credit, KYC status | — | `agency-portal-1440.png` |
| Agency bookings | `/en/agency/bookings/` | Load, filter | PASS — table with reference, product, status, total | — | portal log |
| Statement | `/en/agency/statement/` | Load, inspect ledger | PASS — limit, outstanding, available, ledger and allocations | — | portal log |
| Statement CSV | `?format=csv` | Download | PASS — `text/csv`, `atlas-credit-statement-DTP-2026-12-08.csv`, correct totals | — | CSV check |
| KYC submission | — | Look for an upload or submit route | BLOCKED — the portal shows "Not submitted yet." but the project exposes no KYC submission route, only tokenised document download | SW-15 | code search |
| Agency self-registration | — | Look for a public route | NOT IMPLEMENTED — agencies are created by an administrator | SW-16 | route map |

### 3.14 Agency discovery, pricing and booking

| Area | URL | Interactions | Result | Defect | Evidence |
|---|---|---|---|---|---|
| Agency pricing | package detail as agency | Read price | PASS — B2B book applied (168,000.00 less 8% = 154,560.00) | SW-08 | package detail |
| Agency booking | package detail → `/book/` | Submit one party | PASS — `ATL-2026-883395`, 154,560.00 + 7,728.00 tax + 500.00 fee | — | pay page |
| Agency payment | sandbox | Approve | PASS — confirmed, documents issued | — | booking detail |
| Portal roll-up | `/en/agency/` after payment | Reload | PASS — bookings 1, confirmed 1, available credit 337,212.00 | — | portal log |
| Credit ledger | `/en/agency/statement/` | Reload | PASS — credit authorised and payment allocated entries | — | portal log |

### 3.15 Admin dashboard and management modules

| Area | URL | Interactions | Result | Defect | Evidence |
|---|---|---|---|---|---|
| Admin index | `/admin/` | Load as super admin | PASS — Jazzmin index with every app | — | `admin-bookings.png` |
| All changelists | 75 model list pages | Load every one | PASS — all HTTP 200, no tracebacks, empty lists render cleanly | — | admin sweep |
| Booking search | `/admin/bookings/booking/` | Search `ATL-2026-883395` | PASS — single matching row | — | `admin-bookings.png` |
| Change form | booking change page | Load | PASS — 92 fields, no validation errors | — | admin log |
| Add form | `/admin/packages/packagedeparture/add/` | Load | PASS — 17 inputs, save control present | — | admin log |
| Access control | `/admin/` as customer | Load | PASS — redirected to admin login | — | access log |
| Staff dashboard | `/en/dashboard/staff/` | Load, read KPIs | PASS — counters and queues; "Open quote requests" was wrong | SW-10 | dashboard log |

### 3.16 Catalogue administration

| Area | URL | Interactions | Result | Defect | Evidence |
|---|---|---|---|---|---|
| Destinations | `/admin/destinations/*` | Load changelists | PASS — countries, cities, regions, destinations, attractions | — | admin sweep |
| Packages | `/admin/packages/*` | Load changelists | PASS — packages, versions, cost sheets, pricing, departures | — | admin sweep |
| Inventory | `/admin/inventory/*` | Load changelists | PASS — inventory days, blocks, reservations, holds | — | admin sweep |
| Pricing | `/admin/pricing/*` | Load changelists | PASS — books, rules, coupons, currencies, FX | — | admin sweep |

### 3.17 Accommodation, activities, reviews and CMS

| Area | URL | Interactions | Result | Defect | Evidence |
|---|---|---|---|---|---|
| Hotels and rooms | `/admin/hotels/*` | Load changelists | PASS — hotels, room types, rates, facilities, amenities, images | — | admin sweep |
| Activities and guides | `/admin/experiences/*` | Load changelists | PASS — activities, categories, guides, restaurants | — | admin sweep |
| Transport | `/admin/transport/*` | Load changelists | PASS — services, types, routes, vehicles | — | admin sweep |
| Reviews | — | Look for models, routes, templates | NOT IMPLEMENTED — the `reviews` app has no models or URLs | SW-17 | code search |
| CMS pages | — | Look for models, routes, templates | NOT IMPLEMENTED — the `cms` app has no models or URLs | SW-17 | code search |

### 3.18 Notifications, reports and audit logs

| Area | URL | Interactions | Result | Defect | Evidence |
|---|---|---|---|---|---|
| Outbox | database | Inspect queued events | PASS — four events queued by the booking and payment flow | — | DB check |
| Dispatch task | `dispatch_outbox` | Run the real task (no worker in this VM) | PASS — three in-app notifications created | — | task log |
| Inbox | `/en/notifications/inbox/` | Load, mark all read | PASS — unread count 3 → 0, bodies and links rendered | — | inbox log |
| Preferences | `/en/notifications/preferences/` | Toggle a channel and save | PASS — 28 checkboxes, change persisted | SW-05 | prefs log |
| Audit log | `/admin/core/auditevent/` | Load | PASS — audit events listed | — | admin sweep |
| Reports | `/en/agency/statement/?format=csv` | Download | PASS — the statement CSV is the reporting surface that exists | — | CSV check |

### 3.19 English and Bengali rendering

| Area | URL | Interactions | Result | Defect | Evidence |
|---|---|---|---|---|---|
| Bengali storefront | `/bn/`, `/bn/packages/`, `/bn/hotels/ocean-crest-resort/`, `/bn/quotes/request/` | Load each | PASS — 200, `lang="bn"`, navigation and body translated | — | crawl log |
| Bengali package detail | `/bn/packages/…/?departure=10` | Switch from English, then back | PASS — query string preserved, itinerary and hotel translated | SW-11 | `package-detail-bengali-1440.png` |
| Untranslated token | Bengali package detail | Scan for Latin words | FAIL — "INTERNATIONAL" (package type label) stays English | SW-11 | `package-detail-bengali-1440.png` |

### 3.20 Responsive layouts

| Area | URLs | Interactions | Result | Defect | Evidence |
|---|---|---|---|---|---|
| Seven widths | home, package list, package detail, hotel detail, quote form, staff dashboard, admin | 360, 390, 768, 1024, 1280, 1440, 1920 px | PASS — 49 page/width combinations, no document-level horizontal overflow | — | overflow sweep |
| Wide table | staff dashboard at 360/390 | Inspect the overflowing element | PASS — the table sits in `.atlas-scroll-x` with `overflow-x: auto`, so it scrolls inside its card by design | — | overflow sweep |
| Mobile navigation | home at 390 | Open the menu | PASS — Bootstrap collapse opens and lists every link | — | `mobile-nav-390.png` |

## 4. Defect log

Severity: Critical blocks a sale or corrupts data; High breaks a workflow or a
required rule; Medium gives wrong information or a dead end; Low is cosmetic or
a rough edge.

| ID | Severity | Finding | Root cause | Status |
|---|---|---|---|---|
| SW-12 | Critical | Booking a departure outside the active price book returned HTTP 500 | `book_package` did not catch `PriceBookNotFound`, which `price_party` raises when no book covers the travel date | FIXED |
| SW-13 | High | Three of four seeded departures (Jan/Feb 2027) have no covering B2C price book, so the demo cannot be booked past December | Seed creates departures 30–120 days ahead but price books only for the current calendar year | OWNER DECISION |
| SW-01 | Medium | A pending booking on an `ON_REQUEST` departure still shows "Pay now" and opens the payment page; the server guard blocks payment at the gateway step | Booking detail and pay templates do not consult the departure status; only `start_payment` guards | OUT OF SCOPE (WP06.2a) |
| SW-06 | Medium | A quote request with the return date before the travel date was accepted | The quote form view validated only name and e-mail | FIXED |
| SW-08 | Medium | Agency price (154,560.00) is 45% above the retail price (106,596.00) for the same departure | Seed sets `b2b_selling_price` to 168,000.00 against a 106,596.00 B2C price | OWNER DECISION |
| SW-10 | Medium | Operations dashboard "Open quote requests" always read 0 | The KPI counted `Quote` rows in `REQUESTED`/`IN_REVIEW`, but quotes start at `PROPOSED` | FIXED |
| SW-03 | Low | Post-payment flash said "Payment captured; the booking is not confirmed yet" while the booking was Confirmed | The in-memory booking was read before the webhook updated the row | FIXED |
| SW-02 | Low | `ON_REQUEST` departures appear in the departure selector as "(8 seats left)", indistinguishable from instant departures | The selector renders capacity only, not the departure status | PROPOSED |
| SW-04 | Low | Notification and e-mail links use the request host (`http://10.90.0.49:3000`) instead of the configured site URL | Templates build absolute links from `request.build_absolute_uri` | PROPOSED |
| SW-05 | Low | Saving notification preferences shows no confirmation | The view redirects without a message | PROPOSED |
| SW-07 | Low | Pay page for a quote-converted booking shows a dangling separator ("ATL-2026-195063 ·") | Template assumes a package title exists | PROPOSED |
| SW-09 | Low | After login the MFA setup/verify page is served at `/en/accounts/login/` instead of its own URL | The login view renders the MFA step directly instead of redirecting | PROPOSED |
| SW-11 | Low | "INTERNATIONAL" stays English on Bengali pages | Package type labels come from model choices, which are not translated | PROPOSED (needs migration) |
| SW-14 | Low | The search box offers no suggestions while typing | The backend endpoint exists (`/api/v1/search/autocomplete/`); the frontend never calls it. Root cause corrected 2026-12-08 — see the reconciliation register | PROPOSED |
| SW-15 | Low | Agency KYC cannot be submitted: the portal shows a status but no upload route | Only tokenised KYC document download exists | PROPOSED |
| SW-16 | Low | No public agency self-registration | Agencies are provisioned by an administrator | PROPOSED |
| SW-17 | Low | No review or CMS models, routes or templates | Feature not built | PROPOSED |

## 5. Fixes applied in this pass

| ID | Change | Files |
|---|---|---|
| SW-12 | `book_package` catches `PriceBookNotFound`, explains that the departure cannot be priced online, and hands the customer to the quote form with the package preselected | `apps/packages/views.py` |
| SW-06 | Quote request view parses both dates, rejects unparseable values and rejects a return date before departure | `apps/quotes/views.py` |
| SW-10 | Staff dashboard counts open `QuoteRequest` rows instead of `Quote` rows | `apps/core/views.py` |
| SW-03 | Sandbox payment reloads the booking before choosing the flash message, and the non-confirming branch explains that inventory confirmation is pending | `apps/payments/views.py` |
| i18n | Bengali copy for the four new messages, catalogue regenerated (566 strings, 0 untranslated) | `scripts/bn_travel.py`, `locale/bn/LC_MESSAGES/django.po`, `locale/bn/LC_MESSAGES/django.mo` |
| tests | Six regression tests covering all four fixes | `tests/test_site_wide_qa_fixes.py` |

No migration, no new model field, no new status and no business-rule change was
introduced. PRE-2A-01 behaviour is untouched: `ON_REQUEST` is still refused by
the central guard, the API still answers `409 DEPARTURE_ON_REQUEST`, and the
`ON_REQUEST` CTA still routes to the quote form.

## 6. Retests after the fixes

| ID | Retest in the browser | Result |
|---|---|---|
| SW-12 | Booked departure `?departure=11` again | `200` on `/en/quotes/request/?package=4` with "This departure cannot be priced online right now…", package preselected, no booking created |
| SW-06 | Submitted 20 Mar → 10 Mar | Stayed on the form with "The return date cannot be before the travel date."; no request created; a valid 10–15 Mar request still succeeds |
| SW-10 | Reloaded the staff dashboard | "2 OPEN QUOTE REQUESTS", matching the two open requests in the database |
| SW-03 | Paid a pending booking through the sandbox | "Payment successful. ATL-2026-508335 is confirmed." and the page shows Confirmed |

Adjacent behaviour was re-checked after the fixes: a normal 2026 departure still
books and pays, the quote form still accepts a valid window, the API still
returns `409` for `ON_REQUEST` and `422 PRICE_BOOK_NOT_FOUND` for an unpriced
date, and the Bengali pages still render the new messages.

## 7. Console and network summary

| Observation | Detail |
|---|---|
| JavaScript errors | None on any public or account page across the crawl |
| Failed requests | None; no missing static asset, font or image |
| Intentional 404 | The deliberately missing URL logs one `404` console entry, as expected |
| Server errors | One `500` was recorded for `POST /book/` on an unpriced departure (SW-12); after the fix the same action returns `200` |
| Throttling | The public API returns `429` when hammered, by design; no page interaction hit the limit |
| Redirects | Anonymous account pages redirect to login with `?next=`; customers are redirected away from `/en/agency/` and `/admin/` |

## 8. Automated checks

| Check | Result |
|---|---|
| Full test suite (`DJANGO_ENV=test`) | 586 passed, 3 skipped (the three skips are the pre-existing `tests/test_query_budgets.py` skips) |
| New regression tests | 6 passed |
| `manage.py check` | No issues |
| `makemigrations --check` | No changes detected |
| `scripts/verify_docs.py` | 0 problems |
| `git diff --check` | Clean |

## 9. Blocked items and approval requests

| Item | Why it needs a decision | Proposal |
|---|---|---|
| SW-01 | Touches the booking detail and pay templates, which belong to WP06.2a | Hide the pay action and short-circuit the pay page when the departure is `ON_REQUEST`; keep the guard as defence in depth |
| SW-13 | Seed data change | Create the following year's B2C price book in the seeder, or roll the book window forward |
| SW-08 | Pricing data change with commercial impact | Confirm the intended B2B net rate for the Bangkok package before changing the seed |
| SW-11 | Translating choice labels changes model `choices`, which generates a migration | Approve a labels-only migration plus Bengali copy |
| SW-02, SW-04, SW-05, SW-07, SW-09 | Cosmetic or UX polish outside the authorised defect set | Batch them into the next UI work package |
| SW-14, SW-15, SW-16, SW-17 | SW-14's backend exists and only the frontend integration is missing; the others do not exist yet | Scope SW-14 as a frontend integration task; scope the rest as new work packages |

## 10. Evidence index

| File | Shows |
|---|---|
| `qa_artifacts/site-wide/home-1440.png` | Homepage at 1440 px |
| `qa_artifacts/site-wide/package-detail-1440.png` | Package detail with departures and booking form |
| `qa_artifacts/site-wide/package-detail-bengali-1440.png` | Bengali package detail, including the untranslated type label |
| `qa_artifacts/site-wide/agency-portal-1440.png` | Agency portal with counters and credit |
| `qa_artifacts/site-wide/quote-request-390.png` | Quote form at 390 px |
| `qa_artifacts/site-wide/mobile-nav-390.png` | Mobile navigation opened at 390 px |
| `qa_artifacts/site-wide/admin-bookings.png` | Admin booking changelist and search |
| `qa_artifacts/site-wide/2027-departure-shows-bookable.png` | Unpriced departure offering a Book button (SW-12) |
| `qa_artifacts/site-wide/d1-onrequest-booking-pay-action.png` | Pending `ON_REQUEST` booking showing "Pay now" (SW-01) |
