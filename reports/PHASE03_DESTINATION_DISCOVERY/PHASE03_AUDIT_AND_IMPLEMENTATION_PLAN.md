# Phase 03 — Destination Discovery & Travel Content
## Read-Only Audit and Implementation Plan

**Project:** Atlas Travel Marketplace  
**Document:** PHASE03-AUDIT-001  
**Date:** 2026-12-08  
**Type:** Read-only audit and implementation plan. No source code, schema, template, API, booking rule or pricing rule was changed.  
**Verified baseline:** branch `freebuff/ece2a8e4f2c60ec51861a15a`, HEAD `dd3285f27d1e2ba4af7b67e52c48abe85e103029`  
**Working tree:** no tracked modifications; only untracked Phase 02 delivery ZIPs and `qa_artifacts/` screenshots remain.  
**Product direction:** package-led travel discovery and booking/enquiry marketplace inspired by Tripoto. Packages are the commercial product. Hotels and flights are package components or package information, never independent live booking products.

**Classification key**

| Code | Meaning |
|---|---|
| **KEEP** | Working and aligned; preserve as-is or with no behavioural change. |
| **IMPROVE** | Existing capability is useful but incomplete, shallow or not surfaced well. |
| **BUILD** | Capability does not exist and must be created. |
| **OWNER APPROVAL REQUIRED** | Requires an explicit owner decision before implementation (scope, schema, IA, media policy, content operations or commercial rule). |

---

## 1. Current architecture audit

### 1.1 Repository and application map

| Area | Current location | Current state |
|---|---|---|
| Destination domain | `apps/destinations/` | Implemented: `Country`, `Region`, `City`, `DestinationCategory`, `Destination`, `Attraction`; list/detail web views and API; admin; sitemap entries. |
| Package domain | `apps/packages/` | Implemented: `Package`, `PackageVersion`, `PackageDay`, hotel/transport/activity/meal/guide components, departures, costing and pricing. Versioned and immutable once published. |
| Experiences master data | `apps/experiences/` | `Guide`, `GuideAvailability`, `ActivityCategory`, `Activity`, `Restaurant` exist with admin auto-registration. No storefront views, URLs or templates. |
| CMS/content | `apps/cms/` | Registered in `INSTALLED_APPS`, but `models.py`, `admin.py`, `services.py` are empty and `migrations/` contains only `__init__.py`. No models, routes, templates or public content. |
| Reviews | `apps/reviews/` | Empty scaffold; outside Phase 03 scope. |
| SEO helpers | `apps/core/seo.py`, `apps/core/sitemaps.py` | Canonical URLs, hreflang, JSON-LD breadcrumbs, XML sitemap, robots.txt. Destination and package detail URLs are included. |
| Design system | `static/css/atlas.css` | Mature tokens and components: cards, chips, hero, prose, buttons, forms, responsive and reduced-motion handling. |
| Navigation | `templates/base.html` | Phase 02 primary nav: Home, Destinations, Packages, Request a quote. Hotels removed from primary nav; footer keeps a low-emphasis “Hotel stays” link. |

### 1.2 Live catalogue state (read-only query)

| Record | Count | Observation |
|---|---:|---|
| Countries | 2 | Small seeded catalogue. |
| Destinations | 2 | Both active and featured. |
| Destinations with `hero_image` | 0 | No destination imagery exists in the current database/media. |
| Destination categories | 2 | Categories exist but are not used for landing sections. |
| Attractions | 2 | Attraction descriptions are English-only and images are not rendered on the destination page. |
| Activities | 0 | No bookable experiences; no public experience surface. |
| Guides / restaurants | 0 / 0 | Master data only. |
| Packages | 2 | Both published. |
| Package days | 9 | Day-level content exists. |
| CMS content | 0 | No content models exist. |

This is a seeded/demo catalogue, not a content-complete production catalogue. The implementation must therefore provide a credible empty state and a content-operations path, not assume rich seeded media.

### 1.3 Destination discovery — current behaviour

| Capability | Current implementation | Assessment | Classification |
|---|---|---|---|
| Destination list | `apps/destinations/views.py::destination_list`, `templates/destinations/list.html` | Search by `q`; filter by `domestic` (`1`/`0`); filter by category slug; page size 12. Cards show country, domestic badge, name, short description and optional `hero_image` with a letter placeholder. | **KEEP** |
| Destination detail | `apps/destinations/views.py::destination_detail`, `templates/destinations/detail.html` | Shows country/region, name, short description, season, temperature, categories, About, attractions, hotels, and a quote CTA. | **IMPROVE** |
| Related packages on destination | Not rendered in the web template. `apps/destinations/api_views.py` exposes `related_packages` only in the API detail serializer. | The most important package-led connection is missing from the customer-facing destination page. | **BUILD** |
| Related/sibling destinations | View loads `sibling_destinations`, but `templates/destinations/detail.html` never renders it. | Dead context; no onward discovery. | **IMPROVE** |
| Popular destinations | No explicit concept. `Destination.is_featured` and `sort_order` exist; `Country.is_popular` exists but is not used by destination discovery. | “Featured” and “popular” are conflated. | **IMPROVE** |
| Domestic / international discovery | A single `domestic` query parameter and select control. | Functional, but no dedicated domestic/international landing experience, chips or editorial sections. | **IMPROVE** |
| Destination categories | `DestinationCategory` M2M; list filter works. | Categories are not exposed as a browse experience; no icons/descriptions on cards. | **IMPROVE** |
| Destination search | `apps/destinations/services.py::search_destinations` searches name, Bengali name, country, city, short descriptions. | Good baseline; does not search attractions, activities or guide content. | **IMPROVE** |
| Destination images | `Destination.hero_image` ImageField; `Attraction.image` ImageField. No gallery model. `templates/destinations/list.html` has a letter fallback; homepage does not. | No image pipeline, focal point, alt text field, gallery or responsive variants. Current DB has zero hero images. | **IMPROVE** |
| Destination SEO | `Destination.meta_title`, `meta_description` exist. Detail view ignores `meta_title` and hardcodes `"%(place)s travel guide"`; uses short description or `meta_description` for the description. Sitemap includes destination URLs. | Metadata fields are underused; no `TouristDestination` structured data. | **IMPROVE** |
| Destination API | `apps/destinations/api_urls.py`, `api_views.py`, `serializers.py` | List supports `q`, `domestic`, `category`, `country`, `featured`; detail includes attractions, related destinations and related packages. | **KEEP** (contract preserved) |
| Destination admin | `apps/destinations/admin.py` | Manages countries, regions, cities, categories, destinations and attractions; destination fieldsets cover content, map, publication and SEO; `filter_horizontal` categories; attraction inline. | **IMPROVE** |
| Destination tests | No dedicated destination test module. `tests/test_seo.py` covers destination metadata and sitemap inclusion. | Discovery, filtering, related packages and empty states are not covered. | **BUILD** (test coverage) |

