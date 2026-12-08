# Phase 05 plan — Commerce and partner completion

**Document ID:** PLAN-05-001
**Version:** 1.0 (draft for approval)
**Status:** **PLANNING ONLY — NOT APPROVED, NOT STARTED**
**Date:** 2026-12-03
**Baseline:** `3004180` on `freebuff/896e1c0ba7768433881cbbf3`
**Companion documents:** `PHASE_05_AUDIT.md`, `PHASE_05_ACCEPTANCE_CRITERIA.md`,
`PHASE_05_RISK_REGISTER.md`, `PHASE_05_TEST_STRATEGY.md`,
`PHASE_05_EXECUTION_PLAN.md`

---

## 1. Purpose

Phase 04 delivered a working, bilingual storefront with catalogue, pricing,
booking, payment, quote and agency **sandbox** flows. It did not deliver every
must-have in the PRD, and the readiness audit found five defects that are unsafe
to carry into any real commercial use:

1. passport numbers are stored and displayed in plaintext;
2. booking statuses can be changed to anything, so the state machine is not a
   state machine;
3. agency credit is not enforced and there is no agency onboarding or KYC;
4. the API promised by `API_CONTRACTS.md` does not exist beyond catalogue reads;
5. the booking has no voucher and notifications stop at English email.

Phase 05 closes those gaps. It is **not** a rewrite, not a new architecture and
not Phase 05 of the original 2026-11-27 roadmap (that plan called Phase 05
"Booking & Payments", which is already implemented under the re-baselined phases).
It is the next commercial-completion phase on the actual code.

## 2. Scope

**In scope.** PII and document protection; an enforced booking/stay state
machine; agency onboarding, KYC, members, credit and ledger; the commerce API v1;
vouchers and booking-document delivery; notification completion; audit and
performance gates; documentation reconciliation.

**Out of scope for Phase 05.** CMS, blog, reviews, FAQ, galleries, contact forms,
newsletter, redirect manager, analytics dashboards, report exports, live payment
gateway, TLS/deployment, monitoring infrastructure, load/UAT, human
screen-reader audit and any production-readiness claim. Those move to Phases
06–08.

**Unchanged.** The single `atlas/settings.py`, MySQL-only design, modular
monolith, existing published/archived immutability, sitemap rules, bilingual
routing, and every existing test and business rule. No MongoDB, Prisma, Node
backend or split settings are introduced.

## 3. Re-baselined phase sequence

| Phase | Name | Status on 2026-12-03 |
| --- | --- | --- |
| 00 | Planning and architecture | COMPLETED (historical) |
| 01 | Delivered foundation, catalogue and storefront (as recorded in `PHASE_STATUS.md`) | COMPLETED |
| 02 | Package booking, sandbox payments and documents | COMPLETED (sandbox only) |
| 03 | Quotes, B2B agency portal and pricing precedence | COMPLETED |
| 04 | Bengali, SEO, accessibility and QA evidence | COMPLETED |
| 05 | Commerce and partner completion | **PLANNED — this document** |
| 06 | CMS, community and growth content | NOT STARTED |
| 07 | Analytics and reporting | NOT STARTED |
| 08 | Launch readiness and operations hardening | NOT STARTED |

The original 00–09 roadmap is retained in `ROADMAP.md` as history. Its phase
numbers no longer match what was delivered; Phase 05 uses the sequence above.

## 4. Work packages and priority

| WP | Name | Priority | Depends on | Estimate | Complexity |
| --- | --- | --- | --- | --- | --- |
| WP-05.1 | PII and document protection | P0 — must | none | 2 weeks | High |
| WP-05.2 | Booking status and stay lifecycle | P0 — must | none | 2 weeks | Medium–High |
| WP-05.3 | Agency onboarding, KYC, credit and ledger | P0 — must | WP-05.1 storage | 3 weeks | High |
| WP-05.4 | Commerce API v1 | P1 — must for partners/mobile | WP-05.1–05.3 | 3 weeks | High |
| WP-05.5 | Voucher and booking-document delivery | P1 — must | WP-05.1, WP-05.2 | 1.5 weeks | Medium |
| WP-05.6 | Notification completion | P1 — must | WP-05.2, WP-05.3 | 1.5 weeks | Medium |
| WP-05.7 | Audit, query budgets and operational visibility | P2 — should | all above | 1.5 weeks | Medium |
| WP-05.8 | Documentation and evidence reconciliation | P0 — must | continuous | 1 week | Medium |

