# Phase 03D — SEO, Content and Admin Implementation Plan and Owner Decisions

**Date:** 2026-12-09
**Mode:** planning and approval-preparation only. No source code changed, no migration, no data change, no deploy, no push.
**Branch:** `freebuff/ece2a8e4f2c60ec51861a15a`
**HEAD at planning:** `6952c16c6290d828009c9ddef0eaee3e5c2f70f8`
**Verified baseline:** Phase 03A report, Phase 03B final verification report, Phase 03C final verification report.

---

## 1. Current repository state

| Check | Result |
|---|---|
| Branch | `freebuff/ece2a8e4f2c60ec51861a15a` |
| HEAD | `6952c16` (Phase 03C final verification report) |
| Remotes | None. Push is not possible. |
| Staged changes | None |
| Modified tracked files | None |
| Untracked files | Pre-existing DELIVERY zips/sums, Phase 02/03A/03B/03C screenshots, Phase 03B readiness report |
| Django check | No issues (last run 2026-12-09) |
| `makemigrations --check --dry-run` | No changes detected (last run 2026-12-09) |
| Full test suite | 643 passed, 3 skipped (last run 2026-12-09) |

The repository is clean except for pre-existing untracked delivery artifacts. No Phase 03D work has started.

---

## 2. Previous phase reconciliation

### 2.1 Phase 03A — Destination discovery (audit + implementation plan)

- Produced a read-only audit and implementation plan. Many of its proposals were later implemented in Phases 03B and 03C.
- Delivered the destination discovery baseline: list/detail views, search, domestic/international filter, categories, related packages (API + web), sibling destinations (context loaded), SEO helpers, sitemap entries.
- Identified the CMS gap that Phase 03B filled.

### 2.2 Phase 03B — Travel guides CMS (implemented and verified)

- Implemented `apps.cms` models `BlogCategory`, `Tag`, `BlogPost` (single migration `0001_initial`).
- `BlogPost` is the most complete SEO/editorial model in the project: bilingual title/excerpt/body, hero image + alt/alt_bn, bilingual meta_title/meta_description, `bengali_reviewed` gate with reviewer/timestamp, publication validation, nh3 sanitisation, image validation and re-encoding, staff preview with noindex, Article + BreadcrumbList JSON-LD, sitemap entries.
- Admin has publish/unpublish/archive/feature/unfeature/approve-Bengali actions, each writing `record_audit`.
- Public routes: `/en/guides/`, `/en/guides/<slug>/`, `/bn/guides/`, `/bn/guides/<slug>/` (language-prefixed).
- Homepage featured guides rail; destination and package detail related-guide sections (hidden when empty).
- Full regression passed: 638 passed, 3 skipped (at that time).

### 2.3 Phase 03C — Advanced package itinerary (implemented and verified)

- Added `itinerary_days(version)` view model in `apps/packages/services.py`; redesigned `templates/packages/detail.html` as an accessible timeline; expanded `PackageDayInline` fields; Bengali labels; tests.
- No schema change. No booking/payment/pricing change.
- Full regression: 643 passed, 3 skipped. Real live browser QA: 12 captures, 0 console errors, 0 overflow.

### 2.4 What is already done that Phase 03D must not rebuild

See §3 for the full list. In short: the SEO infrastructure, the guide CMS editorial workflow, the sitemap, robots, canonical/hreflang, JSON-LD helpers, image validation module, and the destination/package single-language SEO fields.

---

## 3. Already-completed features (do not repeat)

