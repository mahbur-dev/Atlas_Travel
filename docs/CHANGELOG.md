# Change Log — Phase 00 Documentation

**Project:** Atlas — International Travel Package Marketplace
**Document ID:** LOG-001
**Scope:** Phase 00 planning set
**Current revision:** 1.15 · 2026-12-06

---

## 0. Revision 1.15 — 2026-12-06 (PRE-2A-05 API contract reconciliation)

### Revision 1.15 changes
- Corrected `API_CONTRACTS.md` §3.3 to the filters the catalogue endpoints
  actually implement: packages (`q`, `destination`, `theme`/`package_type`,
  `duration_min`/`duration_max`, `ordering`/`sort`), destinations and hotels,
  each with its real ordering values. `country`, `price_min`, `price_max`,
  `star_rating`, `departure_from`, `departure_to` and `pax` are now recorded as
  planned-but-unimplemented package filters that are ignored, not promised.
- Corrected the package price body to `departure_date`, `adults`, `children`,
  `parties`, `coupon_code`, `currency`; `children_ages[]`, `infants` and
  `addon_ids[]` are recorded as not accepted. Corrected the package and hotel
  price response examples to the implemented shapes, the hotel list and
  availability parameters, the hotel price body and the calendar path
  parameter.
- Added `docs/API_CONTRACT_RECONCILIATION.md` (T-06 evidence): the precise
  implemented-versus-documented parameters and body fields, the chosen
  remediation (documentation now; filters only with implementation and tests),
  the deferred items and their destination work packages.
- Added 7 contract tests to `tests/test_api_contract.py` that read
  `docs/API_CONTRACTS.md` and assert it equals the implementation: package and
  hotel parameter lists, price body against serializer and OpenAPI, price
  response shape, and that documented-as-unaccepted fields are ignored.
- Corrected the claim that CI enforces schema drift and documented that the
  committed `docs/openapi-wp054.yaml` snapshot is stale. No endpoint behaviour,
  serializer, service, model, migration or setting was changed.

---

## 0. Revision 1.14 — 2026-12-05 (WP-05.4 audit remediation)

### Revision 1.14 changes
- Bound every `Idempotency-Key` to the operation **and its target resource**: the
  canonical fingerprint now includes the booking reference, quote id or package
  slug, so a key used on Booking A can never replay Booking B's payment or refund.
  A same-resource retry still replays the original response; a changed payload or
  resource returns `400 IDEMPOTENCY_CONFLICT`.
- Scoped the payment idempotency lookup to its booking, so an internal caller
  cannot return another booking's payment.
- `create_refund` now locks the booking row, recomputes the available amount under
  that lock and inserts the refund in the same transaction; pending refunds
  reserve their amount, so concurrent refunds cannot over-allocate the balance.
  `refundable_balance()` keeps its committed-refunds semantics and the new
  `refundable_available()` is the reservation-aware amount.
- Replaced the explicit `throttle_classes = []` on the public payment webhook with
  a configurable per-IP scoped throttle (`webhook`, default `120/min`; the test
  environment uses a high ceiling). Signature verification, the timestamp window
  and event-idempotency are unchanged; a valid retry after a rejected attempt is
  still accepted.
- Added `tests/test_api_idempotency_scope.py` (6), `tests/test_api_refresh_concurrency.py`
  (1), `tests/test_payment_refund_concurrency.py` (3) and 2 webhook-abuse tests in
  `tests/test_api_payments.py`, including real-thread MySQL tests for concurrent
  payments, refunds and refresh rotation. No historical migration was edited.

---

## 0. Revision 1.13 — 2026-12-05 (WP-05.4 Commerce API v1)

### Revision 1.13 changes
- Implemented the WP-05.4 Commerce API under `/api/v1/`: bearer tokens with a
  per-token `jti` and single-use refresh rotation, the `{"data", "meta"}`
  envelope for every success response, the single error envelope, scoped
  throttles, `Idempotency-Key` handling on money-creating calls, and the
  catalogue, pricing, quote, booking, payment, refund and agency-statement
  endpoints.
- Added `apps/core/response.py::EnvelopeResponse` and used it for every detail
  view; it never double-wraps a paginated or error payload and leaves 204
  bodyless.
- Fixed the error handler so a Django `Http404` maps to `NOT_FOUND` instead of
  `INTERNAL_ERROR`.
- `POST /api/v1/bookings/`, `GET /api/v1/hotel-bookings/` and
  `POST /api/v1/partner/bookings/` now exist on their collection resources;
  repeat quote acceptance returns the existing booking instead of a 409.
- Generated OpenAPI 3.1 (`docs/openapi-wp054.yaml`, 0 validation errors) and
  added migration `accounts.0007_user_api_refresh_jti` plus
  `core.0002_apiidempotencyrecord`.
- Added `tests/test_api_*.py`; the WP-05.3 migration history and its
  remediations are unchanged.

---

## 0. Revision 1.12 — 2026-12-04 (WP-05.3 independent audit remediation)

### Revision 1.12 changes
- Fixed the coupon ordering in `create_hotel_booking` and
  `create_package_booking`: the coupon is applied before credit is
  authorised and before inventory is reserved, so the ledger debit, the hold
  and the cancellation release use the final discounted total, and a failed
  coupon rolls the booking back.
- `authorise_booking_credit` and `post_entry` now reload the agency row
  after taking its lock; the prepaid decision, the limit check and the
  posted values use committed data, so a stale Agency instance cannot
  bypass a newly approved lower limit. A booking total that changed after
  authorisation is refused (`BOOKING_CREDIT_AMOUNT_CHANGED`).
- `credit_limit_change` is platform-administrator approval only
  (`is_staff` or `agencies.approve_credit_limit`); the supplied approver is
  reloaded by primary key and validated, an agency owner can only request
  through an independent approver, the agency is locked and reloaded before
  `from_limit` is read, and a reduction below outstanding credit is
  refused (`CREDIT_LIMIT_BELOW_OUTSTANDING`).
- Manual adjustments, reversals, holds and hold releases now require a
  platform finance administrator at the service boundary
  (`agencies.adjust_agency_credit`); internal booking authorisation,
  releases and unpaid expiry keep their trusted system path.
- The compensation check in `post_entry` now runs before the idempotency
  return, so concurrent duplicate reversal attempts cannot both post.
- Added migration `agencies.0003_alter_agency_options` (the two credit
  permissions) and nine audit regression tests (53 in the two WP-05.3 files,
  404 in the full suite).

---

## 0. Revision 1.11 — 2026-12-04 (WP-05.3 implemented)

