# Atlas Design System Specification

**Project:** Atlas — International Travel Package Marketplace
**Document:** `ATLAS_DESIGN_SYSTEM_SPEC.md`
**Date:** 2026-12-08
**Status:** Specification for the global premium travel UI/UX redesign
**Scope:** Design-only. No business logic, API, database, booking, pricing, payment, quote or
availability behaviour changed.
**Authoritative visual input:** `Screenshot from 2026-12-08 13-14-05.png` (2D border reference).

---

## 1. Design principles

1. Destination first, price second — imagery and place storytelling lead; price always visible
   but never the hero.
2. Total price, no surprises — the price widget always shows the full breakdown.
3. Mobile is the product — designed at 390 px first, then widened.
4. Works without JavaScript — core browsing, package detail and checkout submission work with
   HTML only; HTMX/Alpine enhance.
5. Bilingual by design — Bengali is never an afterthought; layouts tolerate 30% text growth.
6. Trust is a design element — verified reviews, clear inclusions, cancellation terms and
   support contact on every package page.
7. Accessible by default — WCAG 2.1 AA is a release gate.
8. Flat, precise 2D borders — single line weight, consistent radius, subtle graphite border,
   restrained elevation. No 3D bevels, raised/recessed edges, embossing or layered 3D shadows.

## 2. Implementation location

- `static/css/atlas.css` — tokens + component classes (single source of truth).
- `templates/base.html` — shell (topbar, nav, header search, footer trust row).
- Templates use `atlas-*` classes; Bootstrap 5 remains the underlying framework and is
  restyled by the atlas layer.

## 3. Colour tokens

| Token | Value | Use |
|---|---|---|
| `--atlas-ink` | `#0e2a32` | Headings, body |
| `--atlas-ink-soft` | `#34525c` | Secondary text |
| `--atlas-ink-muted` | `#5d7078` | Metadata, captions |
| `--atlas-teal` | `#0f766e` | Primary actions, links, active nav |
| `--atlas-teal-dark` | `#0a5a54` | Hover/pressed |
| `--atlas-teal-deep` | `#063f3b` | Rim on primary buttons |
| `--atlas-teal-soft` | `#e6f4f1` | Selected chips, subtle backgrounds |
| `--atlas-amber` | `#b45309` | Price emphasis, secondary CTA |
| `--atlas-amber-dark` | `#8a3f07` | Hover |
| `--atlas-amber-soft` | `#fdf1df` | Warning surfaces |
| `--atlas-sand` | `#fbf6ee` | Page canvas |
| `--atlas-surface` | `#ffffff` | Cards, sheets |
| `--atlas-surface-2` | `#fdfaf5` | Soft panels |
| `--atlas-surface-3` | `#f6efe3` | Inset/table header |
| `--atlas-line` | `#e3d9c9` | Dividers |
| `--atlas-line-strong` | `#c9d1d4` | Component borders (light) |
| `--atlas-border` | `#d4dcdc` | Flat border (light) |
| `--atlas-border-strong` | `#bfc9cc` | Flat border (stronger) |
| `--atlas-border-on-dark` | `#3a4a50` | Flat border on dark surfaces |
| `--atlas-danger` | `#b42318` | Errors, sold out |
| `--atlas-success` | `#157347` | Confirmed |
| `--atlas-focus` | `#0d9488` | Focus ring |

Dark surface variant (`[data-bs-theme="dark"]`, `.atlas-dark-surface`) adapts the same tokens
to a dark palette while keeping the same geometry.

## 4. 2D border language (authoritative)

Derived directly from the reference image (`Screenshot from 2026-12-08 13-14-05.png`):
a card on a dark surface with ~12 px radius and a subtle thin dark-grey border, flat.

| Property | Value |
|---|---|
| Line weight | `1px` (single) |
| Corner radius (card/panel/modal) | `--atlas-radius-lg` = `12px` |
| Corner radius (button/input) | `--atlas-radius-sm` = `8px` |
| Corner radius (small) | `--atlas-radius-xs` = `6px` |
| Border colour (light surface) | `--atlas-border-strong` `#bfc9cc` (subtle graphite) |
| Border colour (dark surface) | `--atlas-border-on-dark` `#3a4a50` |
| Elevation (card) | `--atlas-elev-1` = `0 1px 2px …, 0 4px 12px -8px …` (restrained) |
| Elevation (floating) | `--atlas-elev-2` / `--atlas-shadow-float` |
| Focus ring | `0 0 0 3px rgba(13,148,136,.28)` + 3 px outline |