| Feature | Location | Status |
|---|---|---|
| Canonical URL, hreflang alternates, x-default | `apps/core/seo.py` (`canonical_url`, `language_alternates`) | Complete |
| JSON-LD helpers: breadcrumbs, article, tourist_destination, product_offer | `apps/core/seo.py` | Complete |
| XML sitemap with hreflang alternates and x-default | `apps/core/sitemaps.py` | Complete |
| robots.txt with disallow rules | `apps/core/sitemaps.py` (`robots_txt`) | Complete |
| Base template: canonical, hreflang, OG, Twitter Card, JSON-LD slot, robots meta | `templates/base.html` | Complete |
| Destination detail SEO: meta_title fallback, meta_description, TouristDestination JSON-LD, breadcrumbs, seo_image | `apps/destinations/views.py` | Complete |
| Package detail SEO: meta_title/meta_description, product_offer JSON-LD, breadcrumbs, seo_image | `apps/packages/views.py` | Complete |
| Guide detail SEO: bilingual meta, Article + BreadcrumbList JSON-LD, staff preview noindex | `apps/cms/views.py`, `apps/cms/models.py` | Complete |
| Sitemap includes static pages, guides, destinations, hotels, packages | `apps/core/sitemaps.py` | Complete |
| CMS `BlogPost` bilingual SEO fields (meta_title, meta_description, _bn) | `apps/cms/models.py` | Complete |
| CMS hero image alt text (hero_image_alt, hero_image_alt_bn) | `apps/cms/models.py` | Complete |
| CMS Bengali editorial approval (bengali_reviewed + reviewer + timestamp) | `apps/cms/models.py` | Complete |
| CMS publication validation (required fields incl. SEO, alt text when image set) | `apps/cms/models.py` (`_publication_errors`) | Complete |
| Public image validation (extension, MIME, magic bytes, Pillow decode, size, pixel limit) | `apps/core/validators.py` (`validate_public_image`) | Complete |
| Image re-encoding in admin uploads (strip EXIF/payloads) | `apps/cms/admin.py` (`BlogPostAdminForm.clean_hero_image`) | Complete |
| Destination admin SEO fieldset (meta_title, meta_description, single language) | `apps/destinations/admin.py` | Complete |
| Package admin SEO fieldset (meta_title, meta_description, single language) | `apps/packages/admin.py` | Complete |
| Destination admin hero image preview | `apps/destinations/admin.py` (`hero_image_preview`) | Complete |
| CMS admin SEO fieldset (bilingual) + preview link + image preview | `apps/cms/admin.py` | Complete |
| CMS admin audit logging on publish/archive/feature/approve-Bengali | `apps/cms/admin.py` (`record_audit`) | Complete |
| Empty-catalogue states on list pages and homepage sections | templates | Complete |
| Destination admin attraction inline (name, name_bn, description, image, ...) | `apps/destinations/admin.py` (`AttractionInline`) | Complete |
| Destination admin related packages read-only panel | `apps/destinations/admin.py` (`published_packages`) | Complete |

Phase 03D must reuse these. It must not rebuild them.

---

## 4. Outstanding SEO gaps

### 4.1 Bilingual metadata is inconsistent across modules

| Module | meta_title | meta_description | _bn variants | Bengali review gate |
|---|---|---|---|---|
| `BlogPost` (cms) | yes | yes | yes | yes (`bengali_reviewed`) |
| `Destination` | yes (single) | yes (single) | **no** | **no** |
| `Package` | yes (single) | yes (single) | **no** | **no** |

- Destination and Package meta fields are single-language. Bengali SEO copy cannot be authored, stored or approved.
- Destination view uses `destination.meta_title` (English only) and `destination.meta_description` (English only) with no Bengali fallback path. When the site language is Bengali, the English meta is still emitted.
- Package view uses `package.meta_description` (English only).

Classification: **Requires a new model field** (meta_title_bn, meta_description_bn on Destination and Package) plus **Requires a business-policy decision** (whether to add a Bengali review gate mirroring BlogPost).

### 4.2 No og:image:alt

- `templates/base.html` emits `og:image` but no `og:image:alt`.
- CMS `BlogPost` has `hero_image_alt`/`hero_image_alt_bn` but the base template does not consume them.
- Destination and Package have no alt field at all, so even if the template supported it, there is no value.

Classification: **Can be implemented using existing models and fields** for BlogPost (template change only). **Requires a new model field** for Destination and Package.

### 4.3 Structured data gaps