### 1.4 Travel content / CMS audit

| Capability | Current state | Assessment | Classification |
|---|---|---|---|
| CMS application | `apps/cms/` is an empty registered app (`apps/cms/apps.py` only). `apps/core/roles.py` already grants `CONTENT_MANAGER` and `ADMIN` full `cms` access. | No content models, admin, URLs, templates, services or migrations. | **BUILD** |
| Pages (About, Contact, legal) | No `Page` model or routes. | Out of the narrow Phase 03 travel-content scope but relevant to the planned CMS. | **OWNER APPROVAL REQUIRED** |
| Blog / travel guides | No `BlogPost`, `BlogCategory` or `Tag`. | Must be built. The planned schema already exists in `docs/DATABASE_DESIGN.md` §13.2–13.4. Do not invent a parallel content system. | **BUILD** |
| Media assets | No central `MediaAsset`. Destination/package/attraction images use per-model `ImageField`. `apps/core/files.py` provides private-document validation and image re-encoding for KYC, not public editorial media. | A central media library is planned but not implemented. Phase 03 needs a minimal public-image path first. | **OWNER APPROVAL REQUIRED** |
| Travel tips / best time to visit | No content model. `Destination.best_season` is a single free-text field and `average_temp_c` a single integer. | Can start with destination fields, but rich “best time to visit” content needs editorial content. | **BUILD** |
| Featured content | Only `is_featured` flags on Destination, Package, Activity. No editorial homepage slots, banner or menu model. | Sufficient for a first phase; a general CMS banner/menu system is a later scope. | **IMPROVE** |
| Publication workflow | Destinations use `is_active`; packages use versioned publish/archive; no CMS draft/review/publish workflow. | Guides need a status/published_at workflow with SEO completeness checks. | **BUILD** |
| SEO for content | No guide metadata, sitemap entries, Article structured data or hreflang entries. | Must be designed with the guide model, not added later. | **BUILD** |
| Bilingual content | Destinations and packages have `_bn` fields and `apps/core/i18n.py` helpers. `Attraction` has no Bengali description; `DestinationCategory` has no Bengali description; `best_season` is not bilingual. | Guide models must include Bengali fields and fallback to English. | **IMPROVE** |

### 1.5 Itinerary experience audit

| Capability | Current model / template | Assessment | Classification |
|---|---|---|---|
| Day-by-day itinerary | `PackageDay` (`day_number`, `title`/`title_bn`, `description`/`description_bn`, `meals_included`, `overnight_at`, `notes`); `templates/packages/detail.html` renders day number, title, description and overnight only. | The data is richer than the presentation: meals and notes are not rendered. | **IMPROVE** |
| Activities | `PackageActivityComponent` links an `Activity` to a version and `day_number`. Not rendered on the package page. | Data exists; no customer-facing activity experience. | **BUILD** (presentation) |
| Transport | `PackageTransportComponent` links a transport service to a version and `day_number`. Not rendered. | Data exists; no transfer/flight information in the itinerary. | **BUILD** (presentation) |
| Meals | `PackageMealComponent` links restaurant/meal type to a version and `day_number`; `PackageDay.meals_included` also exists. Not rendered. | Duplicate-but-complementary data; presentation must choose a clear source and avoid contradiction. | **IMPROVE** |
| Guides | `PackageGuideComponent` links a guide to a day range. Not rendered. | Data exists; no “your guide” section. | **BUILD** (presentation) |
| Accommodation | `PackageHotelComponent` plus `templates/packages/detail.html` “Where you stay”. | Works and should be preserved. | **KEEP** |
| Inclusions / exclusions | `Package.inclusions` / `exclusions` JSON lists and `display_*` helpers; rendered as comma-separated text. | Functional but visually weak; should become scannable lists/chips. | **IMPROVE** |
| Itinerary admin | `PackageDayInline` exposes only `day_number`, `title`, `meals_included`, `overnight_at`. `description`, `description_bn` and `notes` are not editable in the inline; `PackageDay` is not separately registered. | Admins cannot author the day narrative that customers see. | **IMPROVE** |
| Itinerary schema | Existing `PackageDay` and component tables. | Preserve exactly; do not create a duplicate itinerary engine. | **KEEP** |

### 1.6 Package discovery integration audit

| Connection | Current state | Assessment | Classification |
|---|---|---|---|
| Destination → related packages | API detail exposes `related_packages`; web detail does not. | Missing primary commercial path. | **BUILD** |
| Package → destination information | `templates/packages/detail.html` renders destination chips as plain `<span>` elements, not links. | Customers cannot move from a package to its destination guide. | **IMPROVE** |
| Package → travel inspiration | No related guides; `apps/cms/` is empty. | Must be added after guides exist. | **BUILD** |
| Guide → destinations | No guide model. Planned `BlogPost.destination_ids` M2M supports it. | Build relationship in the planned CMS model. | **BUILD** |
| Guide → packages | No guide model. Planned `BlogPost.package_ids` M2M supports it. | Build relationship in the planned CMS model. | **BUILD** |
| Homepage → destinations / guides | Homepage loads four featured destinations and six packages. “Travel inspiration” currently reuses packages 3–6, not editorial content. | Package-only placeholder; needs real guide content when available. | **IMPROVE** |

### 1.7 Admin / CMS capability audit

| Capability | Destination admin | Package admin | CMS admin |
|---|---|---|---|
| Create/edit destinations | Yes (`DestinationAdmin`). | — | — |
| Destination images | `hero_image` field; attraction image only on standalone Attraction admin, not the destination inline. No gallery. | Package `hero_image`. | None. |
| Travel guides | None. | None. | No models/admin. |
| Featured content | `is_featured`, `sort_order` on Destination. | `is_featured`, `sort_order` on Package. | No editorial slots. |
| Publication status | `is_active`. | Version `status` + publish/archive actions + immutability guards. | None. |
| SEO metadata | `meta_title`, `meta_description`. | `meta_title`, `meta_description`. | None. |
| Related packages | Managed from the package side (`PackageAdmin.autocomplete_fields = ("destinations",)`); destination side has no reverse list/link. | `destinations` autocomplete. | None. |
| Itinerary content | — | Versions, days, hotel/transport/meal/guide/activity inlines; day description fields are not exposed. | — |
| Preview | No preview action for destinations. | No public preview for drafts. | None. |
| Role access | `ADMIN` full; `CONTENT_MANAGER` write on destinations, read on packages. | `PACKAGE_MANAGER` full; `CONTENT_MANAGER` read. | `CONTENT_MANAGER` and `ADMIN` full (`apps/core/roles.py`). |

