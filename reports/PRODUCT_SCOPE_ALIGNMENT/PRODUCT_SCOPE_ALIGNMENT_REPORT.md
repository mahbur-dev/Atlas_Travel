# Product Scope Alignment Report

**Project:** Atlas — Travel Marketplace
**Document:** PSA-001
**Date:** 2026-12-08
**Type:** Scope-alignment and audit only. No application code, template, model, API, migration, booking rule or pricing rule was changed by this task.
**Audited baseline:** branch `freebuff/ece2a8e4f2c60ec51861a15a`, HEAD `d52f64c` (worktree clean apart from untracked delivery ZIPs)
**Owner direction applied:** Atlas is a package-led travel discovery, planning and booking/enquiry platform. Flights and hotels may appear **only** as package components or package information. No live flight/hotel search, availability or standalone booking.

---

## 1. Verdict

| Question | Answer |
|---|---|
| Does the current architecture follow the package-led direction? | **At the domain and booking core, yes.** Packages own versions, departures, capacity, pricing, eligibility, quotes and payment state. Hotels, transport, meals and activities are modelled as package components and costed inside the package price. |
| Are there conflicting existing features? | **Yes — three customer-facing hotel-first surfaces plus supporting API and navigation.** `/hotels/` list, `/hotels/<slug>/` detail and the standalone room-selection → `/booking/hotel/` checkout form a complete independent hotel room booking product with live per-night inventory. The homepage Hero searches hotels. The header/footer expose Hotels as a top-level product. |
| Is any flight/hotel functionality genuine supplier inventory or booking? | **Hotel: yes, a full internal standalone booking product** (own inventory ledger, per-night rates, holds, payment, My Trips records). **Flight: no** — `FLIGHT` exists only as a `TransportMode` choice for package/transfer components. No GDS, airline or hotel-channel integration exists anywhere (grep for Amadeus, Sabre, Travelport, Expedia, Booking.com, Agoda, Skyscanner, Duffel, hotelbeds returns zero matches). |
| Does the Hero conflict? | **Yes.** `templates/core/home.html` submits a five-field hotel search (`q`, `check_in`, `check_out`, `adults`, `children`) to `hotels:list` with the button `Search hotels`. Its background artwork and country legend reference flight routes, which is decorative and explicitly labelled illustrative, not a live flight feature. |
| Is WP06.2a (SW-01/SW-02) package-only? | **Yes, by scope and by the code it touches.** SW-01 and SW-02 concern `ON_REQUEST` **package departures** only. The service-layer `ON_REQUEST` guards already exist; the remaining work is package-detail/pay-page presentation. Nothing in this scope touches hotels, flights, pricing or API contracts. |
| Any live flight/hotel booking introduced by this task? | **No.** This task changed no code. |

**Scope verdict:** the package engine is sound and already enforces the definitive principle. The conflict is concentrated in the **storefront discovery layer**, which still presents hotels as a first-class purchasable product. That conflict is already recorded and re-scoped by the owner-approved reconciliation A-06-8…A-06-15 (`docs/PHASE_06_BUSINESS_MODEL_RECONCILIATION.md`), whose implementation boundary is **not authorized**.

### 1.1 Governance caveat on the work-package ID

The identifier **WP06.2a** is used for two different scopes in the repository:

- `docs/WP06_2A_TECHNICAL_SPEC.md`, `docs/WP06_2A_ACCEPTANCE_CRITERIA.md`, `docs/WP06_2A_IMPLEMENTATION_READINESS.md`, `docs/WP06_2A_REMEDIATION_PLAN.md` — **WP06.2a = Package Accommodation Discovery**, status *not authorized, G2 not submitted*.
- `reports/MASTER_RECONCILIATION/REMAINING_DEFECT_REGISTER.md` (rows SW-01, SW-02) and the R2.1 reports — **WP06.2a = the approval gate for SW-01/SW-02**, i.e. on-request package presentation.

Both cannot be the same work package. The current owner brief authorizes WP06.2a "limited to SW-01 and SW-02", which is the second meaning. **Recommended action:** record the SW-01/SW-02 approval as a distinct WP ID (e.g. WP06.2a-OR) or an explicit amendment note in `docs/PHASE_06_OWNER_DECISIONS.md`, so the package-accommodation discovery WP is not accidentally treated as authorized. **Owner approval required: yes (documentation/wording only, no code).**

---

## 2. Findings — exact paths, behaviour, alignment, action, approval

Severity: **HIGH** = contradicts the definitive product principle in the customer journey; **MEDIUM** = supports hotel-first positioning; **LOW** = copy/IA residue; **INFO** = already aligned.

### 2.1 Conflicting features

