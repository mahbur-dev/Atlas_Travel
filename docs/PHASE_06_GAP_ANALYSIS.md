# Phase 06 — Competitor Benchmark and Marketplace Growth & UX Enhancement

## 0. Status and scope

- **Document:** `docs/PHASE_06_GAP_ANALYSIS.md`
- **Date:** 2026-12-05
- **Phase gate:** Phase 05 is **COMPLETED** — WP-05.1 to WP-05.8 verified at
  commit `4cb8c5f`. WP06.1 is **ACCEPTED** at `03dc264`. A-06-8..A-06-15 are
  **APPROVED for future planning**; no Phase 06 implementation is authorized.
  This document records the competitor benchmark, repository gap audit, WP05.7
  cache audit and package-led dependency notes only.
- **Companion:** `docs/PHASE_06_PLAN.md`, `docs/PHASE_06_ACCEPTANCE_MATRIX.md`,
  `docs/PHASE_06_DEPENDENCY_MATRIX.md`, `docs/PHASE_06_OWNER_DECISIONS.md`,
  `docs/PHASE_06_BUSINESS_MODEL_RECONCILIATION.md`
- **Baseline:** branch `freebuff/896e1c0ba7768433881cbbf3`; accepted WP06.1
  `03dc264`; approval baseline `2f86c5c`.

## 0.1 Approved package-led overlay (2026-12-05)

A-06-8..A-06-15 are approved:

- complete travel packages are the primary product;
- destination + date + adults/children/rooms are the package discovery inputs;
- hotels are package accommodation components; standalone hotel pages and
  booking workflows are preserved but are not the primary discovery product;
- Admin-published availability is authoritative; supplier confirmation is
  internal only;
- `ON_REQUEST` requires enquiry/Admin confirmation, not instant confirmation;
- WP06.2a/2b are re-scoped to package accommodation and component reviews;
- WP06.4 keeps suppliers as internal vendor/cost records with read-only partner
  views and no supplier inventory authority;
- WP06.5 is package-first My Trips; WP06.6 activities are package inclusions or
  add-ons.

**Historical evidence note:** sections 3.2–3.6 retain the pre-approval hotel/
activity-first gap tables for competitor evidence only. Their “Proposed
implementation” columns are **superseded** by the approved package-led target
and must not be implemented. The authoritative future scope is in
`docs/PHASE_06_PLAN.md` and the re-baselined criteria are in
`docs/PHASE_06_ACCEPTANCE_MATRIX.md`. WP06.1 is accepted as delivered and is not
reopened by this analysis.

## 1. Competitor benchmark references

Publicly visible customer and partner experiences studied (product capabilities
only; no branding, copy, images, source code or exact layouts were copied):

| # | Platform | URL | Relevance to Atlas |
|---|---|---|---|
| 1 | Tripoto | https://www.tripoto.com/ | Destination-led discovery, community travel stories, package filters, partner program |
| 2 | MakeMyTrip | https://www.makemytrip.com/ | Hotel search with map, filters, My Trips, wishlist, activities |
| 3 | Agoda | https://www.agoda.com/ | Hotel discovery filters, map view, rating breakdown, cancellation visibility |
| 4 | ShareTrip Bangladesh | https://sharetrip.net/ | Bangladesh OTA: flights, hotels, packages, TripCoins, wishlist |
| 5 | GoZayaan Bangladesh | https://gozayaan.com/ | Bangladesh OTA: tours, hotels, activities, reviews, rewards |
| 6 | Viator | https://www.viator.com/ | Activities/experiences marketplace, reviews, free cancellation, voucher |
| 7 | Trip.com | https://www.trip.com/ | Unified discovery, destination guides, reviews, My Trips |

## 2. Classification key

For every proposed feature:

- **A** Already implemented and verified
- **B** Implemented but incomplete
- **C** Exists only in frontend
- **D** Exists only in backend
- **E** Not implemented
- **F** Requires an external supplier/API integration
- **G** Not appropriate for the current business model

## 3. Feature comparison matrix

### 3.1 Unified discovery and search (WP06.1 — accepted)

> WP06.1 is accepted as delivered. This table records its pre-implementation
> audit; the standalone hotel row below is not the approved future target. Under
> A-06-8, hotels are discovered as package accommodation. Existing hotel pages
> and booking workflows remain preserved.