### 1.8 SEO and content-discovery audit

| Item | Current state | Assessment |
|---|---|---|
| Canonical / hreflang | `templates/base.html` + `apps/core/seo.py` provide canonical and EN/BN alternates. | KEEP. |
| Destination list metadata | Fixed package-aware title/description. | KEEP; improve copy when guides exist. |
| Destination detail metadata | Hardcoded “X travel guide”; ignores `Destination.meta_title`; uses short description or `meta_description`. | IMPROVE. |
| Destination structured data | BreadcrumbList only. | IMPROVE: add `TouristDestination` with attractions/geo where safe. |
| Guide SEO | No guide pages, sitemap entries, Article JSON-LD or OG images. | BUILD. |
| Sitemap | Includes static pages, destinations, hotels and published packages. | IMPROVE: add published guides; keep drafts out. |
| Internal linking | Destination → hotels only; package → plain destination chips; guides absent. | BUILD/IMPROVE. |
| Bengali SEO | Destination `name_bn`/descriptions exist; metadata is not translatable per record. | IMPROVE when CMS lands. |

### 1.9 Frontend / UX audit

| Area | Current state | Assessment |
|---|---|---|
| Design system | Mature Atlas tokens, cards, chips, hero, prose, responsive breakpoints and `prefers-reduced-motion` handling. | KEEP and extend, do not replace. |
| Destination cards | Simple card with optional image, country, name, truncated description. No package count, season, category icon or price-from. | IMPROVE. |
| Destination detail | Long text block, attractions, hotels, quote CTA. Hotels are visually prominent; related packages absent. | IMPROVE. |
| Travel content | No guide cards, article layout, reading time, author, related content or editorial hierarchy. | BUILD. |
| Itinerary | Numbered card list; no timeline rail, day chips, activities, meals, transport or accommodation interleaving. | IMPROVE. |
| Imagery | Image fields exist but zero destination images in the current data; no responsive image markup or alt fields. | IMPROVE/BUILD. |
| Accessibility | Templates use semantic headings, skip link, alt text on destination images, labelled controls. New templates must maintain this. | KEEP and enforce. |

---

## 2. Existing features to preserve (KEEP)

1. **Destination domain and API contract** — `Country`, `Region`, `City`, `DestinationCategory`, `Destination`, `Attraction`; `/api/v1/destinations/` list and detail behaviour; API fields and pagination.
2. **Destination list filtering** — `q`, `domestic`, `category`, pagination; existing URL `/destinations/`.
3. **Destination detail route** — `/destinations/<slug>/`; existing fields, season/temperature chips, attractions, quote CTA.
4. **Destination admin** — existing fieldsets, SEO fields, `is_featured`, `is_active`, categories, attraction inline and image fields.
5. **Package versioning and immutability** — `PackageVersion.publish()` / archive; published content remains frozen; do not add itinerary fields to `Package` or rewrite the itinerary engine.
6. **Package day/components schema** — `PackageDay`, `PackageHotelComponent`, `PackageTransportComponent`, `PackageActivityComponent`, `PackageMealComponent`, `PackageGuideComponent`; preserve relationships.
7. **Package detail commercial behaviour** — departure selection, pricing, ON_REQUEST enquiry path, instant booking, JSON-LD offer rules.
8. **Bilingual helpers and fallback** — `apps/core/i18n.py`; all new public content must use `_bn` fields and fall back to English.
9. **SEO infrastructure** — canonical/hreflang, breadcrumbs, sitemap, robots, JSON-LD helpers.
10. **Design system** — `static/css/atlas.css` tokens, cards, chips, hero, prose, responsive and reduced-motion rules.
11. **Phase 02 homepage and navigation** — package-led Hero, section order, primary nav, footer “Hotel stays” link. Phase 03 may add a “Travel guides” nav item only after approval; it must not undo Phase 02.
12. **Booking, payment, pricing and hotel backend** — no deletion, no rule changes, no live hotel/flight booking.

---

## 3. Missing features and gaps

### 3.1 Destination discovery gaps

- No package cards on destination pages; the API has them, the web does not.
- No “popular destinations” distinct from “featured”; no curated domestic/international landing sections.
- No destination card metadata beyond name/description: no package count, price-from, best season, category icon or travel-guide count.
- No destination gallery; only one `hero_image`; zero images in current data.
- No destination-based inspiration content; “Travel inspiration” on the homepage is package reuse.
- No related destinations rendered, despite the view loading them.
- No attraction images or Bengali attraction descriptions on destination pages.
- No destination page structured data beyond breadcrumbs.
- No destination-specific tests.

### 3.2 Travel content gaps

- `apps/cms/` is empty: no `Page`, `BlogPost`, `BlogCategory`, `Tag`, `MediaAsset`, gallery or guide route.
- No travel guide list/detail pages, categories, tags, author/reading time, related destinations/packages or featured guides.
- No editorial draft/review/publish workflow or SEO completeness validation.
- No guide sitemap entries or Article structured data.
- No content-management UI for non-technical editors beyond Django admin (the planned CMS admin does not exist).

### 3.3 Itinerary gaps

- Day narrative is not editable in the package admin inline.
- Meals, notes, activities, transport and guides are stored but not rendered.
- No day-level imagery, map, time-of-day grouping or “included/excluded” visual hierarchy.
- No connection from itinerary days to destination/attraction content.

### 3.4 Integration gaps

- Destination → package cards missing.
- Package → destination links missing (chips are plain spans).
- Guide → destination/package relations do not exist.
- Package → guide/inspiration relations do not exist.
- No unified “related content” service to avoid repeated queries and drifting logic.

### 3.5 Admin/CMS gaps

- No guide models/admin/URLs/templates.
- No central media library; public image validation/alt text is inconsistent.
- No guide publication/SEO validation.
- Destination admin cannot see or manage its related packages from the destination screen.
- Attraction image is omitted from the destination inline.
- No destination preview.

---

## 4. Destination discovery proposal

### 4.1 Principles

