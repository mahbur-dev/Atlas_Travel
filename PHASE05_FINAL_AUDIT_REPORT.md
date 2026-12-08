# PHASE 05 — FINAL BROWSER AUDIT REPORT (WP-05.4 remediation)

## 1. Git

- Branch: `freebuff/896e1c0ba7768433881cbbf3`
- Baseline preserved: `bb94361` → `eafb72a` → `c821bc4` → `c166b73` (no history rewrite).
- Final commit hash: recorded in the delivery commit (see `git log -1`).
- Working tree: clean after delivery (`git status --porcelain` empty).

## 2. WP-05.1 … WP-05.4 status

- WP-05.1 (PII encryption/masking/audit): unchanged, revalidated by tests.
- WP-05.2 (booking state machine): unchanged, revalidated by tests.
- WP-05.3 (KYC): unchanged; KYC upload UI remains intentionally deferred (documented in `docs/KNOWN_LIMITATIONS.md`); `docs/PHASE_05_AUDIT.md` still lists it MISSING — noted as a docs inconsistency, not a code defect.
- WP-05.4 (commerce API v1): remediated (throttle + idempotency + language switcher). No WP-05.5 work started.

## 3. Bugs found and fixed

### P0 — Invalid DRF throttle rate `5/15min`
- Root cause: `REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]` used `5/15min`, which DRF cannot parse (`KeyError: '1'`), causing HTTP 500 on login/refresh/verify-email.
- Fix: `apps/core/throttling.py` — `WindowedScopedRateThrottle` (extends `ScopedRateThrottle`, parses `15min`-style windows); `atlas/settings.py` hoists `CONTRACT_THROTTLE_RATES` / `CONTRACT_THROTTLE_RATES_TEST` and wires the new class into `DEFAULT_THROTTLE_CLASSES`.
- Evidence: `tests/test_form_idempotency.py` (rate parsing + all configured rates + throttle wiring + login 200→429).

### P1 — Missing idempotency tokens on customer forms
- Root cause: package/hotel/pay/quote forms had no idempotency key; double submit created duplicate records.
- Fix: `idempotency_key` (unique, nullable) on `QuoteRequest` + migration `quotes/0002_quoterequest_idempotency_key.py`; server-rendered `uuid4().hex` token per render in `apps/packages/views.py`, `apps/hotels/views.py`, `apps/bookings/views.py`, `apps/quotes/views.py`; hidden inputs in the four templates; scoped lookups in `apps/quotes/services.py`, `apps/bookings/services.py`, `apps/payments/services.py`; savepoint helpers `_insert_booking`, `_insert_payment` for concurrent duplicate replay; cross-owner reuse raises `ValidationError`/`ValueError` (no 500, no cross-account replay).
- Evidence: double-submit replays verified in browser (DB count = 1 per token) for package (`ATL-2026-499035`), hotel (`ATL-2026-247467`), pay (`PAY-202612-1AE37BC9`), quote (`QT-202612-4DCCD9`).

### P1 — Duplicate payment investigation
- Finding: the earlier "second payment capture" was NOT a double charge; it auto-queued a "Pending (Overpayment)" refund and the booking total stayed correct. Verified: `ATL-2026-920871` has 2 succeeded payments + 1 pending refund of 20450.00.
- No financial record deleted; payment/refund history preserved in cleanup.

### P1 — Language switcher no-op with stale cookie
- Root cause: posting the current prefixed `next` made `set_language` translate it back to the same language when the cookie already held the chosen language.
- Fix: each `<option>` carries its target URL via `data-url` (`templates/base.html` using `language_switch_urls`); `static/js/atlas.js` sets the hidden `next` field to that URL before submit.
- Evidence: browser verified en→bn and bn→en switching, including the stale-cookie edge (now lands on `/bn/packages/`).

### P2 — 360px 404 overflow
- Status: 404 template was already responsive; verified no horizontal overflow at 360/390/768/1024/1440 (no change required). Public pages checked: 0 overflow.

## 4. Browser workflows tested (internal browser, pv-…freebuff.site)