### Revision 1.11 changes
- Implemented WP-05.3 (agency onboarding, KYC, credit limits and the
  immutable ledger): new `apps/agencies/kyc.py` plus migration
  `agencies.0002_creditlimitchange_retentionpolicy_kycsubmission_and_more`;
  onboarding, KYC lifecycle, invitations, private document access, ledger
  posting, holds, limit changes, reconciliation and statement services in
  `apps/agencies/services.py`; portal statement with CSV, own KYC status and
  signed document download in `apps/agencies/views.py`, `urls.py` and the
  `templates/agencies/` pages; read-only admin registrations and a read-only
  `credit_limit` so the audited service is the only limit path.
- Fixed the accounting meaning before enforcing it: the ledger now records
  **what the agency owes** (a `DEBIT` raises outstanding, a `CREDIT` lowers
  it), so available credit is the approved limit minus outstanding. The
  earlier sign convention made available credit grow when a booking was
  authorised; `balance_after`, `reconcile` and the statement now use the same
  sign.
- Credit policy is enforced at the authoritative posting boundary, under the
  agency row lock and in the same transaction as the insert: a booking
  authorisation or manual charge is refused while an overdue hold is active
  and cannot take outstanding past the limit; a release, refund or repayment
  cannot take outstanding negative; a compensating entry is allowed on hold
  but an entry is compensated once and a reversal of a reversal is refused.
- Made ledger immutability real: an existing row cannot be saved, deleted or
  bulk-updated (`ImmutableLedgerError`), corrections are compensating entries.
- Idempotency: a repeated key returns the original entry, a repeated key with
  different data is refused (`IDEMPOTENCY_KEY_REUSED`), a repeated reference
  is refused, and a booking is authorised/released exactly once.
- Removed three broken leftovers in the new models that referenced
  non-existent `direction`/`direction_sign` attributes on invitations and the
  retention policy (calling their `save()` raised `AttributeError`) and
  replaced a queryset filter on the `deletion_enabled` Python property
  (`FieldError`) with its two columns.
- KYC flow: an agency may upload while `PENDING` (the earlier `ACTIVE`-only
  rule made onboarding impossible); approval activates the agency and is
  audited; rejection never activates and permits resubmission; only an
  authorised KYC reviewer (`agencies.review_kyc` or staff) may decide; the
  audit row reports the real previous status.
- Invitations: the role is bound (accepting cannot upgrade to `FINANCE`) and
  an expired invitation is committed as `EXPIRED` before the refusal is
  raised, so its status is durable.
- Booking integration: the agency row is locked before the booking row is
  inserted (the foreign key insert took a shared lock and the later upgrade
  deadlocked two concurrent bookings, error 1213); credit is authorised
  before inventory is held/consumed, released on cancellation, and released
  when an unpaid booking expires.
- Added `tests/test_agency_onboarding.py` (22) and
  `tests/test_agency_credit_ledger.py` (22), including the two-thread
  over-limit test on real MySQL, boundary, idempotency, holds, adjustments,
  refunds, reversals, immutability, reconciliation, permissions, isolation
  and the statement/CSV/document routes.
- Added 73 Bengali strings and regenerated `locale/bn/LC_MESSAGES/django.po`
  and `.mo` (536 strings, 0 untranslated).
- Updated `PHASE_STATUS.md`, `PHASE_05_EXECUTION_PLAN.md` (§6.3, §9, §12),
  `PHASE_05_RISK_REGISTER.md`, `KNOWN_LIMITATIONS.md` and `README.md`; the
  KYC retention period stays unapproved and automatic deletion stays
  disabled.

### Revision 1.11 checks
- `DJANGO_ENV=test .venv/bin/python -m pytest -q` → 395 passed (351 before
  WP-05.3 plus 44 new).
- `manage.py check` → no issues; `makemigrations --check --dry-run` → No
  changes detected; `scripts/verify_docs.py` → 0 problems.
- Fresh MySQL 8 database `atlas_fresh_wp053`: `agencies.0001` and `agencies.0002`
  apply, 34 triggers remain, both `open_key` columns are `STORED GENERATED`,
  the two unique indexes exist and the database refuses a duplicate open
  submission and a duplicate pending invitation (error 1062).

---

## 0. Revision 1.10 — 2026-12-03 (WP-05.2 implemented)

### Revision 1.10 changes
- Implemented WP-05.2 (booking state machine and front-desk stay actions):
  `apps/bookings/transitions.py` with a `(source, target)` matrix and the
  check-in-date, stay-window, no-show-window and departure-started guards;
  enforcement in `Booking.set_status` so every entry point rejects an illegal
  move with `InvalidTransition`/HTTP 409; the `operate_stay` permission and
  hotel-only/package-only `CheckConstraint`s in `apps/bookings/models.py`;
  `apps/bookings/migrations/0004_booking_state_constraints.py`;
  `_stay_transition` with `SELECT ... FOR UPDATE`, one audit row and one
  outbox event in `apps/bookings/services.py`; `stay_action`,
  `_stay_actions` and `_detail_context` in `apps/bookings/views.py` plus the
  front-desk forms in `templates/bookings/detail.html`; admin actions
  `act_check_in`, `act_check_out` and `act_mark_no_show` in
  `apps/bookings/admin.py`; specific routes kept before `<str:reference>/`
  in `apps/bookings/urls.py`.
- `apps/core/exceptions.py` now defines `InvalidTransition` (409,
  `INVALID_TRANSITION`).
- Added `tests/test_booking_transitions.py` (16) and
  `tests/test_hotel_lifecycle.py` (12) covering allowed and forbidden
  transitions, the view and admin actions, concurrency and rollback.
- Added the six new UI strings to `scripts/bn_ui.py`.
- `PHASE_STATUS.md` records P0-2 as resolved by WP-05.2 and Phase 05 as
  PARTIAL through WP-05.2 only; `PHASE_05_EXECUTION_PLAN.md` rev 1.1 adds
  §6.2 with the WP-05.2 evidence.

### Revision 1.10 checks
- `DJANGO_ENV=test .venv/bin/python -m pytest -q` → 351 passed (292 baseline
  plus 59 new).
- `manage.py check` → System check identified no issues (0 silenced).
- `makemigrations --check --dry-run` → No changes detected.
- `scripts/verify_docs.py` → PROBLEMS 0.
- The matrix probe confirms `CONFIRMED→CHECKED_IN` is allowed and that
  `CONFIRMED→CHECKED_OUT` and `CHECKED_IN→NO_SHOW` are not.
- No production readiness, live browser session or new dependency is claimed.

---

## 0. Revision 1.9 — 2026-12-03 (WP-05.1 implemented)

### Revision 1.9 changes
- Owner approved gate G0 and decisions A-1 to A-7 on 2026-12-03; A-4 is
  partially approved (retention period not yet approved).
