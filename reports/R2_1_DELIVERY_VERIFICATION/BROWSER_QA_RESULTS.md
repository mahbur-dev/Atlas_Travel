# R2.1 — Browser QA Results (SW-07, SW-09, SW-15)

**Date:** 2026-12-08
**Commit under test:** `b571e75` (SW-07/09/15 code is identical to `db08673`; the hero commit touches only hero markup, CSS and evidence)
**Environment:** real Chromium against the dev server, synthetic accounts and synthetic documents only. No real customer data, no live payment, no outbound email.

Accounts: `qa.custom@atlas.local` (customer), `qa.mfa@atlas.local` (ADMIN, confirmed TOTP), `agency@atlas.local` (AGENCY_OWNER, confirmed TOTP), `admin@atlas.local` (SUPER_ADMIN, confirmed TOTP). Codes were generated from each test account's own enrolled secret immediately before use.

## 1. SW-07 — custom booking payment heading

Fixture: `ATL-2026-114849`, `is_custom = True`, `PENDING_PAYMENT`, BDT 150,000, no package version or departure (the defect condition).

| Locale | Width | HTTP | H1 | Identification line | Trailing “·” | Pay action | Overflow |
|---|---|---|---|---|---|---|---|
| en | 1440 | 200 | Complete your payment | `ATL-2026-114849` · `Custom itinerary` | no | Pay in sandbox gateway | 0 px |
| en | 390 | 200 | Complete your payment | `ATL-2026-114849` · `Custom itinerary` | no | Pay in sandbox gateway | 0 px |
| bn | 1440 | 200 | পেমেন্ট সম্পন্ন করুন | `ATL-2026-114849` · `কাস্টম ভ্রমণসূচি` | no | স্যান্ডবক্স গেটওয়েতে পেমেন্ট করুন | 0 px |
| bn | 390 | 200 | পেমেন্ট সম্পন্ন করুন | `ATL-2026-114849` · `কাস্টম ভ্রমণসূচি` | no | স্যান্ডবক্স গেটওয়েতে পেমেন্ট করুন | 0 px |

The heading block renders “STEP 2 OF 2 / Complete your payment / ATL-2026-114849 / Custom itinerary / 150000.00 BDT” with no dangling separator in either locale. **PASS.**

Evidence: `qa_artifacts/ui/r2_2/sw07-pay-{en,bn}-{1440,390}.png`.

## 2. SW-09 — MFA verification flow

| # | Step | Observed | Result |
|---|---|---|---|
| 1 | Password login as `qa.mfa@atlas.local` | `302` → `/en/accounts/mfa/verify/?next=/en/dashboard/`, code field present | PASS |
| 2 | Submit `000000` | stays on verify page, alert “That code is not valid. Try the next one.” | PASS |
| 3 | Submit current valid TOTP | `302` → `/en/dashboard/staff/`, code field gone | PASS |
| 4 | Re-request `/en/accounts/mfa/verify/?next=/en/dashboard/` | lands on `/en/dashboard/staff/`, no code field | PASS |
| 5 | Reload dashboard | still `/en/dashboard/staff/`, authenticated | PASS |
| 6 | Browser Back after success | still `/en/dashboard/staff/`, no prompt | PASS |
| 7 | Signed out, request verify endpoint | `/en/accounts/login/?next=/en/accounts/mfa/verify/%3Fnext%3D/en/dashboard/`, no code field | PASS |

The MFA middleware, the verified-session gate and replay rejection stayed enabled; no security control was disabled. **PASS.**

Evidence: `qa_artifacts/ui/r2_2/sw09-*.png` (6 files).

## 3. SW-15 — agency KYC submission and admin review

| # | Check | Observed | Result |
|---|---|---|---|
| 1 | Anonymous `/en/agency/kyc/` | `302` → login with `next=/en/agency/kyc/`, 0 file inputs | PASS |
| 2 | Signed-in customer `/en/agency/kyc/` | redirected to `/en/booking/my/`, no portal data, 0 file inputs | PASS |
| 3 | Agency portal before submission | “Rejected”, `KYC-0390642A290B`, prior decision reason, prior document listed, 3 file inputs | PASS |
| 4 | Disallowed file type | server message “Only PDF, JPEG, PNG and WebP documents are accepted.”, no submission | PASS |
| 5 | No document attached | message “Attach at least one document so the review can start.” | PASS |
| 6 | Reusing bytes already submitted earlier | message “These exact bytes were already submitted for KYC.” (duplicate pre-check across submissions works) | PASS |
| 7 | Valid submission of two fresh synthetic PDFs | `302` → `/en/agency/` flash “Your KYC documents were submitted for review (KYC-4CEC73CFC1B9).” | PASS |
| 8 | Portal after submission | “Submitted for review”, reference `KYC-4CEC73CFC1B9`, form hidden, “already under review” notice | PASS |
| 9 | Admin list `/admin/agencies/kycsubmission/` | three submissions with statuses, no add link, read-only | PASS |
| 10 | Admin detail | agency, status, submitter, applicant, previous submission, version, decision fields; only Close/History; no save or decision control | PASS |
| 11 | Approval through `review_agency_submission` as `admin@atlas.local` | status `SUBMITTED` → `APPROVED`, version 0 → 1, `reviewed_by = admin` | PASS |
| 12 | Agency portal after approval | “Approved”, reference `KYC-4CEC73CFC1B9`, approval reason rendered, submission form available again | PASS |

### Document privacy and access control

| Caller | Request | Result |
|---|---|---|
| Owning agency (signed in) | signed `/en/agency/kyc/documents/<token>/` | `200`, `application/pdf`, `Cache-Control: private, no-store`, 1457 bytes |
| Anonymous | same URL | `302` → login with `next` |
| Unrelated signed-in customer | same URL | `404` |
| Anyone | `/media/kyc/` | `404` |
| Anyone | `/private_media/kyc/` | `404` |

The portal renders filenames only — no download anchor, no `<img>`, no public media URL. **PASS.**

### Findings unchanged

| ID | Status in this phase |
|---|---|
| NEW-03 (same bytes twice *inside one submission* → HTTP 500) | Still open and reproducible by inspection of the unchanged `_attach_document`; the cross-submission duplicate path correctly returns a message (step 6). Not fixed, not in scope. |
| NEW-04 (no staff UI records a KYC decision) | Still open: admin detail is read-only; the decision was executed through the service and the result re-verified in the portal. Recorded honestly rather than described as browser-driven. |

## 4. Console

Home page reload: no application console errors and no failed application requests (all `200`/`204`); only the cloud-browser harness “unload is not allowed” message. No JavaScript errors during any flow.

## 5. Not run

No live payment, no real KYC document, no email delivery, no load or penetration test. Rejection of a *new* R2.1 submission was not repeated in this phase (approval was); rejection remains covered by the prior-phase submission `KYC-0390642A290B` and its screenshot `qa_artifacts/ui/r2_1/sw15-kyc-rejected.png`.