Customer: homepage/nav, destinations, packages, package detail + booking form, hotels (invalid dates message, room selection, availability), quote request (client + server validation), login (customer, no MFA), my bookings, quote accept → booking `ATL-2026-691009`, cancellation (`ATL-2026-534432` penalty 18860.40 / refund 0), pay → sandbox → approve → confirm, agency MFA (`/en/accounts/mfa/verify/`), agency portal (dashboard, bookings, statement, CSV `atlas-credit-statement-DTP-2026-12-05.csv`), agency cross-access 404, admin Jazzmin + MFA, admin changelists/search.

Language: en→bn and bn→en verified at 1440 and 360 (after "Toggle navigation").

Viewports: 360, 390, 768, 1024, 1440 across 11 pages — 0 horizontal overflow, no console errors, no failed requests except the intentional 404.

Screenshots saved: `artifacts/qa-browser/home-360.png`, `package-1440.png`.

## 5. API endpoints tested

- `/api/v1/auth/login/`, `/refresh/`, `/verify-email/` — valid/invalid/missing/malformed; expired access token; valid refresh; reused refresh token; concurrent refresh; rate exhaustion → 429 with Retry-After.
- Throttle class wiring and all configured rates parse (dev + prod).
- Payment/refund concurrency and booking state-machine tests via pytest.

## 6. Responsive results

No horizontal page overflow at 360/390/768/1024/1440 for the crawled pages. `select#lang-select` is inside the collapsed navbar (hidden until "Toggle navigation" at 360) — documented, not a defect.

## 7. MySQL regression results

- Database: MySQL 8.0.40 (`127.0.0.1:3306`, socket `$HOME/atlas-infra/mysql.sock`), Redis 7.2.5.
- Full suite: **496 passed in 150.88s** (DJANGO_ENV=test, MySQL). 0 failed, 0 skipped reported.
- `manage.py check`: 0 issues.
- `makemigrations --check --dry-run`: no changes.
- Fresh DB `atlas_fresh_audit`: all migrations applied including `quotes/0002_quoterequest_idempotency_key`.
- `spectacular --validate`: schema valid.
- `scripts/verify_docs.py`: 0 problems (37 files, 14793 lines).
- `scripts/extract_i18n.py`: 542 strings, 0 untranslated.

## 8. Security verification results

- Cross-customer access: 404 (agency cross-access verified).
- Cross-tenant isolation covered by `tests/test_api_permissions.py` and `tests/test_cross_tenant_isolation.py`.
- PII encryption/masking, KYC private storage, refresh-token rotation, webhook signature/replay, agency credit ledger — revalidated by the full suite (496 passed).
- No secret/traceback exposed in API responses (verified in browser + tests).

## 9. QA data cleanup

8 disposable QA bookings cancelled via `cancel_booking` (reason "QA audit disposable data cleanup", actor ops@atlas.local): `ATL-2026-748760`, `ATL-2026-647845`, `ATL-2026-118102`, `ATL-2026-920871`, `ATL-2026-534432` (already cancelled), `ATL-2026-691009`, `ATL-2026-499035`, `ATL-2026-247467`. Financial rows preserved: `ATL-2026-920871` retains 2 succeeded payments + 1 pending refund; `ATL-2026-247467` retains 1 pending payment. Evidence: `artifacts/qa-browser/qa-cleanup-evidence.txt`.

## 10. Known limitations / deferred

- KYC upload UI deferred (documented); no public form.
- No live payment gateway (sandbox only).
- WebAuthn/SMS/passkeys, check-in/out/no-show lifecycle, vouchers, reschedule/instalments — documented as missing/deferred.
- Browser-only QA cannot cover real third-party credentials.
- Statement PDF absent (CSV exists).

## 11. Tests not performed

- Real third-party payment gateway end-to-end (sandbox only) — NOT VERIFIED (sandbox limitation).
- Production deployment verification — not performed (no deploy requested).

## 12. Deliverables

- Source ZIP: `atlas-phase05-final-audit-source.zip` (SHA256 in accompanying `.sha256` file).
- QA evidence ZIP: `atlas-phase05-final-audit-qa-evidence.zip` (SHA256 in accompanying `.sha256` file).
- Full test log: `artifacts/qa-browser/full-suite.log`.
- Cleanup evidence: `artifacts/qa-browser/qa-cleanup-evidence.txt`.

## 13. Confirmation

No WP-05.5 work was started. WP-05.5 (statement PDF / advanced commerce) remains deferred.