- Cleared blocker E-1: MySQL 8.0.40 and Redis 7.2.5 run from
  `scripts/dev_infra_setup.sh`, `.env` is configured, migrations, seeds and the
  documented `DJANGO_ENV=test` pytest baseline are green.
- Implemented WP-05.1 (PII and document protection): `apps/core/encrypted.py`,
  `apps/core/files.py`, the `PIIFilter` in `apps/core/logging.py`, encrypted
  passport fields on `CustomerProfile` and `BookingTraveler`, migrations
  `accounts.0005` and `bookings.0003`, masked and audited admin reveal,
  production `PII_ENCRYPTION_KEY` validation, and the new
  `tests/test_field_encryption.py` and `tests/test_uploads.py`.
- `PHASE_STATUS.md` now records Phase 05 as PARTIAL, P0-1 as resolved and the
  cleared baseline; `PHASE_05_EXECUTION_PLAN.md` rev 1.1 records the decisions,
  the environment evidence and the WP-05.1 acceptance table.

### Revision 1.9 checks
- `DJANGO_ENV=test .venv/bin/python -m pytest -q` → 323 passed (292 baseline
  plus 31 new tests).
- `manage.py check`, `makemigrations --check --dry-run` and the live database
  plaintext query are quoted in `PHASE_05_EXECUTION_PLAN.md` §6.
- No production readiness, KMS/HSM, retention period or browser QA result is
  claimed.

---

## 0. Revision 1.8 — 2026-12-03 (Phase 05 execution gate)

### Revision 1.8 changes
- Added `PHASE_05_EXECUTION_PLAN.md`: the verified baseline, the five P0
  defects with file-and-line evidence, environment readiness blocker E-1, the
  owner decision records for A-3, A-4 and A-5, and the execution stop point at
  gate G0.
- Recorded that A-1 to A-7 are unanswered, so Phase 05 remains PLANNED and no
  work package has started.
- `PHASE_STATUS.md` now records the G0 gate verification and blocker E-1.

### Revision 1.8 checks
- Documentation-only change: no application code, test, migration, dependency or
  database change. `scripts/verify_docs.py` reports zero problems.
- No application test was run. This workspace has no `.venv`, MySQL or Redis, so
  the earlier suite figures are cited as prior evidence only.

---

## 0. Revision 1.7 — 2026-12-03 (Phase 05 planning)

### Revision 1.7 changes
- Added `PHASE_05_AUDIT.md`: capability audit, PII/status/agency/API gaps,
  security and architecture assessment, and documentation drift list.
- Added the Phase 05 set: `PHASE_05_PLAN.md` (eight work packages),
  `PHASE_05_ACCEPTANCE_CRITERIA.md`, `PHASE_05_RISK_REGISTER.md` and
  `PHASE_05_TEST_STRATEGY.md`.
- Re-baselined `ROADMAP.md` rev 1.2: the original 00–09 schedule is retained as
  history; the forward plan is now 05 Commerce & Partner Completion, 06 CMS &
  Community, 07 Analytics, 08 Launch Readiness.
- Updated `PHASE_STATUS.md`: Phase 05 is PLANNED (audit complete, no code) and
  the five open P0 defects are listed.
- Corrected `README.md` stale Phase 04 counts: 292 tests, 212 assertions and
  130 screenshots (previously 200/208/129).

### Revision 1.7 checks
- Documentation-only change. No application code, test, migration or database
  was modified. `scripts/verify_docs.py` reports zero problems.
- No Phase 05 feature is claimed complete. Production readiness is not claimed.

---

## 0. Revision 1.6 — 2026-12-02 (final audit remediation)

### Changes
- Immutability: one policy for both frozen states
  (`IMMUTABLE_VERSION_STATUSES = ("PUBLISHED", "ARCHIVED")`). Version children,
  cost sheets, cost components, pricing, queryset paths and bulk paths all use
  it; `PackageVersion.archive()` is the only PUBLISHED → ARCHIVED transition and
  ARCHIVED → DRAFT/PUBLISHED is refused.
- Database: migration `packages.0005_archived_version_immutability` replaces the
  34 triggers so INSERT/UPDATE/DELETE is refused for children of PUBLISHED and
  ARCHIVED versions (migration `0004` remains the historical PUBLISHED-only
  baseline). The reverse migration restores the `0004` definitions.
- Admin: immutable versions, cosmetic inlines and pricing render read-only for
  both states; the archive action goes through the model.
- Bengali: 458 strings, including the new archived-version messages.
- Tests: 30 new ORM immutability tests and 6 new direct-SQL trigger tests.

### Verification
- `pytest`: 292 passed. Browser QA: 32 of 32 journeys, 212 assertions, five
  viewports, zero overflow. axe: zero serious or critical. Lighthouse:
  accessibility, best practices and SEO 100 on five pages, performance 86–90.
- MySQL: 34 triggers, 26 of 26 raw-SQL checks (PUBLISHED and ARCHIVED).
- Sitemap: 24 URL entries and 72 alternates measured on the cleanly seeded
  `atlas_audit` database (12 public paths × en/bn, three alternates each).

## 0. Revision 1.5 — 2026-12-02 (Round 3 completion)

### Round-3 changes
- Localisation: 456 Bengali strings across `scripts/bn_ui.py`, `bn_travel.py`
  and `bn_system.py`; live verification of every catalogue page, the language
  switch and English fallback.
- SEO: `robots.txt` now disallows `/dashboard/` and `/quotes/` and explicitly
  allows the public `/quotes/request/` page; canonical, hreflang, sitemap, Open
  Graph and JSON-LD verified on real HTTP responses.
- Accessibility: WCAG 2.2 target size for footer links; contrast tokens for
  muted text and the amber CTA.
- Tests: price-book fixtures use a rolling validity window instead of the
  calendar year, so the suite no longer fails when "today + N days" crosses into
  the next year.
- Tooling: new `scripts/live_qa.py` (SEO and Bengali over HTTP) and
  `scripts/trigger_verify.py` (raw-SQL immutability proof).
- `seed_demo` reports stored row counts instead of lookup-dictionary sizes.

### Round-3 verification
- `pytest`: 256 passed. Browser QA: 32 of 32 journeys, 212 assertions, five
  viewports, zero overflow. Lighthouse: accessibility, best practices and SEO
  100 on five pages, performance 86–90. axe: zero serious or critical
  violations. MySQL: 34 triggers, 16 of 16 raw-SQL checks. Redis and Celery:
  all four beat tasks executed.

## 0. Revision 1.4 — 2026-11-30 (audit remediation round 2)

### Changes (revision 1.4)
- Requirements/reporting: PyMySQL 1.2.4 confirmed via package metadata; reports
  no longer use `pymysql.__version__`. `cryptography==50.0.2` added.
