# UI/UX Specification

**Project:** Atlas — International Travel Package Marketplace
**Document ID:** UX-001
**Phase:** 00 — Planning & Architecture
**Status:** Approved for Phase 01 planning
**Version:** 1.1
**Last updated:** 2026-11-27
**Revision:** 1.1 — adds BD-01 hotel search/booking surfaces and BD-02 pricing workspace
**Related:** `PRD.md` §5–6, `ARCHITECTURE.md` §9, `ROLES_PERMISSIONS.md` §9, `BUSINESS_RULES.md` §13

---

## 1. Design principles

| # | Principle | Consequence |
|---|---|---|
| 1 | **Destination first, price second** | Imagery and place storytelling lead; price is always visible but never the hero |
| 2 | **Total price, no surprises** | The price widget always shows the full breakdown for the selected pax and date |
| 3 | **Mobile is the product** | Every screen is designed at 390 px first, then widened |
| 4 | **Works without JavaScript** | Core browsing, package detail and checkout form submission work with HTML only; HTMX and Alpine enhance |
| 5 | **Bilingual by design** | Bengali strings are never a translation afterthought; layouts tolerate 30% text growth |
| 6 | **Trust is a design element** | Verified reviews, clear inclusions, cancellation terms and support contact on every package page |
| 7 | **Accessible by default** | WCAG 2.1 AA is a release gate, not a polish task |

**Originality.** All visual design is original. No Tripoto assets, photography, copy, layout
files or branding are used. Inspiration is limited to the *pattern* of destination-led
discovery with itinerary-rich package pages.

---

## 2. Design tokens

### 2.1 Colour

| Token | Value | Use | Contrast on white |
|---|---|---|---|
| `--atlas-primary` | `#0F766E` | Primary actions, links, active nav | 4.9:1 ✔ |
| `--atlas-primary-dark` | `#0B5D57` | Hover, pressed | 6.9:1 ✔ |
| `--atlas-primary-soft` | `#E6F4F1` | Selected chips, subtle backgrounds | n/a |
| `--atlas-accent` | `#C2410C` | Price emphasis, limited-time badges | 5.9:1 ✔ |
| `--atlas-ink` | `#0F172A` | Headings, body | 16.9:1 ✔ |
| `--atlas-ink-muted` | `#475569` | Secondary text, metadata | 7.5:1 ✔ |
| `--atlas-border` | `#E2E8F0` | Dividers, card borders | n/a |
| `--atlas-canvas` | `#F8FAFC` | Page background | n/a |
| `--atlas-surface` | `#FFFFFF` | Cards, sheets | n/a |
| `--atlas-success` | `#15803D` | Confirmed, verified | 5.1:1 ✔ |
| `--atlas-warning` | `#B45309` | Pending review, expiring | 5.6:1 ✔ |
| `--atlas-danger` | `#B91C1C` | Errors, sold out, cancellation | 6.4:1 ✔ |
| `--atlas-info` | `#1D4ED8` | Informational banners | 6.3:1 ✔ |

Colour is never the only carrier of meaning: every status also has an icon and a text label.

### 2.2 Typography

| Role | Latin | Bengali | Sizes |
|---|---|---|---|
| Display | Inter 700 | Hind Siliguri 700 | 36 / 30 px |
| Heading | Inter 600 | Hind Siliguri 600 | 24 / 20 px |
| Body | Inter 400 | Hind Siliguri 400 | 16 px, line-height 1.6 |
| Small | Inter 400 | Hind Siliguri 400 | 14 px |
| Caption | Inter 500 | Hind Siliguri 500 | 12 px, letter-spacing 0.02em |

Both fonts are self-hosted (WOFF2, `font-display: swap`) with the Bengali subset loaded only
for `lang="bn"` pages. Line length is capped at 68 characters for body text.

### 2.3 Spacing, radius, elevation

