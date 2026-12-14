# Atlas Travel — Phase 2 Readiness Audit Report

**Project:** Atlas — International Travel Package Marketplace
**Document:** `docs/PHASE_2_READINESS_REPORT.md`
**Date:** 2026-12-14
**Phase:** Phase 2 readiness audit (audit only)
**Status:** Audit complete. No implementation, commit, push or pull request was made.
**Repository:** `mahbur-dev/Atlas_Travel`
**Branch:** `freebuff/ece2a8e4f2c60ec51861a15a`

---

## 1. Executive summary

Phase 1 (baseline correction and design foundation) is complete and pushed. The B2C
customer portal, commerce engine, agency (B2B) portal, KYC specification, cPanel
deployment guide, and the bilingual (English/Bengali) UI are implemented and tested.
The full Django suite passes (759 passed, 65 skipped, 0 failed in the last full run)
and `manage.py check`, `makemigrations --check --dry-run`, the strict i18n check
(1085/1085 strings) all pass.

Phase 2 is **not** ready to start as a single implementation block. The blocking
items are owner-supplied content and decisions, not code:

1. **Customer KYC is specified only.** `docs/CUSTOMER_KYC_SPEC.md` exists, but no
   model, migration, view, URL, template or test exists. It is blocked on five
   owner decisions (B1–B5).
2. **Legal pages and company identity are absent.** `TERMS_URL`, `PRIVACY_URL` and
   `REFUND_POLICY_URL` default to empty strings; no legal templates exist; the
   signup consent checkbox renders no link when they are empty. Blocked on owner
   content (B7).
3. **Several owner decisions remain pending** (OD-03, OD-07, OD-08, OD-11, OD-14,
   OD-15, OD-16, OD-17, plus A-06-2, A-06-3, A-06-4, A-06-5), and the
   `ON_REQUEST` prerequisite (PRE-2A-01) is approved but not implemented.
4. **Launch content is thin** (2 destinations, 2 packages, 0 guides, no hero images).
5. **WhatsApp, live payments, real e-mail delivery and production infrastructure
   are not configured.** All run in dry-run/sandbox/console mode.

Recommendation: **CONDITIONAL NO-GO for Phase 2 implementation as a whole.**
Individual work packages that do not depend on the pending owner decisions can
proceed, but none may be started without its own gate approval.

---

## 2. Verified project baseline

| Item | Value | Evidence |
|---|---|---|
| Branch | `freebuff/ece2a8e4f2c60ec51861a15a` | `git status --short --branch` |
| Local HEAD | `248cd201638d0b2948d155e95dfe7d9f4a327251` | `git rev-parse HEAD` |
| Remote feature HEAD | `248cd201638d0b2948d155e95dfe7d9f4a327251` | `git ls-remote origin refs/heads/freebuff/ece2a8e4f2c60ec51861a15a` |
| Remote `main` HEAD | `90e8abc0de2143aa0abd5c8c6e6bacdf533d14d3` | `git ls-remote origin refs/heads/main` (unchanged) |
| Working tree | 4 untracked `.jpg` source originals only; no other changes | `git status --short` |
| Remote URL | `https://github.com/mahbur-dev/Atlas_Travel.git` | `git remote -v` |
| Django system check | 0 issues | `.venv/bin/python manage.py check` |
| Migration drift | No changes detected | `manage.py makemigrations --check --dry-run` |
| i18n strict check | 1085 strings, 1085 translated, 0 missing | `scripts/extract_i18n.py --check --strict` |
| Focused tests | 121 passed (production settings 13, security 44, Bengali 10, customer portal 36, plus others) | `pytest tests/test_production_settings.py tests/test_security.py tests/test_bengali.py tests/test_customer_portal.py` |
| Full suite (last run) | 759 passed, 65 skipped, 0 failed | `docs/PHASE_1_REPORT.md §9.1` |

The feature branch was pushed normally (non-force) and `main` was not modified.

---

## 3. Completed functionality

Evidence is given as file, route or test references.

### 3.1 Authentication and account security
- Custom user model, Argon2id hashing, MFA (TOTP + recovery codes), e-mail
  verification, login throttling, session policy, password reset.
- Files: `apps/accounts/models.py`, `apps/accounts/backends.py`,
  `apps/accounts/middleware.py`, `apps/accounts/session_policy.py`,
  `atlas/settings.py` (PASSWORD_HASHERS, AUTHENTICATION_BACKENDS).
