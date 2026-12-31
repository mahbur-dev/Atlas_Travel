# Phase 2.11B — Remaining Pages Internal Browser Audit Report

**Project:** Atlas Travel Marketplace (Django 5.2 + Bootstrap 5, Atlas design tokens)
**Branch:** `freebuff/phase-0-5`
**Audit type:** Read-only internal-browser visual and interaction audit (no code changes)
**Date:** 2026-12-31
**Auditor:** Freebuff (Buffy)
**Continues:** `docs/PHASE_2_11_INTERNAL_BROWSER_VISUAL_INTERACTION_AUDIT_REPORT.md`

## 1. Environment

- **Server:** Django dev server, `DJANGO_ENV=dev`, `REDIS_URL=""`, `DJANGO_ALLOWED_HOSTS="*"` (dev only), port 3002.
- **Preview URL:** `https://pv-bdc2441bbbe2-a37l-e8d8be8f-9548-4bbe-8ff8-e0519490b1e9.freebuff.site/`
- **Browser:** Freebuff internal browser (Chromium-based), full browser mode, tab `D8D1D33EA83F0F1E3D16040033357923`.
- **Database state:** Development database has **zero** catalogue/user records (only auth Permission and ContentType rows). All catalogue listings therefore render empty states; no detail pages exist. No records were invented or created.
- **Viewport:** Only the internal browser's default desktop viewport. Viewport emulation is not exposed by the tool (`preview` = open/status/navigate/close; `preview_page` = snapshot/click/type/press/scroll/wait). All responsive breakpoints (1440×900, 1366×768, 768×1024, 390×844, 360×800) are **NOT TESTED in-browser**.
- **No transactions, bookings, quotations, payments, emails, SMS or WhatsApp messages were created.**

## 2. Exact URLs visited

| # | URL (relative) | Result | Screenshot |
|---|---|---|---|
| 1 | `/en/about/` | 200 | `docs/phase2_11b_about_en.png` |
| 2 | `/en/contact/` | 200 | `docs/phase2_11b_contact_en.png` |
| 3 | `/en/search/?q=beach` | 200 | `docs/phase2_11b_search_en.png` |
| 4 | `/en/discover/` | 200 | `docs/phase2_11b_discover_en.png` |
| 5 | `/en/packages/` | 200 | `docs/phase2_11b_packages_en.png` |
| 6 | `/en/hotels/` | 200 | `docs/phase2_11b_hotels_en.png` |
| 7 | `/en/experiences/` (Activities) | 200 | `docs/phase2_11b_activities_en.png` |
| 8 | `/en/experiences/experiences/` | 200 | `docs/phase2_11b_experiences_en.png` |
| 9 | `/en/experiences/guides/` | 200 | `docs/phase2_11b_guides_en.png` |
| 10 | `/en/experiences/excursions/` | 200 | `docs/phase2_11b_excursions_en.png` |
| 11 | `/en/transfers/` | 200 | `docs/phase2_11b_transfers_en.png` |
| 12 | `/en/guides/` (CMS travel guides) | 200 | `docs/phase2_11b_guides_cms_en.png` |
| 13 | `/en/quotes/request/` | 200 | `docs/phase2_11b_quote_request_en.png` |
| 14 | `/en/quotes/mine/` | 302 → login | — |
| 15 | `/en/portal/bookings/` | 302 → login | — |
| 16 | `/en/notifications/inbox/` | 302 → login | — |
| 17 | `/en/accounts/signup/` | 200 | `docs/phase2_11b_signup_en.png` |
| 18 | `/en/accounts/password/reset/` | 200 | `docs/phase2_11b_password_reset_en.png` |
| 19 | `/en/accounts/whatsapp/` | 302 → login | — |
| 20 | `/en/this-page-does-not-exist/` | 404 | `docs/phase2_11b_404_en.png` |
| 21 | `/en/accounts/login/` | 200 (F-01 recheck) | — |

**Note on access control:** URLs 14, 15, 16 and 19 correctly redirect unauthenticated visitors to `/en/accounts/login/?next=...`. This is expected behaviour; those pages are **NOT TESTED** because no approved test account exists in this dev database.

## 3. Language and viewport

- **Language:** All pages in this phase were visited in **English only**. Bangla versions were **NOT TESTED** in Phase 2.11B (catalogue/Bangla content not available; no records). Bangla homepage was covered in Phase 2.11.
- **Viewport:** Default desktop only; responsive viewports **NOT TESTED** (see §1).

## 4. Components inspected

Across the visited pages the following shared components were visually inspected and are consistent:

- **Header/announcement bar:** `support@atlas.local`, "Plan a custom trip", logo, "Open menu" button, sandbox banner. Consistent on all 200 pages.
- **Footer:** brand line, Request a quote CTA, EXPLORE / ACCOUNT / COMPANY columns, feature bullets, copyright and version string. Consistent.
- **Empty-state cards:** Catalogue listings (`/packages/`, `/hotels/`, `/experiences/*`, `/transfers/`, `/guides/`, `/discover/`, `/search/`) render an empty-state panel with a dashed border, a short message, and a primary "Request a quote" (or equivalent) action. Consistent across all listings.
- **Hero/page-head sections:** About, Contact, Search, Discover, Packages, Hotels, Activities, Experiences, Guides, Excursions, Transfers each render a page-head/hero with heading and supporting copy in Atlas typography.
- **Forms:** Quote request form (`/quotes/request/`) renders with labelled fields, required markers and a submit button; Signup and Password reset render labelled inputs and primary buttons; Search renders a query field. Field focus border observed on login (Phase 2.11).
- **Cards/buttons/badges:** Only empty-state and form components are rendered due to zero catalogue data; no catalogue cards, price badges, pagination, tabs or filters with results could be inspected.