- Destination pages are **discovery and inspiration**, with the package as the primary commercial action.
- Do not add a new destination taxonomy or duplicate `DestinationCategory`.
- Reuse existing fields (`is_featured`, `sort_order`, `is_domestic`, `best_season`, `average_temp_c`, categories) before adding schema.
- Every destination card must have a meaningful fallback when no image exists.
- All queries must remain bounded and prefetch related data.

### 4.2 Popular and featured destinations (IMPROVE, no schema change)

Use two explicit editorial concepts without adding a model:

| Concept | Source | Behaviour |
|---|---|---|
| Featured destinations | `Destination.is_featured=True`, `sort_order` | Homepage hero-adjacent rail and top of destination list. |
| Popular destinations | Published package count + `sort_order` (or `Country.is_popular` as a secondary signal) | “Popular right now” section on `/destinations/` and homepage. Must be computed from real published packages, not invented. |

Proposed service additions in `apps/destinations/services.py`:

- `featured_destinations(limit=...)`
- `popular_destinations(limit=...)` — annotate published package count, order by count then `sort_order`.
- `destination_with_counts()` — annotate active hotel count and published package count once, reuse in list/detail.
- `related_packages_for(destination, limit=6)` — use `package_queryset()` from `apps/packages/services.py`.
- `related_destinations_for(destination, limit=4)` — same country first, then categories, excluding self.

### 4.3 Domestic and international discovery (IMPROVE)

- Keep the existing `domestic` query parameter and URL contract.
- Add two prominent filter chips/tabs: “Bangladesh” (`domestic=1`) and “International” (`domestic=0`), plus “All”.
- Add curated sections on the destination list:
  - “Popular in Bangladesh”
  - “International escapes”
  - “Browse by travel style” (existing `DestinationCategory`)
- Do not create separate URL patterns unless the owner wants indexable landing pages; if approved, use `/destinations/domestic/` and `/destinations/international/` with canonical handling.

### 4.4 Destination detail page (BUILD/IMPROVE)

Proposed hierarchy:

1. Breadcrumb and hero: image (or gradient/letter fallback), country/region, name, short description, season/temperature/category chips.
2. Primary CTA: “Find packages here” → `/packages/?destination=<slug>`; secondary “Request a custom quote”.
3. **Related packages** — 3–6 published package cards with duration, from-price, departure availability summary and “View itinerary”.
4. **About / travel guide** — existing `description`; add “Best time to visit”, “Getting there”, “Good to know” sections fed by destination fields first, guide content later.
5. **Attractions / experiences** — attraction cards with image (when available), description, entry fee/opening hours; activity cards only when active activities exist.
6. **Travel inspiration** — published guides linked to this destination (after CMS), otherwise a low-key quote CTA; do not fake articles.
7. **Stay options inside packages** — replace the current prominent “Hotels here” grid with a package-led accommodation section or a low-emphasis link to the preserved hotel pages, subject to owner approval.
8. **Nearby destinations** — existing `sibling_destinations` context, actually rendered.
9. Closing quote CTA.

SEO:

- Use `Destination.meta_title` when present; fall back to localized “{destination} travel guide”.
- Use `meta_description` or localized short description; never empty.
- Add `TouristDestination` JSON-LD with name, description, country, geo coordinates and `containsPlace` attractions when available.
- Canonical/hreflang remain automatic.
- Destination OG image uses `hero_image` when present; otherwise the site default.

Empty states:

- No packages: “No published packages here yet — request a quote and we will build one.”
- No guides: omit the section rather than showing placeholder articles.
- No image: designed gradient/initial card, not a broken `<img>`.

### 4.5 Destination list page (IMPROVE)

- Keep search, domestic, category and pagination.
- Add result count and active filter chips with clear “remove filter” links.
- Card additions: package count, best season, category icon/label, image or designed fallback.
- Add “Featured destinations” rail above the full grid when no filters are active.
- Add “Popular destinations” computed from published package counts.
- Keep cards keyboard-accessible with one primary link.

### 4.6 Homepage destination section (IMPROVE)

- Use `featured_destinations` for a stronger editorial rail with image/fallback and package counts.
- Add “Popular destinations” only if the data supports it.
- Do not duplicate the full destination list; link to `/destinations/`.

---

## 5. Travel guide proposal

### 5.1 Decision: extend `apps.cms`, do not create a parallel content app

`apps/cms` already exists, is registered, and has role permissions prepared for `CONTENT_MANAGER`. `docs/DATABASE_DESIGN.md` §13.2–13.4 already defines the intended models (`Page`, `BlogPost`, `BlogCategory`, `Tag`). Phase 03 should implement the smallest subset needed for travel content inside `apps.cms`:

- `BlogCategory` — destination guides, travel tips, inspiration, experiences.
- `Tag` — optional cross-cutting labels (beach, family, budget, food).
- `BlogPost` — travel guide/article, with destination and package relations.
- `Page` — only if the owner wants About/Contact/legal pages in the same phase; otherwise defer.

Do **not** create `TravelGuide`, `Article`, or `Content` duplicates. A travel guide is a `BlogPost` with a category, not a new engine.

### 5.2 Minimum model shape (OWNER APPROVAL REQUIRED — schema change)

Follow the existing design document, with a minimal Phase 03 field set:

**`BlogCategory`**
- `name`, `name_bn`, `slug`, `description`, `description_bn`, `display_order`, `is_active`.
- Slug examples: `destination-guides`, `travel-tips`, `inspiration`, `experiences`.

**`Tag`**
- `name`, `name_bn`, `slug`.

**`BlogPost`**
- `slug` (unique), `slug_bn` (unique when set).
- `title`, `title_bn`.
- `excerpt`, `excerpt_bn`.
- `body`, `body_bn` (rich text stored as HTML or Markdown; choose one and sanitize).
- `category` FK `BlogCategory` (PROTECT or SET_NULL).
- `tags` M2M `Tag`.
- `destinations` M2M `Destination` (related destinations).
- `packages` M2M `Package` (related packages).
- `hero_image` ImageField + `hero_image_alt`, `hero_image_alt_bn` (or central `MediaAsset` if approved).
- `author` FK to `settings.AUTH_USER_MODEL` (nullable) or a simple author name field; prefer FK for auditability.
- `status` (`DRAFT`, `PUBLISHED`, `ARCHIVED`), `published_at`, `is_featured`, `reading_minutes`.
- `meta_title`, `meta_description`, `og_image` optional.
- `created_at`, `updated_at`, `created_by`, `updated_by` (or reuse `TimeStampedModel`).
- Optional `view_count` (not required for Phase 03; avoid write-heavy counters).