| Feature | Competitor reference | Current Atlas implementation | Evidence | Gap | Value | Priority | Dependencies | Complexity | Proposed implementation |
|---|---|---|---|---|---|---|---|---|---|
| Destination search | Tripoto, Trip.com | Implemented (text query + domestic/category filters) | `apps/destinations/views.py::destination_list`, `services.search_destinations` | B — no autocomplete/suggestions | High | P1 | none | Medium | Add autocomplete endpoint + suggestions |
| Package search | Tripoto | Implemented (query, destination, type, duration, max price, sort) | `apps/packages/views.py::package_list` | B — no price-range slider, no combined multi-entity search | High | P1 | none | Medium | Extend filters; unified search view |
| Hotel search | MakeMyTrip, Agoda | Implemented (query, destination, star, property type, facilities, sort, availability) | `apps/hotels/views.py::hotel_list`, `services.search_hotels` | B — no price-range, guest rating, amenities grouping, distance | High | P1 | coordinates | Medium | Add price range, rating, distance filters |
| Unified search across entities | Tripoto, Trip.com | E — separate list pages only | templates `core/home.html` | E | Medium | P2 | none | Medium | Single search box routing to grouped results |
| Search autocomplete | All | E | none | E | High | P1 | none | Medium | DRF endpoint + HTMX typeahead |
| Empty-state recommendations | MakeMyTrip, Agoda | E | none | E | Medium | P2 | none | Low | Show featured items when no results |
| Filter drawer (mobile) | All | Partial — filters inline | templates `hotels/list.html`, `packages/list.html` | B | Medium | P2 | none | Low | Bootstrap offcanvas filter drawer |
| Query-state in URL | All | A — filters are query params | views read `request.GET` | A | High | — | none | — | Preserve; document |
| Pagination | All | A | `Paginator` in all list views | A | High | — | none | — | Keep |

### 3.2 Hotel discovery — historical pre-approval gap (superseded target)

> The proposed hotel-first features below are retained as competitor/current-state
> evidence only. They are **not** the approved target. WP06.2a is package
> accommodation discovery; standalone hotel pages/bookings are preserved but are
> not the primary discovery product.

| Feature | Competitor reference | Current Atlas implementation | Evidence | Gap | Value | Priority | Dependencies | Complexity | Proposed implementation |
|---|---|---|---|---|---|---|---|---|---|
| Hotel list + map view | MakeMyTrip, Agoda | D — coordinates exist on Hotel/City; no map UI | `hotels/models.py` latitude/longitude | D/E | Medium | P2 | map provider | Medium | Provider abstraction; list-only until provider configured |
| Price range filter | Agoda | E — only min_star, property type, facilities | `hotels/services.py::search_hotels` | E | High | P1 | none | Low | Add min/max price params |
| Guest rating filter | Agoda, MakeMyTrip | E — star_rating only | `hotels/models.py` | E | High | P1 | review system | Medium | Depends on WP06.3 (WP06.2b) |
| Star category | All | A | `min_star` filter | A | High | — | none | — | Keep |
| Amenities | All | A — facilities filterable | `HotelFacility.is_filterable` | A | High | — | none | — | Keep |
| Property type | All | A | `property_type` filter | A | High | — | none | — | Keep |
| Location/distance | Agoda | E — coordinates exist, no distance filter | models lat/long | E | Medium | P2 | none | Medium | Haversine filter when coords present |
| Sort by recommended/price/rating/distance | All | A (recommended, price asc/desc, rating, name) | `search_hotels` orderings | B — no distance sort | Medium | P2 | coords | Low | Add distance sort |
| Room options comparison | MakeMyTrip | A — `rooms_offers` per room type | `hotels/views.py::hotel_detail` | B — no side-by-side comparison table | Medium | P2 | none | Low | Template enhancement |
| Cancellation policy visibility | Agoda | A — `effective_cancellation_policy` shown | hotel detail context | A | High | — | none | — | Keep |
| Breakfast/included benefits | Agoda | A — meal plans | `RoomType.meal_plans` | A | High | — | none | — | Keep |
| Property image gallery | All | A | `hotel.images` | A | High | — | none | — | Keep |
| Review score breakdown | Agoda | E — no review system | `apps/reviews` empty | E | High | P1 | WP06.3 | High | Implement after reviews (WP06.2b) |
| Mobile-responsive results | All | A — responsive templates | existing | A | High | — | none | — | Keep |

### 3.3 Reviews, ratings and trust (WP06.3 — package-led, A-06-3 pending)

> A-06-13 approved the re-scope, but A-06-3 remains **PENDING OWNER DECISION**.
> Package reviews are the primary target; hotel reviews, if any, are displayed
> only in package accommodation context. No standalone hotel review marketplace
> is approved.