- Spacing scale: 4, 8, 12, 16, 24, 32, 48, 64 px (multiples of 4 only).
- Radius: `sm 6px`, `md 10px`, `lg 16px`, `full 999px` (chips, avatars).
- Elevation: `shadow-sm` for cards, `shadow-md` for sticky panels, `shadow-lg` for modals.
  No more than two elevation levels on one screen.

### 2.4 Breakpoints

| Name | Min width | Layout |
|---|---|---|
| `xs` | 0 | 1 column, stacked, sticky price bar at bottom |
| `sm` | 576 | 1 column, wider cards |
| `md` | 768 | 2-column listings, sidebar filters collapse to a drawer |
| `lg` | 992 | 3-column listings, persistent filter sidebar, 2-column package detail |
| `xl` | 1200 | 4-column listings, max content width 1280 px |
| `2xl` | 1400 | Same as `xl` with more whitespace |

---

## 3. Component library



Built on Bootstrap 5 with a thin custom layer. Components are Django template partials in
`templates/components/`, each documented with its variables.

| Component | Variants | Notes |
|---|---|---|
| `card/package` | grid, list, featured, compact | Price, duration, destination, rating, badges |
| `card/destination` | hero, tile, circle | |
| `card/hotel` | grid, inline-in-itinerary | |
| `card/activity` | grid, chip | |
| `price_widget` | full, sticky-mobile, inline | The most important component; see §6.3 |
| `date_picker` | month calendar, range | Shows availability, sold out, cutoff |
| `pax_selector` | adults/children/infants with age inputs | Enforces min/max from the package |
| `itinerary_accordion` | day-by-day | Accessible disclosure pattern |
| `filter_panel` | sidebar, drawer | Uses HTMX to swap results |
| `search_bar` | hero, inline, mobile | Destination autocomplete |
| `rating` | stars, stars+count, summary bars | |
| `review_card` | full, compact | Verified badge |
| `stepper` | checkout (4 steps) | |
| `status_badge` | booking, payment, quote | Icon + label + colour |
| `alert` | info, success, warning, danger | |
| `modal` | confirm, media lightbox | Focus-trapped |
| `toast` | success, error | `aria-live="polite"` |
| `empty_state` | no results, no bookings, error | Always offers a next action |
| `pagination` | numbered, load-more | |
| `currency_switcher` | dropdown | Persists to session |
| `language_switcher` | EN / বাং | Preserves current path |
| `breadcrumbs` | — | With `BreadcrumbList` structured data |
| `trust_strip` | — | Verified reviews, secure payment, support |

---

### 3.2 Hotel and pricing components (BD-01, BD-02)

| Component | Used on | Contract |
|---|---|---|
| `hotel_card` | Search results, destination page | Image, star rating, facility icons (max 4), "from" nightly price, refundable badge |
| `stay_date_picker` | Hotel search, hotel detail | Two-month range picker; `check_out` defaults to `check_in + 2`; prevents a past date |
| `occupancy_picker` | Hotel search | Adults, children with ages, rooms; validates against room capacity before submit |
| `room_rate_table` | Hotel detail | One row per room type × meal plan; nightly price, occupancy, cancellation summary, "Select" |
| `nightly_breakdown` | Hotel detail, checkout | **One line per night** with date, rate name and amount; never a blended average |
| `meal_plan_selector` | Hotel detail | `RO`/`BB`/`HB`/`FB`/`AI` with what each includes, price delta shown |
| `room_inventory_calendar` | Admin | Month grid per room type: total, blocked, held, sold, stop-sell toggle |
| `cost_breakdown_table` | Admin pricing workspace | Component, basis, quantity, calculated, override, effective — with cost/margin styling |
| `margin_gauge` | Admin pricing workspace | Margin percentage with warning and blocking thresholds; never shown publicly |

---

## 4. Information architecture

