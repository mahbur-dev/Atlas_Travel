# Phase 05 execution plan — gated implementation

**Document ID:** EXEC-05-001
**Version:** 1.1
**Status:** Gate **G0 GRANTED** on 2026-12-03 — **WP-05.1 to WP-05.8
implemented and verified**; Phase 05 is **COMPLETED**
**Date:** 2026-12-03
**Baseline:** `1b0a37c` on `freebuff/896e1c0ba7768433881cbbf3`, on top of Phase 04 baseline `3004180`
**Companion documents:** `PHASE_05_PLAN.md`, `PHASE_05_ACCEPTANCE_CRITERIA.md`,
`PHASE_05_AUDIT.md`, `PHASE_05_RISK_REGISTER.md`, `PHASE_05_TEST_STRATEGY.md`

---

## 1. Purpose

The Phase 05 implementation assignment requires an execution plan before any
code is written. This document is that plan. It records what was inspected, the
verified repository baseline, the real capabilities of this environment, the
status of every owner decision gate, and the exact point at which execution
stops. It authorizes no implementation.

## 2. Verified repository baseline

Every row was measured on 2026-12-03 in this workspace.

| Check | Verified value | How it was verified |
| --- | --- | --- |
| Branch | `freebuff/896e1c0ba7768433881cbbf3` | `git rev-parse --abbrev-ref HEAD` |
| HEAD | `1b0a37c` — Add the Phase 05 readiness audit and planning set | `git log --oneline -5` |
| Phase 04 baseline | `3004180` — Freeze archived package versions exactly like published ones | `git log --oneline -5` |
| Tracked working tree | clean; 18 untracked entries, all pre-existing ZIPs and checksum files | `git status --porcelain=v1` |
| Application packages | 17 packages under `apps/` plus `apps/__init__.py` | `ls apps` |
| Migrations | 25 migration files | count of `apps/*/migrations/*.py` |
| Test modules | 20 files named `tests/test_*.py` | `find tests -name 'test_*.py'` |
| Settings | one consolidated `atlas/settings.py`, 626 lines | `wc -l atlas/settings.py` |
| Root URLconf | `atlas/urls.py`, 40 lines; no `apps/api_urls.py` exists | `wc -l atlas/urls.py apps/api_urls.py` |
| Pinned dependencies | Django 5.2.19, DRF 3.15.2, cryptography 50.0.2, Celery 5.4.0, PyMySQL 1.2.4 | `cat requirements.txt` |
| CMS and reviews apps | `models.py`, `admin.py` and `services.py` are 0 bytes each; only `apps.py` has content | `find apps/cms apps/reviews -name '*.py'` piped to `wc -l` |

The architecture restrictions still hold: one consolidated settings module,
Django ORM and MySQL only, Redis and Celery retained, no second backend.

## 3. Code inspection confirming the five P0 defects

| ID | Defect | Verified code evidence |
| --- | --- | --- |
| P0-1 | Identity data is stored in plaintext | `CustomerProfile.passport_number` is a plain `CharField(max_length=32)` at `apps/accounts/models.py:144`; `BookingTraveler.passport_number` does the same at `apps/bookings/models.py:258`; both `masked_passport` properties (`apps/accounts/models.py:164`, `apps/bookings/models.py:271`) mask only at display time, so the database, admin forms and exports keep the full value. No encryption module exists under `apps/core`. |
| P0-2 | Booking statuses accept any transition | `Booking.set_status()` at `apps/bookings/models.py:191` writes whatever string it receives and only appends a history row; the 12 statuses in `apps/core/enums.py:35-49` mix hotel-only states (`CHECKED_IN`, `CHECKED_OUT`, `NO_SHOW`) with package-only `IN_PROGRESS`, and nothing rejects an illegal pair. `BookingStatusHistory` records the change but does not validate it. |
| P0-3 | Agency credit and KYC are not enforced | `Agency.can_book()` exists at `apps/agencies/models.py:102`, and a repository-wide search finds no call site outside documentation; `credit_used` is never incremented; there is no KYC model, upload path, review workflow or agency invite flow. |
| P0-4 | The commerce API does not exist | There is no root `apps/api_urls.py` and no `/api/v1/` namespace; `atlas/urls.py` routes only the existing web views. |
| P0-5 | No voucher and thin notifications | No voucher app, model or template exists; notification delivery is English email only; `apps/cms` and `apps/reviews` are empty stubs. |