| Feature | Competitor reference | Current Atlas implementation | Evidence | Gap | Value | Priority | Dependencies | Complexity | Proposed implementation |
|---|---|---|---|---|---|---|---|---|---|
| Review model | All | E — `apps/reviews` app scaffolded but empty | `apps/reviews/models.py` empty | E | High | P1 | bookings | High | Create Review model tied to completed bookings |
| Package reviews | Tripoto, Trip.com | E | `packages/api_views.py::PackageReviewsAPIView` exists (stub?) | B/D — API view present but no model | High | P1 | review model | Medium | Implement backend + UI |
| Hotel reviews | Agoda, MakeMyTrip | E | none | E | High | P1 | review model | Medium | Implement |
| Overall rating | All | E | none | E | High | P1 | review model | Medium | Aggregate on destination/hotel/package |
| Category-specific rating | Trip.com | E | none | E | Medium | P2 | review model | Medium | Optional sub-ratings |
| Review title/description | All | E | none | E | High | P1 | review model | Low | Fields on Review |
| Photo uploads | Tripoto | E | `apps/core/files.py` validation exists | E | Medium | P2 | file validation | Medium | Reuse secure upload validation |
| Eligibility (completed booking) | All | E | booking statuses exist | E | High | P1 | WP05.2 | Medium | Eligibility service |
| Duplicate protection | All | E | none | E | High | P1 | review model | Low | Unique constraint booking+user |
| Moderation (approve/reject) | All | E | admin pattern exists | E | High | P1 | admin | Medium | Admin actions + audit |
| Review reporting | Tripadvisor | E | none | E | Medium | P2 | review model | Low | Report model/action |
| Partner response | Tripadvisor | E | agency roles exist | E | Medium | P3 | authorization | Medium | Authorized partner reply |
| Verified booking indicator | All | E | booking ref exists | E | High | P1 | review model | Low | Flag on review |
| Rating aggregation | All | E | none | E | High | P1 | review model | Medium | Cached aggregates |
| Sorting/pagination | All | E | none | E | Medium | P2 | none | Low | List view params |

### 3.4 Partner and supplier experience — historical pre-approval gap (superseded target)

> A-06-12/A-06-14 are approved. Suppliers are internal vendor/cost records;
> partner views are read-only; no supplier inventory or confirmation authority
> is approved.

| Feature | Competitor reference | Current Atlas implementation | Evidence | Gap | Value | Priority | Dependencies | Complexity | Proposed implementation |
|---|---|---|---|---|---|---|---|---|---|
| Partner profile | Tripoto partner, Viator supplier | B — Agency model + KYC exists | `agencies/models.py`, `kyc.py` | B — no public profile page | Medium | P2 | none | Medium | Public agency profile (opt-in) |
| Business verification status | All | A — KYC submission/review | `KycSubmission`, admin review | A | High | — | none | — | Keep |
| Public partner info | Tripoto | E | none | E | Low | P3 | privacy review | Medium | Optional public page |
| Partner catalogue | Tripoto | B — agency sees bookings only | `agencies/views.py` | B — no catalogue management by partner | Medium | P2 | package ownership | High | Partner-scoped package views (read-first) |
| Package ownership/permissions | Viator supplier | B — admin owns packages | `packages/models.py` | E/B | Medium | P2 | roles | High | Ownership model only if needed |
| Enquiry/lead management | Tripoto | B — QuoteRequest exists | `quotes/models.py` | B — not partner-scoped leads | Medium | P2 | quotes | Medium | Partner lead inbox |
| Lead assignment | Tripoto | E | none | E | Low | P3 | leads | Medium | Staff assignment |
| Enquiry status tracking | Tripoto | A — QuoteStatus | `quotes/models.py` | A | High | — | none | — | Keep |
| Quote submission/revision history | All | A — Quote messages + snapshots | `quotes/models.py::QuoteMessage`, itinerary_snapshot | A | High | — | none | — | Keep |
| Response-time metrics | Tripoto | E | none | E | Medium | P3 | audit | Medium | Compute from quote timestamps |
| Booking conversion metrics | All | E | none | E | Medium | P3 | analytics | Medium | WP06.9 |
| Partner activity logs | All | A — AuditEvent | `core/models.py::AuditEvent` | A | High | — | none | — | Keep |
| Role separation (agency/supplier/staff) | All | A — roles + membership | `core/roles.py`, `agencies/models.py` | B — no supplier portal distinct from agency | Medium | P3 | none | Medium | Keep agency; add supplier later if approved |