```mermaid
graph TD
    HOME[Home] --> COUNTRY[Country]
    HOME --> DEST[Destination]
    HOME --> PKG[Package listing]
    HOME --> BLOG[Travel blog]
    HOME --> SEARCH[Search results]

    COUNTRY --> DEST
    COUNTRY --> PKGL[Packages in country]
    DEST --> ATTR[Attraction]
    DEST --> PKGD[Package detail]
    DEST --> HOTEL[Hotel detail]
    HOME --> HSEARCH[Hotel search]
    HSEARCH --> HOTEL
    HOTEL --> HCHECKOUT[Hotel checkout]
    HCHECKOUT --> HCONFIRM[Hotel confirmation]
    DEST --> ACT[Activity detail]
    PKGL --> PKGD
    SEARCH --> PKGD
    PKGD --> CHECKOUT[Checkout]
    CHECKOUT --> CONFIRM[Confirmation]

    HOME --> QUOTE[Request a quote]
    QUOTE --> QUOTEVIEW[Quote status]

    HOME --> ACCOUNT[Customer dashboard]
    ACCOUNT --> MYBOOK[My bookings]
    ACCOUNT --> MYQUOTE[My quotes]
    ACCOUNT --> MYREV[My reviews]
    ACCOUNT --> PROFILE[Profile]

    HOME --> PARTNER[B2B portal]
    PARTNER --> PBOOK[Partner bookings]
    PARTNER --> PQUOTE[Partner quotes]
    PARTNER --> PLEDGER[Ledger]
    PARTNER --> PREPORT[Reports]

    HOME --> CMS[About / Contact / Legal]
```

### 4.1 URL scheme

| Page | URL |
|---|---|
| Home | `/{lang}/` |
| Country | `/{lang}/countries/{iso2}-{slug}/` |
| Destination | `/{lang}/destinations/{slug}/` |
| Attraction | `/{lang}/attractions/{slug}/` |
| Package listing | `/{lang}/packages/` (+ query filters) |
| Package detail | `/{lang}/packages/{slug}/` |
| Hotel search | `/{lang}/hotels/?destination=&check_in=&check_out=&adults=&rooms=` |
| Hotel | `/{lang}/hotels/{slug}/` |
| Hotel checkout | `/{lang}/hotel-checkout/{booking_public_id}/` |
| Activity | `/{lang}/activities/{slug}/` |
| Search | `/{lang}/search/?q=` |
| Checkout | `/{lang}/checkout/{booking_public_id}/` |
| Booking status | `/{lang}/bookings/{public_id}/` |
| Customer dashboard | `/{lang}/account/` |
| Partner dashboard | `/{lang}/partner/` |
| Blog | `/{lang}/blog/`, `/{lang}/blog/{slug}/` |
| CMS page | `/{lang}/p/{slug}/` |
| Auth | `/{lang}/auth/login/`, `/register/`, `/reset/` |

`{lang}` is `en` or `bn`. Every URL is stable and appears in the localized sitemap.

---

## 5. Page specifications

### 5.1 Home

**Purpose:** communicate what Atlas sells, in which places, and at what kind of price, in one
screen.

| Section | Content | Behaviour |
|---|---|---|
| Hero | Search bar (destination + dates + pax), headline, hero image | Search suggests destinations as you type (HTMX, debounced 250 ms) |
| Trust strip | Verified reviews count, secure payment, 24/7 support | Static |
| Featured destinations | 6–8 tiles, curated | Server-rendered, cached |
| Trending packages | 6 cards, price from, duration | Cached per locale/currency |
| Themes | Honeymoon, family, adventure, pilgrimage, luxury, budget | Link to filtered listing |
| Why Atlas | 3 value props with icons | Static |
| Editorial | Latest 3 blog posts | Cached |
| Newsletter | Email capture | Progressive enhancement |
| Footer | Menus, contact, payment marks, language/currency | Server-rendered |

**Empty/edge:** if fewer than 6 featured packages exist, the section falls back to newest
published packages, then hides entirely rather than showing a gap.

### 5.2 Country page

Hero with country name and short intro → regions/cities chips → featured destinations grid →
packages in this country (paginated, filterable) → travel tips (CMS block) → related blog
posts → FAQ accordion with `FAQPage` structured data.

