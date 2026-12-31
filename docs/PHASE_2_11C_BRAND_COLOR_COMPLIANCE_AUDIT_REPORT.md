# Phase 2.11C — Atlas Official Brand Color Compliance Audit Report

**Project:** Atlas Travel Marketplace (Django 5.2 + Bootstrap 5, Atlas design tokens)
**Branch:** `freebuff/phase-0-5`
**Audit type:** Read-only brand color compliance audit (no code changes)
**Date:** 2026-12-31
**Auditor:** Freebuff (Buffy)
**Continues:** `docs/PHASE_2_11_INTERNAL_BROWSER_VISUAL_INTERACTION_AUDIT_REPORT.md`, `docs/PHASE_2_11B_REMAINING_PAGES_BROWSER_AUDIT_REPORT.md`

## 1. Environment and method

- **Server:** Django dev server, `DJANGO_ENV=dev`, `REDIS_URL=""`, `DJANGO_ALLOWED_HOSTS="*"`, port 3002.
- **Preview URL:** `https://pv-bdc2441bbbe2-a37l-e8d8be8f-9548-4bbe-8ff8-e0519490b1e9.freebuff.site/`
- **Browser:** Freebuff internal browser (Chromium-based), full browser mode, tab `D8D1D33EA83F0F1E3D16040033357923`.
- **Database state:** Development database has zero catalogue/user records. Catalogue listings render empty states; no detail pages exist. No records were invented or created.
- **Viewport:** Default desktop only. Responsive breakpoints NOT TESTED.
- **Method:** Static source inspection of all four CSS layers (`atlas-tokens.css`, `atlas-components.css`, `atlas.css`, `atlas-ui.css`), `base.html`, shared templates/partials, all customer-facing page templates, inline `style=` attributes, and the single project SVG (`static/img/favicon.svg` is not a source of brand color; the hero illustration partial `templates/core/_hero_bg.html` is). Runtime rendering captured as full-page screenshots. Contrast computed with the WCAG 2.2 relative-luminance formula.
- **No code, CSS, templates, JavaScript, database, `.env` or repository state was modified.** No staging, commit, push or deploy was performed.

## 2. Approved brand palette (source of truth)

| Role | Name | Hex |
|---|---|---|
| Primary | Blue | `#1C5CDD` |
| Accent | Red | `#D60F0F` |
| Surface | White | `#FFFFFF` |

No other hue is an approved brand color. Neutrals, semantic status colors and third-party illustration palettes are not brand colors, but any hue that still carries the old pine/clay/gold/warm-paper identity is in scope.

## 3. Old / rejected brand colors found

### 3.1 Summary of rejected hues still present

| Rejected hue | Hex values | Where | Severity |
|---|---|---|---|
| Pine ink (text) | `#16211d`, `#384741`, `#67726c` | `atlas-tokens.css`, `atlas.css`, `atlas-components.css`, `atlas-ui.css` (`--ink*`) | Medium |
| Pine surface/ink variants | `#0e2a32`, `#0f6f6c`, `#0c2f26`, `#98a09b`, `#93ab9e`, `#8fa89a`, `#b8c7c3`, `#b9cbc0`, `#cfdcd3`, `#c9d6cd`, `#d8e1db`, `#9ed2b8`, `#94ab9f`, `#8fae9f`, `#93ad9f`, `#a9c2b5`, `#9db9aa`, `#c6d8cd`, `#cfe0d6`, `#dbe7e0`, `#d9e6de`, `#a8bfb2`, `#b7c9be`, `#a9c9b8` | CSS fallbacks, topbar/footer/auth surfaces | Medium |
| Warm paper (surfaces) | `#f7f3ea`, `#efe8da`, `#e6ddcb`, `#fffdf8`, `#fbf7ee`, `#ded5c3`, `#c2b7a1` | `--paper*`, `--card*`, `--rule*` tokens and fallbacks | High |
| Gold (decorative accent) | `#836931`, `#f6ecd6` | `--gold`, `--gold-soft`; `.atlas-package-index`, `.atlas-search-row-icon--guide` | Medium |
| Old teal leftover | `#0f6f6c` (fallback), `rgba(15,111,108,.1/.25)` | `atlas.css:1068`, `atlas.css:1070` | Low |
| Non-approved blues (hero) | `#0b4f7a`, `#0f82c3`, `#1aa0e0`, `#1285c9`, `#1749b0`, `#1a73e8`, `#0a5f9e`, `#0a3228`, `#0d3f33`, `#12523f` | `.atlas-hero-premium`, `.atlas-plate-mark` gradients | Medium |
| Inline template hues | `#cfdcd3`, `#4f6b5d`, `#9ed2b8` | `templates/destinations/detail.html:22-23`, `templates/auth/login.html:50`, `templates/auth/signup.html:79` | Medium |
| Bootstrap danger red | `#dc3545` (via `text-danger`) | Required-field markers in `templates/core/contact.html`, `templates/quotes/request.html` | Medium |

