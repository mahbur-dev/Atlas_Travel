# PRE-2A-01 — Internal Browser QA Register

**Date:** 2026-12-07
**Implementation commit under test:** `a7fc5f6e7e9e303f0f518b33668d870b76336b20` (`a7fc5f6`)
**Environment:** real MySQL 8.0.40 + Redis 7.0.15 + `manage.py runserver` (`DJANGO_ENV=dev`, `DEBUG=1`), demo data via `seed_demo`, inspected in the **internal cloud browser** (Chromium 158) through this chat's preview origin.
**Accounts:** `customer@atlas.local`, `agency@atlas.local`, `admin@atlas.local`, `ops@atlas.local` (password `AtlasDemo!2026`).
**Test data added:** one `ON_REQUEST` departure (pk 13, 21–24 Jan 2027) on `bangkok-ayutthaya-five-days`; one booking `ATL-2026-837386` created through the real UI. No existing record was deleted or rewritten, and departure pk 10 was restored to `SCHEDULED` after the guard test.

## 1. Scope of this register

This register covers the surfaces **authorized by PRE-2A-01** (OD-01, OD-02, OD-06, Q8): the public package detail CTA and JSON-LD, `is_bookable`/availability output, the web/API instant-booking refusal, the price API refusal, and the payment-start guard. It does **not** claim a full-site audit: sections of the mandate outside this work package were not justified to change and are listed in §5 as not inspected.

## 2. Inspection register

| # | Section | URL | Browser test performed | Result | Evidence |
|---|---|---|---|---|---|
| 1 | Package detail, `ON_REQUEST` (EN) | `/en/packages/bangkok-ayutthaya-five-days/?departure=13` | Rendered page; read booking card; enumerated forms | PASS — enquiry notice + "Request this departure"; no booking form; no "Book now"; no `InStock` in JSON-LD | `browser/01-on-request-detail-desktop.png` |
| 2 | Package detail, `SCHEDULED` (EN) | same, `?departure=10` | Rendered page; enumerated forms | PASS — instant form present (`action=/en/packages/.../book/`), "Sign in to book", JSON-LD `InStock` | network log, §3 |
| 3 | Enquiry CTA click | `/en/quotes/request/?package=4` | Clicked the CTA | PASS — navigates to the real enquiry form, package preselected ("Bangkok & Ayutthaya in Five Days") | §3 |
| 4 | Sign-in journey | `/en/accounts/login/?next=…` | Typed customer credentials, submitted | PASS — signed in, returned to the departure page | §3 |
| 5 | Instant booking, `SCHEDULED` | `POST /en/packages/bangkok-ayutthaya-five-days/book/` | Clicked "Book now" (parties 1) | PASS — booking `ATL-2026-837386` created, redirected to `/en/booking/ATL-2026-837386/pay/` | `browser/02-scheduled-payment-page.png` |
| 6 | Payment page, `SCHEDULED` | `/en/booking/ATL-2026-837386/pay/` | Rendered, checked totals and hold | PASS — 106,596.00 + 5,329.80 tax + 500.00 fee = 112,425.80 BDT, hold shown | `browser/02-scheduled-payment-page.png` |
| 7 | Payment guard (OD-06) | `POST /en/booking/ATL-2026-837386/pay/` with the departure flipped to `ON_REQUEST` | Clicked "Pay in sandbox gateway" | PASS — 302 back to the booking; message "This departure is available on request only. Request a quote and our travel designers will confirm availability before any payment."; **0** `Payment` rows; booking still `PENDING_PAYMENT`/`PENDING`, outstanding 112,425.80 unchanged | §3, `verification.log` |
| 8 | CTA reacts to status change | `?departure=10` after the flip | Reloaded the public page | PASS — instant form replaced by the enquiry CTA on the same departure | §3 |
| 9 | Hand-crafted booking POST | `POST /en/packages/.../book/` (fetch, valid CSRF, `departure=10`) | Submitted a request no rendered form offers | PASS — redirected to `/en/quotes/request/?package=4`; booking count stayed 1 | §3 |
| 10 | Price API refusal | `POST /api/v1/packages/bangkok-ayutthaya-five-days/price/` | fetch from the page | PASS — `409`, `DEPARTURE_ON_REQUEST`, `quote_request_url: /en/quotes/request/?package=4`, no `input_hash` | §3 |
| 11 | Availability API | `GET /api/v1/packages/.../availability/` | fetch from the page | PASS — row `status: ON_REQUEST`, `seats_available: 6`, no instant-bookability field | §3 |
| 12 | Bengali CTA | `/bn/packages/.../?departure=13` | Rendered in Bengali | PASS — notice and button use the new Bengali strings; no English left in the card; no overflow | `browser/03-on-request-detail-bengali.png` |
| 13 | Customer portal | `/en/booking/my/` | Rendered list | PASS — booking listed package-first with status and total | `browser/04-my-bookings.png` |
| 14 | Responsive layout (affected page) | same, 1920/1440/1280/1024/768/390/360 | `setViewportSize` + overflow measurement per width | PASS — no horizontal overflow at any width; CTA visible and ≥100 px wide; no instant form | §3 |
| 15 | Console and network | all pages above | `preview_logs` | PASS — no application console errors; all HTML/CSS/JS 200; the only 4xx seen were `GET /` and `favicon.ico` **400 before** the preview host was added to `ALLOWED_HOSTS`; none after the restart | §3 |
| 16 | Agency/partner 409 | `POST /api/v1/partner/bookings/` | Attempted B2B booking of an `ON_REQUEST` departure | **BLOCKED in browser** — the demo seed has no B2B price book, so the endpoint answers `422 PRICE_BOOK_NOT_FOUND` before the guard. Covered instead by `tests/test_on_request_gate.py` with the `b2b_price_book` fixture (409 + code + URL + no credit entry) | test log |