### 5.3 Destination page

The primary discovery surface.

| Block | Detail |
|---|---|
| Hero | Name, tagline, best season, coordinates map toggle |
| Quick facts | Best time to visit, average duration, currency, language |
| Gallery | 6 images, lightbox, lazy-loaded |
| About | Rich text (localized) |
| Top attractions | Cards with duration and entry fee |
| Packages to this destination | Filterable grid with price from |
| Hotels | Optional section, 4 cards |
| Reviews | Aggregate + latest 3 approved |
| FAQ | Destination-scoped |
| Related destinations | 3 cards |

### 5.4 Package listing

- Left sidebar (desktop) / drawer (mobile): destination, theme, duration, price range, star
  rating, departure month, sort.
- Results header: count, active filter chips with individual clear, sort dropdown.
- Cards show: hero, title, duration, destinations, hotel category, rating, "from" price with
  currency, next departure, badges (Best seller, Limited seats, B2B only hidden).
- Pagination: 12 per page, numbered; "load more" on mobile via HTMX.
- Zero results: suggestions, popular destinations, and a "request this trip" call to action.
- Every filter change updates the URL (shareable, back-button safe).

### 5.5 Package detail

The conversion page. Two-column on desktop, single column with sticky bottom bar on mobile.

| Region | Content |
|---|---|
| Gallery | Hero + 4 thumbnails, lightbox |
| Header | Title, destination breadcrumb, duration, rating, share/save |
| Highlights | 3–5 bullet points |
| Tabs / sections | Overview · Itinerary · Hotels · Inclusions & exclusions · Add-ons · Reviews · FAQ · Policies |
| Itinerary | Day accordion: title, summary, hotel, meals, activities, transport, guide |
| Hotels | Per-stay cards with star rating and room type |
| Inclusions | Two-column included / not included, with icons |
| Add-ons | Selectable with price and quantity, updates the price widget live |
| Reviews | Aggregate, rating distribution, 3 latest, link to all |
| Policies | Cancellation tiers as a table, visa/document notes |
| Sticky price panel | Date, pax, add-ons, live breakdown, "Book now" and "Request a quote" |
| Trust | Verified reviews, secure payment, support number |

**Sticky panel rules:** shows total for the current selection; "from" price when no date is
chosen; a single primary action; a secondary "Request a quote" link for flexible trips.

### 5.5.1 Hotel search results

**Purpose:** answer "can I stay here, on these dates, for this many people, and at what price"
without making the guest open five tabs.

| Element | Content | Behaviour |
|---|---|---|
| Search summary bar | Destination, dates, guests, rooms | Editable in place; changing dates re-queries |
| Filter rail | Star rating, facilities, meal plan, price range, refundable only, property type | URL-synced; HTMX partial swap |
| Result card | Photo, name, stars, area, top facilities, review score, **nightly from price**, total for stay | Total is shown alongside the nightly price — the total is what the guest actually pays |
| Sold-out state | Greyed card with "Not available for these dates" and nearest available dates | Never hides the property entirely |
| Sort | Recommended, price ascending, star rating, review score | Server-side |
| Empty state | "No stays match" + remove-filters suggestions + 3 nearby alternatives | Never a blank page |

**Price display rule.** Hotel prices are per night **and** per stay. Showing only a nightly
price is a dark pattern when taxes and fees make the total materially higher; the card shows
both, and the detail page shows the full nightly breakdown.

### 5.5.2 Hotel detail and room selection

| Section | Content | Behaviour |
|---|---|---|
| Gallery | 5–8 images, hero + thumbnails | Lightbox; lazy-loaded |
| Header | Name, stars, address, check-in/out times, facilities | Map link |
| Overview | Description, house rules, child policy, accessibility | Localized |
| Room table | Room type, occupancy, bed, size, amenities, meal plan, nightly price, cancellation | One row per rate plan; "Select" opens the booking panel |
| Stay summary | Dates, nights, guests, rooms | Sticky on desktop |
| Nightly breakdown | Every night with its rate and season label | **Mandatory**; expands when the stay spans seasons |
| Policy block | Free-cancellation deadline, penalty tiers, no-show rule | Plain language, not legal text only |
| Reviews | Approved reviews for the hotel | Paginated |
| Similar stays | 3 alternatives in the same destination | Cached |

