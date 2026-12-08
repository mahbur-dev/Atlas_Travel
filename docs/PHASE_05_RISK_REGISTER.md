# Phase 05 risk register

**Document ID:** RISK-05-001
**Version:** 1.0 (draft for approval)
**Status:** Planning only. No risk below has been accepted by an owner.
**Baseline:** `3004180` on `freebuff/896e1c0ba7768433881cbbf3`
**Scale:** Likelihood and impact are Low / Medium / High. Score is the pair,
not a numeric promise.

| ID | Risk | Likelihood | Impact | Mitigation | Rollback / contingency | Owner | Trigger |
| --- | --- | --- | --- | --- | --- | --- | --- |
| R-05-01 | PII data migration corrupts or loses passport values | Medium | High | Copy to a new ciphertext column, verify every row, keep the source column until verification, back up before migrating, run on a copy first | Restore the snapshot or re-run decryption with the recorded key version; never overwrite the source in place | Backend lead + DBA | Migration dry run on the seeded copy |
| R-05-02 | PII encryption key is lost or rotated incorrectly | Low | High | Key custodian, versioned ciphertext, old-key decrypt window, documented rotation and a rehearsal test | Restore the key from the secret store or reset affected fields with a documented support procedure | Owner + security lead | Key rotation rehearsal |
| R-05-03 | KYC storage or retention breaches a legal obligation | Medium | High | Written retention policy, private storage, access review, deletion schedule, encryption | Disable KYC upload and remove stored files under the approved policy | Owner + legal | Before any real KYC file is uploaded |
| R-05-04 | New state machine rejects a real operational flow | Medium | High | Enumerate every current status in fixtures, review the matrix with operations, keep an explicit staff override with a reason and audit | Revert the matrix to the previous permissive method; history rows remain valid | Backend lead + operations | Dry run against the seeded and live-like datasets |
| R-05-05 | Admin still finds a way to bypass a transition | Medium | High | Status becomes read-only in admin; all actions call the service; tests prove the admin form cannot set status | Disable the admin status change through permissions; no data change | Backend lead | Admin test review |
| R-05-06 | Credit enforcement deadlocks under concurrent agency bookings | Medium | High | Lock the agency row before the booking row, keep one lock order, test 20 parallel attempts, fail closed on timeout | Disable enforcement behind a setting and fall back to manual approval; no booking is deleted | Backend lead + finance | Concurrency test |
| R-05-07 | Agency ledger drifts from payments or refunds | Medium | High | One ledger entry per money event in the same transaction, unique idempotency key, nightly reconciliation report | Rebuild the ledger from payment/refund events after review; preserve the old table for audit | Finance + backend lead | First reconciliation run |
| R-05-08 | Credit limit or KYC approval policy is not agreed | High | High | Owner decisions A-4/A-5 are prerequisites; no enforcement code before approval | Keep the current manual admin process and do not ship the feature | Owner | Gate G0 |
| R-05-09 | Token authentication leaks or breaks session CSRF | Medium | High | Short-lived tokens, rotation and revocation, no token in URL/logs, session CSRF kept for HTML, scope tests | Revoke all tokens and disable the API routes; HTML remains available | Security lead | Security review before merge |
| R-05-10 | API contract drifts from the implementation again | Medium | Medium | Generated OpenAPI schema, contract tests, versioned additive changes, one owner for the contract | Freeze the API at read-only catalogue endpoints and withdraw the unreleased contract | Backend lead | Schema review |
| R-05-11 | New dependencies (token/schema) add supply-chain risk | Low | Medium | Prefer no new dependency; if needed, pin, audit and review the licence | Remove the dependency before release and keep the prior implementation | Owner + security lead | Dependency proposal |
| R-05-12 | Voucher duplicates or is missing after confirmation | Medium | Medium | Generate once inside an idempotent post-confirmation step, unique booking/type constraint, retry via outbox | Disable voucher generation; invoices remain unaffected | Backend lead | Voucher integration test |
| R-05-13 | Notifications send duplicates or expose PII | Medium | High | Outbox idempotency key, redacted payload, per-user scope, retry with backoff | Stop dispatch and keep inbox rows; no data deletion | Backend lead | Notification tests |
| R-05-14 | Caching serves a draft or wrong-language page | Low | High | Cache key includes visibility, language and version; invalidate on publish/archive; test the negative cases | Disable the cache layer and fall back to uncached rendering | Backend lead | Cache test and browser QA |
| R-05-15 | Query budgets are missed and pages regress | Medium | Medium | Measure before/after, add indexes only through migrations, keep budgets as tests | Remove the cache change and restore the previous query plan | Backend lead | Query-count test |
| R-05-16 | Browser/axe/Lighthouse evidence is stale or the run fails | Medium | Medium | Re-run on a dedicated seeded database, store raw reports, check the server was ready before the run | Re-run from a clean seed; do not edit an old report to make it pass | QA lead | Phase 05 QA run |
| R-05-17 | Fresh-install archive does not reproduce the development tree | Medium | High | Build from the committed tree, install in a clean directory, fresh venv/database, migrate, seed, full suite | Rebuild after the last commit; never claim the development-tree result as the archive result | Release lead | Final packaging |
| R-05-18 | Scope creep pulls CMS, reviews or analytics into Phase 05 | High | Medium | Explicit non-goals and gate A-6; change control for any addition | Move the work to Phase 06/07 and restore the Phase 05 plan | Owner | Any new feature request |
| R-05-19 | Documentation claims a feature that is not implemented | High | Medium | WP-05.8, `verify_docs.py`, claim-by-claim code references, no “complete” wording before the gate | Revert the documentation commit and re-audit the claim | Documentation owner | Any release note |
| R-05-20 | Existing 292 tests are weakened to make new work pass | Low | High | Review every test diff; a deleted or skipped assertion blocks the merge; baseline suite runs unchanged | Restore the baseline tests and reject the change | QA lead | Code review |
| R-05-21 | Production readiness is implied by a green suite | Medium | High | Final message and docs keep the non-claim; Phase 08 remains unstarted; no production credential exists | Withdraw the claim in the release note and re-state the limitations | Owner | Phase 05 exit review |

