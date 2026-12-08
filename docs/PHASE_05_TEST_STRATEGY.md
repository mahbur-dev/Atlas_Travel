# Phase 05 test strategy

**Document ID:** TEST-05-001
**Version:** 1.0 (draft for approval)
**Status:** Planning only. No Phase 05 test exists yet.
**Baseline:** 292 tests and 34 MySQL triggers at commit `3004180`
**Companion documents:** `PHASE_05_PLAN.md`, `PHASE_05_ACCEPTANCE_CRITERIA.md`,
`PHASE_05_RISK_REGISTER.md`, `TESTING_STRATEGY.md`

---

## 1. Principles

1. **The baseline is a contract.** The 292 existing tests run unchanged. A new
   feature may add a test or change a test only when the behaviour changed; it
   may never delete, skip, loosen or reinterpret an assertion to make a change
   pass.
2. **Test the smallest thing that can fail.** A service rule is tested at the
   service layer, a database rule at SQL level, a browser rule in the browser.
   Patching the UI is not evidence that the server refuses an action.
3. **Negative cases are merge gates.** Refusing an illegal transition, an
   over-limit booking, a foreign document or a replayed token is as important as
   the happy path.
4. **Concurrency is tested, not asserted.** A comment saying “uses a row lock” is
   not evidence; a parallel test that counts the rows is.
5. **Evidence is raw.** JSON, logs and screenshots are stored under
   `artifacts/`; a hand-written summary is not a substitute.
6. **No mock of a critical decision.** The sandbox gateway is the only payment
   provider and is exercised as a real adapter; the state machine, pricing,
   ledger, credit and encryption are never mocked in integration tests.

## 2. Test layers and ownership

| Layer | What it proves | Tooling | Runs on |
| --- | --- | --- | --- |
| Unit | Pure pricing, money, encryption, transition and permission functions | pytest | Every change |
| Model/service integration | ORM rules, transactions, audit rows, immutability | pytest-django | MySQL |
| Direct SQL | Triggers, constraints, ciphertext and scope at the database | PyMySQL | MySQL |
| API contract | Paths, auth, idempotency, envelope, schema | pytest + schema check | MySQL |
| Concurrency | Holds, credit, quote acceptance, refund allocation | pytest with threads/processes | MySQL |
| Browser | Journeys, responsive layout, accessibility, SEO | Playwright, axe, Lighthouse | Seeded database |
| Fresh install | The shipped archive, not the working tree | shell + pytest | Clean directory |

## 3. Existing baseline that must stay green

| Check | Current value | Phase 05 rule |
| --- | --- | --- |
| Full pytest | 292 passed | Must still pass with no edits to existing assertions |
| Django check | 0 issues | Must stay clean |
| Migration drift | none | Must stay clean |
| MySQL triggers | 34 | Must stay 34 unless a new migration explicitly adds/removes one |
| `trigger_verify.py` | 26/26 checks, PUBLISHED and ARCHIVED | Must stay 26/26 |
| Seed idempotency | identical on two runs | Must stay identical |
| Sitemap on clean seed | 24 URLs / 72 alternates | Must not change without a measured reason |
| Browser QA | 32/32 journeys, 212 assertions, 5 viewports | Must stay green and be extended |
| axe | 0 serious/critical on 26 views | Must stay 0 |
| Lighthouse | accessibility/SEO 100, performance 86–90 | Must not regress |

## 4. New test files by work package

| WP | New or extended test file | Focus |
| --- | --- | --- |
| WP-05.1 | `tests/test_field_encryption.py` | Round-trip, rotation, migration, masking, log scrub |
| WP-05.1 | `tests/test_uploads.py` | Magic bytes, size, extension, re-encode, signed access |
| WP-05.2 | `tests/test_booking_transitions.py` | Full matrix, refusal, audit, admin |
| WP-05.2 | `tests/test_hotel_lifecycle.py` | Check-in, check-out, no-show, dates |
| WP-05.3 | `tests/test_agency_onboarding.py` | Application, KYC, approval, invitation |
| WP-05.3 | `tests/test_agency_credit_ledger.py` | Limit boundary, concurrency, ledger, statement |
| WP-05.4 | `tests/test_api_auth.py` | Token issuance, expiry, revocation, CSRF |
| WP-05.4 | `tests/test_api_contract.py` | Paths, codes, envelope, money strings |
| WP-05.4 | `tests/test_api_idempotency.py` | Replay and conflicting payload |
| WP-05.4 | `tests/test_api_scope.py` | Per-endpoint cross-tenant denial |
| WP-05.5 | `tests/test_booking_vouchers.py` | One voucher, access, content, email link |
| WP-05.6 | `tests/test_notifications_inbox.py` | Inbox, preferences, isolation, retry |
| WP-05.7 | `tests/test_query_budgets.py` | Public page budgets |
| WP-05.7 | `tests/test_cache_invalidation.py` | Publish/archive invalidates, drafts never cached |
| WP-05.8 | none | `scripts/verify_docs.py` is the gate |

The existing files `tests/test_access.py`, `tests/test_bookings.py`,
`tests/test_payments.py`, `tests/test_finance.py`, `tests/test_inventory.py`,
`tests/test_pricing*.py`, `tests/test_security.py`, `tests/test_seo.py` and
`tests/test_db_immutability.py` are **extended**, never replaced.

## 5. Test data and environments