**Occupancy feedback.** If the guest's party exceeds a room type's `max_occupancy`, the room
row explains why it is unavailable and suggests the room count or room type that would work.
Silently hiding the room is the most common hotel-booking usability failure.

### 5.6 Checkout

Four steps, one page each, with a stepper and a persistent order summary.

| Step | Fields | Validation |
|---|---|---|
| 1. Review | Date, pax, add-ons, coupon | Revalidates price on load; shows `PRICE_CHANGED` banner if needed |
| 2. Travellers | Per-traveller name, DOB, passport, dietary, emergency contact | Age bands validated against pax types; passport expiry must exceed return date |
| 3. Payment | Method selection, terms acceptance | Amount is read-only; shows countdown of hold expiry |
| 4. Confirmation | Booking number, documents, next steps | Also reachable later by booking link |

Rules: account required (guest checkout disabled); sign-in/sign-up precedes checkout; the hold countdown is
visible but the server is authoritative; abandoning checkout returns to the package page with
the selection preserved.

### 5.6.1 Hotel checkout

The hotel checkout is shorter than the package checkout: no traveller passport collection for
domestic stays, no add-on catalogue, and a hard 20-minute room hold.

| Step | Fields | Notes |
|---|---|---|
| 1. Review stay | Hotel, room type, meal plan, dates, nightly breakdown, cancellation policy | Read-only; "change dates" returns to the hotel page |
| 2. Guest details | Lead guest name, email, phone, country; per-room guest names; special requests | Guest checkout allowed; account optional |
| 3. Confirm and pay | Total, currency, FX disclosure, payment method | Hold countdown visible and server-authoritative |

**Rules:** the nightly breakdown stays visible through every step; changing dates after step 2
re-prices and may release the hold; the price-change guard (`PRICE_CHANGED`) is shown as a
diff, not a generic error.

### 5.7 Customer dashboard

Sidebar: Overview · My bookings · My quotes · Travellers · Reviews · Profile · Sign out.

- **Overview:** next trip card, pending actions (complete payment, upload document), recent
  activity.
- **My bookings:** list with status badges, filters (upcoming, past, cancelled), each row
  linking to detail, documents and cancellation.
- **Booking detail:** status timeline, itinerary, travellers, price breakdown, documents,
  support contact, cancellation action (with policy preview before confirming).
- **My quotes:** request status, offers with validity countdown, accept/decline.
- **Profile:** language, currency, timezone, password, notification preferences, delete
  account.

### 5.8 B2B partner dashboard

Visually distinct (compact, data-dense) but the same design system.

| Page | Content |
|---|---|
| Overview | Bookings this month, revenue, outstanding balance, credit available, top packages |
| Price list | Net rates with search, package, currency, valid dates, export |
| Bookings | Table with filters, status, customer, amount, actions |
| Create booking | Same flow as B2C, with agency customer selection and net pricing |
| Quotes | Requests and offers, accept/decline |
| Customers | Agency CRM list |
| Ledger | Entries with running balance, filters, statement download |
| Members | Invite, role, deactivate (OWNER only) |
| Agency profile | Details, KYC documents, bank details (OWNER only) |

Agencies never see Atlas cost, margin or internal notes; those fields are absent from the
template, not merely hidden with CSS.

### 5.9 Blog and CMS pages

Blog index with categories, featured post, grid, pagination. Post page with hero, author,
reading time, rich body, inline package cards, related posts, share links, and
`Article` structured data. CMS pages use a constrained rich-text renderer with a fixed set of
allowed tags.

### 5.10 Auth pages

