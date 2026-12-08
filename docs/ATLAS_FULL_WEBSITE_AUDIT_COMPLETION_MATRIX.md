# Full Website Audit — Completion Matrix

**Document ID:** QA-MATRIX-001
**Status:** Current position — the site is **not** fully audited. SW-13 and SW-08 policies were owner-approved 2026-12-08 and remain unimplemented.
**Date:** 2026-12-08
**Baseline:** commit `fc767a6` on `d12c0f8`
**Related:** [audit register](ATLAS_SITE_WIDE_BROWSER_QA_REGISTER.md) · [defect register](ATLAS_SITE_WIDE_REMAINING_DEFECT_REGISTER.md)

---

## 1. How to read this matrix

The audit covered the customer, agency and staff surfaces in the internal browser and
recorded evidence. It did **not** cover every write action, every role combination or
every failure path. This matrix exists so nobody reads the audit as a full sign-off.

| Mark | Meaning |
|---|---|
| **AUDITED** | Opened in the browser, interacted with as a real user, result recorded with evidence |
| **PARTIAL** | Opened and read, but some interactions in that area were not performed |
| **RENDER-ONLY** | Page loaded and inspected; no write or state-changing action was executed |
| **NOT AUDITED** | Not exercised at all |
| **ABSENT** | The capability does not exist in the product |

## 2. Sections fully audited

| Section | Surface | Interactions actually performed | Evidence |
|---|---|---|---|
| 3.1 Homepage, navigation, footer | `/en/`, mobile menu at 390 | Navigate every nav group, open and close the mobile menu | `home-1440.png`, `mobile-nav-390.png` |
| 3.2 Destination discovery | `/en/destinations/`, country and city pages | Browse, follow through to packages | crawl log |
| 3.3 Search, filters, sorting | `/en/search/`, `/en/packages/` | Query, filter by destination/theme/duration, sort by price and date | crawl log |
| 3.4 Package list and detail | `/en/packages/`, both packages | Open each, switch departures, read inclusions/exclusions/itinerary | `package-detail-1440.png` |
| 3.5 Departures, travellers, rooms, pricing | Package detail | Change departure, adults, children, parties; read the breakdown | `package-detail-1440.png` |
| 3.6 Instant booking and quote request | `/book/`, `/en/quotes/request/` | Book a 2026 departure end to end; submit a valid quote request | booking `ATL-2026-366470` |
| 3.7 ON_REQUEST behaviour | Departure 13, `/book/`, API | Attempt instant booking, observe the guard and the quote route | `d1-onrequest-booking-pay-action.png` |
| 3.8 Hotel pages and booking | `/en/hotels/ocean-crest-resort/` | Dates, room, hold, pay, then cancel with refund and credit note | booking `ATL-2026-535336`, `ATL-CRN-2026-000001` |
| 3.9 Registration, login, profile | `/en/accounts/*` | Sign up, verify e-mail, log in, edit profile, request a reset, enrol MFA | `qa.auditor@example.com` |
| 3.10 Customer dashboard and My Trips | `/en/dashboard/`, `/en/bookings/` | Load, open each booking, check status and totals | crawl log |
| 3.11 Booking detail, payment, invoice, voucher | `/en/bookings/<ref>/`, `/en/payments/<ref>/pay/` | Pay through the sandbox, download voucher and invoice PDFs | `application/pdf` 200 |
| 3.12 Quote submission and management | `/en/quotes/*` | Request, staff proposal, accept, convert to booking, pay | `ATL-2026-195063` |
| 3.14 Agency discovery, pricing, booking | `/en/agency/*` | Browse as the agency, price, book, read credit and statement CSV | `agency-portal-1440.png`, `ATL-2026-883395` |
| 3.19 Bengali rendering | `/bn/*` | Switch language, reload, preserve query string | `package-detail-bengali-1440.png` |
| 3.20 Responsive layouts | 7 widths, 7 surfaces | 49 combinations, overflow sweep at each width | overflow sweep log |

## 3. Sections partially audited

| Section | What was covered | What was not | Reason |
|---|---|---|---|
| 3.13 Agency registration, verification, portal | Portal load, counters, credit, statement CSV, agency booking and payment | KYC document submission (no route exists), public self-registration (no route exists), agency approval performed by staff in admin | Capability absent (F-2, F-3) |
| 3.15 Admin dashboard and modules | Dashboard KPIs, all 75 changelists, booking search, one change form read, one add form read, access-control redirects | Any save, delete or bulk action in any admin module | Mandate limited the audit to inspection; no data changes allowed |
| 3.16 Catalogue administration | Changelists for destinations, packages, versions, cost sheets, pricing, departures, inventory | Creating or editing a package, version, cost sheet, departure or price book | Same restriction; these are the highest-risk writes |
| 3.17 Accommodation, activities, reviews, CMS | Hotel, room, rate, facility, activity, guide, restaurant and transport changelists | Creating or editing inventory; reviews and CMS do not exist | Writes excluded; F-4, F-5 absent |
| 3.18 Notifications, reports, audit log | Outbox dispatch via the real task, inbox, mark-all-read, preferences save, statement CSV, audit list | Real SMTP delivery, bounce handling, scheduled worker behaviour, any other report surface | No SMTP provider and no worker in this environment |
| 3.11 PDF documents | Voucher and invoice return 200 `application/pdf` | Field-by-field correctness of the PDF bodies against the snapshot | Content verification was out of the audit's scope |

