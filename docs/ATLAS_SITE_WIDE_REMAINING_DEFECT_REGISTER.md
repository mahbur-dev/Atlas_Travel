# Site-Wide Audit — Remaining Defect Register (Reconciled)

**Document ID:** QA-REG-002
**Status:** Reconciled after the audit at `fc767a6`; SW-13, SW-13a and SW-08 owner-approved 2026-12-08 with implementation pending. No new fix applied.
**Date:** 2026-12-08
**Baseline:** commit `fc767a6` on `d12c0f8`
**Supersedes nothing:** the evidence register remains
[the site-wide browser QA register](ATLAS_SITE_WIDE_BROWSER_QA_REGISTER.md)

---

## 1. How this register relates to the audit register

The audit register (`ATLAS_SITE_WIDE_BROWSER_QA_REGISTER.md`) records what was
inspected, in order, with evidence. This document is the **reconciliation**: the same
17 identifiers, each with its exact reproduction, current status, retest state,
approval need and proposed work package.

One companion finding is added and labelled **SW-13a**. It is not a new identifier in
the 17-item set; it is a detail-page consequence of SW-13 found by reading the view
during this follow-up, and it is filed under SW-13 so the original numbering stays
intact and nothing is quietly renumbered.

Status values: **FIXED** (code changed and browser-retested), **APPROVED —
IMPLEMENTATION PENDING** (owner decided the policy on 2026-12-08; no code or data
change yet), **OPEN — OWNER** (needs a commercial/data decision), **OPEN —
APPROVAL** (needs permission to change behaviour), **OPEN — FRONTEND INTEGRATION**
(the backend exists; the customer-facing wiring does not), **OPEN — FEATURE**
(capability does not exist). An approved item stays in this register until it is
implemented and retested; approval is not a fix.

## 2. Reconciled register

