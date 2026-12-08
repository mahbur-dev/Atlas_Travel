# Atlas Global Travel Design Research

**Project:** Atlas — International Travel Package Marketplace
**Document:** `ATLAS_GLOBAL_TRAVEL_DESIGN_RESEARCH.md`
**Date:** 2026-12-08
**Status:** Design research complete; feeds `ATLAS_DESIGN_SYSTEM_SPEC.md`
**Scope:** Design-only. No business logic, API, database, pricing, booking, payment, quote or
availability behaviour was changed.

---

## 1. Purpose

This document records the competitor and pattern research that informed the Atlas global
premium travel UI/UX redesign, together with the correction that the Atlas border language is
**2D (flat), not 3D**.

## 2. Authoritative visual reference — 2D border

The owner supplied a reference screenshot (`Screenshot from 2026-12-08 13-14-05.png`) showing a
single UI card on a dark surface (`#181818`) with:

- rounded corners of approximately `12px`;
- a subtle, thin border in dark grey (`#333333`);
- a flat, 2D appearance — no raised edge, no recessed edge, no embossing, no layered 3D
  shadows;
- a sans-serif label ("Unpriced departure") in white/light grey, left-aligned, near the
  lower portion of the card.

**Design correction applied.** All earlier assumptions about 3D bevels, raised edges, recessed
edges, embossed effects and layered 3D shadows were removed. The Atlas border language is now
defined as a flat, precise 2D border: single line weight, consistent corner radius, a subtle
graphite/slate border colour, and a restrained elevation shadow. See
`static/css/atlas.css` (tokens `--atlas-border`, `--atlas-border-strong`,
`--atlas-radius*`, `--atlas-elev-*`) and `ATLAS_DESIGN_SYSTEM_SPEC.md` §4.

## 3. Research method

- Internal Cloud Browser used to load and screenshot four competitor sites at 1440 px (and one
  at 390 px).
- Web search used for pattern vocabulary and UX conventions.
- Atlas baseline screenshots captured at `qa_artifacts/ui/before/` for before/after comparison.

## 4. Competitors inspected (live)

| Site | Status | Viewports captured |
|---|---|---|
| MakeMyTrip | Loaded and inspected | 1440, 390 |
| EaseMyTrip | Loaded and inspected | 1440 |
| Cleartrip | Loaded and inspected | 1440 |
| SOTC | Loaded and inspected | 1440 |
| Yatra | **Failed to load** (HTTP/2 protocol error) — not inspected | — |
| Thomas Cook | **Failed to load** (navigation interrupted) — not inspected | — |

Yatra and Thomas Cook are reported as unavailable; they were not inspected and no claims are
made about them.

Screenshots: `qa_artifacts/ui/research/makemytrip-1440.png`, `makemytrip-390.png`,
`cleartrip-1440.png`, `easemytrip-1440.png`, `sotc-1440.png`.

## 5. Observed patterns

### 5.1 MakeMyTrip (1440 + 390)

- Dense, information-rich hero with a combined search widget (from/to, dates, travellers,
  class).
- Flat white cards with a 1 px light-grey border and ~8–12 px radius; no 3D bevel.
- Prominent price emphasis in a warm amber/orange on white cards; "from" pricing is secondary.
- Sticky top navigation with a compact logo and a hamburger on mobile.
- Mobile: single column, bottom-heavy search, large tap targets (~44 px).

### 5.2 Cleartrip

- Cleaner, more whitespace-driven layout; serif/sans display pairing.
- Flat cards with subtle shadow; blue primary CTA.
- Filters presented as chips with individual clear.
- Emphasis on "recommended" sort and transparent total pricing.

### 5.3 EaseMyTrip

- Bold promotional banners; high contrast amber primary.
- Card borders are flat 1 px grey; radius ~8 px.
- Heavy use of trust badges and coupon/promo surfaces.
- Mobile collapses to a single column with a sticky bottom CTA.

### 5.4 SOTC

- Package-first storytelling: hero imagery, itinerary highlights, inclusions.
- Flat bordered cards; strong section headings; trust strip in footer.
- Quote/on-request CTAs are first-class alongside book.

## 6. Cross-cutting findings

1. **Flat borders dominate.** Every inspected site uses a single thin (1 px) border in a
   neutral grey on white cards. No 3D bevels or embossed edges appear. This matches the
   owner's reference image and justifies the 2D correction.
2. **Price is always secondary to place.** Imagery and destination name lead; price follows.
3. **Sticky price/CTA panels** are standard on package detail and hotel detail.
4. **Mobile tap targets** are consistently ≥ 44 px.
5. **Trust signals** (verified reviews, secure payment, support contact) appear on every
   package and checkout surface.
6. **Empty states** always offer a next action.
7. **On-request / unpriced departures** are handled with an enquiry CTA, never a fake price
   (consistent with the SW-13 C1 rule).

## 7. Atlas design decisions derived from research

- Keep the existing Atlas palette (teal `#0f766e`, amber `#b45309`, sand `#fbf6ee`) rather
  than adopting a competitor's palette; adapt the reference bevel to it.
- Use a flat 2D border language (see §2) applied consistently across buttons, cards, inputs,
  forms, tables, tabs, dropdowns and other components.
- Do not make the whole site dark; the reference card is dark-surfaced but Atlas remains a
  light canvas with dark footer/hero accents.
- Implement the border through shared reusable classes and tokens in `static/css/atlas.css`,
  not inline CSS duplication.
- Preserve all business logic, models, migrations, API contracts, booking/quote/payment and
  availability behaviour (design-only).

## 8. Baseline artefacts

- Baseline screenshots: `qa_artifacts/ui/before/` (home, packages, detail-priced,
  detail-unpriced, destinations, hotels, login, search; desktop + mobile).
- Competitor screenshots: `qa_artifacts/ui/research/`.
- Draft design system (pre-correction, 3D): superseded by the 2D revision in
  `static/css/atlas.css`.
- Branch/HEAD baseline: `freebuff/896e1c0ba7768433881cbbf3` @ `7809d15`.

## 9. Out of scope

Deployment, data mutation, C2/C3/C4/O1, SW-14, PRE-2A-02/03, WP06.2a, and any change to
booking/pricing/payment/quote/availability behaviour.
