# Product Requirements Document (PRD)

**Project:** Atlas — International Travel Package Marketplace
**Codename:** Atlas
**Document ID:** PRD-001
**Phase:** 00 — Planning & Architecture
**Status:** Approved for Phase 01 planning (see `ROADMAP.md` §13)
**Version:** 1.1
**Owners:** Product Manager, Senior Software Architect
**Revision:** 1.1 — incorporates approved decisions BD-01 (hotel inventory and standalone hotel booking) and BD-02 (hybrid package costing)
**Last updated:** 2026-11-27

---

## 1. Purpose of this document

This PRD defines *what* Atlas must do, for whom, and how success is measured. It is the
authoritative source for scope. Technical realization is specified in `ARCHITECTURE.md`,
`DATABASE_DESIGN.md`, `PACKAGE_ENGINE.md`, `BOOKING_WORKFLOW.md` and `API_CONTRACTS.md`.

Phase 00 is planning only. Nothing in this document authorizes implementation. Phase 01
begins only after explicit written approval (see `ROADMAP.md` §13).

---

## 2. Product vision

**Vision.** Atlas is a curated marketplace where travellers from Bangladesh and abroad can
discover international destinations, compare structured travel packages built from real
inventory (hotels, meals, transport, guides, activities), and book them either instantly or
through a human-assisted quote — while travel agencies get a first-class B2B channel with
their own pricing, commissions and ledger.

**One-sentence positioning.** A destination-first travel discovery and package-commerce
platform with a rigorous inventory and pricing engine underneath, serving both retail
travellers and B2B travel agencies.

**What "inspired by Tripoto" means here.** The *experience pattern* — destination-led
discovery, editorial travel content, itinerary-rich package pages, community reviews and
galleries. It explicitly does **not** mean copying Tripoto's code, copy, photography,
branding, layout files, or design assets. All visual design is original, specified in
`UI_UX_SPECIFICATION.md`.

**What Atlas is not.** Not an OTA metasearch engine, not a GDS/aggregator integration
project, not a flight-ticketing system of record, and not a microservice platform.

---

## 3. Market and business model

| Dimension | Decision |
|---|---|
| Primary market | Bangladesh (BDT, Bengali) |
| Secondary market | International / South Asia / Middle East outbound (USD, English) |
| Customer segments | B2C retail travellers; B2B travel agencies and corporate travel desks |
| Revenue model | Package margin, B2B commission on agency sales, service fees, optional add-on markup, cancellation/retention fees |
| Transaction modes | (a) Instant Booking with online payment; (b) Request a Quote → custom offer → payment |
| Catalogue model | Curated, admin-built packages over a shared reusable inventory pool |
| Fulfilment | Human-assisted operations (Atlas ops team + suppliers), platform is system of record |

### 3.1 Commercial constraints that shape the product

1. **Supplier integrations do not exist yet.** No hotel API, no flight API, no DMC feed is
   contracted. All inventory is entered and maintained by Atlas staff. Any future supplier
   API is an additive adapter, never a Phase 01–03 dependency. (See `DECISIONS.md` ADR-014.)
2. **Payments in Bangladesh are gateway- and manual-verification-heavy.** bKash/Nagad/card
   flows plus bank-transfer proof uploads must both be first-class. An unverified payment
   must never produce a paid booking (`BOOKING_WORKFLOW.md` §7).
3. **Agencies negotiate.** B2B prices are frequently not list price minus a fixed
   percentage; per-agency overrides and per-package overrides must be expressible.
4. **Margins are thin and auditable.** Every booked price must be reproducible months
   later even after the package has been edited (price snapshots, `PACKAGE_ENGINE.md` §8).

---

## 4. Personas

### P1 — Retail traveller, Bangladesh (primary B2C)
Age 25–45, books 1–3 international trips/year, price-sensitive but values trust and clear
inclusions, browses on mobile (≈75% of sessions), pays via bKash/card, prefers Bengali copy
but accepts English. **Jobs:** find a destination I can afford; understand exactly what is
included; know the total price for 2 adults + 1 child before I commit; get a confirmation I
can show at the airport.