| ID | Severity | Area and exact URL / workflow | Reproduction | Status | Browser-retested | Owner approval | Proposed work package |
|---|---|---|---|---|---|---|---|
| SW-12 | Critical | `POST /en/packages/bangkok-ayutthaya-five-days/book/?departure=11` | Open a 2027 departure, choose travellers, press Book — before the fix: HTTP 500; after: 302 to `/en/quotes/request/?package=…` with a message, no booking created | FIXED | Yes — re-submitted in the browser, 200 quote form, no booking row | Not needed (authorised defect) | Done in `fc767a6` |
| SW-13 | High | Departures 8, 9, 11, 12 (2027 dates); `GET /en/packages/…/?departure=8` and the book action | Load a 2027 departure, note price coverage; `price_party` raises `PriceBookNotFound` for both segments; the web path now diverts to the quote form | **APPROVED 2026-12-08** — implementation pending (A-06-16) | Yes — the divert was retested; coverage verified by direct pricing calls | Recorded 2026-12-08: Option A + Option B in [the SW-13 brief](ATLAS_SW13_B2C_PRICEBOOK_OWNER_DECISION.md) | WP07.4 — Pricing coverage and guardrails (proposed) |
| SW-13a | Medium | `GET /en/packages/bangkok-ayutthaya-five-days/?departure=11` | Load a departure with no covering book: the page shows 106,596.00, a Book button and a JSON-LD `Offer`, although the server refuses the booking | **FIXED 2026-12-08 (C1)** | Yes — browser: no price, no Book CTA, coverage message, no `Offer`, at 360–1920 px and in Bengali | Not needed — A-06-16 UI protection delivered | WP07.4 / WP08.1 (C1 delivered; C2/C3 remain) |
| SW-01 | Medium | `/en/bookings/ATL-2026-508335/` and `/en/payments/<ref>/pay/` for a pending booking on an `ON_REQUEST` departure | Create a booking on departures 13 (ON_REQUEST); open the booking: "Pay now" is offered; the pay page opens and only the gateway step refuses | OPEN — APPROVAL (**not closed**) | Yes — confirmed still reproduces after the audit fixes | Yes — belongs to WP06.2a | WP06.2a — ON_REQUEST UI and payment journey (existing) |
| SW-06 | Medium | `POST /en/quotes/request/` | Submit travel 20 Mar, return 10 Mar — before: accepted; after: stays on the form with "The return date cannot be before the travel date.", no request created | FIXED | Yes — invalid window refused, valid 10–15 Mar accepted | Not needed (authorised defect) | Done in `fc767a6` |
| SW-08 | Medium | Agency quote and booking, `/api/v1/agency/quote/` and the portal booking flow | Price a 2026-12-29 Bangkok departure as the seeded agency: 154,560.00 unit / 162,788.00 total against 106,596.00 / 112,425.80 retail | **APPROVED 2026-12-08** — implementation pending (A-06-17) | Yes — the agency booking `ATL-2026-883395` was created at 162,788.00 during the audit | Recorded 2026-12-08: Option A, list × (1 − configured discount) in [the SW-08 brief](ATLAS_SW08_B2B_PRICING_OWNER_DECISION.md) | WP07.5 — B2B price configuration (proposed) |
| SW-10 | Medium | `/en/dashboard/staff/` | Load the dashboard: "Open quote requests" read 0 with two open `QuoteRequest` rows | FIXED | Yes — shows "2 OPEN QUOTE REQUESTS" | Not needed (authorised defect) | Done in `fc767a6` |
| SW-03 | Low | Sandbox payment on `/en/payments/<ref>/pay/` | Pay a pending booking: flash said "not confirmed yet" while the booking was Confirmed | FIXED | Yes — "Payment successful. ATL-2026-508335 is confirmed." | Not needed (authorised defect) | Done in `fc767a6` |
| SW-02 | Low | Departure selector on `/en/packages/…/` | Every departure reads "(N seats left)", including `ON_REQUEST`, which cannot be bought instantly | OPEN — APPROVAL | Not retested (unchanged) | Yes — UI copy on a sale surface | WP08.1 — Storefront UX polish (proposed) |
| SW-04 | Low | Notification inbox link and outbound e-mail link | Submit a quote request, open the inbox item or the console e-mail: links point at `http://10.90.0.49:3000/...` (request host) instead of the configured site URL | OPEN — APPROVAL | Not retested (unchanged) | Yes — outbound link behaviour | WP08.2 — Notification and e-mail links (proposed) |
| SW-05 | Low | `POST /en/notifications/preferences/` | Toggle a channel and save: no confirmation message appears, only a redirect | OPEN — APPROVAL | Not retested (unchanged) | No — cosmetic; batch approval | WP08.1 — Storefront UX polish (proposed) |
| SW-07 | Low | `/en/payments/<ref>/pay/` for the quote-converted booking `ATL-2026-195063` | Open the pay page: the heading renders "ATL-2026-195063 ·" with a dangling separator because the booking has no package title | OPEN — APPROVAL | Not retested (unchanged) | No — cosmetic; batch approval | WP08.1 — Storefront UX polish (proposed) |
| SW-09 | Low | `/en/accounts/login/` with an MFA-enrolled user | Sign in with e-mail, password and TOTP: the MFA step renders at the login URL instead of a dedicated verify URL, so refresh/back behaves unexpectedly | OPEN — APPROVAL | Not retested (unchanged) | No — cosmetic routing; batch approval | WP08.3 — Account routing polish (proposed) |
| SW-11 | Low | `/bn/packages/bangkok-ayutthaya-five-days/` | Switch to Bengali: "INTERNATIONAL" stays English; the label comes from `PackageType` model choices | OPEN — APPROVAL | Yes — captured in `package-detail-bengali-1440.png` | Yes — needs a labels-only migration | WP09.1 — Choice-label i18n (proposed) |
| SW-14 | Low | `/en/search/` search box; backend `GET /api/v1/search/autocomplete/` | Type a partial destination: no suggestion list appears and no request is made; the form only submits. The endpoint itself answers correctly when called directly (corrected 2026-12-08, §3.1) | OPEN — FRONTEND INTEGRATION | Yes — the UI made no suggestion request during the audit; endpoint behaviour is covered by `tests/test_unified_search.py` and was re-read in code on 2026-12-08 (no live request was made in this pass) | Yes — frontend scope only | WP10.1 — Search autocomplete frontend (proposed) |
| SW-15 | Low | `/en/agency/onboarding/` (agency portal KYC area) | The portal shows a KYC status but offers no upload or submit route; only the tokenised document download exists | OPEN — FEATURE | Yes — no upload control on the page | Yes — new scope | WP10.2 — Agency onboarding (proposed) |
| SW-16 | Low | `/en/agency/register/` (does not exist) | There is no public route, form or template for agency self-registration; agencies are created by an administrator | OPEN — FEATURE | Yes — route absent from the URLconf | Yes — new scope | WP10.2 — Agency onboarding (proposed) |
| SW-17 | Low | `/en/reviews/…`, `/en/pages/…` (do not exist) | `apps/reviews` and `apps/cms` are empty scaffolds — no models, URLs, admin or templates; no customer review, rating or CMS page exists | OPEN — FEATURE | Yes — code and URL inspection | Yes — new scope | WP10.3 — Reviews and CMS (proposed) |