**Indexes**
- `(status, published_at)`, `(category, status)`, unique `slug`, unique `slug_bn` when non-empty.

**Business rules**
- Published posts require title, slug, excerpt, body and SEO title/description in the default language (mirrors `BR-CMS-01`).
- Drafts never appear publicly or in the sitemap.
- Bengali fields fall back to English through `apps/core/i18n.py`.
- Related packages must be published; related destinations must be active. Enforce in the service/query, not only in admin.

### 5.3 Content types mapped to categories (BUILD)

| User-facing type | Implementation | Example |
|---|---|---|
| Travel guides | `BlogPost` category `destination-guides` | “A first-timer’s guide to Cox’s Bazar” |
| Destination guides | `BlogPost` + `destinations` M2M, category `destination-guides` | “Bangkok in 4 days” |
| Travel tips | `BlogPost` category `travel-tips` | “What to pack for monsoon travel” |
| Best time to visit | `BlogPost` category `travel-tips` + destination relation, or a structured section in a destination guide | “When to visit Saint Martin’s” |
| Travel experiences | `BlogPost` category `experiences` + optional activity/package relations | “A day on the Naf river” |
| Travel inspiration | `BlogPost` category `inspiration`, `is_featured` | “Five quiet beaches worth the detour” |

This satisfies the requested content types without a second model per type.

### 5.4 Routes and templates (BUILD)

Proposed URLs (inside i18n patterns, canonical/hreflang handled by existing helpers):

- `/guides/` — published guide list, filter by category/tag/destination, pagination.
- `/guides/<slug>/` — guide detail.
- `/guides/category/<slug>/` — category listing.
- `/guides/tag/<slug>/` — tag listing.
- Optional `/destinations/<slug>/guides/` — destination-filtered guide list; can be a query parameter instead to avoid URL growth.

Templates:

- `templates/cms/guide_list.html` — hero, category chips, featured guide, grid, pagination, empty state.
- `templates/cms/guide_detail.html` — breadcrumb, hero image, title/excerpt, author/date/reading time, body prose, related destinations, related packages, related guides, CTA.
- `templates/cms/partials/guide_card.html` — reusable card with image/fallback, category, title, excerpt, reading time.
- `templates/cms/partials/related_packages.html` — package cards reusing the package card style.

Do not copy Tripoto layouts, branding or assets. Use Atlas tokens and card patterns.

### 5.5 SEO for guides (BUILD)

- `Article` JSON-LD: headline, description, image, datePublished, dateModified, author, publisher.
- BreadcrumbList: Home → Guides → Category → Guide.
- Canonical/hreflang automatic.
- Sitemap entries only for `PUBLISHED` guides with complete SEO fields; include `lastmod`.
- `meta_title`/`meta_description` required for publication.
- OG image from hero image or default.
- Robots: published guides indexable; drafts/archived noindex and absent from sitemap.

### 5.6 Admin workflow (BUILD)

`BlogPostAdmin`:

- List: title, category, status, destinations count, packages count, is_featured, published_at.
- Filters: status, category, is_featured, destination, package.
- Search: title, excerpt, body, slug.
- Prepopulated slug from title.
- `filter_horizontal` for destinations, packages, tags.
- Fieldsets: Content, Relationships, Media, Publishing, SEO.
- Actions: publish (validate SEO/title/body), unpublish/archive.
- Read-only audit fields.
- Image preview and alt text validation.
- `has_change_permission` restrictions for archived posts if needed.

`BlogCategoryAdmin` and `TagAdmin`: simple list/search/prepopulated slug.

---

## 6. Itinerary experience proposal

### 6.1 Principle: improve presentation, do not create a new itinerary engine

Existing `PackageDay` and component models are sufficient. The implementation should build a **read model** in `apps/packages/views.py` or a small service that groups components by `day_number` and exposes them to the template. No new itinerary tables.

### 6.2 Proposed day card structure

For each `PackageDay`:

- Day number and title (`display_title`).
- Description (`display_description`), rendered as prose.
- “Today’s experiences” — `PackageActivityComponent` for that day, with activity name/description/duration and image when available.
- “Meals” — `PackageDay.meals_included` chips; if `PackageMealComponent` exists, show restaurant/meal type as the detailed source. Define one source of truth to avoid contradiction (recommended: `meals_included` for customer-facing chips, meal components for internal costing and optional detail).
- “Transport” — `PackageTransportComponent` for that day, with service name, mode and note.
- “Guide” — `PackageGuideComponent` covering that day, with guide name/languages.
- “Overnight” — `overnight_at`.
- Optional “Stay” — `PackageHotelComponent` active for that day (day_from ≤ day ≤ day_to), with hotel/room/nights.
- Notes, if present.

### 6.3 Package detail page changes

- Convert the numbered card list into a timeline with a vertical rail and day chips.
- Add a compact “Trip at a glance” panel: duration, destinations, party profile, highlights, inclusions/exclusions.
- Make inclusions/exclusions scannable lists with check/cross icons (inline SVG, no new dependency).
- Keep “Where you stay” and add per-day stay references.
- Add “Explore the destinations” links to destination pages.
- Add “Travel inspiration” related guides (after CMS).
- Preserve the booking sidebar exactly: departure selector, ON_REQUEST alert, price, booking form, quote CTA.

### 6.4 Admin changes (no schema change)

- Expand `PackageDayInline.fields` to include `description`, `description_bn`, `notes` (and ensure the textarea is usable).
- Optionally register `PackageDay` as a standalone admin for bulk editing, with the same published-version read-only guard.
- Keep existing component inlines; ensure activity/transport/meal/guide inlines expose the fields needed for presentation (day number, relation, note).
- Do not alter `PackageVersion` publish/immutability rules.

### 6.5 Handling missing data

- If no activities/transport/meals/guides exist, show only the day title/description/overnight; do not render empty sections.
- If a day has no description, show the title and a neutral “Details being finalised” only in draft/admin, not on the public page; public pages should omit empty prose.
- Do not invent itinerary content from package highlights.

---

## 7. Package integration proposal

### 7.1 Data flow

```
Destination page
  ├─ related published packages (Package.destinations M2M)
  ├─ related guides (BlogPost.destinations M2M, published)
  └─ quote CTA

Package page
  ├─ destination links (Package.destinations M2M)
  ├─ related guides (BlogPost.packages M2M, published)
  ├─ day-by-day itinerary (PackageDay + components)
  └─ booking/enquiry sidebar

Guide page
  ├─ related destinations (BlogPost.destinations)
  ├─ related packages (BlogPost.packages, published only)
  └─ quote/package CTA
```