| ID | Path / route | Current behaviour | Why it conflicts | Recommended action | Owner approval |
|---|---|---|---|---|---|
| **F-01** | `templates/core/home.html` (Hero form, lines ~11–38) | Destination text + check-in + check-out + adults + children submit to `{% url 'hotels:list' %}`; submit button reads **"Search hotels"**; form `aria-label` is "Hotel search". | The front door of the site sells hotel rooms, not packages. Directly contradicts "Atlas sells curated travel packages". | Replace with a package-discovery form (§5). Keep the same visual container. | **Yes** — Hero redesign explicitly gated ("Do not redesign or replace the Hero … without approval"). |
| **F-02** | `/en/hotels/` → `apps/hotels/views.py::hotel_list`, `templates/hotels/list.html` | Standalone hotel search: text/destination/stars/facilities/type filters; if dates are supplied it filters by **live per-night room availability** from the inventory ledger; cards show "N room types" and a **per-night price**. | This is standalone hotel search with live availability — two explicitly prohibited behaviours. | Re-scope to package accommodation discovery (A-06-8): show hotels as components of published packages, link results to those packages, no standalone rate or book CTA as primary discovery. Preserve the URL for existing links. | **Yes** — A-06-8 direction approved, implementation not authorized. |
| **F-03** | `/en/hotels/<slug>/`, `apps/hotels/views.py::hotel_detail`, `templates/hotels/detail.html` | Live room-type availability, "N rooms left"/"Sold out for these dates", priced stay totals, and a **Select** CTA per room type. | Independent room availability and room selection — prohibited. | Package-component presentation: hotel/room/meal information inside the packages that include it; no live sellable-room count, no independent Select CTA. Or keep the page informational-only. | **Yes** — same gate. |
| **F-04** | `/en/hotels/<slug>/rooms/<room_type_id>/select/` → `apps/hotels/views.py::select_room` → POST `/en/booking/hotel/` (`apps/bookings/views.py::create_hotel`) | Confirms dates/room/meal plan, then creates a **standalone hotel booking** with inventory hold and payment. | A standalone hotel room booking flow — the clearest single conflict in the codebase. | Do not delete (existing bookings and links must survive). Stop presenting it as a primary journey; gate/relabel it as a preserved legacy workflow, or retire it by a separately approved WP that migrates existing `product_type=HOTEL` bookings read-only. | **Yes** — A-06-8/A-06-15 preserve these workflows; removal needs explicit approval. |
| **F-05** | `/api/v1/hotels/`, `/hotels/<slug>/`, `/hotels/<slug>/availability/`, `/hotels/<slug>/price/`, `/hotels/<slug>/rooms/<id>/calendar/` (`apps/hotels/api_views.py`, `apps/hotels/api_urls.py`); `/api/v1/hotel-bookings/` (`apps/bookings/api_views.py::HotelBookingCreateAPIView`, mounted in `apps/core/api_urls.py`) | Public catalogue, live availability, stay pricing, nightly calendar and hotel-booking creation endpoints. | Same prohibited capability, exposed as a published API contract. | Freeze as a preserved contract (no expansion), document as legacy in `docs/API_CONTRACTS.md`, and decide in a separately approved WP whether to deprecate. **Do not change contracts unilaterally.** | **Yes** — API contract change and A-06-8 gate. |
| **F-06** | `templates/base.html` lines 69 and 158; footer block | **Hotels** is a top-level header nav item between Destinations and Packages, and a footer link. | Navigation teaches users that hotels are a primary product. | Primary nav becomes Home / Destinations / Packages / (Travel guides) / Request a quote. Keep a single low-emphasis footer link "Hotel stays" while `/hotels/` is preserved. | **Yes** — IA change accompanies the Hero decision. |
| **F-07** | `/en/search/` → `apps/core/views.py::unified_search`, `apps/core/search.py` (`unified_hotels`, `autocomplete_suggestions` kind `hotel`), `templates/core/search.html` | Hotels are a third top-level result group with "View all → /hotels/", and "Hotel" is an autocomplete result kind. | Surfaces hotels as a peer of packages in discovery. | Group hotel matches under packages ("Stay as part of a package") and link each to packages that include it, per A-06-8. Autocomplete should return the hotel's *package* matches, or label the kind as accommodation. | **Yes** — WP06.1 revision is gated by A-06-8 ("approved direction", not authorized). |
| **F-08** | `apps/core/views.py::home` lines 37–50; `templates/core/home.html` `<title>` and "Real inventory" copy | Page title "Travel packages and hotel stays"; SEO description "…sells travel packages and hotel stays…"; homepage loads `featured_hotels` (unused in the template — dead context); trust copy advertises "Rooms are held per night … hotel bookings". | Hotel-first positioning in metadata and copy; also a small dead-code smell. | Retitle to packages + destinations; drop the unused `featured_hotels` query; rewrite the trust card to package terms (package inventory, departures, human confirmation). | **Yes** (copy/IA, trivial). |
| **F-09** | `apps/bookings/models.py` (`ProductType` / `product_type`), `apps/bookings/models.py:130` and `:203`; `templates/bookings/my_bookings.html` | Bookings carry `product_type` `PACKAGE` or standalone `HOTEL`; My Trips renders both in one flat list labelled by product type. | The standalone HOTEL product type is part of the conflicting product surface; the flat list does not meet the package-first My Trips direction (A-06-15). | Preserve rows/data. Present package bookings first (itinerary, departure, status timeline) and standalone hotel stays in a separate preserved grouping. No schema change, no data mutation. | **Yes** — A-06-15 direction approved, implementation not authorized. |

