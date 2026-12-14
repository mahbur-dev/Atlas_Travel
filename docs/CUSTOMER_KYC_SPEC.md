# Customer KYC — Technical Specification and Security Assessment

**Project:** Atlas — International Travel Package Marketplace
**Document:** `CUSTOMER_KYC_SPEC.md`
**Date:** 2026-12-14
**Phase:** Phase 1 (Baseline Correction & Design Foundation)
**Status:** Specification only. No models, migrations, views or templates are added in Phase 1.
**Scope:** Customer (B2C) identity verification, separate from the existing agency (B2B) KYC.
**Owner blockers recorded:** approved identity-document set; staff review UI decision; retention period.

---

## 1. Purpose and separation

Atlas already verifies agencies through `apps.agencies.kyc` (WP-05.3): a submission with
one or more private documents, a state machine, an append-only review audit trail, signed
short-lived document links, and private storage. Customers are a separate population with
different risk, volume and document expectations. Customer KYC must not reuse agency rows,
permissions or URLs, and must not weaken agency KYC.

Customer KYC is **opt-in / triggered**: it is required before a customer can perform
high-risk actions (for example, a high-value booking, a refund to a new payment method,
or a loyalty redemption). Ordinary browsing and low-value bookings do not require it.

## 2. Reuse of the agency architecture

Customer KYC reuses the proven building blocks, renamed and scoped to customers:

| Agency component | Customer equivalent | Notes |
|---|---|---|
| `KycSubmission` | `CustomerKycSubmission` | FK to `accounts.User` (customer), not `Agency`. |
| `KycDocument` | `CustomerKycDocument` | Same private-storage + SHA-256 + detected-kind validation. |
| `KycReviewAction` | `CustomerKycReviewAction` | Append-only, immutable, optimistic lock via `version`. |
| State machine | Same states | SUBMITTED -> UNDER_REVIEW -> APPROVED / REJECTED, RESUBMITTED, WITHDRAWN. |
| `RetentionPolicy` | Reuse as-is | One shared, owner-approved policy; deletion disabled until approved. |
| `require_document_access` | `require_customer_document_access` | Owner = the customer; staff with `view_kyc_documents` (or a new `view_customer_kyc_documents`). |
| `document_access_link` / `resolve_document_token` | Same helpers | 300 s signed links, same `apps.core.files` token. |
| `store_document` / `validate_document_upload` | Same | WP-05.1 validators (type, size, magic bytes). |
| `review_kyc` service | `review_customer_kyc` | Same optimistic-lock + audit behaviour. |

No change to agency KYC is required or made.

## 3. Data model (proposed, not implemented)

`CustomerKycSubmission` (UUID, TimeStamped):
- `user` FK `accounts.User` (customer), on_delete CASCADE, related_name `kyc_submissions`.
- `status` CharField (choices = same as agency).
- `submitted_by` FK User, SET_NULL (audit).
- `applicant_name`, `applicant_email` (denormalised for review).
- `request_reference` unique (`CKYC-…`).
- `previous` self-FK (resubmission chain).
- `decision_reason` TextField.
- `reviewed_by`, `reviewed_at`, `decided_at`.
- `retention_policy` FK RetentionPolicy, PROTECT.
- `retention_applies_to` bool.
- `version` PositiveIntegerField (optimistic lock).
- `open_key` generated column enforcing one open submission per customer (NULL-safe, MySQL).

`CustomerKycDocument` (UUID, TimeStamped):
- `submission` FK.
- `kind` CharField (document kind chosen from the approved set — see blocker B1).
- `original_filename`, `storage_name` (unique), `detected_kind`, `byte_size`, `sha256` (unique).
- `uploaded_by` FK User.
- `storage_backend` default `private_local`.
- `retention_deleted_at` (soft-delete flag, never hard-deleted by app code).

`CustomerKycReviewAction` (UUID, TimeStamped):
- `submission` FK PROTECT, `actor` FK PROTECT.
- `action` APPROVE / REJECT / REQUEST_MORE_INFO.
- `reason` (required, non-blank), `notes`.
- `before_version`, `after_version`.
- `ip_address`, `user_agent`.
- Append-only: no update/delete at application or DB level (same immutability as agency).

Permissions:
- `submit_customer_kyc` (customer self-service, implied by authentication).
- `review_customer_kyc` (staff reviewer).
- `view_customer_kyc_documents` (staff reviewer).
- `view_customer_kyc_audit` (staff audit).

## 4. Security assessment

### 4.1 Storage
- Documents are stored in **private storage outside the web root** (same as agency KYC:
  `private_media/kyc/` in dev, a non-public bucket/prefix in production). They are never
  served by the static file handler or a public URL.