### 7.2 Shared query services

Add small, reusable functions rather than duplicating filters:

- `apps/destinations/services.py`
  - `related_packages_for(destination, limit=6)`
  - `related_destinations_for(destination, limit=4)`
- `apps/cms/services.py`
  - `published_guides()`
  - `guides_for_destination(destination, limit=3)`
  - `guides_for_package(package, limit=3)`
  - `related_guides(guide, limit=3)`
- `apps/packages/services.py`
  - reuse `package_queryset()`; do not create a second published-package filter.

All list queries must use `select_related`/`prefetch_related` and hard limits. Do not let template loops trigger N+1 queries.

### 7.3 Link behaviour

- Package detail destination chips become links to `destinations:detail`.
- Destination detail package cards link to `packages:detail`.
- Guide cards link to `cms:guide_detail` (proposed namespace).
- “Find packages here” uses `/packages/?destination=<slug>` so the existing package list filter is reused.
- “Request a custom quote” keeps `?destination=<pk>` and `?package=<pk>` query parameters already supported by `quotes:request`.

### 7.4 Commercial guardrails

- Only published packages appear in related-package lists.
- Only active destinations appear in related-destination lists.
- Do not show a “from” price unless `Package.from_price` resolves from the published version/cost sheet; otherwise show “Request a quote”.
- Do not show departure availability on guide or destination cards unless it can be computed consistently; prefer duration and from-price.
- Do not change package booking, payment, pricing or ON_REQUEST behaviour.

---

## 8. Admin / CMS proposal

### 8.1 Destination admin improvements (IMPROVE, no schema change)

- Add `short_description_bn` to the Content fieldset. The model has it, but `DestinationAdmin.fieldsets` omits it; `description_bn` is already present.
- Include `Attraction.image` and `Attraction.description_bn` in `AttractionInline` or provide a link to the standalone Attraction admin.
- Add a read-only “Related packages” panel or link to the package changelist filtered by this destination; do not add a reverse M2M inline that duplicates package management.
- Add a “Preview on site” link for active destinations.
- Consider image validation/alt text fields; if not adding schema, at least validate size/MIME on upload.

> Note: `DestinationAdmin.fieldsets` currently lists `short_description`, `description`, `description_bn`, `hero_image`, `best_season`, `average_temp_c` but omits `short_description_bn`. The audit found `short_description_bn` absent from the admin fieldset.

### 8.2 Guide admin (BUILD)

As described in §5.6. Minimum viable editor:

- Create/edit categories and tags.
- Create draft guide with title, slug, excerpt, body, hero image/alt, category, destinations, packages, SEO.
- Save draft, preview (public detail URL only when published, or a staff preview view), publish, archive.
- Publication validation: required default-language fields and SEO; at least one relation is recommended but not mandatory.
- Role access: `CONTENT_MANAGER` and `ADMIN` already have `cms` permissions; no role change needed.

### 8.3 Featured content (IMPROVE, no new model for Phase 03)

- Use `BlogPost.is_featured` and `Destination.is_featured` / `Package.is_featured` for homepage rails.
- Do not build a banner/menu/page-slot system in Phase 03; that is a later CMS scope.
- If the owner wants editorial ordering across content types, add a small `display_order` field to `BlogPost` now; otherwise order by `published_at`.

### 8.4 Publication and SEO validation (BUILD)

- `BlogPost.publish()` service validates required fields and sets `published_at`.
- Archived/draft posts excluded from all public queries and sitemap.
- Admin action reports validation errors without partially publishing.
- SEO fields required for publication; blank meta description falls back to excerpt, but publication should still warn.

### 8.5 Media (OWNER APPROVAL REQUIRED)

Two options:

| Option | Approach | Trade-off |
|---|---|---|
| **A — Minimal Phase 03** | Use `ImageField` on `BlogPost` with `alt_text` fields and a shared validator; store under `MEDIA_ROOT/guides/`. | Fastest, consistent with current Destination/Package fields, but diverges from the planned central `MediaAsset`. |
| **B — Planned CMS** | Implement `MediaAsset` per `docs/DATABASE_DESIGN.md` §13.1 first, then reference it from `BlogPost` and eventually Destination/Attraction. | Better long-term asset management, alt text, dedupe, visibility; larger schema/UI scope. |

Recommendation: **Option A for Phase 03**, with a documented follow-up to migrate to `MediaAsset` when the broader CMS work is authorized. Do not build a half-`MediaAsset` now.

---

## 9. UI/UX implementation roadmap

### Phase 03A — Destination discovery polish (no schema change)

1. Add destination query helpers and package counts.
2. Add related packages to destination detail; render sibling destinations.
3. Improve destination cards, filters, popular/featured sections and empty states.
4. Use destination `meta_title` and add `TouristDestination` JSON-LD.
5. Add tests for list filters, detail relations, metadata and query budgets.

**Outcome:** destination pages become credible package-led discovery surfaces without a migration.

### Phase 03B — Travel guides / CMS (schema change, owner approval)

1. Implement `BlogCategory`, `Tag`, `BlogPost` in `apps/cms` per §5.2.
2. Add admin, services, publication validation and SEO.
3. Add guide list/detail/category/tag routes and templates.
4. Add homepage featured guides, destination related guides, package related guides.
5. Add sitemap entries and Article JSON-LD.
6. Add Bengali fields/translations and content fallback.
7. Add tests for publication visibility, relations, SEO and permissions.

**Outcome:** real travel content exists and connects to destinations and packages.

### Phase 03C — Itinerary experience (no schema change)

1. Build day groups from existing components.
2. Redesign package detail itinerary timeline.
3. Expose day descriptions/notes in admin.
4. Add tests for day grouping, missing data and component rendering.
5. Preserve booking sidebar and ON_REQUEST logic.

**Outcome:** itinerary becomes the centerpiece of the package page.

### Phase 03D — Integration and QA

1. Link package destination chips.
2. Add guide/package/destination cross-links.
3. Responsive QA at desktop/tablet/mobile.
4. English/Bengali QA.
5. Full regression, query budget checks and accessibility review.
6. Update this report with implementation evidence.

---

## 10. Exact files and modules likely to change

### 10.1 Phase 03A — Destination discovery (no schema)