### 2.2 Gaps (aligned in principle, incomplete)

| ID | Path / route | Current behaviour | Why it matters | Recommended action | Owner approval |
|---|---|---|---|---|---|
| **F-10** | `apps/packages/views.py::package_list` (lines 44–103), `templates/packages/list.html` | Package list filters: `q`, destination, type, duration, max price, sort. **No travel date, adults/children/rooms.** | The owner journey starts from destination + date + travellers; A-06-9 approved those inputs. Today a traveller cannot ask "which packages fit my dates and party". | Separate, gated discovery WP: date/party filtering against eligible departures. The version-fixed party profile means matching logic must be specified first (A-06-9 "PENDING TECHNICAL INVESTIGATION"). | **Yes** — new WP; A-06-9 approved direction only. |
| **F-11** | `apps/bookings/models.py:271` (`BookingRoom` guard) | `BookingRoom.hotel_component` is valid only on `PACKAGE` bookings; standalone hotel stays use booking-level dates. | Correct: package components are modelled as package data. | No change. Keep the guard as the invariant that stops hotel components leaking into standalone bookings. | No |
| **F-12** | `apps/transport/models.py` | `TransportMode.FLIGHT` is a mode on `TransportType`/`Vehicle`/`TransportService` used by package components and transfers; the app has **no** `urls.py`, `views.py`, `api_urls.py`, no storefront and no booking path. | Flight appears only as package/transfer information — aligned with the clarified direction. | No change. If a public transport page is ever proposed, it must stay package/transfer-scoped. | No |
| **F-13** | `apps/packages/models.py::PackageDeparture`, `apps/packages/services.py`, `apps/bookings/services.py::create_package_booking` | `ON_REQUEST` departures are refused before any hold, reservation, price snapshot, held-seat increment or Booking row (`bookings/services.py:316`). Payment initiation refuses pending `ON_REQUEST` bookings (`apps/payments/services.py:74–76`). Booking API enforces the same (`apps/bookings/api_views.py:138–149`, `409` + enquiry URL). | Backend safeguards match the owner's "ON_REQUEST must never offer instant payment or instant booking". | No change. These guards are the authoritative contract and must not be relaxed by presentation work. | No |

### 2.3 Already aligned (matching the Tripoto-inspired, package-led direction)

| Feature | Path | Why it aligns |
|---|---|---|
| Package-led catalogue and detail | `apps/packages/`, `templates/packages/list.html`, `templates/packages/detail.html` | Day-by-day itinerary, hotel components ("Where you stay"), inclusions/exclusions, terms, per-party price, departure selector — the primary product. |
| Departure state presentation | `templates/packages/detail.html:58–68` | `ON_REQUEST` renders an explanatory alert and a **"Request this departure"** enquiry CTA, never "Book now". |
| No false Offer claim | `apps/packages/views.py:179–182` | JSON-LD emits an `Offer` only for a priced, non-`ON_REQUEST`, non-sold-out departure. |
| Instant booking for eligible departures | `apps/packages/views.py::book_package`, `apps/bookings/services.py::create_package_booking` | Capacity, party mix, published-version and B2B credit checks; SCHEDULED-only instant path preserved. |
| Request-a-quote enquiry path | `apps/quotes/` (`/en/quotes/`, `quote-request-*` API) | The ON_REQUEST/custom-itinerary business path the direction requires. |
| Destination discovery | `apps/destinations/`, `templates/destinations/`, homepage featured destinations | Destination-first discovery. |
| Package components | `apps/packages/models.py` (`PackageHotelComponent`, `PackageActivityComponent`, transport/meal/guide components), `apps/hotels/models.py` | Hotels, transport, meals and activities are priced and presented **inside** packages. |
| Admin-published authority | Package/version/departure admin, price book, `apps/inventory/` ledger | No supplier or live inventory authority anywhere; published admin data is the sell signal. |
| My Trips existence + history | `apps/bookings/views.py::my_bookings`, `BookingStatusHistory` | Package bookings, enquiries and stays are visible with status history (grouping is F-09). |
| No supplier integrations | whole repository | Zero GDS/airline/channel-manager references; consistent with "not an OTA". |

---

## 3. Package-component information vs independent booking — classification