### P2 — International / expatriate traveller (secondary B2C)
Comfortable in English, pays by card in USD, compares 3–5 operators, cares about hotel
category, cancellation policy and verified reviews.

### P3 — Travel agency operator (primary B2B)
Runs a small agency in Dhaka or Chattogram, resells Atlas packages to their own clients,
needs net rates, a per-agency price list, booking on behalf of a client, invoices and a
running ledger. **Jobs:** get my net rate instantly; book without calling; see what I owe.

### P4 — Atlas operations staff (internal)
Seven staff roles (`ROLES_PERMISSIONS.md`): builds inventory and packages, prices them,
handles quotes and bookings, verifies payments, issues refunds, publishes content.

### P5 — Content editor / marketer (internal)
Writes destination guides and blog content in English and Bengali, manages SEO metadata,
banners and landing pages.

### P6 — Finance (internal)
Reconciles payments, approves refunds, monitors agency ledger and receivables, exports
reports.

---

## 5. Core user journeys

### J1 — Instant booking (B2C, happy path)
Discover destination → browse packages → filter → open package detail → read day-wise
itinerary, inclusions, hotel and meal detail → pick departure date → set travellers
(adults/children/infants) → see live price breakdown → add optional add-ons → enter
traveller details → apply coupon → choose payment method → pay → receive confirmation +
invoice + voucher. Full state machine in `BOOKING_WORKFLOW.md` §3.

### J2 — Request a quote (B2C or B2B, non-standard trip)
Submit quote request (destination, dates, pax, budget, requirements) → ops reviews →
custom offer with validity window → customer accepts or negotiates → pay → confirmed
booking. Full state machine in `BOOKING_WORKFLOW.md` §4.

### J3 — B2B resale
Agency registers → KYC upload → admin approves → agency sees net rates → agency creates a
booking for its own client → agency ledger accrues charge → agency settles → commission
statement generated. See `BUSINESS_RULES.md` §7.

### J4 — Catalogue operations
Inventory manager creates hotel/room/meal/transport/activity → package manager composes a
package version → pricing manager sets price book → reviewer publishes version → package
appears on site → any later edit creates a new version, never mutating booked history.

### J5 — Content publishing
Content manager writes a destination guide in EN and BN, attaches gallery, sets SEO fields,
schedules publication, and the page appears in the localized sitemap with correct hreflang.

### J6 — Booking exception handling
Payment under review → finance verifies or rejects → booking confirms or expires →
cancellation requested → policy computed penalty → refund approved → refund processed →
ledger and invoice updated.

---

### J7 — Standalone hotel booking (BD-01)

A family searches hotels in Bangkok for 14–18 March, two adults and one child, one room.
They compare room types and meal plans, see a per-night breakdown, book instantly, pay by card,
and receive a voucher. Ten days later they cancel; the property's policy charges two nights and
the refund is issued to the original card.

Agency variant: an agency books the same stay for its client at its net rate, from the partner
portal, and the booking appears in the agency's ledger and statements.

---

## 6. Functional requirements

Priority uses MoSCoW. **M** = must for GA, **S** = should, **C** = could, **W** = won't (this
release). Every requirement is traceable to a module in `ARCHITECTURE.md` §6.

### 6.1 Geography & discovery

| ID | Requirement | Priority |
|---|---|---|
| FR-GEO-01 | Manage Countries with ISO codes, default currency, timezone, hero media, activation state | M |
| FR-GEO-02 | Manage Regions/Divisions/States and Cities under a country | M |
| FR-GEO-03 | Manage Destinations (marketing entity) with slug, description, coordinates, best season, SEO fields | M |
| FR-GEO-04 | Manage Attractions with type, entry fee, duration, opening hours, coordinates | M |
| FR-GEO-05 | Public country, destination and attraction pages, localized, SEO-complete | M |
| FR-GEO-06 | Destination hierarchy used for filtering packages by country/region/city/destination | M |
| FR-GEO-07 | Geo radius / "near me" search | C |