### 3.5 Customer My Trips and trip planner — package-first target approved

> A-06-15 is approved. My Trips is package-first; standalone hotel booking
> records/workflows are preserved separately. No implementation is authorized.

| Feature | Competitor reference | Current Atlas implementation | Evidence | Gap | Value | Priority | Dependencies | Complexity | Proposed implementation |
|---|---|---|---|---|---|---|---|---|---|
| Unified My Trips dashboard | MakeMyTrip, ShareTrip | B — my_bookings list only | `bookings/views.py::my_bookings` | B — no upcoming/completed/cancelled grouping | High | P1 | none | Medium | Tabbed dashboard |
| Upcoming/completed/cancelled trips | All | B — status filter exists | `my_bookings` status param | B — no date-based grouping | Medium | P2 | none | Low | Group by status/date |
| Booking status timeline | All | B — BookingStatusHistory exists | `bookings/models.py::BookingStatusHistory` | B — not rendered as timeline | Medium | P2 | none | Low | Template timeline |
| Package itinerary timeline | All | B — itinerary_snapshot stored | `Booking.itinerary_snapshot` | B — not rendered | Medium | P2 | none | Medium | Render snapshot |
| Hotel stay info | All | A — booking room details | `BookingRoom` | A | High | — | none | — | Keep |
| Traveller info masking | All | A — PII encryption/masking | WP-05.1 | A | High | — | none | — | Keep |
| Voucher/document centre | All | A — download_document | `bookings/views.py::download_document` | A | High | — | none | — | Keep |
| Payment/refund status | All | A — payments/refunds | `payments/models.py` | A | High | — | none | — | Keep |
| Cancellation request workflow | All | A | `bookings/views.py::cancel`, `CancellationRequest` | A | High | — | none | — | Keep |
| Booking support request | All | E | none | E | Medium | P2 | notifications | Medium | Link to support/quote message |
| Wishlist | MakeMyTrip, Viator | E | none | E | Medium | P2 | auth | Medium | SavedPackage/SavedHotel models |
| Saved destinations | Tripoto | E | none | E | Medium | P3 | auth | Low | SavedDestination model |
| Saved packages | Tripoto | E | none | E | Medium | P2 | auth | Low | SavedPackage model |
| Saved hotels | MakeMyTrip | E | none | E | Medium | P2 | auth | Low | SavedHotel model |
| Trip planner (day-wise) | Tripoto | B — itinerary_snapshot | booking snapshot | B — no personal planner | Medium | P3 | none | Medium | Personal notes layer, not booking mutation |
| Reorderable activities | Tripoto | E | none | E | Low | P3 | planner | Medium | Only personal planner, never booking |
| Notes | Tripoto | E | none | E | Low | P3 | planner | Low | Planner notes |
| Destination grouping | Tripoto | E | none | E | Low | P3 | planner | Low | Planner grouping |
| Booked vs suggested distinction | Tripoto | E | none | E | Medium | P3 | planner | Medium | Planner item type |

### 3.6 Activities and experiences — package component/add-on target approved

> A-06-15 is approved. Activities are package inclusions or optional add-ons;
> no independent live activity marketplace or external activity inventory is
> approved. The standalone-marketplace proposals below are superseded.

| Feature | Competitor reference | Current Atlas implementation | Evidence | Gap | Value | Priority | Dependencies | Complexity | Proposed implementation |
|---|---|---|---|---|---|---|---|---|---|
| Activity/experience listing | Viator, MakeMyTrip | B — Activity model exists, no storefront pages | `experiences/models.py::Activity`, `ActivityCategory` | B — backend only, no public views/API | Medium | P2 | none | Medium | Add list/detail views + API |
| Activity detail page | Viator | E | none | E | Medium | P2 | none | Medium | Detail template |
| Destination association | Viator | A — Activity.destination FK | models | A | High | — | none | — | Keep |
| Duration | Viator | A — duration_hours | models | A | High | — | none | — | Keep |
| Meeting point | Viator | E — not stored | models | E | Medium | P2 | none | Low | Add meeting_point field |
| Included/excluded | Viator | A — includes/excludes | models | A | High | — | none | — | Keep |
| Traveller categories | Viator | B — min_pax/max_pax only | models | B | Medium | P3 | none | Low | Age categories |
| Group pricing | Viator | B — price_per_person only | `Activity.total_for` | B | Medium | P3 | none | Medium | Tiered pricing |
| Schedule and capacity | Viator | E — GuideAvailability exists; no ActivitySchedule | `GuideAvailability` | E | Medium | P2 | none | Medium | Add schedule model |
| Availability | Viator | E | none | E | Medium | P2 | inventory | Medium | Inventory integration or adapter (honest "on request" if none) |
| Booking and confirmation | Viator | E | none | E | High | P2 | booking service | High | Activity booking flow (adapter boundary) |
| Cancellation rules | Viator | E | none | E | Medium | P2 | policy | Medium | Policy model |
| Voucher generation | Viator | B — voucher doc exists for bookings | `BookingDocument` | B — not wired for activities | Medium | P3 | booking | Medium | Reuse voucher service |
| Admin management | All | A — Activity admin | `experiences/admin.py` | A | High | — | none | — | Keep |
| Partner management | Viator | B — supplier FK exists | models | B | Medium | P3 | supplier | Medium | Partner-scoped views |
| External supplier adapter | Viator | F — no supplier API | none | F | High | P3 | credentials | High | Adapter boundary + docs |