| Type | Current | Gap |
|---|---|---|
| TouristDestination | Emitted on destination detail | No `image`, no `touristType`, no `containsPlace` for attractions beyond names. Minor. |
| Product/Offer | Emitted on package detail when priced | No itinerary/TouristTrip structured data. |
| Hotel | Not emitted anywhere | No Hotel structured data on hotel detail (if desired). |
| Article | Emitted on guide detail | Complete. |
| BreadcrumbList | Emitted everywhere | Complete. |

Classification: **Can be implemented using existing models and fields** (template/view change, no schema). `TouristTrip` would need itinerary data already available.

### 4.4 Sitemap gaps

- No guide category/tag landing pages in sitemap (only guide detail). Minor.
- No destination category landing pages (none exist as routes). Not a gap to fix in 03D unless approved.
- Sitemap `lastmod` for destinations uses `updated_at`; for packages uses `published_at`. Inconsistent but acceptable.

Classification: **Already implemented and should not be repeated** for the core. Minor improvements are optional.

### 4.5 No canonical enforcement verification for filtered list pages

- `strip_language_prefix` strips the language prefix only; query strings are preserved in `canonical_url`? Actually `canonical_url` calls `localized_path(request.path, ...)` which uses `request.path` (no query string). So filtered list pages canonicalise to the base list URL. This is already the intended behaviour. Verify only.

Classification: **Already implemented and should not be repeated.**

---

## 5. Image-management gaps

### 5.1 Hero image alt text missing on Destination, Package, Attraction

| Model | hero_image | alt field | alt_bn field |
|---|---|---|---|
| `BlogPost` (cms) | yes | `hero_image_alt` | `hero_image_alt_bn` |
| `Destination` | yes | **no** | **no** |
| `Package` | yes | **no** | **no** |
| `Attraction` | `image` (not hero) | **no** | **no** |

- Templates fall back to `display_name` as alt text. This is acceptable as a fallback but is not editorial alt text.
- `DestinationAdmin` and `PackageAdmin` have no alt-text inputs.
- `AttractionInline` has no alt-text input.

Classification: **Requires a new model field** (hero_image_alt, hero_image_alt_bn on Destination and Package; image_alt, image_alt_bn on Attraction).

### 5.2 Image validation is inconsistent across modules

- `BlogPost.hero_image` uses `validate_public_image` validator + admin re-encoding.
- `Destination.hero_image`, `Package.hero_image`, `Attraction.image` have no validator and no re-encoding. Uploads are not validated for type, size or content.
- `apps/core/files.py` covers private KYC documents, not public editorial images.

Classification: **Can be implemented using existing models and fields** (add `validators=[validate_public_image]` to the existing ImageFields; reuse the admin re-encoding pattern). No schema change needed for validation itself, but adding validators to a field does not require a migration (validators are not stored). Re-encoding in admin requires a form, not a model change.

### 5.3 No central media library

- `docs/DATABASE_DESIGN.md` §13.1 plans a `MediaAsset` model. It is not implemented.
- Phase 03B explicitly deferred it (Option A: ImageField + alt text).

Classification: **Requires a new database table** (MediaAsset) — **deferred by prior decision**. Phase 03D should not build it unless the owner re-opens that decision. Recommend continuing with ImageField + alt text.

### 5.4 Image focal point / responsive variants

- No focal-point field, no responsive `srcset` generation.
- Out of scope for 03D unless approved.

Classification: **Requires a new model field** + **Requires a business-policy decision**. Recommend deferring.

---

## 6. Editorial workflow gaps

### 6.1 Bengali editorial approval exists only for guides

- `BlogPost` has `bengali_reviewed`, `bengali_reviewed_by`, `bengali_reviewed_at`, and an admin action `approve Bengali`.
- `Destination` and `Package` have bilingual content fields (`name_bn`, `short_description_bn`, `description_bn`, etc.) but no review gate. Bengali content renders as soon as it is filled.
- This is a content-governance gap: no approval step, no audit trail for Bengali copy on destinations/packages.

Classification: **Requires a new model field** (bengali_reviewed, bengali_reviewed_by, bengali_reviewed_at on Destination and Package) + **Requires a business-policy decision** (whether to gate Bengali display on approval).

### 6.2 Publication readiness checks are inconsistent