- `store_document` (WP-05.1) validates MIME type, file size and magic bytes before
  storage; the detected kind is recorded separately from the claimed kind.

### 4.2 Access control
- `require_customer_document_access(document, user)`:
  - Unauthenticated -> `AccessDenied` (sign in required).
  - Staff with `view_customer_kyc_documents` (or `is_staff` with the permission) -> allow.
  - The owning customer (`document.submission.user_id == user.id`, active) -> allow.
  - Anyone else -> `NotFound` (not `Forbidden`), so a foreign submission is never revealed.
- Signed links: `issue_access_token` / `verify_access_token` from `apps.core.files`, 300 s
  default expiry, single-use-ish (verified then access-checked again). No public URL is ever
  generated.

### 4.3 PII handling
- Customer identity numbers (passport, national ID) are stored with `EncryptedCharField`
  (Fernet, same as `CustomerProfile.passport_number`) where a number is captured. Document
  bytes are not encrypted at rest in Phase 1 (same as agency KYC); the storage location and
  access control are the protection. Encryption-at-rest of bytes is recorded as a future
  hardening item.
- `masked_passport`-style masking is used in any non-review UI; full numbers require
  `view_pii`.
- No customer document content is logged; audit records store only storage name, kind,
  size and a SHA-256 prefix.

### 4.4 State and integrity
- One open submission per customer enforced by the `open_key` generated column (MySQL-safe,
  same pattern as agency).
- Optimistic locking via `version`: a second reviewer cannot overwrite a decision made
  while they were reading.
- Append-only review actions: no edit/delete; corrections are new submissions.
- Rejection requires a written reason (`reason` non-blank), surfaced to the customer.
- Approval is the only action that changes a customer capability (e.g. unlocks high-value
  booking); rejection and request-more-info never unlock anything.

### 4.5 Retention and deletion
- Reuse `RetentionPolicy`. Deletion is disabled until the owner approves a period and
  switches `is_active` on. No automatic deletion runs in Phase 1 or before approval.
- Documents are flagged (`retention_deleted_at`), never physically deleted by application
  code, until the approved policy is active.

### 4.6 Threats considered
- Cross-customer document access: blocked by ownership check + `NotFound` on miss.
- Privilege escalation via query parameters: agency is resolved from membership, never from
  a query param; customer submission is resolved from `request.user`, never from a param.
- Token replay: signed links expire in 300 s and are re-checked against access.
- Duplicate bytes: SHA-256 uniqueness prevents the same file being attached twice across
  submissions (same as agency).
- Staff over-reach: separate permission `view_customer_kyc_documents`; agency reviewers do
  not automatically get customer access.

## 5. API surface (proposed)

Customer (authenticated):
- `POST /account/kyc/` — submit (multipart, one or more documents).
- `GET /account/kyc/` — current submission status + decision reason.
- `POST /account/kyc/withdraw/` — withdraw an open submission (reason required).
- `GET /account/kyc/document/<uuid>/` — signed-link redirect (access-checked).

Staff (permission-gated):
- `GET /staff/kyc/customers/` — queue.
- `GET /staff/kyc/customers/<uuid>/` — detail + documents.
- `POST /staff/kyc/customers/<uuid>/decide/` — approve / reject / request more info (reason required).
- `GET /staff/kyc/customers/document/<uuid>/` — signed-link redirect.

No public or anonymous endpoint exists. All endpoints are CSRF-protected and rate-limited
with the existing throttle classes.

## 6. Owner blockers (must be resolved before implementation)

- **B1 — Approved identity document set.** Which documents are accepted (passport, national
  ID, driving licence, etc.), per country, and whether a selfie/liveness check is required.
  The `kind` choices and validation rules depend on this. **No document list is invented.**
- **B2 — Staff review UI.** Whether customer KYC review is done in the Django admin
  (Jazzmin) or a dedicated staff portal. Agency KYC has no wired review UI yet; this is a
  shared decision.
- **B3 — Retention period.** Owner must approve a period before `RetentionPolicy.is_active`
  can be switched on. Until then, deletion stays disabled (A-4).
- **B4 — Trigger policy.** Which customer actions require KYC and at what value threshold.
- **B5 — Data subject rights.** Export/delete handling for KYC documents under the chosen
  retention policy.

## 7. What is NOT in Phase 1

No migration, model, view, URL, template or test is added. This document is the deliverable
for Phase 1. Implementation is deferred to the phase that owns customer onboarding work,
after the owner resolves B1–B5.