| Capability | Classification | Evidence |
|---|---|---|
| Hotel record, room types, meal plans, facilities, photos | **Package component information** | `apps/hotels/models.py`; consumed by `PackageHotelComponent` and `packages/detail.html` "Where you stay". |
| Hotel per-night rates and inventory ledger | **Shared internal costing/availability engine** | `apps/inventory/`, `RoomType`, `RoomRate`. Legitimate as package costing; **not** legitimate as a public independent booking engine. |
| `/hotels/` search + `/hotels/<slug>/` + room select | **Independent hotel booking product** (conflict) | `apps/hotels/views.py`, `templates/hotels/*`, `/booking/hotel/`. |
| `/api/v1/hotels/*` availability/price/calendar, `/api/v1/hotel-bookings/` | **Independent hotel booking API** (conflict) | `apps/hotels/api_views.py`, `apps/bookings/api_views.py`. |
| Flight as a package inclusion/mode | **Package component information** | `apps/transport/models.py` (`TransportMode.FLIGHT`), package transport components. No flight search, no fare, no ticketing, no supplier. |
| Hero flight-route artwork and country legend | **Decorative, non-functional** | `templates/core/_hero_bg.html`; `home.html` prints "Illustrative routes only — not live flight schedules". |
| Hero hotel search form | **Independent hotel discovery entry point** (conflict) | `templates/core/home.html` → `hotels:list`, "Search hotels". |

No live flight search, flight availability or ticket booking exists. No hotel supplier/channel integration exists. The hotel conflict is a **first-party standalone booking product**, not an external integration.

---

## 4. WP06.2a (SW-01 / SW-02) — scope confirmation and remaining deltas

**Scope confirmation: yes, strictly package booking flows.** Both items concern `ON_REQUEST` **package departures** only. The files in scope are `templates/packages/detail.html`, `apps/bookings/views.py`, `templates/bookings/detail.html` (SW-01) and `templates/packages/detail.html` (SW-02). Nothing in this scope touches hotels, flights, inventory models, pricing, payment contracts or API schemas.

**Current state against the two items (audited at `d52f64c`; the defect register still carries these as blocked, which is now stale because the owner has approved the scope):**

| Item | State | Exact gap |
|---|---|---|
| **SW-01** — Correct customer-facing payment/action presentation for ON_REQUEST bookings | **Backend safeguard done; presentation open** | `apps/bookings/views.py:120` computes `can_pay` from `status == PENDING_PAYMENT and outstanding_amount > 0` only. `templates/bookings/detail.html:74` therefore renders **"Pay now"** for a legacy pending `ON_REQUEST` booking. `apps/bookings/views.py:209–213` lets the GET payment page render before any `ON_REQUEST` check (the POST is correctly refused at `payments/services.py:74–76`). Required fix: exclude `ON_REQUEST` from `can_pay`, show an enquiry/awaiting-confirmation message instead, and redirect the pay GET for such bookings — no change to the payment service guard. |
| **SW-02** — Distinguish instant-bookable and ON_REQUEST departures | **Partially implemented** | `templates/packages/detail.html:58–68` already shows the ON_REQUEST alert + "Request this departure". But the departure `<select>` at line 55 labels **every** option `"(N seats left)"`, including `ON_REQUEST`. Required fix: label that option "On request — confirmation required" (translated, EN/BN) and suppress the seat count for it; keep the alert and enquiry CTA. |

No implementation was performed in this audit phase. When authorized to proceed within WP06.2a, these are the only two deltas, and both stay inside package booking flows.

---

## 5. Proposed homepage and navigation improvements (proposal only)

**Homepage hierarchy (package-first, Tripoto-like discovery):**

1. **Hero** — package-discovery form (§6), headline about curated packages and destinations, no hotel wording.
2. **Featured packages** — currently third; promote to first content section after the Hero ("Ready to book" → "Featured packages").
3. **Destinations** — keep "Where to next" with guides/hero imagery.
4. **Travel inspiration / guides** — package-linked editorial cards (blocked: CMS is A-06-4 pending; can start with package/destination-derived cards, no new models).
5. **Package categories / experiences** — derive from existing `PackageType` values (no new taxonomy).
6. **Why Atlas** — replace the hotel-inventory card with package terms: departures, inclusions, human confirmation, transparent per-party pricing.
7. **Closing CTA** — "Request a custom itinerary" (existing `/quotes/`).

**Navigation:** Home · Destinations · Packages · Travel guides (when available) · Request a quote, with Hotels removed from primary nav and retained as a single footer "Hotel stays" link while the preserved `/hotels/` pages remain reachable. Header search stays unified but groups accommodation under packages (F-07).

**Do not implement any of this until the Hero/nav decision is approved** — it is outside WP06.2a.

---

## 6. Hero search replacement proposal