### 6.2 Inventory

| ID | Requirement | Priority |
|---|---|---|
| FR-INV-01 | Manage Suppliers (hotel, restaurant, transport, activity, guide, DMC) with status and contract reference | M |
| FR-INV-02 | Manage Hotels with star rating, amenities, policies, coordinates, media, status | M |
| FR-INV-03 | Manage RoomTypes with occupancy limits, bed type, size | M |
| FR-INV-04 | Manage RoomRates (nightly) per room type × meal plan × season × occupancy | M |
| FR-INV-05 | Manage MealPlans (RO/BB/HB/FB/AI) with included meal flags | M |
| FR-INV-06 | Manage Restaurants and MealPackages covering breakfast/lunch/dinner/full-board | M |
| FR-INV-07 | Manage Transport options (flight/bus/train/coach/car/ferry/private transfer) with price basis per person or per vehicle | M |
| FR-INV-08 | Manage Transfers (airport/intercity/hotel) with vehicle class and max pax | M |
| FR-INV-09 | Manage Guides with languages, specializations, day rate, destination coverage | M |
| FR-INV-10 | Manage Activities/experiences with category, duration, difficulty, age limits, price basis, safety notes | M |
| FR-INV-11 | Manage ActivitySchedules (dated slots) with capacity and price override | M |
| FR-INV-12 | Every inventory item is reusable across unlimited packages | M |
| FR-INV-13 | Inventory usage report: which packages reference an item, blocking safe deletion | M |
| FR-INV-14 | Supplier rate sheet import (CSV) with validation preview | S |
| FR-INV-15 | Manage property-level HotelFacilities separately from room-level Amenities | M |
| FR-INV-16 | Room capacity model: base and max adults/children/infants, max occupancy, extra beds | M |
| FR-INV-17 | Per-night room inventory ledger with total, blocked, held and sold rooms per room type per date | M |
| FR-INV-18 | Block rooms for maintenance or stop-sell, with reason and release | M |
| FR-INV-19 | Room allotments for package departures and agency blocks, with automatic release at T−N days | M |
| FR-INV-20 | Hotel-specific cancellation policies resolved from rate → room type → hotel | M |
| FR-INV-21 | Room availability calendar in admin with drill-down to consuming reservations | M |
| FR-INV-22 | Nightly reconciliation of room counters with alerting before any repair | M |

### 6.2.1 Standalone hotel booking (BD-01)

Hotels are sold **both** inside packages and on their own. The inventory is shared; only the
selling surface differs.

| ID | Requirement | Priority |
|---|---|---|
| FR-HTL-01 | Search hotels by destination and check-in/check-out dates | M |
| FR-HTL-02 | Specify adults, children (with ages) and room count in search | M |
| FR-HTL-03 | View available room types with capacity, bed type, size and amenities | M |
| FR-HTL-04 | View nightly pricing per room type and meal plan, itemized per night | M |
| FR-HTL-05 | Select meal plan (`RO`/`BB`/`HB`/`FB`/`AI`) as a rate variant | M |
| FR-HTL-06 | Instant hotel booking with a room hold and expiry | M |
| FR-HTL-07 | Submit a quote request for a hotel stay | M |
| FR-HTL-08 | Cancel a hotel booking under the property's policy, with penalty and refund computed | M |
| FR-HTL-09 | Hotel booking confirmation, voucher and invoice | M |
| FR-HTL-10 | B2B agencies can create and manage hotel bookings for their own customers | M |
| FR-HTL-11 | Prevent double-booking across package and standalone channels with transactional controls | M |
| FR-HTL-12 | Distinguish hotel and package bookings while sharing payment, invoice and refund code | M |
| FR-HTL-13 | Check-in and check-out lifecycle states, including no-show | M |
| FR-HTL-14 | Extra bed and child-policy pricing per property | M |
| FR-HTL-15 | Hotel reviews and rating aggregation, linked to completed stays | S |
| FR-HTL-16 | Multi-room booking (several rooms, same or different room types) in one checkout | M |