- Immutability: removed `allow_published_edit`; guarded bulk_create/bulk_update
  on versions, children, cost sheets/components and pricing; froze package
  customer-visible content and destinations; atomic publish with row locks.
- Security: production startup validation, Fernet TOTP-secret encryption with
  rotation/migration command, per-role session expiry + staff absolute timeout.
- Guest checkout disabled and documentation corrected; pricing precedence marked
  as pending commercial approval.

### Verification (revision 1.3)
Fresh virtual environment from `requirements.txt`; 200 tests passed; `check`
and `makemigrations --check` clean; fresh MySQL database migrated; browser QA
re-run at five viewports.

---

## 0. Revision 1.3 — 2026-11-30 (audit remediation)

### Trigger (revision 1.3)
Independent source audit of `atlas-travel-marketplace-final-20261129.zip`
(findings A–G).

### Changes (revision 1.2)
- A: Django 5.0.14 → 5.2.19 LTS; `argon2-cffi`; deprecation-free constraints;
  settings consolidated into `atlas/settings.py`.
- B: published package versions and all children/cost/pricing are immutable at
  model, queryset, service and admin layers; publishing only via `publish()`.
- C: quote acceptance + conversion is one locked transaction; `Booking.quote`
  is unique; repeated requests are idempotent.
- D: departure overrides no longer skip the price book; precedence documented.
- E: publishing readiness is enforced in the domain layer; public catalogue,
  booking and admin cannot expose or sell a draft.
- F: Argon2id, TOTP MFA enforcement, email verification, account/IP throttling,
  trusted-proxy handling, session hardening.
- G: clean-source and QA-evidence ZIPs are produced separately.

### Verification (revision 1.2)
`151 passed` (pytest), `manage.py check` clean, `makemigrations --check` clean,
fresh MySQL database migrated, five-viewport browser QA re-run. See
`QA_REPORT.md` and `AUDIT_REMEDIATION.md`.

---

## 1. How to read this log

Each revision lists **why** it happened, **which approved decision** drove it, and **every file
and section** that changed. A change that touches a money, capacity or permission rule also
names the tests that must exist before the corresponding phase can exit.

Revision 1.1 is additive to the approved v1.0 set. No v1.0 document was deleted; two statements
that the new decisions invalidate were **withdrawn and replaced in place**, and are listed in
§6 so the withdrawal is auditable.

---

## 1a. Revision 1.2 — 2026-11-27

### Trigger

A Phase 00 audit raised six critical (C-01…C-06) and six major (M-01…M-06) defects in the
Revision 1.1 design. All twelve are resolved in the new normative document
`REVISION_1.2_RESOLUTIONS.md`; the passages they contradict were amended in place and are
listed in §1a.3.

### 1a.1 Resolutions

| Item | Defect | Resolution | New/changed records | ADR |
|---|---|---|---|---|
| C-01 | 20-minute hold and 24-hour payment window were unrelated timers; late/duplicate callbacks undefined | One `InventoryHold` (`CHECKOUT`/`BOOKING`) owns all reservations; confirmation requires a valid hold; late payment → `PAYMENT_RECEIVED_UNFULFILLED` + auto refund; `PaymentEvent(gateway, event_id)` unique gate | `InventoryHold`, `PaymentEvent` | ADR-030, ADR-042 |
| C-02 | Capacity compared passengers with rooms | Party-unit algorithm: `min(floor(seats/party_pax), floor(rooms/party_rooms)) × party_pax` over every hotel night | — | ADR-031 |
| C-03 | `version_id` nullable in one place, required in another | `is_custom` + `quote_id` + `ck_booking_version_consistency`; immutable `CustomPackageSnapshot` | `CustomPackageSnapshot`, `Booking.is_custom` | ADR-032 |
| C-04 | `amount_paid <= total_amount` made overpayment unrepresentable | `Payment` (gross) + `PaymentAllocation` (applied) + `Refund`; unapplied remainder triggers refund | `PaymentAllocation`, `Refund` | ADR-033 |
| C-05 | Unique booking↔invoice blocked revisions/credit notes | `FinancialDocument` set with revision + `supersedes_id` | `FinancialDocument`, `DocumentSequence` | ADR-034 |
| C-06 | Cost components summed across currencies | `converted_amount` + FX snapshot on every component; publish blocked until complete | `FxRate`, FX columns on `PackageCostComponent` | ADR-035 |
| M-01 | Price-book validity undefined | Ordered filter + no fallback; chosen book stored on snapshots | `PriceBook.priority/date_scope/agency_id` | ADR-036 |
| M-02 | FX resolution undefined | Latest rate with `effective_date <= as_of`, inverse fallback, never 1.0 | `FxRate` | ADR-037 |
| M-03 | Ambiguous component ↔ reservation link | `RoomReservation → BookingRoom → hotel_component` chain | `BookingRoom.hotel_component_id` | ADR-038 |
| M-04 | Allotments could double-count rooms | Per-night `RoomAllotmentNight`; `sellable_general` excludes held-out rooms | `RoomAllotmentNight` | ADR-039 |
| M-05 | `SERIES` allotment had no parent/owner | `AllotmentSeries` generator with owner CHECK | `AllotmentSeries` | ADR-040 |
| M-06 | Concurrent creation of missing inventory days | Unique constraint + reread-on-IntegrityError, deterministic lock order | `RoomInventoryDay` unique | ADR-041 |

### 1a.2 Files changed

| File | Change |
|---|---|
| `REVISION_1.2_RESOLUTIONS.md` | **New.** Normative resolutions §2–§17: lifecycle, algorithms, DDL, invariants, configurable defaults, test map, withdrawn statements. |
| `DECISIONS.md` | ADR-024 amended; ADR-030…044 added; header version 1.2. |
| `BUSINESS_RULES.md` | BR-AVL-14, BR-BKG-11, BR-PAY-02, BR-CAN-05 replaced with the corrected rules. |
| `DATABASE_DESIGN.md` | `amount_paid <= total_amount` CHECK withdrawn; `amount_paid` documented as a cache; invoice↔booking uniqueness removed; `SERIES` allotment value withdrawn. |
| `PACKAGE_ENGINE.md` | §9.5 capacity algorithm replaced with the party-unit algorithm and worked case. |
| `README.md` | Revision 1.2, new document in the map. |
| `CHANGELOG.md` | This entry. |
| `ROADMAP.md` | Phase 00 exit criteria closed; implementation phases mapped to Rev 1.2 clauses. |
| `API_CONTRACTS.md` | §12: hold/payment/document/FX endpoints and the new error codes. |
| `TESTING_STRATEGY.md` | §16: the C-/M- test IDs of Rev 1.2 §16. |
| `BOOKING_WORKFLOW.md` | §17: pointer to the hold lifecycle; §8 timers superseded. |

