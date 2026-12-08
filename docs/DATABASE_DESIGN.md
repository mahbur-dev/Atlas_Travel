# Database Design

**Project:** Atlas — International Travel Package Marketplace
**Document ID:** DB-001
**Engine:** MySQL 8.0 (InnoDB), Django ORM
**Phase:** 00 — Planning & Architecture
**Status:** Approved for Phase 01 planning
**Version:** 1.1
**Last updated:** 2026-11-27
**Revision:** 1.1 — adds BD-01 (shared hotel/room inventory) and BD-02 (hybrid costing); see `CHANGELOG.md`
**Related:** `ARCHITECTURE.md`, `PACKAGE_ENGINE.md`, `BOOKING_WORKFLOW.md`, `BUSINESS_RULES.md`

---

## 1. Conventions

### 1.1 Server and schema

| Setting | Value |
|---|---|
| Engine | MySQL 8.0, InnoDB |
| Charset / collation | `utf8mb4` / `utf8mb4_0900_ai_ci` |
| Transaction isolation | `READ-COMMITTED` |
| `sql_mode` | `STRICT_TRANS_TABLES,NO_ZERO_DATE,NO_ZERO_IN_DATE,ERROR_FOR_DIVISION_BY_ZERO` |
| Timezone | `UTC` at connection level; `USE_TZ=True` in Django |
| Table prefix | none (Django default `app_model`) |

`READ-COMMITTED` (not the MySQL default `REPEATABLE-READ`) is chosen deliberately: booking
flows rely on `SELECT ... FOR UPDATE` and on reading the latest committed capacity. With
`REPEATABLE-READ`, gap locks and stale snapshots make oversell reasoning harder.

### 1.2 Keys and identifiers

| Concern | Rule |
|---|---|
| Primary key | `BigAutoField` (implicit `id`), never exposed in public URLs |
| Public identifier | `public_id = UUIDField(default=uuid4, unique=True, editable=False)` on `Package`, `Booking`, `QuoteRequest`, `Quote`, `Agency`, `CustomerProfile` |
| Business number | Human-readable, sequential, unique: `Booking.booking_no` (`ATL-B-2026-000123`), `Invoice.invoice_no`, `Quote.reference`, `Agency.code` |
| Slug | `SlugField`, unique, canonical English. Localized override `slug_bn` unique where not null |
| Natural keys | `Country.iso2`, `Currency.code`, `MealPlan.code`, `Coupon.code` |

Business numbers are generated **inside the creating transaction** from a
`SequenceCounter` row locked with `select_for_update()`. Gaps are acceptable; reuse is not.

### 1.3 Timestamps, soft delete, versioning

| Base model | Fields | Applied to |
|---|---|---|
| `TimeStampedModel` | `created_at`, `updated_at` | everything |
| `AuditableModel` | `created_by`, `updated_by` (FK `accounts.User`, `SET_NULL`) | all admin-managed tables |
| `SoftDeleteModel` | `is_deleted`, `deleted_at`, `deleted_by` | catalogue and CMS tables only |
| `PublishableModel` | `status`, `published_at`, `published_by` | packages, CMS |
| `UUIDModel` | `public_id` | externally referenced aggregates |

**Soft delete rules.** Soft delete is allowed only on `geography`, `inventory`, `packages`
(draft), `cms`, `reviews`. It is **forbidden** on `bookings`, `quotes`, `payments`,
`invoices`, `ledger`, `audit`. Because MySQL has no partial unique indexes, a soft-deleted
row's unique columns are rewritten on delete: `slug → "{slug}--del-{id}"`,
`code → "{code}--del-{id}"`. This preserves auditability while freeing the identifier.

**No hard deletes** on anything referenced by a financial row. `on_delete=PROTECT` enforces
this at the database level, not just in code.

### 1.4 Money, currency, percentages

| Concept | Column definition | Rule |
|---|---|---|
| Money amount | `DecimalField(max_digits=14, decimal_places=2)` | 999,999,999,999.99 max — sufficient for BDT group bookings |
| Currency code | `CharField(max_length=3)` + FK to `pricing.Currency` where practical | ISO 4217, uppercase |
| FX rate | `DecimalField(max_digits=20, decimal_places=10)` | 10 dp storage, 6 dp display |
| Percentage | `DecimalField(max_digits=7, decimal_places=4)` | e.g. `12.5000` = 12.5% |
| Quantity | `PositiveSmallIntegerField` | pax counts, nights, rooms |
| Sort order | `PositiveSmallIntegerField` | itinerary and term ordering |

**Invariants enforced by CHECK constraints** (MySQL 8.0 supports them):

```sql
CHECK (total_amount >= 0)
CHECK (amount_paid >= 0)
-- `amount_paid <= total_amount` was WITHDRAWN in Rev 1.2 (§5): money received is recorded
-- on Payment and applied through PaymentAllocation, so a payment may legitimately exceed
-- the booking total (overpayment → refund). Replaced by
--   ck_booking_version_consistency  (Rev 1.2 §4.3)
--   CHECK (inventory_hold_id IS NOT NULL OR status = 'DRAFT')
CHECK (capacity >= 0)
CHECK (booked_count >= 0)
CHECK (held_count >= 0)
CHECK (booked_count + held_count <= capacity)
CHECK (checkout_date > checkin_date)
CHECK (valid_to >= valid_from)
CHECK (return_date >= departure_date)
CHECK (adults >= 1)
CHECK (child_age_max > child_age_min)
```

Amounts are never negative; refunds and adjustments are separate positive rows with a
direction field. This keeps every ledger sum meaningful.

### 1.5 Enum strategy

All enums are `models.TextChoices` in each app's `choices.py`, stored as `CharField`.
Rationale: readable in SQL, no migration for a new value, no join. `db_index=True` only where
filtered (status fields). Adding a value is a code change + migration-free deploy.

### 1.6 JSON usage policy

JSON columns are used **only** for:

- `PriceSnapshot.breakdown` — frozen, immutable, read-only display data.
- `AuditEvent.before/after` — before/after field maps.
- `WebhookEvent.payload`, `PaymentAttempt.request/response` — provider payloads.
- `AnalyticsEvent.properties` — free-form event data.
- `SiteSetting` values, `FeatureFlag` config.

JSON is **never** used for anything queried, joined, summed, or used in a filter. Financial
reporting reads real columns.

---

## 2. Domain map

```mermaid
erDiagram
    GEOGRAPHY ||--o{ INVENTORY : "situates"
    INVENTORY ||--o{ PACKAGES : "composed into"
    PACKAGES ||--o{ PRICING : "priced by"
    PACKAGES ||--o{ AVAILABILITY : "scheduled as"
    AVAILABILITY ||--o{ BOOKINGS : "fulfils"
    AVAILABILITY ||--o{ INVENTORY : "allots rooms"
    INVENTORY ||--o{ BOOKINGS : "rooms reserved by"
    PRICING ||--o{ BOOKINGS : "snapshotted into"
    BOOKINGS ||--o{ PAYMENTS : "settled by"
    QUOTES ||--o| BOOKINGS : "converts to"
    PARTNERS ||--o{ BOOKINGS : "owns"
    PARTNERS ||--o{ PRICING : "overrides"
    CMS ||--o{ GEOGRAPHY : "describes"
    BOOKINGS ||--o{ REVIEWS : "permits"
    AUDIT ||--o{ BOOKINGS : "records"
```

### Cardinality summary (authoritative)

| Relationship | Cardinality | Mandatory side |
|---|---|---|
| Country → Region | 1 : 0..N | Region |
| Country → City | 1 : 0..N | City |
| City → Destination | 1 : 0..N | Destination |
| Destination → Attraction | 1 : 0..N | Attraction |
| Supplier → Hotel / Restaurant / Transport / Activity / Guide | 1 : 0..N | child |
| Hotel → RoomType | 1 : 1..N | RoomType |
| RoomType → RoomRate | 1 : 0..N | RoomRate |
| MealPlan → RoomRate | 1 : 0..N | RoomRate |
| Hotel → HotelFacility (via link) | 1 : 0..N | Hotel |
| RoomType → RoomInventoryDay | 1 : 1..N (one per sellable night) | RoomInventoryDay |
| RoomType → RoomInventoryBlock | 1 : 0..N | Block |
| RoomType → RoomReservation | 1 : 0..N | Reservation |
| RoomReservation → BookingRoom | 1 : 0..1 | Reservation |
| Booking → BookingRoom | 1 : 1..N (hotel bookings only) | BookingRoom |
| PackageAvailability → RoomAllotment | 1 : 0..N | Allotment |
| PackageVersion → PackageCostSheet | 1 : 1 | CostSheet |
| PackageCostSheet → PackageCostComponent | 1 : 1..N | Component |
| PackageVersion → PackagePricing | 1 : 1 | Pricing |
| PackageVersion → PricingOverrideLog | 1 : 0..N | OverrideLog |
| Package → PackageVersion | 1 : 1..N | Version |
| PackageVersion → PackageDay | 1 : 1..N | Day |
| PackageDay → PackageDayHotel | 1 : 0..N | child |
| Hotel → PackageDayHotel | 1 : 0..N | child |
| Activity → PackageDayActivity | 1 : 0..N | child |
| PackageVersion → PriceBook | 1 : 0..N | PriceBook |
| PriceBook → PriceRule | 1 : 1..N | PriceRule |
| Season → PriceRule | 1 : 0..N | PriceRule |
| PackageVersion → PackageAvailability | 1 : 0..N | Availability |
| PackageAvailability → AvailabilityHold | 1 : 0..N | Hold |
| PackageAvailability → Booking | 1 : 0..N | Booking |
| Booking → BookingTraveler | 1 : 1..N | Traveler |
| Booking → Payment | 1 : 0..N | Payment |
| Payment → Refund | 1 : 0..N | Refund |
| Booking → Invoice | 1 : 0..1 | Invoice |
| Agency → AgencyMember | 1 : 1..N | Member |
| Agency → Booking | 1 : 0..N | Booking |
| Agency → AgencyLedgerEntry | 1 : 0..N | Entry |
| QuoteRequest → Quote | 1 : 0..N | Quote |
| Quote → Booking | 1 : 0..1 | Booking |
| User → CustomerProfile | 1 : 0..1 | Profile |
| User → AgencyMember | 1 : 0..N | Member |

---

## 3. Geography module (`geography`)

### 3.1 `Country`

| Column | Type | Constraints |
|---|---|---|
| id | bigint PK | |
| iso2 | char(2) | unique, not null |
| iso3 | char(3) | unique, not null |
| name | varchar(120) | not null |
| name_bn | varchar(120) | null (translated) |
| slug | varchar(140) | unique, not null |
| slug_bn | varchar(140) | unique, null |
| default_currency | char(3) | FK `pricing.Currency` (`PROTECT`) |
| timezone | varchar(64) | not null, validated against tz database |
| description | longtext | null |
| description_bn | longtext | null |
| hero_media | bigint | FK `cms.MediaAsset` (`SET_NULL`) |
| is_active | bool | default true, indexed |
| display_order | smallint | default 0 |
| seo_title / seo_description | varchar(255) / varchar(320) | null |
| created_at / updated_at | datetime(6) | |

Indexes: `(is_active, display_order)`, `slug`, `slug_bn`.

### 3.2 `Region`

| Column | Type | Constraints |
|---|---|---|
| country_id | bigint | FK `Country` (`PROTECT`), indexed |
| name / name_bn | varchar(120) | not null |
| slug / slug_bn | varchar(140) | unique / unique-null |
| region_type | varchar(20) | `STATE`, `DIVISION`, `PROVINCE`, `EMIRATE`, `OTHER` |
| description / description_bn | text | null |
| is_active | bool | indexed |
| display_order | smallint | |

Unique: `(country_id, slug)`.

### 3.3 `City`

| Column | Type | Constraints |
|---|---|---|
| country_id | bigint | FK `Country` (`PROTECT`) |
| region_id | bigint | FK `Region` (`SET_NULL`, null) |
| name / name_bn | varchar(120) | not null |
| slug / slug_bn | varchar(140) | unique / unique-null |
| latitude / longitude | decimal(9,6) / decimal(9,6) | null |
| timezone | varchar(64) | null → inherits country |
| is_active | bool | indexed |

Unique: `(country_id, slug)`. Index: `(region_id)`.

### 3.4 `Destination`

The marketing/SEO entity that travellers browse and packages attach to.

| Column | Type | Constraints |
|---|---|---|
| country_id | bigint | FK `Country` (`PROTECT`), indexed |
| region_id | bigint | FK `Region` (`SET_NULL`) |
| city_id | bigint | FK `City` (`SET_NULL`) |
| name / name_bn | varchar(160) | not null |
| slug / slug_bn | varchar(180) | unique / unique-null |
| tagline / tagline_bn | varchar(200) | null |
| description / description_bn | longtext | null |
| latitude / longitude | decimal(9,6) | null |
| best_season_start / best_season_end | smallint (month) | 1–12, null |
| average_duration_days | smallint | null |
| hero_media_id | bigint | FK `cms.MediaAsset` (`SET_NULL`) |
| status | varchar(16) | `DRAFT`, `PUBLISHED`, `ARCHIVED`, indexed |
| is_featured | bool | indexed |
| display_order | smallint | |
| seo_title / seo_description / seo_keywords | varchar | null |
| view_count | int | default 0 (denormalized counter) |
| is_deleted | bool | indexed |

Indexes: `(status, is_featured, display_order)`, `(country_id, status)`.
Unique: `slug`, `slug_bn`.

### 3.5 `Attraction`

| Column | Type | Constraints |
|---|---|---|
| destination_id | bigint | FK `Destination` (`PROTECT`), indexed |
| name / name_bn | varchar(180) | not null |
| slug | varchar(200) | unique |
| attraction_type | varchar(24) | `NATURAL`, `HISTORICAL`, `RELIGIOUS`, `MUSEUM`, `BEACH`, `PARK`, `SHOPPING`, `ENTERTAINMENT`, `OTHER` |
| description / description_bn | text | null |
| latitude / longitude | decimal(9,6) | null |
| entry_fee | decimal(14,2) | null |
| entry_fee_currency | char(3) | null |
| opening_hours | varchar(160) | null (free text; not a scheduling system) |
| recommended_duration_minutes | smallint | null |
| is_free | bool | default false |
| hero_media_id | bigint | FK `cms.MediaAsset` (`SET_NULL`) |
| is_active | bool | indexed |
| display_order | smallint | |

### 3.6 Geography ERD

```mermaid
erDiagram
    COUNTRY ||--o{ REGION : has
    COUNTRY ||--o{ CITY : has
    REGION |o--o{ CITY : groups
    COUNTRY ||--o{ DESTINATION : has
    CITY |o--o{ DESTINATION : locates
    DESTINATION ||--o{ ATTRACTION : contains
    COUNTRY }o--|| CURRENCY : "default currency"

    COUNTRY {
        bigint id PK
        char iso2 UK
        varchar name
        varchar slug UK
        char default_currency FK
        varchar timezone
        bool is_active
    }
    DESTINATION {
        bigint id PK
        bigint country_id FK
        bigint city_id FK
        varchar name
        varchar slug UK
        varchar status
        bool is_featured
    }
    ATTRACTION {
        bigint id PK
        bigint destination_id FK
        varchar name
        varchar attraction_type
        decimal entry_fee
    }
```

---

## 4. Inventory module (`inventory`)

Inventory rows are **shared, reusable resources**. A hotel or activity is defined once and
referenced by any number of packages. This is the core of requirement FR-INV-12.

### 4.1 `Supplier`