## 3. SW-01 is deliberately still open

SW-01 is the **ON_REQUEST UI and payment journey** defect and is *not* closed by the
site-wide audit:

- **What a customer sees.** A pending booking on an `ON_REQUEST` departure
  (departures 13, 21 Jan 2027) offers "Pay now" on the booking page, and the pay page
  opens normally.
- **What protects the money.** The central `start_payment` guard refuses the payment
  and the API answers `409 DEPARTURE_ON_REQUEST`; no money moves. That guard is
  PRE-2A-01 and it stays exactly as it is.
- **Why it was not fixed in the audit.** The change belongs to WP06.2a — hiding the
  pay action and short-circuiting the pay page when the departure is `ON_REQUEST` —
  and the audit mandate excluded WP06.2a.
- **What "fixed" would mean.** The action is not offered, the pay page redirects with
  an explanation, and the guard remains as defence in depth.
- **Tracking.** This row stays in this register until WP06.2a is completed and
  browser-retested. It must not be marked resolved by the audit's `409` behaviour:
  the guard is the safety net, not the fix.
- **Unaffected by the 2026-12-08 pricing approvals.** A-06-16 and A-06-17 concern
  price coverage and B2B net pricing. They do not authorise, implement or close any
  part of the `ON_REQUEST` UI/payment journey, and SW-01 remains dependent on WP06.2a
  with its own implementation gate.

### 3.1 SW-14 correction — backend exists, frontend missing (2026-12-08)

The audit recorded "no suggestion endpoint exists". That was wrong. The verified
split:

| Layer | State | Evidence |
|---|---|---|
| Endpoint | **EXISTS** | `GET /api/v1/search/autocomplete/` → `apps/core/api_search.py` `AutocompleteAPIView` |
| Route | **EXISTS** | `apps/core/api_urls.py:22-23`, name `api:search-autocomplete` |
| Response | **EXISTS** | `{"data": [{"kind", "name", "slug", "url"}], "meta": {"count"}}`; kinds destination, package, hotel |
| Search rules | **EXISTS** | `apps/core/search.py`: `MIN_AUTOCOMPLETE_CHARS = 2`, `AUTOCOMPLETE_LIMIT = 8`; prefix before substring, then featured, then name; active destinations, published packages, active hotels only |
| Access and throttling | **EXISTS** | `AllowAny`, no authentication, `WindowedScopedRateThrottle` with the `search` scope (30/min production, 1000/min test) |
| Tests | **EXISTS** | `tests/test_unified_search.py` — minimum length, suggestions returned, maximum eight |
| Frontend wiring | **MISSING** | `templates/core/search.html:10-16` is a plain GET form; `static/js/atlas.js` has no autocomplete code |
| Browser QA | **NOT PERFORMED** | Nothing renders suggestions, so no journey exists yet |

**Remaining work:** frontend integration only — debounced fetch, suggestion list with
keyboard navigation and an accessible empty state, Bengali labels, then browser QA.
No backend, route, serializer or permission change is needed.