## 4. Areas not audited at all

| Area | Why it was not audited | What it would take |
|---|---|---|
| Admin write actions (create/edit/delete) for any of the 75 modules | Would change data; the mandate forbade it | A dedicated environment and an approved test data set |
| Admin bulk actions and exports beyond the agency statement | Same | Same |
| Full role/permission matrix (owner, manager, agent, finance, staff roles) | Only customer, agency and super-admin paths were exercised | A role-by-role walkthrough with separate accounts |
| Real payment gateway and real refund execution | Sandbox only; cancellations queue a refund | Gateway test credentials |
| Real e-mail delivery, SPF/DKIM, bounces | Console backend | An SMTP provider and a test domain |
| Refund settlement and reconciliation end to end | Refund was queued and a credit note issued; no settlement run | Gateway sandbox settlement plus finance review |
| Inventory concurrency, overbooking, race conditions | Single-user browser audit | Parallel load test against holds and capacity |
| Multi-currency pricing, FX conversion and rounding | BDT only in all data | Test data in a second currency |
| API authorisation edge cases, idempotency, webhook signatures | Only smoke-level API checks | A dedicated API security pass |
| Performance, load, query budgets under traffic | None | Load testing with production-like data |
| Accessibility (keyboard, screen reader, contrast, WCAG) | Not performed | An accessibility audit |
| Cross-browser (Safari, Firefox) and real mobile devices | Chromium only; responsive widths simulated | Device lab |
| Bengali admin, error pages, PDF content | Not performed | Targeted pass |
| Backup, restore, migration and upgrade paths | Not performed | Ops rehearsal |
| Security review (IDOR, CSRF coverage, rate limits, PII exposure) | Only incidental checks | A security assessment |

## 5. Admin pages where only changelist rendering was checked

All 75 model list pages returned HTTP 200 with no traceback. Nothing on these pages
was saved, deleted or bulk-edited. The groups inspected:

| Admin group | Pages | Verified | Not verified |
|---|---|---|---|
| Destinations | Countries, cities, regions, destinations, attractions | Render, search box, filters | Create/edit/delete, image handling |
| Packages | Packages, versions, cost sheets, pricing, departures, components | Render, booking search, one change form read, one add form read | Publish, approve pricing, edit departures, recalculate costs |
| Inventory | Inventory days, blocks, reservations, holds | Render | Allocate, block, release, override |
| Pricing | Price books, rules, coupons, currencies, FX rates | Render | Create a book, add rules, publish, coupon redemption |
| Hotels | Hotels, room types, rates, facilities, amenities, images | Render | Create rates, edit inventory, image upload |
| Experiences | Activities, categories, guides, restaurants | Render | All writes |
| Transport | Services, types, routes, vehicles | Render | All writes |
| Bookings | Bookings, passengers, snapshots | Render, search by reference | Status changes, cancellation, refund approval |
| Payments | Payments, refunds, credit notes | Render | Capture, refund, settle |
| Quotes | Quote requests, quotes, items | Render | Propose, accept, convert, expire |
| Agencies | Agencies, members, KYC documents, ledger | Render | Approve, set credit, adjust ledger |
| Notifications | Templates, deliveries, outbox | Render | Edit templates, resend |
| Core and accounts | Users, groups, audit events, settings | Render, access control | Create staff, change permissions |

## 6. Forms and actions still requiring real interaction testing