### 3.7 Package/destination content and SEO (WP06.7)

| Feature | Competitor reference | Current Atlas implementation | Evidence | Gap | Value | Priority | Dependencies | Complexity | Proposed implementation |
|---|---|---|---|---|---|---|---|---|---|
| Destination guide | Tripoto, Trip.com | B — description fields exist; no CMS | `Destination.description`, `description_bn` | B — content is model fields, not CMS | Medium | P2 | CMS app empty | Medium | Use existing fields first; CMS later |
| Best time to visit | All | A — best_season, average_temp_c | models | A | Medium | — | none | — | Keep |
| Attractions | All | A — Attraction model | `destinations/models.py::Attraction` | A | High | — | none | — | Keep |
| Things to do | Tripoto | E | none | E | Medium | P3 | activities | Medium | Link to Activity |
| Travel information | All | B — limited fields | models | B | Medium | P3 | none | Low | Add travel info fields |
| Related destinations | All | A — sibling_destinations | `destination_detail` | A | Medium | — | none | — | Keep |
| Related packages/hotels | All | A — hotels list on detail | `destination_detail` | A | High | — | none | — | Keep |
| FAQs | All | E | none | E | Medium | P3 | CMS | Medium | FAQ model or CMS (gated by A-06-4) |
| Internal linking | All | A — breadcrumbs + related | templates | A | Medium | — | none | — | Keep |
| Breadcrumbs | All | A | `core/seo.py::breadcrumbs` | A | Medium | — | none | — | Keep |
| Structured data | All | A — JSON-LD | `core/seo.py` | A | High | — | none | — | Keep |
| SEO metadata | All | A — meta_title/description | Destination | A | High | — | none | — | Keep |
| Canonical URLs | All | A | SEO helpers | A | High | — | none | — | Keep |
| EN/BN metadata | All | A | localized fields | A | High | — | none | — | Keep |
| Sitemap consistency | All | A | `core/sitemaps.py` | A | High | — | none | — | Keep |
| CMS-managed content | All | E — `apps/cms` empty | `apps/cms/models.py` empty | E | Medium | P3 | CMS | High | Only after content model decision (A-06-4) |

### 3.8 Customer retention (WP06.8)

| Feature | Competitor reference | Current Atlas implementation | Evidence | Gap | Value | Priority | Dependencies | Complexity | Proposed implementation |
|---|---|---|---|---|---|---|---|---|---|
| Coupon (existing) | All | A — Coupon model + admin | `pricing/models.py::Coupon` | A | High | — | none | — | Preserve; do not confuse with vouchers |
| Loyalty points | ShareTrip TripCoins, Viator Rewards | E | none | E | Medium | P3 | finance ledger | High | Auditable points ledger (gated by A-06-5) |
| Booking-based reward rules | All | E | none | E | Medium | P3 | rules engine | Medium | Admin-controlled rules |
| Points balance/history | All | E | none | E | Medium | P3 | ledger | Medium | Points transaction model |
| Redemption | All | E | none | E | Medium | P3 | pricing | High | Redemption service |
| Expiration | All | E | none | E | Low | P3 | scheduler | Low | Expiry job |
| Referral programme | All | E | none | E | Medium | P3 | attribution | Medium | Referral code + attribution |
| Referral attribution | All | E | none | E | Medium | P3 | tracking | Medium | Store referral on signup/booking |
| Admin reward rules | All | E | none | E | Medium | P3 | admin | Medium | Admin CRUD |

### 3.9 Admin and business analytics (WP06.9)