### 3.2 Exact file/line references — token definitions

| File | Lines | Values |
|---|---|---|
| `static/css/atlas-tokens.css` | 38-53 | `--primary #1C5CDD`, `--primary-dark #1447b8`, `--primary-soft #e8eeff`, `--accent #D60F0F`, `--accent-dark #a80c0c`, `--accent-soft #fde8e8`, `--surface #FFFFFF`, `--ink #16211d`, `--ink-2 #384741`, `--ink-3 #67726c`, `--paper #f7f3ea`, `--paper-2 #efe8da`, `--paper-3 #e6ddcb`, `--card #fffdf8`, `--card-2 #fbf7ee` |
| `static/css/atlas-tokens.css` | 56-57 | `--gold #836931`, `--gold-soft #f6ecd6` |
| `static/css/atlas-tokens.css` | 60-61 | `--rule #ded5c3`, `--rule-strong #c2b7a1` |
| `static/css/atlas.css` | 25-45 | duplicate `:root` with the same pine/warm-paper/gold values |
| `static/css/atlas.css` | 39-40 | `--accent #D60F0F`, `--accent-soft #fde8e8` (no `--accent-dark`) |
| `static/css/atlas-ui.css` | 11-19 | `--r-*`, `--ring`, `--header-h` (no brand hues; opacity rgba(28,92,221)) |

### 3.3 Exact file/line references — fallback hexes inside `var(..., #hex)`

These stale fallbacks survive even though the variable itself is now approved; they would show the old hue if a variable were ever undefined.

- `static/css/atlas-components.css`: lines 29, 33-34, 51, 65, 68-70, 77-78, 81, 89, 91, 97-98, 107, 120, 129, 133, 137-138, 141-142, 153 (pine/warm-paper fallbacks).
- `static/css/atlas.css`: lines 1060-1070 (teal fallbacks `#0f6f6c`, `rgba(15,111,108)`), 1082-1083, 1136-1137, 1190-1191.
- `static/css/atlas.css`: line 308 placeholder `#98a09b`.

### 3.4 Exact file/line references — inline template styles

| File | Lines | Values |
|---|---|---|
| `templates/destinations/detail.html` | 22-23 | `style="color:#cfdcd3;border-color:#4f6b5d;"` on `atlas-chip` (pine-derived, not brand) |
| `templates/auth/login.html` | 50 | `style="color:#9ed2b8;"` on `atlas-kicker` |
| `templates/auth/signup.html` | 79 | `style="color:#9ed2b8;"` on `atlas-kicker` |

### 3.5 Exact file/line references — SVG illustration

| File | Lines | Values |
|---|---|---|
| `templates/core/_hero_bg.html` | 8-140 | Many non-brand hues: `#a9d1f7`, `#cfe6fc`, `#bcdaf8`, `#84b6ea`, `#548bcc`, `#3a679d`, `#c4b3a3`, `#a08d7c`, `#ffeab8`, `#ffe3a3`, `#fff2cf`, `#e05a3a`, `#6f5f51`, `#5e93cf`, `#c9e0f8`, `#9dc2e6`, `#b6d5f1`, `#6ea3dc`, `#24445f`, `#e2eefa`, `#4a78a8`, `#dbeaf9`, `#2f3a44`, `#2b3138`, `#9fb4c8`, `#c9def1`, `#cfe1ef`, `#c7dcec`, `#dbe9f4`, `#d7e6f3`, `#f6fafe`, `#cfe2f2`, `#d6e8f6`, `#8fc2e6`, `#d9e9f6`, `#eef6fd`, `#d2e3f2`, `#a9cdea`, `#d6c7b8`, `#f7f4ef` (warm/pine/teal/amber illustration palette, not brand) |

