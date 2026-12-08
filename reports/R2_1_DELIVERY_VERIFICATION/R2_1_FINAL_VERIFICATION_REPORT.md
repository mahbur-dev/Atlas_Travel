# R2.1 — Final Verification Report

**Phase:** R2.1 — Delivery Verification & QA Evidence Closure
**Date:** 2026-12-08
**Verified commit:** `db08673af5fd5cf9429eab22f129dff124506a3b` (“Fix seven site-wide defects and add the agency KYC portal”)
**Branch:** `freebuff/ece2a8e4f2c60ec51861a15a`
**Rule observed:** verification only. No feature was built, no commercial policy, booking rule, API contract or schema was changed, and nothing was deployed.

## 1. What this phase established

| Area | Outcome |
|---|---|
| R2 source archive equals the commit | 523/523 files byte-identical to `git ls-tree HEAD`; no `.env`, `.venv` or `.git`; extracts cleanly; SHA-256 matches the R2 manifest |
| R2 QA archive | SHA-256 matches its manifest; extracts cleanly; same commit context |
| SW-07 (custom booking payment heading) | Verified in English and Bengali at 1440 px and 390 px; no dangling separator; no overflow |
| SW-09 (MFA session) | Verified: one verification per login; refresh, direct revisit and back navigation do not re-prompt; logout and unauthorised access behave correctly |
| SW-15 (agency KYC portal) | Verified end to end: upload, type and completeness validation, status tracking, read-only admin review, approval, rejection, and strict document privacy (signed links only; foreign user 404) |
| Hero | Verified at eight widths: airport left, map right, side by side, six-control overlay, boarding before takeoff, five aircraft on map routes, reduced-motion support, 0 px overflow; the previously missing `hero4-*` and `anim2-*` evidence now exists |
| NEW-02 | Reconciled in detail: one template, 28 rows, four channels and seven events, no Bengali catalogue entries, affects both locales. Left open, not fixed |
| Regression | `check` clean, no migration drift, **610 passed / 3 skipped** (250.10 s), `verify_docs` 0 problems, Bengali 606/606 |

Detailed evidence is in the seven companion reports in this directory.

## 2. New findings

| ID | Severity | Summary | Action taken |
|---|---|---|---|
| NEW-03 | Medium | Two identical files in one KYC submission bypass the duplicate pre-check and hit the unique constraint, returning HTTP 500 (transaction rolls back, nothing persisted) | Documented with reproduction and suggested fix; **not changed** |
| NEW-04 | Low (gap) | No staff UI records a KYC decision; admin is read-only and decisions run through the service only | Documented; decisions were exercised through the service and the result re-verified in the portal; **not changed** |
| NEW-02 | Low | Notification preferences print raw channel and event codes in English and Bengali | Reconciled; **not changed** |

No finding was silently fixed, and no finding was silently dropped.

## 3. Security findings

- KYC documents are stored under `private_media/kyc/…`, never under the served media root; `/media/kyc/...` and `/private_media/...` both return 404.
- The portal renders filenames only: no download anchor, no image source, no public URL.
- The signed document endpoint returns `200 application/pdf` with `Cache-Control: private, no-store` to the owning agency, redirects anonymous callers to login, and returns **404** to an unrelated signed-in user.
- File-type validation is enforced server-side by the existing `submit_kyc`/`validate_document_upload` path; a `.txt` upload is refused even when the browser's `accept` filter is bypassed.
- MFA enforcement for MFA-required roles is unchanged and deny-by-default; the verified-session shortcut (SW-09) only skips the prompt, not the authentication.
- No credential, secret or real customer document was used or exposed during testing.

## 4. Remaining owner approvals

| Item | State |
|---|---|
| WP06.2a / SW-01 / SW-02 | Not authorised — ON_REQUEST bookings remain enquiry-only at the service layer (PRE-2A-01 intact); the payment page still offers “Pay now” |
| SW-08 (A-06-17) | Policy approved, implementation not authorised |
| SW-13 (A-06-16) | Policy approved, implementation not authorised |
| SW-16 agency self-registration | Awaiting owner approval |
| SW-17 reviews / CMS | Awaiting owner approval |
| NEW-03 fix, NEW-04 staff decision UI | Recommend authorising separately; out of R2.1 scope |
| Production deployment, live payments, live email | Awaiting credentials and explicit authorisation |

## 5. Delivery artefacts

The R2 delivery was preserved untouched. This phase adds two separate archives and their own manifest:

- `DELIVERY/ATLAS_TRAVEL_MARKETPLACE_FINAL_COMPLETE_2026-12-08_R2_1.zip` — source at the verified commit, same exclusion policy as R2 (no `DELIVERY/`, legacy archive, `upload/`, `.env`, `.venv`, `.git`, caches).
- `DELIVERY/ATLAS_QA_EVIDENCE_2026-12-08_R2_1.zip` — this report set, all R2.1 screenshots (SW-07, SW-09, SW-15, NEW-02, admin), the `hero4-*` and `anim2-*` sets, and the raw pytest/check logs.
- `DELIVERY/SHA256SUMS_R2_1.txt` — digests of the two new archives, computed after sealing.

The R2 files (`…_R2.zip`, `ATLAS_QA_EVIDENCE_2026-12-08_R2.zip`, `SHA256SUMS.txt`) are unchanged; their recorded digests still verify.

## 6. What this report does not claim

This phase proves that the R2 implementation is internally consistent, that the four required regression commands pass, that the three remediated flows behave correctly in a real browser, and that the hero renders and animates as designed. It is **not** customer acceptance, not a production-readiness sign-off, and not a security audit: no penetration test, load test or formal accessibility audit was performed, and no deployment was attempted. NEW-02, NEW-03 and NEW-04 remain open.