| Feature | Competitor reference | Current Atlas implementation | Evidence | Gap | Value | Priority | Dependencies | Complexity | Proposed implementation |
|---|---|---|---|---|---|---|---|---|---|
| Booking overview | All | B — staff_dashboard counters | `core/views.py::staff_dashboard` | B — basic counts only | Medium | P2 | none | Medium | Dashboard enhancements |
| Revenue/refund summary | All | E — no revenue dashboard | finance models exist | E | Medium | P2 | finance | Medium | Aggregate queries |
| Package performance | All | E | none | E | Medium | P3 | analytics | Medium | Counts by package |
| Hotel performance | All | E | none | E | Medium | P3 | analytics | Medium | Counts by hotel |
| Destination performance | All | E | none | E | Medium | P3 | analytics | Medium | Counts by destination |
| Enquiry-to-booking conversion | All | E | quotes + bookings | E | Medium | P3 | analytics | Medium | Conversion metric |
| Agency performance | All | E | agency bookings | E | Medium | P3 | analytics | Medium | Per-agency metrics |
| Partner performance | All | E | none | E | Low | P3 | analytics | Medium | Partner metrics |
| Customer acquisition metrics | All | E | accounts created_at | E | Low | P3 | analytics | Low | Registration counts |
| Cancellation trends | All | E | cancellation requests | E | Medium | P3 | analytics | Medium | Status aggregates |
| Pending operational tasks | All | A — staff_dashboard queues | `core/views.py` | A | High | — | none | — | Keep |
| Notification delivery failures | All | E — no failure dashboard | notifications models | E | Medium | P2 | notifications | Medium | Failed delivery view |
| Role-based dashboard access | All | A — is_staff check | `staff_dashboard` | B — only staff vs non-staff | Medium | P3 | roles | Medium | Finer roles |
| Date filters | All | E | none | E | Medium | P2 | none | Low | Query params |
| Export permissions | All | B — CSV statement only | agencies statement CSV | E/B | Medium | P3 | permissions | Medium | CSV exports with permission |
| Efficient DB queries | All | B — WP05.7 closed | query budgets exist | B | High | P2 | WP05.7 (done) | Medium | Reuse baseline; add per-dashboard budgets |
| No PII exposure | All | A — masking + audit | WP-05.1 | A | High | — | none | — | Keep |

## 4. Existing strengths (do not regress)

- Modular monolith with service layer; single `atlas/settings.py`; MySQL 8.
- Strong booking state machine, agency credit ledger, voucher + notifications.
- Encrypted PII, audit events, idempotency, throttling, OpenAPI.
- Bilingual EN/BN templates and SEO helpers.
- Real inventory ledger for hotels; package versioning/immutability.
- WP05.7 query budgets (home <= 12, list <= 12, package detail <= 20,
  hotel detail <= 25, destination detail <= 20) and keyed cache helpers
  (`apps/core/cache.py`).

## 5. Key risks and constraints

- WP05.7 cache helpers exist but are NOT wired into public views (see §6
  cache audit). View-level caching is an acceptance gap, not implemented.
  Disposition approved as Option A (A-06-7, 2026-12-05): accept as delivered;
  view-level caching is a documented future enhancement. Phase 05 is not
  reopened.
- No map provider configured: must implement an adapter boundary, not fake maps
  (A-06-2 remains PENDING).
- No external supplier API: activities remain Admin-curated package components;
  live inventory is not claimed.
- No payment gateway live: sandbox only.
- Reviews must be tied to real completed package bookings; never seed fake
  reviews. A-06-3 remains PENDING.
- Vouchers (WP05.5) and coupons (pricing) must not be conflated.
- Personal trip planner must never mutate confirmed bookings.
- A-4 KYC retention period still not approved; automatic deletion disabled.
- A-06-8..A-06-15 approve future scope only; no Phase 06 implementation is
  authorized. A-06-2..A-06-5 remain pending where applicable.

## 6. WP-05.7 cache implementation audit (focused source audit)

### 6.1 What exists
- `apps/core/cache.py`: `get_catalogue_version`, `bump_catalogue_version`,
  `public_cache_key`, `cache_get`/`cache_set`/`cache_delete`. Keys include
  language (`translation.get_language()`), a literal `published` visibility
  marker, and the catalogue version. Failures degrade to direct query.
- `apps/core/signals.py`: `post_save` receivers on `hotels.Hotel`,
  `hotels.RoomType`, `destinations.Destination` bump the version. Registered in
  `apps/core/apps.py::ready()`.