P0 means a defect that blocks safe commercial use; P1 means a must-have in the
PRD or required by a customer/partner; P2 means production quality.

---

## 5. WP-05.1 — PII and document protection

| Field | Specification |
| --- | --- |
| Objective | Encrypt passport and identity-document fields at rest, remove plaintext PII from admin and logs, and give KYC/proof documents validated private storage with signed access. |
| Business value | Removes the highest-severity privacy exposure, satisfies the promise in `SECURITY.md` §6.1 and reduces legal and reputational risk for customer and agency data. |
| Dependencies | New field-encryption key supplied as an environment variable; owner approval of retention policy. No dependency on WP-05.2. |
| Files and modules | New `apps/core/encrypted.py` and `apps/core/files.py`; `apps/accounts/models.py` and `apps/bookings/models.py` (encrypted fields, masked display); `apps/accounts/admin.py` and `apps/bookings/admin.py`; `apps/core/logging.py` (PII filter); `apps/hotels/models.py` (image validation); settings validation; new tests. |
| Database changes | `accounts.0005_encrypt_identity_fields` and `bookings.0003_encrypt_identity_fields`: copy plaintext into ciphertext columns, verify, then null the old columns; no in-place irreversible overwrite. A version byte or key-id prefix is stored with each ciphertext so rotation is possible. The reverse migration keeps the encrypted column and restores access through the old key; it never writes plaintext back by default. |
| API and UI changes | No new public endpoint. Admin passport fields become masked and read-only; a privileged reveal is audited and never returns a full number in list views. KYC/proof download requires ownership or staff permission and a short-lived signed URL. Upload forms accept only JPEG/PNG/WebP/PDF, are size-capped, sniffed by magic bytes and re-encoded for images. |
| Security implications | Field encryption is not a substitute for access control; both are required. Keys live only in the environment/secret manager, never in the repository. Losing the key makes existing values unreadable, so key custody and rotation are owner decisions. Logs must never contain passport numbers, bank details or uploaded-document paths. |
| Test strategy | Round-trip encryption/decryption; key rotation with old and new keys; data-migration test on a seeded database; rejection of wrong type, oversize file, double extension and content mismatch; signed-URL expiry; masked admin list and masked log line. See `PHASE_05_TEST_STRATEGY.md` §4. |
| Browser QA journeys | J9: customer uploads a KYC document and downloads it again; J10: staff reviews it without seeing another customer's document; J11: a customer cannot download another customer's document. |
| Acceptance criteria | No passport value is readable in the database, admin list, log or export; every stored value uses the versioned ciphertext; file validation rejects the defined bad cases; all existing 292 tests still pass. |
| Risks and rollback | Data migration is the main risk. Keep the plaintext column until the encrypted copy is verified, take a backup before migration and keep the key version. Roll back by reverting the code and leaving ciphertext unread, or by restoring the database snapshot. |
| Complexity and estimate | High; two developer-weeks including migration, admin and tests. |

## 6. WP-05.2 — Booking status and stay lifecycle