**Must not change:** the response contract, the 2-character minimum, the 8-suggestion
cap, the `search` throttle scope, and the public-only data boundary (BR-PRC-30).

**Classification:** incomplete workflow, not a missing feature and not a defect in
shipped backend code.

## 4. Fix summary (unchanged from `fc767a6`)

| ID | Change | Files |
|---|---|---|
| SW-12 | `book_package` catches `PriceBookNotFound`, explains the departure cannot be priced online, redirects to the quote form with the package preselected | `apps/packages/views.py` |
| SW-06 | Quote request parses both dates, rejects unparseable values and a return date before travel | `apps/quotes/views.py` |
| SW-10 | Staff dashboard counts open `QuoteRequest` rows | `apps/core/views.py` |
| SW-03 | Sandbox payment reloads the booking before choosing its flash message | `apps/payments/views.py` |
| i18n | Bengali copy for the four new messages; catalogue regenerated (566 strings, 0 untranslated) | `scripts/bn_travel.py`, `locale/bn/LC_MESSAGES/django.po`, `locale/bn/LC_MESSAGES/django.mo` |
| tests | Six regression tests | `tests/test_site_wide_qa_fixes.py` |

No migration, model field, status or business rule changed. PRE-2A-01 is untouched:
the `ON_REQUEST` guard still refuses payment, the API still answers `409`, and the
`ON_REQUEST` call to action still routes to the quote form.

## 5. Counts

| Status | Count | IDs |
|---|---|---|
| FIXED and browser-retested | 5 | SW-12, SW-06, SW-10, SW-03, SW-13a (C1) |
| APPROVED 2026-12-08 — implementation pending | 2 | SW-13, SW-08 |
| Open — approval (behaviour or UI) | 6 | SW-01, SW-02, SW-04, SW-05, SW-07, SW-09 |
| Open — approval (needs migration) | 1 | SW-11 |
| Open — frontend integration | 1 | SW-14 |
| Open — feature | 3 | SW-15, SW-16, SW-17 |
| **Total identifiers** | **17** (+1 companion, SW-13a) | |

### 5.1 Approvals recorded 2026-12-08

| Decision ID | Register entry | Findings covered | Implementation |
|---|---|---|---|
| A-06-16 | `PHASE_06_OWNER_DECISIONS.md` §7 | SW-13, SW-13a — Option A, Option B, unpriced-departure UI protection | NOT AUTHORISED |
| A-06-17 | `PHASE_06_OWNER_DECISIONS.md` §7 | SW-08 — B2B net = B2C list × (1 − configured trade discount), 8.00% | NOT AUTHORISED |

The approvals change the **decision state** of those three findings only. They do not
reduce the open count in the sense that matters for delivery: none of the three is
implemented, retested or releasable, and SW-01 is untouched.

Nothing is closed except the four defects that were fixed, tested and retested in the
browser. The thirteen open items are all awaiting a decision, an approval or a work
package — none of them is silently accepted.

## 6. Proposed work packages

Identifiers are proposals pending roadmap confirmation; only WP06.2a already exists.

| WP | Name | Contains | Type |
|---|---|---|---|
| WP06.2a | ON_REQUEST UI and payment journey | SW-01 | Existing, approved scope boundary |
| WP07.4 | Pricing coverage and guardrails | SW-13, SW-13a, seeder guardrail | Data policy + small code |
| WP07.5 | B2B price configuration | SW-08, optional upper-bound validation | Data policy + validation |
| WP08.1 | Storefront UX polish | SW-02, SW-05, SW-07 | UI batch |
| WP08.2 | Notification and e-mail links | SW-04 | Small code |
| WP08.3 | Account routing polish | SW-09 | Small code |
| WP09.1 | Choice-label i18n | SW-11 | Labels-only migration |
| WP10.1 | Search suggestions | SW-14 | New feature |
| WP10.2 | Agency onboarding | SW-15, SW-16 | New feature |
| WP10.3 | Reviews and CMS | SW-17 | New feature |

## 7. Scope of this document

Record-keeping only. No defect was fixed, re-fixed, downgraded or closed here, and no
application file was touched.
