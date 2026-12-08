# R2.1 — SW-15 Browser QA: agency KYC portal

**Date:** 2026-12-08
**Feature under test:** SW-15 — the agency portal route that submits and tracks a KYC bundle, delegating all validation, storage and audit to the existing `submit_kyc` service.
**Browser:** Chromium (cloud browser), real uploads through the form.
**Commit under test:** `db08673`

## 1. Accounts and data

| Role | Account | Notes |
|---|---|---|
| Agency owner | `agency@atlas.local` | `AGENCY_OWNER` of DTP (Dhaka Travel Partners); MFA-required, confirmed TOTP |
| Compliance reviewer | `admin@atlas.local` | `SUPER_ADMIN`, staff, confirmed TOTP |
| Unrelated customer | `qa.custom@atlas.local` | must not reach the portal |

Only synthetic documents were used. Three tiny PDFs with distinct bytes were generated for the test (`qa-kyc-sample.pdf`, `qa-kyc-identity.pdf`, `qa-kyc-resubmit.pdf`) plus a `.txt` for the rejection case. No real customer document was uploaded.

## 2. Workflow results

| # | Check | Expected | Observed | Result |
|---|---|---|---|---|
| 1 | Agency login | Password + second factor | `302` → `/en/accounts/mfa/verify/` → `/en/agency/` | PASS |
| 2 | KYC portal access | Page with submission form | `/en/agency/kyc/`, 3 file inputs, “Not submitted yet.” | PASS |
| 3 | Valid document upload | Accepted, private storage, review started | `302` → `/en/agency/`, flash “Your KYC documents were submitted for review (KYC-B4C52AF1F7FC).” | PASS |
| 4 | Invalid file type | Refused with a message, no row created | alert “Only PDF, JPEG, PNG and WebP documents are accepted.”, form retained | PASS |
| 5 | Missing required information | Refused with a message | alert “Attach at least one document so the review can start.” | PASS |
| 6 | Submission status | Reference, status chip, document list, no form | “Submitted for review”, `KYC-B4C52AF1F7FC`, both filenames and kinds, 0 file inputs, “already under review” notice | PASS |
| 7 | Admin review view | Read-only record with reviewer context | Django admin shows agency, status, submitter, reference, version; only Close and History actions | PASS |
| 8 | Document admin view | Metadata without private path or hash | shows filename, kind, size, uploader, “Storage backend private_local”; `storage_name` and `sha256` absent (excluded) | PASS |
| 9 | Approval | Decided, reason recorded, visible to agency | `review_agency_submission(..., APPROVE)` → status Approved, version 1, decision reason rendered on the agency page, submission form available again | PASS |
| 10 | Rejection | Decided, reason recorded, visible to agency | resubmission `KYC-0390642A290B` rejected → status Rejected, reason rendered, form available again | PASS |
| 11 | Unauthorised access (anonymous) | Redirect to login | `/en/agency/kyc/` → `/en/accounts/login/?next=/en/agency/kyc/`, no file input | PASS |
| 12 | Unauthorised access (customer) | Refuse, no portal data | redirected to the customer dashboard with “not linked to an agency.”, no file input | PASS |

## 3. Document privacy and access control

The portal renders filenames only. It contains no download anchor, no `<img>`, and no `/media/…` reference; the only read path is the signed endpoint, which the portal does not link. Private storage lives under `private_media/kyc/…`, outside the served media root.

A signed link was minted for the newest document (`document_access_link`, 900 s) and exercised with real session cookies:

| Caller | Endpoint | Result |
|---|---|---|
| Owning agency (signed in) | `/en/agency/kyc/documents/<token>/` | `200`, `application/pdf`, exact 157 bytes, `Cache-Control: private, no-store` |
| Anonymous | same URL | `302` to `/en/accounts/login/?next=…` (login HTML, no document) |
| Unrelated customer (signed in) | same URL | `404` (deliberately indistinguishable from a missing document) |

Direct probes of the storage paths also failed: `/media/kyc/<stored-name>` → `404`, `/private_media/kyc/…` → `404`.

These checks confirm that documents stay private, that no public media URL exists, that an unrelated authenticated user cannot download a file, and that PII handling is unchanged.

## 4. Defects found

| ID | Severity | Description |
|---|---|---|
| NEW-03 | Medium | Uploading the **same file bytes twice in one submission** (for example the same PDF in the trade-licence and identity slots) passes the duplicate pre-check — it excludes the submission being built — and then violates the `sha256` unique constraint. The request returns **HTTP 500** (`IntegrityError at /en/agency/kyc/`) instead of a field message. Documented in `NEW_DEFECT_REGISTER.md`; not fixed in this phase. |
| NEW-04 | Low (gap) | There is no staff-facing UI to record a KYC decision. `KycSubmissionAdmin` is read-only by design and `review_agency_submission` has no view or admin action, so approval/rejection can only be performed through the service (shell or future view). Admin review was therefore verified in the browser (read-only record) and the decision through the service, with the result re-verified in the agency portal. |

Both are recorded as findings only. No source change was made in this phase.

## 5. Evidence

| File | Content |
|---|---|
| `qa_artifacts/ui/r2_1/sw15-kyc-form-1440.png` | Portal with submission form, “Not submitted yet.” |
| `qa_artifacts/ui/r2_1/sw15-kyc-error-empty.png` | Missing-document validation message |
| `qa_artifacts/ui/r2_1/sw15-kyc-error-type.png` | Disallowed file type refused |
| `qa_artifacts/ui/r2_1/sw15-kyc-submitted-dashboard.png` | Post-submit dashboard with success flash |
| `qa_artifacts/ui/r2_1/sw15-kyc-submitted-status.png` | Submitted for review, documents, form hidden |
| `qa_artifacts/ui/r2_1/sw15-kyc-approved.png` | Approved status with review reason |
| `qa_artifacts/ui/r2_1/sw15-kyc-rejected.png` | Rejected status with review reason |
| `qa_artifacts/ui/r2_1/sw15-kyc-customer-denied.png` | Customer refused access to the portal |
| `qa_artifacts/ui/r2_1/sw15-kyc-duplicate-bytes-error.png` | NEW-03: HTTP 500 on duplicate bytes |
| `qa_artifacts/ui/r2_1/sw15-admin-kyc-list.png` | Admin KYC submission list |
| `qa_artifacts/ui/r2_1/sw15-admin-kyc-detail.png` | Read-only admin submission record |
| `qa_artifacts/ui/r2_1/sw15-admin-kyc-document.png` | Document metadata without private path or hash |

## 6. Verdict

The SW-15 portal is **functionally verified** for submission, validation, status tracking, privacy and access control, and the pre-existing `submit_kyc` service remains the authoritative workflow. Two findings are recorded (NEW-03, NEW-04); neither was changed in this phase.