| Field | Specification |
| --- | --- |
| Objective | Replace the unguarded `set_status()` with an explicit transition matrix, audit every transition, and implement hotel check-in, check-out and no-show as real workflows. |
| Business value | Prevents a cancelled booking from being confirmed, a refunded booking from being travelled, and a no-show from being silently treated as completed. Makes the `INVALID_TRANSITION` contract real and gives operations a defensible audit trail. |
| Dependencies | None. Must land before WP-05.4 and WP-05.5 so APIs and vouchers use one state machine. |
| Files and modules | New `apps/bookings/transitions.py`; `apps/bookings/models.py` (`set_status` validates, timestamps stay in history); `apps/bookings/views.py` and `apps/bookings/admin.py` (actions instead of a free status field); `apps/core/enums.py` if labels change; `templates/bookings/detail.html`; new tests. |
| Database changes | `bookings.0005_booking_state_constraints`: a check constraint that hotel-only states cannot apply to package bookings and package-only states cannot apply to hotel bookings; an index on `(status, product_type)` if the query plan needs it. No second status table: `BookingStatusHistory` remains the history. |
| API and UI changes | Customer detail gains check-in/out/no-show buttons only when the transition is legal and the actor is staff; a refused transition returns 409 with `INVALID_TRANSITION`. Admin status is read-only; actions call the service. The API in WP-05.4 reuses the same matrix. |
| Security implications | Refusal must happen on the server even if the button is hidden. Staff-only actions require an explicit permission, not `is_staff`. Every transition is written to the append-only audit log with actor, reason and old/new state. |
| Test strategy | A table-driven test over every status pair; every legal transition; every illegal transition refused; admin action path; direct model path; concurrent check-in; check-in only after the stay date; no-show only after the check-in date; voucher and refund interaction. |
| Browser QA journeys | J12: staff checks in, then checks out a hotel booking; J13: staff marks a no-show; J14: a cancelled booking shows no check-in action. |
| Acceptance criteria | Exactly the documented legal transitions succeed; all other pairs return 409 and leave state and history unchanged; existing package/hotel booking and cancellation tests still pass; no state can be set through admin form fields. |
| Risks and rollback | Existing fixtures may contain states the matrix rejects. Seed and fixtures are reviewed before merge. Roll back by restoring the previous model method and reverting admin actions; the new history rows remain harmless. |
| Complexity and estimate | Medium–High; two developer-weeks. |

## 7. WP-05.3 — Agency onboarding, KYC, credit and ledger

| Field | Specification |
| --- | --- |
| Objective | Give agencies a self-service application and KYC path, an admin approval decision, member invitations, an enforced credit limit and a real append-only ledger with statements. |
| Business value | Makes the B2B channel usable without hand-editing the admin, prevents over-limit bookings and gives finance a statement that reconciles to payments and refunds. |
| Dependencies | WP-05.1 for private KYC document storage and encryption. Approval of the credit and KYC policy. |
| Files and modules | New `apps/agencies/forms.py`, `apps/agencies/services.py` (currently empty), views and URLs for register/KYC/members/invitations; `apps/agencies/models.py` (`AgencyDocument`, `AgencyInvitation`, `AgencyLedgerEntry`); `apps/agencies/admin.py` (approve/reject actions, KYC review); `apps/bookings/services.py` and `apps/quotes/services.py` (credit check under lock); `templates/agencies/` additions. |
| Database changes | `agencies.0002_agency_documents_and_invitations` and `agencies.0003_agency_ledger_entry`: document type/status/reviewer/timestamps, invitation token hash and expiry, ledger entry type, debit/credit, currency, booking/payment/refund references, running balance and unique idempotency key. Credit reservation is derived from ledger entries rather than a second balance table. |
| API and UI changes | Public agency application and KYC upload pages; status page; member invitation and acceptance pages; agency statement with CSV export. Staff approval, KYC rejection and credit-limit changes are explicit admin actions with an audit reason. The API in WP-05.4 exposes the same data for partners. |
| Security implications | Every agency page is scoped by membership, never by a client-supplied agency id. KYC files are private and access-checked. Invitation tokens are single-use and hashed at rest. Credit checks lock the agency row and fail closed if the ledger and cached balance disagree. |
| Test strategy | Cross-agency access tests per endpoint; KYC upload/approval/rejection; invitation reuse and expiry; credit exactly at limit, one unit over, concurrent bookings; ledger reconciliation after a payment, refund and cancellation; statement totals. |
| Browser QA journeys | J15: an agency applies, uploads KYC and waits for approval; J16: staff approves and the agency books at its net rate; J17: an over-limit booking is refused; J18: the statement reconciles to the booking and refund. |
| Acceptance criteria | An agency can register, submit KYC and be approved without direct admin editing; a booking that would exceed the credit limit is refused under concurrency; every money movement appears exactly once in the ledger; the statement totals equal the ledger; no agency sees another agency's data. |
| Risks and rollback | Credit deadlocks and ledger drift. Lock the agency row before the booking row, keep ledger writes in the same transaction as the booking, and run a reconciliation test. Roll back by disabling enforcement behind a setting and reverting the new routes; no existing booking data is deleted. |
| Complexity and estimate | High; three developer-weeks. |

## 8. WP-05.4 — Commerce API v1

