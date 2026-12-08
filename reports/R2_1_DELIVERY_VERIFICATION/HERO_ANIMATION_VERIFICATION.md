# R2.1 — Hero Animation Verification (at `b571e75`)

**Date:** 2026-12-08
**Commit under test:** `b571e75`
**Browser:** real Chromium session against the running Django dev server (`0.0.0.0:3000`) through its preview origin. No code was changed in this phase.

## 1. Original reference illustrations

The customer supplied two reference illustrations (airport boarding scene; blue world map with aircraft, dashed routes and orange pins). The implementation reconstructs them as layered inline SVG because the bitmaps were not available.

**Checked again in this phase:** a recursive search of the workspace for `*.jpg`, `*.jpeg` and `*.webp` returned **no files**, and the prior evidence archive `upload/ATLAS_HERO_FINAL_QA_EVIDENCE_2026-12-08.zip` contains only screenshots of the site, not the source illustrations. The reference images are **still unavailable**.

Consequence, stated plainly: the current hero is a reconstruction, not a pixel-exact implementation of the references. Exact-reference visual acceptance is **OPEN** and cannot be closed until the customer supplies the two originals. The SVG implementation must not be replaced or deleted without approval.

## 2. Layout and search controls

Measured from the live page with `getBoundingClientRect()`:

| Width | Airport box (left→right) | Map box (left→right) | Same row | Overflow |
|---|---|---|---|---|
| 390 | 0 → 188 | 188 → 375 | yes | 0 px |
| 768 | 0 → 377 | 377 → 753 | yes | 0 px |
| 1440 | 0 → 741 | 684 → 1425 | yes | 0 px |
| 1920 | 0 → 991 | 914 → 1905 | yes | 0 px |

Airport is on the left and the map on the right at every width. At ≥1024 px the two zones overlap slightly behind the translucent search panel (57 px at 1440), as designed.

The overlay was enumerated from the DOM at every width and is unchanged:

```
q (destination)  check_in  check_out  adults=2  children=0  →  "Search hotels"
form method=get, action=/en/hotels/
```

A real submit with `q=Bangkok&check_in=2027-01-10&check_out=2027-01-14&adults=2&children=1` produced exactly `GET /en/hotels/?q=Bangkok&check_in=2027-01-10&check_out=2027-01-14&adults=2&children=1` (HTTP 200, hotels list). No parameter, validation or action changed.

## 3. Animation

Desktop (1440): `document.getAnimations()` reported **29 running animations** across 8 distinct keyframe sets:

| Animation | Target |
|---|---|
| `hero-sun-glow` | sun halo |
| `hero-cloud-drift` | three cloud groups |
| `hero-distant-cross` | distant background aircraft (desktop) |
| `hero-plane-float` | foreground airliner depth float |
| `hero-traveller-bob` | passengers/boarding group |
| `hero-map-float` | whole map panel depth float |
| `hero-route-flow` | dashed route paths (stroke-dashoffset) |
| `hero-pin-pulse` | orange location pins + rings |

Sampled evidence over 4.2 s:

- **Aircraft follow routes:** the five SMIL `animateMotion` icons changed viewport position on every sample, e.g. aircraft 1 `(793,259) → (829,259) → (862,264)`; aircraft 6 `(1234,451) → (1276,471) → (1318,469)`.
- **Routes animate:** `hero-route-flow` is present on the route paths and advances `stroke-dashoffset` continuously.
- **Pins pulse:** the pin ring computed transform cycled `matrix(2.2…) → matrix(1.356…) → matrix(2.2…)`, i.e. scale 0.57→2.2 breathing.

Mobile (390): 22 animations, compact scene selected (`.airport-mobile` display `block`, `.airport-desktop` display `none`), same map aircraft/route/pin behaviour, 0 px overflow.

## 4. Reduced motion

With `prefers-reduced-motion: reduce` emulated at 1440 px:

- `document.getAnimations()` → **0**
- `.plane-icon` computed `display: none` (distant aircraft and map aircraft hidden)
- layout unchanged (airport 0→741, map 684→1425), overflow 0 px
- all six controls still rendered and usable

## 5. Console and network

After clearing the log and reloading `/en/`: no failing application request (all assets and documents `200`, RUM beacon `204`). The only console entries are the cloud-browser harness message “Permissions policy violation: unload is not allowed in this document”, which is not emitted by application code. No JavaScript errors from `atlas.js`, Alpine or htmx.

## 6. Evidence

| File | Content |
|---|---|
| `qa_artifacts/ui/r2_2/hero-r2_2-1440.png` | desktop hero |
| `qa_artifacts/ui/r2_2/hero-r2_2-1920.png` | wide desktop hero |
| `qa_artifacts/ui/r2_2/hero-r2_2-768.png` | tablet hero |
| `qa_artifacts/ui/r2_2/hero-r2_2-390.png` | mobile hero |
| `qa_artifacts/ui/r2_2/hero-r2_2-1440-reduced-motion.png` | reduced-motion desktop |
| `qa_artifacts/ui/hero/hero-animation.gif` | existing animation recording (commit `b571e75`) |

## 7. Verdict

Hero functionality **PASS**: airport and map animate, aircraft follow their routes, route dashes flow, pins pulse, desktop/tablet/mobile layouts hold, reduced motion is respected, and the six-control search is byte-for-byte unchanged in behaviour. Exact-reference visual acceptance remains **OPEN** because the two supplied illustrations are not in the workspace.
