# SEO verification

All results below come from real HTTP responses served by
`manage.py runserver`, not from the Django test client. Evidence:
`artifacts/qa/live/live-qa.json`, `artifacts/qa/live/live-qa.md`. Canonical
domain used in the run: `ATLAS_SITE_URL`, `http://localhost:8000` in development;
production validates that this is an `https://` origin and refuses `localhost`.

## 1. Canonical URLs

| Page | Canonical |
| --- | --- |
| `/en/` | `http://localhost:8000/en/` |
| `/bn/` | `http://localhost:8000/bn/` |
| `/en/packages/<slug>/` | `http://localhost:8000/en/packages/<slug>/` |
| `/bn/packages/<slug>/` | `http://localhost:8000/bn/packages/<slug>/` |

`apps/core/seo.py::canonical_url` strips the query string, keeps the active
language prefix and always uses `ATLAS_SITE_URL`, never the request host. A
filtered list page such as `/en/packages/?sort=price_low` is canonicalised to
`/en/packages/`, which the pytest suite asserts.

## 2. hreflang

Every public page emits three alternates:

| hreflang | Target |
| --- | --- |
| `en` | the English path |
| `bn` | the Bengali path with the same slug |
| `x-default` | the English path |

The alternates are reciprocal: the Bengali page points back at the English page.
`tests/test_seo.py::test_canonical_and_reciprocal_hreflang` locks this in, and
the live audit re-checks it on the package detail page.

## 3. Sitemap

`/sitemap.xml` returns XML with the sitemap namespace and the xhtml namespace.

| Metric | Value |
| --- | --- |
| Public paths listed | 12 (5 static + 2 destinations + 3 hotels + 2 packages) |
| URL entries (one per path per language) | 24 |
| xhtml alternates | 72 (three per URL) |
| Host | the canonical `ATLAS_SITE_URL` only |
| Private paths | none (`/admin/`, `/accounts/`, `/booking/`, `/agency/`, `/api/` absent) |
| Draft or archived packages | excluded |
| Bengali URLs | present for every English URL |

Only published packages, active destinations and hotels, and the public
storefront pages are listed.

Measured on 2026-12-02 against `atlas_audit`, created from zero and seeded with
`seed_demo` (2 destinations, 3 active hotels, 2 published packages). The count is
derived from the catalogue, not hardcoded: each additional published package,
active destination or active hotel adds one path, which adds two URL entries and
six alternates. The same run is recorded in
`artifacts/qa/live/live-qa.json`.

## 4. robots.txt

```
User-agent: *
Allow: /
Allow: /quotes/request/
Disallow: /admin/
Disallow: /accounts/
Disallow: /dashboard/
Disallow: /portal/
Disallow: /booking/
Disallow: /payments/
Disallow: /agency/
Disallow: /quotes/
Disallow: /api/
Disallow: /i18n/
Disallow: /healthz/
Disallow: /readyz/

Sitemap: <canonical>/sitemap.xml
```

Round 3 fixed two gaps: the staff dashboard (`/dashboard/`) and the quote
detail/accept routes (`/quotes/`) were crawlable. Because `/quotes/request/` is a
public page the sitemap advertises, it is now explicitly allowed; robots
longest-match rules make the specific allow win over the broader disallow.
`tests/test_seo.py::test_robots_txt_disallows_private_paths` asserts the new
rules.

## 5. Open Graph and Twitter

Every page renders `og:site_name`, `og:type`, `og:title`, `og:description`,
`og:url`, `og:image` with declared width and height, `og:locale`
(`en_US` or `bn_BD`), `og:locale:alternate`, `twitter:card`,
`twitter:title`, `twitter:description` and `twitter:image`.

`og:url` always equals the canonical URL, so a shared link never carries a query
string or a wrong language.

## 6. JSON-LD

| Page | Types | Notes |
| --- | --- | --- |
| Home | `TravelAgency` | name, URL, contact point, address |
| Package detail | `Product`, `Offer`, `BreadcrumbList` | offer in BDT with the live price |
| Destination detail | `BreadcrumbList` | no product markup, because a destination is not sold directly |
| Hotel detail | `BreadcrumbList` | no product markup, because the sellable unit is a room type |

No `aggregateRating` or `review` is ever emitted: the platform has no verified
review data, and inventing ratings would be a policy violation. The pytest suite
asserts their absence.

## 7. Meta titles, descriptions and indexing

| Page kind | Robots |
| --- | --- |
| Public catalogue and detail pages | `index,follow` |
| Login, signup, account, quote detail, booking, payment, agency, dashboard | `noindex,nofollow` |

Titles follow `<page title> · <brand tagline>`; descriptions fall back to a
brand-level description when a record has no `meta_description`.

## 8. Reproduce

```
MYSQL_DATABASE=atlas_audit QA_BASE_URL=http://127.0.0.1:8000 \
  .venv-fresh/bin/python scripts/live_qa.py
```

Checks 1–6 in that run cover canonical, hreflang, Open Graph, JSON-LD, sitemap,
robots and private-page indexing.
