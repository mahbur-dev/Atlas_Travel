# Phase 03B — Final Verification and Phase 03C Readiness

**Date:** 2026-12-09
**Mode:** read-only audit. No source change, no migration, no data change, no deploy, no push.
**Verified commit:** `e80c213ab8c2fae0d60747b787b621ba54cd0615`
**Verdict:** **PASS** for Phase 03B (with the open owner actions listed in §8).

---

## 1. Git reconciliation

| Check | Result |
|---|---|
| Branch | `freebuff/ece2a8e4f2c60ec51861a15a` |
| HEAD | `e80c213 Implement Phase 03B travel guides CMS and public guide pages` |
| Reported commit exists in history | Yes — it is the current HEAD |
| Parent | `22c497a Record Phase 03B CMS and travel guides architecture plan` |
| Remotes | None (`git remote -v` is empty) |
| Staged changes | None |
| Modified tracked files | None |
| Untracked files | Only pre-existing `DELIVERY/*.zip`, `DELIVERY/SHA256SUMS_*` and the Phase 02/03A screenshots under `qa_artifacts/` |

The commit touches 36 files, all inside the Phase 03B scope: `apps/cms/*`, `apps/core/{seo,sitemaps,validators,views}.py`,
`apps/destinations/views.py`, `apps/packages/views.py`, `atlas/urls.py`, `locale/bn/*`, `requirements.txt` (`nh3==0.3.8`),
`scripts/bn_travel.py`, `static/css/atlas.css`, the CMS templates, `templates/base.html`, `templates/core/home.html`,
`templates/destinations/detail.html`, `templates/packages/detail.html`, the six QA screenshots, the Phase 03B report and the two test modules.
No unrelated module, booking, payment, pricing or hotel file is in the commit.

## 2. Phase 03B implementation verification

| Area | Evidence | Status |
|---|---|---|
| `apps.cms` reused | `apps/cms` was already registered in `INSTALLED_APPS` with empty models; the commit fills it. No new app, no duplicate CMS. | Pass |
| Models | `BlogCategory`, `Tag`, `BlogPost` only. `BlogPost` has EN/BN title, excerpt, body, one global slug, hero image + alts, category, tags, related destinations/packages, author/editor, `DRAFT/PUBLISHED/ARCHIVED`, `published_at`, `is_featured`, SEO fields, `view_count`, `reading_minutes`. | Pass |
| Publication rules | `save()`/`clean()`/`publish()` refuse publication without title, slug, excerpt, body, category, meta title, meta description, and alt text when an image is set. English is always required. | Pass |
| Admin | `BlogPostAdmin` with fieldsets, inline preview link, image preview, and actions `publish / unpublish / archive / feature / unfeature / approve Bengali`, each writing `record_audit`. `BlogCategoryAdmin` and `TagAdmin` with published counts. | Pass |
| Forms / uploads | `BlogPostAdminForm.clean_hero_image` validates with `detect_public_image_kind` then `reencode_image`; existing stored images are not re-encoded on every edit. | Pass |
| Views / URLs | `guides:list`, `guides:category`, `guides:tag`, `guides:detail`, `guides:preview`. Mounted under `i18n_patterns` at `guides/`. | Pass |
| Templates | `guide_list.html` (featured, popular, per-category sections, latest, pagination, empty state), `guide_detail.html` (hero, prose, tags, destinations, related packages, quote CTA, aside, related guides), `partials/guide_card.html` with an image placeholder for equal card heights. | Pass |
| Staff preview | `staff_member_required` plus a CMS `view_/change_blogpost` permission check, keyed by `public_id`, rendered with `noindex,nofollow`, JSON-LD suppressed, and **no** view-count increment. | Pass |
| Homepage | `apps/core/views.py` reads `featured_guides(limit=3)`; `templates/core/home.html` renders the rail only when the list is non-empty. | Pass |
| Navigation / footer | `templates/base.html` primary nav is Home · Destinations · Packages · Travel guides · Request a quote; footer "Hotel stays" is unchanged. | Pass |
| Destination / package integration | `guides_for_destination` / `guides_for_package` attached to the two detail views and templates; sections are hidden when empty. | Pass |
| SEO / sitemap | `Article` + `BreadcrumbList` JSON-LD, article meta tags, canonical and hreflang from the shared context processor, `guides:list` in the static sitemap pages, published guides in the guide entries, drafts/archived excluded. | Pass |