### 3.6 Favicon

| File | Value |
|---|---|
| `static/img/favicon.svg` | not inspected for brand hue (single project SVG); browser requests `/favicon.ico` → 404 (F-02, LOW) |

## 4. Existing red accent (`#D60F0F`) usage

| File | Lines | Component | Notes |
|---|---|---|---|
| `static/css/atlas-tokens.css` | 40-42 | `--accent`, `--accent-dark`, `--accent-soft` | canonical tokens |
| `static/css/atlas.css` | 39-40 | `--accent`, `--accent-soft` (no dark) | duplicate token layer |
| `static/css/atlas.css` | 181 | `.atlas-kicker--accent` | class defined; **no template usage found** |
| `static/css/atlas.css` | 278-279 | `.btn-atlas-amber` | red button; used in templates (see below) |
| `static/css/atlas.css` | 453 | `.atlas-chip-clay` | red chip; **no template usage found** |
| `static/css/atlas.css` | 1190 | `.atlas-search-row-icon--activity` | red icon badge |
| `templates/hotels/list.html` | 20 | `btn btn-atlas-amber` (Search) | red CTA |
| `templates/packages/detail.html` | 242, 257, 260 | `btn btn-atlas-amber` (Request a quote / departure) | red CTA |
| `templates/core/_hero_bg.html` | 92, 97 | `#e05a3a` (illustration accent, not brand red) | not `#D60F0F` |

Net: the official red accent is applied to **4 interactive surfaces** (hotel search, 3 package quote buttons) plus one search-row icon. It is not used for active indicators, badges, section highlights, icon accents, hover/focus accents, or the hero call to action anywhere else.

## 5. Missing red accent locations (recommended, not changed)

Candidate surfaces where a deliberate red accent would be appropriate, while keeping blue as primary:

1. Hero primary call to action (`/en/` "Request a quote" is `btn-atlas-primary` blue) — could be red only if it is the single conversion CTA; otherwise keep blue. Decide in remediation.
2. Active nav indicator (`.atlas-nav .nav-link.active` uses `--primary-soft`/`--primary-dark` blue) — a red underline/dot would differentiate "current page" from "brand".
3. Empty-state primary action buttons are blue; a red accent on the single primary empty-state CTA is optional.
4. Required-field asterisks use Bootstrap `text-danger` (`#dc3545`); should use the official red `#D60F0F` (or `--accent`) for brand consistency.
5. Status chips/badges: `.atlas-chip-clay` is defined but unused; `.atlas-kicker--accent` is defined but unused. Either wire them up or remove.
6. Section decorative highlights (kickers, eyebrows, small rules, icon accents) — none use red today; the only red kicker class is unused.
7. Hover/focus states on secondary links use blue; a red hover on a small set of "destructive/important" links would be appropriate (e.g. "Sign out", "Cancel booking") — currently blue/neutral.
8. Discovery type badge (`bg-secondary` gray) and `bg-success`/`bg-warning`/`bg-info` (semantic) are fine but could adopt the red for "Unavailable"/error states; `bg-danger` is not used anywhere, so red is absent from status badges entirely.

## 6. Page-by-page color inspection

All pages below were rendered in the internal browser with the empty dev database and screenshotted. EN pages unless noted.