- Tests: `tests/test_security.py`, `tests/test_session_and_guest.py`,
  `tests/test_totp_encryption.py`, `tests/test_totp_key_management.py`,
  `tests/test_api_auth.py`.

### 3.2 Customer (B2C) portal
- Dashboard, My Trips (grouped), My Enquiries, Account Settings, password change,
  signup/login/logout with `next` preservation, must-change-password policy.
- Files: `apps/core/views.py`, `apps/bookings/views.py`, `apps/quotes/views.py`,
  `apps/accounts/views.py`, `apps/accounts/forms.py`, `apps/core/templatetags/atlas_labels.py`.
- Templates: `templates/core/dashboard.html`, `templates/bookings/my_bookings.html`,
  `templates/quotes/my_quotes.html`, `templates/auth/account_settings.html`,
  `templates/auth/password_change.html`.
- Tests: `tests/test_customer_portal.py` (36 tests, all passing).

### 3.3 Commerce engine (packages, hotels, inventory, bookings, payments, quotes)
- Package and hotel booking on a shared inventory ledger; payment sandbox gateway;
  vouchers; refunds; financial documents; quote request/offer flow.
- Files: `apps/bookings/`, `apps/payments/`, `apps/quotes/`, `apps/inventory/`,
  `apps/pricing/`, `apps/finance/`.
- Tests: `tests/test_bookings.py`, `tests/test_booking_transitions.py`,
  `tests/test_payments.py`, `tests/test_payment_refund_concurrency.py`,
  `tests/test_pricing.py`, `tests/test_pricing_precedence.py`,
  `tests/test_quotes.py`, `tests/test_api_quotes.py`, `tests/test_inventory.py`.

### 3.4 Agency (B2B) portal
- Agency dashboard, bookings, statement, KYC submission, invitations, credit ledger.
- Files: `apps/agencies/views.py`, `apps/agencies/services.py`, `apps/agencies/kyc.py`,
  `apps/agencies/admin.py`, `apps/agencies/urls.py`.
- Routes: `agency/`, `agency/kyc/`, `agency/kyc/documents/<token>/`.
- Tests: `tests/test_agency_kyc_portal.py`, `tests/test_agency_onboarding.py`,
  `tests/test_api_agency.py`, `tests/test_agency_credit_ledger.py`.

### 3.5 KYC architecture (agency) and security
- Submission state machine, private storage, signed short-lived links, SHA-256
  uniqueness, magic-byte validation, append-only review audit trail, optimistic
  locking, retention policy (deletion disabled until approved).
- Files: `apps/agencies/kyc.py`, `apps/core/files.py` (signed links),
  `apps/core/encrypted.py` (EncryptedCharField), `PRIVATE_MEDIA_ROOT` in
  `atlas/settings.py`.
- Tests: `tests/test_agency_kyc_portal.py` (6 passing).

### 3.6 Bilingual UI (English + Bengali)
- 1085 UI strings, 1085 translated; strict check passes.
- Files: `scripts/bn_ui.py`, `scripts/extract_i18n.py`,
  `locale/bn/LC_MESSAGES/django.po`, `locale/bn/LC_MESSAGES/django.mo`.
- Tests: `tests/test_bengali.py` (10 passing).

### 3.7 About and Contact
- Real views and validated form, honeypot, e-mail delivery to `ATLAS["SUPPORT_EMAIL"]`,
  EN/BN translations, no invented company facts.
- Files: `apps/core/views.py`, `apps/core/forms.py`, `apps/core/urls.py`,
  `templates/core/about.html`, `templates/core/contact.html`.
- Routes: `core:about`, `core:contact`.

### 3.8 cPanel deployment readiness
- SQLite-first settings, `.cpanel.yml`, `passenger_wsgi.py`, backup/restore scripts,
  production fail-safe validation, deployment guide.
- Files: `atlas/settings.py` (`_validate_production`), `.cpanel.yml`,
  `passenger_wsgi.py`, `docs/CPANEL_DEPLOYMENT.md`, `scripts/sqlite_backup.py`,
  `scripts/sqlite_restore.py`, `scripts/cpanel_post_deploy.sh`.
- Tests: `tests/test_production_settings.py` (13 passing).