| Column | Type | Constraints |
|---|---|---|
| name | varchar(180) | not null |
| supplier_type | varchar(20) | `HOTEL`, `RESTAURANT`, `TRANSPORT`, `ACTIVITY`, `GUIDE`, `DMC`, `OTHER` |
| country_id | bigint | FK `Country` (`PROTECT`) |
| contact_name / contact_email / contact_phone | varchar | null |
| contract_reference | varchar(80) | null |
| contract_valid_from / contract_valid_to | date | null |
| payment_terms | varchar(160) | null |
| status | varchar(16) | `ACTIVE`, `INACTIVE`, `BLACKLISTED` |
| notes | text | null |
| is_deleted | bool | indexed |

Index: `(supplier_type, status)`.

### 4.2 `Hotel`

| Column | Type | Constraints |
|---|---|---|
| supplier_id | bigint | FK `Supplier` (`PROTECT`) |
| destination_id | bigint | FK `Destination` (`PROTECT`), indexed |
| city_id | bigint | FK `City` (`SET_NULL`) |
| name / name_bn | varchar(180) | not null |
| slug | varchar(200) | unique |
| star_rating | tinyint | 1–5, CHECK |
| hotel_type | varchar(20) | `HOTEL`, `RESORT`, `VILLA`, `APARTMENT`, `HOMESTAY`, `BOUTIQUE` |
| address / address_bn | text | null |
| latitude / longitude | decimal(9,6) | null |
| description / description_bn | longtext | null |
| facilities | many-to-many → `HotelFacility` via `HotelFacilityLink` | property-level; **not** room amenities |
| checkin_time / checkout_time | time | null |
| checkin_from / checkout_until | time | null — actual reception window |
| child_policy | text | null |
| child_policy_type | varchar(16) | `FREE_UNDER_AGE`, `PERCENT_OF_ADULT`, `FLAT_PER_NIGHT`, `PROPERTY_RULES` — default `FREE_UNDER_AGE` |
| free_child_age_limit | smallint | null — children at or below this age stay free in existing bedding |
| default_cancellation_policy_id | bigint | FK `CancellationPolicy` (`PROTECT`, null) |
| rooms_total_published | smallint | null — sanity figure for the inventory ledger, not the ledger itself |
| house_rules / house_rules_bn | text | null |
| is_adults_only | bool | default false |
| pets_allowed | bool | default false |
| cancellation_policy_note | text | null |
| hero_media_id | bigint | FK `cms.MediaAsset` (`SET_NULL`) |
| status | varchar(16) | `ACTIVE`, `INACTIVE`, `ARCHIVED`, indexed |
| is_featured | bool | |
| is_deleted | bool | indexed |
| seo_title / seo_description | varchar | null |

Indexes: `(destination_id, status, star_rating)`, `(supplier_id)`.

### 4.3 `Amenity`

`code` (unique), `name`, `name_bn`, `icon`, `category` (`ROOM`, `GENERAL`).
M2M with `RoomType` via `RoomTypeAmenity` (explicit through table for ordering).

`Amenity` describes what is **inside the room**; property-level features are `HotelFacility`
(§4.3.1). Keeping them apart stops search filters from lying.

### 4.3.1 `HotelFacility` and `HotelFacilityLink`

Property-level facilities: pool, spa, gym, airport shuttle, 24-hour desk, lift, parking,
laundry, business centre, accessibility features.

| Column | Type | Constraints |
|---|---|---|
| code | varchar(40) | unique |
| name / name_bn | varchar(80) | not null |
| category | varchar(20) | `GENERAL`, `DINING`, `WELLNESS`, `SERVICES`, `BUSINESS`, `FAMILY`, `ACCESSIBILITY`, `TRANSPORT` |
| icon | varchar(40) | null |
| is_filterable | bool | default true — drives search facets |
| display_order | smallint | |

`HotelFacilityLink`: `hotel_id` (FK `Hotel`, `CASCADE`), `facility_id` (FK `HotelFacility`,
`PROTECT`), `is_free` (bool, default true), `note` (varchar 160, null), `display_order`.
Unique `(hotel_id, facility_id)`.

### 4.4 `RoomType`

| Column | Type | Constraints |
|---|---|---|
| hotel_id | bigint | FK `Hotel` (`PROTECT`), indexed |
| name / name_bn | varchar(120) | not null |
| code | varchar(40) | unique per hotel |
| bed_type | varchar(20) | `SINGLE`, `DOUBLE`, `TWIN`, `QUEEN`, `KING`, `SOFA_BED`, `BUNK` |
| base_adults | smallint | ≥1 — bed configuration assumes this many |
| base_children | smallint | ≥0 |
| max_adults | smallint | ≥1 |
| max_children | smallint | ≥0 |
| max_infants | smallint | ≥0 |
| max_occupancy | smallint | ≥1 — adults + children, excludes infants in a cot |
| extra_bed_allowed | bool | default false |
| max_extra_beds | smallint | default 0 |
| extra_bed_rate | decimal(14,2) | null — per bed per night, in `Hotel` rate currency |
| room_size_sqm | smallint | null |
| is_smoking | bool | default false |
| view_type | varchar(20) | null — `SEA`, `CITY`, `GARDEN`, `POOL`, `MOUNTAIN`, `NONE` |
| description / description_bn | text | null |
| amenities | M2M → `Amenity` | |
| is_active | bool | indexed |

Unique: `(hotel_id, code)`.

### 4.5 `MealPlan`

Reference table. Seeded, admin-editable but rarely changed.

| Column | Type | Constraints |
|---|---|---|
| code | varchar(8) | unique: `RO`, `BB`, `HB`, `FB`, `AI` |
| name / name_bn | varchar(80) | not null |
| includes_breakfast / includes_lunch / includes_dinner | bool | not null |
| includes_snacks / includes_beverages | bool | default false |
| description / description_bn | text | null |
| is_active | bool | |

### 4.6 `RoomRate`

The nightly price of a room type under a meal plan for a season and occupancy basis.

| Column | Type | Constraints |
|---|---|---|
| room_type_id | bigint | FK `RoomType` (`PROTECT`), indexed |
| meal_plan_id | bigint | FK `MealPlan` (`PROTECT`) |
| season_id | bigint | FK `pricing.Season` (`PROTECT`, null = all year) |
| occupancy_basis | smallint | adults covered by this rate (1–6) |
| price | decimal(14,2) | ≥0 |
| currency | char(3) | FK `Currency` (`PROTECT`) |
| cost_price | decimal(14,2) | null — supplier net for margin analysis |
| valid_from / valid_to | date | CHECK `valid_to >= valid_from` |
| rate_basis | varchar(24) | `PER_ROOM_PER_NIGHT` (only supported basis) |
| child_rate | decimal(14,2) | null — per child per night when `child_policy_type = FLAT_PER_NIGHT` |
| child_rate_percent | decimal(5,2) | null — when `PERCENT_OF_ADULT` |
| min_nights / max_nights | smallint | null |
| min_stay_through | bool | default false — a min-stay that spans the stay, not per night |
| closed_to_arrival / closed_to_departure | bool | default false |
| cancellation_policy_id | bigint | FK `CancellationPolicy` (`PROTECT`, null) — overrides hotel default |
| includes_tax | bool | default false — informational; authoritative tax is `TaxRule` |
| priority | smallint | default 0 — ties broken by narrower date window, then newer id |
| supplier_rate_ref | varchar(80) | null |
| is_active | bool | |

Unique: `(room_type_id, meal_plan_id, season_id, occupancy_basis, valid_from)`.
Index: `(room_type_id, valid_from, valid_to, is_active)` — nightly rate resolution.

**Seasonal rates are `RoomRate` rows.** A "season" is not a separate price object: it is a
`valid_from`/`valid_to` window plus an optional `pricing.Season` link and a `priority`.
Resolution per night is specified in `PACKAGE_ENGINE.md` §6.10. Because a rate is resolved
**per night**, a seven-night stay can legitimately mix peak and shoulder rates, and the
snapshot must record every night.

### 4.7 `Restaurant`

| Column | Type | Constraints |
|---|---|---|
| supplier_id | bigint | FK `Supplier` (`SET_NULL`) |
| destination_id | bigint | FK `Destination` (`PROTECT`) |
| name / name_bn | varchar(180) | not null |
| cuisine_types | varchar(200) | comma codes: `LOCAL`, `INDIAN`, `THAI`, `HALAL`, `VEGETARIAN`, `SEAFOOD`, `INTERNATIONAL` |
| price_range | varchar(8) | `BUDGET`, `MID`, `PREMIUM` |
| address | text | null |
| capacity | smallint | null |
| is_halal_certified | bool | default false |
| is_active | bool | indexed |

### 4.8 `MealPackage`

Satisfies "breakfast, lunch, dinner and full-board packages" (FR-INV-06) as a *named,
priced meal programme* independent of any single restaurant.

| Column | Type | Constraints |
|---|---|---|
| name / name_bn | varchar(140) | not null |
| code | varchar(40) | unique |
| meal_plan_id | bigint | FK `MealPlan` (`PROTECT`) — the category it realizes |
| destination_id | bigint | FK `Destination` (`SET_NULL`) |
| description / description_bn | text | null |
| price_per_person | decimal(14,2) | ≥0 |
| price_currency | char(3) | FK `Currency` |
| is_active | bool | indexed |

### 4.9 `MealPackageItem`

| Column | Type | Constraints |
|---|---|---|
| meal_package_id | bigint | FK `MealPackage` (`CASCADE`), indexed |
| meal_type | varchar(12) | `BREAKFAST`, `LUNCH`, `DINNER`, `SNACK` |
| restaurant_id | bigint | FK `Restaurant` (`SET_NULL`, null) |
| cuisine_note | varchar(160) | null |
| is_included | bool | default true |
| serving_note | varchar(200) | null (e.g. "buffet at hotel restaurant") |

Unique: `(meal_package_id, meal_type)`.

### 4.10 `TransportOption`

| Column | Type | Constraints |
|---|---|---|
| supplier_id | bigint | FK `Supplier` (`SET_NULL`) |
| transport_mode | varchar(16) | `FLIGHT`, `BUS`, `TRAIN`, `COACH`, `CAR`, `FERRY`, `PRIVATE_TRANSFER` |
| name / name_bn | varchar(160) | not null |
| carrier | varchar(120) | null |
| from_destination_id | bigint | FK `Destination` (`SET_NULL`) |
| to_destination_id | bigint | FK `Destination` (`SET_NULL`) |
| departure_time / arrival_time | time | null (indicative) |
| duration_minutes | smallint | null |
| vehicle_class | varchar(40) | null |
| max_pax | smallint | null |
| price | decimal(14,2) | ≥0 |
| price_currency | char(3) | FK `Currency` |
| price_basis | varchar(16) | `PER_PERSON`, `PER_VEHICLE`, `PER_DAY` |
| includes | text | null |
| is_active | bool | indexed |

### 4.11 `Transfer`

| Column | Type | Constraints |
|---|---|---|
| supplier_id | bigint | FK `Supplier` (`SET_NULL`) |
| transfer_type | varchar(20) | `AIRPORT_PICKUP`, `AIRPORT_DROP`, `INTERCITY`, `HOTEL_TO_SITE`, `CITY_TOUR` |
| from_label / to_label | varchar(160) | not null |
| destination_id | bigint | FK `Destination` (`SET_NULL`) |
| vehicle_type | varchar(60) | e.g. "Sedan", "Hiace", "Coach 45-seat" |
| max_pax | smallint | not null |
| max_luggage | smallint | null |
| price | decimal(14,2) | ≥0 |
| price_currency | char(3) | FK `Currency` |
| price_basis | varchar(16) | `PER_VEHICLE`, `PER_PERSON` |
| is_active | bool | indexed |

### 4.12 `Guide`

| Column | Type | Constraints |
|---|---|---|
| supplier_id | bigint | FK `Supplier` (`SET_NULL`) |
| full_name | varchar(160) | not null |
| phone / email | varchar | null |
| languages | varchar(120) | comma codes: `EN`, `BN`, `HI`, `AR`, `TH`… |
| specializations | varchar(200) | null |
| experience_years | smallint | null |
| daily_rate | decimal(14,2) | ≥0 |
| rate_currency | char(3) | FK `Currency` |
| rating_cache | decimal(3,2) | null (denormalized from reviews) |
| is_active | bool | indexed |

M2M `GuideCoverage(guide, destination, is_primary)`.

### 4.13 `Activity`

| Column | Type | Constraints |
|---|---|---|
| supplier_id | bigint | FK `Supplier` (`SET_NULL`) |
| destination_id | bigint | FK `Destination` (`PROTECT`), indexed |
| name / name_bn | varchar(180) | not null |
| slug | varchar(200) | unique |
| category | varchar(24) | `ADVENTURE`, `CULTURAL`, `WATER`, `WILDLIFE`, `WELLNESS`, `FOOD`, `NIGHTLIFE`, `SHOPPING`, `SIGHTSEEING` |
| description / description_bn | longtext | null |
| duration_minutes | smallint | |
| difficulty | varchar(12) | `EASY`, `MODERATE`, `CHALLENGING` |
| min_age / max_age | smallint | null |
| min_pax / max_pax | smallint | |
| price | decimal(14,2) | ≥0 |
| price_currency | char(3) | FK `Currency` |
| price_basis | varchar(16) | `PER_PERSON`, `PER_GROUP`, `PER_VEHICLE` |
| includes / excludes | text | null |
| safety_notes | text | null |
| hero_media_id | bigint | FK `cms.MediaAsset` (`SET_NULL`) |
| status | varchar(16) | `ACTIVE`, `INACTIVE`, `ARCHIVED` |
| is_deleted | bool | indexed |

### 4.14 `ActivitySchedule`

| Column | Type | Constraints |
|---|---|---|
| activity_id | bigint | FK `Activity` (`CASCADE`), indexed |
| schedule_date | date | not null |
| start_time | time | not null |
| capacity | smallint | ≥0 |
| booked_count | smallint | ≥0 |
| price_override | decimal(14,2) | null |
| status | varchar(16) | `OPEN`, `CLOSED`, `CANCELLED` |

Unique: `(activity_id, schedule_date, start_time)`.
CHECK: `booked_count <= capacity`.

### 4.15 `RoomInventoryDay`

The authoritative per-night inventory ledger. One row per `(room_type, stay_date)`.

| Column | Type | Constraints |
|---|---|---|
| room_type_id | bigint | FK `RoomType` (`PROTECT`), indexed |
| stay_date | date | not null |
| total_rooms | smallint | ≥0 — sellable physical rooms of this type |
| blocked_rooms | smallint | ≥0, default 0 — sum of active `RoomInventoryBlock` rows |
| held_rooms | smallint | ≥0, default 0 — active `HELD` reservations |
| sold_rooms | smallint | ≥0, default 0 — `CONFIRMED` reservations |
| stop_sell | bool | default false — blocks all new sales regardless of counters |
| closed_to_arrival / closed_to_departure | bool | default false |
| min_stay / max_stay | smallint | null — overrides the rate's stay rules for this night |
| version | int | default 0 — optimistic concurrency for admin edits |
| updated_at | datetime | |

Unique: `(room_type_id, stay_date)`.
CHECK: `held_rooms + sold_rooms + blocked_rooms <= total_rooms`.
Index: `(stay_date, room_type_id)` — date-range availability scans.

**This row is the mutex.** A booking for 12–15 March locks the four `RoomInventoryDay` rows for
that room type in ascending `stay_date` order. Two concurrent bookings therefore serialise on
the same physical rows, which is what makes double-booking impossible without a range lock
MySQL cannot express. The CHECK constraint is the last line of defence.

Rows are materialised for a rolling 730-day window by `inventory.tasks.roll_room_inventory`.
A reservation for a date beyond the horizon creates the missing rows inside its own
transaction before locking them.

### 4.16 `RoomInventoryBlock`

The source of truth for `blocked_rooms`. Counters are derived, never typed in by hand.