Login, register, password reset, email verification. Single-column, minimal, with social-proof
copy. Errors are inline and announced to screen readers. Staff and agency logins use the same
page but redirect by role.

---

## 6. Key interaction specifications

### 6.1 Search

- Autocomplete on destinations, countries, packages (debounced 250 ms, max 8 results).
- Submitting goes to the listing page with query parameters.
- Zero results logs a `SearchQueryLog` row and shows popular alternatives.
- Search never blocks on an external service.

### 6.2 Filtering

HTMX swaps only the results region (`#results`) and the active-filter chips. The URL is
updated with `history.replaceState`. Back/forward restores state from the URL.

### 6.3 Price widget

States:

| State | Display |
|---|---|
| No date selected | "From {price} per person" + "Select a date" |
| Date selected, available | Full breakdown, total, per-person equivalent |
| Date sold out | "Sold out" + next 3 available dates |
| Cutoff passed | "Booking closed for this date" |
| Price unavailable | "Contact us for pricing" + quote link |
| Loading | Skeleton with fixed height (no layout shift) |

The widget calls `POST /packages/{slug}/price` and renders an HTML fragment. It never
computes money in JavaScript.

### 6.4 Booking hold countdown

A visible countdown derived from the server-provided `expires_at`. At zero, the page reloads
and shows the expired state. The client never releases a hold.

### 6.5 Status communication

Every booking, payment and quote status maps to one badge component with icon, colour and
plain-language label in both languages. Plain language is mandatory: "Waiting for payment
verification" not "PAYMENT_UNDER_REVIEW".

---

## 7. Accessibility (WCAG 2.1 AA)

| Requirement | Implementation |
|---|---|
| Keyboard | All interactive elements reachable and operable; visible focus ring (2 px, 3:1 contrast) |
| Skip link | First focusable element on every page |
| Landmarks | `header`, `nav`, `main`, `footer`, correct heading order (one `h1`) |
| Forms | Every input has a visible `<label>`; errors linked with `aria-describedby`; `aria-invalid` on failure |
| Images | Meaningful `alt` required at upload; decorative images use `alt=""` |
| Colour | Text contrast ≥ 4.5:1, large text ≥ 3:1, UI components ≥ 3:1 |
| Motion | `prefers-reduced-motion` disables transitions and parallax |
| Zoom | Usable at 200% zoom and 320 px width without horizontal scroll |
| Screen readers | Live regions for async updates (`aria-live="polite"`), `aria-busy` during HTMX swaps |
| Modals | Focus trap, `Esc` closes, focus returns to trigger |
| Tables | Captions and `scope` attributes on data tables |
| Language | `lang` attribute set per page; Bengali content marked `lang="bn"` |
| Time limits | Hold countdown has an extension option via support; no other timed content |

Automated checks (axe, Lighthouse accessibility) run in CI on key templates; manual keyboard
and screen-reader passes are required before each phase release.

---

## 8. Performance budget

| Metric | Budget | Enforcement |
|---|---|---|
| LCP (mobile, 4G) | ≤ 2.5 s | Lighthouse CI on home, destination, package detail |
| CLS | ≤ 0.1 | Reserved media dimensions |
| INP | ≤ 200 ms | No long tasks from Alpine components |
| Initial JS | ≤ 180 KB gzip | Bundle budget in CI |
| CSS | ≤ 60 KB gzip | Purged Bootstrap + custom layer |
| Images | AVIF/WebP, responsive `srcset`, lazy below the fold | Media pipeline |
| Fonts | 2 families, 2 weights each, subset, `swap` | Self-hosted |
| Requests | ≤ 40 on first load | Audit per template |

Techniques: server-rendered HTML, fragment caching, `preload` for hero image and fonts,
`loading="lazy"` + `decoding="async"`, no icon font (inline SVG sprites), HTMX instead of a
SPA, and no third-party scripts except an optional analytics tag behind consent.

---

## 9. Admin UX (Django admin + Jazzmin)

### 9.1 Theming

