# Phase 03B — Travel Guides & CMS
## Architecture Review and Implementation Plan

**Project:** Atlas Travel Marketplace  
**Document:** PHASE03B-ARCH-001  
**Date:** 2026-12-08  
**Type:** Read-only architecture review and implementation plan. No source code, CMS model, migration, database schema, package/destination model, booking rule, pricing rule or deployment was changed.  
**Verified baseline:** branch `freebuff/ece2a8e4f2c60ec51861a15a`, HEAD `984b364f15d53a4cbae1d90819141c2606a571a3`  
**Worktree:** no tracked modifications; only untracked delivery ZIPs and Phase 02/03A QA screenshots remain.  
**Product direction:** package-led travel discovery and booking/enquiry marketplace inspired by Tripoto. Packages remain the commercial product; guides create discovery and context.

---

## 1. Existing CMS architecture

### 1.1 Current state

| Area | Path | Current state |
|---|---|---|
| CMS app | `apps/cms/` | Registered in `INSTALLED_APPS`; `models.py`, `admin.py` and `services.py` are empty; `migrations/` contains only `__init__.py`. |
| CMS role access | `apps/core/roles.py` | `ADMIN` and `CONTENT_MANAGER` already have `cms: F` (full model permissions). `sync_roles` derives permissions from app labels. |
| Existing content storage | `apps/core/models.py::SiteSetting` | A key/value settings table exists in `core`, not a page/article model. It must not be repurposed as a CMS or duplicated. |
| Planned CMS schema | `docs/DATABASE_DESIGN.md` §13 | Defines `MediaAsset`, `Page`, `BlogPost`, `BlogCategory`, `Tag`, `Gallery`, `FAQ`, `MenuItem`, `Banner`, `Redirect`, `ContactEnquiry`. Only the travel-guide subset is needed for Phase 03B. |
| Destination relationships | `apps/destinations/models.py` | `Destination` has categories, attractions, hero image and publication flags. |
| Package relationships | `apps/packages/models.py` | `Package.destinations` is an M2M to `Destination` with `related_name="packages"`. Public visibility is `Package.status=PUBLISHED` **and** current version `PUBLISHED`. |
| Existing destination/package integration | `apps/destinations/services.py`, `apps/destinations/views.py`, `templates/destinations/detail.html` | Phase 03A already renders related published packages, package counts, featured/popular destinations and destination SEO. Guides should plug into these surfaces, not replace them. |
| Images | `Destination.hero_image`, `Package.hero_image`, `Attraction.image` | Per-model `ImageField` under `MEDIA_ROOT`; no central media library, no gallery, no alt-text field. `ATLAS_MAX_IMAGE_BYTES` / `ATLAS_ALLOWED_IMAGE_TYPES` exist but are not currently used by public image fields. |
| Image validation | `apps/core/files.py` | Private-document validation and Pillow re-encoding exist for KYC/proofs; no public editorial-image validator is wired into catalogue images. |
| SEO | `apps/core/seo.py`, `apps/core/sitemaps.py`, `templates/base.html` | Canonical URLs, EN/BN hreflang, breadcrumbs, JSON-LD and XML sitemap exist. Destination/package/hotel URLs are included; no guide URLs. |
| i18n | `apps/core/i18n.py`, `locale/bn/`, `scripts/bn_travel.py` | Side-by-side English/Bengali fields with English fallback; custom extraction/compilation because gettext binaries are unavailable. |
| Design system | `static/css/atlas.css` | Mature Atlas tokens, cards, chips, hero, prose, responsive breakpoints and reduced-motion rules. |

### 1.2 Key finding

`apps.cms` is the correct extension point. It is already registered, already permissioned for `CONTENT_MANAGER`, and already described in the project database design. Creating a separate `guides`, `blog`, `articles` or `content` app would duplicate the planned architecture and fragment permissions.

### 1.3 What is sufficient

The existing destination and package relationships, SEO helpers, bilingual helpers, admin conventions and design system are sufficient for travel guides. The missing layer is content storage, editorial workflow, public routes and templates.

---

## 2. Proposed models and relationships

### 2.1 Decision: implement only `BlogCategory`, `Tag` and `BlogPost`

The planned `Page`, `MediaAsset`, `Gallery`, `FAQ`, `MenuItem`, `Banner`, `Redirect` and `ContactEnquiry` models are **not required** for Phase 03B. They address legal pages, galleries, navigation menus, banners and enquiries, which are separate scopes.

Travel-guide content types map to one `BlogPost` model plus categories:

| Customer-facing type | Storage | Category/criteria |
|---|---|---|
| Destination guide | `BlogPost` + `destinations` M2M | Category `destination-guides` |
| Travel tips | `BlogPost` | Category `travel-tips` |
| Travel experiences | `BlogPost` + optional destination/package relations | Category `experiences` |
| Travel inspiration | `BlogPost`, optionally `is_featured` | Category `inspiration` |
| Best time to visit | `BlogPost` + destination relation | Category `destination-guides` or `travel-tips` |
| Latest travel stories | `BlogPost` ordered by `published_at` | Any published category |

No duplicate `TravelGuide`, `Article`, `Story` or `Content` model is needed.