| Field | Specification |
| --- | --- |
| Objective | Implement the contract already documented in `API_CONTRACTS.md` for packages, availability, quotes, bookings, payments, refunds and agency statements, with token authentication, idempotency, a stable error envelope and an OpenAPI schema. |
| Business value | Unblocks mobile and partner integrations, lets an agency book without the HTML portal, and turns the API document from a promise into a tested interface. |
| Dependencies | WP-05.1–05.3 for the business rules the API must enforce; approval for any new dependency. |
| Files and modules | New token authentication module; fill empty `apps/*/api_urls.py` files; serializers and API views per app; `apps/core/api_urls.py`; exception handler and idempotency middleware; schema generation; new `tests/test_api_*.py`. |
| Database changes | None required. If refresh tokens are stored, a migration adds a hashed token row with expiry and revocation; the preferred design is a short-lived signed token with a `token_version` claim on the user, so no new table is needed. |
| API and UI changes | `/api/v1/packages/`, `/availability/`, `/quotes/`, `/bookings/`, `/payments/`, `/refunds/` and `/agency/statement/`, plus `/schema/`. Session auth remains for same-origin HTML; bearer tokens are for API clients. The HTML portal does not change. |
| Security implications | Bearer tokens are never put in URLs or logs; refresh rotates and revokes on password/role/agency change. Object scope is derived server-side; an agency id from the client is ignored. Idempotency keys are unique per client and payload; a replay returns the original response. CSRF does not apply to bearer requests but does apply to session requests. |
| Test strategy | Contract tests for status, envelope and field names; auth/expiry/revocation; object-scope tests per endpoint; idempotent replay and conflicting payload; error codes; throttle behaviour; OpenAPI schema validation. |
| Browser QA journeys | J19: an agency obtains a token, creates a booking through the API and sees it in the HTML portal; J20: a replayed idempotency key returns one booking, not two. |
| Acceptance criteria | Every endpoint in the contract exists, is authenticated and scoped, and returns the documented codes; duplicate POSTs create one booking; the schema is generated and validates; no HTML regression; existing tests pass. |
| Risks and rollback | Token leakage, breaking changes and dependency choice. Keep v1 additive, version the schema and gate release on a contract review. Roll back by disabling the API routes and revoking issued tokens; no data migration is required. |
| Complexity and estimate | High; three developer-weeks. |

## 9. WP-05.5 — Voucher and booking-document delivery

| Field | Specification |
| --- | --- |
| Objective | Give every confirmed package and hotel booking a downloadable voucher alongside the invoice, receipt and credit note, with ownership-checked access. |
| Business value | A customer cannot travel with an invoice alone; the voucher is the operational document check-in staff expect. It closes a PRD must-have and reduces support requests. |
| Dependencies | WP-05.1 for document storage and WP-05.2 for confirmed states. |
| Files and modules | `apps/bookings/models.py` (`BookingDocument` or a voucher record), `apps/finance/services.py` or new `apps/bookings/documents.py`, booking detail and email templates, `apps/bookings/views.py` download path, admin. |
| Database changes | `bookings.0004_booking_documents`: document type (`VOUCHER`, `INVOICE`, `RECEIPT`, `CREDIT_NOTE` reference), number, status, issued timestamp, file metadata and booking relation. Existing financial documents remain the source for money documents. |
| API and UI changes | A documents list on the booking detail page and a download endpoint that reuses the ownership check. The confirmation email links to the voucher. English PDF only in Phase 05; Bengali PDF embedding remains a documented limitation. |
| Security implications | A voucher contains traveller names and stay details, so it is private like the invoice. Never expose a media path directly; stream through an authorized view. A voucher is never issued for a cancelled or unpaid booking. |
| Test strategy | Voucher issued once on confirmation; refused for draft/cancelled; download by owner/staff allowed and by another customer refused; content contains booking reference and dates; email link works; no duplicate voucher on retry. |
| Browser QA journeys | J21: a confirmed hotel booking downloads its voucher; J22: another customer is refused. |
| Acceptance criteria | Every confirmed booking has exactly one voucher; every unconfirmed booking has none; access tests pass; the confirmation email contains a working link; existing invoice/credit-note tests pass. |
| Risks and rollback | Document duplication and PDF failure blocking confirmation. Generate the voucher after confirmation inside a retryable outbox step; store the document row and file atomically. Roll back by disabling voucher creation; invoices are unaffected. |
| Complexity and estimate | Medium; 1.5 developer-weeks. |