Jazzmin configuration: Atlas primary colour, logo, favicon, custom CSS limited to spacing and
badge styling. No custom JavaScript beyond what Jazzmin provides. The admin is a tool, not a
showcase; consistency with Django conventions beats novelty.

### 9.2 Dashboards

Each staff role lands on a dashboard built from read-only widgets backed by selectors:

| Widget | Data | Roles |
|---|---|---|
| Bookings today / this month | Count + value, vs previous period | ADMIN, BOOKING, FINANCE |
| Revenue this month | Confirmed bookings, base currency | ADMIN, FINANCE |
| Payments awaiting verification | Count + oldest age | FINANCE, ADMIN |
| Refunds pending | Count + total | FINANCE, ADMIN |
| Quotes needing a response | Count + SLA breaches | BOOKING, ADMIN |
| Bookings expiring in 24 h | Count | BOOKING, ADMIN |
| Departures below min-pax (T-14) | List | PACKAGE, ADMIN |
| Packages in draft / in review | Count | PACKAGE, ADMIN |
| Inventory gaps (hotel without rates) | Count | INVENTORY, ADMIN |
| Agency applications pending | Count | ADMIN, FINANCE |
| Zero-result searches (7 days) | Top 10 terms | CONTENT, ADMIN |
| Translation coverage | % published entities missing Bengali | CONTENT, ADMIN |

Widgets are cached for 5 minutes and never run an unbounded query.

### 9.3 List and form conventions

- Every list: search fields, `list_filter` on status/date/owner, `date_hierarchy` on created,
  sensible `list_per_page` (50), and export action where permitted.
- Every form: grouped fieldsets, help text on money and date fields, read-only computed
  totals, and inline validation errors that never produce a 500.
- Bulk actions: publish, archive, change status, adjust price (with preview), export selected.
- Dangerous actions require a confirmation page stating exactly what will change.
- Audit trail shown as a read-only inline on detail pages.

### 9.4 Queue pages

The five operational queues in `BOOKING_WORKFLOW.md` §14 are saved admin filters with a
counter badge in the Jazzmin menu, so staff never hunt for work.

---

### 9.5 Pricing workspace (BD-02)

A single page per `PackageVersion`, reachable from the version change form. It is the only
place where cost, markup and margin are edited.

```
┌ Pricing — Bali 7D/6N · v3 (DRAFT) ──────────────────────────────┐
│ Cost sheet   revision 3   calculated 119,200.00  fx 1.0000     │
│ ┌────────────────────────────────────────────────────────────┐ │
│ │ Component        Basis            Qty  Calculated  Override │ │
│ │ Deluxe 6n BB     PER_ROOM_NIGHT     6   51,000.00      —    │ │
│ │ 4 dinners        PER_PERSON         2    8,000.00      —    │ │
│ │ Transfers+2 days PER_GROUP          1   24,000.00  25,500.00│ │
│ │ …                                                          │ │
│ └────────────────────────────────────────────────────────────┘ │
│ Component override delta        +1,500.00                      │
│ Manual total override           [        ]  (permission-gated) │
│ FINAL COST                      120,700.00                     │
│ Markup  [PERCENT v] [24.00]  →  computed selling 149,668.00    │
│ B2C selling price               [149,000.00]  (override)       │
│ Discount                        [0.00]                         │
│ Tax (5% exclusive)              +7,450.00                      │
│ Service fee                     500.00                         │
│ FINAL CUSTOMER PRICE            156,950.00                     │
│ Expected gross profit           28,300.00   margin 18.99%      │
│ [Recalculate]  [Approve pricing]  [Publish]                    │
└────────────────────────────────────────────────────────────────┘
```