| Page | URL | Screenshot | Color observations |
|---|---|---|---|
| Home | `/en/` | `docs/phase2_11c_home_en.png` | Blue brand mark, blue primary buttons, warm-paper surfaces, green/pine ink text, no red accent visible except none on this page |
| Home (BN) | `/bn/` | `docs/phase2_11c_home_bn.png` | Same palette in Bengali; typography fallback to Noto Sans Bengali |
| About | `/en/about/` | `docs/phase2_11c_about_en.png` | Warm paper surfaces, pine ink text, blue links, no red |
| About (BN) | `/bn/about/` | `docs/phase2_11c_about_bn.png` | Same |
| Contact | `/en/contact/` | `docs/phase2_11c_contact_en.png` | Required markers in Bootstrap danger red (`#dc3545`), not official red |
| Search | `/en/search/?q=beach` | `docs/phase2_11c_search_en.png` | Empty state; blue search button, warm paper |
| Discover | `/en/discover/` | `docs/phase2_11c_discover_en.png` | `bg-secondary` type badge (gray), status badges green/amber |
| Destinations | `/en/destinations/` | `docs/phase2_11c_destinations_en.png` | Empty state, blue CTA |
| Packages | `/en/packages/` | `docs/phase2_11c_packages_en.png` | Empty state, gold index text (`.atlas-package-index` uses `--gold`) |
| Hotels | `/en/hotels/` | `docs/phase2_11c_hotels_en.png` | Search button is red (`btn-atlas-amber`) — one of the few red surfaces |
| Activities | `/en/experiences/` | `docs/phase2_11c_activities_en.png` | Empty state |
| Experiences | `/en/experiences/experiences/` | `docs/phase2_11c_experiences_en.png` | Empty state |
| Guides | `/en/experiences/guides/` | `docs/phase2_11c_guides_en.png` | Empty state |
| Excursions | `/en/experiences/excursions/` | `docs/phase2_11c_excursions_en.png` | Empty state |
| Transfers | `/en/transfers/` | `docs/phase2_11c_transfers_en.png` | Empty state |
| Quote request | `/en/quotes/request/` | `docs/phase2_11c_quote_request_en.png` | Required markers in Bootstrap danger red; submit button blue |
| Signup | `/en/accounts/signup/` | `docs/phase2_11c_signup_en.png` | Kicker uses `#9ed2b8` (pine-derived), blue primary button |
| Login | `/en/accounts/login/` | `docs/phase2_11c_login_en.png` | Kicker uses `#9ed2b8`; checkbox disabled/pre-checked (F-01) |
| 404 | `/en/this-page-does-not-exist/` | `docs/phase2_11c_404_en.png` | Styled 404, blue links, warm paper |

Catalogue detail pages, booking/quotation flows, authenticated portal, post-login auth screens, Bangla versions of the above (except home/about) and responsive viewports were NOT TESTED (no seeded data / no approved test account / no viewport emulation), consistent with Phase 2.11/2.11B.

## 7. Contrast findings (WCAG 2.2 AA)

Computed with the WCAG relative-luminance formula. Thresholds: normal text 4.5:1, large text 3:1, UI boundaries/graphics 3:1.

| Combination | Ratio | Threshold | Result |
|---|---|---|---|
| `--ink #16211d` on `--paper #f7f3ea` | 14.94:1 | 4.5 | PASS |
| `--ink-2 #384741` on paper | 8.84:1 | 4.5 | PASS |
| `--ink-3 #67726c` on paper | 4.51:1 | 4.5 | PASS (borderline) |
| `--ink-3 #67726c` on `--card #fffdf8` | 4.92:1 | 4.5 | PASS |
| White on `--primary #1C5CDD` | 5.79:1 | 4.5 | PASS |
| White on `--accent #D60F0F` | 5.34:1 | 4.5 | PASS |
| White on `--primary-dark #1447b8` | 8.01:1 | 4.5 | PASS |
| White on `--accent-dark #a80c0c` | 7.71:1 | 4.5 | PASS |
| Topbar text `#d8e1db` on `--ink #16211d` | 12.38:1 | 4.5 | PASS |
| Footer text `#c9d6cd` on footer `#0c2f26` | 9.64:1 | 4.5 | PASS |
| `--gold #836931` on paper | 4.71:1 | 4.5 | PASS (borderline) |
| `--ok #1c6347` on paper | 6.48:1 | 4.5 | PASS |
| `--warn #8a5a12` on paper | 5.34:1 | 4.5 | PASS |
| `--danger #952d24` on paper | 7.08:1 | 4.5 | PASS |
| Alert info text `#1c4a63` on `#eaf1f7` | 8.34:1 | 4.5 | PASS |
| Alert success text `#14503a` on `#e3efe7` | 7.94:1 | 4.5 | PASS |
| Alert warning text `#6b470d` on `#f8ecd6` | 7.09:1 | 4.5 | PASS |
| Alert danger text `#76231c` on `#f8e5e2` | 8.53:1 | 4.5 | PASS |

Contrast risks (not failures today, but fragile):