No duplicate itinerary, page-builder or media-asset model was introduced.

## 3. Localization and URL findings

The report's generic `/guides/` is the **mount point**, not the public URL. `atlas/urls.py` mounts the CMS
inside `i18n_patterns(..., prefix_default_language=True)`, so live routes are language-prefixed. Verified with the
Django test client against the development database (GET only):

| Request | Observed |
|---|---|
| `/guides/` | `302` → `/en/guides/` |
| `/en/guides/` | `200` |
| `/bn/guides/` | `200`, `<html lang="bn">` |
| `/en/guides/category/<unknown>/` | `404` |
| `/en/guides/<unknown>/` | `404` |
| `/en/guides/preview/<uuid>/` (anonymous) | `302` → `/admin/login/?next=...` |

On `/bn/guides/`:

- `rel="canonical"` → `http://localhost:8000/bn/guides/`
- `hreflang="en"` → `/en/guides/`, `hreflang="bn"` → `/bn/guides/`, `hreflang="x-default"` → `/en/guides/`
- `og:url` equals the canonical

Sitemap (`/sitemap.xml`) contains `http://localhost:8000/en/guides/` and `http://localhost:8000/bn/guides/`, each with
reciprocal alternates and `x-default`; no draft or archived slug appears.

**Conclusion:** the implemented localized routes are exactly `/en/guides/`, `/en/guides/<slug>/`, `/bn/guides/`,
`/bn/guides/<slug>/`. The discrepancy was a wording issue in the earlier report, not a code defect. The single global slug
gives one canonical path per language and keeps canonical, hreflang and sitemap consistent, as approved.

**Bengali publication:** Bengali is not a separate unpublished record. The English row is published; Bengali fields
render only after `bengali_reviewed` is set by a staff action, and empty Bengali fields fall back to English even when
reviewed (`display_*` properties). Confirmed by `test_bengali_copy_falls_back_until_reviewed_then_displays` and by the
Bengali QA screenshot, where an unreviewed related card shows English. This meets "Bengali is not public before
editorial approval" at field level.

## 4. Security and permission findings

| Check | Evidence |
|---|---|
| Draft / archived leakage | Every public query goes through `published_guides()` (`status=PUBLISHED`). Draft and archived detail URLs return `404`; drafts never appear in list, category, tag, search, homepage, destination, package or sitemap. Tested. |
| Staff preview | `@staff_member_required` + `cms.view_blogpost`/`change_blogpost`/superuser. Anonymous → login redirect; non-staff customer → redirect/403. Rendered with `seo_robots="noindex,nofollow"` and no JSON-LD. |
| Publish / archive / feature / Bengali approval | Only admin actions; admin access is gated by Django model permissions, which `sync_roles` grants to `ADMIN` and `CONTENT_MANAGER` only. `PACKAGE_MANAGER` gets `403` on `admin:cms_blogpost_add` (tested). Every action re-validates through the model and writes an audit row. |
| HTML sanitisation | `nh3==0.3.8` with an article-only allow-list (no `img`, `iframe`, `form`, `style`, `script`), `href`/`title` only on links, `http/https/mailto` schemes, forced `rel="noopener noreferrer"`. Applied in `save()` **and** again in `display_body`, so a direct `QuerySet.update()` is still sanitised before `|safe`. Script, event-handler, `javascript:` and iframe payloads are tested. |
| `mark_safe` bypass | No `mark_safe` anywhere in `apps/cms`. The only `|safe` render of editor HTML is `guide.display_body`, which is sanitised on every access. The other `mark_safe` in the path is JSON-LD serialisation (`jsonld()`), which escapes `</`. |
| Image validation | Extension allow-list, double-extension rejection, `ATLAS_MAX_IMAGE_BYTES`, declared-MIME allow-list, magic-byte sniff, MIME-vs-content match, full Pillow `verify()` + `load()`, and a 30 MP limit. Admin path then re-encodes to strip EXIF and embedded payloads. Tested with a fake PNG. |
| Tracking | No IP, user agent or user identity is stored. `increment_view_count` is one `F("view_count") + 1` update on the aggregate column only; preview requests do not increment (tested). |

**Gaps found (none exploitable):**

1. The preview test covers anonymous and a superuser, but no test asserts that a *staff* user without CMS permission gets
   `403`. The code path exists (`raise PermissionDenied`), and the customer test covers the redirect branch.