### 2.2 `BlogCategory`

| Field | Type | Notes |
|---|---|---|
| `name` | CharField(80) | English display name. |
| `name_bn` | CharField(80) | Bengali display name; optional. |
| `slug` | SlugField(90), unique | Stable filter key. |
| `description` | CharField(220) | Short category introduction. |
| `description_bn` | CharField(220) | Bengali fallback. |
| `icon` | CharField(40) | Optional Bootstrap icon, matching `DestinationCategory`. |
| `display_order` | PositiveSmallIntegerField | Editorial ordering. |
| `is_active` | BooleanField | Hide a category without deleting it. |
| `created_at`, `updated_at` | timestamps | Use `TimeStampedModel`. |

Suggested initial rows (data, not schema): `destination-guides`, `travel-tips`, `experiences`, `inspiration`.

### 2.3 `Tag`

| Field | Type | Notes |
|---|---|---|
| `name` | CharField(60) | English label. |
| `name_bn` | CharField(60) | Bengali label. |
| `slug` | SlugField(70), unique | Stable filter key. |
| `created_at`, `updated_at` | timestamps | Use `TimeStampedModel`. |

Tags are optional cross-cutting labels (beach, family, budget, food, monsoon). Tags must not become a second category system; they are filters, not content types.

### 2.4 `BlogPost`

Use `UUIDModel` and `TimeStampedModel` for consistency with destination/package public identifiers and timestamps. Do **not** use soft delete in Phase 03B; `ARCHIVED` status is the editorial removal path and avoids a second deletion concept. Revisit soft delete only if the owner requires recoverable deletion.

| Field | Type | Required | Notes |
|---|---|---|---|
| `public_id` | UUID | auto | From `UUIDModel`; internal preview/admin references; not exposed in public URL. |
| `slug` | SlugField(200), unique | yes | Single public slug used in both `/en/` and `/bn/` URLs. |
| `title` | CharField(200) | yes | English title. |
| `title_bn` | CharField(200) | no | Bengali title; falls back to English. |
| `excerpt` | CharField(320) | yes | Card/summary text; also SEO fallback. |
| `excerpt_bn` | CharField(320) | no | Bengali excerpt. |
| `body` | TextField | yes | Sanitized HTML body. |
| `body_bn` | TextField | no | Bengali body; falls back to English. |
| `category` | FK `BlogCategory`, `PROTECT` | yes | One primary category. |
| `tags` | M2M `Tag` | no | Cross-cutting filters. |
| `destinations` | M2M `Destination`, `related_name="guides"` | no | Related destination pages. |
| `packages` | M2M `Package`, `related_name="guides"` | no | Related published packages. |
| `author` | FK `AUTH_USER_MODEL`, `SET_NULL` | no | Byline; display “Atlas editorial team” when null. |
| `status` | CharField choices `DRAFT`, `PUBLISHED`, `ARCHIVED` | yes | Public visibility gate. |
| `published_at` | DateTimeField, null | no | Set when first published; used for “Latest”. |
| `published_by` | FK `AUTH_USER_MODEL`, `SET_NULL` | no | Editorial audit. |
| `updated_by` | FK `AUTH_USER_MODEL`, `SET_NULL` | no | Last editor; optional but useful for audit. |
| `is_featured` | BooleanField | yes | Homepage/list featured rail. |
| `reading_minutes` | PositiveSmallIntegerField | yes | Computed from body on save if not supplied. |
| `view_count` | PositiveIntegerField | yes | Aggregate popularity counter; no user/IP storage. |
| `hero_image` | ImageField `upload_to="guides/"` | no | Featured image; required for a polished published guide. |
| `hero_image_alt` | CharField(255) | no | Required when `hero_image` is set for public accessibility. |
| `hero_image_alt_bn` | CharField(255) | no | Bengali alt text. |
| `meta_title` | CharField(160) | no | English SEO title; required for publication. |
| `meta_description` | CharField(320) | no | English SEO description; required for publication. |
| `meta_title_bn` | CharField(160) | no | Bengali SEO title; falls back to English. |
| `meta_description_bn` | CharField(320) | no | Bengali SEO description; falls back to English. |
| `created_at`, `updated_at` | timestamps | auto | From `TimeStampedModel`. |

**Indexes / constraints**

- Unique `slug`.
- Index `(status, published_at)` for latest/published queries.
- Index `(category, status)` for category pages.
- Optional index `(-view_count)` is database-specific; a simple index on `view_count` is enough for MySQL. Query ordering can use `-view_count` without a dedicated descending index at this scale.
- `reading_minutes` is computed in `save()` from a word count of the English body (or the Bengali body when English is empty) after stripping HTML tags. It is not manually authored.

**Why no `slug_bn`**

The existing URL/i18n architecture uses one slug for both language prefixes (`/en/destinations/<slug>/`, `/bn/destinations/<slug>/`) and `apps/core/seo.py` generates alternates by swapping only the language prefix. Adding `slug_bn` would require:
- rewriting canonical/hreflang helpers to support different paths per language;
- changing sitemap alternates;
- adding redirect/fallback rules when one language slug is missing.