### 1a.3 Withdrawn statements

1. `sellable = min(seat_sellable, room_sellable)` — units incompatible (C-02) → Rev 1.2 §3.
2. `CHECK (amount_paid <= total_amount)` — overpayment unrepresentable (C-04) → Rev 1.2 §5.
3. Unique booking↔invoice — blocked revisions and credit notes (C-05) → Rev 1.2 §6.
4. `version_id` nullable-for-packages ambiguity (C-03) → Rev 1.2 §4.3 CHECK.
5. Independent 20-minute hold / 24-hour payment window (C-01) → Rev 1.2 §2.
6. `RoomAllotment.type = 'SERIES'` without parent/owner (M-05) → Rev 1.2 §12.
7. Cost components summed without conversion (C-06) → Rev 1.2 §7.

### 1a.4 Verification

- All twelve audit items mapped to a normative clause and to test IDs (§16 of the resolution doc).
- No remaining occurrence of the withdrawn statements outside the withdrawal tables.
- Every new table has a stated unique constraint that enforces its rule (holds, events,
  allotment nights, FX dates, document numbers).

---

## 2. Revision 1.1 — 2026-11-27

### 2.1 Trigger

Two business decisions were confirmed by the project owner:

| ID | Decision | Selected option |
|---|---|---|
| **BD-01** | Package + standalone hotel booking | **Both.** One reusable hotel/room inventory; hotels as package components *and* as standalone products; distinct lifecycles on shared infrastructure |
| **BD-02** | Package costing | **Automatic component costing + authorized manual override.** Separate stored calculated cost, manual adjustments, final cost, selling price, discount, tax, margin and FX snapshot; every override recorded with previous value, new value, actor, timestamp and reason |

Neither is an open assumption any more. Both are binding requirements for Phases 02–06.

### 2.2 Architectural consequences in one paragraph

Hotels gained a **per-night inventory ledger** (`RoomInventoryDay`) shared by every channel, and
a single **`RoomReservation`** record that package bookings, standalone bookings, quotes and
allotments all consume. Double-booking is prevented by locking those night rows in ascending
date order, not by a counter on a departure. Package capacity became **dual-constrained**
(seats ∧ rooms). Standalone hotel bookings reuse the existing `Booking` aggregate through a new
`product_type` discriminator, gaining three hotel-only states. Costing became a first-class
layer: `PackageCostSheet` → `PackageCostComponent` → markup → `PackagePricing`, with an
append-only `PricingOverrideLog` and a hard rule that cost and margin never leave the building.

---

## 3. Decisions recorded

| ADR | Title |
|---|---|
| ADR-023 | One shared hotel and room inventory, consumed through a single reservation ledger |
| ADR-024 | Per-night availability is authoritative; package capacity is dual-constrained |
| ADR-025 | Standalone hotel bookings share the `Booking` aggregate via `product_type` |
| ADR-026 | Hotel lifecycle states live in the shared enum, guarded by product type |
| ADR-027 | Hybrid costing: automatic component aggregation with authorized, audited overrides |
| ADR-028 | Cost, margin and supplier rates are internal data, enforced by absence |
| ADR-029 | `HotelFacility` is separate from `Amenity` |

**Business questions closed:** Q-04 (hotel-level inventory) — resolved by BD-01.

**Business questions opened:** Q-15 (allotment release window and risk), Q-16 (default hotel
cancellation shape), Q-17 (agency hotel billing modes), Q-18 (margin threshold and negative-margin
approval), Q-19 (hotel tax rounding basis), Q-20 (child-stay free-age default).

Open questions: 14 → 19 (one resolved, six added).

---

## 4. File-by-file changes

### 4.1 `PRD.md`

| Section | Change |
|---|---|
| Header | Version 1.1, revision note |
| §5 Journeys | Added **J7 — Standalone hotel booking** (B2C family + agency variant) |
| §6.2 Inventory | Added FR-INV-15…22: hotel facilities, room capacity model, per-night inventory, blocks, allotments, hotel cancellation policies, admin calendar, reconciliation |
| §6.2.1 (new) | **Standalone hotel booking** FR-HTL-01…16: destination/date search, pax and room count, room types, nightly pricing, meal plans, instant booking, quote requests, cancellations, confirmation/invoice, B2B, double-booking prevention, distinguishable bookings, check-in/out/no-show, extra beds and child policy, reviews, multi-room |
| §6.4 Pricing | Added FR-PRC-12…20: automatic cost aggregation, component breakdown, component/total overrides, markup, B2C/B2B pricing, seasonal adjustment, margin, override audit |
| §9 Scope | Confirmed standalone hotel booking **in scope at GA**; confirmed hybrid costing; clarified what internal cost exposure is *not* in scope |
| §10 Assumptions | **A-09 rewritten** — departures are batches while rooms are sold per night; both semantics are modelled |
| §12 Glossary | Added room inventory, room reservation, allotment, cost sheet, markup, margin |

### 4.2 `ARCHITECTURE.md`

| Section | Change |
|---|---|
| Header | Version 1.1 |
| §6.1 Layout | `inventory/` documented as catalogue + `rooms/` subpackage |
| §6.2 Modules | `inventory` now owns the room ledger and allotments; `pricing` owns costing; `bookings` owns `BookingRoom` and hotel bookings |
| §6.3 Dependency graph | Added `pricing → inventory` (rate reads). Still acyclic; no cycle introduced |
| §9 Caching | Room availability explicitly **not cached**; hotel search fragment cache 60 s, corrected at reservation |
| §10 Scalability | Room ledger volume explained (~6.6M rows) and why it is cheap; the lever is a narrower horizon, not a different model |
| §11 Matrix | FR-INV-01…22 and new FR-HTL-01…16 mapped; FR-PRC-01…20 mapped |
| §13 Risks | Added R-19…R-24: cross-channel double-booking, counter drift, unreleased allotment, cost/margin leakage, cost-sheet/price-book drift, override abuse |

### 4.3 `DATABASE_DESIGN.md`