- `apps/packages/models.py`: `PackageVersion.publish()` and `.archive()` call
  `bump_catalogue_version()` inside the transactional method.

### 6.2 View call sites
- **None.** A repository search for `public_cache_key`, `cache_get`, `cache_set`,
  `cache_delete` finds usage only in `apps/core/cache.py`, `apps/packages/models.py`
  (bump only) and tests. Public views (`core/views.home`, `packages/views.*`,
  `hotels/views.*`, `destinations/views.*`) do not call any cache helper. The
  `home` view and all list/detail views render directly from querysets.
- Conclusion: fragment caching of public catalogue responses is NOT
  implemented. Only the invalidation primitive (version bump) is implemented.

### 6.3 Does the existing implementation meet WP05.7 acceptance criteria?
- AC-05.7-01 (query budgets): YES — `tests/test_query_budgets.py` measures
  real view responses (8 passing, 3 skipped when no seed data).
- AC-05.7-02 (publish/archive invalidates affected public cache entry): PARTIAL
  — the version bump fires on publish/archive/save of Hotel/RoomType/Destination
  and on PackageVersion publish/archive, and `public_cache_key` changes after a
  bump (tested). But because no view caches a response, there is no "affected
  public cache entry" to invalidate; the primitive is unexercised end-to-end.
- AC-05.7-03 (cached page never contains draft/wrong language/private value):
  NOT EXERCISABLE — no cached page exists. The key composition includes
  language, `published` marker and version, which is the correct design, but
  unproven in a view.
- AC-05.7-04 (dashboard counters): YES — real queries in `staff_dashboard`.
- AC-05.7-05 (audit rows): out of WP05.7 cache scope; audit rows exist from
  prior WPs.
- AC-05.7-06 (no PII in audit/log): existing filters.

### 6.4 Invalidation correctness by operation
- Hotel/RoomType/Destination save (any, including draft): bumps version → all
  public fragments invalidated. Correct but coarse (invalidates everything on
  any save, including non-published edits). Acceptable for the versioned-key
  design.
- PackageVersion.publish(): bumps version inside the transactional method.
  Correct trigger.
- PackageVersion.archive(): bumps version. Correct trigger.
- Package content save that is not a publish (draft edit): does NOT bump via
  signals (Package is not in signals). If a view cached package lists keyed by
  version, a draft content change would not invalidate until publish. This is
  arguably correct (drafts are not public), but if admin edits package content
  that is already published via a new version, the new version's publish bumps.
  Acceptable.
- Unpublish: there is no explicit "unpublish" operation for Hotel/Destination
  (status change to inactive would be a save → signal bumps). For Package,
  archive is the lifecycle move and bumps. OK.
- Delete: NO signal on `post_delete` for Hotel/RoomType/Destination/Package.
  Deleting a published entity does NOT bump the version. This is a gap: a cached
  entry could briefly survive a deletion until TTL (300s) or next bump. Since no
  view caches today, no user-facing exposure, but the primitive is incomplete
  for a future view-level cache. Also `Package.delete()` and bulk deletes bypass
  signals entirely.
- Bulk update/bulk_create/bulk_delete: Django bulk operations do not fire
  `post_save`/`post_delete` signals. Bulk changes to Hotel/RoomType/Destination
  would not bump the version. Gap for the primitive.
- Transaction rollback: `post_save` fires during the transaction (before
  commit); `bump_catalogue_version()` writes to the cache immediately and is not
  transactional. A rolled-back save can cause an unnecessary version bump (cache
  invalidation) but not incorrect data exposure. In `PackageVersion.publish()`,
  the bump occurs mid-method before `package.save()`; a later failure rolls back
  the DB but the cache version is already bumped. Unnecessary invalidation
  only, no stale/unpublished exposure. Acceptable but worth noting.

### 6.5 Can cached responses ever expose unpublished or stale data?
- Today: no, because nothing is cached. Risk is zero in current code.
- If view-level caching is later wired using the existing helpers correctly
  (key includes `published` marker and version; queries filtered by published
  visibility before caching; bump on every relevant change including delete and
  bulk), the design is safe. The current primitive lacks delete/bulk coverage,
  so a naive wiring could serve stale entries after deletions/bulk ops until TTL.
- The `published` marker in the key is a literal string, not a per-query
  visibility computation; safety depends entirely on the view only caching
  published-query results. This is a documented contract, not enforced by the
  helper.

### 6.6 Do query-budget tests exercise cached and uncached responses?
- No. `tests/test_query_budgets.py` issues real HTTP GETs and counts DB queries
  on the uncached path. There is no cached path to test because no view caches.
  The test docstring states cache writes do not count. No cache hit/miss
  assertion exists.