- `BlogPost` enforces required fields (title, slug, excerpt, body, category, meta_title, meta_description, alt text when image set) at save and publish.
- `Package` publication goes through `readiness.assert_publishable` (itinerary days 1..duration, hotel segments). It does not check SEO completeness (meta_title, meta_description) or hero image alt text.
- `Destination` has only `is_active` (no publish workflow, no readiness check).

Classification: **Can be implemented using existing models and fields** (extend `assert_publishable` for Package; add a readiness helper for Destination). No schema change.

### 6.3 No staff preview for destinations or packages

- `BlogPost` has a staff preview view (`guides:preview`) rendered with noindex and no view-count increment.
- `Destination` and `Package` have no preview route. Draft destinations (is_active=False) cannot be previewed by staff without a public URL.
- Note: Package already has draft versions that are not publicly visible; a preview of a draft version would be useful.

Classification: **Can be implemented using existing models and fields** (new view, no schema). Requires a decision on whether draft-version preview is needed.

### 6.4 No content ownership / audit trail on Destination and Package

- `BlogPost` has `author`, `updated_by`, `published_by`, `bengali_reviewed_by` with audit logging.
- `Destination` and `Package` inherit `TimeStampedModel` (created_at, updated_at) but have no author/updated_by fields. Changes are not attributed.
- `record_audit` exists (`apps/core/audit.py`) and is used by CMS admin. Destination/Package admin does not call it.

Classification: **Can be implemented using existing models and fields** (call `record_audit` in existing admin actions; no schema needed for audit logging). Adding author/updated_by fields would be a schema change — recommend deferring unless approved.

### 6.5 No bulk content-completeness view

- No admin view lists records missing SEO fields, alt text, or Bengali copy.
- CMS admin has no such view either.

Classification: **Can be implemented using existing models and fields** (admin changelist filters/actions or a simple report view). No schema change.

---

## 7. Content-quality gaps

### 7.1 Missing image detection

- No indicator in admin when a destination/package/guide has no hero image.
- Homepage and cards use fallbacks (letter/gradient) which is acceptable visually, but editors have no way to find gaps.

Classification: **Can be implemented using existing models and fields** (admin list_display boolean or a filter).

### 7.2 Missing metadata detection

- No indicator for records missing meta_title/meta_description.
- No required-field enforcement on Destination/Package publication (Destination has no publish workflow; Package does not check SEO).

Classification: **Can be implemented using existing models and fields** (admin filters + readiness checks).

### 7.3 Missing Bengali translation detection

- No indicator for records missing `_bn` fields.
- `extract_i18n.py` covers UI strings only, not content fields.

Classification: **Can be implemented using existing models and fields** (admin filters or a report view).

### 7.4 Incomplete itinerary detection

- `readiness.py` already validates itinerary completeness for Package publication (days 1..duration, hotel segments).
- No admin-side indicator of incomplete itineraries before attempting publish.

Classification: **Can be implemented using existing models and fields** (expose readiness in admin, e.g. a read-only field or list filter).

### 7.5 Admin-side content completeness indicators

- CMS admin has no completeness column.
- Destination/Package admin has no completeness column.

Classification: **Can be implemented using existing models and fields** (admin `list_display` computed property).

---

## 8. Existing-schema implementation opportunities

These can be done with no migration. They are the recommended first pass (03D-A / 03D-B / 03D-C).

### 8.1 SEO improvements without schema change

1. **Bengali meta fallback in views.** Destination and package views currently emit English-only meta. Even without `_bn` meta fields, the views could fall back to Bengali `display_*` text (short_description_bn, description_bn) when the language is Bengali and meta fields are blank. This is a partial improvement; full bilingual SEO requires schema change.
2. **og:image:alt for BlogPost.** The base template can consume `seo_image_alt` context variable when present. BlogPost views can pass `display_hero_alt`. No schema change.
3. **TouristTrip / itinerary structured data.** Package view already has itinerary_days data available (from Phase 03C). Emit a `TouristTrip` or `ItemList` JSON-LD. No schema change.
4. **Hotel structured data.** Hotel detail view can emit `LodgingBusiness` JSON-LD using existing fields. No schema change.
5. **Sitemap guide category/tag entries.** Add published guide category/tag URLs to sitemap (routes exist). No schema change.
6. **Admin list filters for missing SEO.** Add `list_filter` or a custom admin filter for records missing meta_title/meta_description. No schema change.

