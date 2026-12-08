# Phase 05 acceptance criteria

**Document ID:** ACC-05-001
**Version:** 1.0 (draft for approval)
**Status:** Planning only. Every criterion below is **NOT MET** because Phase 05
has not started.
**Baseline:** `3004180` on `freebuff/896e1c0ba7768433881cbbf3`
**Companion documents:** `PHASE_05_PLAN.md`, `PHASE_05_AUDIT.md`,
`PHASE_05_RISK_REGISTER.md`, `PHASE_05_TEST_STRATEGY.md`

---

## 1. How to read this document

A criterion is met only when the named command or test exists, passes, and its
result is recorded in the Phase 05 evidence. A code review, a plan or a document
edit is never evidence that a criterion is met. No criterion may be met by
weakening, deleting or skipping an existing test or assertion.

## 2. Global gates

| ID | Criterion | Evidence required |
| --- | --- | --- |
| G-05-01 | All 292 baseline tests still pass without edits to their assertions | Full pytest output |
| G-05-02 | `manage.py check` and `makemigrations --check` are clean | Command output |
| G-05-03 | MySQL still has 34 triggers and `trigger_verify.py` passes 26/26 for PUBLISHED and ARCHIVED | Script output and JSON |
| G-05-04 | Seed is idempotent and the sitemap remains 24 URLs / 72 alternates on a clean seeded database | Two seed runs and live XML count |
| G-05-05 | No plaintext passport, KYC document path or bank detail appears in the database, logs, admin list or an export | Direct query, log scan, admin screenshot |
| G-05-06 | A revoked or expired API token, a replayed idempotency key and an over-credit booking all fail closed | API and concurrency tests |
| G-05-07 | Browser QA covers the original 32 journeys plus J9–J25 at 360/390/768/1024/1440, with zero overflow and zero console errors | Browser QA report |
| G-05-08 | axe has zero serious/critical violations and Lighthouse accessibility/SEO stay at 100 on the five audited pages | axe and Lighthouse reports |
| G-05-09 | The final source ZIP installs from zero in a clean directory, migrates, seeds, passes the full suite and starts a server | Fresh-install transcript |
| G-05-10 | `scripts/verify_docs.py` reports zero problems and no document calls a Phase 05 item complete | Verifier output |
| G-05-11 | No production gateway, TLS, real email/SMS, monitoring, backup or load test is claimed | Final limitations section |

## 3. WP-05.1 — PII and document protection

| ID | Criterion | Verification |
| --- | --- | --- |
| AC-05.1-01 | A passport number written through the model is stored only as versioned ciphertext | Database query and round-trip test |
| AC-05.1-02 | Migration encrypts existing rows, verifies every row and leaves no readable plaintext | Seeded pre-migration database, query after migrate |
| AC-05.1-03 | Decryption works with the current key and with the previous key during rotation | Rotation test |
| AC-05.1-04 | Booking admin lists a masked passport, never the full value | Admin HTML test |
| AC-05.1-05 | Logs contain no passport number, card number, bank detail or private document path | Log capture test |
| AC-05.1-06 | A KYC/proof upload accepts only the allowed types and sizes; a double extension, wrong magic bytes or oversize file is rejected | Upload test matrix |
| AC-05.1-07 | A private document is downloadable only by its owner or authorized staff, through a short-lived link | Access and expiry tests |
| AC-05.1-08 | Production refuses to start with a missing or known-development PII key | Production-settings test |

## 4. WP-05.2 — Booking status and stay lifecycle

| ID | Criterion | Verification |
| --- | --- | --- |
| AC-05.2-01 | Every legal transition in the matrix succeeds and writes one history row | Table-driven service test |
| AC-05.2-02 | Every illegal transition is refused with 409/`INVALID_TRANSITION`, with no state or history change | Table-driven service and view tests |
| AC-05.2-03 | A cancelled, refunded or expired booking cannot be confirmed | Service test |
| AC-05.2-04 | Check-in is possible only for a confirmed hotel booking on or after check-in date | Service and browser test |
| AC-05.2-05 | Check-out is possible only after check-in and before/at check-out date | Service and browser test |
| AC-05.2-06 | No-show is possible only for a confirmed hotel booking after the check-in date | Service test |
| AC-05.2-07 | Admin status is read-only; actions call the service and require the explicit permission | Admin test |
| AC-05.2-08 | A package-only state cannot be applied to a hotel booking, and the reverse, at model/database level | Model and direct-SQL test |

## 5. WP-05.3 — Agency onboarding, KYC, credit and ledger

