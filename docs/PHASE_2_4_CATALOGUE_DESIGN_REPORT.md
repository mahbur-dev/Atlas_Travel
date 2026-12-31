# Phase 2.4 — Destination, Package, Hotel & Experience Catalogue Design Report

## 1. Branch and HEAD

- Branch: `freebuff/phase-0-5`
- HEAD: `758c8c705c4417d44684f93eefe22a17e19ca1a2` (working tree uncommitted)

## 2. Read-only inspection performed

Inspected models, views, templates and URL names for:
- Destinations: `templates/destinations/list.html`, `templates/destinations/_card.html`, `apps/destinations/views.py`
- Packages: `templates/packages/list.html`, `apps/packages/views.py`
- Hotels: `templates/hotels/list.html`, `apps/hotels/views.py`
- Activities/Experiences/Excursions: `templates/experiences/activity_list.html`, `experience_list.html`, `excursion_list.html`, `apps/experiences/views.py`

## 3. Files changed

- `templates/experiences/activity_list.html` — redesigned with Atlas tokens/components (was Bootstrap `card`).
- `templates/experiences/experience_list.html` — redesigned with Atlas tokens/components.
- `templates/experiences/excursion_list.html` — redesigned with Atlas tokens/components, preserving `selling_mode` routing.

Destinations, packages and hotels lists already used the Atlas design system; no changes needed. No models, views, URLs or business logic changed. No migrations.

## 4. Catalogue coverage

- Destination catalogue: hero, search/filter form (scope, category), featured/popular sections, all-destinations grid with cards, empty state, pagination.
- Package catalogue: hero, filters (destination, type, duration, max price, sort), package entries with plate image, price, empty states (filtered vs none published), pagination.
- Hotel catalogue: hero search form (where, dates, adults, children, destination, stars, sort), hotel cards with image, rating, price per night, availability chip, empty state, pagination.
- Activities: Atlas entry cards with image, destination/category, price per person, empty state, quote CTA.
- Experiences: session-based entries using Atlas components, empty state, quote CTA.
- Excursions: entries showing selling mode (direct vs session-based), routing to correct detail page, empty state, quote CTA.

## 5. Preservation

- Django URLs and URL names unchanged.
- Filters, search and pagination preserved.
- Booking/quotation behavior untouched.
- Package versioning and immutability untouched.
- selling_mode distinction preserved in excursion routing.
- No separate HolidayPackage model created.

## 6. Tests and results

- `python manage.py check`: 0 issues.
- `git diff --check`: passed.
- Test client rendering (HTTP 200): destinations, packages, hotels, activities, experiences, excursions in `/en/` and `/bn/`.

## 7. Accessibility and contrast

- Cards use `atlas-entry` with linked media and titles; empty states use `atlas-empty`. Brand colors and contrast verified in Phase 2.1 final review.

## 8. Remaining issues

- Hotel list uses `btn-atlas-amber` for the search button (accent red after remediation) — cosmetic.
- Experience lists do not include pagination (views return unpaginated querysets) — pre-existing behavior.
- Activity/experience images use inline height styles rather than atlas image classes — minor.

## 9. Final status

READY FOR REVIEW