### Status after WP-05.3 (2026-12-04)

| Risk | Status | Evidence or remaining gap |
| --- | --- | --- |
| R-05-03 KYC storage/retention | **Partly mitigated** | Private storage, signed links, access checks and audit rows are implemented; the retention *period* is still unapproved, so deletion stays disabled |
| R-05-06 Credit deadlock | **Mitigated** | The agency row is locked before the booking row insert (the foreign key shared lock caused MySQL error 1213); two-thread over-limit test passes |
| R-05-07 Ledger drift | **Mitigated** | One append-only entry per event, unique idempotency key and reference, compensating entries only, reconciliation detects a tampered row |
| R-05-08 Limit/KYC policy not agreed | **Partly mitigated** | A-5 is approved and implemented; the A-4 retention period is still open and blocks only automatic deletion |
| New: unaudited limit edit | **Mitigated** | `credit_limit` is read-only in the admin; the audited service is the only write path, approval is platform-administrator only, the supplied approver is reloaded and validated, and an owner cannot approve their own request |
| New: coupon authorised at the pre-discount total | **Fixed** | The coupon is applied before credit authorisation and inventory reservation; hotel and package regression tests assert ledger, available credit, statement and release all equal the discounted total |
| New: stale agency bypasses a limit change | **Fixed** | The agency is locked and reloaded inside the authorisation transaction; a stale instance cannot bypass a lower limit, and limit changes race safely with bookings |
| New: undecided manual entries and holds | **Fixed** | Manual adjustments, reversals, holds and releases require a platform finance administrator at the service boundary; internal booking flows keep their trusted path |
| New: concurrent duplicate compensation | **Fixed** | The compensation check runs before the idempotency return under the agency lock; two concurrent reversal attempts cannot both post |