| Path | Change |
|---|---|
| `apps/destinations/services.py` | Add featured/popular helpers, counts, related packages/destinations. |
| `apps/destinations/views.py` | Load related packages, use `meta_title`, add structured data, render sibling destinations, optimize queries. |
| `templates/destinations/list.html` | Featured/popular sections, filter chips, richer cards, empty states. |
| `templates/destinations/detail.html` | Related packages, attractions with images, nearby destinations, guide/inspiration slot, package-led stay section, CTA hierarchy. |
| `apps/destinations/admin.py` | Add missing Bengali fields, attraction image/description, related-package link, preview link. |
| `templates/core/home.html` | Stronger destination rail and “popular” section. |
| `apps/core/views.py` | Load featured/popular destinations and counts. |
| `static/css/atlas.css` | Destination card/hero/rail styles, image fallbacks, responsive rules. |
| `tests/test_destinations.py` (new) | List filters, detail relations, SEO, empty states. |
| `tests/test_seo.py` | Destination structured data and metadata assertions. |

### 10.2 Phase 03B — Travel guides / CMS (schema + migration)

| Path | Change |
|---|---|
| `apps/cms/models.py` | `BlogCategory`, `Tag`, `BlogPost` (and optional `Page`). |
| `apps/cms/migrations/0001_initial.py` | Generated migration; owner-approved schema. |
| `apps/cms/admin.py` | Guide/category/tag admin, publication actions, SEO and relation fields. |
| `apps/cms/services.py` | Published guide queries, related guides, publish validation, reading time. |
| `apps/cms/views.py` (new) | Guide list/detail/category/tag views. |
| `apps/cms/urls.py` (new) | `guides` URL namespace. |
| `atlas/urls.py` | Include `apps.cms.urls` in `i18n_patterns`. |
| `templates/cms/guide_list.html` (new) | Guide list/filter/pagination. |
| `templates/cms/guide_detail.html` (new) | Guide article, relations, CTA. |
| `templates/cms/partials/guide_card.html` (new) | Reusable guide card. |
| `templates/cms/partials/related_packages.html` (new) | Package cards for guide/destination pages. |
| `templates/base.html` | Add “Travel guides” nav/footer link after approval; preserve Phase 02 items. |
| `apps/core/sitemaps.py` | Add published guide URLs and `lastmod`. |
| `apps/core/seo.py` | Add `article()` / `tourist_destination()` JSON-LD helpers if not inlined. |
| `static/css/atlas.css` | Guide article/card/reading-time styles. |
| `scripts/bn_travel.py`, `locale/bn/LC_MESSAGES/django.po` | Bengali UI strings and compiled catalogue. |
| `tests/test_guides.py` (new) | Publication visibility, relations, SEO, permissions, empty states. |
| `tests/test_seo.py`, `tests/test_unified_search.py` | Guide sitemap/search integration if search includes guides. |

### 10.3 Phase 03C — Itinerary experience (no schema)

| Path | Change |
|---|---|
| `apps/packages/views.py` | Prefetch components; build `day_groups` read model. |
| `templates/packages/detail.html` | Timeline, day components, meals/transport/guides/activities, scannable inclusions/exclusions, destination links, related guides slot. |
| `apps/packages/admin.py` | Expand `PackageDayInline` fields; optionally register `PackageDay`. |
| `static/css/atlas.css` | Timeline/rail/day-chip styles, responsive rules. |
| `tests/test_package_itinerary.py` (new) | Day grouping, component rendering, missing data, Bengali fallback. |

### 10.4 Phase 03D — Integration/QA

| Path | Change |
|---|---|
| `templates/packages/detail.html` | Destination chips become links; related guide cards. |
| `templates/destinations/detail.html` | Related guide/package cross-links. |
| `templates/cms/guide_detail.html` | Related package/destination cross-links. |
| `tests/test_query_budgets.py` | Add destination/guide relation query-count budgets. |
| `reports/PHASE03_DESTINATION_DISCOVERY/` | Implementation evidence and QA report (new file, not this plan). |

### 10.5 Explicitly not changing

- `apps/bookings/`, `apps/payments/`, `apps/pricing/`, `apps/inventory/` business rules.
- `apps/hotels/` backend, models, APIs or standalone booking flow.
- `apps/packages/models.py` itinerary schema (unless a separately approved migration is required for a missing field; none is required for Phase 03C).
- API contracts in `docs/API_CONTRACTS.md` unless a guide API is explicitly approved; Phase 03 can be web-only.
- Phase 02 Hero, homepage package search form, navigation order (except the approved addition of “Travel guides”), SW-01/SW-02 behaviour.

---

## 11. Dependencies and risks

### 11.1 Dependencies

| Dependency | Status | Notes |
|---|---|---|
| Django, DRF, Pillow | Installed | `apps/core/files.py` already imports Pillow. |
| MySQL + Redis | Running in audit environment | Required for full tests. |
| `apps.cms` app registration | Present | `atlas/settings.py` includes `apps.cms`. |
| CMS role permissions | Present | `CONTENT_MANAGER` and `ADMIN` have `cms` access in `apps/core/roles.py`. |
| Media storage | Local `MEDIA_ROOT` | Production needs persistent/shared media storage; out of scope. |
| Translations | `scripts/bn_travel.py` / custom extractor | No gettext binaries; use the project extractor. |
| Git remote | Missing | Cannot push; see §13. |

### 11.2 Risks

| Risk | Impact | Mitigation |
|---|---|---|
| CMS schema migration on a live project | Medium | Owner approval; single migration; test on a copy; no destructive operations. |
| Duplicate itinerary/content models | High | Reuse `PackageDay`/components and `apps.cms`; no new itinerary engine. |
| N+1 queries on destination/guide pages | Medium | `select_related`/`prefetch_related`; query-budget tests. |
| Empty image catalogue | High visual risk | Designed fallbacks, image checklist, content operations plan; do not ship broken `<img>`. |
| Hotel-first destination page conflicts with package-led direction | Medium | Replace prominent hotel grid with package-led stay section or low-emphasis link; owner approval. |
| Unvalidated public image uploads | Medium | Reuse/extend `apps/core/files.py` validation; size/MIME checks; alt text. |
| Bengali content gaps | Medium | `_bn` fields + fallback; translation workflow; QA both languages. |
| SEO thin/duplicate content | Medium | Publish only complete guides; canonical/hreflang; noindex drafts; sitemap only published. |
| Guide URLs conflict/namespace | Low | Use `cms`/`guides` namespace deliberately; test reverse URLs. |
| Scope creep into About/legal/pages/banners | Medium | Phase 03 only travel content; defer `Page`/`Menu`/`Banner` unless approved. |
| Phase 02 regression | High | Preserve Hero, nav, SW-01/SW-02; full regression and visual QA. |
| Git remote missing | Medium | Cannot synchronize; report required information; no invented remote. |