### 3.9 Design foundation
- Two-layer CSS system (`atlas.css` + `atlas-ui.css`), responsive header, account nav,
  auth shells, Hero V5 preserved.
- Files: `static/css/atlas.css`, `static/css/atlas-ui.css`,
  `templates/base.html`, `templates/partials/_account_nav.html`,
  `docs/ATLAS_DESIGN_FOUNDATION.md`.
- Report: `docs/PHASE_1_REPORT.md`.

---

## 4. Incomplete (partial) functionality

| Item | State | Evidence / note |
|---|---|---|
| WhatsApp Business Platform | Code path exists, runs in dry-run only; no provider credentials | `ATLAS["WHATSAPP"]` in `atlas/settings.py` (`ENABLED` defaults false); `apps/notifications/webhooks.py` (whatsapp_webhook); `reports/B2C_COMPLETION/B2C_LAUNCH_READINESS_CHECKLIST.md §2` |
| Agency KYC staff review UI | Service + read-only admin only; no dedicated review screen | `apps/agencies/admin.py` (`KycSubmissionAdmin` extends `ReadOnlyAdmin`); `apps/agencies/services.py::review_kyc`; `docs/CUSTOMER_KYC_SPEC.md §6 (B2)` |
| Must-change-password API allow list | Implemented and tested; allow list is broad | `reports/B2C_COMPLETION/B2C_CUSTOMER_PORTAL_REMAINING_GAPS.md §3.3` |
| My Trips pagination/filter | Per-group pagination and `?status=` filter added; loads all of a customer's bookings into memory | Same gaps report §3.5, §3.9 |
| Visual consistency of auth/booking detail pages | Inherit new tokens; older layout remains | Launch checklist §1 |
| Currency and timezone preferences | Display-only; no conversion or business-date change | Gaps report §3.1, §3.2 |
| Notification channels `sms`/`whatsapp` | Stored and displayed; delivery depends on providers | Gaps report §3.8 |
| Browser-level automated regression | 40 screenshots are evidence only; no repeatable suite | Gaps report §3.10 |
| Accessibility audit | Not performed | Gaps report §3.11 |
| Content (2 destinations, 2 packages, 0 guides, no hero images) | Demo data only | `reports/B2C_COMPLETION/B2C_REMAINING_OWNER_INPUTS.md §2` |
| 2027 price book and departures | Only 30 Dec 2026, 13 Jan 2027, 3 Feb 2027 priced | Same report §2 |
| Bengali status/type labels | English labels shown on Bengali pages (D-B2C-05, decision pending) | `reports/B2C_COMPLETION/B2C_REMAINING_OWNER_INPUTS.md §3` |
| Pluralisation and notification preference labels | Owner decision pending | Same report §4 |
| Pricing policy written approval | Pending | `docs/PRICING_POLICY_APPROVAL.md` |

---

## 5. Missing functionality

| Item | Evidence |
|---|---|
| Customer KYC (models, migrations, views, URLs, templates, tests) | `docs/CUSTOMER_KYC_SPEC.md` (spec only); no `CustomerKyc*` symbol anywhere in code; `grep -Rni "CustomerKyc" apps/` returns nothing |
| Legal page templates and routes (`/terms/`, `/privacy/`, refund policy) | No `*terms*`/`*privacy*`/`*legal*` templates; `ATLAS["TERMS_URL"]`/`PRIVACY_URL`/`REFUND_POLICY_URL` default to `""` in `atlas/settings.py`; context processor exposes empty values; signup renders links only when set (`templates/auth/signup.html:60-64`) |
| Account deletion, e-mail change, data export | Listed as deliberately not built in gaps report §2 |
| Reviews and ratings (SW-17) | No review model/queue; blocked on A-06-3 | `reports/B2C_COMPLETION/B2C_REMAINING_OWNER_INPUTS.md §5` |
| Live payment gateway adapter | Only `payments.gateways.SandboxGateway`; ADR-044 | `docs/DECISIONS.md ADR-044` |
| Real e-mail delivery | Console backend in dev; refused in prod without real backend | `atlas/settings.py` (`EMAIL_BACKEND` default), `_validate_production` |
| ON_REQUEST instant-booking guard (PRE-2A-01) | Approved 2026-12-07, not implemented | `docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md §4 (OD-01)` |
| WP06.2a package accommodation discovery | Not authorized; G2 not approved | Same register §12 |
| Analytics and reporting (Phase 07) | Not started | `docs/PHASE_STATUS.md` |
| Launch hardening (Phase 08) | Not started | `docs/PHASE_STATUS.md` |