### 8.2 Image accessibility without schema change

1. **Apply `validate_public_image` to existing ImageFields.** Add `validators=[validate_public_image]` to `Destination.hero_image`, `Package.hero_image`, `Attraction.image`. This is a code change to the model class but does not require a migration (validators are not stored in the database). However, changing model field definitions is a code change; it should be done carefully and tested.
2. **Admin re-encoding.** Reuse the `BlogPostAdminForm.clean_hero_image` pattern in Destination/Package/Attraction admin forms. No schema change.
3. **Alt-text fallback improvement.** Until alt fields exist, templates can use `display_name` (already done) but also append context (e.g. destination name + "hero image"). Minor.

### 8.3 Content completeness without schema change

1. **Package readiness in admin.** Expose `assert_publishable` result as a read-only field or a changelist action on `PackageAdmin`.
2. **Destination completeness indicator.** A computed property on `DestinationAdmin` showing whether hero_image, short_description, description, meta_title, meta_description are present.
3. **Guide completeness indicator.** A computed property on `BlogPostAdmin` (already has validation; add a list column).
4. **Bulk audit view.** A simple staff view listing records missing required content fields. No schema change.

### 8.4 Editorial workflow without schema change

1. **record_audit in Destination/Package admin.** Call `record_audit` in existing admin save actions. No schema change.
2. **Destination preview.** Add a `destinations:preview` view gated by staff + destination change permission, rendered with noindex. Reuse the CMS preview pattern. No schema change.
3. **Package draft-version preview.** Add a `packages:preview` view for draft versions. No schema change.

---

## 9. Proposed schema changes (owner approval required)

Each proposal below requires an explicit owner decision before implementation. None is approved by default.

### 9.1 Bilingual SEO fields on Destination and Package

| Item | Detail |
|---|---|
| App | `apps.destinations`, `apps.packages` |
| Models | `Destination`, `Package` |
| Proposed fields | `meta_title_bn = CharField(max_length=160, blank=True)`, `meta_description_bn = CharField(max_length=320, blank=True)` |
| Nullable/default | Blank (default empty string). No data migration needed beyond adding columns with default `""`. |
| Impact on existing records | None. Existing English meta is preserved; Bengali fields start empty and fall back to English. |
| Backward compatibility | Fully backward compatible. Existing views continue to work; views can be updated to use `display_meta_title`/`display_meta_description` helpers. |
| Admin workflow impact | SEO fieldset expands to two columns (EN/BN), mirroring BlogPost. |
| Public frontend impact | Bengali pages can emit Bengali meta when reviewed/approved. |
| Migration/rollback | Additive. Rollback = reverse migration dropping the columns (data loss for any Bengali copy entered after). |
| Security/permissions | No new permissions. Reuses existing destination/package admin access. |
| Pros | Consistent bilingual SEO across all content types; matches the BlogPost pattern. |
| Cons | Adds 4 columns; requires view and template updates to consume them. |

### 9.2 Hero image alt text on Destination, Package, Attraction

| Item | Detail |
|---|---|
| App | `apps.destinations`, `apps.packages` |
| Models | `Destination`, `Package`, `Attraction` |
| Proposed fields | `hero_image_alt = CharField(max_length=255, blank=True)` and `hero_image_alt_bn = CharField(max_length=255, blank=True)` on Destination and Package; `image_alt = CharField(max_length=255, blank=True)` and `image_alt_bn = CharField(max_length=255, blank=True)` on Attraction. |
| Nullable/default | Blank. |
| Impact on existing records | None. Templates fall back to `display_name` when empty. |
| Backward compatibility | Fully backward compatible. |
| Admin workflow impact | New inputs in Content fieldset; publication validation can require alt text when an image is set (mirroring BlogPost). |
| Public frontend impact | Better accessibility; og:image:alt can be populated. |
| Migration/rollback | Additive. |
| Security/permissions | None. |
| Pros | Consistent alt-text workflow with BlogPost; improves accessibility and SEO. |
| Cons | More admin fields; publication validation becomes stricter (optional). |