2. `_set_featured` uses `save(update_fields=[...])`, which still runs publication validation; a published guide that somehow
   lost a required field would fail the action rather than silently save. Acceptable.
3. Direct `BlogPost.objects.update(status="PUBLISHED")` bypasses `save()` validation. No admin or public path does this;
   it is the same pattern used elsewhere in the project.

## 5. Migration safety

`apps/cms/migrations/0001_initial.py` contains three `CreateModel` operations and nothing else: `BlogCategory`, `Tag`,
`BlogPost` (which creates the `tags`, `destinations` and `packages` join tables). There is no `AlterField`, `RunSQL`,
`DeleteModel` or data migration.

- Dependencies: `destinations.0002_destination_short_description_bn`, `packages.0005_archived_version_immutability`,
  `swappable_dependency(AUTH_USER_MODEL)`. Correct: it needs the latest destination and package state plus `accounts.User`.
- No destination, package, booking, payment, pricing, hotel, inventory, transport or experience table is altered.
- `showmigrations` on the development database: `cms [X] 0001_initial`, package and destination chains complete.
- `manage.py makemigrations --check --dry-run` → `No changes detected` (exit 0).
- `sync_roles` was already run locally; `CONTENT_MANAGER` receives the new `cms` model permissions from the role matrix.

No production migration was run.

## 6. Mobile screenshot visual QA

The six committed screenshots were inspected, including `qa_artifacts/phase03b_guide_detail_mobile.png`.

**Important evidence limitation:** the mobile screenshots are **375 px wide**, and the tablet/desktop ones are
753 / 1425 px. Those are the 390 / 768 / 1440 viewport widths minus a 15 px classic scrollbar. The capture tool wrote the
layout viewport width, so each image is **cropped ~15 px on the right**. This is why card right borders and the right-hand
topbar link look cut in the images, and why the earlier "no horizontal overflow" claim could not be proven from them.

To settle it, the same rendered guide templates were loaded in Chromium at 390, 768 and 1440 and measured
(`document.documentElement.scrollWidth - clientWidth`):

| Page | 390 | 768 | 1440 |
|---|---|---|---|
| Guide detail | `375 / 375` → overflow `0` | `753 / 753` → `0` | `1425 / 1425` → `0` |
| Guide index | `375 / 375` → overflow `0` | `753 / 753` → `0` | `1425 / 1425` → `0` |

At 390 the prose column spans x=12…363 and every card ends at x=363, i.e. a correct 12 px gutter on both sides.
`.atlas-guide-hero img` is `width:100%; object-fit:cover` with `max-height:320px` below 768 px, so the full-bleed hero
cannot widen the page. There is no horizontal scroll.

Visual findings:

- Mobile detail: single column, breadcrumb wraps cleanly, hero is full width, heading/excerpt/body read well, tags wrap,
  the "Plan with a human" block and "At a glance" card stack below the article, footer intact. No overlap or clipping in
  the real render.
- Mobile index: collapsed nav, one card per row, equal card heights from the placeholder tile, sections in the approved
  order (featured → popular → category → latest).
- Tablet: two-wide cards, collapsed nav, single-column detail with the aside below.
- Bengali desktop: Bengali headings, prose and chips render correctly; the unreviewed related card intentionally falls
  back to English.
- Desktop: two-column article/aside layout, related packages and related guides render, JSON-LD and meta tags present.

Live re-verification used a rendered copy of the guide templates because the development database has **0 guides** (the QA
guides were removed as intended). Real editorial content was therefore not re-checked in a browser in this pass.

## 7. Test results

| Command | Result |
|---|---|
| `DJANGO_ENV=test .venv/bin/python -m pytest -q tests/test_guides.py tests/test_guides_admin.py` | **19 passed** in 43.88 s |
| `DJANGO_ENV=test .venv/bin/python -m pytest -q` | **638 passed, 3 skipped** in 281.89 s (exit 0) |
| `manage.py check` | No issues (exit 0) |
| `manage.py makemigrations --check --dry-run` | No changes detected (exit 0) |

The 3 skips are the pre-existing skips, not guide tests. No failures were dismissed.

**Environment limitations:** the local VM has no Redis and no `redis-server` binary, so the development web server cannot
serve application pages (the cache backend raises `ConnectionError` on `/`). This affects only interactive local browsing;
the pytest configuration uses `LocMemCache`, and every check above passed. MySQL 8 was running.

## 8. Outstanding defects, blockers and owner actions