| ID | Criterion | Verification |
| --- | --- | --- |
| AC-05.3-01 | An agency can apply, upload KYC and see its pending status without an admin edit | Browser journey and test |
| AC-05.3-02 | Staff approval/rejection is an explicit action with an audit reason; rejected KYC cannot activate an agency | Admin/service test |
| AC-05.3-03 | An invitation is single-use, hashed, expiring and bound to one agency and role | Service test |
| AC-05.3-04 | A booking exactly at the credit limit succeeds; one unit over it fails | Boundary test |
| AC-05.3-05 | Two concurrent bookings that together exceed the limit produce exactly one success | Concurrency test |
| AC-05.3-06 | Every payment, refund and cancellation writes exactly one ledger entry and no duplicate | Reconciliation test |
| AC-05.3-07 | The statement total equals the ledger and can be exported as CSV | Statement test and export check |
| AC-05.3-08 | No agency endpoint returns another agency's data, including its documents and ledger | Cross-agency tests per endpoint |

## 6. WP-05.4 — Commerce API v1

| ID | Criterion | Verification |
| --- | --- | --- |
| AC-05.4-01 | Every endpoint in `API_CONTRACTS.md` exists at `/api/v1/` with the documented method | Contract test |
| AC-05.4-02 | A bearer token authenticates; an expired, revoked or role-changed token fails with 401 | Auth tests |
| AC-05.4-03 | An agency id sent by the client is ignored; scope comes from the token/membership | Scope test |
| AC-05.4-04 | A repeated `Idempotency-Key` with the same payload returns the original result and creates one booking | Replay test |
| AC-05.4-05 | The same key with a different payload returns 400 `IDEMPOTENCY_CONFLICT` | Replay test |
| AC-05.4-06 | Errors use the documented envelope and code; money is a decimal string | Contract test |
| AC-05.4-07 | API calls obey the same state machine, credit rule and PII rules as HTML | Integration test |
| AC-05.4-08 | The OpenAPI 3.1 schema is generated and validates | Schema test |
| AC-05.4-09 | Session clients keep CSRF; no API endpoint accepts a session cross-origin mutation | Security test |

## 7. WP-05.5 — Voucher and documents

| ID | Criterion | Verification |
| --- | --- | --- |
| AC-05.5-01 | Confirming a package or hotel booking creates exactly one voucher | Service test |
| AC-05.5-02 | A draft, cancelled or unpaid booking has no voucher | Service test |
| AC-05.5-03 | The owner and authorized staff can download the voucher; another customer cannot | Access test |
| AC-05.5-04 | The voucher contains the booking reference, product, dates and lead traveller | PDF content test |
| AC-05.5-05 | The confirmation email links to the voucher | Email test |
| AC-05.5-06 | Invoice, receipt and credit note generation still pass and are not duplicated | Existing finance tests |

## 8. WP-05.6 — Notifications

| ID | Criterion | Verification |
| --- | --- | --- |
| AC-05.6-01 | A booking/payment/quote event creates one inbox row and at most one email per enabled preference | Outbox test |
| AC-05.6-02 | Duplicate outbox delivery does not create duplicate notifications | Idempotency test |
| AC-05.6-03 | English and Bengali templates both render with the correct values | Template test |
| AC-05.6-04 | A disabled preference suppresses its channel only | Preference test |
| AC-05.6-05 | One user cannot read or mark another user's notification | Access test |
| AC-05.6-06 | A failed delivery retries with backoff and records the error without losing the event | Retry test |
| AC-05.6-07 | No notification payload contains a passport number, card number or full document path | Payload test |

## 9. WP-05.7 — Audit and performance

| ID | Criterion | Verification |
| --- | --- | --- |
| AC-05.7-01 | Every public list/detail page stays within its documented query budget | Query-count tests |
| AC-05.7-02 | Publishing or archiving invalidates the affected public cache entry | Cache test |
| AC-05.7-03 | A cached page never contains a draft, another language's wrong content or a private value | Cache isolation test |
| AC-05.7-04 | Staff dashboard counters equal direct database counts | Dashboard test |
| AC-05.7-05 | Every new financial/state action writes exactly one audit row | Audit test |
| AC-05.7-06 | No audit row or log line exposes PII | Scan test |

## 10. WP-05.8 — Documentation

| ID | Criterion | Verification |
| --- | --- | --- |
| AC-05.8-01 | `ROADMAP.md`, `PHASE_STATUS.md`, `README.md`, `SECURITY.md` and `API_CONTRACTS.md` agree with the code | Document review and code search |
| AC-05.8-02 | No document says Phase 05 is complete or production-ready | Verifier and review |
| AC-05.8-03 | Every stale count is replaced by a measured value from this phase | Command output |
| AC-05.8-04 | `verify_docs.py` reports zero problems | Script output |

## 11. Phase 05 exit decision

Phase 05 may be called complete only when G-05-01 to G-05-11 and every AC row
above are met, the evidence is committed, and the owner accepts the result. Even
then the project is **not production-ready**: Phase 08 launch readiness remains
unstarted and the limitations in `KNOWN_LIMITATIONS.md` still apply.