---

## 12. Required owner approvals

| # | Approval | Why it is needed | Recommended decision |
|---|---|---|---|
| 1 | **Phase 03 scope** | This plan touches destination discovery, a new CMS-backed guide surface and package itinerary presentation. | Approve Phase 03A + 03C first; approve 03B after schema review. |
| 2 | **CMS schema in `apps.cms`** | Adding `BlogPost`/`BlogCategory`/`Tag` is a database migration. | Approve the minimal model set in §5.2; defer `Page`/`Menu`/`Banner`/`MediaAsset`. |
| 3 | **Media approach** | `ImageField` vs planned `MediaAsset`. | Approve Option A (ImageField + alt text) for Phase 03; plan MediaAsset migration later. |
| 4 | **Destination hotel section** | Phase 02 removed Hotels from primary nav but destination detail still promotes hotels. | Approve replacing it with a package-led “Stay options inside packages” section or a low-emphasis link. |
| 5 | **Navigation addition** | Adding “Travel guides” changes the Phase 02 primary nav. | Approve `Home · Destinations · Packages · Travel guides · Request a quote` once guides are published; keep footer “Hotel stays”. |
| 6 | **Popular vs featured** | No explicit popular model; proposal derives popularity from published package counts. | Approve derived popularity; otherwise keep only `is_featured`. |
| 7 | **Guide content operations** | Someone must author English/Bengali guides and images. | Assign a content owner and translation workflow before launch. |
| 8 | **Guide API** | Phase 03 can be web-only. | Do not add a public guide API in Phase 03 unless separately approved. |
| 9 | **Indexable domestic/international landing pages** | Separate URLs may be desired for SEO. | Start with query parameters; add landing pages only if approved. |
| 10 | **Git remote restoration** | Branch cannot be pushed. | Provide the exact GitHub repository URL and access; see §13. |

---

## 13. Git remote status and synchronization requirements

| Item | Value |
|---|---|
| Repository root | `/workspace/chats/ece2a8e4f2c60ec51861a15a` |
| Git directory | `/workspace/repo.git/worktrees/ece2a8e4f2c60ec51861a15a` (worktree of a bare repository) |
| Branch | `freebuff/ece2a8e4f2c60ec51861a15a` |
| HEAD | `dd3285f27d1e2ba4af7b67e52c48abe85e103029` |
| Remotes | None (`git remote -v` empty; `/workspace/repo.git/config` has no remote section) |
| Previous report | Correctly states no Git remote is configured. |
| Current workspace | The original working repository state, not a ZIP reconstruction. |
| GitHub URL in trusted docs | None found. `README.md`, `docs/`, `reports/` contain no repository URL. |
| Synchronization | **Blocked.** Cannot push without inventing a URL. |

**Exact information required to restore GitHub synchronization:**

1. The canonical GitHub repository owner/name (full `https://github.com/<owner>/<repo>.git` or SSH URL).
2. Whether the existing branch `freebuff/ece2a8e4f2c60ec51861a15a` should be pushed as-is or mapped to a different target branch.
3. Credentials/access for the environment: a GitHub token with `repo`/`contents:write` permission, or an SSH deploy key added to the repository. Do not paste secrets into chat; configure them as environment secrets.
4. Confirmation that the remote history is compatible (the local history includes commits `f702f06` through `dd3285f`). If the GitHub repository has unrelated history, owner must approve the reconciliation strategy; do not force-push or rewrite.

No remote URL, token or credential was invented or used.

---

## 14. Recommended implementation sequence and acceptance criteria

### 14.1 Sequence

1. **Owner reviews this plan** and approves 03A/03B/03C scope and the CMS schema.
2. **03A (no schema)** — destination query helpers, related packages, discovery polish, SEO, tests.
3. **03C (no schema)** — itinerary read model, timeline, admin day fields, tests.
4. **03B (schema, approved)** — CMS models/migration/admin/services/routes/templates, guide SEO, tests.
5. **03D** — cross-linking, homepage guides, nav addition, bilingual QA, regression, browser QA.

### 14.2 Acceptance criteria

**Destination discovery**
- Destination list still supports `q`, `domestic`, `category`, pagination.
- Destination detail shows only published packages; links work both ways.
- Empty states are explicit and do not fake content.
- Destination metadata uses `meta_title`/`meta_description` when present.
- `TouristDestination` JSON-LD is valid and contains no invented ratings.
- Query budgets do not regress.

**Travel guides**
- Only `PUBLISHED` guides are public, in sitemap and linked.
- Drafts/archived guides return 404/redirect and are absent from sitemap.
- Guide detail shows related active destinations and published packages only.
- Bengali fields fall back to English; both locales render.
- Admin can create, preview, publish, archive; publication validates required fields.
- `Article` JSON-LD and breadcrumbs are valid.

**Itinerary**
- Day groups match `PackageDay.day_number` and component `day_number`.
- Activities/transport/meals/guides appear only when data exists.
- Published versions remain read-only; no booking/pricing changes.
- Package detail booking sidebar and ON_REQUEST behaviour unchanged.
- Bengali day titles/descriptions render when present.

**Regression**
- Full suite passes under the documented test profile (`DJANGO_ENV=test`): expected baseline 610 passed / 3 skipped, plus new tests.
- Desktop, tablet and mobile browser QA in English and Bengali.
- No console errors or failed static requests.
- No changes to hotel backend, booking rules, pricing or API contracts.

---

## 15. Audit conclusion

Destination discovery exists but is shallow: it lists and filters destinations, yet does not connect them to the packages that generate revenue, does not render related destinations it already loads, and does not use its own SEO fields. Travel content does not exist at all; `apps/cms` is an empty scaffold, so building guides there is the correct extension point rather than a duplicate system. The package itinerary has rich stored data (days, meals, activities, transport, guides, hotels) but only a fraction is presented, and day narratives are not editable in the admin inline.

The recommended path is **03A destination polish + 03C itinerary presentation first (no schema)**, followed by **03B CMS-backed travel guides (schema, owner approval)** and **03D cross-linking/QA**. This preserves the package engine, booking/pricing rules and Phase 02 work while delivering a credible, Tripoto-inspired discovery and content experience.

**No implementation has begun. Owner review and approval of this plan are required before Phase 03 code, schema or template changes.**