### 6.3 Package engine

| ID | Requirement | Priority |
|---|---|---|
| FR-PKG-01 | Compose a package from multiple destinations, hotels, rooms, meal plans, transport, guides and activities | M |
| FR-PKG-02 | Day-wise itinerary with per-day accommodation, meals, activities, transport and notes | M |
| FR-PKG-03 | Included and excluded services as ordered term lists | M |
| FR-PKG-04 | Optional add-ons priced per person / per booking / per unit | M |
| FR-PKG-05 | Adult, child and infant pricing with age bands | M |
| FR-PKG-06 | Seasonal pricing with date-range seasons and priority resolution | M |
| FR-PKG-07 | Multi-currency price books with explicit FX snapshot at booking | M |
| FR-PKG-08 | Departure-date availability with capacity, cutoff and min-pax rules | M |
| FR-PKG-09 | Immutable package versions; published versions never mutate | M |
| FR-PKG-10 | Package duplication/cloning for fast catalogue growth | M |
| FR-PKG-11 | Package variants (e.g. Standard/Deluxe) differing in hotel/room/meal | S |
| FR-PKG-12 | Combination/bundle packages referencing other packages | S |
| FR-PKG-13 | Public package detail page with itinerary, gallery, reviews, price widget | M |
| FR-PKG-14 | Compare up to 3 packages | C |

### 6.4 Pricing & finance

| ID | Requirement | Priority |
|---|---|---|
| FR-PRC-01 | Deterministic pricing engine: inputs → itemized breakdown, reproducible from a snapshot | M |
| FR-PRC-02 | Cost, margin, tax and commission tracked separately per price line | M |
| FR-PRC-03 | Tax rules per country with inclusive/exclusive handling | M |
| FR-PRC-04 | Coupons: percent/fixed, min spend, caps, usage and per-user limits, scoping | M |
| FR-PRC-05 | Cancellation policies versioned with the package version | M |
| FR-PRC-06 | Invoices with sequential numbering per fiscal year, PDF output | M |
| FR-PRC-07 | Refunds with approval workflow and gateway reconciliation | M |
| FR-PRC-08 | Finance ledger for bookings and agency receivables | M |
| FR-PRC-09 | Payment provider abstraction with manual bank-transfer verification | M |
| FR-PRC-10 | Multi-currency display with rate disclosure to the customer | M |
| FR-PRC-11 | Promotional price rules (date-scoped, market-scoped) | S |
| FR-PRC-12 | Automatic cost aggregation from hotel/room rates, meals, transport, activities, guides, supplier services, taxes and fees | M |
| FR-PRC-13 | Component-wise cost breakdown visible to authorized staff | M |
| FR-PRC-14 | Authorized override of an individual component cost, with a mandatory reason | M |
| FR-PRC-15 | Authorized override of the total package cost | M |
| FR-PRC-16 | Markup or profit-margin setting that derives the selling price | M |
| FR-PRC-17 | B2C selling price and B2B pricing rules configured per version | M |
| FR-PRC-18 | Seasonal cost and price adjustments with per-night resolution for hotels | M |
| FR-PRC-19 | Expected gross profit and margin shown in the pricing workspace, and frozen on each sale | M |
| FR-PRC-20 | Complete override audit: previous value, new value, actor, timestamp and reason | M |

### 6.5 Booking & quotes

| ID | Requirement | Priority |
|---|---|---|
| FR-BKG-01 | Instant booking end-to-end with availability hold and expiry | M |
| FR-BKG-02 | Request-a-quote end-to-end with revisioned offers and validity windows | M |
| FR-BKG-03 | Traveller records per booking with passport data stored encrypted | M |
| FR-BKG-04 | Explicit status machine with audited transitions | M |
| FR-BKG-05 | Inventory locking and oversell prevention under concurrency | M |
| FR-BKG-06 | Booking cancellation with policy-computed penalty | M |
| FR-BKG-07 | Booking documents: invoice, voucher, and later tickets | M |
| FR-BKG-08 | Customer dashboard: bookings, documents, traveller profiles, reviews | M |
| FR-BKG-09 | Automated expiry of unpaid bookings and stale quotes | M |
| FR-BKG-10 | Reschedule/date-change workflow | S |
| FR-BKG-11 | Partial payment / instalments | C |
| FR-BKG-12 | Group booking (10+ pax) with dedicated review path | S |