That is a separate SEO/i18n work package. Phase 03B should use a single global slug with localized title/body/excerpt/meta fields. This satisfies unique-slug-per-language behaviour (the slug is unique globally) and keeps canonical/hreflang correct.

### 2.5 Relationships

```
BlogCategory 1 ─── * BlogPost
Tag * ─────────── * BlogPost
Destination * ─── * BlogPost  (BlogPost.destinations / Destination.guides)
Package * ─────── * BlogPost  (BlogPost.packages / Package.guides)
User 1 ───────── * BlogPost  (author / published_by / updated_by)
```

The package/destination M2M directions must be additive only. Do not alter `Package.destinations` or add duplicate relationship tables.

### 2.6 Publication rules

- `DRAFT`: staff-only preview; not public, not in sitemap, not in related rails.
- `PUBLISHED`: public; requires title, slug, excerpt, body, category, meta title and meta description in the default language; sets `published_at` on first publish.
- `ARCHIVED`: hidden from all public surfaces and sitemap; retained for history; can be re-published.
- Only published guides may be linked from destination/package/homepage rails.
- Only active destinations and published packages may appear as related objects in public queries.
- Deleting a guide is not required; use `ARCHIVED`. If hard delete is later allowed, the M2M relations cascade cleanly and do not affect destinations/packages.

---

## 3. Image architecture recommendation

### 3.1 Options

| Option | Description | Assessment |
|---|---|---|
| **A — Minimal `ImageField` + alt text** | `BlogPost.hero_image` + `hero_image_alt`/`hero_image_alt_bn`, stored under `MEDIA_ROOT/guides/`. Validate size/type, re-encode on upload. | **Recommended for Phase 03B.** One featured image per guide is enough. Consistent with existing destination/package image fields. No cross-model media migration. |
| **B — Central `MediaAsset`** | Implement the planned media table, alt/caption fields, visibility, checksum dedupe, storage buckets; migrate or reference existing destination/package/attraction images. | Unnecessary for Phase 03B. Requires a larger schema, upload UI, migration strategy and an owner decision to rework existing image fields. |

### 3.2 Recommendation: Option A

Implement a single `hero_image` `ImageField` on `BlogPost`, with required alt text for published guides.

**Concrete need that would justify Option B later:** multiple images per guide, reusable media across guides and destinations, a central media browser, galleries, image captions or focal points, or private/public asset separation. None exists in the current Phase 03B scope.

### 3.3 Upload safety

Even Option A must not rely on the browser or file extension alone:

- Add a reusable public-image validator in `apps/core/files.py` or `apps/core/validators.py`:
  - extension allow-list: `.jpg`, `.jpeg`, `.png`, `.webp`;
  - size cap: `settings.ATLAS_MAX_IMAGE_BYTES` (4 MB);
  - MIME/magic-byte sniffing, reusing the existing `_sniff`/Pillow approach;
  - Pillow decode and re-encode to strip EXIF/embedded payloads, reusing `reencode_image`;
  - reject double extensions and mismatched content.
- Require `hero_image_alt` when `hero_image` is present for a published guide. If the owner accepts decorative images, allow an empty alt explicitly, but do not publish a missing alt silently.
- Do not serve guide images from a private path. They are public marketing media; use `MEDIA_ROOT`/public storage and keep KYC/private documents in `PRIVATE_MEDIA_ROOT`.
- Add tests for oversized, wrong-MIME, double-extension and valid image uploads.

`ATLAS_MAX_IMAGE_BYTES` and `ATLAS_ALLOWED_IMAGE_TYPES` already exist in `atlas/settings.py` but are unused by catalogue image fields. Phase 03B should wire them for guides; a later WP can apply the same validator to destination/package/attraction images.

---

## 4. Admin workflow

### 4.1 `BlogCategoryAdmin`

- List: name, slug, display_order, is_active, guide count.
- Search: name, name_bn, slug.
- Prepopulated slug from name.
- Simple create/edit; no separate workflow.

### 4.2 `TagAdmin`

- List: name, slug, guide count.
- Search: name, name_bn, slug.
- Prepopulated slug from name.

### 4.3 `BlogPostAdmin`

**List**

- title, category, status, author, is_featured, published_at, view_count, destinations count, packages count.
- Filters: status, category, is_featured, author, destination, package.
- Search: title, title_bn, excerpt, body, slug.
- Date hierarchy: published_at.
- Ordering: `-published_at`, `-created_at`.

**Form**

- Prepopulated slug from title.
- `filter_horizontal` for destinations, packages and tags.
- `autocomplete_fields` for category/author if the related admins define `search_fields`.
- Fieldsets:
  1. **Content** — title/title_bn, slug, excerpt/excerpt_bn, category, tags.
  2. **Body** — body/body_bn.
  3. **Media** — hero_image, hero_image_alt, hero_image_alt_bn, image preview.
  4. **Relationships** — destinations, packages.
  5. **Publishing** — status, is_featured, published_at, published_by, updated_by.
  6. **SEO** — meta_title, meta_description, meta_title_bn, meta_description_bn.
  7. **Audit** — public_id, created_at, updated_at, reading_minutes, view_count (read-only).