| Column | Type | Constraints |
|---|---|---|
| room_type_id | bigint | FK `RoomType` (`PROTECT`), indexed |
| start_date / end_date | date | CHECK `end_date >= start_date` |
| rooms_blocked | smallint | ≥0 — **0 means stop-sell the whole type for the range** |
| reason_code | varchar(40) | `MAINTENANCE`, `STOP_SELL`, `CONTRACT`, `OVERBOOKING_CORRECTION`, `RENOVATION`, `OTHER` |
| note | varchar(200) | null |
| created_by_id | bigint | FK `User` (`SET_NULL`) |
| created_at / released_at | datetime | `released_at` null while active |

Index: `(room_type_id, start_date, end_date)`.
Service rule: overlapping active blocks are allowed (they sum), but the sum may never exceed
`total_rooms`; the service rejects the block instead of letting the CHECK fail at booking time.

### 4.17 `RoomReservation`

One row per hold or sale of N rooms of one room type over one date range. **This is the single
record that both package bookings and standalone hotel bookings consume** — there is no second
inventory model for packages.

| Column | Type | Constraints |
|---|---|---|
| public_id | char(36) | unique |
| reservation_group_id | char(36) | indexed — groups all rooms of one checkout |
| room_type_id | bigint | FK `RoomType` (`PROTECT`), indexed |
| rate_id | bigint | FK `RoomRate` (`PROTECT`, null) — rate used for the **first** night |
| meal_plan_id | bigint | FK `MealPlan` (`PROTECT`) |
| check_in / check_out | date | CHECK `check_out > check_in` |
| nights | smallint | ≥1 — service-maintained, equals `check_out − check_in` |
| rooms_count | smallint | ≥1 |
| adults / children / infants | smallint | adults ≥1 |
| status | varchar(12) | `HELD`, `CONFIRMED`, `RELEASED`, `EXPIRED`, `CANCELLED`, `NO_SHOW` |
| source_type | varchar(20) | `STANDALONE_BOOKING`, `PACKAGE_BOOKING`, `PACKAGE_ALLOTMENT`, `QUOTE_HOLD`, `MANUAL_BLOCK` |
| booking_id | bigint | FK `bookings.Booking` (`PROTECT`, null), indexed |
| booking_room_id | bigint | FK `bookings.BookingRoom` (`PROTECT`, null), indexed |
| package_availability_id | bigint | FK `PackageAvailability` (`PROTECT`, null) |
| room_allotment_id | bigint | FK `RoomAllotment` (`PROTECT`, null) |
| quote_id | bigint | FK `quotes.Quote` (`PROTECT`, null) |
| nightly_rate_snapshot | json | per-night rate evidence (see `PACKAGE_ENGINE.md` §8.2) |
| total_amount | decimal(14,2) | ≥0 |
| currency | char(3) | FK `Currency` |
| expires_at | datetime | null, indexed — hold TTL |
| confirmed_at / released_at | datetime | null |
| release_reason | varchar(40) | `EXPIRED`, `CONVERTED`, `CANCELLED`, `PAYMENT_FAILED`, `ALLOTMENT_RELEASED`, `AMENDED` |
| is_active | tinyint | `1` while `HELD`/`CONFIRMED`, `NULL` once released |

Unique: `(booking_room_id, is_active)` — MySQL permits repeated `NULL`, so this enforces
**at most one active reservation per booked room line** while leaving released history intact.
CHECK: `source_type` is consistent with its reference (booking vs departure vs allotment).
Index: `(room_type_id, check_in, check_out, status)`, `(expires_at, status)` for the sweep,
`(package_availability_id)`.

Reservations are **never deleted**. Expiry and cancellation are status changes with
`released_at` set, so the ledger can always be audited back to the events that produced it.

### 4.18 `RoomAllotment`

A contracted block of rooms held for a package departure or an agency, released back to
 general sale when unused.

| Column | Type | Constraints |
|---|---|---|
| room_type_id | bigint | FK `RoomType` (`PROTECT`), indexed |
| allotment_type | varchar(20) | `PACKAGE_DEPARTURE`, `AGENCY_BLOCK` — the free-standing `SERIES` value is withdrawn; series allotments are generated into per-night rows (`AllotmentSeries` → `RoomAllotmentNight`, Rev 1.2 §12) |
| package_availability_id | bigint | FK `PackageAvailability` (`PROTECT`, null) |
| agency_id | bigint | FK `Agency` (`PROTECT`, null) |
| supplier_id | bigint | FK `Supplier` (`SET_NULL`) |
| check_in / check_out | date | CHECK `check_out > check_in` |
| rooms_per_night | smallint | ≥0 — constant across the range; variable counts use several rows |
| release_days_before | smallint | default 21 — unused rooms return to general sale at T−N |
| holds_inventory | bool | default true — `false` records a contract without blocking rooms |
| status | varchar(16) | `ACTIVE`, `PARTIALLY_CONSUMED`, `RELEASED`, `EXPIRED` |
| contract_reference | varchar(80) | null |
| notes | text | null |
| created_by_id | bigint | FK `User` (`SET_NULL`) |
| created_at / released_at | datetime | |

CHECK: exactly one of `package_availability_id`, `agency_id` is set.

An allotment with `holds_inventory = true` materialises `RoomReservation` rows with
`source_type = PACKAGE_ALLOTMENT`, which is why `held_rooms` already includes blocked allotment.
Consuming an allotment converts those rooms to `PACKAGE_BOOKING` reservations rather than
taking new inventory, so a departure can never hold the same room twice.

### 4.19 Hotel inventory ERD

```mermaid
erDiagram
    HOTEL ||--o{ ROOMTYPE : has
    HOTEL ||--o{ HOTELFACILITYLINK : offers
    HOTELFACILITY ||--o{ HOTELFACILITYLINK : tagged
    ROOMTYPE ||--o{ ROOMTYPEAMENITY : includes
    AMENITY ||--o{ ROOMTYPEAMENITY : tagged
    ROOMTYPE ||--o{ ROOMRATE : priced_by
    ROOMTYPE ||--o{ ROOMINVENTORYDAY : ledger
    ROOMTYPE ||--o{ ROOMINVENTORYBLOCK : blocked
    ROOMTYPE ||--o{ ROOMRESERVATION : reserved
    ROOMRESERVATION ||--o| BOOKINGROOM : fulfils
    PACKAGEAVAILABILITY ||--o{ ROOMALLOTMENT : allotment
    ROOMALLOTMENT ||--o{ ROOMRESERVATION : pre_holds
    BOOKING ||--o{ ROOMRESERVATION : owns

    ROOMINVENTORYDAY {
        bigint id PK
        bigint room_type_id FK
        date stay_date
        smallint total_rooms
        smallint blocked_rooms
        smallint held_rooms
        smallint sold_rooms
        bool stop_sell
    }
    ROOMRESERVATION {
        bigint id PK
        bigint room_type_id FK
        date check_in
        date check_out
        smallint rooms_count
        varchar status
        varchar source_type
        datetime expires_at
    }
    ROOMALLOTMENT {
        bigint id PK
        bigint room_type_id FK
        bigint package_availability_id FK
        date check_in
        date check_out
        smallint rooms_per_night
        smallint release_days_before
    }
```

### 4.20 Inventory ERD

```mermaid
erDiagram
    SUPPLIER ||--o{ HOTEL : operates
    HOTEL ||--o{ HOTELFACILITYLINK : offers
    HOTEL ||--o{ ROOMINVENTORYDAY : allocation_ledger
    SUPPLIER ||--o{ RESTAURANT : operates
    SUPPLIER ||--o{ TRANSPORTOPTION : provides
    SUPPLIER ||--o{ ACTIVITY : provides
    SUPPLIER ||--o{ GUIDE : employs
    DESTINATION ||--o{ HOTEL : hosts
    DESTINATION ||--o{ ACTIVITY : hosts
    HOTEL ||--o{ ROOMTYPE : has
    ROOMTYPE ||--o{ ROOMRATE : priced_by
    MEALPLAN ||--o{ ROOMRATE : qualifies
    SEASON |o--o{ ROOMRATE : adjusts
    MEALPLAN ||--o{ MEALPACKAGE : realized_by
    MEALPACKAGE ||--o{ MEALPACKAGEITEM : contains
    RESTAURANT |o--o{ MEALPACKAGEITEM : serves
    ACTIVITY ||--o{ ACTIVITYSCHEDULE : scheduled
    HOTEL }o--o{ AMENITY : offers

    HOTEL {
        bigint id PK
        bigint supplier_id FK
        bigint destination_id FK
        varchar name
        tinyint star_rating
        varchar status
    }
    ROOMTYPE {
        bigint id PK
        bigint hotel_id FK
        varchar name
        smallint max_adults
        smallint max_children
    }
    ROOMRATE {
        bigint id PK
        bigint room_type_id FK
        bigint meal_plan_id FK
        smallint occupancy_basis
        decimal price
        char currency
    }
    ACTIVITY {
        bigint id PK
        bigint destination_id FK
        varchar name
        varchar category
        decimal price
        varchar price_basis
    }
```

---

## 5. Package module (`packages`)

The package engine's data model. Behaviour is specified in `PACKAGE_ENGINE.md`; this section
defines the tables.

### 5.1 `Package`

The stable identity and catalogue-level metadata. **Never holds price.**

| Column | Type | Constraints |
|---|---|---|
| public_id | char(36) | unique |
| code | varchar(40) | unique (`BALI-7D-COMBO`) |
| slug | varchar(200) | unique |
| slug_bn | varchar(200) | unique, null |
| title / title_bn | varchar(200) | not null |
| subtitle / subtitle_bn | varchar(255) | null |
| summary / summary_bn | text | null |
| description / description_bn | longtext | null |
| package_type | varchar(16) | `FIXED_DEPARTURE`, `ON_REQUEST`, `COMBO` |
| primary_destination_id | bigint | FK `Destination` (`PROTECT`) |
| duration_days | smallint | ≥1 |
| duration_nights | smallint | ≥0 |
| min_pax / max_pax | smallint | |
| difficulty | varchar(12) | `EASY`, `MODERATE`, `CHALLENGING` |
| themes | M2M → `PackageTheme` | `HONEYMOON`, `FAMILY`, `ADVENTURE`, `LUXURY`, `BUDGET`, `PILGRIMAGE`, `CORPORATE` |
| hero_media_id | bigint | FK `cms.MediaAsset` (`SET_NULL`) |
| current_version_id | bigint | FK `PackageVersion` (`SET_NULL`), unique-per-package enforced in service |
| status | varchar(16) | `DRAFT`, `IN_REVIEW`, `PUBLISHED`, `UNPUBLISHED`, `ARCHIVED` |
| visibility | varchar(12) | `PUBLIC`, `UNLISTED`, `B2B_ONLY` |
| is_featured | bool | indexed |
| is_deleted | bool | indexed |
| seo_title / seo_description / seo_keywords | varchar | null |
| view_count / booking_count | int | denormalized counters |

Indexes: `(status, visibility, is_featured)`, `(primary_destination_id, status)`,
`(duration_days)`, `(is_deleted)`.

### 5.2 `PackageVersion`

Immutable once `PUBLISHED`.

| Column | Type | Constraints |
|---|---|---|
| package_id | bigint | FK `Package` (`CASCADE`), indexed |
| version_no | int | ≥1 |
| status | varchar(16) | `DRAFT`, `PUBLISHED`, `SUPERSEDED`, `ARCHIVED` |
| change_summary | varchar(255) | not null |
| pricing_fingerprint | char(64) | sha256 of price-relevant inputs |
| content_fingerprint | char(64) | sha256 of itinerary content |
| published_at / published_by_id | datetime / bigint | null until published |
| created_by_id | bigint | FK `User` (`SET_NULL`) |
| supersedes_version_id | bigint | FK self (`SET_NULL`) |
| is_bookable | bool | default true |

Unique: `(package_id, version_no)`.
Index: `(package_id, status)`.

**Immutability rule.** A `PUBLISHED` version's rows (days, components, terms, add-ons,
cancellation policies) may not be updated. Any change requires a new version. Enforced by:
1. Service layer refuses writes when `status != DRAFT`.
2. A `pre_save` guard on all version-child models.
3. Optional DB trigger in production hardening (documented in `SECURITY.md` §9).

### 5.3 `PackageDestination`

| Column | Type | Constraints |
|---|---|---|
| version_id | bigint | FK `PackageVersion` (`CASCADE`), indexed |
| destination_id | bigint | FK `Destination` (`PROTECT`) |
| nights | smallint | ≥0 |
| sequence | smallint | ≥1 |
| is_primary | bool | default false |

Unique: `(version_id, destination_id)`; `(version_id, sequence)`.
Invariant (service-enforced): `Σ nights == package.duration_nights`; exactly one
`is_primary` per version.

### 5.4 `PackageDay`

| Column | Type | Constraints |
|---|---|---|
| version_id | bigint | FK `PackageVersion` (`CASCADE`), indexed |
| day_no | smallint | ≥1 |
| title / title_bn | varchar(200) | not null |
| summary / summary_bn | text | null |
| destination_id | bigint | FK `Destination` (`PROTECT`) |
| overnight_city_id | bigint | FK `City` (`SET_NULL`) |
| includes_breakfast / includes_lunch / includes_dinner | bool | default false |
| accommodation_note | varchar(200) | null |

Unique: `(version_id, day_no)`.

### 5.5 `PackageDayHotel`

| Column | Type | Constraints |
|---|---|---|
| package_day_id | bigint | FK `PackageDay` (`CASCADE`), indexed |
| hotel_id | bigint | FK `Hotel` (`PROTECT`) |
| room_type_id | bigint | FK `RoomType` (`PROTECT`) |
| meal_plan_id | bigint | FK `MealPlan` (`PROTECT`) |
| nights | smallint | ≥1 |
| rooms_count | smallint | ≥1 |
| occupancy_adults / occupancy_children | smallint | |
| room_rate_id | bigint | FK `RoomRate` (`PROTECT`, null) — pins the rate used for costing |
| is_primary_hotel | bool | default false — the headline hotel on listing cards |
| room_allocation_mode | varchar(16) | `INHERIT`, `ALLOTMENT`, `LIVE` — `INHERIT` uses the departure's mode |
| is_optional | bool | default false |
| supplier_confirmation_ref | varchar(80) | null |
| display_order | smallint | |

Index: `(hotel_id)`, `(room_type_id)` — both needed for the "where is this used" report.

### 5.6 `PackageDayMeal`

| Column | Type | Constraints |
|---|---|---|
| package_day_id | bigint | FK `PackageDay` (`CASCADE`) |
| meal_type | varchar(12) | `BREAKFAST`, `LUNCH`, `DINNER`, `SNACK` |
| meal_package_id | bigint | FK `MealPackage` (`SET_NULL`) |
| restaurant_id | bigint | FK `Restaurant` (`SET_NULL`) |
| is_included | bool | default true |
| price_indicator | decimal(14,2) | null — used when not included, for transparency |
| note / note_bn | varchar(200) | null |

Unique: `(package_day_id, meal_type)`.

### 5.7 `PackageDayTransport`

| Column | Type | Constraints |
|---|---|---|
| package_day_id | bigint | FK `PackageDay` (`CASCADE`), indexed |
| transport_option_id | bigint | FK `TransportOption` (`SET_NULL`) |
| transfer_id | bigint | FK `Transfer` (`SET_NULL`) |
| leg_order | smallint | ≥1 |
| from_label / to_label | varchar(160) | not null |
| departure_time / arrival_time | time | null |
| is_included | bool | default true |
| note | varchar(200) | null |

CHECK: exactly one of `transport_option_id`, `transfer_id` is non-null
(`CHECK ((transport_option_id IS NULL) <> (transfer_id IS NULL))`).

### 5.8 `PackageDayActivity`

| Column | Type | Constraints |
|---|---|---|
| package_day_id | bigint | FK `PackageDay` (`CASCADE`), indexed |
| activity_id | bigint | FK `Activity` (`PROTECT`) |
| start_time | time | null |
| duration_minutes | smallint | null (defaults from activity) |
| is_optional | bool | default false |
| is_included | bool | default true |
| display_order | smallint | |