### 6.6 B2B

| ID | Requirement | Priority |
|---|---|---|
| FR-B2B-01 | Agency self-registration with KYC document upload and admin approval | M |
| FR-B2B-02 | Agency members with OWNER/MANAGER/AGENT/FINANCE roles and granular permissions | M |
| FR-B2B-03 | Agency-specific price lists: commission, percent markup, fixed markup, absolute override | M |
| FR-B2B-04 | Partner customer records isolated per agency | M |
| FR-B2B-05 | Partner bookings visible only to owning agency | M |
| FR-B2B-06 | Partner quote requests and offers | M |
| FR-B2B-07 | Agency ledger with running balance, statements and credit limit | M |
| FR-B2B-08 | Partner dashboard and reporting (volume, margin, outstanding) | M |
| FR-B2B-09 | Strict cross-agency data isolation enforced server-side | M |
| FR-B2B-10 | Agency sub-agents and per-agent booking caps | C |

### 6.7 CMS, content & community

| ID | Requirement | Priority |
|---|---|---|
| FR-CMS-01 | Static/marketing pages with rich text and template selection | M |
| FR-CMS-02 | Travel blog with categories, tags, author, scheduling | M |
| FR-CMS-03 | Galleries for destinations, packages and posts | M |
| FR-CMS-04 | FAQ blocks scoped by destination/package/global | M |
| FR-CMS-05 | Navigation menus and banners managed in admin | M |
| FR-CMS-06 | Site settings singleton (brand, contact, currency defaults, analytics IDs) | M |
| FR-CMS-07 | Reviews with verified-purchase flag, moderation and staff response | M |
| FR-CMS-08 | Contact/enquiry capture routed to ops | M |
| FR-CMS-09 | Newsletter subscribers with double opt-in | C |
| FR-CMS-10 | 301 redirect manager for SEO migrations | S |

### 6.8 Localization

| ID | Requirement | Priority |
|---|---|---|
| FR-I18N-01 | English (default) and Bengali content for all public-facing entities | M |
| FR-I18N-02 | Language switcher preserving current page context | M |
| FR-I18N-03 | Localized URL prefixes (`/en/`, `/bn/`) with hreflang and localized sitemaps | M |
| FR-I18N-04 | Bengali number/date formatting and Bengali numerals where configured | S |
| FR-I18N-05 | Per-country default display currency with manual override | M |
| FR-I18N-06 | Timezone-correct storage (UTC) and display (destination/customer TZ) | M |
| FR-I18N-07 | Email/SMS templates per language | M |
| FR-I18N-08 | RTL support | W |

### 6.9 Notifications, analytics, operations

| ID | Requirement | Priority |
|---|---|---|
| FR-NOT-01 | Transactional email for every booking/quote/payment state change | M |
| FR-NOT-02 | SMS/WhatsApp channel abstraction (provider-agnostic, deferred wiring) | S |
| FR-NOT-03 | In-app notification centre for staff and partners | S |
| FR-ANL-01 | Funnel and revenue dashboards for staff | M |
| FR-ANL-02 | Search-term and zero-result logging to steer catalogue decisions | M |
| FR-ANL-03 | CSV/XLSX exports of bookings, payments, ledger, inventory | M |
| FR-ANL-04 | Scheduled report emails | C |
| FR-OPS-01 | Full audit trail of admin and financial actions | M |
| FR-OPS-02 | Bulk actions in admin (publish, archive, price adjust, status transitions) | M |
| FR-OPS-03 | Import/export for geography, inventory and price books | M |
| FR-OPS-04 | System health/status page for staff | C |

---

## 7. Non-functional requirements