- `readonly_fields`: public_id, published_at, published_by, updated_by, reading_minutes, view_count, created_at, updated_at.
- `view_count` is read-only; never hand-edited.
- `reading_minutes` is computed; admins may override only if a service/field is explicitly designed for it. Default: read-only.

**Actions**

- **Publish selected** — calls `BlogPost.publish(user)` per row; validates required fields/SEO; reports per-row errors without partial publication.
- **Unpublish to draft** — clears public visibility; preserve `published_at`? Recommend keep the original `published_at` for history and set status `DRAFT`. The public query ignores drafts.
- **Archive selected** — status `ARCHIVED`; removes from public and sitemap.
- **Feature/Unfeature selected** — toggles `is_featured` with an audit event.
- Every action uses `apps/core/services.py::record_audit` with actor, action, entity, summary and before/after where appropriate.

**Preview**

- Add a staff-only preview route, e.g. `/guides/preview/<public_id>/`, protected by `@staff_member_required` and a `cms.change_blogpost`/`cms.view_blogpost` permission check.
- Preview renders the same guide detail template with a visible “Draft preview — not public” banner, `robots noindex,nofollow`, and no canonical indexing.
- The admin change form gets a “Preview” link for drafts and published posts.
- Never expose a draft at the public `/guides/<slug>/` URL. Public detail must 404 for non-published posts.
- Preview URL uses `public_id` (UUID), not the slug, so a draft slug does not leak a public route and slug changes do not break preview links.

**Permissions**

- `CONTENT_MANAGER` and `ADMIN` already have `cms: F`; standard Django `view/add/change/delete_blogpost` permissions are auto-created by the migration.
- Run `python manage.py sync_roles` after migration so existing role groups receive the new model permissions. Without it, `CONTENT_MANAGER` may see the admin app but not the new models.
- `PACKAGE_MANAGER` remains read-only for cms (no role change).
- Preview requires staff and cms view/change permission; a normal customer can never see drafts.
- Publish/unpublish actions require `cms.change_blogpost`; superusers bypass normally.

**Audit conventions**

- Use `record_audit` for publish, unpublish, archive, feature changes and significant content edits.
- Do not log full body text; log title, slug, status and changed field names.
- Use `updated_by` on save where the admin request user is available.

---

## 5. Public pages and URLs

### 5.1 Proposed routes

Mount inside `i18n_patterns` in `atlas/urls.py`:

```python
path("guides/", include("apps.cms.urls")),
```

`apps/cms/urls.py` with `app_name = "guides"`:

| URL | View | Purpose |
|---|---|---|
| `/guides/` | `guide_list` | All published guides, featured/popular/category sections, search/filter, pagination. |
| `/guides/<slug>/` | `guide_detail` | Published guide article. |
| `/guides/category/<slug>/` | `guide_category` | Published guides in one category. |
| `/guides/tag/<slug>/` | `guide_tag` | Published guides with one tag. |
| `/guides/preview/<uuid:public_id>/` | `guide_preview` | Staff-only draft/published preview; noindex. |
| Optional `/destinations/<slug>/guides/` | destination-filtered list | Only if URL growth is acceptable; otherwise use `/guides/?destination=<slug>`. |

Do not add a guide API in Phase 03B. The public experience is server-rendered; no API contract change is required.

### 5.2 Guide list page

Sections:

1. **Hero** — “Travel guides”, short package-led introduction, search input (`q`), category chips.
2. **Featured Travel Guides** — `is_featured=True`, published, ordered by `-published_at`; 1 large card + 2 compact cards or a 3-card rail.
3. **Popular Travel Guides** — published guides ordered by `-view_count`, then `-published_at`; exclude featured duplicates if the owner wants a cleaner layout.
4. **Destination Guides** — category `destination-guides`; cards link to guide detail and show related destination names.
5. **Travel Tips** — category `travel-tips`.
6. **Travel Experiences** — category `experiences`.
7. **Latest Travel Stories** — all published, `-published_at`; paginated grid.
8. **Empty state** — “Travel guides are being written. Explore destinations and packages in the meantime.” with links; no placeholder stories.

If there are fewer than three published guides, omit empty sections rather than showing headings with no content.

### 5.3 Guide detail page

- Breadcrumb: Home → Travel Guides → Category → Guide.
- Hero: featured image (or designed gradient/letter fallback), category, title, excerpt, author/date/reading time.
- Body: reading-friendly `atlas-prose` typography, sanitized HTML.
- Related destinations: cards linking to `destinations:detail`.
- Related packages: published packages only, using existing package card patterns and `package.from_price`; link to package detail and quote CTA.
- Related guides: same category or shared destinations/tags, published only, limit 3.
- Package discovery CTA: “Find packages for this trip” → `/packages/?destination=<slug>` or `/packages/`; “Request a custom quote” → `/quotes/request/?destination=<pk>`.
- Social sharing: base OG/Twitter tags; `seo_type="article"`; `article:published_time` and `article:author` meta in `extra_head`.
- No fake ratings, reviews, view counts shown as social proof, or invented author credentials.

### 5.4 Homepage integration