### 5.9 `PackageDayGuide`

| Column | Type | Constraints |
|---|---|---|
| package_day_id | bigint | FK `PackageDay` (`CASCADE`) |
| guide_id | bigint | FK `Guide` (`PROTECT`) |
| hours | smallint | null |
| language | varchar(8) | null |
| is_included | bool | default true |

### 5.10 `PackageTerm`

| Column | Type | Constraints |
|---|---|---|
| version_id | bigint | FK `PackageVersion` (`CASCADE`), indexed |
| term_type | varchar(16) | `INCLUSION`, `EXCLUSION`, `NOTE`, `DOCUMENT_REQUIRED` |
| text / text_bn | text | not null |
| display_order | smallint | |

### 5.11 `PackageAddOn`

| Column | Type | Constraints |
|---|---|---|
| version_id | bigint | FK `PackageVersion` (`CASCADE`), indexed |
| name / name_bn | varchar(160) | not null |
| addon_type | varchar(20) | `ACTIVITY`, `TRANSFER`, `ROOM_UPGRADE`, `MEAL`, `INSURANCE`, `EXTRA_NIGHT`, `OTHER` |
| activity_id / transfer_id / meal_package_id | bigint | nullable FKs (`SET_NULL`) — typed references, not a generic FK |
| description / description_bn | text | null |
| price | decimal(14,2) | ≥0 |
| currency | char(3) | FK `Currency` |
| price_basis | varchar(16) | `PER_PERSON`, `PER_BOOKING`, `PER_NIGHT`, `PER_UNIT` |
| applies_to_pax_type | varchar(10) | `ALL`, `ADULT`, `CHILD`, `INFANT` |
| min_quantity / max_quantity | smallint | default 1 / null |
| is_required | bool | default false |
| is_active | bool | default true |
| display_order | smallint | |

### 5.12 `CancellationPolicy`

Versioned with the package so historical bookings compute penalties correctly.

| Column | Type | Constraints |
|---|---|---|
| scope | varchar(12) | `PACKAGE`, `HOTEL`, `ROOM_TYPE` |
| version_id | bigint | FK `PackageVersion` (`CASCADE`, null) — set when `scope = PACKAGE` |
| hotel_id | bigint | FK `Hotel` (`CASCADE`, null) — default policy for the property |
| room_type_id | bigint | FK `RoomType` (`CASCADE`, null) — most specific |
| name / name_bn | varchar(120) | not null |
| free_cancellation_days | smallint | ≥0 — days before departure / check-in |
| policy_type | varchar(16) | `TIERED`, `FLAT_PERCENT`, `NON_REFUNDABLE` |
| is_active | bool | |

CHECK: exactly one owner column is set, matching `scope`. Package policies remain versioned
with the package; hotel policies are shared across every booking of that property, which is
why this table is no longer package-only.

Resolution for a hotel stay: `RoomRate.cancellation_policy_id` → `RoomType` policy →
`Hotel.default_cancellation_policy_id`. The resolved tiers are copied onto
`Booking.cancellation_policy_snapshot` at booking time and never re-resolved.

### 5.13 `CancellationPolicyTier`

| Column | Type | Constraints |
|---|---|---|
| policy_id | bigint | FK `CancellationPolicy` (`CASCADE`), indexed |
| days_before_min | smallint | |
| days_before_max | smallint | |
| penalty_type | varchar(12) | `PERCENT`, `FLAT`, `NIGHTS`, `FULL` |
| penalty_value | decimal(14,2) | |
| is_refundable | bool | |

CHECK: `days_before_max >= days_before_min`.
Service invariant: tiers must not overlap and must cover 0..∞.

### 5.14 Package ERD

```mermaid
erDiagram
    PACKAGE ||--|{ PACKAGEVERSION : versions
    PACKAGEVERSION ||--|{ PACKAGEDAY : contains
    PACKAGEVERSION ||--o{ PACKAGEDESTINATION : spans
    PACKAGEVERSION ||--o{ PACKAGETERM : declares
    PACKAGEVERSION ||--o{ PACKAGEADDON : offers
    PACKAGEVERSION ||--o| CANCELLATIONPOLICY : governed_by
    CANCELLATIONPOLICY ||--|{ CANCELLATIONPOLICYTIER : tiers
    PACKAGEDAY ||--o{ PACKAGEDAYHOTEL : stays
    PACKAGEDAY ||--o{ PACKAGEDAYMEAL : eats
    PACKAGEDAY ||--o{ PACKAGEDAYTRANSPORT : moves
    PACKAGEDAY ||--o{ PACKAGEDAYACTIVITY : does
    PACKAGEDAY ||--o{ PACKAGEDAYGUIDE : guided_by
    HOTEL ||--o{ PACKAGEDAYHOTEL : reused_in
    ACTIVITY ||--o{ PACKAGEDAYACTIVITY : reused_in

    PACKAGE {
        bigint id PK
        varchar public_id UK
        varchar code UK
        varchar title
        smallint duration_days
        varchar status
        varchar visibility
        bigint current_version_id FK
    }
    PACKAGEVERSION {
        bigint id PK
        bigint package_id FK
        int version_no
        varchar status
        char pricing_fingerprint
        datetime published_at
    }
    PACKAGEDAY {
        bigint id PK
        bigint version_id FK
        smallint day_no
        varchar title
        bigint destination_id FK
    }
    PACKAGEDAYHOTEL {
        bigint id PK
        bigint package_day_id FK
        bigint hotel_id FK
        bigint room_type_id FK
        smallint nights
    }
```

---

## 6. Pricing module (`pricing`)

### 6.1 `Currency`

| Column | Type | Constraints |
|---|---|---|
| code | char(3) | unique |
| name / symbol | varchar(60) / varchar(8) | |
| decimal_places | tinyint | default 2 |
| is_active | bool | |
| is_base | bool | exactly one true (service-enforced) |
| display_order | smallint | |

Base currency: **BDT** for reporting. Display/charge currency is per request.

### 6.2 `ExchangeRate`

| Column | Type | Constraints |
|---|---|---|
| base_currency | char(3) | FK `Currency` |
| quote_currency | char(3) | FK `Currency` |
| rate | decimal(20,10) | > 0 |
| effective_date | date | |
| source | varchar(40) | `MANUAL`, `CENTRAL_BANK`, `PROVIDER` |
| created_by_id | bigint | FK `User` (`SET_NULL`) |

Unique: `(base_currency, quote_currency, effective_date)`.
Resolution: latest `effective_date <= target_date`, else most recent row.
`base_currency != quote_currency` CHECK.

### 6.3 `Season`

| Column | Type | Constraints |
|---|---|---|
| code | varchar(40) | unique (`PEAK-WINTER`, `MONSOON`, `EID`) |
| name / name_bn | varchar(120) | |
| start_date / end_date | date | CHECK `end_date >= start_date` |
| recurs_annually | bool | default false |
| recurrence_start_md / recurrence_end_md | char(5) | `MM-DD`, used when `recurs_annually` |
| priority | smallint | higher wins on overlap |
| applies_to_countries | M2M → `Country` | empty = global |
| applies_to_destinations | M2M → `Destination` | empty = global |
| is_active | bool | indexed |

Overlaps are allowed by design; `priority` + specificity resolves them
(`BUSINESS_RULES.md` BR-PRC-07).

### 6.4 `PriceBook`

| Column | Type | Constraints |
|---|---|---|
| version_id | bigint | FK `PackageVersion` (`PROTECT`), indexed |
| currency | char(3) | FK `Currency` |
| market | varchar(8) | `B2C`, `B2B`, `ALL` |
| valid_from / valid_to | date | CHECK |
| status | varchar(12) | `DRAFT`, `ACTIVE`, `EXPIRED` |
| notes | text | null |

Unique: `(version_id, currency, market, valid_from)`.
Service invariant: only one `ACTIVE` price book per `(version, currency, market)` at a time.

### 6.5 `PriceRule`

The atomic price line. Everything the engine needs is here or derivable from here.

| Column | Type | Constraints |
|---|---|---|
| price_book_id | bigint | FK `PriceBook` (`CASCADE`), indexed |
| rule_type | varchar(16) | `BASE`, `SEASONAL`, `PROMO` |
| season_id | bigint | FK `Season` (`SET_NULL`) |
| pax_type | varchar(10) | `ADULT`, `CHILD`, `INFANT` |
| age_min / age_max | smallint | null for ADULT; required for CHILD/INFANT |
| occupancy | smallint | adults this price assumes (1–6), null = any |
| nights | smallint | null = whole package |
| cost_amount | decimal(14,2) | ≥0 |
| margin_amount | decimal(14,2) | ≥0 |
| tax_amount | decimal(14,2) | ≥0 (computed, stored for transparency) |
| commission_amount | decimal(14,2) | ≥0 (B2B) |
| sell_amount | decimal(14,2) | ≥0, **the authoritative customer price** |
| priority | smallint | tie-breaker within a rule_type |
| is_active | bool | |

CHECK: `sell_amount >= 0`, `age_max >= age_min`.
Index: `(price_book_id, rule_type, pax_type, is_active)`.

**Why store `sell_amount` rather than compute it?** Because cost + margin + tax is not always
the customer price (rounding, psychological pricing, negotiated rates). `sell_amount` is the
contract; the components exist for margin reporting and finance reconciliation.

### 6.6 `TaxRule`

| Column | Type | Constraints |
|---|---|---|
| country_id | bigint | FK `Country` (`SET_NULL`) |
| code | varchar(40) | unique per country |
| name / name_bn | varchar(120) | |
| rate_percent | decimal(7,4) | ≥0 |
| applies_to | varchar(20) | `PACKAGE`, `ADDON`, `SERVICE_FEE`, `ALL` |
| is_inclusive | bool | true = price already contains tax |
| effective_from / effective_to | date | |
| is_active | bool | |

### 6.7 `CommissionRule`

| Column | Type | Constraints |
|---|---|---|
| scope | varchar(16) | `GLOBAL`, `AGENCY`, `TIER`, `PACKAGE` |
| agency_id | bigint | FK `partners.Agency` (`CASCADE`, null) |
| agency_tier | varchar(20) | null |
| package_id | bigint | FK `Package` (`CASCADE`, null) |
| commission_type | varchar(12) | `PERCENT`, `FLAT` |
| commission_value | decimal(14,2) | ≥0 |
| currency | char(3) | null for PERCENT |
| priority | smallint | |
| effective_from / effective_to | date | |
| is_active | bool | |

CHECK: exactly one scope target is set for non-GLOBAL scopes.

### 6.8 `Coupon`

| Column | Type | Constraints |
|---|---|---|
| code | varchar(40) | unique, uppercase |
| description | varchar(255) | |
| discount_type | varchar(12) | `PERCENT`, `FIXED` |
| discount_value | decimal(14,2) | > 0 |
| currency | char(3) | null for PERCENT |
| max_discount_amount | decimal(14,2) | null (cap for PERCENT) |
| min_order_amount | decimal(14,2) | default 0 |
| valid_from / valid_to | datetime | CHECK |
| usage_limit_total | int | null = unlimited |
| usage_limit_per_user | int | default 1 |
| used_count | int | default 0 |
| applies_to_market | varchar(8) | `ALL`, `B2C`, `B2B` |
| scope_package_ids | M2M → `Package` | empty = all |
| scope_destination_ids | M2M → `Destination` | empty = all |
| is_active | bool | indexed |
| created_by_id | bigint | FK `User` (`SET_NULL`) |

### 6.9 `CouponRedemption`

| Column | Type | Constraints |
|---|---|---|
| coupon_id | bigint | FK `Coupon` (`PROTECT`), indexed |
| booking_id | bigint | FK `bookings.Booking` (`PROTECT`) |
| user_id | bigint | FK `User` (`SET_NULL`) |
| discount_amount | decimal(14,2) | |
| currency | char(3) | |
| redeemed_at | datetime | |

Unique: `(coupon_id, booking_id)` — idempotent redemption.

### 6.10 `PriceSnapshot`

Frozen pricing evidence attached to a booking or quote. Never updated, never deleted.

| Column | Type | Constraints |
|---|---|---|
| booking_id | bigint | FK `bookings.Booking` (`PROTECT`, null) |
| quote_id | bigint | FK `quotes.Quote` (`PROTECT`, null) |
| product_type | varchar(10) | `PACKAGE`, `HOTEL` — which engine produced the evidence |
| version_id | bigint | FK `PackageVersion` (`PROTECT`, null for hotel snapshots) |
| hotel_id | bigint | FK `Hotel` (`PROTECT`, null) |
| currency | char(3) | |
| base_currency | char(3) | |
| fx_rate | decimal(20,10) | |
| fx_effective_date | date | |
| adults / children / infants | smallint | |
| subtotal_amount / discount_amount / tax_amount / service_fee_amount / total_amount | decimal(14,2) | |
| total_base_amount | decimal(14,2) | in base currency, for reporting |
| cost_total_amount | decimal(14,2) | **internal only** — frozen approved cost at sale time |
| cost_breakdown | json | **internal only** — component cost evidence (`PACKAGE_ENGINE.md` §8.5) |
| margin_amount / margin_pct | decimal(14,2) / decimal(6,2) | **internal only** — expected gross profit at sale time |
| breakdown | json | itemized customer-facing lines (see `PACKAGE_ENGINE.md` §8.2) |
| engine_version | varchar(16) | e.g. `1.1.0` |
| input_hash | char(64) | sha256 of canonical inputs |
| created_at | datetime | |

CHECK: exactly one of `version_id` (package) or `hotel_id` (hotel) is set, consistent with
`product_type`.

The three internal columns are never serialised by any customer, public or agency endpoint
(`BUSINESS_RULES.md` BR-CST-09, ADR-027). They exist so margin reporting is based on what was
actually sold, not on today's cost sheet.

CHECK: exactly one of `booking_id`, `quote_id` is set.
Index: `(booking_id)`, `(quote_id)`.

### 6.11 `PackageCostSheet`

The costing authority for one `PackageVersion`. Exactly one per version.

| Column | Type | Constraints |
|---|---|---|
| version_id | bigint | FK `PackageVersion` (`CASCADE`), **unique** |
| currency | char(3) | FK `Currency` — cost currency |
| base_currency | char(3) | FK `Currency` — reporting currency (BDT) |
| fx_rate | decimal(20,10) | cost → base rate used |
| fx_effective_date | date | |
| status | varchar(12) | `DRAFT`, `CALCULATED`, `APPROVED`, `SUPERSEDED` |
| calculated_cost_total | decimal(14,2) | Σ component `calculated_amount` |
| component_override_delta | decimal(14,2) | Σ (`override_amount` − `calculated_amount`) |
| computed_cost_total | decimal(14,2) | `calculated_cost_total + component_override_delta` |
| manual_total_cost_override | decimal(14,2) | null — replaces the computed total outright |
| final_cost_total | decimal(14,2) | `COALESCE(manual_total_cost_override, computed_cost_total)` |
| cost_per_adult | decimal(14,2) | null — convenience allocation for margin reporting |
| revision | int | default 1 — incremented on every recalculation |
| input_fingerprint | char(64) | sha256 of component inputs; a mismatch means "recalculate" |
| calculated_at | datetime | |
| approved_by_id | bigint | FK `User` (`SET_NULL`) |
| approved_at | datetime | null |
| notes | text | null |

CHECK: `final_cost_total >= 0`.

**Three separate figures are stored deliberately** — original calculated cost, manual
adjustments, and the final approved cost — because a single "cost" column cannot answer
"was this package priced by the engine or by a person?" after the fact.

### 6.12 `PackageCostComponent`

One row per costed element of the package. Typed nullable FKs, never a generic foreign key
(ADR-004 applies to costs as strictly as to itinerary components).