| # | Item | Type | Owner |
|---|---|---|---|
| 1 | **No real travel-guide content exists.** The development database has 0 guides, so `/en/guides/` shows the empty state. Phase 03B is code-complete but not content-complete. | Blocker for launch | Owner / CONTENT_MANAGER |
| 2 | **No Bengali reviewer assigned.** Bengali fields exist but no guide has approved Bengali copy. Until then `/bn/guides/` shows English. | Owner decision | Owner |
| 3 | Committed QA screenshots are cropped ~15 px on the right (viewport vs image width). Layout was re-measured live and is correct, but the evidence images should be re-captured for the delivery pack. | Evidence quality | Owner / next QA pass |
| 4 | No Git remote is configured, so nothing can be pushed or synchronized. | Infrastructure | Owner |
| 5 | No production migration or deployment has been performed (none was authorized). `sync_roles` must run after any production migration. | Deployment step | Owner |
| 6 | Staff-without-CMS-permission `403` on preview is coded but not covered by a test. | Minor test gap | Next change |
| 7 | The guide hero image uses fixed `width="1600" height="900"` attributes while CSS scales it; correct today, but any future aspect-ratio change should keep the CSS rule. | Minor note | Next change |

No functional defect was found in Phase 03B.

## 9. Phase 03B final status

**PASS.**

The implementation matches the approved architecture, the localized routes match the approved design, drafts and archived
guides cannot be reached publicly, editor HTML is sanitised twice, the migration is additive and dependency-correct, and
the full regression suite passes. The remaining items are content, translation, evidence re-capture and deployment
preparation — not code defects.

## 10. Phase 03C audit — Advanced Package Itinerary Experience

### 10.1 What already exists (read-only inspection)

**Models (`apps/packages/models.py`)**

- `PackageDay`: `day_number`, `title` / `title_bn`, `description` / `description_bn`, `meals_included` (JSON list),
  `overnight_at`, `notes`; unique per `(version, day_number)`; bilingual display helpers. Child of `PublishedVersionChild`,
  so published versions are read-only.
- `PackageHotelComponent`: `day_from`, `day_to`, `hotel`, `room_type`, `rooms`, `meal_plan`, cost fields, `nights` property.
- `PackageTransportComponent`: `day_number`, `service` (route, vehicle, departure time, duration), `seats`, `note`, cost.
- `PackageActivityComponent`: `day_number`, `activity` (name, description EN/BN, duration, category), `pax`, cost.
- `PackageMealComponent`: `day_number`, `meal_type`, `restaurant`, `pax`, cost.
- `PackageGuideComponent`: `day_from`, `day_to`, `guide` (name, languages, specialities, experience), `days`, cost.
- Publish readiness (`readiness.py`, `services.validate_itinerary`) already requires days `1..duration`, no extra days, and
  hotel segments inside the itinerary. Costing rebuilds from these components.

**Real data in the local database:** 2 published packages, 9 itinerary days (all with descriptions), 2 hotel segments,
0 transport, 0 activity, 0 meal, 0 guide components, no meals or overnight values, 0 guides.

**Admin**

- `PackageVersionAdmin` has all six inlines, all guarded by `PublishedVersionInlineGuard` and `InternalCostAdminMixin`.
- `PackageDayInline` currently exposes only `("day_number", "title", "meals_included", "overnight_at")`.
  **`description`, `description_bn`, `title_bn` and `notes` cannot be edited in the admin at all**, because `PackageDay`
  has no standalone `ModelAdmin`. Today those fields can only be filled by scripts or fixtures.

**Public rendering**

- `templates/packages/detail.html` renders: day number, title, description (`linebreaks`), overnight line; then a
  "Where you stay" list (hotel, room type, rooms, nights, day range, meal plan).
- **Not rendered:** `meals_included`, `notes`, transport, activities, meals, guides, and any per-day grouping of components.
- `apps/packages/api_serializers.py` exposes itinerary days (number, title EN/BN, description, meals, overnight) plus hotel
  segments and activity names. Transport, meals and guide components are not exposed.

### 10.2 Missing presentation features

1. Per-day composition: transport, activities, meals and guides are stored per day but shown nowhere on the public page.
2. Meal and overnight indicators per day (`meals_included` and `overnight_at` exist but only overnight is printed).
3. Day narrative editing in the admin (see 10.1).
4. Visual hierarchy: the current `ol.atlas-steps` is a plain card list; no timeline, day anchors, day-count summary,
   "included today" strip, accommodation-per-night block, or print view.
