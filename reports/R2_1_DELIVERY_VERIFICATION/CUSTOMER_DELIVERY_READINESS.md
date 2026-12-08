# R2.1 — Customer Delivery Readiness

**Date:** 2026-12-08
**Latest commit:** `b571e75` — “Rebuild the homepage hero as an animated airport scene and flight-network map”
**Branch:** `freebuff/ece2a8e4f2c60ec51861a15a`

## 1. Readiness summary

| Question | Answer |
|---|---|
| Safe to start customer UAT? | **Yes**, with the caveats in §3. |
| Ready for final customer delivery? | **Conditionally** — the code and evidence are ready; the hero's exact-reference acceptance is open and the owner approvals in `OUTSTANDING_ISSUES_AND_APPROVALS.md` are unresolved. |
| Is production deployment authorised? | No. Nothing was deployed, and no live payment/email credential exists in the repository. |

## 2. What is proven for `b571e75`

- `b571e75` is HEAD, includes all earlier authorised work, and touches only the hero (template, CSS, evidence, report).
- Hero animates: 29 desktop animations, five map aircraft moving along their routes, flowing route dashes, pulsing pins, floating airport depth; mobile uses the compact scene; reduced motion yields 0 animations and hides aircraft.
- The six-control search overlay is unchanged and still submits `GET /en/hotels/?q=…&check_in=…&check_out=…&adults=…&children=…`.
- SW-07 payment heading correct in English and Bengali at 1440 and 390, no dangling separator.
- SW-09 MFA: one verification per login; revisit, reload and back navigation do not re-prompt; signed-out access redirects to login.
- SW-15 KYC: unauthorised access refused, type/completeness/duplicate validation works, submission `KYC-4CEC73CFC1B9` accepted, admin review read-only, approval recorded and reflected in the portal, documents private (signed access only, foreign user 404, public paths 404).
- Regression: `check` clean, no migration drift, **610 passed / 3 skipped** (221.73 s), docs 0 problems, Bengali 601/601 translated.
- No browser console or application network errors on the home page.

## 3. Conditions and caveats for UAT

1. **Hero is a reconstruction.** The two customer reference illustrations are not in the workspace; the SVG scenes match their composition and palette but are not pixel-exact. UAT should confirm the visual direction, and the customer should supply the originals if exact artwork is required. The current implementation must not be replaced without approval.
2. **SW-01 / SW-02 remain behind WP06.2a.** An ON_REQUEST booking still shows “Pay now” and the departure selector still shows seat counts. The service guard prevents money movement, but UAT will see the UI gap.
3. **NEW-02** shows machine identifiers (`booking.created`, …) on the notification-preferences page in both locales.
4. **NEW-03** — reusing one file in two slots of a single KYC submission returns HTTP 500 (nothing persisted). **NEW-04** — KYC decisions have no staff UI; they must be taken through the service.
5. Pre-existing 360 px native date-input clipping remains, unchanged and outside this phase's scope.
6. Blocked features SW-08, SW-13, SW-16, SW-17 are absent by owner decision, not by defect.

## 4. Delivery artefacts

| File | Contents |
|---|---|
| `DELIVERY/ATLAS_TRAVEL_MARKETPLACE_FINAL_COMPLETE_2026-12-08_R2_2.zip` | complete source at `b571e75` (tracked files, including the hero partial and evidence; excludes `.env`, `.venv`, `.git`, `DELIVERY/`, legacy archives, logs, media, private media) |
| `DELIVERY/ATLAS_QA_EVIDENCE_2026-12-08_R2_2.zip` | this R2.1 report set, R2.2 browser captures, hero captures + GIF, fixtures, pytest/check logs, installation/deployment/limitations references |
| `DELIVERY/SHA256SUMS_R2_2.txt` | SHA-256 of both archives |

Installation is documented in `README.md` (§3 setup, §4 verification); deployment and operational constraints in `docs/OPERATIONS.md`; known limitations in `docs/KNOWN_LIMITATIONS.md` and §3 above.

## 5. Recommended next steps

1. Customer UAT on the R2.2 package, focused on the hero look (with originals if available), payment page, MFA login and agency KYC.
2. Owner decisions for WP06.2a, SW-08/13/16/17.
3. Schedule NEW-02/NEW-03/NEW-04 fixes as a separate authorised change.
4. Only then plan a production deployment with real credentials, TLS and live-gateway verification.