---

## 6. Blocked functionality (owner decisions / external inputs)

| Blocker | Owner decision / input | Source |
|---|---|---|
| B1 — Customer KYC approved identity-document set | Which documents, per country, selfie/liveness | `docs/PHASE_1_REPORT.md §6.1`, `docs/CUSTOMER_KYC_SPEC.md §6` |
| B2 — Staff review UI for KYC (shared with agency) | Django admin (Jazzmin) vs dedicated staff portal | `docs/PHASE_1_REPORT.md §6.2` |
| B3 — Retention period approval | Period before `RetentionPolicy.is_active` | `docs/PHASE_1_REPORT.md §6.3` |
| B4 — Customer KYC trigger policy and value threshold | Which actions require KYC and at what value | `docs/PHASE_1_REPORT.md §6.4` |
| B5 — Data-subject export/delete handling for KYC documents | Under chosen retention policy | `docs/PHASE_1_REPORT.md §6.5` |
| B6 — Company facts for About page | Registered name, number, address, founding year, team size, licences, memberships, insurance, brand story, photography, press assets | `docs/PHASE_1_REPORT.md §6.6` |
| B7 — Legal page content and URLs | Terms, privacy, refund policy text + URLs | `docs/PHASE_1_REPORT.md §6.7`, `reports/B2C_COMPLETION/B2C_LEGAL_AND_CONTENT_READINESS.md` |
| B8 — Live payment gateway credentials | Out of scope this phase | `docs/PHASE_1_REPORT.md §6.8` |
| B9 — WhatsApp/phone support credentials | Support via contact form + verified e-mail only | `docs/PHASE_1_REPORT.md §6.9` |
| A-06-2 — Map provider strategy | PENDING | `docs/PHASE_06_OWNER_DECISIONS.md` |
| A-06-3 — Review moderation policy | PENDING (re-evaluated under package-led model) | Same |
| A-06-4 — CMS approach | PENDING | Same |
| A-06-5 — Loyalty/referral financial implications | PENDING | Same |
| OD-03 — Requested-room handling policy | PENDING | `docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md §4` |
| OD-07 — Package-owned allotment in discovery | PENDING | Same |
| OD-08 — Agency-owned allotment in B2C discovery | PENDING | Same |
| OD-11 — A-06-11 implementation timing/gate | PENDING (timing/gate) | Same |
| OD-14 — Package variants for arbitrary room counts | PENDING | Same |
| OD-15 — Component-less package display | PENDING | Same |
| OD-16 — Candidate-set semantics | PENDING | Same |
| OD-17 — Query budget above baseline of 12 | PENDING | Same |
| WhatsApp live setup | Meta Business verification, WABA, templates, credentials | `reports/B2C_COMPLETION/B2C_EXTERNAL_DEPENDENCIES.md §2` |
| Production infrastructure | Domain, DNS, TLS, SMTP, Redis, monitoring, backups | Same §3, §6 |

---

## 7. Critical defects and risks

No new critical defects were found during this audit. The following residual risks
are recorded in the repository and are not resolved:

1. **Legal consent is not informed.** The signup checkbox references terms and
   privacy, but no document or URL exists; links render only when
   `ATLAS["TERMS_URL"]`/`PRIVACY_URL` are set, and they default to empty.
   Evidence: `templates/auth/signup.html:60-64`, `apps/core/context_processors.py:25-28`,
   `atlas/settings.py` (TERMS_URL/PRIVACY_URL/REFUND_POLICY_URL defaults).
2. **Customer KYC is unimplemented.** A spec exists but no code; high-risk
   customer actions cannot be gated on identity verification today.
   Evidence: `docs/CUSTOMER_KYC_SPEC.md` (status: specification only);
   no `CustomerKyc*` symbol in `apps/`.
3. **Agency KYC has no review UI.** Review is service-callable but only exposed
   read-only in admin; a reviewer cannot approve/reject from the UI without
   calling `review_kyc` directly.
   Evidence: `apps/agencies/admin.py` (ReadOnlyAdmin), `apps/agencies/services.py::review_kyc`.