5. Bilingual display of component names: `TransportService`, `Guide` and `Restaurant` have no `_bn` fields; `Activity` has
   `description_bn` but no display helper. Presentation must use `localized()` and must not invent translations.
6. No itinerary-specific tests for the HTML page (only API, immutability and publish-readiness tests exist).

### 10.3 What can be reused, and what genuinely needs a schema change

**Reusable without schema change:** `PackageDay`, all five component tables, `day_number` / `day_from–day_to` for
grouping, `Hotel`/`RoomType`/`MealPlan`, `TransportService` (route, vehicle, time, duration), `Activity`, `Restaurant`,
`Guide`, `localized()`, the design-system cards/chips, `PublishedVersionChild` guards and the audit/readiness rules.

**No migration is required for the proposed Phase 03C scope.** Day grouping can be computed from the existing
`day_number` and `day_from/day_to` columns. Admin editability is a `fields`/inline change only.

**Genuine schema questions for the owner (do not implement without a decision):**

- A direct `PackageDay` foreign key on components would make per-day ordering explicit, but it changes five costed tables
  and the immutability/costing paths. Not recommended for a presentation-led phase.
- Day images or a per-day "highlight" field would need a migration and a media-validation path; defer.
- Editing text on an already published package requires a **new version** (published versions are immutable by design).
  This is a workflow consequence the owner must accept.

### 10.4 Proposed implementation sequence (presentation-led, no booking/pricing change)

1. **Admin editability (no migration).** Extend `PackageDayInline.fields` to `title`, `title_bn`, `description`,
   `description_bn`, `meals_included`, `overnight_at`, `notes`, with help text and the existing published-version guard.
   Add a small `ModelForm` clean that normalises `meals_included` to lowercase labels.
2. **View model (no migration).** Add `itinerary_days(version)` to `apps/packages/services.py` returning, per day:
   day number, title/description (localized), meals, overnight, notes, hotel stay for that night, and lists of transport,
   activities, meals and guides whose day range covers it. One query set per component with `select_related`, no N+1.
3. **Template redesign.** Rebuild the "Day by day" block in `templates/packages/detail.html` as an accessible timeline:
   day anchor + heading, narrative, "Included today" chips (meals, transport, activities, guide), accommodation card for the
   night, and optional notes. Collapse long days on mobile with `<details>`, keep all content in the DOM for print.
4. **Print / summary.** Add a compact "Itinerary at a glance" summary and `@media print` rules; do not touch the booking
   sidebar, departures, pricing or quote CTA.
5. **Bilingual strings.** New UI strings in `scripts/bn_travel.py`, catalogue check (`--check --strict`). Component names
   render through `localized()` with English fallback; no machine-translated catalogue content.
6. **Tests.** Service tests for grouping (multi-day hotel and guide ranges, days with no components, meals normalisation),
   template tests for visibility of each component type, published-version immutability unchanged, no cost field in HTML or
   API, bilingual fallback, and an empty-itinerary state.
7. **Browser QA.** Capture 390 / 768 / 1440 from the live server with **real content** (create a temporary draft version in
   a test database or a local-only package, never in delivered data), measure `scrollWidth - clientWidth = 0`, check the
   print view, and record screenshots at real viewport width (no 15 px crop).
8. **Report and local commit.** One report under `reports/`, no production migration, no deploy.

**Strict exclusions honoured by this plan:** no live flight booking, no standalone hotel booking, no supplier inventory,
no booking/payment/pricing change, no new itinerary model, no hotel-module deletion, no unrelated architecture rewrite.

---

### Verification commands used

```bash
git branch --show-current && git log --oneline -8 && git show --stat --oneline e80c213
DJANGO_ENV=test .venv/bin/python manage.py check
DJANGO_ENV=test .venv/bin/python manage.py makemigrations --check --dry-run
DJANGO_ENV=test .venv/bin/python -m pytest -q tests/test_guides.py tests/test_guides_admin.py
DJANGO_ENV=test .venv/bin/python -m pytest -q
DJANGO_ENV=dev .venv/bin/python manage.py showmigrations cms packages destinations
```

Read-only HTTP checks were made with the Django test client (`GET` only) against the development database. Browser layout
measurements used a rendered copy of the guide templates in Chromium; no database record was created, changed or deleted.