- `apps/core/views.py::home` loads up to 3 featured published guides.
- `templates/core/home.html` “Travel inspiration” section uses real guides when available; otherwise falls back to the existing package-derived cards and copy. Do not show fake articles.
- Guide cards show category, title, excerpt, reading time and image/fallback.

### 5.5 Destination and package integration

- **Destination detail:** add “Travel guides for <destination>” after related packages or attractions, only when published guides reference the destination. Link each card to the guide; guide detail links back to the destination.
- **Package detail:** add “Travel inspiration for this trip” when published guides reference the package; cards link to guide detail.
- **Guide detail:** related destinations and packages link back to the commercial surfaces.
- Use M2M relations already planned; do not create a recommendation engine. Order by `-is_featured`, `-published_at` with hard limits (3–6).
- All related package queries must reuse `apps.packages.services.package_queryset()` so drafts/archived versions cannot leak.

### 5.6 Navigation

Proposed primary navigation after owner approval:

- Home
- Destinations
- Packages
- Travel Guides
- Request a Quote

Add `Travel Guides` between Packages and Request a Quote. On mobile it collapses into the existing Bootstrap navbar. Add a footer “Travel guides” link under Explore. Preserve the Phase 02 removal of Hotels from primary nav and the low-emphasis “Hotel stays” footer link.

### 5.7 Search and filters

Guide list supports:

- `q` — title, excerpt and body (server-side `icontains`, bounded);
- `category` — category slug;
- `tag` — tag slug;
- `destination` — destination slug;
- `page` — pagination.

Do not add guide results to the unified `/search/` in Phase 03B unless the owner expands scope; that would change an existing discovery contract and needs its own test/QA pass. Category/tag/destination filters satisfy the guide experience.

---

## 6. Bengali/English content strategy

### 6.1 Field strategy

Use side-by-side fields, consistent with destinations and packages:

- `title` / `title_bn`
- `excerpt` / `excerpt_bn`
- `body` / `body_bn`
- `hero_image_alt` / `hero_image_alt_bn`
- `meta_title` / `meta_title_bn`
- `meta_description` / `meta_description_bn`
- `BlogCategory.name` / `name_bn`, `description` / `description_bn`
- `Tag.name` / `name_bn`

Display through `apps/core/i18n.py::localized` and `localized_list`, with English fallback. Never render an empty Bengali field when English exists.

### 6.2 Single slug

Use one `slug` for both locales. `/en/guides/<slug>/` and `/bn/guides/<slug>/` are alternates. This preserves the existing canonical/hreflang/sitemap model. Do not add `slug_bn` in Phase 03B; per-language slugs require a separate SEO/i18n work package.

### 6.3 Publication completeness

For publication in the default language, require:

- `title`, `slug`, `excerpt`, `body`, `category`, `meta_title`, `meta_description`.

Bengali content is strongly recommended but not required for publication; fallback prevents empty pages. The admin should show a warning when Bengali fields are empty, not block publishing. If the owner wants fully bilingual publication, make `title_bn`, `excerpt_bn`, `body_bn` and Bengali meta required in a later policy decision.

### 6.4 Translation operations

- UI strings: add to `scripts/bn_travel.py`, run `scripts/extract_i18n.py`, run `--check --strict`.
- Editorial content: authored in the admin by `CONTENT_MANAGER`; no machine translation is assumed.
- Do not mix English body text into Bengali fields as a shortcut; leave Bengali blank to use the explicit fallback.

---

## 7. SEO and sitemap plan

### 7.1 Metadata

Each published guide renders:

- `<title>` from `meta_title` (or `title` fallback);
- `<meta name="description">` from `meta_description` (or `excerpt` fallback);
- canonical URL from `apps/core/seo.py::canonical_url`;
- reciprocal `hreflang` for `en`, `bn` and `x-default` through existing base template;
- OG/Twitter title, description and image (`seo_image` = absolute hero image URL or default OG image);
- `og:type=article` via `seo_type="article"`;
- `article:published_time`, `article:author` in `extra_head`;
- BreadcrumbList JSON-LD: Home → Travel Guides → Category → Guide;
- `Article` JSON-LD with headline, description, image, datePublished, dateModified, author (Person or Organization), publisher, mainEntityOfPage.

Do not emit `AggregateRating`, `Review` or invented author credentials. Do not emit a Product/Offer for a guide.

### 7.2 Sitemap

Extend `apps/core/sitemaps.py`:

- Add `guides:list` to `STATIC_PAGES` with `changefreq="weekly"`, `priority="0.8"`.
- Add published `BlogPost` entries:
  - path `guides:detail` with `slug`;
  - lastmod = `updated_at` (or `published_at` if later);
  - `changefreq="monthly"`, `priority="0.7"`.
- Include only `status=PUBLISHED`; drafts/archived never appear.
- Keep EN/BN alternates generated by the existing loop.
- If the owner adds category landing pages, include only categories with at least one published guide; otherwise omit.

### 7.3 Robots and previews

- Published guides: `index,follow`.
- Staff preview: `noindex,nofollow`; add `X-Robots-Tag` or a robots meta block in the preview template. Do not include preview URLs in the sitemap.
- Draft/archived public URL: 404 (not a soft 200 with empty content).
- `robots.txt` remains unchanged; `/guides/preview/` is not linked publicly and is staff-gated.