4. **Thin launch content.** 2 destinations, 2 packages, 0 guides, no hero images;
   every card shows a typographic plate. Not a code defect, but a launch blocker.
   Evidence: `reports/B2C_COMPLETION/B2C_REMAINING_OWNER_INPUTS.md §2`.
5. **WhatsApp is not live.** Built and tested in dry-run; disabled by default.
   Do not tell customers WhatsApp is active.
   Evidence: `ATLAS["WHATSAPP"]["ENABLED"]` defaults false; launch checklist §2/§7.
6. **Production environment not exercised.** `_validate_production` enforces
   secrets, hosts, cookies, HSTS, SMTP, etc.; these have not been set or tested
   in a real deployment.
   Evidence: `atlas/settings.py::_validate_production`,
   `tests/test_production_settings.py`.
7. **SQLite single-writer limits.** WAL + busy timeout configured; high write
   load may lock. MySQL migration path exists but is not in use.
   Evidence: `atlas/settings.py` (SQLite OPTIONS), `docs/SQLITE_TO_MYSQL_MIGRATION.md`.
8. **Bengali status/type labels remain English** (D-B2C-05), pending an owner
   decision that requires migrations.
   Evidence: `reports/B2C_COMPLETION/B2C_REMAINING_OWNER_INPUTS.md §3`.
9. **No account deletion, e-mail change or data export** for customers.
   Evidence: gaps report §2.
10. **Browser-level regression is not automated** (screenshots only).
    Evidence: gaps report §3.10.

---

## 8. Security and privacy gaps

The security baseline is strong (Argon2, MFA, throttling, encrypted passport
numbers, private KYC storage, signed links, production fail-safe). Gaps are:

1. **Customer KYC documents are not implemented**, so the data-subject rights,
   retention and review-workflow controls in `docs/CUSTOMER_KYC_SPEC.md §4` do
   not exist yet. Encryption-at-rest of document bytes is recorded as a future
   hardening item (spec §4.3).
2. **Retention period is not approved** (B3); `RetentionPolicy.is_active` stays
   off and no KYC document is deleted automatically. Evidence: `PHASE_STATUS.md`
   ("KYC retention is configurable but its period is not approved").
3. **No data-subject export/delete for KYC documents** (B5). Customer profile
   export/deletion is also not implemented (gaps report §2).
4. **No HIBP / breach-list password check** (SECURITY.md §0a residual risk).
5. **CSP still allows inline styles/scripts** (nonce-based CSP is future work).
   Evidence: SECURITY.md §0a.
6. **No WebAuthn/passkeys or SMS fallback**; recovery is via single-use codes or
   the shell break-glass path. Evidence: SECURITY.md §0a.
7. **TOTP key is held in the process environment**; production should source it
   from a secret manager/KMS. Evidence: SECURITY.md §0b.
8. **Guest checkout is disabled** (`ALLOW_GUEST_CHECKOUT=False`); claim-by-email
   flow does not exist. Evidence: `atlas/settings.py`.
9. **No antivirus hook for uploads** (documented integration point only).
   Evidence: SECURITY.md §6.
10. **No manual penetration test or backup-restore drill** has been performed.
    Evidence: SECURITY.md §16; launch checklist §3.

---

## 9. Owner decisions required (before implementation)

Grouped by work package. None of these may be assumed or invented.

### Customer KYC (B1–B5)
- B1 approved identity-document set (passport, national ID, driving licence, etc.,
  per country; selfie/liveness).
- B2 staff review UI (Django admin Jazzmin vs dedicated staff portal; shared with
  agency KYC).
- B3 retention period (deletion stays disabled until approved).
- B4 trigger policy and value threshold (which customer actions require KYC).
- B5 data-subject export/delete handling for KYC documents.

### Legal and company content (B6–B7)
- B6 company facts for the About page (no invented facts; About shows only
  verified, repository-backed facts).
- B7 legal page content and URLs (terms, privacy, refund policy; no placeholder
  policy pages).

### Phase 06 / discovery (A-06-* and OD-*)
- A-06-2 map provider strategy.
- A-06-3 review moderation, eligibility, ownership, photo storage.
- A-06-4 CMS approach for destination content.
- A-06-5 loyalty/referral financial implications.
- OD-03 requested-room handling policy.
- OD-07 package-owned allotment in discovery.
- OD-08 agency-owned allotment in B2C discovery.
- OD-11 A-06-11 implementation timing/gate.
- OD-14 package variants for arbitrary room counts.
- OD-15 component-less package display.
- OD-16 candidate-set semantics.
- OD-17 query budget above the baseline of 12.

