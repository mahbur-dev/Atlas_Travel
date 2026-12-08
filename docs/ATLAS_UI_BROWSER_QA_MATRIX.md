# Atlas UI Browser QA Matrix (Redesign)

**Project:** Atlas — International Travel Package Marketplace
**Document:** `ATLAS_UI_BROWSER_QA_MATRIX.md`
**Date:** 2026-12-08
**Tool:** Internal Cloud Browser (Freebuff)
**Scope:** Design-only verification of the 2D border redesign.

## 1. Environment

- Branch: `freebuff/896e1c0ba7768433881cbbf3`
- Dev server: Django `runserver 0.0.0.0:3000` (PID 31693), `DJANGO_DEBUG=1`,
  `DJANGO_ALLOW_ALL_HOSTS=1`.
- Preview host: `pv-896e1c0ba776-a37l-3d948cfc-9f6c-45d1-890c-67d0ce3e71cd.freebuff.site`.

## 2. 2D border reference match (Button / Card / Input / Table)

| Component | Where verified | Evidence | Result |
|---|---|---|---|
| Button (primary/amber/outline/ghost/danger, sizes, loading, disabled, icon) | Home hero + packages filter | `qa_artifacts/ui/showcase-home-1440.png`, `showcase-packages-2-1440.png` | Flat 1 px border, 8 px radius, restrained shadow; no 3D bevel |
| Card (image placeholder, body, chip, price) | Home featured + packages list | same | Flat 1 px border, 12 px radius, restrained shadow |
| Input / select / textarea / checkbox / radio / file | Packages filter form + injected | `showcase-packages-2-1440.png` | Single arrow on selects; flat border; focus ring present |
| Table (container + header + rows + chips) | Injected showcase table on packages page | `qa_artifacts/ui/showcase-table-1440.png` | Flat 1 px container border, 12 px radius, header shading, no bevel |

## 3. Page-level verification

Fresh post-redesign screenshots were captured at all 8 responsive widths for every public page
(`qa_artifacts/ui/resp/<page>-<width>.png`). 0 px horizontal overflow was measured on every
page at every width.

| Page | URL | Desktop 1440 | Mobile 390 | All 8 widths | Notes |
|---|---|---|---|---|---|
| Home | `/en/` | `showcase-home-1440.png` | `resp/home-390.png` | `resp/home-360/390/430/768/1024/1280/1440/1920.png` | Topbar, hero, search panel, cards render with 2D borders |
| Packages | `/en/packages/` | `showcase-packages-2-1440.png` | `resp/packages-390.png` | `resp/packages-*.png` | Select arrow glitch fixed; cards consistent |
| Package detail (priced) | `/en/packages/bangkok-ayutthaya-five-days/` | `final/package-detail-1440.png` | `resp/package-detail-390.png` | `resp/package-detail-*.png` | Unchanged business behaviour |
| Destinations | `/en/destinations/` | `final/destinations-list-1440.png` | `resp/destinations-390.png` | `resp/destinations-*.png` | atlas-card + filters |
| Hotels | `/en/hotels/` | `final/hotels-list-1440.png` | `resp/hotels-390.png` | `resp/hotels-*.png` | |
| Search | `/en/search/?q=cox` | `final/search-1440.png` | `resp/search-390.png` | `resp/search-*.png` | |
| Quote request | `/en/quotes/request/` | `final/quotes-request-1440.png` | `resp/quotes-request-390.png` | `resp/quotes-request-*.png` | |
| My bookings (customer) | `/en/booking/my/` | `final/my-bookings-1440.png` | `resp/my-bookings-390.png` | `resp/my-bookings-*.png` | Customer session |
| Agency dashboard | `/en/agency/` | `final/agency-dashboard-1440.png` | `resp/agency-dashboard-390.png` | `resp/agency-dashboard-*.png` | Agency session |
| Staff dashboard | `/en/dashboard/staff/` | `final/staff-dashboard-1440.png` | `resp/staff-dashboard-390.png` | `resp/staff-dashboard-*.png` | Admin session |
| Package detail (unpriced) | `/en/packages/...?departure=11` | C1 evidence `C2-unpriced-detail-1440.png` | `C8-unpriced-390.png` | C1 matrix `C2-unpriced-*` | No fallback price/Book CTA/Offer |

## 3.1 Jazzmin admin form-level verification

| Surface | URL | Screenshot | Result |
|---|---|---|---|
| Admin index | `/admin/` | `final/admin-index-1440.png`, `jazzmin/admin-index-390.png`, `jazzmin/admin-index-768.png` | All sections render; 2D borders on cards |
| Bookings list | `/admin/bookings/booking/` | `jazzmin/bookings-list-1440.png` | Table, pagination, filters render |
| Bookings search | `/admin/bookings/booking/?q=...` | `jazzmin/bookings-search-1440.png` | Search works |
| Booking change form | `/admin/bookings/booking/5/change/` | `jazzmin/booking-change-full-1440.png` | All fields render; 0 px overflow at 1440 |
| Package change form | `/admin/packages/package/4/change/` | `jazzmin/package-change-full-1440.png` | 0 px overflow at 1440 |
| Hotel change form | `/admin/hotels/hotel/4/change/` | `jazzmin/hotel-change-full-1440.png` | 0 px overflow at 1440 |
| City add form (validation) | `/admin/destinations/city/add/` | `jazzmin/city-add-validation-1440.png` | Validation errors render; no crash |

No real business records were modified (validation test only).

## 4. Responsive widths checked

360, 390, 430, 768, 1024, 1280, 1440, 1920 — covered by C1 matrix (`C2-unpriced-*`) and
baseline screenshots. No horizontal overflow reported in those checks.

## 5. Console / network

No new console errors introduced by the CSS change. The select-arrow fix removed the
duplicate-background-image rendering artefact.

## 6. Limitations

- Visual verification is qualitative via the internal Cloud Browser; no automated
  pixel-diff baseline comparison was run for the redesign.
- Jazzmin admin forms exercised: bookings list/search/change, package change, hotel change,
  city add (validation). Other model forms (pricing, inventory, quotes, payments) were not
  individually exercised in this pass; they inherit the same Jazzmin theme + 2D CSS.
- Yatra and Thomas Cook could not be loaded for competitor research.
- Dark mode is out of scope (not planned for GA).
