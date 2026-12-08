# Bengali catalogue completeness

Measured 2026-12-02 against a clean seeded database (`atlas_audit`) using
`scripts/live_qa.py`, which requests the running server over HTTP and reads the
rendered HTML. Raw evidence: `artifacts/qa/live/live-qa.json` and
`artifacts/qa/live/live-qa.md`.

## 1. Translation memory

| Source | Strings |
| --- | --- |
| `scripts/bn_ui.py` (navigation, forms, account, common interface) | 257 |
| `scripts/bn_travel.py` (catalogue and booking vocabulary) | 134 |
| `scripts/bn_system.py` (statuses, errors, emails) | 65 |
| **Total** | **456** |

`scripts/extract_i18n.py` writes all 458 entries to
`locale/bn/LC_MESSAGES/django.po` and compiles `django.mo`, so template `{% trans %}`
tags resolve without a network round trip.

Brand names (Atlas), product codes (CXB-4D), currency codes (BDT, USD) and
technical identifiers (TOTP, PDF, URI) are intentionally not translated.

## 2. Catalogue coverage

Coverage is the share of seeded records that carry a Bengali value for the field
the customer sees.

| Kind | Bengali value | Records | Coverage |
| --- | --- | --- | --- |
| Destinations | `name_bn` | 2 of 2 | 100% |
| Hotels | `name_bn` | 3 of 3 | 100% |
| Room types | `name_bn` | 4 of 4 | 100% |
| Packages | `name_bn` | 2 of 2 | 100% |
| Itinerary days | `title_bn` | 9 of 9 | 100% |
| Attractions | `name_bn` | 2 of 2 | 100% |

Package long-form fields (`summary_bn`, `description_bn`, `highlights_bn`,
`inclusions_bn`, `exclusions_bn`, `terms_bn`) are populated for both seeded
packages. Destination and hotel long descriptions are populated for all seeded
records.

## 3. Rendered-page verification

| Check | Page | Result |
| --- | --- | --- |
| Bengali package name on the detail page | `/bn/packages/bangkok-ayutthaya-five-days/` | PASS |
| Bengali itinerary day title on the detail page | same | PASS |
| Bengali destination name and summary | `/bn/destinations/coxs-bazar/` | PASS |
| Bengali hotel name and room type | `/bn/hotels/ocean-crest-resort/` | PASS |
| Bengali navigation on the package list | `/bn/packages/` | PASS (Packages and Hotels labels) |
| Page language attribute | `/bn/` and all Bengali pages | `lang="bn"` |
| Open Graph locale | `/bn/` | `bn_BD` |

## 4. Fallback behaviour

`apps/core/i18n.py` implements `localized(english, bengali)` and
`localized_list(english, bengali)`. A Bengali value is used only when the `bn`
locale is active **and** the Bengali string is non-empty; otherwise the English
value is rendered, so a card never shows an empty title.

The live audit proves this end to end: it blanks `name_bn` on a seeded
destination, requests the Bengali detail page, asserts the English name is
rendered, then restores the value. Result: PASS. The database is left unchanged.

## 5. Language switching

The navigation language selector POSTs to `/i18n/setlang/` with a CSRF token and
`next` set to the current path. The live audit performs exactly that request:

1. `POST /i18n/setlang/` with `language=bn` and `next=/bn/packages/` redirects to
   `/bn/packages/`.
2. With the resulting session, `/bn/packages/` renders `lang="bn"` and Bengali
   navigation.

Both checks pass. Switching back to English uses the same form with
`language=en`.

## 6. How to reproduce

```
MYSQL_DATABASE=atlas_audit QA_BASE_URL=http://127.0.0.1:8000 \
  .venv-fresh/bin/python scripts/live_qa.py
```

Exit code 0 and `{"checks": 12, "passed": 12, "failed": 0}` means the Bengali
catalogue, fallback and switching behaviour all still hold.