### 7.4 Structured data helpers

Add `apps/core/seo.py::article(...)` returning an `Article` payload. Reuse `breadcrumbs(...)`. Do not duplicate JSON-LD construction in templates.

### 7.5 No duplicate metadata

- Guide detail view sets `seo_title`, `seo_description`, `seo_image`, `seo_type`, `seo_jsonld`.
- `templates/cms/guide_detail.html` must not hardcode a separate `<title>` block that bypasses `seo_title`; either omit the block or use `{{ seo_title }}`.
- Base template already renders canonical/OG/Twitter; do not add a second set.

---

## 8. Permissions and security considerations

### 8.1 Permissions

| Role | CMS access | Notes |
|---|---|---|
| `SUPER_ADMIN` | Full via Django superuser | Existing. |
| `ADMIN` | `cms: F` | Existing role matrix. |
| `CONTENT_MANAGER` | `cms: F` | Existing role matrix; intended content owner. |
| `PACKAGE_MANAGER` | No cms access | Existing; no change. |
| Customers | No admin access | Existing. |

After the CMS migration, run `python manage.py sync_roles` to create/refresh groups with the new `cms` model permissions. Add a test that `CONTENT_MANAGER` can add/change/publish a guide and a non-content role cannot.

### 8.2 Rich text / XSS

- Store body as HTML but sanitize server-side with an allow-list before saving and before rendering.
- Recommended dependency: `nh3` (a maintained ammonia binding) with an allow-list for headings, paragraphs, lists, links, emphasis, blockquotes, line breaks and safe attributes. Pin the version in `requirements.txt`.
- Do not allow `<script>`, `<style>`, `<iframe>`, `<object>`, event-handler attributes, `javascript:` URLs or arbitrary inline styles.
- Render with `|safe` only after sanitization; never render raw admin input unsanitized.
- If the owner does not approve a new dependency, defer rich text and ship plain-text paragraphs with `linebreaks`; do not hand-roll a partial HTML sanitizer. That would be a scope/quality decision, not a silent workaround.
- A WYSIWYG editor (CKEditor/TinyMCE) is optional and not required. A plain textarea with HTML is enough for Phase 03B; adding an editor increases JS/dependency scope.

### 8.3 Image uploads

- Validate extension, MIME/magic bytes, size and decodability.
- Re-encode through Pillow to strip EXIF and embedded payloads.
- Require alt text for published images.
- Store under `MEDIA_ROOT/guides/`; do not serve private documents from public media.
- Add upload tests for valid PNG/JPEG/WebP, oversized file, wrong MIME, double extension and corrupt image.

### 8.4 Public visibility

- Public queries always filter `status=PUBLISHED`.
- Related packages always use `package_queryset()`; related destinations always `is_active=True`.
- Previews require staff and cms permission; noindex.
- Do not expose author email, internal notes, view counts or draft content in public templates.
- `view_count` is aggregate only; do not store IP addresses or user identity for popularity.
- Use `F("view_count") + 1` on detail GET to avoid lost updates; update only that column. If the owner wants to avoid write amplification, batch via cache later; not required for Phase 03B.

### 8.5 Audit

- Use `record_audit` on publish/unpublish/archive/feature changes.
- Record actor, action, entity, summary and changed field names; never log full article bodies or secrets.
- `updated_by` and `published_by` provide an in-row audit trail.

---

## 9. Exact files likely to change

### 9.1 Schema and domain

| Path | Change |
|---|---|
| `apps/cms/models.py` | Add `BlogCategory`, `Tag`, `BlogPost`; status choices; relationships; computed reading time; publish/archive methods. |
| `apps/cms/migrations/0001_initial.py` | Generated additive migration; no changes to existing tables. |
| `apps/cms/apps.py` | No change unless a human-readable verbose name is desired. |
| `apps/cms/services.py` | Published queries, related guides, publish validation, view-count increment, reading-time helper. |
| `apps/cms/admin.py` | Category/tag/post admin, filters, actions, preview link, image validation preview. |
| `apps/cms/views.py` (new) | Guide list/detail/category/tag/preview views. |
| `apps/cms/urls.py` (new) | `guides` URL namespace. |
| `atlas/urls.py` | Mount `path("guides/", include("apps.cms.urls"))` in `i18n_patterns`. |

### 9.2 Templates and frontend