### 6.7 Conclusion and corrective action (requires owner approval)
- WP05.7 delivered the invalidation primitive and query budgets, but did NOT
  deliver view-level fragment caching, despite `PHASE_05_PLAN.md` §11 listing
  "Public list/detail views use a keyed fragment cache" as an API/UI change and
  AC-05.7-02/03 implying cached entries.
- This is an **acceptance gap**, not a silent scope change. It does not expose
  unpublished or stale data today (nothing is cached).
- Options:
  1. Accept as-is: document view-level caching as a future enhancement (no
     code change; Phase 06 WP06.9 or a dedicated WP05.7a).
  2. Approve a minimal corrective WP (WP05.7a) that wires `cache_get`/`cache_set`
     into the four public list views and three detail views, adds delete/bulk/
     transaction-safe invalidation, and adds cache hit/miss + invalidation tests.
- Resolution: A-06-7 APPROVED Option A (2026-12-05). Accept the WP05.7 cache
  implementation as delivered: cache primitives and query-budget work are
  complete, but public view-level caching is a documented future enhancement.
  Do not reopen Phase 05 or modify application code for caching. Option 2
  (corrective WP05.7a) is not approved; it would require a separate owner
  decision if measured cache pressure later justifies it.

## 7. Approved package-led dependency graph

The original conflict (WP06.2 needs WP06.3 reviews but was ordered first) is
resolved by splitting WP06.2:

- WP06.1: unified search — accepted and frozen.
- WP06.2a: package accommodation/component discovery — after WP06.1 and G2.
- WP06.3: package reviews — after bookings/WP05.2 and A-06-3.
- WP06.2b: package accommodation/component review integration — after WP06.3.

Full order: WP06.1 (accepted) → WP06.2a → WP06.3 → WP06.2b → WP06.4 →
WP06.5 → WP06.6 → WP06.7 → WP06.8 (only if A-06-5 approved) → WP06.9.

No review-dependent accommodation filter may ship before WP06.3 and A-06-3.
No gate is approved by A-06-8..A-06-15. See
`docs/PHASE_06_DEPENDENCY_MATRIX.md`.

## 8. Recommended implementation order (after Phase 05 acceptance and per-WP gate approval)

1. WP06.1 Unified Discovery and Search — accepted and frozen
2. WP06.2a Package Accommodation Discovery
3. WP06.3 Package Reviews, Ratings and Trust
4. WP06.2b Package Accommodation/Component Review Integration
5. WP06.4 Admin Supplier/Vendor Boundaries
6. WP06.5 Package-first My Trips and Trip Planner
7. WP06.6 Activities as Package Inclusions/Add-ons
8. WP06.7 Package/Destination Content and SEO
9. WP06.8 Customer Retention (only if A-06-5 approved)
10. WP06.9 Package-led Admin and Business Analytics

Each work package requires its own gate, acceptance criteria, regression run
and commit before the next begins. This list is planning sequence, not
implementation authorization.

## 9. Deferred / out of scope for Phase 06

- Live payment gateway, TLS/deployment, monitoring (Phase 08).
- Real email/SMS provider delivery (Phase 08) — notification stubs remain
  stubs.
- Flight booking, airline GDS, hotel channel-manager and live supplier
  inventory (explicitly not approved).
- Microservices or settings split (explicitly forbidden).
- Real supplier/OTA integrations; activities remain Admin-curated package
  components or add-ons.
- Standalone activity marketplace and external activity inventory.
- Supplier inventory, pricing or customer-confirmation authority.
- View-level fragment caching (accepted as future enhancement per A-06-7
  Option A; not implemented; no code change).
- CMS-managed content beyond existing model fields (gated by A-06-4).
- Map UI without A-06-2; loyalty/referral without A-06-5.

## 10. Notes on evidence

- Repository evidence paths are relative to the project root.
- Competitor observations are based on publicly visible pages only and are used
  as product references, not as templates to clone.
- No code changes were made in producing this audit/correction or the
  package-led approval update.
- Phase 05 closure evidence: commit `4cb8c5f`, full regression 520 passed /
  3 skipped, `manage.py check` 0, `makemigrations --check` no changes,
  `verify_docs.py` 40 files / 0 problems.
- WP06.1 acceptance evidence: commit `03dc264`, 535 passed / 3 skipped,
  32/32 browser journeys, 212/212 checks, `verify_docs.py` 0 problems.