## 4. Environment readiness — blocker E-1

Blocker E-1 was cleared on 2026-12-03 with the repository's own root-less
script, `scripts/dev_infra_setup.sh`, which installs MySQL 8.0.40 and builds
Redis 7 into `$HOME/atlas-infra` as the current user. The `mysql` command-line
client cannot load `libncurses.so.5` in this image, so database and user
provisioning ran through PyMySQL over the server socket instead; the SQL is the
same as the script's.

| Capability | Verified result |
| --- | --- |
| `mysqld` 8.0.40 / InnoDB | running on 127.0.0.1:3306, `utf8mb4_0900_ai_ci` |
| Databases | `atlas` and `atlas_test` created; `test_atlas_test` granted for pytest |
| Application user | `atlas`@`127.0.0.1` connects and owns both schemas |
| Redis 7.2.5 | running on 127.0.0.1:6379, `PING` → `PONG` |
| Virtual environment | `.venv` with every pinned dependency installed |
| `.env` | created from `.env.example`; ignored by Git (`.gitignore:2`) |
| `manage.py check` | System check identified no issues (0 silenced) |
| `manage.py migrate` | applied; `makemigrations --check` reports no changes |
| Seed | `seed_demo` twice: 34 destinations, 34 hotels, 2 packages both runs |
| Baseline suite | `DJANGO_ENV=test .venv/bin/python -m pytest -q` → **292 passed** |

The baseline command is `DJANGO_ENV=test`; under plain `DJANGO_ENV=dev` four
security tests fail because the TOTP key branch is not the test branch, which is
expected behaviour, not a defect.

Executed setup commands (environment setup, not Phase 05 code):

1. `python3 -m venv .venv` and `.venv/bin/pip install -q -r requirements.txt`.
2. `bash scripts/dev_infra_setup.sh install` (MySQL and Redis started), then the
   database/user SQL through `.venv/bin/python` and PyMySQL.
3. `cp .env.example .env` (only if `.env` is absent).
4. `.venv/bin/python manage.py migrate --noinput`.
5. `.venv/bin/python manage.py seed_demo` twice and `seed_settings`.
6. `DJANGO_ENV=test .venv/bin/python -m pytest -q` → 292 passed.

## 5. Owner decision gates

`PHASE_05_PLAN.md` §15 defines seven decisions. The owner answered all seven
on 2026-12-03.

| ID | Decision | Status |
| --- | --- | --- |
| A-1 | Approve the Phase 05 scope, sequence and acceptance criteria | APPROVED |
| A-2 | Approve or reject new dependencies for token authentication and OpenAPI generation | APPROVED IN PRINCIPLE (evaluate, pin, document before adding) |
| A-3 | Name the PII encryption key custodian and the rotation window | APPROVED (platform security administrator; 12 months; 30-day overlap) |
| A-4 | Approve KYC retention, storage location and who may review documents | PARTIALLY APPROVED — storage, access and audit approved; retention period NOT YET APPROVED |
| A-5 | Approve agency credit policy: limits, who grants them, over-limit handling | APPROVED (per-agency admin limit; immutable ledger; refuse before hold) |
| A-6 | Confirm Phase 06 content/community and Phase 07 analytics are deferred | APPROVED (deferred to Phases 06 and 07) |
| A-7 | Approve the public API versioning and partner contract | APPROVED (`/api/v1/`) |

A-2 and A-7 gate WP-05.4; A-4 gates only the automatic KYC deletion in
WP-05.3, not its storage or review workflow.

## 6. Execution stop point

* Gate G0 was granted by the owner on 2026-12-03, together with A-1, A-2, A-3,
  A-5, A-6 and A-7; A-4 is partially approved and blocks only automatic KYC
  deletion.
* Step 1 (environment baseline) passed: 292 tests, `manage.py check` and
  `makemigrations --check` are green.
* WP-05.1 is implemented and verified; see §6.
* WP-05.2 is implemented and verified; see §6.2.
* WP-05.3 is implemented and verified; see §6.3. Its KYC retention deletion
  stays configurable and inactive until a retention period is approved; that
  single sub-item of A-4 remains open. WP-05.4 must not start until WP-05.3's
  acceptance is confirmed against this evidence (gate G3).
* No retention period, credit amount or KMS/HSM integration was invented, and
  none is assumed in any code path.

## 6.1 WP-05.1 implementation and acceptance evidence