| Section | Change |
|---|---|
| Header | Version 1.1 |
| §4.2 `Hotel` | Property facilities replace the `amenities` M2M; added check-in window, child policy type and free age, default cancellation policy, house rules, adults-only, pets |
| §4.3 `Amenity` | Now room-level only (M2M with `RoomType` via `RoomTypeAmenity`) |
| §4.3.1 (new) | `HotelFacility` + `HotelFacilityLink` with `is_filterable` |
| §4.4 `RoomType` | Added base/max adults and children, `max_occupancy`, extra-bed rules and rate, smoking, view |
| §4.6 `RoomRate` | Added `rate_basis`, child rate fields, min/max nights, `min_stay_through`, closed-to-arrival/departure, cancellation policy override, `includes_tax`, `priority`; seasonal-rate resolution explained |
| §4.15 (new) | `RoomInventoryDay` — per-night ledger, CHECK constraint, why the row is the mutex |
| §4.16 (new) | `RoomInventoryBlock` — source of blocked counts; `rooms_blocked = 0` means stop-sell |
| §4.17 (new) | `RoomReservation` — single reservation record for all channels; `is_active` unique trick for one active reservation per room line |
| §4.18 (new) | `RoomAllotment` — departure/agency blocks, release window, consumption semantics |
| §4.19 (new) | Hotel inventory ERD |
| §4.20 | Existing inventory ERD retained and extended |
| §5.5 `PackageDayHotel` | Added `room_rate_id`, `is_primary_hotel`, `room_allocation_mode` |
| §5.12 `CancellationPolicy` | No longer package-only: `scope` (`PACKAGE`/`HOTEL`/`ROOM_TYPE`) with typed nullable owners and a CHECK |
| §6.10 `PriceSnapshot` | Added `product_type`, `hotel_id`, nullable `version_id`, and internal-only `cost_total_amount`, `cost_breakdown`, `margin_amount`, `margin_pct` |
| §6.11–6.14 (new) | `PackageCostSheet`, `PackageCostComponent`, `PackagePricing`, `PricingOverrideLog` |
| §6.15 | Pricing ERD renumbered (was 6.11) |
| §7.1 `PackageAvailability` | Added `hotel_allocation_mode` and `room_release_days` |
| §8.1 `Booking` | Added `product_type` (what was sold) alongside `booking_type` (how it was created); nullable `version_id` for hotels; `hotel_id`, `rooms_total` |
| §8.3 `BookingItem` | New item types `ROOM_NIGHT`, `EXTRA_BED` |
| §8.8 (new) | `BookingRoom` — hotel room line with frozen nightly snapshot and policy snapshot |
| §8.9/§8.10 | Booking ERD renumbered; hotel booking ERD added |
| §15 Deletion | Added room inventory, reservations, allotments, `BookingRoom`, cost tables, override log |
| §16 Indexes | Added room inventory, reservation, allotment, `BookingRoom`, cost component, override log |
| §17 Volumes | Added `BookingRoom`, `RoomInventoryDay`, `RoomReservation`, `RoomAllotment`, cost components, override log |
| §19 Consistency checks | Added counter drift, overbooked night, orphan room holds, unreleased allotment, cost-sheet drift, missing override reason |

### 4.4 `PACKAGE_ENGINE.md`

| Section | Change |
|---|---|
| Header | Version 1.1 |
| §2 Concept model | Added `RoomReservation` and cost sheet/pricing to the concept table |
| §4.2 Reusable inventory | Extended the reuse guarantee to **inventory**, not just catalogue rows; duplicated hotel rows forbidden |
| §6.10 (new) | **Hotel nightly pricing** — per-night rate resolution RR-01…06, meal plans as rate variants, why every night is listed |
| §6.11 (new) | **Cost aggregation, markup and margin** — the binding waterfall, the six rules that keep it safe, draft vs published |
| §7.1 (new) | Cost waterfall worked against the existing reference version (119,200 → 120,700 → 149,000; margin 18.99%, 9.93% after coupon) |
| §7.2 (new) | **Hotel reference case** — 4 nights, two seasons, `37,670.00` total, extra-bed variant |
| §8.2 Breakdown | Added the `internal` block (cost, margin, cost-sheet revision); explicitly never serialised |
| §9.5 | **Withdrawn:** the old "capacity per departure only" limitation. Replaced with the dual capacity constraint and allocation modes |
| §9.6 (new) | Room reservation algorithm — per-night row locks, conversion/release table, reconciliation-with-alert |
| §9.7 | Remaining limitation narrowed to activity capacity and supplier-side sync |
| §12 Admin | Pricing workspace rows: component table, overrides with reasons, markup/margin, recalculate, approve, negative-margin banner |
| §13 Validation | Added VR-25…VR-32 (margin gate, price-book reconciliation, cost-sheet sum, override reason, allotment size, rate windows, occupancy, approved sheets) |
| §15 Deferred | Removed "per-night hotel inventory tracking"; added supplier sync and yield pricing |

### 4.5 `BOOKING_WORKFLOW.md`

| Section | Change |
|---|---|
| Header | Version 1.1 |
| §2.1 Status | Added `CHECKED_IN`, `CHECKED_OUT`, `NO_SHOW` (hotel-only) and how one enum serves two lifecycles |
| §3.2 (new) | **Flow C — standalone hotel booking** sequence diagram + step specification, shared by B2C, guest and agency |
| §4.2 | Added **QR-09** — hotel quote requests carrying dates/room type instead of a departure; no rooms held by a quote |
| §5.3 (new) | **Hotel state machine** diagram, transition matrix, forbidden transitions, partial-stay amendment rule |
| §6.1 (new) | Hotel room capacity obligations; one logical lock per stay, not per night |
| §9 Concurrency | Added overlapping-night double-book, cross-channel competition, allotment release race, blocking during checkout, stay extension |
| §11.3 (new) | **Hotel cancellation** — penalty counted back from check-in; `NIGHTS`/`PERCENT`/`FULL`; why the nightly snapshot matters; no-show distinct from cancellation |
| §11.4 | Reschedule renumbered (was 11.3) |
| §12 Edge cases | Added E-26…E-34: concurrent last room, rate change, season boundary, late extra bed, property overbooking, child age crossing, allotment released mid-checkout, early check-out, agency direct cancellation |
| §13 Notifications | Added hotel confirmation, arrival reminder, no-show notice |
| §15 Tests | Added T-16…T-23: hotel happy path, overlapping-night concurrency, cross-season pricing, allotment release, allotment-first consumption, `NIGHTS` penalty, no-show guards, drift detection |

### 4.6 `BUSINESS_RULES.md`

| Section | Change |
|---|---|
| Header | Version 1.1 |
| §3.1 (new) | **BR-INV-11…20** — single inventory, ledger-only mutation, CHECK invariant, block limits, allotment limits, deterministic per-night rate, rate/season window, amenity vs facility, audited stock changes, no deletion of referenced nights |
| §4.1 (new) | **BR-AVL-11…18** — per-night sellable formula, no partial stay, mandatory lock order, dual constraint, allotment-first, stop-sell, reconciliation-before-repair, idempotent release |
| §5.1 (new) | **BR-PRC-21…35** — approved cost sheet required, typed components, three cost figures, override logging, draft vs published, snapshot preservation, margin before tax, margin gates, price-book reconciliation, cost confidentiality, B2B floor from cost, frozen FX, child cost share, approval segregation, no editing overrides |
| §6.1 (new) | **BR-BKG-16…24** — reservation required, product-type consistency, hotel-only states, occupancy limits, amendment = cancel+rebook, no-show semantics, agency hotel isolation, check-in cancellation clock, child age fixed at booking |
| §15 Conflicts | Six new worked resolutions: cheaper-last-week, agency asking for cost, fixing a live price, property overbooking, seats-without-rooms, and the general precedence rule |