## 5. Interaction results

| Interaction | Result |
|---|---|
| Navigate all 20 pages listed above | OK (expected 200 / 302 / 404) |
| Unauthenticated portal/quotes/notifications/whatsapp redirect to login | OK (correct `next=` param) |
| 404 page for unknown URL | OK (renders styled "Page not found" 404) |
| Search page with query `?q=beach` | OK (renders empty results) |
| Form field focus | OK (observed on login email field) |
| Catalogue filters, pagination, tabs, card clicks | NOT TESTED (no data/records) |
| FAQ accordion expand/collapse | NOT TESTED (no click) |
| Login/registration/password-reset submit | NOT TESTED (no test account; no external messages) |
| Mobile drawer open/close | Verified in Phase 2.11 |

## 6. Console and network findings

- **Network:** All static assets (Bootstrap, atlas-tokens/components/css/ui, fonts, htmx, alpine, atlas.js) returned 200 on every page. Cloudflare beacon 200.
- **Console:** Only two 404 console errors, both from the intentionally visited unknown URL (`/en/this-page-does-not-exist/` document 404 and `/favicon.ico` 404). The app serves `favicon.svg` (200); the missing `favicon.ico` is a benign LOW cosmetic/network item. No JavaScript errors or failed application XHR requests were observed.

## 7. Issues and severity

| Severity | Count | IDs |
|---|---|---|
| CRITICAL | 0 | — |
| HIGH | 0 | — |
| MEDIUM | 0 | — |
| LOW | 2 | F-01 (reconfirmed), F-02 (new) |

### F-01 (recheck) — "Keep me signed in" checkbox disabled while pre-checked
- **Page URL:** `/en/accounts/login/`
- **Language:** English
- **Viewport:** default desktop
- **Component:** "Keep me signed in" checkbox
- **Recheck result:** **Reproducible.** On a fresh navigation to `/en/accounts/login/`, snapshot uid `45_28` shows `checkbox "Keep me signed in" [disabled, invalid=false, checked=true]`. The control remains disabled and pre-checked.
- **Severity:** LOW
- **Evidence:** snapshot uid `45_28`; Phase 2.11 screenshot `docs/phase2_11_login_en.png`
- **Recommended correction:** Enable the checkbox or remove it and default to the chosen behaviour.
- **Reproducible:** Yes.

### F-02 — Missing `favicon.ico` returns 404
- **Page URL:** all pages (e.g. `/en/about/`)
- **Language:** all
- **Viewport:** default desktop
- **Component:** Browser favicon request
- **Exact issue:** Browser requests `/favicon.ico`, which returns 404; the app serves `/static/img/favicon.svg` instead. Causes a benign console 404 on every page.
- **Severity:** LOW
- **Evidence:** network log entries `GET .../favicon.ico → 404`
- **Recommended correction:** Add a `/favicon.ico` route/redirect to the SVG, or add a `<link rel="icon" href="...favicon.svg">` (may already exist) plus a root `favicon.ico` fallback.
- **Reproducible:** Yes.

## 8. NOT TESTED pages and reasons

| Area | Pages | Reason |
|---|---|---|
| Catalogue detail pages | destination/package/hotel/activity/experience/excursion/guide/transfer detail; hotel room selection | No seeded records exist in dev DB; slugs/IDs cannot resolve. Not invented. |
| Booking & quotation | package booking entry, hotel room selection, activity/experience booking entry, booking forms/summary, My Enquiries, quotation detail/acceptance/revision, payment entry | Requires records/authenticated session; submitting would create real data (disallowed). |
| Customer portal | dashboard, My Trips/Bookings, booking detail, notifications inbox/preferences, profile, account settings | Requires authenticated session; no approved test account in dev DB. Redirects to login (verified). |
| Authentication (post-login) | password change, email verification, MFA setup/verify, WhatsApp phone/verify/opt-in/opt-out, WhatsApp password reset | Login-protected; no test account; sending OTP/WhatsApp messages disallowed. |
| Special states | success/pending/validation-error messages, 403, 500 | Cannot trigger safely without records/sessions; 500 not safely accessible. |
| Bangla versions | all Phase 2.11B pages | Not available without catalogue content / not visited this phase. |
| Responsive viewports | all 5 breakpoints | Internal browser exposes no viewport emulation. |

## 9. Final recommendation

**ACCEPTED WITH MINOR ISSUES**

All public pages reachable with the current (empty) development database render correctly with consistent Atlas header, footer, typography, empty-state components and styling. Access-control redirects work as expected. The 404 page renders correctly. No CRITICAL/HIGH/MEDIUM issues were found. Two LOW findings are recorded: F-01 (reproducible disabled "Keep me signed in" checkbox) and F-02 (missing `/favicon.ico`, benign 404).

Catalogue detail pages, booking/quotation flows, authenticated portal, post-login authentication screens, special states, Bangla versions and responsive viewports remain **NOT TESTED** and must not be treated as passed. A follow-up audit with seeded safe development data, an approved test account, and viewport emulation is recommended before release.

No remediation or Phase 2.12 work was started. No source code, templates, CSS, JS, database records, migrations, `.env`, or repository state were modified by this audit.