| Rule | Detail |
|---|---|
| Visual separation | Cost column, selling column and margin block are visually distinct; a single blended number is forbidden |
| Override affordance | Overriding requires opening a reason field; the save button stays disabled until the reason is ≥ 10 characters |
| Recalculate | Explicit action with a confirmation that lists which overrides will be preserved and which will be recomputed |
| Negative margin | Red blocking banner naming the shortfall; the Publish button is disabled, not merely discouraged |
| Approve | Requires `pricing.approve_pricing`; shows approver name and timestamp afterwards |
| Published version | Entire workspace read-only with a "clone to edit" action |
| Cost visibility | The page is inaccessible without `pricing.view_cost_breakdown`; the URL returns 403, not a hidden menu item |

### 9.6 Room inventory calendar (BD-01)

| Element | Detail |
|---|---|
| Grid | Room type × date for a month; each cell shows `available / total` and a colour state (open, low, sold out, stopped) |
| Bulk actions | Select a date range → block rooms, stop sell, set allotment, adjust total |
| Allotments | Overlay per departure showing held vs consumed rooms |
| Drill-down | Click a cell → the reservations consuming that night, with source (package, standalone, allotment) |
| Warnings | Blocking more rooms than are free is refused with the exact number that is free |
| Audit | Every change shows actor and reason in the cell's history drawer |

Cell colour is never the only signal: each state carries a text label for accessibility and for
colour-blind operators.

## 10. HTMX and Alpine usage rules

| Rule | Rationale |
|---|---|
| HTMX endpoints return HTML fragments, never JSON | Keeps one rendering path |
| Every HTMX mutation includes the CSRF token | Security |
| Fragments are server-cached only when user-independent | Correctness |
| `hx-indicator` on every request | Perceived performance |
| Alpine is for local UI state only (toggles, tabs, drawers) | No business state in the client |
| No Alpine store holding money | Server is authoritative |
| Progressive enhancement: forms work without JS | Resilience |
| Maximum one HTMX request per user action | Avoid request storms |

---

## 11. SEO requirements

| Requirement | Detail |
|---|---|
| Titles and meta descriptions | Per entity, per language, editable in admin, with fallbacks |
| Canonical | Self-referencing canonical on every page |
| hreflang | `en`, `bn`, `x-default` on every public page |
| Sitemaps | Segmented: pages, destinations, packages, blog; per language; `lastmod` accurate |
| Robots | `noindex` on search results, checkout, account and partner areas |
| Structured data | `Organization`, `BreadcrumbList`, `TouristTrip`/`Product` with `Offer`, `AggregateRating`, `FAQPage`, `Article` |
| Slugs | Localized, stable, with redirects on change |
| Pagination | `rel=next/prev` plus self-canonical |
| Images | Descriptive filenames, alt text, `og:image` per page |
| 404/500 | Helpful pages with navigation and search, correct status codes |

Structured data must reflect only what is on the page (no invented ratings or prices).

---

## 12. Bilingual UX

| Concern | Rule |
|---|---|
| Switch | Header control, preserves the current path and query |
| Fallback | Missing Bengali content renders English with a small notice |
| Numbers | Bengali numerals optional per setting; prices default to Latin digits for clarity |
| Dates | Localized month names; unambiguous format (`14 মার্চ 2026`) |
| Text growth | Layouts tested with 30% longer strings |
| Forms | Labels and validation messages fully translated |
| Email | Sent in the customer's language at the time of the event |
| Fonts | Bengali font loaded only for Bengali pages |

---

## 13. States and feedback

Every list and detail view must define four states: **loading** (skeleton), **empty** (with a
next action), **error** (retry + support), **success**. Empty states are written as guidance,
not as apologies ("No packages match these filters — try removing the date range").

---

## 14. Content and tone

- Plain, specific, confident. No hype adjectives without evidence.
- Prices, durations and inclusions always stated numerically.
- Bengali copy written natively, not machine-translated at render time.
- Photography guidelines: real destination imagery, no misleading composites, no stock photos
  presented as Atlas's own trips.

---

## 15. Out of scope for this specification

- Final visual mockups and brand identity (separate design deliverable).
- Native mobile applications.
- Dark mode (not planned for GA).
- Right-to-left layouts.
- Marketing landing-page builder beyond the CMS `LANDING` template.