| ID | Requirement | Target |
|---|---|---|
| NFR-PERF-01 | Server response (cached page, p95) | ≤ 300 ms |
| NFR-PERF-02 | Server response (package detail, uncached, p95) | ≤ 700 ms |
| NFR-PERF-03 | Search/filter query (p95) | ≤ 400 ms at 5,000 packages |
| NFR-PERF-04 | Largest Contentful Paint (mobile, 4G) | ≤ 2.5 s |
| NFR-PERF-05 | Initial JS payload per public page | ≤ 180 KB gzipped |
| NFR-PERF-06 | Concurrent checkout attempts supported without oversell | 200/min |
| NFR-SCAL-01 | Packages supported at launch / year 1 | 500 / 5,000 |
| NFR-SCAL-02 | Bookings per day at launch / year 1 | 100 / 1,000 |
| NFR-SCAL-03 | Inventory rows (hotels, rooms, rates, activities) | 250k |
| NFR-AVAIL-01 | Public site availability (monthly) | 99.5% |
| NFR-SEC-01 | All traffic over TLS; HSTS enabled | 100% |
| NFR-SEC-02 | Payment confirmation requires verified evidence | 100% of bookings |
| NFR-SEC-03 | Financial mutation audit coverage | 100% |
| NFR-SEC-04 | Cross-agency data leakage incidents | 0 |
| NFR-A11Y-01 | WCAG conformance for public and customer flows | 2.1 AA |
| NFR-I18N-01 | No hard-coded user-facing English strings in templates | 100% |
| NFR-MAINT-01 | Test coverage overall / pricing+booking+payments | ≥ 80% / ≥ 95% |
| NFR-MAINT-02 | No business logic in views, templates, or admin classes | enforced by review |
| NFR-DATA-01 | Booked price reproducible from snapshot alone | 100% |
| NFR-DATA-02 | Backup RPO / RTO | 15 min / 4 h |

---

## 8. Success metrics

| Metric | Definition | Target (12 months post-GA) |
|---|---|---|
| Package detail → checkout start | Intent rate | ≥ 8% |
| Checkout completion | Paid bookings / checkout starts | ≥ 55% |
| Quote-to-booking conversion | Accepted quotes / submitted requests | ≥ 30% |
| B2B share of revenue | Agency bookings GMV share | ≥ 25% |
| Average booking value | GMV / confirmed bookings | growth QoQ |
| Cancellation rate | Cancelled / confirmed | ≤ 12% |
| Payment verification lag | Median time to verified | ≤ 30 min |
| Zero-result search rate | Searches with 0 results | ≤ 10% |
| Repeat customer rate | Customers with ≥2 bookings | ≥ 20% |
| Support tickets per 100 bookings | Contact rate | ≤ 15 |

---

## 9. Scope boundaries

**In scope for GA.** Everything marked M in §6, in EN and BN, for B2C and B2B, on MySQL 8.0
with the approved stack.

**Confirmed by BD-01.** Standalone hotel booking is in scope at GA, not a later phase. Hotels
and rooms are one shared inventory used by both package departures and standalone bookings.

**Confirmed by BD-02.** Package cost is calculated automatically from components and may be
adjusted by authorized staff, with full override audit. Internal cost and margin are never
exposed to customers or agencies.

**Explicitly out of scope (W).**
- Flight/hotel supplier API integrations and real-time availability from third parties.
- Visa application processing as a workflow (visa *assistance* can be an add-on line item).
- Native mobile apps (responsive web only; the API exists for a future client).
- Microservices, event streaming platforms, Kubernetes, multi-region active-active.
- Automated dynamic-pricing/ML revenue management.
- Loyalty points programme, wallet, gift cards.
- Channel manager / OTA distribution (Booking.com, Agoda syndication).
- Accounting-system integration (export files only).
- Live chat; a WhatsApp deep-link is acceptable.

---

## 10. Assumptions