| Column | Type | Constraints |
|---|---|---|
| cost_sheet_id | bigint | FK `PackageCostSheet` (`CASCADE`), indexed |
| component_type | varchar(16) | `HOTEL`, `MEAL`, `TRANSPORT`, `ACTIVITY`, `GUIDE`, `SERVICE`, `SUPPLIER`, `OTHER` |
| source_kind | varchar(20) | `ROOM_RATE`, `MEAL_PACKAGE`, `TRANSPORT_OPTION`, `TRANSFER`, `ACTIVITY`, `GUIDE`, `SUPPLIER_SERVICE`, `MANUAL` |
| room_rate_id / meal_package_id / transport_option_id / transfer_id / activity_id / guide_id / supplier_id | bigint | nullable FKs (`PROTECT`) — at most one set |
| package_day_id | bigint | FK `PackageDay` (`SET_NULL`, null) — traceability to the itinerary |
| package_add_on_id | bigint | FK `PackageAddOn` (`SET_NULL`, null) |
| label / label_bn | varchar(160) | not null — what the operator sees in the cost table |
| pax_basis | varchar(20) | `PER_PERSON`, `PER_ROOM_NIGHT`, `PER_NIGHT`, `PER_VEHICLE`, `PER_GROUP`, `PER_BOOKING` |
| quantity | decimal(10,2) | ≥0 — pax, rooms, vehicles or units |
| nights | smallint | null |
| unit_cost | decimal(14,2) | ≥0 — supplier net at costing time |
| currency | char(3) | FK `Currency` |
| calculated_amount | decimal(14,2) | ≥0 — `unit_cost × quantity × COALESCE(nights,1)` |
| override_amount | decimal(14,2) | null — authorized manual replacement |
| effective_amount | decimal(14,2) | maintained = `COALESCE(override_amount, calculated_amount)` |
| is_overridden | bool | default false |
| override_reason | text | **required when `is_overridden`** |
| overridden_by_id | bigint | FK `User` (`SET_NULL`) |
| overridden_at | datetime | null |
| is_included_in_total | bool | default true — excluded lines stay visible but do not count |
| notes | text | null |
| display_order | smallint | |

CHECK: at most one source FK is non-null; `override_amount >= 0`.
Service invariant: `effective_amount = COALESCE(override_amount, calculated_amount)` and
`PackageCostSheet.computed_cost_total = Σ effective_amount` for included lines. A mismatch
blocks approval.

### 6.13 `PackagePricing`

The markup, margin and selling-price authority for one version. Exactly one per version.

| Column | Type | Constraints |
|---|---|---|
| version_id | bigint | FK `PackageVersion` (`CASCADE`), **unique** |
| cost_sheet_id | bigint | FK `PackageCostSheet` (`PROTECT`), unique |
| pricing_mode | varchar(24) | `AUTO_COST`, `AUTO_COST_WITH_OVERRIDE`, `MANUAL_TOTAL` |
| markup_type | varchar(10) | `PERCENT`, `AMOUNT`, `NONE` |
| markup_value | decimal(14,4) | ≥0 |
| markup_base | varchar(12) | `COST` (default), `COST_PLUS_TAX` |
| computed_selling_price | decimal(14,2) | `final_cost + markup_amount` |
| selling_price_override | decimal(14,2) | null |
| b2c_selling_price | decimal(14,2) | authoritative B2C price for the version |
| b2b_floor_amount | decimal(14,2) | null — minimum net rate allowed for agencies |
| discount_amount | decimal(14,2) | default 0 — standing promotional discount, distinct from coupons |
| tax_amount | decimal(14,2) | default 0 — computed from `TaxRule` for display/preview |
| service_fee_amount | decimal(14,2) | default 0 |
| final_customer_price | decimal(14,2) | `b2c_selling_price − discount + tax + service_fee` |
| expected_gross_profit | decimal(14,2) | `(b2c_selling_price − discount) − final_cost_total` |
| expected_margin_pct | decimal(6,2) | `expected_gross_profit / (b2c_selling_price − discount) × 100` |
| currency | char(3) | FK `Currency` — selling currency |
| fx_rate | decimal(20,10) | cost → selling rate, frozen |
| fx_effective_date | date | |
| status | varchar(12) | `DRAFT`, `APPROVED`, `SUPERSEDED` |
| allow_negative_margin | bool | default false — requires `pricing.approve_negative_margin` |
| approved_by_id | bigint | FK `User` (`SET_NULL`) |
| approved_at | datetime | null |
| notes | text | null |

CHECK: `computed_selling_price >= 0`, `markup_value >= 0`.

**Margin definition (binding).** Gross profit is measured on revenue **before tax**, because
tax is a pass-through liability, not income. `expected_gross_profit = net revenue − final cost`,
where net revenue is `b2c_selling_price − discount_amount`. Service fee is reported separately
and is not part of margin.

### 6.14 `PricingOverrideLog`

Append-only evidence for **every** manual financial adjustment. Insert-only: no UPDATE, no
DELETE, enforced at the database-grant level in production.

| Column | Type | Constraints |
|---|---|---|
| version_id | bigint | FK `PackageVersion` (`PROTECT`), indexed |
| entity_type | varchar(24) | `COST_COMPONENT`, `COST_TOTAL`, `SELLING_PRICE`, `MARKUP`, `DISCOUNT`, `B2B_RULE` |
| entity_id | bigint | null — the component id where applicable |
| field_name | varchar(64) | not null |
| previous_value | decimal(18,4) | null |
| previous_text | varchar(255) | null — for non-numeric fields |
| new_value | decimal(18,4) | null |
| new_text | varchar(255) | null |
| currency | char(3) | null |
| reason | text | **not null, minimum 10 characters** |
| actor_id | bigint | FK `User` (`SET_NULL`) |
| actor_role | varchar(24) | role code at the time of the change |
| request_id | varchar(64) | null |
| ip_address | varchar(45) | null |
| created_at | datetime | indexed |

Index: `(version_id, created_at)`, `(entity_type, entity_id)`.

This table is the answer to "who changed this cost, when, from what to what, and why".
The same information is also written to `AuditEvent`, but costing needs its own queryable
history that survives a package being archived.

### 6.15 Pricing ERD

```mermaid
erDiagram
    PACKAGEVERSION ||--o{ PRICEBOOK : priced_by
    CURRENCY ||--o{ PRICEBOOK : denominates
    PRICEBOOK ||--|{ PRICERULE : contains
    SEASON |o--o{ PRICERULE : adjusts
    COUNTRY |o--o{ TAXRULE : taxes
    AGENCY |o--o{ COMMISSIONRULE : negotiated
    COUPON ||--o{ COUPONREDEMPTION : redeemed
    BOOKING ||--o| PRICESNAPSHOT : frozen_as
    QUOTE ||--o| PRICESNAPSHOT : frozen_as
    PACKAGEVERSION ||--o{ PRICESNAPSHOT : evidences

    PRICEBOOK {
        bigint id PK
        bigint version_id FK
        char currency
        varchar market
        date valid_from
        varchar status
    }
    PRICERULE {
        bigint id PK
        bigint price_book_id FK
        varchar rule_type
        varchar pax_type
        decimal sell_amount
        decimal cost_amount
        smallint priority
    }
    PRICESNAPSHOT {
        bigint id PK
        bigint booking_id FK
        char currency
        decimal total_amount
        json breakdown
        char input_hash
    }
```

---

## 7. Availability module (`availability`)

### 7.1 `PackageAvailability`

A dated departure instance with capacity.

| Column | Type | Constraints |
|---|---|---|
| version_id | bigint | FK `PackageVersion` (`PROTECT`), indexed |
| departure_date | date | not null |
| return_date | date | CHECK `>= departure_date` |
| capacity | smallint | ≥0 — total seats |
| booked_count | smallint | ≥0, default 0 |
| held_count | smallint | ≥0, default 0 |
| status | varchar(16) | `OPEN`, `CLOSED`, `SOLD_OUT`, `CANCELLED`, `ON_REQUEST` |
| hotel_allocation_mode | varchar(12) | `LIVE`, `ALLOTMENT`, `ON_REQUEST` — how the departure's rooms are secured |
| room_release_days | smallint | null — overrides `RoomAllotment.release_days_before` for this departure |
| min_pax_to_operate | smallint | default 1 |
| booking_cutoff_days | smallint | default 3 |
| payment_window_hours | smallint | null → falls back to `SiteSetting.booking_payment_window_hours` (default 24) |
| price_book_override_id | bigint | FK `PriceBook` (`SET_NULL`) |
| notes | text | null |
| is_deleted | bool | default false |

Unique: `(version_id, departure_date)`.
CHECK: `booked_count + held_count <= capacity`.
Index: `(version_id, departure_date, status)`, `(departure_date, status)`.

**This table is the concurrency hot spot.** All capacity changes go through
`availability.services.reserve()` / `release()` using `select_for_update()`.

### 7.2 `AvailabilityHold`

| Column | Type | Constraints |
|---|---|---|
| availability_id | bigint | FK `PackageAvailability` (`PROTECT`), indexed |
| booking_id | bigint | FK `bookings.Booking` (`CASCADE`, null) |
| session_key | varchar(64) | null — anonymous pre-auth holds |
| pax_count | smallint | ≥1 |
| expires_at | datetime | indexed |
| released_at | datetime | null |
| release_reason | varchar(40) | `EXPIRED`, `CONVERTED`, `CANCELLED`, `PAYMENT_FAILED` |
| created_at | datetime | |

CHECK: exactly one of `booking_id`, `session_key` is set.
Index: `(expires_at, released_at)` — drives the release sweep.

### 7.3 `BlackoutDate`

| Column | Type | Constraints |
|---|---|---|
| scope | varchar(16) | `GLOBAL`, `PACKAGE`, `DESTINATION` |
| package_id / destination_id | bigint | nullable FKs |
| start_date / end_date | date | CHECK |
| reason | varchar(200) | |
| blocks_new_bookings | bool | default true |
| blocks_departures | bool | default true |

### 7.4 Availability ERD

```mermaid
erDiagram
    PACKAGEVERSION ||--o{ PACKAGEAVAILABILITY : departs_on
    PACKAGEAVAILABILITY ||--o{ AVAILABILITYHOLD : reserves
    PACKAGEAVAILABILITY ||--o{ BOOKING : fulfilled_by
    BOOKING |o--o{ AVAILABILITYHOLD : owns

    PACKAGEAVAILABILITY {
        bigint id PK
        bigint version_id FK
        date departure_date
        smallint capacity
        smallint booked_count
        smallint held_count
        varchar status
    }
    AVAILABILITYHOLD {
        bigint id PK
        bigint availability_id FK
        smallint pax_count
        datetime expires_at
        datetime released_at
    }
```

---

## 8. Booking module (`bookings`)

### 8.1 `Booking`

The financial and operational aggregate.

| Column | Type | Constraints |
|---|---|---|
| public_id | char(36) | unique |
| booking_no | varchar(24) | unique (`ATL-B-2026-000123`) |
| booking_type | varchar(10) | **How it was created:** `INSTANT`, `QUOTE`, `MANUAL` |
| product_type | varchar(10) | **What was sold:** `PACKAGE`, `HOTEL`. Default `PACKAGE` |
| settlement_type | varchar(10) | `PREPAID`, `CREDIT` (approved agency credit terms). Default `PREPAID` |
| status | varchar(24) | see `BOOKING_WORKFLOW.md` §2, indexed |
| payment_status | varchar(24) | `UNPAID`, `PARTIALLY_PAID`, `PAID`, `REFUND_PENDING`, `PARTIALLY_REFUNDED`, `REFUNDED` |
| customer_id | bigint | FK `User` (`PROTECT`, null for guest) |
| agency_id | bigint | FK `Agency` (`PROTECT`, null), indexed |
| booked_by_id | bigint | FK `User` (`SET_NULL`) — staff or agency member |
| version_id | bigint | FK `PackageVersion` (`PROTECT`, **null** for `product_type = HOTEL`) |
| availability_id | bigint | FK `PackageAvailability` (`PROTECT`, null) |
| hotel_id | bigint | FK `Hotel` (`PROTECT`, null) — set for `product_type = HOTEL` |
| rooms_total | smallint | null — denormalized room count for lists and reports |
| quote_id | bigint | FK `Quote` (`SET_NULL`, null) |
| departure_date / return_date | date | CHECK |
| adults / children / infants | smallint | CHECK `adults >= 1` |
| currency | char(3) | FK `Currency` |
| fx_rate | decimal(20,10) | |
| base_currency | char(3) | |
| subtotal_amount / discount_amount / tax_amount / service_fee_amount | decimal(14,2) | ≥0 |
| total_amount | decimal(14,2) | ≥0 |
| amount_paid | decimal(14,2) | ≥0 — **cached** `Σ PaymentAllocation.amount`; no upper bound (Rev 1.2 §5) |
| amount_refunded | decimal(14,2) | ≥0 |
| amount_due | decimal(14,2) | generated/maintained = total − paid + adjustments |
| cost_amount | decimal(14,2) | internal margin tracking |
| coupon_id | bigint | FK `Coupon` (`SET_NULL`) |
| contact_name / contact_email / contact_phone | varchar | not null |
| special_requests | text | null |
| locale | varchar(5) | `en`, `bn` |
| source | varchar(20) | `WEB`, `ADMIN`, `PARTNER_PORTAL`, `API` |
| idempotency_key | varchar(64) | unique, null |
| expires_at | datetime | null — unpaid booking lifetime |
| confirmed_at / cancelled_at / completed_at | datetime | null |
| cancellation_policy_snapshot | json | frozen policy at booking time |
| created_at / updated_at | datetime | |

Indexes: `(status, created_at)`, `(customer_id, status)`, `(agency_id, status)`,
`(departure_date)`, `(payment_status)`, `(booking_no)`.

**`amount_due` is derived**, maintained by the payment service inside the same transaction —
not a MySQL generated column, because it depends on refunds and adjustments in other tables.

### 8.2 `BookingTraveler`

| Column | Type | Constraints |
|---|---|---|
| booking_id | bigint | FK `Booking` (`CASCADE`), indexed |
| pax_type | varchar(10) | `ADULT`, `CHILD`, `INFANT` |
| title | varchar(12) | `MR`, `MRS`, `MS`, `MISS`, `MASTER` |
| first_name / last_name | varchar(80) | not null |
| date_of_birth | date | null |
| gender | varchar(10) | null |
| nationality | char(2) | null |
| passport_number | varchar(64) | **encrypted at rest** (`SECURITY.md` §6.4) |
| passport_expiry | date | null |
| passport_issue_country | char(2) | null |
| dietary_requirements | varchar(200) | null |
| medical_notes | text | null (encrypted) |
| emergency_contact_name / phone | varchar(120) | null |
| is_lead_traveller | bool | default false |
| is_primary_applicant | bool | default false |

Service invariant: count of travelers per `pax_type` equals the booking's pax counts.
Exactly one lead traveller.

### 8.3 `BookingItem`

Line-level record of what was sold, frozen at booking time.

| Column | Type | Constraints |
|---|---|---|
| booking_id | bigint | FK `Booking` (`CASCADE`), indexed |
| item_type | varchar(16) | `PACKAGE`, `ADDON`, `UPGRADE`, `ROOM_NIGHT`, `EXTRA_BED`, `FEE`, `DISCOUNT`, `TAX`, `ADJUSTMENT` |
| package_addon_id | bigint | FK `PackageAddOn` (`SET_NULL`) |
| description / description_bn | varchar(255) | not null |
| pax_type | varchar(10) | null |
| quantity | smallint | ≥1 |
| unit_price | decimal(14,2) | |
| total_price | decimal(14,2) | |
| tax_amount | decimal(14,2) | default 0 |
| currency | char(3) | |
| display_order | smallint | |

### 8.4 `BookingStatusHistory`

Append-only.