### 4.7 `API_CONTRACTS.md`

| Section | Change |
|---|---|
| Header | Version 1.1 |
| §4.4 (new) | 17 hotel/costing error codes with HTTP statuses |
| §6.1 | Hotel search, detail, **availability**, **stay pricing** and **calendar** endpoints; nightly-lines response example |
| §6.3.1 (new) | Standalone hotel booking endpoints (create, list, detail, cancel, re-issue documents) |
| §6.5 | Partner hotel booking create/list |
| §10.1 (new) | Confidentiality boundary for cost and margin — absence asserted by contract tests |
| §11 | Unchanged (still explicitly excludes supplier APIs) |

### 4.8 `UI_UX_SPECIFICATION.md`

| Section | Change |
|---|---|
| Header | Version 1.1 |
| §3.1 (new) | Hotel and pricing components: hotel card, stay date picker, occupancy picker, room rate table, nightly breakdown, meal plan selector, inventory calendar, cost table, margin gauge |
| §4 IA | Hotel search → hotel detail → hotel checkout → hotel confirmation |
| §4.1 URLs | Hotel search and hotel checkout routes |
| §5.5.1 (new) | Hotel search results — filters, per-night **and** per-stay price display, sold-out and empty states |
| §5.5.2 (new) | Hotel detail and room selection — room table, mandatory nightly breakdown, accommodation policy block, occupancy feedback |
| §5.6.1 (new) | Hotel checkout — 3 steps, guest details, hold countdown, price-change diff |
| §9.5 (new) | **Pricing workspace** — wireframe and rules (visual separation of cost/selling/margin, reason-gated overrides, negative-margin block, clone-to-edit on published) |
| §9.6 (new) | **Room inventory calendar** — grid, bulk actions, allotment overlay, drill-down, text labels not colour alone |

### 4.9 `TESTING_STRATEGY.md`

| Section | Change |
|---|---|
| Header | Version 1.1 |
| §5.4 (new) | **CS-01…CS-15** costing tests — covers all eleven required areas plus logging, reason validation, confidentiality contract and price-book reconciliation |
| §5.5 (new) | **HT-01…HT-14** hotel pricing tests |
| §5.6 (new) | **HC-01…HC-08** hotel inventory concurrency tests (merge gates) |
| §6.1 | IT-08…IT-14 hotel booking, hotel quote, agency hotel, allotment consumption, `NIGHTS` cancellation, check-in/out, publish-and-sell margin evidence |
| §7 | CC-08…CC-11 room ledger, concurrent overrides, recalculation-vs-approval, allotment races |

### 4.10 `ROLES_PERMISSIONS.md`

| Section | Change |
|---|---|
| Header | Version 1.1 |
| §2.1 | New role **`PRICING_MANAGER`** |
| §3 | 13 new codenames: cost/margin view and override, markup, selling price, approve pricing, approve negative margin, room inventory, allotments, hotel booking, inventory-guard override |
| §4 Matrix | New **PRICING** column; new rows for hotel facilities, room ledger, allotments, cost sheet, cost overrides, markup/price, pricing approval |
| §4.1 | Three new segregation-of-duties pairs (cost override vs approval, price override vs margin approval, inventory correction vs triggering booking) |
| §5 B2C | Hotel search, hotel booking, nightly breakdown |
| §6 B2B | Agency hotel booking, agency hotel booking visibility, allotment visibility |

### 4.11 `SECURITY.md`

| Section | Change |
|---|---|
| Header | Version 1.1 |
| §9.1 (new) | Room inventory integrity — write path, permission, reason, constraint, audit, reconciliation, DB privileges |
| §9.2 (new) | Cost/margin/supplier-rate confidentiality — allow-list serializers, contract tests, 403 gating, agency exclusion, PDF/log hygiene, override trail, threat modelled |

### 4.12 `ROADMAP.md`

| Section | Change |
|---|---|
| Header | Version 1.1 |
| §2 Overview | Phase 02 4 wks, Phase 03 5 wks, Phase 05 6 wks; total ≈ 35 weeks; explanation of absorption instead of renumbering |
| §3.1 | Role registry now includes `PRICING_MANAGER` |
| §3.3 | AC-04 says eight staff roles |
| §4 Phase 02 | Hotel facilities, room capacity, room ledger, blocks, allotments; exit criteria for ledger invariants and allotment release |
| §5 Phase 03 | Costing models and services, hotel nightly pricing; exit criteria for CS-01…15 and HT-01…14 |
| §6 Phase 04 | Hotel search and detail pages in scope |
| §7 Phase 05 | Standalone hotel booking, hotel lifecycle, `NIGHTS` penalties, allotment consumption, hotel quotes; exit criteria for HC-01…08 and IT-11 |
| §12 Sequencing | Why the ledger belongs in Phase 02, costing in Phase 03, hotel booking in Phase 05 |
| §14 Risks | Added room-ledger modelling risk, cost drift, cross-channel overbooking, hotel scope creep |

### 4.13 `DECISIONS.md`

| Section | Change |
|---|---|
| Header | ADR-001..029, Q-01..Q-20 |
| §2 | **ADR-023…029** added (shared inventory, dual constraint, `product_type`, hotel states, hybrid costing, cost confidentiality, facility/amenity split) |
| §3 | **Q-04 marked resolved**; **Q-15…Q-20** added |
| §4 Assumptions | A-01 and A-09 rewritten to match the new model |
| §6 | Retitled **Resolved and superseded decisions**; records resolved questions, states no ADR is superseded, and lists the three v1.0 statements withdrawn |

### 4.14 `README.md`

| Section | Change |
|---|---|
| Header | Status "COMPLETED (revision 1.1)", version, revision note |
| §1 | Describes three booking paths and the shared hotel ledger; hybrid costing summarised |
| §3 | `CHANGELOG.md` added to the document map |
| §4 Vocabulary | Room inventory, room reservation, allotment, hotel booking, cost sheet, selling price, margin |
| §5 Invariants | 7 → 11: rooms never double-booked, dual constraint, overrides audited with reason, cost/margin internal, published costing immutable |
| §7 Open items | 19 open questions; four BD-driven ones tabled first |
| §8 Approval gate | Restates that no implementation exists and Phase 01 needs explicit approval |