| Path | Change |
|---|---|
| `templates/cms/guide_list.html` (new) | Hero, featured/popular, category sections, latest grid, pagination, empty state. |
| `templates/cms/guide_detail.html` (new) | Article hero, prose body, related destinations/packages/guides, CTA, social metadata. |
| `templates/cms/guide_preview.html` (new, optional) | Staff preview wrapper with noindex banner; may reuse detail template with `preview=True`. |
| `templates/cms/partials/guide_card.html` (new) | Reusable guide card with image/fallback, category, title, excerpt, reading time. |
| `templates/cms/partials/related_packages.html` (new) | Published package cards for guide detail. |
| `templates/base.html` | Add “Travel guides” nav and footer link after approval; preserve Phase 02 items and footer Hotel stays link. |
| `templates/core/home.html` | Travel inspiration uses real guides when available; fallback remains packages. |
| `apps/core/views.py` | Load featured guides for homepage. |
| `templates/destinations/detail.html` | Add related guides section when published guides reference the destination. |
| `apps/destinations/views.py` | Load `guides_for_destination(destination, limit=3)`; keep existing related packages. |
| `templates/packages/detail.html` | Add related guides section when published guides reference the package. |
| `apps/packages/views.py` | Load `guides_for_package(package, limit=3)`; preserve booking sidebar and pricing logic. |
| `static/css/atlas.css` | Guide article/card/reading-time/featured rail styles; reuse existing tokens and `atlas-prose`. |
| `templates/core/search.html` | **Not in Phase 03B.** Defer unified-search guide integration. |

### 9.3 SEO and i18n

| Path | Change |
|---|---|
| `apps/core/seo.py` | Add `article()` JSON-LD helper. |
| `apps/core/sitemaps.py` | Add guides list and published guide detail entries; lastmod; no drafts. |
| `scripts/bn_travel.py` | Bengali UI strings for guides, navigation, empty states, categories. |
| `locale/bn/LC_MESSAGES/django.po` / `.mo` | Recompile with the project extractor. |
| `requirements.txt` | Add `nh3` (or approved sanitizer) if rich HTML is approved. Pin version. |

### 9.4 Tests

| Path | Change |
|---|---|
| `tests/test_guides.py` (new) | Models, publication validation, list/detail, filters, related published packages/destinations, SEO, sitemap, view count, Bengali fallback. |
| `tests/test_guides_admin.py` (new) | `CONTENT_MANAGER` can create/publish; unauthorized cannot; preview staff-only; image/alt validation; actions/audit. |
| `tests/test_seo.py` | Guide canonical/hreflang/JSON-LD/sitemap assertions. |
| `tests/test_query_budgets.py` | Guide list/detail query budgets; related package/destination prefetch. |
| `tests/test_destinations.py` | Destination detail shows related guides only when published. |
| `tests/test_packages` (existing package tests) | Package detail related guides; booking/pricing regression unchanged. |

### 9.5 Explicitly not changing

- `apps/destinations/models.py`, `apps/packages/models.py` — no schema change; only reverse M2M accessors.
- `apps/bookings/`, `apps/payments/`, `apps/pricing/`, `apps/inventory/` — no rule changes.
- `apps/hotels/` — no deletion or new standalone booking.
- `apps/core/roles.py` — no role matrix change; run `sync_roles`.
- API contracts — no guide API in Phase 03B; no `docs/API_CONTRACTS.md` change.
- Phase 02 Hero, package search and SW-01/SW-02 behaviour.
- Phase 03A destination/package integration — extend, do not replace.

---

## 10. Migration and data risks

| Risk | Impact | Mitigation |
|---|---|---|
| Additive migration on existing MySQL database | Low | New tables/indexes only; no existing table alterations. Test on a database copy; no destructive operations. |
| `sync_roles` not run after migration | Medium | `CONTENT_MANAGER` cannot see new models. Add deploy/runbook step and test. |
| Rich HTML XSS | High | Sanitize with an allow-list dependency; test script/event-handler/`javascript:` payloads. |
| Image upload abuse | Medium | MIME sniffing, size cap, Pillow re-encode, alt text; test invalid files. |
| Draft leakage | High | Public queries filter `PUBLISHED`; preview staff-only/noindex; test 404 for drafts. |
| `view_count` write on GET | Low | `F()` update of one column; no user/IP tracking. Exclude from tests that assert zero queries on detail unless explicitly accounted. |
| Duplicate SEO metadata | Medium | Use view context + base template; do not hardcode title/description in guide template. |
| Single-slug strategy vs `slug_bn` | Medium | Explicitly defer `slug_bn`; document that per-language slugs need a separate SEO/i18n WP. |
| Related package leakage | High | Reuse `package_queryset()`; test draft/archived packages absent. |
| Homepage empty guide rail | Medium | Fallback to existing package-derived inspiration until published guides exist; no fake cards. |
| Bengali content gaps | Medium | Fallback fields; admin warning; bilingual QA. |
| Rich text dependency not approved | Medium | If `nh3` is not approved, ship plain-text paragraphs and defer rich formatting; do not hand-roll sanitization. |
| Sitemap growth/lastmod errors | Low | Only published guides; use updated_at; test XML validity and hreflang. |
| Existing destination/package image inconsistency | Low for 03B | Do not migrate existing images; apply the validator to guides only. A later media WP can unify. |

---

## 11. Testing strategy

### 11.1 Model tests

- Slugs unique; category/tag slugs unique.
- `publish()` refuses missing title/excerpt/body/category/meta fields.
- `publish()` sets `published_at` once; re-publish does not overwrite an earlier date.
- `archive()` removes public visibility; re-publish works.
- Reading time computes from body and handles empty/short bodies.
- Bengali fallback returns English when Bengali is blank.
- View count increments atomically on detail GET.
- Deleting/archiving a guide does not affect destination/package rows.

### 11.2 View tests