| Column | Type | Constraints |
|---|---|---|
| booking_id | bigint | FK `Booking` (`CASCADE`), indexed |
| from_status / to_status | varchar(24) | not null |
| actor_id | bigint | FK `User` (`SET_NULL`) |
| actor_role | varchar(24) | role code at time of action |
| reason | varchar(255) | null |
| metadata | json | null |
| created_at | datetime | indexed |

### 8.5 `Cancellation`

| Column | Type | Constraints |
|---|---|---|
| booking_id | bigint | FK `Booking` (`PROTECT`), indexed |
| requested_by_id | bigint | FK `User` (`SET_NULL`) |
| requested_at | datetime | |
| reason_code | varchar(40) | `TRAVELLER_PLAN_CHANGE`, `MEDICAL`, `VISA_DENIED`, `FORCE_MAJEURE`, `OPERATOR_CANCELLED`, `OTHER` |
| reason_note | text | null |
| policy_snapshot | json | frozen tiers used |
| days_before_departure | smallint | |
| penalty_amount | decimal(14,2) | ≥0 |
| refund_amount | decimal(14,2) | ≥0 |
| currency | char(3) | |
| status | varchar(20) | `REQUESTED`, `APPROVED`, `REJECTED`, `PROCESSED` |
| approved_by_id | bigint | FK `User` (`SET_NULL`) |
| approved_at | datetime | null |
| processed_at | datetime | null |

### 8.6 `BookingDocument`

| Column | Type | Constraints |
|---|---|---|
| booking_id | bigint | FK `Booking` (`CASCADE`), indexed |
| document_type | varchar(20) | `INVOICE`, `VOUCHER`, `TICKET`, `ITINERARY`, `VISA_LETTER`, `OTHER` |
| media_asset_id | bigint | FK `cms.MediaAsset` (`PROTECT`) — private storage |
| issued_at | datetime | |
| issued_by_id | bigint | FK `User` (`SET_NULL`) |
| is_customer_visible | bool | default true |

### 8.7 `BookingNote`

Internal staff notes: `booking_id`, `author_id`, `body`, `is_pinned`, `created_at`.
Never exposed to customers or agencies.

### 8.8 `BookingRoom`

One row per room-type line of a **standalone hotel booking** (`product_type = HOTEL`). This is
the hotel analogue of `BookingItem`: it freezes what was sold, while `RoomReservation` owns the
inventory relationship.

| Column | Type | Constraints |
|---|---|---|
| booking_id | bigint | FK `Booking` (`PROTECT`), indexed |
| room_reservation_id | bigint | FK `inventory.RoomReservation` (`PROTECT`), unique |
| hotel_id | bigint | FK `Hotel` (`PROTECT`) |
| room_type_id | bigint | FK `RoomType` (`PROTECT`) |
| meal_plan_id | bigint | FK `MealPlan` (`PROTECT`) |
| check_in / check_out | date | CHECK `check_out > check_in` |
| nights | smallint | ≥1 |
| rooms_count | smallint | ≥1 |
| adults / children / infants | smallint | |
| guest_name | varchar(160) | null — lead guest for this room line |
| nightly_rate_snapshot | json | copied from the reservation, never re-read |
| room_total / tax_amount / total_amount | decimal(14,2) | ≥0 |
| currency | char(3) | FK `Currency` |
| cancellation_policy_snapshot | json | resolved hotel/room policy at booking time |
| special_requests | text | null |
| display_order | smallint | |

Index: `(booking_id)`, `(hotel_id, check_in)`.

`BookingRoom` rows are immutable after `CONFIRMED`; a room change is a cancel-and-rebook of the
affected room line, not an in-place edit.

### 8.9 Booking ERD

```mermaid
erDiagram
    USER ||--o{ BOOKING : places
    AGENCY |o--o{ BOOKING : resells
    PACKAGEVERSION ||--o{ BOOKING : sold_as
    PACKAGEAVAILABILITY |o--o{ BOOKING : departs_on
    QUOTE |o--o| BOOKING : converts_to
    BOOKING ||--|{ BOOKINGTRAVELER : includes
    BOOKING ||--o{ BOOKINGITEM : itemized
    BOOKING ||--o{ BOOKINGSTATUSHISTORY : audited
    BOOKING |o--o{ CANCELLATION : cancelled_by
    BOOKING ||--o{ BOOKINGDOCUMENT : issues
    BOOKING ||--o{ BOOKINGNOTE : annotated
    BOOKING ||--o| PRICESNAPSHOT : priced_by

    BOOKING {
        bigint id PK
        varchar booking_no UK
        varchar status
        varchar payment_status
        bigint customer_id FK
        bigint agency_id FK
        bigint version_id FK
        date departure_date
        decimal total_amount
        decimal amount_paid
        char currency
        varchar idempotency_key UK
    }
    BOOKINGTRAVELER {
        bigint id PK
        bigint booking_id FK
        varchar pax_type
        varchar first_name
        varchar passport_number
    }
    BOOKINGITEM {
        bigint id PK
        bigint booking_id FK
        varchar item_type
        smallint quantity
        decimal unit_price
        decimal total_price
    }
```

---

## 9. Quote module (`quotes`)

### 9.1 `QuoteRequest`

| Column | Type | Constraints |
|---|---|---|
| public_id | char(36) | unique |
| reference | varchar(24) | unique (`ATL-Q-2026-000045`) |
| customer_id | bigint | FK `User` (`SET_NULL`) |
| agency_id | bigint | FK `Agency` (`SET_NULL`) |
| package_id | bigint | FK `Package` (`SET_NULL`) — null for fully custom |
| destination_ids | M2M → `Destination` | |
| status | varchar(20) | `NEW`, `UNDER_REVIEW`, `OFFER_SENT`, `NEGOTIATION`, `ACCEPTED`, `DECLINED`, `EXPIRED`, `CANCELLED` |
| contact_name / contact_email / contact_phone | varchar | not null |
| preferred_departure_date / preferred_return_date | date | null |
| date_flexibility_days | smallint | default 0 |
| adults / children / infants | smallint | |
| budget_amount | decimal(14,2) | null |
| budget_currency | char(3) | null |
| requirements | text | null |
| source | varchar(20) | `WEB`, `ADMIN`, `PARTNER_PORTAL` |
| assigned_to_id | bigint | FK `User` (`SET_NULL`) |
| first_response_at / closed_at | datetime | null |
| created_at / updated_at | datetime | |

Index: `(status, created_at)`, `(assigned_to_id, status)`.

### 9.2 `Quote`

| Column | Type | Constraints |
|---|---|---|
| public_id | char(36) | unique |
| quote_request_id | bigint | FK `QuoteRequest` (`PROTECT`), indexed |
| revision_no | smallint | ≥1 |
| status | varchar(16) | `DRAFT`, `SENT`, `ACCEPTED`, `DECLINED`, `EXPIRED`, `SUPERSEDED` |
| version_id | bigint | FK `PackageVersion` (`PROTECT`, null for fully custom) |
| currency | char(3) | |
| fx_rate | decimal(20,10) | |
| adults / children / infants | smallint | |
| departure_date / return_date | date | |
| subtotal_amount / discount_amount / tax_amount / service_fee_amount / total_amount | decimal(14,2) | |
| cost_amount | decimal(14,2) | |
| valid_until | datetime | indexed |
| terms / terms_bn | text | null |
| internal_notes | text | null |
| created_by_id | bigint | FK `User` (`SET_NULL`) |
| sent_at / accepted_at / declined_at | datetime | null |
| booking_id | bigint | FK `Booking` (`SET_NULL`) |

Unique: `(quote_request_id, revision_no)`.
Service invariant: accepting a quote supersedes all other open quotes on the request.

### 9.3 `QuoteLineItem`

`quote_id` (`CASCADE`), `item_type` (`PACKAGE`, `HOTEL`, `TRANSPORT`, `ACTIVITY`, `MEAL`,
`GUIDE`, `SERVICE_FEE`, `DISCOUNT`, `TAX`, `OTHER`), `description`, `description_bn`,
`quantity`, `unit_price`, `total_price`, `currency`, `display_order`,
nullable typed references (`hotel_id`, `activity_id`, `transport_option_id`).

### 9.4 `QuoteMessage`

`quote_request_id` (`CASCADE`), `author_id` (`SET_NULL`), `author_type`
(`CUSTOMER`, `AGENCY`, `STAFF`), `body`, `is_internal`, `created_at`.

### 9.5 Quote ERD

```mermaid
erDiagram
    USER |o--o{ QUOTEREQUEST : submits
    AGENCY |o--o{ QUOTEREQUEST : submits
    PACKAGE |o--o{ QUOTEREQUEST : about
    QUOTEREQUEST ||--o{ QUOTE : offered_as
    QUOTEREQUEST ||--o{ QUOTEMESSAGE : discusses
    QUOTE ||--|{ QUOTELINEITEM : itemized
    QUOTE ||--o| BOOKING : becomes
    QUOTE ||--o| PRICESNAPSHOT : frozen_as

    QUOTEREQUEST {
        bigint id PK
        varchar reference UK
        varchar status
        bigint customer_id FK
        bigint agency_id FK
        date preferred_departure_date
        smallint adults
    }
    QUOTE {
        bigint id PK
        bigint quote_request_id FK
        smallint revision_no
        varchar status
        decimal total_amount
        datetime valid_until
    }
```

---

## 10. Payments module (`payments`)

### 10.1 `PaymentProvider`

| Column | Type | Constraints |
|---|---|---|
| code | varchar(40) | unique (`BKASH`, `CARD_GATEWAY`, `BANK_TRANSFER`, `CASH`, `OFFICE_COUNTER`) |
| name | varchar(120) | |
| provider_type | varchar(20) | `ONLINE`, `MANUAL`, `OFFLINE` |
| supports_refund | bool | |
| supported_currencies | varchar(120) | comma codes |
| is_active | bool | indexed |
| config | json | **non-secret** settings only; secrets come from env |
| display_order | smallint | |

### 10.2 `Payment`

| Column | Type | Constraints |
|---|---|---|
| public_id | char(36) | unique |
| payment_no | varchar(24) | unique |
| booking_id | bigint | FK `Booking` (`PROTECT`), indexed |
| provider_id | bigint | FK `PaymentProvider` (`PROTECT`) |
| method | varchar(40) | e.g. `BKASH_WALLET`, `VISA`, `MASTERCARD`, `BANK_DEPOSIT` |
| direction | varchar(10) | `INBOUND`, `OUTBOUND` |
| amount | decimal(14,2) | > 0 |
| currency | char(3) | |
| amount_base | decimal(14,2) | |
| fx_rate | decimal(20,10) | |
| status | varchar(24) | `INITIATED`, `PENDING`, `UNDER_REVIEW`, `VERIFIED`, `REJECTED`, `FAILED`, `CANCELLED`, `REFUNDED`, `PARTIALLY_REFUNDED` |
| gateway_transaction_id | varchar(120) | indexed, null for manual |
| gateway_reference | varchar(120) | null |
| idempotency_key | varchar(80) | unique |
| payer_reference | varchar(120) | null (sender account, cheque no) |
| verified_by_id | bigint | FK `User` (`SET_NULL`) |
| verified_at | datetime | null |
| rejection_reason | varchar(255) | null |
| raw_response | json | null |
| created_at / updated_at | datetime | |

Unique: `(provider_id, gateway_transaction_id)` where not null — prevents double credit.
Index: `(booking_id, status)`, `(status, created_at)`.

### 10.3 `PaymentAttempt`

| Column | Type | Constraints |
|---|---|---|
| payment_id | bigint | FK `Payment` (`CASCADE`), indexed |
| attempt_no | smallint | |
| request_payload | json | |
| response_payload | json | |
| http_status | smallint | null |
| outcome | varchar(20) | `SUCCESS`, `FAILURE`, `TIMEOUT`, `ERROR` |
| created_at | datetime | |

### 10.4 `PaymentProof`

Manual payment evidence.

| Column | Type | Constraints |
|---|---|---|
| payment_id | bigint | FK `Payment` (`CASCADE`), indexed |
| media_asset_id | bigint | FK `cms.MediaAsset` (`PROTECT`) — private bucket |
| proof_type | varchar(20) | `BANK_SLIP`, `SCREENSHOT`, `RECEIPT`, `CHEQUE` |
| submitted_by_id | bigint | FK `User` (`SET_NULL`) |
| reference_number | varchar(120) | null |
| reviewed_by_id | bigint | FK `User` (`SET_NULL`) |
| reviewed_at | datetime | null |
| review_note | varchar(255) | null |

### 10.5 `Refund`

| Column | Type | Constraints |
|---|---|---|
| public_id | char(36) | unique |
| payment_id | bigint | FK `Payment` (`PROTECT`), indexed |
| booking_id | bigint | FK `Booking` (`PROTECT`), indexed |
| cancellation_id | bigint | FK `Cancellation` (`SET_NULL`) |
| amount | decimal(14,2) | > 0 |
| currency | char(3) | |
| reason | varchar(255) | |
| status | varchar(20) | `REQUESTED`, `APPROVED`, `PROCESSING`, `COMPLETED`, `FAILED`, `REJECTED` |
| gateway_refund_id | varchar(120) | null |
| requested_by_id / approved_by_id | bigint | FK `User` (`SET_NULL`) |
| approved_at / completed_at | datetime | null |
| failure_reason | varchar(255) | null |

Service invariant: `Σ refunds(completed) <= payment.amount`.

### 10.6 `Invoice`

| Column | Type | Constraints |
|---|---|---|
| invoice_no | varchar(24) | unique (`ATL-INV-2026-000123`) |
| booking_id | bigint | FK `Booking` (`PROTECT`), **indexed, not unique** — a booking has many financial documents (Rev 1.2 §6) |
| issued_to_name / issued_to_address / issued_to_email | varchar | |
| issued_to_agency_id | bigint | FK `Agency` (`SET_NULL`) |
| currency | char(3) | |
| subtotal_amount / discount_amount / tax_amount / total_amount | decimal(14,2) | |
| fiscal_year | varchar(9) | `2026-27` |
| status | varchar(16) | `DRAFT`, `ISSUED`, `PAID`, `VOID`, `CREDITED` |
| issued_at / due_at | datetime | |
| pdf_media_id | bigint | FK `cms.MediaAsset` (`SET_NULL`) |
| credited_by_invoice_id | bigint | FK self (`SET_NULL`) |

Unique: `(fiscal_year, invoice_no)`; sequence generated from `SequenceCounter`.

### 10.7 `WebhookEvent`

| Column | Type | Constraints |
|---|---|---|
| provider_code | varchar(40) | |
| event_id | varchar(160) | **unique per provider** |
| event_type | varchar(80) | |
| signature_valid | bool | |
| payload | json | |
| headers | json | |
| status | varchar(16) | `RECEIVED`, `PROCESSED`, `IGNORED`, `FAILED` |
| processed_at | datetime | null |
| error | text | null |
| received_at | datetime | indexed |

Unique: `(provider_code, event_id)` — the idempotency backbone for webhooks.

### 10.8 `LedgerEntry`

Append-only double-entry ledger for booking money movement.

| Column | Type | Constraints |
|---|---|---|
| entry_no | bigint | autoincrement (ordering) |
| booking_id | bigint | FK `Booking` (`PROTECT`, null) |
| payment_id / refund_id | bigint | nullable FKs (`SET_NULL`) |
| agency_id | bigint | FK `Agency` (`SET_NULL`) |
| account | varchar(40) | `CUSTOMER_RECEIVABLE`, `REVENUE`, `TAX_PAYABLE`, `AGENCY_PAYABLE`, `GATEWAY_CLEARING`, `REFUND_PAYABLE` |
| direction | varchar(6) | `DEBIT`, `CREDIT` |
| amount | decimal(14,2) | > 0 |
| currency | char(3) | |
| amount_base | decimal(14,2) | |
| memo | varchar(255) | |
| created_at | datetime | indexed |