## 10. WP-05.6 — Notification completion

| Field | Specification |
| --- | --- |
| Objective | Add the in-app notification centre and per-user preferences, complete the English/Bengali email templates, and define an SMS/WhatsApp adapter interface without contracting a provider. |
| Business value | Staff and customers currently receive only English email, and there is no place in the product to see a notification. Completing the channel makes booking, payment and quote events visible and reduces “did it work?” support contacts. |
| Dependencies | WP-05.2 and WP-05.3 for the events; no live SMS provider. |
| Files and modules | `apps/notifications/models.py` (currently empty), services, tasks, views, URLs, admin; `templates/notifications/` (in-app and bilingual email), `templates/base.html` (bell/inbox); settings for the adapter. |
| Database changes | `notifications.0001_initial_notification_and_preferences`: notification (user, event type, language, payload, read timestamp), preference (channel, event type, enabled), delivery attempt (status, error, retry time). |
| API and UI changes | In-app inbox and unread badge, mark-as-read, preference form, admin resend. Email templates gain a Bengali variant. The SMS/WhatsApp adapter is an interface plus a no-op provider; no message is sent. |
| Security implications | A notification is scoped to its user. An internal note never becomes a customer notification. Payloads contain references, not full passport or card data. Email links are absolute, HTTPS-only in production and never contain a secret. |
| Test strategy | Template rendering in both languages; preference suppression; retry/backoff; duplicate event suppression; inbox access isolation; mark-as-read; adapter no-op. |
| Browser QA journeys | J23: a customer opens the inbox and marks a notification read; J24: a customer disables email for one event and no email is queued. |
| Acceptance criteria | Every booking/payment/quote event creates one inbox row and at most one email per enabled preference; English and Bengali render; no provider is required to run the tests; existing outbox tests pass. |
| Risks and rollback | Duplicate sends and PII in payloads. Keep the outbox idempotency key and redact payloads. Roll back by disabling inbox creation and leaving email dispatch as it is today. |
| Complexity and estimate | Medium; 1.5 developer-weeks. |

## 11. WP-05.7 — Audit, query budgets and operational visibility

| Field | Specification |
| --- | --- |
| Objective | Make the audit log and staff dashboard trustworthy, add query-count budgets and cache the public catalogue safely, and remove PII from logs. |
| Business value | Reduces the risk of a silent regression in the highest-traffic pages and gives operations a factual view of bookings, payments and failed work. |
| Dependencies | All previous work packages. |
| Files and modules | `apps/core/services.py`, `apps/core/views.py`, `apps/core/admin.py`, new cache helpers, `tests/test_query_budgets.py`, `tests/test_audit.py`. |
| Database changes | None planned. If an index is required for the dashboard query, add it in the owning app's migration rather than a reporting table. |
| API and UI changes | Staff dashboard shows counts from real queries, not placeholders. Admin audit rows are filterable and complete. Public list/detail views use a keyed fragment cache invalidated on publish/version change. |
| Security implications | Cache keys must include language, visibility and version; a cache must never serve a draft or another user's data. Audit views must not expose PII. |
| Test strategy | `assertNumQueries` budgets on public pages; cache hit/miss and invalidation on publish/archive; dashboard count correctness; audit completeness for each new action. |
| Browser QA journeys | No new journey; the existing 32 must stay green and one admin audit-filter journey is added (J25). |
| Acceptance criteria | Every listed public page stays within its query budget; a publish invalidates the public cache; the dashboard counters equal the database; no draft is ever cached. |
| Risks and rollback | Stale cache after publish and query budget pressure. Invalidate on the version/package signal and keep the cache optional behind a setting. Roll back by disabling the cache layer. |
| Complexity and estimate | Medium; 1.5 developer-weeks. |

## 12. WP-05.8 — Documentation and evidence reconciliation