| Form or action | URL / entry point | Untested behaviour | Risk if wrong |
|---|---|---|---|
| Booking change form save | `/admin/bookings/booking/<id>/change/` | Editing status, dates, capacity or passengers | Snapshot and invoice inconsistency |
| Departure add/save | `/admin/packages/packagedeparture/add/` | Creating a departure, capacity, override | Unbookable or oversold inventory |
| Price book create and publish | `/admin/pricing/pricebook/add/` | Window, priority, inline rules, activation | Wrong price for a whole season (SW-13/08 area) |
| Cost sheet approval and pricing | `/admin/packages/packagespricing/` | Approve, override, margin checks | Wrong list price published |
| Refund approval and execution | `/admin/payments/refund/` | Approve, settle, gateway call | Money left in limbo |
| Coupon create and redeem | `/admin/pricing/coupon/add/`, checkout | Validity, limits, double redemption | Discount abuse |
| Agency approve and credit change | `/admin/agencies/agency/` | Approval, credit limit, ledger adjustment | Agency books beyond credit |
| Staff user creation and permissions | `/admin/accounts/user/add/` | Role assignment, scope | Privilege escalation |
| Admin bulk actions | Any changelist action menu | Selected-row operations | Mass data change |
| Password reset completion | `/en/accounts/password/reset/…` | Token use, new password, login | Account lockout |
| Package cancellation with penalty | `/en/bookings/<ref>/cancel/` | Penalty calculation against the policy | Wrong refund |
| Payment decline / failure path | `/en/payments/<ref>/pay/` | Failed authorisation, retry | Stuck booking |
| Booking double-submit | `/book/` | Duplicate booking on repeated submit | Double charge |
| Agency credit-limit refusal | Agency booking | Booking above the limit | Unbilled credit risk |
| Quote decline and expiry | `/en/quotes/*`, staff quote form | Terminal states and notifications | Stale quotes convertible |
| Mobile end-to-end booking | 390 px, full flow | Real touch flow, sticky controls | Mobile drop-off |
| Session timeout and logout | `/en/accounts/logout/` | Expiry behaviour, back button | Session leakage |
| Notification preference effect | `/en/notifications/preferences/` | Whether a channel actually suppresses delivery | Unwanted e-mail/SMS |

## 7. Evidence available

| Evidence | Location | Covers |
|---|---|---|
| Site-wide screenshots (9) | `qa_artifacts/site-wide/*.png` | Home, package detail, Bengali detail, agency portal, 390 forms, mobile nav, admin bookings, unpriced departure, ON_REQUEST pay action |
| Full test log | `qa_artifacts/site-wide/pytest-full.log` | 586 passed, 3 skipped |
| Documentation and check log | `qa_artifacts/site-wide/checks.log` | `check`, migrations, docs, i18n, whitespace |
| Environment record | `qa_artifacts/site-wide/environment.txt` | Versions and the preview-host workaround |
| PRE-2A-01 evidence | `qa_artifacts/pre-2a-01/` | ON_REQUEST API, guard and CTA captures |
| Audit register | `ATLAS_SITE_WIDE_BROWSER_QA_REGISTER.md` | Section-by-section results, defect log, retests |

## 8. Outstanding limitations

1. **Admin writes are unverified.** Every admin form was read, none was saved. The
   staff tooling that changes prices, inventory, bookings and refunds has not been
   exercised.
2. **Role coverage is partial.** Customer, agency and super-admin paths were tested;
   the granular staff and agency roles were not.
3. **No real payment or e-mail provider.** Sandbox payments and console e-mail only.
   A gateway or SMTP misconfiguration would not have been caught.
4. **No concurrency testing.** Capacity, holds and overbooking were exercised
   sequentially, never in parallel.
5. **Single browser.** Chromium only; responsive widths were simulated, not real
   devices.
6. **No accessibility, performance or security assessment.**
7. **PDF content not verified field by field**, only served correctly.
8. **Bengali coverage is storefront-level**; admin, e-mails and PDFs were not
   checked in Bengali.
9. **Five of seven departures have no price**, so the 2027 journeys were tested only
   through their failure and divert paths (SW-13; approved for implementation
   2026-12-08, not yet implemented).
10. **The agency price is commercially wrong** in seed data (SW-08), so agency totals
    were verified for correctness of mechanism, not of commercial intent (approved
    for implementation 2026-12-08, not yet implemented).

## 9. Delivery readiness statement

The website is **not fully audited** and is **not customer-delivery-ready**:

- 13 of the 17 recorded findings remain open; three of them (SW-13, SW-13a, SW-08)
  are owner-approved policy awaiting implementation, and the rest still need a
  decision, an approval or a work package.
- Admin write paths — the surfaces that control price, inventory and refunds — have
  never been executed, only rendered.
- No real payment gateway, e-mail provider, concurrency test, accessibility review or
  security assessment has been performed.
- The 2027 catalogue cannot be sold until price coverage is published (SW-13), and the
  agency channel quotes above retail until the B2B rate is corrected (SW-08). Both
  are approved (2026-12-08) but neither is implemented, so the limitation stands.
- SW-01 (ON_REQUEST payment journey) is open and awaits WP06.2a.

What can be said accurately: the audited customer, agency and staff **read and
purchase paths** behave as recorded, the four fixed defects are verified in the
browser, and the automated suite is green. Everything outside that envelope is
untested, and this matrix should be attached to any status report that says otherwise.

## 10. Scope of this document

An honest coverage statement. It does not close any gap, and it does not authorise
the work listed in sections 4–6.