### 9.3 Bengali editorial approval on Destination and Package

| Item | Detail |
|---|---|
| App | `apps.destinations`, `apps.packages` |
| Models | `Destination`, `Package` |
| Proposed fields | `bengali_reviewed = BooleanField(default=False)`, `bengali_reviewed_by = ForeignKey(User, null=True, blank=True, on_delete=SET_NULL, related_name="...")`, `bengali_reviewed_at = DateTimeField(null=True, blank=True)`. |
| Nullable/default | `bengali_reviewed` defaults to False (Bengali copy hidden until approved). FK and timestamp nullable. |
| Impact on existing records | Existing bilingual content becomes hidden on the Bengali storefront until a reviewer approves it. This is a behaviour change: Bengali visitors would see English fallback for destination/package content that was previously shown in Bengali. |
| Backward compatibility | Breaking for content display: Bengali copy that was previously live becomes gated. Requires a content-review pass before enabling. |
| Admin workflow impact | New admin action "Approve Bengali" mirroring BlogPost; new list filter. |
| Public frontend impact | Bengali pages fall back to English for unreviewed records. |
| Migration/rollback | Additive columns; rollback removes the gate (Bengali copy shows again). |
| Security/permissions | Reuses existing admin permissions; reviewer attribution. |
| Pros | Consistent governance across all content types; prevents unreviewed Bengali copy from going live. |
| Cons | Requires a content-review pass; existing Bengali copy may disappear from the Bengali storefront until approved. |

### 9.4 Content authorship and audit fields on Destination and Package

| Item | Detail |
|---|---|
| App | `apps.destinations`, `apps.packages` |
| Models | `Destination`, `Package` |
| Proposed fields | `created_by` / `updated_by` FK to User (nullable). |
| Impact | Auditability improves. |
| Recommendation | **Defer.** `record_audit` already logs admin actions without schema change. Add FKs only if the owner wants persistent attribution. |

### 9.5 MediaAsset central library

| Item | Detail |
|---|---|
| App | `apps.cms` (or new `apps.media`) |
| Proposed | New `MediaAsset` model per `docs/DATABASE_DESIGN.md` §13.1. |
| Recommendation | **Defer.** Phase 03B explicitly chose ImageField + alt text (Option A). Re-open only if the owner wants deduplication, a media browser, or focal points. |

### 9.6 Hotel structured data and TouristTrip itinerary data

No schema change. View/template work only. Listed under §8.

---

## 10. Required owner decisions

These decisions must be made before implementation. Nothing is assumed approved.

| # | Decision | Options | Recommendation |
|---|---|---|---|
| D1 | **Extend bilingual SEO to Destination and Package?** | (a) Yes, add `meta_title_bn`/`meta_description_bn` + display helpers. (b) No, keep single-language meta with English fallback. | (a) for consistency with BlogPost, but only if the team will author Bengali SEO copy. |
| D2 | **Add hero image alt-text fields to Destination, Package, Attraction?** | (a) Yes. (b) No, keep `display_name` fallback. | (a) — low cost, accessibility and SEO benefit. |
| D3 | **Add Bengali editorial-approval gate to Destination and Package?** | (a) Yes, mirroring BlogPost (Bengali copy hidden until approved). (b) No (Bengali copy renders immediately). | (a) if a Bengali reviewer is assigned; otherwise (b) to avoid content disappearing. |
| D4 | **Gate Package publication on SEO completeness?** | (a) Yes, require meta_title/meta_description (and alt text when image set). (b) No (warn only). | (b) first — warn in admin, enforce later. |
| D5 | **Gate Destination activation on content completeness?** | (a) Yes, `is_active` requires minimum fields. (b) No. | (b) — Destination has no publish workflow today; adding one is a larger change. |
| D6 | **Add staff preview for Destination and Package?** | (a) Yes. (b) No. | (a) — reuses the CMS preview pattern; low cost. |
| D7 | **Add Hotel structured data (LodgingBusiness)?** | (a) Yes. (b) No. | (a) if hotel detail pages are indexed. |
| D8 | **Add TouristTrip/itinerary structured data to Package?** | (a) Yes. (b) No. | (a) — data already available from Phase 03C. |
| D9 | **Apply `validate_public_image` to Destination/Package/Attraction ImageFields?** | (a) Yes. (b) No. | (a) — reuses existing validator; improves upload safety. |
| D10 | **Add `record_audit` calls to Destination/Package admin?** | (a) Yes. (b) No. | (a) — low cost, improves auditability. |
| D11 | **Build a bulk content-completeness audit view?** | (a) Yes. (b) No. | (a) — helps editors find gaps. |
| D12 | **Re-open MediaAsset central library?** | (a) Yes. (b) No, keep ImageField + alt text. | (b) — deferred by prior decision; re-open only with a clear need. |
| D13 | **Add author/updated_by FKs to Destination and Package?** | (a) Yes. (b) No, rely on `record_audit`. | (b) — audit logging covers it without schema change. |