### Content and operations (B8–B9 and launch inputs)
- B8 live payment gateway credentials (out of scope this phase).
- B9 WhatsApp/phone support credentials (support via contact form + verified
  e-mail only).
- D-B2C-05 Bengali status/type labels (migration batch decision).
- D-B2C-06 pluralisation and party-size phrasing.
- D-B2C-07 notification preference labels.
- Pricing policy written approval (`docs/PRICING_POLICY_APPROVAL.md`).
- 2027 price book and departure schedule.
- Owned photography and alt text; at least 3 travel guides.

---

## 10. Technical dependencies

| Dependency | Status | Needed for |
|---|---|---|
| `PRE-2A-01` (ON_REQUEST instant-booking guard) | Approved 2026-12-07, not implemented | Correct `is_bookable` semantics, 409 on instant attempt, CTA correction |
| `PRE-2A-02` (package-owned allotment) | Pending OD-07 | Discovery capacity |
| `PRE-2A-03` (QuoteRequest.rooms nullable field) | Pending OD-03 | Rooms input persistence |
| `PRE-2A-04` (reference timezone helper) | Approved 2026-12-06, not implemented | Package discovery date eligibility |
| `PRE-2A-05` (API contract reconciliation) | Reclassified prerequisite, no owner decision | WP06.2a API scope |
| G2 gate approval | Not submitted | WP06.2a authorization |
| Customer KYC model/migration set | Not started; blocked on B1–B5 | High-risk customer actions |
| Staff review UI decision (B2) | Pending | Agency and customer KYC review |
| Legal content + URLs (B7) | Pending | Signup consent, footer links |
| Production secrets and environment | Not configured | Production deploy |
| SMTP provider | Not configured | Real e-mail delivery |
| WhatsApp Business Platform | Not configured | Live messaging |
| Live payment gateway | Not configured | Real money |
| Owned photography and guides | Not supplied | Launch content |

---

## 11. Recommended implementation sequence

Audit only; this is a recommendation, not an authorization.

1. **Resolve owner decisions first** (B1–B9, A-06-2..A-06-5, OD-03/07/08/11/14/15/16/17,
   D-B2C-05/06/07, pricing policy approval). No code work should start on blocked
   packages.
2. **Implement PRE-2A-01** (ON_REQUEST guard) once its separate implementation
   authorization is granted. It fixes an existing defect and is independent of
   WP06.2a.
3. **Implement PRE-2A-04** (business timezone helper) once authorized.
4. **Customer KYC** after B1–B5 are resolved: reuse the agency architecture
   (models, private storage, signed links, state machine, retention policy) per
   `docs/CUSTOMER_KYC_SPEC.md`; add customer-scoped permissions; do not weaken
   agency KYC.
5. **Agency KYC staff review UI** after B2 is resolved (shared decision).
6. **Legal pages and company block** after B7/B6 are supplied: add routes,
   templates and footer/signup links; never invent policy text.
7. **Content backlog** (images, guides, 2027 price book) as owner supplies it.
8. **Production hardening** (secrets, SMTP, Redis/Celery, monitoring, backups,
   pen test, backup-restore drill) before any public launch.
9. **WP06.2a** only after G2 approval and all its prerequisite decisions are
   resolved.
10. **WhatsApp live setup** after Meta Business verification and approved templates.

---

## 12. Testing and browser QA strategy

- **Unit/integration tests:** continue the existing pytest suite; run the full
  suite (`REDIS_URL= CELERY_BROKER_URL= CELERY_RESULT_BACKEND= DJANGO_ENV=test
  .venv/bin/python -m pytest -q`) before any merge; target 0 failures.
- **Focused tests for changed modules:** run the relevant test files (e.g.
  `tests/test_customer_portal.py`, `tests/test_agency_kyc_portal.py`,
  `tests/test_security.py`, `tests/test_production_settings.py`,
  `tests/test_bengali.py`) for each change.
- **Migration checks:** `manage.py makemigrations --check --dry-run` must report
  no changes unless a migration is intentionally added; review every new migration.
- **System checks:** `manage.py check` (and `check --deploy` under
  `DJANGO_ENV=prod`) must pass.
