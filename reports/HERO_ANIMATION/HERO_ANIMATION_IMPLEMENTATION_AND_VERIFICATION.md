# Animated Hero — Implementation & Verification

Date: 2026-12-08
Scope: homepage hero only (`/en/`). No booking, pricing, payment, API or search-contract changes. No production deployment.

## 1. Asset situation (important)

The two reference illustrations supplied with the brief were **not present anywhere on disk**
(repository, `upload/`, `ATLAS_TRAVEL.zip`, QA archives, `/tmp`). Because the brief forbids crude
segmentation of flattened bitmaps, the hero was rebuilt as **layered, editable inline SVG** that
reproduces the composition, palette and elements of both references:

- Airport (left): front-facing blue airliner with cockpit windscreen and chin panel, swept wings and
  wing-root fairings, nose/main landing gear, white airstairs with handrails, four boarding
  passengers plus ground crew, terminal with tower and radome, runway with markings, sun, three
  cloud banks, distant cross-flying aircraft.
- World map (right): deep-blue map field with cyan continents, white airliner glyphs on dashed
  routes, orange location pins, dotted route network.

Every element is a separate SVG node, so object-level animation is possible without touching pixels.

## 2. Animation implementation

Left (airport), CSS keyframes only:

| Effect | Mechanism | Timing |
| --- | --- | --- |
| Airplane depth float | `hero-plane-float` on the aircraft group (`translateY` + 0.4° roll) | 7.5 s ease-in-out |
| Cloud drift / parallax | `hero-cloud-drift` on three cloud groups, different durations, one reversed | 26 / 34 / 44 s |
| Background aircraft crossing | `hero-distant-cross` (desktop), `hero-distant-cross-m` (mobile) | 28 s / 18 s linear |
| Passenger/crew bob | `hero-traveller-bob` with staggered negative delays | 6 s |
| Sun glow | `hero-sun-glow` opacity | 9 s |

Right (map):

| Effect | Mechanism | Timing |
| --- | --- | --- |
| Aircraft follow routes | SVG SMIL `animateMotion` + `mpath`, `rotate="auto"` for orientation | 3.5–6 s per route |
| Dotted routes animate progressively | `hero-route-flow` on `stroke-dashoffset` | 3.4 s linear |
| Pin pulse / glow | `hero-pin-pulse` scale + opacity on the ring, per-pin delays | 3 s |
| Scene float | `hero-map-float` on the map group | 12 s |

No JavaScript animation loop was added; no new dependencies.

## 3. Preservation

- Layout unchanged: airport left, map right, 50/50 at every breakpoint, overlay centred above both.
- Search overlay markup untouched — same form method/action and the same six controls
  (Destination, Check-in, Check-out, Adults, Children, Search hotels). Form fields verified at
  runtime: `q, check_in, check_out, adults, children`, `GET /en/hotels/`.
- The illustration block was moved verbatim-equivalent into `templates/core/_hero_bg.html` and
  included from `home.html`; nothing else in `home.html` changed.

## 4. Browser verification (cloud Chromium, real page)

| Check | Result |
| --- | --- |
| Both scenes animate simultaneously | 29 running animations (`hero-cloud-drift`, `hero-distant-cross`, `hero-plane-float`, `hero-traveller-bob`, `hero-map-float`, `hero-route-flow`, `hero-pin-pulse`, `hero-sun-glow`) |
| Aircraft follow routes | SMIL plane screen positions change every sample (7 planes, e.g. 771,278 → 875,266) |
| Route animation | `stroke-dashoffset` advances (−31.7 → −126.2 px) |
| Pin animation | ring scale oscillates 0.57 → 2.2 |
| Airport motion | plane float, cloud drift, passenger bob offsets sampled and changing |
| Widths 360 / 390 / 430 / 768 / 1024 / 1280 / 1440 / 1920 | no horizontal overflow at any width (`scrollWidth − innerWidth = −15`) |
| Console | 0 errors on desktop and mobile loads |
| Reduced motion | 0 running animations, animated aircraft hidden, scenes static |

## 5. Evidence

- `qa_artifacts/ui/hero/hero5-1440.png`, `hero5-1920.png`, `hero5-1280.png`, `hero5-laptop-1024.png`,
  `hero5-tablet-768.png`, `hero5-mobile-390.png`, `hero5-360.png`, `hero5-430.png`
- Scene crops: `hero5-airport-1440.png`, `hero5-map-1440.png`
- Reduced motion: `hero5-1440-reduced-motion.png`
- Animation recording: `qa_artifacts/ui/hero/hero-animation.gif` (12 real browser frames, 960×480)
- Before: `qa_artifacts/ui/hero/hero4-*.png` (pre-change hero)

## 6. Automated checks

- `DJANGO_ENV=test manage.py check` — no issues
- `manage.py makemigrations --check --dry-run` — no changes detected
- `DJANGO_ENV=test pytest -q` — **610 passed, 3 skipped** (160 s)

## 7. Files changed

- `templates/core/_hero_bg.html` (new — both layered SVG scenes)
- `templates/core/home.html` (hero background replaced by the include; overlay untouched)
- `static/css/atlas.css` (hero scene/animation styles, responsive rules, reduced-motion rules)

## 8. Known limitations

- The delivered artwork is a hand-built SVG reconstruction of the two reference illustrations, not
  the original bitmaps, because those files were unavailable in this workspace.
- At 360 px the native date inputs clip their placeholder digit (`mm/dd/yyy`); this predates the
  change (`hero4-360.png`) and was left untouched to preserve the search interface.