### 4.15 New files

| File | Purpose |
|---|---|
| `docs/CHANGELOG.md` | This log |

---

## 5. What did **not** change

Deliberately unchanged, to keep the revision reviewable:

- The approved technology stack (Python/Django, MySQL 8.0, DRF, templates + HTMX + Alpine,
  Celery + Redis, modular monolith). No new dependency is introduced by either decision.
- The 17-app structure. Hotel inventory lives in `inventory` (with a `rooms/` subpackage); costing
  lives in `pricing`. No new app, no new service.
- The package reference case (`200,420.00`) and every existing worked number.
- The pricing formula for packages (§6.3), rounding policy, FX policy, coupon rules, B2B billing
  modes.
- Payment verification rules, refund rules, tenant isolation, audit model.
- Phase numbers 01–09 and the Phase 01 scope (foundation and identity only).
- Every v1.0 business rule ID; new rules are additive in new subsections.

---

## 6. Withdrawn statements (auditable)

| Withdrawn statement | Was in | Replaced by |
|---|---|---|
| "Capacity is tracked per departure, not per hotel room… Atlas does not hold room-level inventory" | `PACKAGE_ENGINE.md` §9.5 (v1.0) | Dual capacity constraint + per-night ledger (§9.5–§9.6 v1.1) |
| "Per-night hotel inventory tracking — deferred to post-integration" | `PACKAGE_ENGINE.md` §15 (v1.0) | Built in Phase 02 (ledger) and Phase 05 (standalone booking) |
| "Recommended: accept for GA with an operational substitution process" (Q-04) | `DECISIONS.md` §3 Q-04 (v1.0) | Q-04 resolved by BD-01; see `DECISIONS.md` §6 |

---

## 7. Consequences for Phase 01 implementation

Phase 01 remains foundation and identity only, but four items in its task list are now larger:

1. **`sync_roles` must create eight staff groups**, including `PRICING_MANAGER`, and the 13 new
   permission codenames must exist in the registry so Phase 03 can attach them without a rename.
2. **`core` abstract models** must support the `is_active` nullable-unique pattern used by
   `RoomReservation`, and a `MoneyField`-style helper that carries currency explicitly.
3. **Audit writer** must accept `is_sensitive=True` overrides with a mandatory reason, because
   cost and price overrides depend on it from Phase 03.
4. **`SequenceCounter`** must be usable for `room_reservation` public ids as well as booking and
   invoice numbers.

No hotel, package or pricing model may be created in Phase 01.

---

## 8. Verification performed on this revision

| Check | Result |
|---|---|
| All 14 documents present | Pass (13 planned + index; `CHANGELOG.md` added) |
| Cross-document file references resolve | Pass |
| Code fences balanced in every file | Pass |
| Status vocabularies consistent (booking, quote, payment) | Pass |
| Reference numbers consistent (`200,420.00` package; `37,670.00` hotel; `119,200 → 120,700 → 149,000` costing) | Pass |
| Role count consistent (8 staff + 5 customer/agency) | Pass |
| Permission matrix column counts consistent | Pass |
| Mermaid blocks syntactically well-formed | Pass (rendered structure reviewed; no diagram is executed here) |
| Documentation ZIP produced | `atlas-phase00-docs-v1.1.zip` |

---

## WP-05.4 final browser audit remediation

- Throttle rate `5/15min` replaced with a valid DRF-derived `WindowedScopedRateThrottle` (`apps/core/throttling.py`) plus hoisted `CONTRACT_THROTTLE_RATES` / `CONTRACT_THROTTLE_RATES_TEST` in `atlas/settings.py`; API login/refresh/verify-email no longer 500.
- Idempotency tokens added to package/hotel/pay/quote forms; scoped per customer/booking; concurrent duplicate submit replays the winner via savepoints in `apps/bookings/services.py` and `apps/payments/services.py`; new migration `quotes/0002_quoterequest_idempotency_key.py`.
- Language switcher now posts each option's target URL (`templates/base.html`, `static/js/atlas.js`) so a stale language cookie cannot make the switch a no-op.
- 496/496 tests pass on MySQL; fresh DB migration verified; cleanup of QA bookings via `cancel_booking` (financial rows preserved).

## Site-wide browser audit remediation (2026-12-08)

- `book_package` now answers a departure that no active price book covers with a message and the quote form instead of an unhandled `PriceBookNotFound` (HTTP 500); this made every 2027 demo departure unbookable.
- The quote request view validates both dates: an unparseable value is rejected, and a return date before the travel date is refused instead of filing an impossible brief.
- The operations dashboard now counts open `QuoteRequest` rows for "Open quote requests"; it previously counted `Quote` rows in statuses a quote never holds, so the KPI was always zero.
- The sandbox payment page reloads the booking before choosing its flash message, so a confirmed booking no longer reports that it is "not confirmed yet".
- Bengali copy for the four new messages (`scripts/bn_travel.py`, regenerated catalogue, 566 strings, 0 untranslated); six regression tests in `tests/test_site_wide_qa_fixes.py`; register in `ATLAS_SITE_WIDE_BROWSER_QA_REGISTER.md`.
- 586/586 runnable tests pass on MySQL (3 pre-existing skips); no migration, model field, status or business rule changed.

## C1 — unpriced dated departure protection (2026-12-08)

- The package detail page no longer falls back to the catalogue list price for a dated departure that no active price book covers. An uncovered date shows no price, no Book CTA and no JSON-LD `Offer`, and routes to Request a Quote instead (`apps/packages/views.py`, `templates/packages/detail.html`).
- The view now catches only `PriceBookNotFound`; other pricing faults surface instead of being hidden behind a price-less page.
- `ON_REQUEST` remains enquiry-only even when a book would price it; a capacity-exhausted scheduled departure shows a sold-out message instead of a booking form; structured data emits an `Offer` only for a priced, instantly bookable departure.
- Three Bengali strings added; catalogue regenerated (569 strings, 0 untranslated). Nine regression tests in `tests/test_unpriced_departure.py`.
- 595/595 runnable tests pass on MySQL (3 pre-existing skips); no migration, price book, published version, booking, quote, invoice or payment changed. C2, C3, C4 and O1 remain unimplemented.

## 9. Next revision triggers

A revision 1.2 is expected when any of the following is answered or changed: Q-15…Q-20, the
payment gateway (Q-01), agency billing defaults (Q-02), cancellation penalty base (Q-03), or any
change to the approved stack. Per `DECISIONS.md` §5, an ADR that contradicts a second document
is a defect: all affected documents change in the same revision, never one at a time.