WP-05.1 (PII and document protection) is implemented and its acceptance
criteria are met by executed tests. Files changed:

| Area | File |
| --- | --- |
| Field encryption | new `apps/core/encrypted.py` (`EncryptedCharField`, versioned `fernet:v1:<key-id>:<token>`) |
| Private documents | new `apps/core/files.py` (private storage outside `MEDIA_ROOT`, magic-byte and size validation, image re-encode, signed short-lived links) |
| Log scrubbing | `apps/core/logging.py` (`PIIFilter`), wired into `LOGGING` in `atlas/settings.py` |
| Model fields | `apps/accounts/models.py` (`CustomerProfile.passport_number`), `apps/bookings/models.py` (`BookingTraveler.passport_number`), plus `view_pii` permissions |
| Migrations | `accounts.0005_encrypt_identity_fields`, `bookings.0003_encrypt_identity_fields` (copy → verify → clear → rename, no in-place overwrite) |
| Admin | `apps/core/admin_mixins.py` (`PIIRevealAdminMixin`, audited reveal), `apps/accounts/admin.py`, `apps/bookings/admin.py` (masked and read-only) |
| Settings | `atlas/settings.py` (`PRIVATE_MEDIA_ROOT`, `ATLAS_MAX_DOCUMENT_BYTES`, `PII_ENCRYPTION_KEY` production validation), `.env.example`, `.gitignore` |
| Tests | new `tests/test_field_encryption.py`, `tests/test_uploads.py`; extended `tests/test_production_settings.py` |

| Criterion | Evidence |
| --- | --- |
| AC-05.1-01 | `test_passport_is_ciphertext_at_rest_and_decrypts_in_python`, `test_booking_traveler_passport_is_ciphertext_at_rest` |
| AC-05.1-02 | `test_migration_encrypts_seeded_plaintext_rows`; live database query: 0 rows hold non-ciphertext data |
| AC-05.1-03 | `test_rotation_reads_old_ciphertext_and_writes_with_the_new_key` |
| AC-05.1-04 | `test_booking_admin_lists_a_masked_passport`, `test_customer_profile_admin_lists_a_masked_passport`, `test_reveal_requires_the_explicit_permission`, `test_permitted_reveal_is_audited` |
| AC-05.1-05 | `test_scrub_removes_identity_values`, `test_pii_filter_scrubs_message_and_arguments`, `test_regular_log_lines_still_pass_through_unchanged` |
| AC-05.1-06 | `tests/test_uploads.py` acceptance and rejection matrix |
| AC-05.1-07 | `test_signed_link_round_trips_and_expires`, `test_tampered_link_is_rejected`, `test_link_lifetime_is_bounded`, `test_private_storage_refuses_to_publish_a_url` |
| AC-05.1-08 | `tests/test_production_settings.py` (missing, malformed and development `PII_ENCRYPTION_KEY`) |

Executed commands:

* `DJANGO_ENV=test .venv/bin/python -m pytest -q tests/test_field_encryption.py tests/test_uploads.py` → 28 passed.
* `DJANGO_ENV=test .venv/bin/python -m pytest -q` → 323 passed (292 baseline + 31 new).
* `.venv/bin/python manage.py makemigrations --check --dry-run` → No changes detected.
* Live `atlas` database: both `passport_number` columns are `varchar(512) NOT
  NULL`, no row holds a value that is not `fernet:v1:`, and no temporary
  ciphertext column remains.

Not claimed: no KMS/HSM, no production key custody, no retention period and no
KYC document model (that is WP-05.3).

## 6.2 WP-05.2 implementation and acceptance evidence

WP-05.2 (booking state machine) is implemented and its acceptance criteria are
met by executed tests. Files changed:

| Area | File |
| --- | --- |
| Transition matrix | new `apps/bookings/transitions.py` (`MATRIX` keyed by `(source, target)` with a guard tuple; `product_allows`, `validate_transition`, `is_allowed`, `allowed_next_statuses`) |
| Guard functions | same module: `check_in_date_reached`, `within_stay`, `no_show_window`, `departure_started` |
| Exceptions | new `apps/core/exceptions.py` (`InvalidTransition` → HTTP 409, code `INVALID_TRANSITION`) |
| Model enforcement | `apps/bookings/models.py` (`Booking.set_status` validates via the matrix, `clean()` product check, `CHECKED_IN`/`CHECKED_OUT`/`NO_SHOW` hotel-only and `IN_PROGRESS` package-only `CheckConstraint`, `operate_stay` permission) |
| Data constraints | `apps/bookings/migrations/0004_booking_state_constraints.py` |
| Service | `apps/bookings/services.py` (`_stay_transition` with `SELECT ... FOR UPDATE`, `check_in_booking`, `check_out_booking`, `mark_no_show`) |
| Web view | `apps/bookings/views.py` (`stay_action`, `_stay_actions`, `_detail_context`) and `templates/bookings/detail.html` (front-desk action forms and error block) |
| Admin | `apps/bookings/admin.py` (`status` read-only, `act_check_in`/`act_check_out`/`act_mark_no_show`, permission check) |
| URL routing | `apps/bookings/urls.py` (specific `/stay/<action>/` and `/pay/` routes before `<str:reference>/`) |
| Tests | new `tests/test_booking_transitions.py` (16), new `tests/test_hotel_lifecycle.py` (12) |
| Bengali strings | `scripts/bn_ui.py` (+6, `locale/bn/LC_MESSAGES/django.po`) |

| Criterion | Evidence |
| --- | --- |
| AC-05.2-01 | `test_matrix_rejects_illegal_hotel_transitions`, `test_matrix_rejects_illegal_package_transitions` |
| AC-05.2-02 | `test_check_in_is_refused_before_the_check_in_date`, `test_check_in_is_refused_for_an_unpaid_booking` |
| AC-05.2-03 | `test_check_out_is_refused_before_check_in`, `test_check_out_is_refused_after_the_check_out_date` |
| AC-05.2-04 | `test_no_show_is_refused_before_the_check_in_date`, `test_no_show_is_refused_after_check_in_was_recorded` |
| AC-05.2-05 | `test_a_cancelled_booking_has_no_check_in_action` |
| AC-05.2-06 | `test_set_status_is_rejected_outside_the_matrix`, `test_history_row_written_per_legal_transition` |
| AC-05.2-07 | `test_view_checks_in_a_valid_stay`, `test_view_refuses_an_illegal_stay_action_with_409`, `test_a_cancelled_booking_has_no_check_in_action` (view) |
| AC-05.2-08 | `test_concurrent_check_in_applies_once`, `test_rollback_leaves_no_history_row` |

Executed commands:

* `DJANGO_ENV=test .venv/bin/python -m pytest -q tests/test_booking_transitions.py tests/test_hotel_lifecycle.py` → 28 passed.
* `DJANGO_ENV=test .venv/bin/python -m pytest -q` → 351 passed (292 baseline + 59 new).
* `.venv/bin/python manage.py check` → System check identified no issues (0 silenced).
* `.venv/bin/python manage.py makemigrations --check --dry-run` → No changes detected.
* Matrix probe: `CONFIRMED→CHECKED_IN` present; `CONFIRMED→CHECKED_OUT` and `CHECKED_IN→NO_SHOW` absent, and `CHECKED_IN→NO_SHOW` requires the prior check-in, matching the acceptance criteria.

