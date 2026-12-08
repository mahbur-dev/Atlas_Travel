# R2.1 — Hero Final Evidence

**Date:** 2026-12-08
**Scope:** prove the existing premium hero is unchanged and correct, and close the evidence gap left by the earlier report (missing `hero4-*` and `anim2-*` captures).
**Commit under test:** `db08673`. **No hero code was modified.**

## 1. Method

Real Chromium session against the running dev server. For each supported width the page was loaded fresh, the airport and world-map containers were measured with `getBoundingClientRect()`, the overlay's controls were enumerated from the DOM, and horizontal overflow was measured as `document.documentElement.scrollWidth - window.innerWidth`. Screenshots are element captures of `section.atlas-hero-premium`, taken from the live page — no composites or simulated frames.

## 2. Layout at every supported breakpoint

| Width | Airport box (left→right) | Map box (left→right) | Airport left of map | Same row | Overlay controls | Overflow |
|---|---|---|---|---|---|---|
| 360 | 0 → 173 | 173 → 345 | yes | yes | 6 | 0 px |
| 390 | 0 → 188 | 188 → 375 | yes | yes | 6 | 0 px |
| 430 | 0 → 208 | 208 → 415 | yes | yes | 6 | 0 px |
| 768 | 0 → 377 | 377 → 753 | yes | yes | 6 | 0 px |
| 1024 | 0 → 525 | 484 → 1009 | yes | yes | 6 | 0 px |
| 1280 | 0 → 658 | 607 → 1265 | yes | yes | 6 | 0 px |
| 1440 | 0 → 741 | 684 → 1425 | yes | yes | 6 | 0 px |
| 1920 | 0 → 991 | 914 → 1905 | yes | yes | 6 | 0 px |

At 1024 px and above the two zones overlap slightly behind the translucent search panel (57 px at 1440, intentional); they never stack vertically, and the airport remains on the left with the map on the right at every width.

**Overlay contents, identical at all eight widths:**

```
DESTINATION  CHECK-IN  CHECK-OUT  ADULTS  CHILDREN  Search hotels
```

Inputs enumerated: `q`, `check_in`, `check_out`, `adults` (value 2), `children` (value 0); buttons: `Search hotels`. No eyebrow, headline, lead paragraph, night counter or extra CTA is present inside the overlay.

**Evidence:** `qa_artifacts/ui/hero/hero4-{360,390,430,768,1024,1280,1440,1920}.png` (8 captures).

## 3. Animation evidence

`document.getAnimations()` on the loaded desktop hero reports these running animations:

| Animation | Duration | Target |
|---|---|---|
| `atlas-cloud-drift` | 22 s / 30 s | `cloud`, `cloud2` |
| `atlas-distant-plane` | 18 s | `distant-plane` |
| `atlas-dash` | 1.2 s | `runway-dash` |
| `aircraft-takeoff` | 14 s | `aircraft` |
| `ticket-card` | 14 s | `ticket-card` |
| `journey-passenger` | 14 s | `journey-passenger` |
| `bp-hand` | 14 s | `bp-hand` |
| `desktop-bp` | 14 s | `boarding-pass` |
| `desktop-confirm` | 14 s | `confirm-dot` |
| `atlas-dash` | 2.6 s | 11 route `path` elements |
| `atlas-pulse` | 2.8 s | country `marker-pulse` |

### Boarding, then takeoff (desktop, 14 s cycle)

| Animation time | Passenger transform | Aircraft transform | Interpretation |
|---|---|---|---|
| 0.5 s | `translate(70, 300)` | `translate(0, 0)` | passenger starts at the terminal |
| 2.5 s | `translate(95, 299)` | `translate(0, 0)` | walking to the gate |
| 5.1 s | `translate(196, 300)` | `translate(0, 0)` | crossing the apron |
| 7.1 s | `translate(291, 299)` | `translate(0, 0)` | reaching the stairs |
| 9.2 s | `translate(334, 246)` | `translate(0, 0)` | climbing; aircraft still parked |
| 11.7 s | `translate(311, 257)` | `translate(78.5, -14.7)` | boarded; **takeoff has begun** |
| 14.2 s | `translate(70, 300)` | `translate(0, 0)` | cycle restarts |

The aircraft does not move while the passenger is walking or climbing; its first movement is measured after boarding, which is the required sequence.

### Mobile journey (390 px)

Compact scene is used (`airport-mobile` display `block`, `airport-desktop` display `none`). Measured: passenger `translate(61, 206)` at 1.5 s → `translate(215, 192)` at 8.1 s → `translate(45, 208)` at 13.5 s; aircraft `translate(0, 0)` until 13.5 s, then `translate(17.6, -8.8)`. Same boarding-before-takeoff order, 0 px overflow.

### Aircraft moving along map routes

The five map aircraft are SMIL `animateMotion` elements inside `.plane-icon`, each following an `mpath` route (`r-in` 4 s, `r-np` 3.5 s, `r-cn` 5 s, `r-sg` 4.5 s, `r-uk` 6 s, all infinite). Sampled viewport positions of the five icons changed on every 2-second sample (for example 1101,418 → 1074,434 → 1092,423 → …), confirming continuous motion along the routes. Route dashes animate with `atlas-dash` (2.6 s).

### Reduced motion

With `prefers-reduced-motion: reduce` emulated: `document.getAnimations()` returns **0**, the passenger's computed `animation-name` is `none`, and `.plane-icon` computes to `display: none`. The hero remains fully laid out and overflow stays 0.

## 4. Evidence files

| Set | Files |
|---|---|
| Responsive layout | `qa_artifacts/ui/hero/hero4-360.png` … `hero4-1920.png` (8) |
| Desktop animation stages | `anim2-desktop-t02.png`, `anim2-desktop-t09.png`, `anim2-desktop-t14.png` |
| Mobile animation stages | `anim2-mobile-t01.png`, `anim2-mobile-t08.png`, `anim2-mobile-t14.png` |

Capture names use the measured animation time (seconds) at the moment of the shot. Three stages per breakpoint were retained: walk, stairs/boarding and takeoff. The 11.7 s desktop frame (first aircraft movement) was measured and recorded in the table above but its file was not kept among the final evidence.

## 5. Verdict

The hero is **verified and unchanged**: airport left, world map right, side by side at all eight supported widths, six-control overlay only, boarding before takeoff, five aircraft moving along map routes, reduced-motion support intact, and no horizontal overflow. The previously missing `hero4-*` and `anim2-*` evidence now exists as genuine browser captures.