Service invariant: for each `transaction_group` (a UUID column), `Σ debit == Σ credit`.

### 10.9 `SequenceCounter`

`key` (unique, e.g. `booking_no:2026`), `prefix`, `current_value`, `reset_policy`
(`NEVER`, `ANNUAL`, `MONTHLY`). Locked with `select_for_update()`.

### 10.10 Payments ERD

```mermaid
erDiagram
    BOOKING ||--o{ PAYMENT : settled_by
    PAYMENTPROVIDER ||--o{ PAYMENT : routes
    PAYMENT ||--o{ PAYMENTATTEMPT : attempted
    PAYMENT ||--o{ PAYMENTPROOF : evidenced
    PAYMENT ||--o{ REFUND : refunded
    BOOKING ||--o| INVOICE : invoiced
    CANCELLATION |o--o{ REFUND : triggers
    BOOKING |o--o{ LEDGERENTRY : posts
    AGENCY |o--o{ LEDGERENTRY : owes
    WEBHOOKEVENT }o--o| PAYMENT : confirms

    PAYMENT {
        bigint id PK
        varchar payment_no UK
        bigint booking_id FK
        decimal amount
        varchar status
        varchar idempotency_key UK
        varchar gateway_transaction_id
        datetime verified_at
    }
    REFUND {
        bigint id PK
        bigint payment_id FK
        decimal amount
        varchar status
    }
    INVOICE {
        bigint id PK
        varchar invoice_no UK
        bigint booking_id FK
        decimal total_amount
        varchar status
    }
```

---

## 11. Partner module (`partners`)

### 11.1 `Agency`

| Column | Type | Constraints |
|---|---|---|
| public_id | char(36) | unique |
| code | varchar(20) | unique (`AG-DHK-0042`) |
| name | varchar(180) | not null |
| slug | varchar(200) | unique |
| status | varchar(20) | `PENDING`, `UNDER_REVIEW`, `APPROVED`, `SUSPENDED`, `REJECTED`, `CLOSED` |
| tier | varchar(20) | `BRONZE`, `SILVER`, `GOLD`, `PLATINUM` |
| country_id | bigint | FK `Country` (`PROTECT`) |
| city / address | varchar/text | null |
| contact_name / contact_email / contact_phone | varchar | not null |
| trade_license_no | varchar(80) | null |
| tax_id | varchar(80) | null |
| billing_mode | varchar(12) | `RESELLER` (Atlas invoices the agency at net rate), `AGENT` (client pays Atlas list price; Atlas pays commission). Default `RESELLER` |
| default_currency | char(3) | FK `Currency` |
| commission_type | varchar(12) | `PERCENT`, `FLAT` |
| commission_value | decimal(14,2) | default 0 |
| markup_type | varchar(12) | `PERCENT`, `FLAT` |
| markup_value | decimal(14,2) | default 0 |
| credit_limit | decimal(14,2) | default 0 |
| outstanding_balance | decimal(14,2) | default 0 (maintained by ledger service) |
| payment_terms_days | smallint | default 0 (0 = prepaid) |
| approved_at / approved_by_id | datetime / bigint | |
| rejection_reason | varchar(255) | null |
| notes | text | null |
| is_deleted | bool | default false |

Index: `(status)`, `(tier)`.

### 11.2 `AgencyMember`

| Column | Type | Constraints |
|---|---|---|
| agency_id | bigint | FK `Agency` (`CASCADE`), indexed |
| user_id | bigint | FK `User` (`CASCADE`), indexed |
| member_role | varchar(16) | `OWNER`, `MANAGER`, `AGENT`, `FINANCE` |
| is_active | bool | default true |
| booking_limit_amount | decimal(14,2) | null — per-booking cap for AGENT |
| can_view_financials | bool | default false |
| invited_by_id | bigint | FK `User` (`SET_NULL`) |
| joined_at | datetime | |

Unique: `(agency_id, user_id)`.
Service invariant: at least one active `OWNER` per agency.

### 11.3 `AgencyPriceRule`

| Column | Type | Constraints |
|---|---|---|
| agency_id | bigint | FK `Agency` (`CASCADE`), indexed |
| scope | varchar(16) | `GLOBAL`, `PACKAGE`, `DESTINATION`, `CATEGORY` |
| package_id / destination_id | bigint | nullable FKs (`CASCADE`) |
| rule_type | varchar(20) | `COMMISSION_PERCENT`, `COMMISSION_FLAT`, `MARKUP_PERCENT`, `MARKUP_FLAT`, `OVERRIDE_PRICE` |
| value | decimal(14,2) | |
| currency | char(3) | null for percent |
| valid_from / valid_to | date | |
| priority | smallint | higher wins |
| is_active | bool | |

### 11.4 `AgencyLedgerEntry`

| Column | Type | Constraints |
|---|---|---|
| agency_id | bigint | FK `Agency` (`PROTECT`), indexed |
| entry_type | varchar(24) | `BOOKING_CHARGE`, `COMMISSION_EARNED`, `PAYMENT_RECEIVED`, `REFUND`, `ADJUSTMENT`, `CREDIT_NOTE`, `OPENING_BALANCE` |
| booking_id | bigint | FK `Booking` (`SET_NULL`) |
| payment_id | bigint | FK `Payment` (`SET_NULL`) |
| amount | decimal(14,2) | signed: positive increases what agency owes |
| currency | char(3) | |
| balance_after | decimal(14,2) | running balance, per agency per currency |
| reference | varchar(120) | |
| memo | varchar(255) | |
| created_by_id | bigint | FK `User` (`SET_NULL`) |
| created_at | datetime | indexed |

Index: `(agency_id, created_at)`.
Service invariant: `balance_after` must equal previous `balance_after + amount` under the
same agency lock; recomputable from the full entry list as a consistency check.

### 11.5 `AgencyDocument`

`agency_id`, `media_asset_id` (private), `document_type` (`TRADE_LICENSE`, `TIN`, `BIN`,
`BANK_STATEMENT`, `OWNER_ID`, `OTHER`), `expires_at`, `status`
(`PENDING`, `VERIFIED`, `REJECTED`, `EXPIRED`), `reviewed_by_id`, `review_note`.

### 11.6 `AgencyInvitation`

`agency_id`, `email`, `member_role`, `token` (unique, hashed), `expires_at`, `accepted_at`,
`invited_by_id`.

### 11.7 Partner ERD

```mermaid
erDiagram
    AGENCY ||--|{ AGENCYMEMBER : has
    USER ||--o{ AGENCYMEMBER : joins
    AGENCY ||--o{ AGENCYPRICERULE : negotiated
    AGENCY ||--o{ AGENCYLEDGERENTRY : posted
    AGENCY ||--o{ AGENCYDOCUMENT : verified_by
    AGENCY ||--o{ AGENCYINVITATION : invites
    AGENCY ||--o{ BOOKING : places
    AGENCY ||--o{ QUOTEREQUEST : submits

    AGENCY {
        bigint id PK
        varchar code UK
        varchar name
        varchar status
        varchar tier
        decimal commission_value
        decimal markup_value
        decimal credit_limit
        decimal outstanding_balance
    }
    AGENCYMEMBER {
        bigint id PK
        bigint agency_id FK
        bigint user_id FK
        varchar member_role
        bool is_active
    }
    AGENCYLEDGERENTRY {
        bigint id PK
        bigint agency_id FK
        varchar entry_type
        decimal amount
        decimal balance_after
    }
```

---

## 12. Accounts module (`accounts`)

### 12.1 `User`

Custom user model (defined in Phase 01, before any migration runs).

| Column | Type | Constraints |
|---|---|---|
| email | varchar(254) | unique, `USERNAME_FIELD` |
| password | varchar(128) | Argon2 hash |
| first_name / last_name | varchar(80) | |
| phone | varchar(20) | unique where not null |
| user_type | varchar(12) | `CUSTOMER`, `STAFF`, `AGENCY` |
| preferred_language | varchar(5) | `en` default |
| preferred_currency | char(3) | null → country default |
| timezone | varchar(64) | null → country default |
| is_active / is_staff / is_superuser | bool | |
| must_change_password | bool | default false |
| last_login_ip | varchar(45) | null |
| failed_login_count | smallint | default 0 |
| locked_until | datetime | null |
| date_joined | datetime | |

Index: `(user_type, is_active)`.

### 12.2 `CustomerProfile`

`user_id` (OneToOne, `CASCADE`), `date_of_birth`, `gender`, `nationality`,
`passport_number` (encrypted), `passport_expiry`, `default_address`, `marketing_opt_in`,
`referral_code` (unique), `loyalty_tier` (reserved, unused at GA).

### 12.3 `StaffProfile`

`user_id` (OneToOne), `employee_code` (unique), `department`, `job_title`, `phone_extension`,
`reports_to_id`, `mfa_enabled` (bool, default true for staff).

### 12.4 `LoginAttempt`

`email_attempted`, `user_id` (null), `ip_address`, `user_agent`, `was_successful`,
`failure_reason`, `created_at` (indexed). Retention 90 days.

### 12.5 Roles

Roles are Django `Group` rows plus `Permission` rows — **not** a separate model. The role
registry (`apps/accounts/roles.py`) defines the canonical codes and a
`sync_roles` management command creates/updates groups and their permission sets
idempotently. See `ROLES_PERMISSIONS.md`.

---

## 13. CMS and reviews modules

### 13.1 `MediaAsset`

Central media table used by every module (replaces per-model image tables).

| Column | Type | Constraints |
|---|---|---|
| public_id | char(36) | unique |
| file | varchar(500) | storage key |
| original_filename | varchar(255) | |
| media_type | varchar(12) | `IMAGE`, `VIDEO`, `DOCUMENT`, `PDF` |
| mime_type | varchar(120) | validated allow-list |
| file_size_bytes | bigint | ≤ configured max |
| width / height | int | null for documents |
| checksum_sha256 | char(64) | indexed — dedupe |
| alt_text / alt_text_bn | varchar(255) | required for public images |
| caption / caption_bn | varchar(500) | null |
| visibility | varchar(10) | `PUBLIC`, `PRIVATE` |
| storage_bucket | varchar(40) | `public`, `private` |
| uploaded_by_id | bigint | FK `User` (`SET_NULL`) |
| created_at | datetime | |

**Rule:** `visibility=PRIVATE` forces `storage_bucket=private`; public URLs are never
generated for private assets (`SECURITY.md` §6.4).

### 13.2 `Page`

`slug` (unique), `slug_bn`, `title`, `title_bn`, `body` (rich text), `body_bn`,
`template` (`DEFAULT`, `LANDING`, `LEGAL`, `ABOUT`, `CONTACT`), `status`, `published_at`,
`seo_*`, `is_in_sitemap`, `show_in_footer`, `display_order`, soft-delete fields.

### 13.3 `BlogPost`

`slug`, `slug_bn`, `title`, `title_bn`, `excerpt`, `excerpt_bn`, `body`, `body_bn`,
`author_id`, `category_id`, `tags` M2M, `hero_media_id`, `destination_ids` M2M,
`package_ids` M2M, `status`, `published_at`, `reading_minutes`, `view_count`, `seo_*`,
`is_featured`, soft-delete fields.

### 13.4 `BlogCategory`, `Tag`

`slug`, `name`, `name_bn`, `description`, `display_order`.

### 13.5 `Gallery`, `GalleryImage`

`Gallery`: `slug`, `title`, `title_bn`, `scope` (`DESTINATION`, `PACKAGE`, `HOTEL`,
`BLOG`, `GENERAL`), nullable FKs. `GalleryImage`: `gallery_id`, `media_asset_id`, `caption`,
`caption_bn`, `display_order`.

### 13.6 `FAQ`

`question`, `question_bn`, `answer`, `answer_bn`, `scope` (`GLOBAL`, `DESTINATION`,
`PACKAGE`, `HOTEL`, `BOOKING`), nullable FKs, `display_order`, `is_active`.

### 13.7 `MenuItem`

`menu` (`MAIN`, `FOOTER`, `ACCOUNT`, `PARTNER`), `parent_id` (self FK), `label`, `label_bn`,
`url`, `named_route`, `content_type`/`object_id` **not used** — instead explicit nullable
FKs (`page_id`, `destination_id`, `package_id`), `display_order`, `is_active`, `open_in_new_tab`.

### 13.8 `Banner`

`title`, `title_bn`, `media_asset_id`, `link_url`, `placement` (`HOMEPAGE_HERO`,
`HOMEPAGE_STRIP`, `DESTINATION_TOP`, `SIDEBAR`), `starts_at`, `ends_at`, `display_order`,
`is_active`, `target_market` (`ALL`, `B2C`, `B2B`).

### 13.9 `SiteSetting`

Singleton (pk forced to 1): `site_name`, `site_name_bn`, `tagline`, `logo_media_id`,
`favicon_media_id`, `support_email`, `support_phone`, `whatsapp_number`, `address`,
`default_currency`, `default_language`, `facebook_url`, `instagram_url`, `youtube_url`,
`linkedin_url`, `google_analytics_id`, `meta_pixel_id`, `terms_page_id`, `privacy_page_id`,
`booking_terms_page_id`, `is_maintenance_mode`, `maintenance_message`.

### 13.10 `Redirect`

`from_path` (unique), `to_path`, `status_code` (`301`, `302`), `is_active`, `hit_count`.

### 13.11 `ContactEnquiry`

`name`, `email`, `phone`, `subject`, `message`, `enquiry_type`
(`GENERAL`, `PACKAGE`, `B2B`, `SUPPORT`, `COMPLAINT`), `package_id` (null),
`status` (`NEW`, `IN_PROGRESS`, `RESOLVED`, `SPAM`), `assigned_to_id`, `resolved_at`.

### 13.12 `Review`

| Column | Type | Constraints |
|---|---|---|
| package_id | bigint | FK `Package` (`CASCADE`, null) |
| destination_id | bigint | FK `Destination` (`CASCADE`, null) |
| hotel_id | bigint | FK `Hotel` (`CASCADE`, null) |
| activity_id | bigint | FK `Activity` (`CASCADE`, null) |
| booking_id | bigint | FK `Booking` (`SET_NULL`) — proves verified purchase |
| user_id | bigint | FK `User` (`CASCADE`) |
| rating | tinyint | 1–5, CHECK |
| title | varchar(200) | |
| body | text | |
| language | varchar(5) | `en`, `bn` |
| status | varchar(16) | `PENDING`, `APPROVED`, `REJECTED`, `HIDDEN` |
| is_verified_purchase | bool | default false |
| helpful_count | int | default 0 |
| moderated_by_id | bigint | FK `User` (`SET_NULL`) |
| moderated_at / published_at | datetime | null |

CHECK: exactly one review subject is set (package | destination | hotel | activity).
Unique: `(user_id, booking_id, package_id)` — one review per booked package per user.
Index: `(package_id, status, published_at)`, `(rating)`.

### 13.13 `ReviewResponse`

`review_id` (`CASCADE`), `author_id`, `body`, `created_at`.

---

## 14. Notifications, analytics, audit

### 14.1 `NotificationTemplate`

`code` (unique per channel+language), `channel` (`EMAIL`, `SMS`, `WHATSAPP`, `IN_APP`),
`language` (`en`, `bn`), `subject`, `body_html`, `body_text`, `is_active`, `description`.

Unique: `(code, channel, language)`.

### 14.2 `Notification`

`recipient_id` (FK `User`, null for raw email), `recipient_address`, `channel`,
`template_id`, `booking_id` (null), `quote_request_id` (null), `payload` (json),
`status` (`QUEUED`, `SENT`, `FAILED`, `READ`, `CANCELLED`), `dedupe_key` (unique, null),
`sent_at`, `read_at`, `error`, `attempts`, `created_at`.

Unique: `dedupe_key` prevents duplicate sends from outbox replays.