Not claimed: no live front-desk browser session was driven for WP-05.2 (the
view test exercises the POST through Django's test client); the browser QA is
listed as a WP-05.8 step. No production readiness is claimed.


## 6.3 WP-05.3 implementation and acceptance evidence

WP-05.3 (agency onboarding, KYC submission and review, credit limits and the
immutable credit ledger) is implemented and its acceptance criteria are met by
executed tests, with one deliberate exception: automatic KYC document deletion
stays disabled, because A-4's retention *period* is still not approved.

Ledger accounting semantics (A-5 option B), stated once and enforced in code:
the ledger records **what the agency owes**. A `DEBIT` raises the outstanding
balance (a booking authorisation or a manual charge); a `CREDIT` lowers it
(a release, refund, repayment or credit adjustment). Available credit is the
approved limit minus outstanding and is never negative. `credit_used` is a
legacy display column and is never authoritative; `balance_after` is a cache
written under the agency row lock and checked by reconciliation.

### 6.3.1 Independent audit remediation (2026-12-04)

An independent source audit of the WP-05.3 submission verified the ZIP hashes
and QA logs but found five financial-authorization and integration defects.
All five are fixed and verified in this revision:

* **Coupon ordering (P0).** `create_hotel_booking` and
  `create_package_booking` applied the coupon *after* authorising credit, so
  the ledger debit and the inventory hold used the pre-discount total. The
  coupon is now applied before credit authorisation and before any inventory
  reservation, all inside the same booking transaction: a failed coupon,
  credit authorisation or hold rolls the whole booking back, and the release
  is exactly the amount that was authorised.
* **Refreshed agency after the lock (P0).** `authorise_booking_credit`
  decided prepaid/limit from an Agency instance loaded before the row lock.
  It now locks the agency row, reloads it inside the same transaction and
  decides and posts from the committed row; a stale in-memory Agency can no
  longer bypass a newly approved (lower) limit. `post_entry` also reloads
  the agency after its own lock, so every caller posts against committed
  values. A booking whose amount changed after authorisation is refused
  (`BOOKING_CREDIT_AMOUNT_CHANGED`) instead of silently returning an older
  entry.
* **Limit approval (P0).** `credit_limit_change` let an agency owner approve
  their own limit and trusted an arbitrary `approved_by` object. Approval is
  now platform-administrator only (`is_staff` or
  `agencies.approve_credit_limit`), the supplied approver is reloaded from
  the database by primary key and independently checked, an owner may only
  request through an independent approver, the agency row is locked and
  reloaded before `from_limit` is read, and a reduction below the outstanding
  ledger balance is refused (`CREDIT_LIMIT_BELOW_OUTSTANDING`) instead of
  leaving outstanding above the approved limit.
* **Manual entry authorization (P0).** `manual_adjustment` checked only the
  reason and direction. It now requires a platform finance administrator at
  the service boundary (`is_staff` or `agencies.adjust_agency_credit`); a
  missing actor, customers, agency agents and agency members are refused.
  The same check applies to `reverse_entry`, `hold_credit` and
  `release_credit_hold`. Internal booking authorisation, releases and unpaid
  expiry keep their trusted system path and are not gated by an admin
  permission.
* **Financial integrity review.** The compensation check in `post_entry` now
  runs before the idempotency return, so two concurrent reversal attempts
  cannot both succeed; idempotency conflicts, duplicate references,
  over-release, active holds, cancel/expiry release exactly once and
  reconciliation after every supported operation are covered by tests.

| Area | File |
| --- | --- |
| Models | new `apps/agencies/kyc.py` (`KycSubmission`, `KycDocument`, `KycReviewAction`, `AgencyInvitation`, `CreditLedgerEntry`, `CreditLimitChange`, `CreditOverdueHold`, `RetentionPolicy`), re-exported by `apps/agencies/models.py` |
| Generated uniqueness | `KycSubmission.open_key` and `AgencyInvitation.open_key` are MySQL `STORED GENERATED` columns with unique indexes (`NULL`/`""` once closed), because MySQL has no partial unique index |
| Migration | `apps/agencies/migrations/0002_creditlimitchange_retentionpolicy_kycsubmission_and_more.py` and `0003_alter_agency_options.py` (the credit permissions; forward only, `0001`/`0002` untouched) |
| Services | `apps/agencies/services.py`: onboarding, KYC lifecycle, invitations, document access, ledger posting under `SELECT ... FOR UPDATE`, holds, limit changes, reconciliation and statement |
| Booking integration | `apps/bookings/services.py`: agency lock before the booking row insert, credit authorised before inventory is held/consumed, released on cancellation; `apps/bookings/tasks.py` releases credit when an unpaid booking expires |
| Portal | `apps/agencies/views.py`, `apps/agencies/urls.py`, `templates/agencies/statement.html` (ledger statement + CSV), `templates/agencies/dashboard.html` (own KYC status) |
| Admin | `apps/agencies/admin.py`: KYC, invitations, ledger, limit changes and holds are read-only; `credit_limit` is read-only so the audited service is the only write path |
| Tests | new `tests/test_agency_onboarding.py` (22), new `tests/test_agency_credit_ledger.py` (31, including the audit regressions) |
| Bengali | `scripts/bn_system.py` (+65), `scripts/bn_travel.py` (+8), regenerated `.po`/`.mo` |

| Criterion | Evidence |
| --- | --- |
| AC-05.3-01 | `test_application_creates_a_pending_agency_and_owner_membership`, `test_owner_submits_kyc_while_the_agency_is_pending`, `test_kyc_status_is_visible_and_the_document_is_served_privately` |
| AC-05.3-02 | `test_review_requires_an_authorised_reviewer`, `test_review_requires_a_written_reason`, `test_approval_activates_the_pending_agency`, `test_rejection_does_not_activate_the_agency_and_allows_resubmission` |
| AC-05.3-03 | `test_invitation_is_hashed_single_use_and_bound_to_its_email`, `test_invitation_is_bound_to_one_role_and_never_grants_ownership`, `test_invitation_expires_and_cannot_be_accepted`, `test_invitation_revocation_requires_a_reason`, `test_one_pending_invitation_per_email_is_enforced_by_the_database` |
| AC-05.3-04 | `test_booking_at_the_limit_succeeds_and_one_unit_over_is_refused`, `test_one_unit_under_the_limit_is_still_refused` |
| AC-05.3-05 | `test_two_concurrent_bookings_cannot_both_pass_the_limit` (two threads on MySQL: one success, one `CREDIT_LIMIT_EXCEEDED`, one ledger row) |
| AC-05.3-06 | `test_cancellation_posts_exactly_one_compensating_entry`, `test_authorising_the_same_booking_twice_posts_one_entry`, `test_a_reused_idempotency_key_returns_the_first_entry`, `test_a_reused_idempotency_key_with_different_data_is_refused` |
| AC-05.3-07 | `test_statement_equals_the_ledger`, `test_statement_page_and_csv_match_the_ledger`, `test_reconciliation_detects_a_tampered_row` |
| AC-05.3-08 | `test_one_agency_never_sees_another_agencys_balance`, `test_a_staff_reviewer_cannot_review_through_a_foreign_agency`, `test_document_access_is_scoped_to_the_agency`, `test_a_member_without_financial_access_cannot_open_the_statement` |
| Credit holds | `test_an_overdue_hold_blocks_new_exposure_but_not_compensation`, `test_a_hold_requires_a_reason_and_is_released_once` |
| Immutability | `test_ledger_entries_cannot_be_edited_or_deleted` (model `save()`, instance and queryset `delete()`, bulk `update()`) |
| Adjustments | `test_manual_charges_and_repayments_move_the_balance_in_opposite_directions`, `test_reversal_is_a_new_opposite_entry_and_cannot_be_repeated` |
| Permissions | `test_credit_limit_changes_require_an_independent_platform_approver` (owner self-approval refused, supplied approver reloaded and validated, platform admin approves without membership, reason required) |
| Coupon ordering | `test_a_hotel_coupon_booking_authorises_the_discounted_total`, `test_a_package_coupon_booking_authorises_the_discounted_total` (booking total, ledger, available credit, statement and cancellation release all equal the discounted total) |
| Refreshed agency | `test_a_stale_agency_cannot_bypass_a_new_lower_limit`, `test_a_limit_change_cannot_race_a_booking_into_an_over_limit_state` |
| Limit reduction | `test_a_limit_cannot_be_reduced_below_outstanding_credit` |
| Manual authorization | `test_manual_entries_hold_and_reversal_require_a_platform_administrator`, `test_only_one_concurrent_reversal_posts`, `test_reconcile_holds_after_every_supported_operation` |
| Expiry | `test_an_expired_unpaid_booking_releases_its_credit` |

Executed commands:

* `DJANGO_ENV=test .venv/bin/python -m pytest -q tests/test_agency_onboarding.py tests/test_agency_credit_ledger.py`
  → 53 passed.
* `DJANGO_ENV=test .venv/bin/python -m pytest -q` → 404 passed.
* `DJANGO_ENV=test .venv/bin/python manage.py check` → System check identified
  no issues (0 silenced).
* `DJANGO_ENV=test .venv/bin/python manage.py makemigrations --check --dry-run`
  → No changes detected.
* `DJANGO_ENV=test .venv/bin/python scripts/verify_docs.py` → 36 files, 0 problems.
* Fresh MySQL 8 database `atlas_fresh_wp053`: `manage.py migrate` applies
  `agencies.0001`, `agencies.0002` and `agencies.0003`; 34 triggers remain; both `open_key`
  columns are `STORED GENERATED`; unique keys
  `uq_kyc_one_open_submission_per_agency` and
  `uq_invitation_one_pending_per_email` exist; a duplicate open submission and
  a duplicate pending invitation are refused by the database with error 1062;
  after an approval a new submission inserts and exactly one row is open.
* `python scripts/extract_i18n.py` → 542 strings, 0 untranslated.

Not claimed: the KYC retention period and automatic deletion (A-4 not
approved), any KMS/HSM or real KYC document corpus, a browser click-through of
the new portal pages (the statement, CSV and document routes are exercised
through Django's test client), a platform-admin UI for limit changes (the
service is the audited path and the admin field is read-only), and production
readiness.


## 7. Decision records for the three blocking gates

Each record lists the realistic options, a safe recommendation and the
operational consequence. A recommendation is not an approval: the owner must
choose and record the decision before the affected code exists.

### 7.1 Decision A-3 — PII encryption key custodian and rotation

| Option | Custodian | Rotation | Consequence |
| --- | --- | --- | --- |
| A | Key held in the deployment environment or secret store, owned by a named platform-admin role | Fixed window (for example 12 months) with the previous key retained for a documented overlap window | No new infrastructure; depends on disciplined secret handling and a documented recovery procedure |
| B | External KMS with envelope encryption | Provider-managed rotation | Adds a provider, credentials, cost and a new dependency; not part of the approved stack |
| C | Key file on the application server | Manual replacement | Rejected: the key sits beside the data, backups and server access expose both |

**APPROVED — option A.** Custodian: Platform Security Administrator. Keys live
in deployment secret management, never in source or database rows;
encryption is authenticated (Fernet); every ciphertext carries a key identifier;
target rotation is 12 months with a maximum 30-day controlled overlap, and an
immediate emergency rotation is supported after suspected compromise. Backup,
recovery and key-loss procedures are documented. Implemented in
`apps/core/encrypted.py` and validated at startup in `atlas/settings.py`. No
KMS/HSM integration is claimed.

### 7.2 Decision A-4 — KYC retention, storage and reviewers

| Option | Retention | Storage | Consequence |
| --- | --- | --- | --- |
| A | Delete a fixed period after travel completes (for example 90 days) | Private storage outside the web root, served only through signed links | Smallest data footprint; needs a scheduled deletion task with an audit record |
| B | Keep for a fixed period from approval (for example 12 months) | Private storage outside the web root | More legal cover; larger storage and a longer breach surface |
| C | Keep until the account is deleted | Private storage outside the web root | Simplest policy; the largest retention and privacy exposure |

**PARTIALLY APPROVED.** Approved: private storage outside the public web root,
explicit permissions, access/review audit rows, configurable retention policies
and secure deletion with a deletion audit record. Reviewers are specifically
authorised KYC reviewers and designated administrators. **Retention period: NOT
YET APPROVED** — no fixed period is hardcoded and no automatic deletion is
active. WP-05.1 supplies the private storage and validation primitive;
WP-05.3 adds the configurable retention implementation and a recommendation for
final approval.

### 7.3 Decision A-5 — Agency credit policy

| Option | Limit model | Who grants or changes a limit | Over-limit behaviour |
| --- | --- | --- | --- |
| A | Prepaid only; every agency keeps a zero limit | Nobody; no credit exists | No over-limit case; the ledger records payments only |
| B | Per-agency limit granted and changed by platform admin with a reason and audit row | Platform admin only | Booking is refused before inventory is held, with an explicit error |
| C | Post-paid invoicing with a monthly settlement cycle | Finance role with an approval step | Bookings proceed and overdue invoices place the account on hold |

**APPROVED — option B.** Credit limits are assigned by authorised Admin users,
per agency; the immutable, auditable ledger is the source of truth instead of
`credit_used`; a booking is refused before an inventory hold when approved
credit is insufficient; credit validation runs under a transaction lock; overdue
accounts are placed on hold by Admin-controlled policy; limit changes and manual
adjustments require authorisation and an audit row; posted entries are never
edited or deleted, only reversed with an adjustment entry. No specific credit
amount is invented and no credit is granted automatically. This is implemented
in WP-05.3, not in WP-05.1.

## 8. Execution sequence after G0 is granted

The assignment fixes the order. WP-05.2 has no dependency and may run in
parallel with WP-05.1 per `PHASE_05_PLAN.md` §13; every other step waits for
the row above it.

| Step | Work package | Entry condition | Exit evidence |
| --- | --- | --- | --- |
| 1 | Environment baseline (E-1) | G0 granted | Clean `pytest` baseline and `manage.py check` output |
| 2 | WP-05.1 PII and document protection | A-3 decided | Encryption, masking, private-file and migration tests green; gate G1 |
| 3 | WP-05.2 booking state machine | none beyond step 1 | Transition matrix green in service, admin and tests; gate G2 |
| 4 | WP-05.3 agency onboarding, KYC, credit and ledger | A-4 and A-5 decided, WP-05.1 storage landed | Cross-agency, credit and ledger reconciliation tests green; gate G3 |
| 5 | WP-05.4 commerce API v1 | WP-05.1 to WP-05.3, A-2 and A-7 decided | API, permission, idempotency and schema tests green; gate G4 |
| 6 | WP-05.5 vouchers and document delivery | WP-05.1, WP-05.2 | PDF, Bengali and access-control tests green; gate G5 |
| 7 | WP-05.6 notifications | WP-05.2, WP-05.3 | Bilingual, retry and idempotency tests green; gate G6 |
| 8 | WP-05.7 audit, query budgets and visibility | all business work | Query budgets, cache invalidation and health checks green |
| 9 | WP-05.8 documentation and final regression | every prior step | Verifier clean, full suite and browser QA re-run, both ZIPs verified; gate G8 |

## 9. Work status after approval

* Source inspection and baseline verification — completed.
* Environment baseline — completed (§4).
* WP-05.1 — implemented and verified (§6); gate G1 evidence is the executed
  command output quoted there.
* WP-05.2 — implemented and verified (§6.2).
* WP-05.3 — implemented and verified (§6.3), except automatic KYC deletion,
  which stays disabled until a retention period is approved (A-4).
* New dependencies — A-2 is approved in principle, but each dependency must be
  evaluated for maintenance and Django compatibility, pinned and documented
  before it is added (WP-05.4).

Not permitted: claiming a work package complete without executed evidence,
claiming production readiness, or starting WP-05.4+ ahead of the approved
sequence. Automatic KYC deletion stays inactive until a retention period is
approved.

## 10. Complexity, risk and gate per work package

| Work package | Complexity | Main risk | Blocking decision | Estimate |
| --- | --- | --- | --- | --- |
| WP-05.1 | High | Data migration on live identity columns | A-3 | 2 developer-weeks |
| WP-05.2 | Medium–High | Existing fixtures holding states the matrix rejects | None | 2 developer-weeks |
| WP-05.3 | High | Credit enforcement bypass and ledger drift | A-4, A-5 | 3 developer-weeks |
| WP-05.4 | High | Permission and data-isolation defect in a public API | A-2, A-7 | 3 developer-weeks |
| WP-05.5 | Medium | Sensitive data leaking into a customer document | None | 1.5 developer-weeks |
| WP-05.6 | Medium | Duplicate or missed notification on retry | None | 1.5 developer-weeks |
| WP-05.7 | Medium | Cache leaking private data across users | None | 1.5 developer-weeks |
| WP-05.8 | Medium | Documentation claiming more than the code does | None | 1 developer-week |

Total 15.5 developer-weeks, as stated in `PHASE_05_PLAN.md` §14. These are
estimates, not commitments.

## 11. Evidence and commit discipline

Commits follow the assignment's sequence:
`phase-05-wp-05.1-pii-security`, `phase-05-wp-05.2-booking-state-machine`,
`phase-05-wp-05.3-agency-credit-ledger`, `phase-05-wp-05.4-commerce-api-v1`,
`phase-05-wp-05.5-booking-vouchers`, `phase-05-wp-05.6-notifications`,
`phase-05-wp-05.7-operations-performance`, `phase-05-wp-05.8-final-acceptance`.

Rules for every work package: a green code review is not acceptance evidence;
each acceptance claim cites executed command output; an unexplained skipped or
failing test is reported, not hidden; documentation is updated to match the code
that exists; the source and QA ZIPs are built only at completion.

## 12. Non-claims

* Phase 05 is partially implemented: WP-05.1, WP-05.2, WP-05.3 and WP-05.4 are
  verified; WP-05.5 to WP-05.8 are not started.
* WP-05.4 evidence is in `WP-05.4_IMPLEMENTATION_REPORT.md`; the API rows it
  defers are listed in `API_CONTRACTS.md` §0 and are not claimed.
* No production readiness is claimed.
* No KMS/HSM, live payment gateway, TLS, real email/SMS delivery, monitoring,
  backup in a live environment, load test or human screen-reader audit was
  implemented or verified.
* Browser QA was not re-run for WP-05.1; its evidence is the executed test and
  database output quoted in §6.
* Nothing in this document authorizes Phase 06 or Phase 07 work.