**Why a replacement is required:** the current Hero is the only site-wide entry point to search, and it enters the hotel product. Keeping it would contradict the definitive principle regardless of what `/packages/` offers.

**Option A — package discovery with existing filters (recommended, no backend change).**

Fields, all already accepted by `packages:list`:

| Field | Name | Control | Notes |
|---|---|---|---|
| Where to? | `q` | text input with existing `/api/v1/search/autocomplete/` | placeholder "Cox's Bazar, Bangkok, 5 days…" |
| Destination | `destination` | select of active destinations | populated by the packages list view |
| Travel type | `type` | select of `PackageType` | e.g. Beach, City, Adventure |
| Duration | `duration` | short / medium / long | existing buckets |
| Budget | `max_price` | numeric | per party, BDT |
| Action | — | submit to `{% url 'packages:list' %}` | label **"Find packages"** |

Result: zero backend, model, migration or API change; the Hero becomes package-first immediately. The six-control visual structure is preserved, so layout work is minimal. Destination/date/traveller discovery (A-06-9) stays a later gated WP.

**Option B — date + traveller discovery.** Adds `travel_month`, `adults`, `children`; requires `package_list` eligibility logic against departures and the fixed party profile (F-10). **Not recommended now**; it needs the A-06-9 technical investigation and its own approval.

**Artwork:** keep `templates/core/_hero_bg.html` untouched. Its flight imagery is decorative and already labelled "Illustrative routes only — not live flight schedules", so it does not constitute live flight functionality. Only the overlay form and the surrounding copy/legend wording change. The previously outstanding exact-reference hero acceptance (customer illustrations absent) is unaffected by this proposal.

---

## 7. Confirmation — no live flight/hotel booking will be introduced

This task introduced **no** live flight search, flight availability, flight ticket booking, standalone hotel search, live room availability, standalone hotel room booking, airline or hotel supplier integration, API expansion, schema change, or deployment. The repository contains no external supplier integration of any kind. All preserved hotel workflows are pre-existing first-party features recorded as conflicts for owner decision — not new capability.

---

## 8. Git state

| Item | Value |
|---|---|
| Branch | `freebuff/ece2a8e4f2c60ec51861a15a` |
| HEAD at audit baseline | `d52f64c` — "Record R2.1 final verification against the hero commit" |
| Audited hero commit | `b571e75` — homepage Hero airport scene + flight-network map |
| This task's commit | `HEAD` after this report is recorded (report + evidence only) |
| Worktree | clean apart from untracked `DELIVERY/*.zip` and `DELIVERY/SHA256SUMS_R2_*.txt` (delivery archives, intentionally untracked, as in prior phases) |
| Destructive operations | none — no reset, rebase, push, force, deletion or branch switch |

---

## 9. Approval register — what this report needs from the owner

| # | Decision needed | Affects |
|---|---|---|
| 1 | Approve Hero replacement (Option A) and new nav order | F-01, F-06, F-08, §5, §6 |
| 2 | Authorize `/hotels/` discovery re-scope to package accommodation (A-06-8 implementation) | F-02, F-03, F-07, F-09 |
| 3 | Decide the future of standalone hotel booking workflow and hotel APIs (preserve, relabel, or retire via migration WP) | F-04, F-05 |
| 4 | Resolve the WP06.2a identifier collision (package accommodation WP vs SW-01/SW-02 gate) | §1.1 |
| 5 | Authorize the SW-01/SW-02 presentation deltas in §4 for implementation (scope already approved) | SW-01, SW-02 |
| 6 | Approve date/traveller package discovery as a separate WP (A-06-9) | F-10 |
| 7 | Approve package-first My Trips grouping (A-06-15) | F-09 |

**No code, template, API, schema, pricing or booking change should be made against items 1–4, 6 or 7 without the corresponding approval. Item 5 is within the already approved WP06.2a scope and awaits only a go-ahead for this phase.**

---

## 10. Current vs Target Feature Matrix

Classification key: **A** = Keep (aligned), **B** = Improve (useful, needs UX/presentation), **C** = Replace (conflicts with package-led direction), **D** = Remove/Disable (independent live flight/hotel capability — only if confirmed; none deleted in this phase).