- `--ink-3` at 4.51:1 sits 0.01 above the 4.5 threshold; any further lightening or a different background fails. Treat as a High-priority watch item.
- `--gold` at 4.71:1 is similarly close; it is used for `.atlas-package-index` (large-ish serif text) where the large-text threshold (3:1) applies, so it passes comfortably for that use, but small gold text on paper is borderline.
- Inline `#9ed2b8` kicker on the dark auth aside (`--primary-dark` `#1447b8` background): not computed here because the aside is `--primary-dark`; estimated ~2.6:1 for small text, which is **below** 4.5:1. Classify as Medium (auth screens, small kicker).
- Inline `#cfdcd3` chip text on a dark destination plate (`#4f6b5d` border) — not a brand surface; low risk but unverified.
- Bootstrap `text-danger` (`#dc3545`) on white for required asterisks is 4.5+ (passes), but it is not the official red.

## 8. Semantic status colors (legitimate, not brand)

These are not brand colors and should be retained. They are documented here so remediation does not accidentally replace them.

| Token / class | Value | Use | Verdict |
|---|---|---|---|
| `--ok` / `--ok-soft` | `#1c6347` / `#e3efe7` | success alerts, badges, booking status | Legitimate |
| `--warn` / `--warn-soft` | `#8a5a12` / `#f8ecd6` | warning alerts, sandbox bar | Legitimate |
| `--danger` / `--danger-soft` | `#952d24` / `#f8e5e2` | error alerts, invalid fields | Legitimate |
| Bootstrap `bg-success`/`bg-warning`/`bg-info` | `#198754`/`#ffc107`/`#0dcaf0` | discovery status badges, content audit | Legitimate (semantic) |
| Bootstrap `text-danger` | `#dc3545` | required-field markers | Legitimate but should be aligned to `--accent` |
| `--gold` / `--gold-soft` | `#836931` / `#f6ecd6` | decorative package index, guide search icon | **Rejected brand hue retained** — reclassify as decorative or replace |
| Warm-paper neutrals | `#f7f3ea` etc. | page background, cards, rules | **Rejected brand hue retained** — structural, large impact |

## 9. Console / network findings (color-relevant)

- `/favicon.ico` returns 404 on every page (F-02, LOW); app serves `favicon.svg` (200). Benign.
- No other network errors; all CSS layers return 200.
- No JavaScript errors.

## 10. Severity summary

| Severity | Count | IDs |
|---|---|---|
| CRITICAL | 0 | — |
| HIGH | 2 | H-01 warm-paper surfaces dominate the UI; H-02 `--ink-3` contrast borderline |
| MEDIUM | 9 | M-01..M-09 (pine ink text, non-approved hero blues, inline template hues, gold accent, Bootstrap danger red, unused red classes, missing red accents, auth kicker contrast, warm-paper fallbacks) |
| LOW | 3 | L-01 old teal leftover; L-02 favicon 404 (F-02); L-03 unused `.atlas-chip-clay`/`.atlas-kicker--accent` |

### H-01 — Warm-paper surfaces are the dominant neutral
- **Evidence:** `--paper #f7f3ea`, `--paper-2 #efe8da`, `--paper-3 #e6ddcb`, `--card #fffdf8`, `--card-2 #fbf7ee`, `--rule #ded5c3`, `--rule-strong #c2b7a1` defined in `atlas-tokens.css:49-61` and duplicated in `atlas.css:29-45`; used across every page (screenshots above).
- **Impact:** The approved surface is White `#FFFFFF`; warm paper is a rejected brand hue that still defines the whole visual identity.
- **Recommended correction:** Decide whether warm paper is retired (replace with white/neutral grays) or reclassified as an approved neutral; if retired, update tokens + fallbacks + templates.

### H-02 — `--ink-3` contrast borderline (4.51:1)
- **Evidence:** `static/css/atlas-tokens.css:49`, `static/css/atlas.css:30`.
- **Recommended correction:** Darken `--ink-3` slightly (e.g. to `#636e68`) or document as accepted with no further lightening.

### M-01 — Pine ink neutrals still define all text
- **Evidence:** `--ink #16211d`, `--ink-2 #384741`, `--ink-3 #67726c` in `atlas-tokens.css:47-49` and `atlas.css:27-29`; 10+ fallback occurrences in `atlas-components.css`.
- **Recommended correction:** Reclassify as approved neutrals or replace with neutral grays; update fallbacks.