- **i18n:** `scripts/extract_i18n.py --check` and `--check --strict` must report
  0 missing; add Bengali entries in `scripts/bn_ui.py`/`scripts/bn_travel.py` as
  needed.
- **Security tests:** permission matrix, cross-tenant access, unverified-payment
  negative tests, upload validation, CSRF/XSS spot tests per phase.
- **Browser QA:** responsive checks at 320/360/390/430/768/1024/1280/1440/1920 px;
  no horizontal overflow; screenshots saved under `qa_artifacts/`; verify
  `prefers-reduced-motion` and `lang` per page.
- **Manual QA for KYC:** document upload, access control (owner/staff/foreign user),
  signed-link expiry, rejection reason surfacing, optimistic-lock conflict.
- **Production QA:** `check --deploy` under `DJANGO_ENV=prod`, real SMTP test,
  one sandbox payment + refund, `/healthz/` and `/readyz/` monitoring, backup and
  restore rehearsal, pen test before launch.
- **No test weakening.** Any change that breaks a test must fix the cause, not
  the assertion.

---

## 13. GO / NO-GO recommendation

**Recommendation: CONDITIONAL NO-GO for Phase 2 implementation as a whole.**

- **GO (allowed now):** documentation-only work, owner-decision recording, and
  the already-approved prerequisites (PRE-2A-01, PRE-2A-04) once each receives
  its own implementation authorization.
- **NO-GO (blocked):** customer KYC implementation (B1–B5), legal pages (B7),
  staff review UI (B2), WP06.2a (G2 not approved), live payments (B8), WhatsApp
  (B9), launch content, and production deployment.
- **Condition to move to GO:** all blocking owner decisions and external inputs
  in §6 and §9 are resolved and recorded, and each work package receives its own
  gate approval. No single "start Phase 2" authorization should be granted
  without those gates.

Phase 2 implementation must not begin until the owner approves the specific
work packages and their blocking decisions. This report stops here and waits for
that approval.

---

## Appendix A — Evidence index

- `docs/PHASE_1_REPORT.md` — Phase 1 completion, blockers B1–B9.
- `docs/CUSTOMER_KYC_SPEC.md` — customer KYC specification (spec only).
- `docs/ATLAS_DESIGN_FOUNDATION.md` — design foundation.
- `docs/DECISIONS.md` — ADR-001..044, Q-01..Q-20.
- `docs/PHASE_06_OWNER_DECISIONS.md` — Phase 06 decisions (A-06-*, OD-*).
- `docs/WP06_2A_FINAL_OWNER_DECISION_REGISTER.md` — WP06.2a decision register.
- `docs/PHASE_STATUS.md` — phase status matrix.
- `docs/SECURITY.md` — security architecture and residual risk.
- `docs/CPANEL_DEPLOYMENT.md` — cPanel deployment guide.
- `reports/B2C_COMPLETION/B2C_CUSTOMER_PORTAL_REMAINING_GAPS.md` — portal gaps.
- `reports/B2C_COMPLETION/B2C_LAUNCH_READINESS_CHECKLIST.md` — launch checklist.
- `reports/B2C_COMPLETION/B2C_EXTERNAL_DEPENDENCIES.md` — external dependencies.
- `reports/B2C_COMPLETION/B2C_REMAINING_OWNER_INPUTS.md` — owner inputs.
- `reports/B2C_COMPLETION/B2C_LEGAL_AND_CONTENT_READINESS.md` — legal/content readiness.
- `atlas/settings.py` — settings, production validation, defaults.
- `apps/core/context_processors.py` — context (legal URLs).
- `apps/agencies/admin.py`, `apps/agencies/services.py`, `apps/agencies/kyc.py` —
  agency KYC implementation.
- `tests/test_production_settings.py`, `tests/test_security.py`,
  `tests/test_bengali.py`, `tests/test_customer_portal.py`,
  `tests/test_agency_kyc_portal.py` — test evidence.
- Git: branch `freebuff/ece2a8e4f2c60ec51861a15a`, HEAD
  `248cd201638d0b2948d155e95dfe7d9f4a327251`, remote `main`
  `90e8abc0de2143aa0abd5c8c6e6bacdf533d14d3`.

---

*Audit only. No application files were modified. No commit, push or pull request
was made. Awaiting owner approval before Phase 2 implementation.*