| # | Feature / module | Current state | Class | Target state | Phase |
|---|---|---|---|---|---|
| 1 | Package catalogue and detail | `apps/packages/`, day-by-day itinerary, inclusions/exclusions, per-party price, departures | A | As-is; enrichment via inspiration content only | — |
| 2 | Package list discovery | `apps/packages/views.py::package_list` (q, destination, type, duration, max_price, sort) | B | Add date/traveller/package-category discovery (F-10) | WP06.2a+ (gated) |
| 3 | Instant booking (SCHEDULED) | `book_package`, `create_package_booking` with capacity/price/B2B credit checks | A | As-is | — |
| 4 | ON_REQUEST enquiry flow | Alert + "Request this departure" + quotes path; service/API guards present | B | Complete SW-01/SW-02 presentation deltas (§4) | WP06.2a (approved) |
| 5 | Departure state in UI | `templates/packages/detail.html:55` labels every option "(N seats left)" | B | Per-departure label (instant / on request / sold out) | WP06.2a |
| 6 | Destination discovery | `apps/destinations/`, featured destinations on home | A | Richer guides/hero imagery | WP06.6/06.7 (gated) |
| 7 | Travel content / itineraries | Package day-by-day only; CMS empty (`apps/cms/`) | B | Editorial travel guides linked to packages (no new models until A-06-4) | WP06.7 (gated) |
| 8 | Hero search | 5-field hotel form → `hotels:list`, "Search hotels" | C | Package discovery form (§6 Option A) | Hero WP (gated) |
| 9 | Header/footer navigation | "Hotels" top-level item + footer link | C | Home / Destinations / Packages / Guides / Request a quote; footer "Hotel stays" | Hero/IA WP |
| 10 | Unified search `/en/search/` | Three groups incl. Hotels with "View all → /hotels/" | C (→B) | Accommodation grouped under packages (A-06-8) | WP06.1 revision (gated) |
| 11 | Autocomplete | "hotel" kind results link to hotel pages | C (→B) | Return/label package matches for that hotel | WP06.1 revision |
| 12 | Homepage metadata/copy | Title "Travel packages and hotel stays"; unused `featured_hotels` context | C | Package-first title/copy; remove dead context | Hero/IA WP |
| 13 | `/hotels/` list | Standalone search + live per-night availability + per-night price | D (preserve, not delete) | Package accommodation discovery; keep URL reachable | A-06-8 (gated) |
| 14 | `/hotels/<slug>/` detail | Live room availability, "rooms left"/"sold out", Select CTA | D (preserve) | Package-component presentation; informational-only acceptable | A-06-8 (gated) |
| 15 | `/hotels/<slug>/rooms/<id>/select/` + `POST /booking/hotel/` | Standalone hotel booking with hold + payment | D (preserve legacy) | Preserved, non-primary workflow; retire only by approved migration WP | A-06-8/15 (gated) |
| 16 | Hotel APIs (`/api/v1/hotels/*`, `/api/v1/hotel-bookings/`) | Catalogue, availability, price, calendar, booking creation | D (preserve contract) | Freeze as legacy; deprecate only by approved WP | API WP (gated) |
| 17 | My Trips | Flat list of `PACKAGE` and `HOTEL` bookings by product type | B | Package-first grouping with status timeline; hotel stays separate | A-06-15 (gated) |
| 18 | Transport module | `TransportMode.FLIGHT` etc., no storefront/API | A | No change | — |
| 19 | Hotel/room/meal/facility models | Package components with cost and inventory | A (as components) | No schema change | — |
| 20 | Inventory ledger | Shared per-night ledger for package + hotel bookings | A | No change | — |
| 21 | Booking safeguards | `ON_REQUEST` refused in `create_package_booking`, `start_payment`, booking API; `DepartureOnRequest` | A | Do not relax | — |
| 22 | Admin authority | Published packages/departures/prices are authoritative | A | No change | — |
| 23 | Reviews/CMS | Empty models (`apps/reviews/`, `apps/cms/`) | B | Implement only after A-06-3/A-06-4 | WP06.3/06.7 (gated) |
| 24 | B2B pricing (SW-08) | Not applied; policy approved (A-06-17) | B | Implement after authorization | WP07.5 (gated) |
| 25 | Departure year outside price book (SW-13) | Unpriced-departure protection fixed; rest gated | B | Implement after authorization | WP07.4 (gated) |
| 26 | Flight search/booking | **Does not exist** | A (absent) | Keep absent | — |
| 27 | Airline/hotel supplier integrations | **None exist** (zero GDS/OTA references) | A (absent) | Keep absent | — |

**D-class items are intentionally not deleted in this phase.** Removal would destroy existing booking records and links and is explicitly prohibited without approval.

---

## 11. Current vs Target Customer Experience

**Current (as shipped):** the front door is a hotel search. Packages exist and are strong, but discovery is destination + text + price only; dates and travellers are not first-class. Hotels are presented as a peer product in nav, search and homepage metadata. My Trips is a flat mixed list.

**Target (Tripoto-inspired, package-led):**
1. Discover destinations and travel inspiration on a package-led homepage.
2. Explore destination guides, content and itineraries.
3. Discover curated packages by destination, date/month, travellers, category, duration and budget.
4. View package detail: day-by-day itinerary, inclusions/exclusions, hotel/transport/meal/activity components, departure calendar, per-date price and capacity, cancellation policy.
5. Choose a departure: instant booking for eligible SCHEDULED departures; enquiry-only for ON_REQUEST.
6. Manage package bookings and enquiries in My Trips, with status timeline and documents.
7. Hotels and flights appear only as package components or package information.