- Guide list only shows published guides; drafts/archived absent.
- Featured/popular/category/latest sections render with correct ordering.
- Category/tag/destination filters work; invalid slugs return 404 or empty state, not 500.
- Guide detail 404 for drafts; 200 for published.
- Preview 200 for staff, 302/403 for anonymous/customer, noindex.
- Related packages are published only; related destinations are active only.
- Related guides exclude the current guide and drafts.
- Bengali and English pages render; canonical/hreflang correct.
- `Article` and `BreadcrumbList` JSON-LD are valid; no ratings/reviews invented.
- Sitemap includes published guides and excludes drafts/archived; hreflang alternates correct.
- Navigation contains Travel Guides; Phase 02 nav items remain.
- Destination/package detail related guides appear only when published.

### 11.3 Admin tests

- `CONTENT_MANAGER` can add/change/publish a guide.
- `PACKAGE_MANAGER`/customer cannot access guide admin.
- Preview link is staff-only and noindex.
- Publish action reports validation errors and does not partially publish.
- Archive/feature actions update status and write audit events.
- Image/alt validation rejects invalid uploads.
- Admin list filters/search work.

### 11.4 Regression and browser QA

- Full suite under `DJANGO_ENV=test`; expected baseline 619 passed / 3 skipped plus new tests.
- Desktop, tablet and mobile QA for guide list, guide detail, destination related guides, package related guides and navigation.
- English and Bengali screenshots.
- Check console/network errors.
- Confirm package booking, pricing, ON_REQUEST and Phase 02/03A pages unchanged.

### 11.5 Query budgets

- Guide list: bounded queries with prefetch of category/destinations/packages; no N+1 for cards.
- Guide detail: bounded queries; related packages/destinations/guides prefetched.
- Destination/package guide sections: one bounded query, no per-card queries.

---

## 12. Required owner approvals

| # | Decision | Why needed | Recommendation |
|---|---|---|---|
| 1 | **CMS schema** (`BlogCategory`, `Tag`, `BlogPost`) | Adds tables and migration. | Approve the three-model subset; defer `Page`, `MediaAsset`, `Gallery`, `FAQ`, `Menu`, `Banner`. |
| 2 | **Single slug strategy** | Avoids `slug_bn` and per-language canonical complexity. | Approve one global slug for both locales. |
| 3 | **Image architecture A** | `ImageField` + alt text vs central `MediaAsset`. | Approve Option A for Phase 03B; revisit `MediaAsset` when galleries/multiple images are needed. |
| 4 | **Rich-text sanitizer dependency** | `nh3` (or approved alternative) is not currently installed. | Approve `nh3` and pin it; otherwise ship plain-text paragraphs, not hand-rolled sanitization. |
| 5 | **Navigation addition** | Adds “Travel Guides” to Phase 02 primary nav. | Approve Home · Destinations · Packages · Travel Guides · Request a Quote; keep footer “Hotel stays”. |
| 6 | **Popular guides metric** | `view_count` is a new aggregate counter. | Approve aggregate view count, no user/IP tracking; fallback ordering by published_at. |
| 7 | **Homepage/destination/package guide rails** | Extends Phase 03A surfaces. | Approve adding guides only when published; hide empty sections. |
| 8 | **Preview route** | Draft preview before publication. | Approve staff-only preview with noindex; no public draft URL. |
| 9 | **Bengali publication policy** | Bengali content is recommended but not complete today. | Approve English-required/Bengali-fallback for Phase 03B; full bilingual publication can be a later policy. |
| 10 | **No guide API** | Keeps scope to the server-rendered experience. | Approve web-only Phase 03B; API later only if needed. |
| 11 | **Content ownership/translation** | Guides need real editorial content. | Assign a `CONTENT_MANAGER` and a Bengali reviewer before launch. |
| 12 | **Git remote** | No remote configured. | Provide repository URL and access; not a code decision. |

---

## 13. Recommendation summary

1. Implement `BlogCategory`, `Tag` and `BlogPost` in `apps.cms`; no new app, no duplicate model.
2. Use one global slug plus localized title/excerpt/body/meta fields; defer `slug_bn`.
3. Use `ImageField` + alt text now; defer `MediaAsset` until a concrete multi-image/gallery need exists.
4. Sanitize rich HTML with an allow-list (`nh3`) and validate/re-encode uploaded images; do not trust raw admin HTML or file extensions.
5. Build a staff-only preview, publish/archive actions and audit logging; use existing `CONTENT_MANAGER` permissions and run `sync_roles` after migration.
6. Add `/guides/`, `/guides/<slug>/`, category/tag routes and templates; include guides in the sitemap and Article JSON-LD.
7. Add Travel Guides to navigation after approval; connect guides to destinations and published packages using the existing M2M relationships.
8. Build homepage, destination and package guide rails only from published content; hide empty sections and never invent stories.
9. Keep the package as the commercial product: guide CTAs lead to package detail/quote, not a new booking engine.
10. Do not start implementation until the owner approves the schema, slug, image, sanitizer, navigation and popular-guide decisions above.

**No CMS models, migrations, media architecture or source changes were made by this task. Owner approval is required before Phase 03B implementation.**