| ID | Assumption | If wrong |
|---|---|---|
| A-01 | Atlas staff, not suppliers, maintain all inventory | Supplier adapters become a Phase 07+ workstream |
| A-02 | One company entity, one fiscal year calendar (July–June, BD) | Invoice numbering and reports need multi-entity support |
| A-03 | Payments are confirmed by gateway webhook **or** finance verification of proof | Checkout must add more manual states |
| A-04 | Single primary deployment region; read replicas are enough for year 1 | Sharding/partitioning pulled forward |
| A-05 | Bengali content is human-authored, not machine-translated at runtime | Add a translation pipeline |
| A-06 | Agencies are pre-approved businesses, not consumers | KYC and credit-limit flows simplify |
| A-07 | Taxes are set manually per country; no tax-engine integration | Tax service adapter required |
| A-08 | 2 languages at GA; a third language is additive | URL/i18n design already supports it |
| A-09 | Package departures are scheduled batches, while hotel rooms are sold per night | Departures and rooms need separate capacity semantics — they do, and both are modelled (`PACKAGE_ENGINE.md` §9.5) |

Assumptions are revisited at the end of each phase; changes are recorded in `DECISIONS.md`.

---

## 11. Dependencies and external integrations (planned, not contracted)

| Integration | Purpose | Phase | Notes |
|---|---|---|---|
| Payment gateway (local, e.g. bKash/card acquirer) | Instant payment | 05 | Provider-agnostic adapter; no live credentials in Phase 00 |
| Bank transfer + proof upload | Manual payment | 05 | Always available fallback |
| Transactional email (SMTP/API) | Notifications | 03 | Configurable backend |
| SMS/WhatsApp provider | OTP and alerts | 06 | Abstraction only until contracted |
| Object storage / CDN | Media | 02 | Local disk in dev, S3-compatible in prod |
| Error tracking (Sentry-compatible) | Observability | 02 | Optional DSN |
| Maps tiles | Destination maps | 04 | Must not hard-depend on a paid key for dev |

**Rule.** No integration is implemented before its adapter interface and failure mode are
documented. No supplier API is assumed to exist.

---

## 12. Glossary

| Term | Meaning |
|---|---|
| **Package** | Sellable product: a versioned composition of inventory across days |
| **PackageVersion** | Immutable published snapshot of a package's composition and pricing links |
| **Inventory item** | Reusable bookable resource: hotel, room type, meal plan, transport, transfer, guide, activity |
| **Price book** | Currency- and market-scoped set of prices for a package version |
| **Price snapshot** | Frozen, itemized price breakdown stored on a booking or quote |
| **Departure** | A dated instance of a package with capacity (a `PackageAvailability` row) |
| **Hold** | Temporary capacity reservation during checkout, with expiry |
| **Net rate** | Price to an agency before its own markup |
| **Commission** | Atlas's share of an agency sale |
| **Markup** | Agency's addition on top of net rate |
| **Verified payment** | Payment with confirmed gateway signature or finance-approved proof |
| **Quote** | A priced, time-limited offer produced in response to a quote request |
| **Room inventory** | Per-night ledger of total, blocked, held and sold rooms for one room type |
| **Room reservation** | The record that holds or consumes specific rooms for specific nights, for any channel |
| **Allotment** | A contracted block of rooms pre-held for a package departure or an agency |
| **Cost sheet** | The approved component-level cost of one package version |
| **Markup** | The addition on cost that produces the selling price |
| **Margin** | `(net revenue − final cost) / net revenue`, measured before tax |

---

## 13. Traceability

Each functional requirement maps to:

- **Module** → `ARCHITECTURE.md` §6 (Django app)
- **Data** → `DATABASE_DESIGN.md` (table)
- **Rules** → `BUSINESS_RULES.md` (rule ID)
- **Workflow** → `BOOKING_WORKFLOW.md` / `PACKAGE_ENGINE.md`
- **Permissions** → `ROLES_PERMISSIONS.md`
- **UI** → `UI_UX_SPECIFICATION.md`
- **API** → `API_CONTRACTS.md`
- **Phase** → `ROADMAP.md`

The full requirement-to-module matrix is in `ARCHITECTURE.md` §11.