Flights and hotels never become independent search, availability or booking products.

---

## 12. Homepage & Navigation Target Specification

**Primary navigation (desktop + mobile):** Home · Destinations · Packages · Travel guides (when CMS available) · Request a quote. Account entry (Sign in / My Trips / Dashboard / Admin) unchanged in placement. **Hotels removed from primary nav.**

**Footer:** keep a single low-emphasis "Hotel stays" link while `/hotels/` is preserved, so existing links and bookings survive; label it clearly as accommodation information, not a booking product.

**Homepage section order (target):**
1. Hero — package-discovery form (§13), package/destination headline, illustrative route artwork retained.
2. Featured packages (promoted from third section).
3. Destinations — "Where to next" with guides/hero imagery.
4. Travel inspiration — package-linked editorial cards (no new models until A-06-4; derive from packages/destinations meanwhile).
5. Package categories/experiences — derived from existing `PackageType`.
6. Why Atlas — package terms: departures, inclusions, human confirmation, transparent per-party pricing.
7. Closing CTA — "Request a custom itinerary" → existing `/quotes/`.

**Metadata:** title becomes "Travel packages, destinations and custom itineraries"; remove the unused `featured_hotels` context query from `apps/core/views.py::home`; rewrite the trust card copy to package terms.

---

## 13. Hero Search Replacement — Field Specification & Acceptance

**Replacement (Option A, recommended):** a package-discovery form posting to `{% url 'packages:list' %}`, reusing existing accepted parameters. No backend, model, migration or API change.

| Field | Param | Control | Source |
|---|---|---|---|
| Where to? | `q` | text + existing autocomplete | `apps/core/search.py` / `api:search-autocomplete` |
| Destination | `destination` | select of active destinations | packages list view |
| Travel type | `type` | select of `PackageType` | `apps/packages/models.py` |
| Duration | `duration` | short / medium / long | existing buckets |
| Budget | `max_price` | numeric (per party, BDT) | existing filter |
| Action | — | submit | label **"Find packages"** |

**Visual:** keep the six-control grid and the `atlas-hero` container; only the form fields, labels, action URL and button label change. Keep `templates/core/_hero_bg.html` untouched.

**Acceptance criteria for this Hero (when approved):**
- Form `action` is `packages:list`; no reference to `hotels:list` anywhere in the Hero.
- Button reads "Find packages" (EN) / "প্যাকেজ খুঁজুন" (BN), never "Search hotels".
- Autocomplete returns destination/package suggestions; no hotel result is presented as a bookable product.
- No live flight or hotel availability is implied by the Hero copy.
- Reduced-motion and responsive behaviour of the Hero artwork unchanged.

**Non-goals:** date/traveller discovery (Option B, requires A-06-9 investigation), new taxonomy, new endpoints.

---

## 14. Prioritized Implementation Roadmap

Each phase is a separately gated work package. None is authorized by this planning phase except the already-approved WP06.2a scope (SW-01/SW-02).

### Phase P0 — Scope alignment and documentation (this phase)
- **Files:** `reports/PRODUCT_SCOPE_ALIGNMENT/PRODUCT_SCOPE_ALIGNMENT_REPORT.md`, `docs/PHASE_06_OWNER_DECISIONS.md` (wording clarification §1.1).
- **Preserve:** all code, APIs, schemas, business rules.
- **Improve:** record the WP06.2a identifier collision resolution.
- **Dependencies:** none.
- **Risks:** low; documentation only.
- **Approvals:** owner confirmation of §9 items 1–7.

### Phase P1 — WP06.2a: ON_REQUEST presentation completion (already approved)
- **Files:** `templates/packages/detail.html` (departure `<select>` labels), `apps/bookings/views.py` (`can_pay` exclusion + pay GET redirect), `templates/bookings/detail.html` (message), `locale/bn/LC_MESSAGES/django.po` (new strings), tests in `tests/`.
- **Preserve:** service guards in `apps/bookings/services.py`, `apps/payments/services.py`, `apps/bookings/api_views.py`; no payment-flow redesign.
- **Improve:** SW-01 and SW-02 exact deltas (§4).
- **Dependencies:** OD-01/OD-02/OD-06 (approved 2026-12-07).
- **Risks:** low; presentation-only; i18n completeness must be re-checked.
- **Approvals:** go-ahead for this phase only (scope already approved).

### Phase P2 — Hero & navigation package-first (approval required)
- **Files:** `templates/core/home.html` (Hero form + title/copy), `templates/base.html` (nav order + footer link), `apps/core/views.py::home` (drop unused `featured_hotels`), `static/css/atlas.css` (only if field layout changes), i18n.
- **Preserve:** `templates/core/_hero_bg.html` artwork; all existing routes.
- **Improve:** package discovery entry point, package-first IA.
- **Dependencies:** P0 approval (§9 item 1).
- **Risks:** medium (SEO/title changes, translation coverage, visual regression).
- **Approvals:** §9 item 1.