---

## 11. Recommended implementation sequence

Adjust if repository evidence or owner decisions suggest a better order. Do not begin implementation until decisions D1–D13 are recorded.

### 03D-A — Existing-schema SEO and metadata improvements (no migration)

1. Add `display_meta_title`/`display_meta_description` helpers to Destination and Package (English only, or with `_bn` if D1 approved).
2. Update destination/package views to emit Bengali-aware meta when language is Bengali (fallback to English).
3. Add `og:image:alt` to `templates/base.html` consuming a `seo_image_alt` context variable.
4. Pass `seo_image_alt` from BlogPost, Destination, and Package views.
5. Add `TouristTrip`/`ItemList` JSON-LD to package detail (from Phase 03C itinerary data).
6. Add `LodgingBusiness` JSON-LD to hotel detail (if D7 approved).
7. Add guide category/tag URLs to sitemap.
8. Add admin list filters for missing meta_title/meta_description.
9. Tests: meta fallback, og:image:alt presence, JSON-LD validity, sitemap coverage.

### 03D-B — Image accessibility and validation consistency (no migration, unless D2 approved)

1. Apply `validate_public_image` to Destination/Package/Attraction ImageFields (code change, no migration).
2. Add admin re-encoding forms for Destination/Package/Attraction (reuse BlogPost pattern).
3. If D2 approved: add alt-text fields (migration) and update templates/admin.
4. Update templates to use alt-text fields with `display_name` fallback.
5. Tests: upload validation, alt-text rendering, fallback.

### 03D-C — Content completeness and admin workflow (no migration)

1. Add `record_audit` calls to Destination/Package admin save.
2. Add staff preview views for Destination and Package (if D6 approved).
3. Add content-completeness computed columns to Destination/Package/BlogPost admin.
4. Add a bulk audit view listing records missing required content fields.
5. Expose Package readiness (`assert_publishable`) in admin.
6. Tests: preview permissions, audit logging, completeness indicators.

### 03D-D — Approved bilingual editorial/schema enhancements (migration required)

Only if D1/D2/D3 approved:

1. Add `meta_title_bn`/`meta_description_bn` to Destination and Package (if D1).
2. Add alt-text fields (if D2).
3. Add Bengali review gate fields (if D3).
4. Generate and review the migration.
5. Update models with display helpers mirroring BlogPost (`_public_text`, `display_meta_title`, etc.).
6. Update admin fieldsets and actions (approve Bengali).
7. Update views and templates.
8. Update publication validation (if D4 approved).
9. Tests: bilingual fallback, review gate, publication validation.

### 03D-E — Structured data, sitemap and final QA

1. Final structured-data review (all types).
2. Sitemap coverage verification.
3. Browser QA: canonical/hreflang/sitemap on live responses, empty-catalogue screenshots, mobile overflow, alt-text presence.
4. Full regression suite.
5. Report and local commit.

---