**Forbidden:** multi-layer bevel gradients, inset highlight lines, raised/recessed edges,
embossed text, layered 3D shadows, `box-shadow` stacks that simulate depth beyond a single
restrained drop shadow.

Applied to: buttons, cards, inputs, forms, tables (container), tabs, dropdowns, modals,
offcanvas, accordions, list groups, toasts, alerts, pagination, chips, search panels, stat
tiles, panels.

## 5. Typography

- Sans: `"Segoe UI", system-ui, -apple-system, "Helvetica Neue", Arial, sans-serif`
  (`--atlas-font-sans`). Bengali pages use Hind Siliguri subset (per existing spec).
- Scale: `--atlas-fs-xs` .75rem → `--atlas-fs-3xl` clamp(2.1rem, …, 3.6rem).
- Headings: weight 800, letter-spacing -.02em.
- Body line-height 1.6; max prose width 68ch.

## 6. Spacing

Scale `--atlas-space-1` (.25rem) … `--atlas-space-8` (4rem), multiples of .25rem.

## 7. Breakpoints / responsive

360, 390, 430, 768, 1024, 1280, 1440, 1920 px tested. Mobile-first; sticky price bar
on mobile; filters collapse to drawer below 992 px.

## 8. Component inventory

| Component | Class | Notes |
|---|---|---|
| Button (primary/amber/outline/ghost/danger) | `.btn`, `.btn-atlas-primary`, … | 42 px min height, 1 px border, flat shadow |
| Icon button | `.atlas-icon-btn` | 42×42 |
| Card | `.atlas-card` | border + radius + elev-1; hover lift |
| Search panel | `.atlas-search` | form container |
| Panel | `.atlas-panel` (+ soft/inset) | |
| Stat tile | `.atlas-stat` | |
| Price | `.atlas-price`, `.atlas-price-label` | tabular nums |
| Chip/badge | `.atlas-chip` (+ ok/warn/danger/brand) | pill |
| Table container | `.atlas-scroll-x` + `.atlas-table` | border + radius |
| Tabs | `.nav-tabs` (restyled) | |
| Pagination | `.pagination`/`.page-link` (restyled) | |
| Alerts | `.alert` (+ info/warning/danger/secondary) | |
| Modal/offcanvas/dropdown/accordion | restyled Bootstrap | |
| Hero | `.atlas-hero` (+ sm, media) | |
| CTA band | `.atlas-cta-band` | |
| Empty state | `.atlas-empty` | |
| Timeline | `.atlas-timeline` | |
| Feature | `.atlas-feature` | |
| Auth shell | `.atlas-auth` (+ wide) | |
| Footer | `.atlas-footer` (+ trust row) | |
| Topbar | `.atlas-topbar` | |
| Brand mark | `.atlas-brand-mark` | |

## 9. Motion

- Durations: 120/180/280 ms; easing `cubic-bezier(.22,.61,.36,1)`.
- `prefers-reduced-motion` disables transitions and transforms.
- Hover lift ≤ 2 px; active press 1 px.

## 10. Accessibility

WCAG 2.1 AA. Skip link, landmarks, one h1, labelled forms, `aria-invalid`, visible focus
ring, `lang` per page, reduced motion, tables with scope/captions, modals focus-trapped.
See `docs/ACCESSIBILITY_REPORT.md`.

## 11. Performance budget

LCP ≤ 2.5 s, CLS ≤ 0.1, INP ≤ 200 ms, initial JS ≤ 180 KB gzip, CSS ≤ 60 KB gzip,
images AVIF/WebP responsive, fonts 2 families × 2 weights subset. See `docs/UI_UX_SPECIFICATION.md` §8.

## 12. Design-only guarantee

This redesign touches presentation only: CSS (`static/css/atlas.css`, `static/css/admin.css`),
templates (markup/class changes), and documentation. It does not modify models, migrations,
views' business logic, API contracts, booking/quote/payment/availability logic, or data.
C1 behaviour (unpriced departures) is preserved.

## 13. Verification

- 2D border match verified in internal Cloud Browser: home, packages, and an injected table
  showcase rendered with flat 1 px borders (screenshots
  `qa_artifacts/ui/showcase-home-1440.png`, `showcase-packages-2-1440.png`,
  `showcase-table-1440.png`).
- Full template inventory (37 templates) confirmed to extend `base.html` and use `atlas-*`
  classes.
- Select dropdown arrow glitch fixed (background shorthand reset) in `static/css/atlas.css`.
- `python manage.py check` and template rendering to be re-run after final edits.