### Phase P3 — Unified search accommodation grouping (approval required)
- **Files:** `apps/core/search.py` (`unified_hotels`, `autocomplete_suggestions`), `apps/core/views.py::unified_search`, `templates/core/search.html`.
- **Preserve:** hotel catalogue endpoints and `/hotels/` URLs (A-06-8 preservation).
- **Improve:** hotel matches grouped under packages; links to packages using that hotel.
- **Dependencies:** P0, A-06-8 implementation authorization.
- **Risks:** medium (query shape, pagination, empty-state UX).
- **Approvals:** §9 item 2.

### Phase P4 — Package-first My Trips (approval required)
- **Files:** `apps/bookings/views.py::my_bookings`, `templates/bookings/my_bookings.html`, `apps/bookings/models.py` (read-only presentation; no schema change).
- **Preserve:** all booking rows, voucher/invoice/payment rules, standalone hotel records.
- **Improve:** package-first grouping with status timeline; hotel stays separate.
- **Dependencies:** A-06-15.
- **Risks:** medium (mixed legacy data, agency vs retail views).
- **Approvals:** §9 item 7.

### Phase P5 — Package accommodation discovery WP (separate, G2 not submitted)
- **Files:** `docs/WP06_2A_*` (already drafted), future implementation across `apps/packages/`, `apps/hotels/` (read-only component data), `templates/packages/`.
- **Preserve:** `/hotels/` pages and standalone booking workflows (A-06-8).
- **Improve:** filter/compare hotel components inside published packages; no standalone hotel booking CTA as primary discovery.
- **Dependencies:** A-06-2 (map provider) if map view retained; A-06-3 (reviews) for WP06.2b.
- **Risks:** high (scope creep into hotel product); must not re-introduce standalone booking.
- **Approvals:** separate G2 gate; not authorized by this phase.

### Phase P6 — Date/traveller package discovery (separate WP)
- **Files:** `apps/packages/views.py::package_list`, `apps/packages/services.py`, `templates/packages/list.html`.
- **Preserve:** fixed party profile per version (A-06-9); no package variants without new models/approval.
- **Improve:** destination + date/month + adults/children/rooms inputs.
- **Dependencies:** A-06-9 technical investigation.
- **Risks:** medium (eligibility logic, performance, edge cases).
- **Approvals:** §9 item 6.

### Phase P7 — Content/CMS and reviews (separate WPs)
- **Files:** `apps/cms/`, `apps/reviews/`, `templates/`, destination templates.
- **Preserve:** existing component and booking models.
- **Improve:** travel guides, reviews for packages and accommodation components.
- **Dependencies:** A-06-3, A-06-4.
- **Risks:** medium.
- **Approvals:** A-06-3/A-06-4.

### Phase P8 — Commercial policy implementation (separate authorization)
- **Files:** `apps/pricing/`, `apps/packages/`, admin, tests.
- **Improve:** SW-08 (B2B net pricing, A-06-17), SW-13 (departure year/price book, A-06-16).
- **Dependencies:** owner authorization; SW-13a already fixed.
- **Risks:** high (commercial correctness).
- **Approvals:** explicit implementation authorization.

### Explicitly not in any phase
- No live flight search/booking or airline integration.
- No standalone hotel search/booking expansion.
- No new hotel supplier/channel integration.
- No schema changes, no deletion of modules, no pricing/booking policy changes beyond approved WPs, no production deployment.

---

## 15. Deliverable Checklist

| Deliverable | Status | Location |
|---|---|---|
| 1. Product Scope Alignment Report | Complete | `reports/PRODUCT_SCOPE_ALIGNMENT/PRODUCT_SCOPE_ALIGNMENT_REPORT.md` |
| 2. Current vs Target Feature Matrix | Complete | §10 |
| 3. Homepage and Navigation Proposal | Complete | §5 and §12 |
| 4. Hero Search Replacement Proposal | Complete | §6 and §13 |
| 5. Prioritized Implementation Roadmap | Complete | §14 |
| 6. Git branch, HEAD commit and worktree status | Complete | §8 |

---

## 16. Git State (final)

| Item | Value |
|---|---|
| Branch | `freebuff/ece2a8e4f2c60ec51861a15a` |
| HEAD (before this phase's commit) | `d52f64c` |
| After recording this report | new commit, report + audit evidence only |
| Worktree | clean apart from untracked `DELIVERY/*.zip` and `DELIVERY/SHA256SUMS_R2_*.txt` |
| Destructive operations | none |

No code, template, model, API, schema, pricing, booking or payment change was made in this phase.