## 12. Test and browser QA plan

### Unit / integration tests

- Meta fallback tests: Destination/Package emit correct meta_title/meta_description for en and bn.
- og:image:alt presence in rendered pages when alt text exists; fallback when absent.
- JSON-LD validity: TouristDestination, Product/Offer, TouristTrip/ItemList, LodgingBusiness, Article, BreadcrumbList parse as valid JSON.
- Sitemap coverage: all published guides/destinations/packages/hotels present; drafts absent; hreflang alternates present.
- Upload validation: invalid image types rejected on Destination/Package/Attraction (if applied).
- Alt-text rendering: templates use alt field when present, fallback to display_name when absent.
- Preview permissions: anonymous → login redirect; non-staff → 403; staff with permission → 200 with noindex.
- Content-completeness indicators: correct boolean for complete/incomplete records.
- Bengali review gate (if approved): unreviewed records fall back to English on bn pages.

### Browser QA

- Canonical and hreflang verification on live responses (en and bn) for destination, package, guide, hotel pages.
- Sitemap fetch and validation (well-formed XML, correct URLs).
- Empty-catalogue screenshots (homepage, destination list, package list, guide list) at 390/768/1440.
- Mobile overflow check (`scrollWidth - clientWidth = 0`) on all detail pages.
- Alt-text presence in rendered HTML (`img[alt]` non-empty).
- Bengali page visual check: labels and meta render correctly.

### Regression

- Full suite (`pytest -q`) must pass.
- `manage.py check` must pass.
- `makemigrations --check --dry-run` must pass (or document the approved migration).
- `extract_i18n.py --check --strict` must pass.

---

## 13. Risks and dependencies

| Risk | Impact | Mitigation |
|---|---|---|
| Schema changes require owner approval; without it, bilingual SEO and alt text cannot be stored. | Medium | Start with 03D-A (no schema) to deliver value; gate 03D-D on decisions. |
| Bengali review gate could hide existing Bengali copy. | High (content) | Run a content-review pass before enabling; or choose option (b) for D3. |
| Adding validators to existing ImageFields is a code change to model definitions; could affect existing uploads if re-validated. | Low | Validators run on new uploads only; existing stored images are not re-validated. Test carefully. |
| Admin re-encoding forms could strip metadata from existing images on edit. | Low | Follow the BlogPost pattern: re-encode only when a new file is uploaded. |
| Structured data must not invent ratings/reviews. | Medium (SEO penalty) | Reuse existing helpers which deliberately omit ratings. |
| No Git remote; changes cannot be pushed. | Medium | Local commits only; document required sync step. |
| Content operations: no Bengali reviewer assigned yet. | High (launch blocker) | Assign a reviewer before enabling D3. |
| No real guide content in dev DB. | Low (QA) | Use synthetic data in tests; browser QA on empty states. |

### Dependencies

| Dependency | Status |
|---|---|
| Phase 03A destination discovery | Implemented |
| Phase 03B CMS (BlogPost model, admin, views) | Implemented and verified |
| Phase 03C itinerary (itinerary_days service) | Implemented and verified |
| `apps.core.validators.validate_public_image` | Available |
| `apps.core.audit.record_audit` | Available |
| MySQL + Redis for tests | Available in dev environment |
| Git remote | Missing (owner action) |

---

## Summary

Phase 03D is a content-quality and SEO phase. The largest share of it (03D-A, 03D-B, 03D-C) can be done with **no schema change** by reusing the existing SEO infrastructure, image validator, audit logger, and publication-readiness helpers. The remaining share (03D-D) requires **owner-approved schema changes** for bilingual SEO fields, hero image alt text, and a Bengali editorial-approval gate on Destination and Package.

The recommended starting point is **03D-A** (existing-schema SEO improvements), which delivers measurable value (Bengali-aware meta, og:image:alt, TouristTrip JSON-LD, LodgingBusiness JSON-LD) without waiting for schema decisions. Schema changes (03D-D) should only begin after decisions D1–D3 are recorded.

No implementation has been started. No source code, migration, data, deploy or push has been performed.

---

**End of report.**
