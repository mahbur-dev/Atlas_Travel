# Atlas Premium Animated Homepage Hero — Design Specification (v2)

**Project:** Atlas Travel Marketplace
**Date:** 2026-12-08
**Scope:** Homepage hero UI/UX and animation only. No business logic, API, model, migration,
pricing, booking, quote or availability changes.

## 1. Composition (single animated background + centered overlay)

- The entire hero is **one large animated background**: an airport boarding scene (left) and a
  dotted world map (right) form a single full-bleed background.
- The travel search panel is a **foreground overlay**, horizontally centered, layered above
  the animation with a translucent (0.82) white background + backdrop blur.
- Animation is visible around and behind the search panel; the panel never becomes a
  full-width opaque block.

## 2. Airport animation (follows reference 1)

Original flat 2D vector boarding scene: large white passenger aircraft with blue stripe,
cockpit, passenger windows, open front door; boarding stairs attached; passengers walking up
the stairs and waiting on the tarmac with luggage; terminal building with windows and
departure board; check-in counter; gate sign; control tower; runway with dashed centerline;
ground staff; blue sky with clouds and a distant aircraft.

Loop (14s): ticket/booking confirmation visual → boarding pass received → check-in →
check-in confirmation → walk to gate with luggage → approach boarding stairs → climb
stairs step by step → board aircraft. Only after boarding completes does a separate
departure/takeoff phase move the aircraft along the runway and into the sky. Clouds drift;
distant aircraft crosses the sky; ground staff subtle motion. The main aircraft never
takes off while passengers are boarding.

## 3. World map animation (follows reference 2)

Large dotted world map on a turquoise background: white dotted continents, location pins,
country labels (Bangladesh, India, Nepal, Malaysia, China, Bhutan, Pakistan, Singapore,
Thailand, UAE, Saudi Arabia, United Kingdom) at approximate geographic positions, multiple
dashed curved flight routes from Bangladesh to each destination, airplane icons animating
along routes with staggered timing. Illustrative only, not live schedules.

## 4. Search panel (foreground overlay)

- Centered horizontally and vertically within the hero.
- Translucent background + backdrop blur; strong contrast; flat 2D 1px border.
- Preserves existing form: action `{% url 'hotels:list' %}`, fields q/check_in/check_out/
  adults/children; validation and behavior unchanged (verified submission).

## 5. Layering

Background layer (airport + map) → animation layer (passengers, airplanes, routes, markers)
→ foreground layer (search panel) → interaction layer (fields, buttons). No decorative
element blocks search interaction.

## 6. Responsive

- Desktop (1280–1920): full background, centered overlay, both scenes visible.
- Tablet (768–1024): airport (top) / map (bottom) stacked halves, overlay centered.
- Mobile (360–430): simplified scaling; country labels shrink but remain readable; overlay
  primary focus; no excessive hero height.

## 7. Accessibility & performance

- Decorative SVGs wrapped in `aria-hidden` container; SVGs carry `role="img"` + aria-label.
- `prefers-reduced-motion: reduce` disables all animation (verified: animation-name none).
- No video; inline SVG only; no new dependencies; no layout shift.

## 8. Responsive screenshot matrix

See `qa_artifacts/ui/hero/hero2-<width>.png` (360, 390, 430, 768, 1024, 1280, 1440, 1920).
## 9. Airport journey animation completion (v4) — 2026-12-08

- Desktop airport SVG now runs a synchronized 14s journey: ticket/booking confirmation,
  boarding pass, check-in confirmation, walk to gate, climb boarding stairs step by step,
  board aircraft, then a separate takeoff phase. Aircraft is stationary during boarding.
- Mobile airport SVG is genuinely animated (passenger movement, boarding pass, stairs,
  boarding, takeoff, cloud drift) instead of a static illustration.
- Reduced-motion mode disables all animation (verified).
- World-map routes and aircraft unchanged.
- Search overlay unchanged: only functional form controls and Search hotels button.

## 9. Visual polish (v3) — 2026-12-08

- World map rebuilt as a recognizable dotted continent silhouette (~390 dots, 10px grid)
  with 12 country pins at approximate geographic positions; leader lines for crowded
  labels (UAE, Saudi Arabia, Bhutan). Routes and 5 aircraft remain behind labels.
- Airport scene split into desktop (600×400) and compact mobile (400×300) SVGs.
- Overlay width min(520px, 90vw); translucent backdrop blur retained.
- Mobile (≤479px): compact airport + compact map + pill legend listing all 12 destinations.
- CSS animation selectors corrected to `.atlas-hero-bg-*`; route dash animation targets
  `.routes path`.
