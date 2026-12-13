# Atlas B2C — editorial redesign

Date: 10 December 2026. Frontend only. No model, migration, pricing, booking,
payment, permission or route change. Nothing staged, committed or deployed.

## 1. Design system

`static/css/atlas.css` was replaced with a new system. Identity: a printed
travel journal — warm paper, deep pine ink, a sharp serif for display type, a
quiet grotesque for interface text, hairline rules instead of boxes, and
squared corners (2–3 px).

| Token group | Values |
| --- | --- |
| Ink | `#16211d` ink, `#384741` ink-2, `#6a756f` ink-3 |
| Paper | `#f7f3ea` paper, `#efe8da` paper-2, `#fffdf8` card |
| Brand | `#0f4a3c` pine, `#0a352a` pine-dark, `#a1442b` clay, `#a9873f` gold |
| Rules | `#ded5c3`, `#c2b7a1` |
| Type | Newsreader (display serif), system grotesque (UI), Noto Sans Bengali |
| Scale | 11 / 13 / 15 / 17 px UI, `clamp()` display sizes to 4.4 rem |
| Space | 4 px base, section rhythm `clamp(2.75rem, 6vw, 5.5rem)` |
| Container | 1220 px, 860 px reading, 1440 px wide |
| Radius | 2 px controls, 3 px surfaces |

Fonts are bundled locally in `static/fonts/` (Newsreader and Noto Sans Bengali,
both SIL OFL) with `static/css/atlas-fonts.css`. No external font or image
request is made at run time.

New components: `.atlas-hero` (editorial cover), `.atlas-search-row` (ruled
search bar), `.atlas-plate` (photography or typographic field), `.atlas-entry`
(discovery unit), `.atlas-package-row` (numbered contents list), `.atlas-index`
(ruled index), `.atlas-day` (itinerary timeline), `.atlas-summary` (price and
booking summary), `.atlas-steps`, `.atlas-stat`, `.atlas-empty`, `.atlas-colophon`.

## 2. Pages redesigned

| Area | Files |
| --- | --- |
| Global layout, header, navigation, footer, messages | `templates/base.html` |
| Homepage | `templates/core/home.html` |
| Destinations | `templates/destinations/list.html`, `_card.html`, `detail.html` |
| Packages | `templates/packages/list.html`, `detail.html` |
| Travel guides | `templates/cms/guide_list.html` (header), `partials/guide_card.html`, `guide_detail.html` (header) |
| Checkout | `templates/bookings/pay.html`, `templates/payments/sandbox.html` |
| Account | `templates/core/dashboard.html`, `templates/bookings/my_bookings.html` |
| Shared media partial | `templates/partials/_plate.html` (new) |

The homepage no longer uses the illustrated airport and world-map hero. It is
now a typographic cover with a real destination plate, a ruled search bar, a
destination feature plus index, a numbered package list, guide cards, a dark
custom-trip band and a colophon strip. Section layouts differ on purpose.

## 3. Not yet redesigned

These pages keep their previous markup. They inherit the new tokens, type,
buttons, forms, chips and alerts through the stylesheet, but their layout was
not rebuilt in this pass:

- booking detail, quote request, quote detail, My Enquiries
- login, signup, profile, account settings, password change and reset
- notification inbox and preferences
- hotel list, hotel detail, room selection, unified search results
- error pages (403/404/500)
- agency and staff pages (out of B2C scope)

## 4. Missing assets

The project holds no destination, package or guide photography — only
`media/*/qa.png` placeholders. No stock or generated image was added. Every
image slot renders the real uploaded image when one exists, and otherwise a
typographic plate carrying the place name. Real photography is the single
largest gap between this design and the intended premium finish.

## 5. Verification

```
.venv/bin/python scripts/extract_i18n.py --check --strict   # 894 strings, 894 translated
.venv/bin/python -m pytest tests/test_bengali.py tests/test_browser_b2c.py \
    tests/test_customer_portal.py tests/test_seo.py -q      # 80 passed
```

Browser checks at 1440, 768 and 390 px on home, destinations, destination
detail, packages, package detail, guides, login, signup, dashboard, My Trips and
settings: all HTTP 200, horizontal overflow 0 px on every page. Bengali pages
render with Noto Sans Bengali and 0 px overflow.

Screenshots: `qa_artifacts/redesign/` (untracked).

## 6. Blockers

1. No real photography, as above.
2. Terms of Service and Privacy Policy content and URLs are still owner-supplied.
3. The remaining pages in section 3 need the same treatment in a follow-up pass.