| Purpose | Database | Notes |
| --- | --- | --- |
| Development verification | `atlas_audit` or a local `atlas` | Never the production database |
| Baseline pytest | `test_atlas_audit` | MySQL 8, 34 triggers installed by conftest |
| Encryption migration | a dedicated copy of a seeded database | Backed up before migration; never in place on a shared database |
| Browser QA | a dedicated QA database | Seeded once; QA-created rows do not pollute the audit database |
| Trigger proof | from-zero database `atlas_release_final2` | The same DB used by fresh install |
| Fresh install | `atlas_release_final2` and `test_atlas_release_final3` | A clean directory, venv and database |

## 6. Browser QA plan

### 6.1 Existing journeys

J1 admin authoring, J2 admin package publishing and pricing, J3 search and
package detail, J4 package booking and sandbox payment, J5 hotel booking and
cancellation, J6 quote to booking, J7 agency B2B booking, J8 admin verification.
These remain at 360×800, 390×844, 768×1024, 1024×768 and 1440×900.

### 6.2 New journeys

| ID | Journey | WP | Assertions |
| --- | --- | --- | --- |
| J9 | Customer uploads a KYC/proof document and re-downloads it | 05.1 | Type, size, ownership, signed link |
| J10 | Staff reviews a KYC document without seeing another agency's file | 05.1, 05.3 | Scope, audit row |
| J11 | Another customer is refused a document download | 05.1 | 404/403 |
| J12 | Staff checks in, then checks out a hotel booking | 05.2 | State, history, dates |
| J13 | Staff marks a no-show after the stay date | 05.2 | Refusal before the date, success after |
| J14 | A cancelled booking shows no check-in action | 05.2 | Hidden action and server refusal |
| J15 | An agency applies and submits KYC | 05.3 | Pending state, upload, no admin edit |
| J16 | Staff approves the agency and it books at its net rate | 05.3 | Approval, price, audit |
| J17 | An over-limit agency booking is refused | 05.3 | Credit message, no booking |
| J18 | The agency statement reconciles to bookings and refunds | 05.3 | Ledger totals, CSV |
| J19 | An agency books through the API and sees it in the portal | 05.4 | Token, booking, portal |
| J20 | A replayed idempotency key creates one booking | 05.4 | Count is 1 |
| J21 | A confirmed hotel booking downloads its voucher | 05.5 | PDF content, owner access |
| J22 | Another customer is refused the voucher | 05.5 | 404 |
| J23 | A customer opens the inbox and marks a notification read | 05.6 | Unread count, isolation |
| J24 | A customer disables email for one event; none is queued | 05.6 | Preference honoured |
| J25 | Staff filters the audit log by action and actor | 05.7 | Rows, no PII |

Expected totals after Phase 05: **57 journeys** (32 + 25), at the same five
viewports, zero horizontal overflow and zero console errors.

## 7. API contract tests

The schema is generated from the code and compared with `API_CONTRACTS.md`. The
test asserts every documented path and method, the success envelope, the error
code for each failure class, string decimal money, pagination fields, and that an
unknown query parameter is ignored rather than rejected. The schema is checked
into `artifacts/qa/api/openapi.json` and a contract test fails if the code and
the document disagree.

## 8. Security and accessibility tests

| Test | Method |
| --- | --- |
| No plaintext PII in database | Direct `SELECT`/hex scan of passport and KYC columns |
| No PII in logs | Capture log output and search for patterns |
| Upload rejection | Send wrong magic bytes, double extension, oversize and a disguised HTML file |
| Cross-agency access | One request per partner endpoint with a foreign id |
| Token revocation | Revoke, then call the API; expect 401 |
| State-machine bypass | POST/HTML/admin attempt per illegal transition; expect refusal |
| Credit boundary | Exactly at limit and one unit over, single and concurrent |
| Accessibility | axe, keyboard and focus order on new pages |
| SEO | Canonical/hreflang/sitemap unchanged; new pages have their own metadata |

## 9. Commands and evidence

| Purpose | Command | Evidence |
| --- | --- | --- |
| Baseline and full suite | `DJANGO_ENV=test MYSQL_DATABASE=atlas_audit MYSQL_TEST_DATABASE=test_atlas_audit .venv/bin/pytest -q` | Console log and JSON report |
| Django checks | `manage.py check` and `makemigrations --check --dry-run` | Console log |
| Triggers | `MYSQL_DATABASE=<from-zero> .venv/bin/python scripts/trigger_verify.py` | JSON and markdown |
| Sitemap | `curl` the live XML and count `url`/`alternate` | Raw XML and count |
| Browser QA | `scripts/browser_qa.py` | Report, JSON and screenshots |
| axe | `scripts/a11y_audit.py` | axe JSON and summary |
| Lighthouse | `scripts/lighthouse_audit.py` | Per-page JSON and summary |
| Fresh install | extract the final ZIP in a clean directory, fresh venv/database, migrate, seed, pytest | Transcript and log |
| Docs | `scripts/verify_docs.py` | Console output |

Every figure in the Phase 05 evidence is a command output, not a copy from an
earlier phase. A run that fails is recorded as failed; it is never deleted from
the evidence.

## 10. Non-goals

No load test, no penetration test, no real payment gateway test, no live email or
SMS delivery test, no backup restore on production data, no human screen-reader
walkthrough and no deployment smoke test are part of Phase 05. They belong to
Phase 08 and require separate approval. Phase 05 does not claim production
readiness by passing its own tests.