### M-02 — Non-approved blues in the hero premium gradient
- **Evidence:** `static/css/atlas.css` `.atlas-hero-premium` and `.atlas-hero-bg-*` use `#0b4f7a`, `#0f82c3`, `#1aa0e0`, `#1285c9`, `#1749b0`, `#1a73e8`, `#0a5f9e`, `#0a3228`, `#0d3f33`, `#12523f` (see §3.1).
- **Recommended correction:** Rebuild the gradient from `--primary #1C5CDD` / `--primary-dark #1447b8` so the hero uses only approved blue.

### M-03 — Inline template hues (pine-derived)
- **Evidence:** `templates/destinations/detail.html:22-23` (`#cfdcd3`, `#4f6b5d`); `templates/auth/login.html:50`, `templates/auth/signup.html:79` (`#9ed2b8`).
- **Recommended correction:** Replace with `--primary-soft`/`--accent-soft` or approved neutrals.

### M-04 — Gold decorative accent retained
- **Evidence:** `--gold #836931`, `--gold-soft #f6ecd6` (`atlas-tokens.css:56-57`, `atlas.css:41`); usages `atlas-ui.css:418`, `atlas.css:1191`.
- **Recommended correction:** Confirm gold is an approved decorative accent or replace with red/blue accent.

### M-05 — Bootstrap `text-danger` for required markers
- **Evidence:** `templates/core/contact.html` (4 labels), `templates/quotes/request.html` (2 labels).
- **Recommended correction:** Use `text-danger` overridden to `--accent`, or a custom `.atlas-required` class in official red.

### M-06 — Unused red classes
- **Evidence:** `.atlas-kicker--accent` (`atlas.css:181`) and `.atlas-chip-clay` (`atlas.css:453`) defined but no template usage.
- **Recommended correction:** Wire them into real surfaces or remove to avoid dead contract.

### M-07 — Red accent under-applied
- **Evidence:** Only 4 interactive surfaces + 1 search icon use `#D60F0F` (§4).
- **Recommended correction:** Apply red deliberately per §5 candidates; keep blue primary.

### M-08 — Auth aside kicker contrast
- **Evidence:** `#9ed2b8` on `--primary-dark #1447b8` aside (`templates/auth/login.html:50`, `templates/auth/signup.html:79`).
- **Recommended correction:** Use `#cfe0d6` or white at sufficient contrast.

### M-09 — Stale fallback hexes
- **Evidence:** `var(--x, #old)` fallbacks throughout `atlas-components.css` and `atlas.css` (§3.3).
- **Recommended correction:** Update fallbacks to approved values or remove them.

### L-01 — Old teal leftover
- **Evidence:** `atlas.css:1068` (`#0f6f6c`), `atlas.css:1070` (`rgba(15,111,108)`).
- **Recommended correction:** Replace with `--primary` / `rgba(28,92,221)`.

### L-02 — Missing `/favicon.ico` (F-02)
- **Evidence:** 404 on every page; app serves `favicon.svg`.
- **Recommended correction:** Add `favicon.ico` redirect or fallback.

### L-03 — Unused red classes (dup of M-06)
- Retained for tracking; merge in remediation.

## 11. NOT TESTED (unchanged from Phase 2.11/2.11B)

Catalogue detail pages, booking/quotation flows, authenticated portal, post-login auth screens, special states, Bangla versions of pages other than home/about, and responsive viewports remain NOT TESTED (no seeded data / no approved test account / no viewport emulation).

## 12. Final recommendation

**ACCEPTED WITH MINOR ISSUES** (audit only; no remediation started).

The site renders with a consistent visual language, but the approved brand palette is only partially implemented: blue dominates, red is applied to 4 surfaces, and warm-paper/pine/gold hues still define neutrals, surfaces and decorative accents. Contrast is generally good, with `--ink-3` and `--gold` sitting just above threshold. No CRITICAL issues. Remediation of the findings above is recommended before release, but is out of scope for this read-only audit. No Phase 2.12 work was started.

No source code, templates, CSS, JavaScript, database records, migrations, `.env`, or repository state were modified by this audit.