## 3. Raw observations recorded during the run

- `docs`-level: the price API now refuses before issuing `input_hash`, so a clean partner client cannot obtain a hash for an `ON_REQUEST` departure — the 409 partner path is reached only by a stale/cached hash or a crafted request. Intended (it closes the instant contract at the source), recorded for clarity.
- The availability API and the departure dropdown still show real remaining seats (`6 seats left`) for an `ON_REQUEST` departure. Capacity is true information and the approved decisions forbid only *instant bookability*, so this is not a defect; it is listed so a future reviewer does not mistake it for one.
- Departure pk 10 was flipped to `ON_REQUEST` for the guard test and restored to `SCHEDULED` afterwards; the pending booking `ATL-2026-837386` remains as demo data.

## 4. Defects

| ID | Severity | Section | Reproduction | Root cause | Disposition |
|---|---|---|---|---|---|
| D1 | Low | Booking detail `/en/booking/<ref>/` | Have a pending booking whose departure is `ON_REQUEST`; open the booking. A "pay" action is still offered; clicking it returns to the same page with the guard message | `templates/bookings/detail.html` renders the pay action from booking status only; it does not consider departure status. The guard in `start_payment` is correct and prevents any payment | **Out of scope — not fixed.** The approved PRE-2A-01 change set covers `templates/packages/detail.html` only; changing the booking detail template is a UI scope expansion. Recorded for owner approval (WP06.2a is the natural home) |
| D2 | Info | Public detail | — | Not a defect: `ON_REQUEST` rows deliberately show remaining seats | No action |

No critical or high-severity defect was found on any inspected surface.

## 5. Sections not inspected (outside the authorized work package)

The mandate's site-wide order (homepage, discovery, filters, search/autocomplete, hotels, activities, reviews, FAQs, CMS pages, quotes journeys, B2B portal pages, admin modules, vouchers/invoices, refunds, accessibility sweep) was **not** audited in this round. Those areas are unchanged by PRE-2A-01, and the instruction's own §5 forbids using a QA mandate as authorization to change unapproved areas. They remain for the next authorized work package.

## 6. Verdict

The PRE-2A-01 surfaces are **COMPLETE**: browser-inspected, interacted with, guard behaviours reproduced, one low-severity out-of-scope UI coupled defect recorded rather than silently fixed, responsive and Bengali output checked, and the automated suite green on the same commit.