### 14.3 `NotificationPreference`

`user_id`, `channel`, `category` (`BOOKING`, `PAYMENT`, `PROMOTION`, `SYSTEM`),
`is_enabled`. Unique: `(user_id, channel, category)`.

### 14.4 `AnalyticsEvent`

`event_name` (`package_view`, `search`, `checkout_started`, `hold_created`,
`payment_initiated`, `booking_confirmed`, `quote_requested`), `entity_type`, `entity_id`,
`user_id` (null), `session_key`, `properties` (json), `occurred_at` (indexed), `locale`.

Partition-ready: index `(event_name, occurred_at)`; retention 400 days raw.

### 14.5 `SearchQueryLog`

`query_text`, `normalized_query`, `result_count`, `filters` (json), `user_id` (null),
`session_key`, `locale`, `created_at` (indexed).

Drives the zero-result report (FR-ANL-02).

### 14.6 `DailyMetric`

`metric_date`, `metric_key` (`bookings_confirmed`, `gmv_base`, `quotes_sent`, …),
`dimension` (nullable, e.g. package id), `value_numeric` (decimal), `value_count` (int).

Unique: `(metric_date, metric_key, dimension)`.

### 14.7 `ReportExport`

`requested_by_id`, `report_type`, `parameters` (json), `status`
(`QUEUED`, `RUNNING`, `READY`, `FAILED`, `EXPIRED`), `media_asset_id`, `row_count`,
`error`, `expires_at`.

### 14.8 `AuditEvent`

Append-only. No UPDATE/DELETE permissions granted to the app user in production hardening.

| Column | Type | Constraints |
|---|---|---|
| id | bigint PK | |
| actor_id | bigint | FK `User` (`SET_NULL`) |
| actor_email | varchar(254) | denormalized — survives user deletion |
| actor_role | varchar(24) | |
| action | varchar(60) | `booking.confirm`, `payment.verify`, `package.publish`, … |
| entity_type | varchar(60) | |
| entity_id | varchar(64) | |
| before | json | changed fields only |
| after | json | changed fields only |
| ip_address | varchar(45) | |
| user_agent | varchar(255) | |
| request_id | char(36) | correlation |
| is_sensitive | bool | masks values in UI (passport, payment refs) |
| created_at | datetime | indexed |

Indexes: `(entity_type, entity_id, created_at)`, `(actor_id, created_at)`, `(action, created_at)`.

### 14.9 `OutboxEvent`

`aggregate_type`, `aggregate_id`, `event_type`, `payload` (json), `status`
(`PENDING`, `PUBLISHED`, `FAILED`), `attempts`, `available_at`, `published_at`,
`last_error`, `created_at`.

Index: `(status, available_at)`.

### 14.10 `FeatureFlag`

`code` (unique), `description`, `is_enabled`, `rollout_note`, `updated_by_id`, `updated_at`.

---

### 8.10 Hotel booking ERD

```mermaid
erDiagram
    BOOKING ||--o{ BOOKINGROOM : contains
    BOOKINGROOM ||--|| ROOMRESERVATION : secured_by
    ROOMRESERVATION }o--|| ROOMTYPE : of_type
    ROOMRESERVATION }o--|| MEALPLAN : includes
    HOTEL ||--o{ BOOKINGROOM : sold_at
    BOOKING ||--o| PRICESNAPSHOT : frozen_as
    BOOKING ||--o{ BOOKINGSTATUSHISTORY : audited_by

    BOOKING {
        bigint id PK
        varchar booking_no
        varchar product_type
        varchar status
        date departure_date
        smallint rooms_total
    }
    BOOKINGROOM {
        bigint id PK
        bigint booking_id FK
        bigint room_type_id FK
        date check_in
        date check_out
        smallint rooms_count
        decimal total_amount
    }
    ROOMRESERVATION {
        bigint id PK
        varchar public_id
        varchar status
        varchar source_type
    }
```

---

## 15. Deletion policy matrix

| Table group | Policy | Rationale |
|---|---|---|
| `Country`, `Region`, `City`, `Destination`, `Attraction` | Soft delete (`is_deleted`) | Referenced by SEO URLs; history matters |
| `Hotel`, `RoomType`, `Activity`, `Restaurant`, `MealPackage`, `Supplier` | Soft delete | Referenced by published packages |
| `HotelFacility`, `Amenity` | Soft delete when unused; `PROTECT` while linked | Reference data |
| `RoomInventoryDay` | Never deleted while `sold_rooms > 0`; pruned only after the stay date is 3 years past | Inventory history |
| `RoomInventoryBlock` | Released (`released_at`), never deleted | Explains past sell-outs |
| `RoomReservation` | **Never deleted**; ends `RELEASED`/`EXPIRED`/`CANCELLED`/`NO_SHOW` | Booking evidence |
| `RoomAllotment` | Released, never deleted | Contract evidence |
| `BookingRoom` | **Hard delete forbidden** (`PROTECT`) | Financial record |
| `PackageCostSheet`, `PackageCostComponent`, `PackagePricing` | Cascade with a **draft** version only; never with a published one | Version immutability |
| `PricingOverrideLog` | **Never deleted or edited** | Financial audit trail |
| `RoomRate`, `TransportOption`, `Transfer`, `Guide` | Soft delete | Same |
| `Package` | Soft delete only when never published | Slug/SEO retention |
| `PackageVersion` | **Never deleted** once published | Bookings FK to it |
| `PackageDay*`, `PackageTerm`, `PackageAddOn` | Cascade with draft version only; forbidden after publish | Immutability |
| `PackageAvailability` | Soft delete (`is_deleted`) | Referenced by bookings |
| `Booking`, `BookingItem`, `BookingTraveler`, `Payment`, `Refund`, `Invoice`, `LedgerEntry` | **Hard delete forbidden**; `PROTECT` everywhere | Legal and financial record |
| `Cancellation` | Never deleted | Dispute evidence |
| `Quote`, `QuoteRequest` | Never deleted; `CANCELLED`/`EXPIRED` status | Conversion analytics |
| `Agency`, `AgencyMember` | Soft delete; membership deactivated not deleted | Ledger integrity |
| `AgencyLedgerEntry` | **Never deleted**; corrections are `ADJUSTMENT` rows | Financial integrity |
| `MediaAsset` | Soft delete; referenced assets blocked from delete | Broken links |
| `Page`, `BlogPost`, `Gallery`, `FAQ`, `Banner` | Soft delete | SEO |
| `Review` | `HIDDEN`/`REJECTED` status, never deleted | Moderation audit |
| `Notification`, `AnalyticsEvent`, `SearchQueryLog` | Hard delete by retention job | Volume |
| `AuditEvent`, `WebhookEvent` | Retention only (min 2 years), never edited | Compliance |
| `User` | Deactivate (`is_active=False`); anonymize PII on GDPR-style request | Legal |
| `LoginAttempt` | Hard delete after 90 days | Volume |

`PROTECT` (not `CASCADE`) on every FK that points *at* a financial or published row means
an accidental `DELETE` fails loudly instead of silently destroying history.

---

## 16. Index catalogue (beyond FKs and uniques)

| Table | Index | Serves |
|---|---|---|
| `Package` | `(status, visibility, is_featured)` | Homepage and listing default sort |
| `Package` | `(primary_destination_id, status)` | Destination page package grid |
| `Package` | `(duration_days)` | Duration filter |
| `PackageVersion` | `(package_id, status)` | Current-version resolution |
| `PackageAvailability` | `(version_id, departure_date, status)` | Departure calendar |
| `PackageAvailability` | `(departure_date, status)` | Global upcoming departures |
| `AvailabilityHold` | `(expires_at, released_at)` | Release sweep |
| `Booking` | `(status, created_at)` | Admin queues, dashboards |
| `Booking` | `(customer_id, status)` | Customer dashboard |
| `Booking` | `(agency_id, status)` | Partner dashboard |
| `Booking` | `(departure_date)` | Departure ops list |
| `Payment` | `(status, created_at)` | Finance verification queue |
| `Payment` | `(booking_id, status)` | Booking payment panel |
| `AgencyLedgerEntry` | `(agency_id, created_at)` | Statement generation |
| `Review` | `(package_id, status, published_at)` | Package detail reviews |
| `AuditEvent` | `(entity_type, entity_id, created_at)` | Record history drawer |
| `Notification` | `(status, created_at)` | Retry queue |
| `AnalyticsEvent` | `(event_name, occurred_at)` | Funnel reports |
| `Destination` | `(status, is_featured, display_order)` | Country/destination pages |
| `Hotel` | `(destination_id, status, star_rating)` | Hotel listing and filters |
| `RoomInventoryDay` | `(room_type_id, stay_date)` (unique) | Nightly availability and locking |
| `RoomInventoryDay` | `(stay_date, room_type_id)` | Date-range availability scans |
| `RoomReservation` | `(room_type_id, check_in, check_out, status)` | Availability recomputation |
| `RoomReservation` | `(expires_at, status)` | Hold expiry sweep |
| `BookingRoom` | `(booking_id)`, `(hotel_id, check_in)` | Voucher render, arrival list |
| `PackageCostComponent` | `(cost_sheet_id, component_type)` | Pricing workspace render |
| `PricingOverrideLog` | `(version_id, created_at)` | Override history per version |

**Full-text indexes (MySQL `FULLTEXT`, `ngram` parser for Bengali):** on
`Package(title, summary, description)`, `Destination(name, description)`,
`Activity(name, description)`, `BlogPost(title, excerpt, body)`.
Limitation documented in `DECISIONS.md` ADR-011 — DB full-text is a GA stopgap, and
Bengali relevance is expected to be weak; the search UI degrades to filtered listing.

---

## 17. Data volume estimates (year 1)

| Table | Rows | Growth driver |
|---|---|---|
| `Country` / `Region` / `City` / `Destination` | 100 / 400 / 2,000 / 800 | Manual |
| `Attraction` | 5,000 | Manual |
| `Hotel` / `RoomType` / `RoomRate` | 3,000 / 9,000 / 60,000 | Manual + seasons |
| `Activity` / `ActivitySchedule` | 2,000 / 40,000 | Manual |
| `Package` / `PackageVersion` | 5,000 / 12,000 | Revisions |
| `PackageDay` | 40,000 | × 7 days avg |
| `PackageDay*` components | 150,000 | × 4 rows/day avg |
| `PackageAvailability` | 200,000 | Departures |
| `Booking` | 250,000 | 1,000/day peak × 250 days |
| `BookingRoom` | 120,000 | ~30% hotel bookings × 1.5 room lines |
| `RoomInventoryDay` | 6,600,000 | 9,000 room types × 730-day horizon |
| `RoomReservation` | 400,000 | Package + standalone + allotment pre-holds |
| `RoomAllotment` | 20,000 | Per departure / agency block |
| `PackageCostComponent` | 700,000 | ~60 components × 12,000 versions |
| `PricingOverrideLog` | 50,000 | Manual adjustments |
| `BookingTraveler` | 600,000 | 2.4 pax avg |
| `Payment` | 300,000 | Multi-attempt |
| `AuditEvent` | 3,000,000 | Every admin mutation |
| `AnalyticsEvent` | 30,000,000 | Traffic |

Largest tables are append-only and index-light, which keeps the working set in memory.
No partitioning needed at year 1; `AnalyticsEvent` and `AuditEvent` are the first
partitioning candidates (by month) if growth exceeds projection.

---

## 18. Migration strategy

1. **Phase 01 first migration must define `accounts.User`.** The custom user model cannot be
   swapped after the initial migration is applied. This is the single most expensive
   mistake to reverse, so it is the first thing built.
2. One app per migration series; no cross-app migration dependencies beyond declared FKs.
3. Reference data (currencies, meal plans, roles, tax rules baseline, amenities) is loaded
   by **data migrations**, idempotent and reversible, not fixtures.
4. No demo bookings, no fake customers, no sample packages in migrations. Sample content is
   a separate `seed_demo` management command, disabled by default and never run in
   production.
5. Every migration is reviewed for lock risk: adding an index on a large table in production
   uses `ALGORITHM=INPLACE, LOCK=NONE` (documented for Phase 07+; not needed locally).

---

## 19. Consistency checks (scheduled)

| Check | Query | Action on failure |
|---|---|---|
| Availability drift | `booked_count` vs `COUNT(confirmed bookings)` per departure | Alert; reconcile |
| Ledger balance | `Σ debit − Σ credit` per transaction group ≠ 0 | Alert; block settlement |
| Agency balance | `Agency.outstanding_balance` vs `SUM(ledger.amount)` | Alert; recompute |
| Invoice sequence | gaps or duplicates per fiscal year | Alert |
| Orphan holds | holds expired > 24h and not released | Release and log |
| Price snapshot integrity | `input_hash` recomputed ≠ stored | Alert (investigate, never rewrite) |
| Published version mutation | `updated_at > published_at` on a published version's children | Alert (immutability breach) |
| Room counter drift | `sold_rooms`/`held_rooms` vs `SUM(RoomReservation)` per night | Alert; repair only via audited service |
| Overbooked night | `held + sold + blocked > total_rooms` for any night | Block new sales; alert ops |
| Orphan room holds | `HELD` reservations past `expires_at` | Release and log |
| Allotment not released | `ACTIVE` allotment whose `release_days_before` window has passed | Release, notify inventory manager |
| Cost sheet drift | `Σ PackageCostComponent.effective_amount ≠ PackageCostSheet.final_cost_total` | Alert; block publish until recalculated |
| Missing override reason | `PricingOverrideLog.reason` empty for a manual adjustment | Alert (compliance breach) |

These run as Celery maintenance tasks and are specified as tests in
`TESTING_STRATEGY.md` §7.


---

## Appendix R. Remediation schema changes (2026-11-30)

### accounts.0003 — MFA and email verification

| Table | Columns | Notes |
|---|---|---|
| `accounts_totpdevice` | `user_id` (unique, FK), `secret`, `confirmed_at`, `last_counter`, `created_at` | One device per user. `last_counter` implements TOTP replay protection. |
| `accounts_recoverycode` | `user_id` (FK), `code_hash` (unique), `created_at`, `used_at` | Codes are stored as SHA-256 hashes and consumed once. |
| `accounts_emailverificationtoken` | `user_id` (FK), `selector` (unique), `token_hash`, `created_at`, `expires_at`, `used_at` | The raw secret is never stored; lookup is by selector. |

### bookings.0002 — one booking per quote

`bookings_booking.quote` changed from `ForeignKey` to `OneToOneField`
(`unique` index). Existing rows are safe only if no quote already has two
bookings. The migration was applied to the development database after checking
for duplicates; a production rollout must run the same check first:

```sql
SELECT quote_id, COUNT(*) FROM bookings_booking
WHERE quote_id IS NOT NULL GROUP BY quote_id HAVING COUNT(*) > 1;
```

If any row is returned, resolve those bookings manually before migrating; the
new index will otherwise fail and the migration will roll back cleanly.

### Indexes and constraints
No data was rewritten. All CHECK constraints were re-declared with the Django 5.2
`condition=` argument; the generated SQL is unchanged and
`makemigrations --check` reports no pending work.


## Appendix S. Round-2 schema change (2026-11-30)

`accounts.0004_alter_totpdevice_secret_length` widens
`accounts_totpdevice.secret` from 64 to 255 characters to hold
`fernet:v1:`-prefixed ciphertext. No data is rewritten by the migration.

After deploying with `TOTP_ENCRYPTION_KEY`, migrate legacy plaintext rows:

```bash
python manage.py encrypt_totp_secrets --dry-run
python manage.py encrypt_totp_secrets
```

Existing plaintext values remain readable during the transition because the
decryptor recognises non-prefixed rows; every subsequent save writes ciphertext.
`TOTP_ENCRYPTION_KEY_OLD` allows reading rows encrypted with the previous key
during a rotation. Losing all keys makes the values unrecoverable.
