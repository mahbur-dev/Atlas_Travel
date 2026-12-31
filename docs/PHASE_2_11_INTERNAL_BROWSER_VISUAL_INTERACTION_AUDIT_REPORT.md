# Phase 2.11 — Internal Browser Visual & Interaction Audit Report

**Project:** Atlas Travel Marketplace (Django 5.2 + Bootstrap 5, Atlas design tokens)
**Branch:** `freebuff/phase-0-5`
**Audit type:** Read-only internal-browser visual and interaction audit (no code changes)
**Date:** 2026-12-31
**Auditor:** Freebuff (Buffy)

## 1. Browser and environment details

- **Server:** Django development server (`manage.py runserver`), `DJANGO_ENV=dev`, `REDIS_URL=""` (file-based cache fallback), `DJANGO_ALLOWED_HOSTS="*"` (dev only, to permit the internal browser's host).
- **Preview URL used:** `https://pv-bdc2441bbbe2-a37l-e8d8be8f-9548-4bbe-8ff8-e0519490b1e9.freebuff.site/`
- **Browser:** Freebuff internal browser (Chromium-based), full browser mode, tab id `D8D1D33EA83F0F1E3D16040033357923`.
- **Database:** Development database with no seeded catalogue records (destinations/packages/hotels all empty), so list pages render empty states.
- **Payments:** Sandbox mode banner displayed ("Sandbox mode — payments are simulated locally. No real money moves.").
- **No transactions, bookings, quotations, payments, emails, SMS or WhatsApp messages were submitted.**

## 2. Exact pages visited

| # | URL (relative) | Language | Screenshot |
|---|----------------|----------|------------|
| 1 | `/en/` | English | `docs/phase2_11_home_en.png` |
| 2 | `/en/destinations/` | English | `docs/phase2_11_destinations_en.png` |
| 3 | `/en/accounts/login/` | English | `docs/phase2_11_login_en.png` |
| 4 | `/bn/` | Bangla | `docs/phase2_11_home_bn.png` |

Additional in-page interaction performed on page 3 (login): opened and closed the mobile navigation drawer (dialog "Atlas Travel Marketplace") and inspected its contents; language switcher observed inside the drawer (English / বাংলা).

## 3. English and Bangla coverage

- **English:** Homepage, Destinations listing, Login — visited and screenshotted.
- **Bangla:** Homepage — visited and screenshotted. Bangla strings render correctly (serif/sans typography, no clipping observed in the screenshot). Destinations listing and Login were **not** visited in Bangla (time/data constraints); recorded as NOT TESTED.

## 4. Viewports actually tested

- **Desktop default viewport** of the internal browser (approximately 1440×900-class). **Only this viewport was available.**
- The internal browser exposed no viewport-emulation control (`preview` supports only `open/status/navigate/close`; `preview_page` supports `snapshot/click/type/press/scroll/wait`). Therefore the following required viewports were **NOT TESTED in-browser**: 1440×900, 1366×768, 768×1024, 390×844, 360×800. Responsive behaviour is inferred from source/CSS only and is recorded as not browser-verified.

## 5. Page-by-page findings

### 5.1 Homepage (`/en/`) — ACCEPTED (visual)
- Header: logo "Atlas Travel Marketplace" with blue "A" badge, hamburger "Open menu" button. Top announcement bar `support@atlas.local  Plan a custom trip`. Sandbox banner present.
- Hero: search combobox "Search for itineraries, destinations, hotels or activities" + blue "Search" button; "ILLUSTRATIVE ROUTES ONLY — NOT LIVE FLIGHT SCHEDULES" caption.
- Feature cards (3): Transparent pricing / Real availability / People, not chatbots — light blue circular icons, consistent card styling.
- Travel inspiration grid (2×2): Coastal escapes, City breaks, Hill and nature, Heritage trails — dark gradient overlays, white text.
- Package categories: Domestic (Bangladesh) / International / Combo (multi-country) pills with arrows.
- FAQ accordion: first item expanded, others collapsed with `+`; "Contact the team" outline button.
- Custom itinerary CTA: blue `#1D4ED8` rounded banner with "Request a quote" / "Browse packages".
- Footer: dark green `#0A261E`, three link columns (Explore/Account/Company), feature bullets, copyright + version.
- **No horizontal overflow observed in the full-page screenshot at the default viewport.**

### 5.2 Destinations listing (`/en/destinations/`) — ACCEPTED (visual)
- Hero "WHERE TO NEXT / Destinations we know by heart" with search filters (SEARCH / SCOPE / CATEGORY) + blue "Search".
- "All destinations" heading with "0 destinations" counter.
- Empty state card with dashed border: "No destinations match those filters yet." + "Request a quote" button. Renders correctly.
- Footer consistent with homepage.

### 5.3 Login (`/en/accounts/login/`) — ACCEPTED WITH MINOR ISSUES
- Card layout: WELCOME BACK / "Sign in to Atlas" / email + password fields / "Keep me signed in" checkbox / "Forgot password?" link / "Sign in" button / divider "or" / "Create an account" / staff note. Consistent Atlas styling.
- **Finding F-01 (LOW):** The "Keep me signed in" checkbox (`uid=18_68`) renders `disabled` while `checked=true`. A disabled, pre-checked checkbox is not user-controllable and may confuse users; either enable it or remove the control. Reproducible: yes (observed in snapshot).
- Mobile drawer opens correctly via "Open menu", shows Explore links (Destinations, Packages, Discover, Hotel stays, Travel guides, About Atlas, Contact), "Create account", "Sign in", support email, and a Language combobox (English/বাংলা). Discover active state present (per Phase 2.2). Closes via "Close menu".

### 5.4 Homepage Bangla (`/bn/`) — ACCEPTED (visual)
- All homepage sections translated to Bangla and render without clipping in the screenshot; feature cards, inspiration grid, FAQ accordion, CTA and footer consistent.
- Footer brand line mixes English "Travel, planned properly." with Bangla remainder — consistent with Phase 2.7 bilingual copy.

## 6. Component-level findings

- **Header/navbar:** Logo, hamburger, announcement bar and sandbox banner consistent across all 3 English pages and the Bangla homepage. Sticky behaviour not verified (no scroll interaction tested beyond full-page screenshot).
- **Cards:** Feature cards and inspiration cards consistent; empty-state card (dashed border) renders correctly on destinations.
- **Buttons:** Primary blue `#1C5CDD`-class and outline variants observed; consistent sizing/padding. No disabled/loading states tested in-browser.
- **Forms:** Login email/password fields render with focus border (blue glow on email). Required markers not visually confirmed (no validation triggered). Date pickers / selects / textareas not tested.
- **Icons:** No missing/broken icons observed in screenshots (magnifying glass, hamburger, feature icons, arrows).
- **Breadcrumbs:** Not observed on visited pages (none of the visited pages include a breadcrumb). Not tested.
- **Pagination:** Not observed (empty data). Not tested.
- **Modals/toasts/accordions:** FAQ accordion interaction not clicked in-browser (only initial expanded state observed). Mobile drawer modal/dialog tested and works.
- **Footer:** Consistent across all visited pages.

## 7. Interaction test results

| Interaction | Result |
|---|---|
| Navigate `/en/` → `/en/destinations/` | OK |
| Navigate `/en/` → `/en/accounts/login/` | OK |
| Open mobile nav drawer ("Open menu") | OK (dialog opens, content correct) |
| Close mobile nav drawer ("Close menu") | OK |
| Language switcher presence in drawer | OK (English / বাংলa options) |
| Form field focus (email) | OK (blue focus border observed) |
| FAQ accordion expand/collapse | NOT TESTED (no click) |
| Search submit | NOT TESTED (would query; not submitted) |
| Login submit | NOT TESTED (no credentials used) |
| Card/CTA link clicks | NOT TESTED individually |

## 8. Screenshots / evidence references

- `docs/phase2_11_home_en.png` — Homepage English (full page)
- `docs/phase2_11_destinations_en.png` — Destinations listing English (full page)
- `docs/phase2_11_login_en.png` — Login English (full page)
- `docs/phase2_11_home_bn.png` — Homepage Bangla (full page)

## 9. Console and network findings

- **Network:** All static assets (CSS, JS, fonts, images) returned 200 on the final `/en/destinations/` load; Bootstrap, atlas-tokens/components/css/ui, htmx, alpine loaded successfully. Cloudflare beacon 200.
- **Console:** Earlier 400 responses were caused by `DisallowedHost` during the initial ALLOWED_HOSTS mismatch (before `DJANGO_ALLOWED_HOSTS="*"` was applied) and are environment artefacts, not product defects. On the final run no persistent console errors were observed beyond a benign `favicon.ico` 400 (the app serves `favicon.svg`, which returned 200).
- **No failed application API/XHR requests observed.**

## 10. Issue summary

| Severity | Count | IDs |
|---|---|---|
| CRITICAL | 0 | — |
| HIGH | 0 | — |
| MEDIUM | 0 | — |
| LOW | 1 | F-01 |

### F-01
- **Page URL:** `/en/accounts/login/`
- **Language:** English
- **Viewport:** default (desktop)
- **Component:** "Keep me signed in" checkbox
- **Exact issue:** Checkbox renders `disabled` and pre-checked (`checked=true`), so the user cannot toggle it.
- **Severity:** LOW
- **Screenshot/evidence:** `docs/phase2_11_login_en.png` and snapshot uid `18_68`
- **Recommended correction:** Either enable the checkbox so users can choose, or remove it and default to the chosen behaviour.
- **Reproducible:** Yes.

## 11. Pages that could not be accessed / not tested

The following were **NOT TESTED** in-browser and are **not** marked as passed:

- Catalogue detail pages (destination/package/hotel/experience/activity/excursion/guide/transfer detail) — no seeded records; URLs not reachable with valid slugs.
- Package listing, Hotel listing, Experience/Activity/Excursion listings, Guide listing/detail, Transfer listing/detail — not visited (time budget).
- Booking & quotation flows (package booking entry, hotel room selection, activity/experience booking entry, booking forms/summary, quotation request, My Enquiries, quotation detail/acceptance/revision, payment entry) — not submitted/visited to avoid creating real data; UI inspected via templates in earlier phases only.
- Customer portal (dashboard, My Trips/Bookings, booking details, notifications inbox/preferences, profile, account settings) — requires an authenticated session; no test credentials used.
- Authentication flows beyond login (registration, forgot/reset password, password change, verification, MFA, WhatsApp auth) — not visited.
- Special states (empty states beyond destinations, validation errors, success/pending messages, 403/404/500) — not triggered.
- Bangla versions of destinations listing and login — not visited.
- Mobile/tablet/laptop/small-mobile viewports — not emulatable in this browser.

## 12. Tests that were not safe or possible

- No real bookings, quotations, payments, emails, SMS or WhatsApp messages were created (by instruction).
- No authenticated customer session was used (no test credentials available/approved).
- Viewport emulation unavailable (see §4).
- 500 page not safely accessible.

## 13. Final recommendation

**ACCEPTED WITH MINOR ISSUES**

The pages actually rendered in-browser (Homepage EN/BN, Destinations EN, Login EN) display the approved Atlas palette, consistent component styling, correct Bangla rendering, working mobile drawer and language switcher, and no blocking layout or console errors. One LOW finding (F-01, disabled "Keep me signed in" checkbox) is recorded. All other required pages/viewports remain unverified in-browser and must not be treated as passed; a follow-up audit with seeded data, an approved test account, and viewport emulation is recommended before release.

No remediation or Phase 2.12 work was started. No source code, templates, CSS, JS, database records, migrations, `.env`, or repository state were modified by this audit.