| Field | Specification |
| --- | --- |
| Objective | Make every document describe the code that exists: re-baseline the roadmap, correct the security and API claims, refresh QA counts and record the Phase 05 plan, criteria, risks and test strategy. |
| Business value | Prevents the next audit from finding the same documentation defects and gives the owner one accurate source of truth for approval. |
| Dependencies | Continuous; completes with WP-05.7. |
| Files and modules | `ROADMAP.md`, `PHASE_STATUS.md`, `README.md`, `SECURITY.md`, `API_CONTRACTS.md`, `KNOWN_LIMITATIONS.md`, `QA_REPORT.md`, `CHANGELOG.md`, this plan set. |
| Database changes | None. |
| API and UI changes | None. |
| Security implications | Documentation must not claim encryption, CSP, monitoring or production readiness that the code does not provide. |
| Test strategy | `scripts/verify_docs.py` returns zero problems; every claim is link- or command-traceable; stale counts are searched for and replaced with measured ones. |
| Browser QA journeys | None; this is a documentation gate. |
| Acceptance criteria | No document names a Phase 05 feature as complete; no stale count remains; the roadmap and phase status agree; every changed claim cites the code or command that proves it. |
| Risks and rollback | A documentation change can itself introduce an inconsistency. Keep the change set small, run the verifier and review the diff. Roll back by reverting the documentation commit. |
| Complexity and estimate | Medium; one developer-week. |

## 13. Implementation sequence and gates

1. **Gate G0 — approval.** The owner approves this plan, the acceptance criteria
   and the risk register, and answers approvals A-1 to A-5 (§15). No code starts
   before G0.
2. **WP-05.1** first because it carries the highest privacy risk and its storage
   primitive is needed by WP-05.3 and WP-05.5. Gate G1: migration round-trip and
   masked-PII tests green.
3. **WP-05.2** in parallel with WP-05.1; gate G2: the transition matrix is green
   in service, admin and tests.
4. **WP-05.3** after WP-05.1; gate G3: cross-agency and credit tests green.
5. **WP-05.4** after WP-05.1–05.3; gate G4: contract tests and schema review
   approved.
6. **WP-05.5 and WP-05.6** after WP-05.2 and WP-05.3; gate G5: vouchers and
   bilingual notifications green.
7. **WP-05.7** after all business work; gate G6: query budgets, cache
   invalidation and audit checks green.
8. **WP-05.8** throughout, closed at gate G7: `verify_docs.py` zero problems.
9. **Gate G8 — final regression.** The full 292-test baseline plus every new test
   passes on MySQL, the 34 triggers and 26/26 checks still pass, browser QA is
   re-run at five viewports, axe/Lighthouse are re-run, the sitemap is remeasured
   and a fresh install from the final ZIP is repeated.

## 14. Effort and calendar

Work packages total **15.5 developer-weeks**. With **two developers** (one
backend, one backend/QA) plus part-time QA/design, the realistic calendar is
**9–10 weeks**: WP-05.1 and WP-05.2 run together, WP-05.3 starts when WP-05.1
lands, and WP-05.4 runs after WP-05.3. With one developer the same scope is
**15–16 weeks** and WP-05.1/05.2 are sequential. This is an estimate, not a
commitment, and it excludes Phase 06–08.

## 15. Approvals and decisions required from the owner

| ID | Decision | Why it blocks |
| --- | --- | --- |
| A-1 | Approve this Phase 05 scope, sequence and acceptance criteria | No implementation starts without it |
| A-2 | Approve or reject new dependencies for token authentication and OpenAPI generation | WP-05.4 cannot choose its token/schema approach without it |
| A-3 | Name the PII encryption key custodian and the rotation window | WP-05.1 cannot deploy or rotate safely without it |
| A-4 | Approve KYC retention, storage location and who may review documents | WP-05.3 cannot store legal identity documents without it |
| A-5 | Approve agency credit policy: limits, who grants them, over-limit handling | WP-05.3 cannot enforce a policy that has not been agreed |
| A-6 | Confirm that Phase 06 content/community and Phase 07 analytics are deferred | Prevents scope creep into Phase 05 |
| A-7 | Approve the public API versioning and partner contract | WP-05.4 changes an external contract |

## 16. Explicit non-claims

Phase 05 does not claim production readiness. It does not add a live payment
gateway, TLS termination, real email/SMS delivery, monitoring, backups in a live
environment, a load-tested deployment, a human screen-reader audit or any
accounting/loyalty integration. Those remain Phase 08 or later and require the
owner's written decision. Nothing in this plan authorizes Phase 06 or Phase 07.
