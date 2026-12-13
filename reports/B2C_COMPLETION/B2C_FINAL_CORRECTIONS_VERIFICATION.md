# Atlas B2C Customer Portal — Final Corrections Verification

Date: 10 December 2026
Review type: implementation of owner-approved corrections, then verification. No staging, commit, push, merge, deploy or history rewrite was performed.
Baseline: HEAD `c486bdb` (`c486bdb846b3b9d16e2acfc1ec5185b138a8da36`), branch `freebuff/ece2a8e4f2c60ec51861a15a`.

## 1. Corrections applied

1. API allow-list: both enforcement layers now use the shared tuple `MUST_CHANGE_PASSWORD_API_ALLOWED_PREFIXES` and exact `str.startswith` prefix matching.
2. API password reset confirm now clears `must_change_password` and increments `token_version`.
3. Web password change now increments `token_version` through `revoke_tokens()`.
4. Failed password changes do not modify password, flag or token version; validation runs before mutation.
5. My Trips now includes `CHECKED_IN` in the Upcoming/In-progress group and `NO_SHOW` in the Completed/Past group.
6. My Trips now shows a translated empty state with a clear-filter link when a valid status filter returns no bookings.
7. `.gitignore` now ignores `qa_artifacts/`, `dump.rdb` and `DELIVERY/` only.
8. `B2C_CUSTOMER_PORTAL_BROWSER_QA.md` now labels `dashboard_en_desktop.png` as dashboard evidence.

## 2. Verification results

- Django system check: no issues.
- Migration drift check (`makemigrations --check --dry-run`): no changes detected.
- Focused customer portal and API authentication tests: 57 passed.
- Bengali translation tests: 10 passed.
- Full test suite: 719 passed, 3 skipped.
- Strict Bengali i18n validation (`extract_i18n.py --check --strict`): 874 strings, 874 translated.
- `git diff --check`: no whitespace errors.
- Browser QA at 1440, 768 and 390 px was not rerun in this session. The only UI change is an additive empty state; the status grouping change is exercised by Django tests.

## 3. Security findings

- Allow-list bypass by substring or similarly named route is no longer possible in either enforcement layer.
- Both layers share one allow-list constant, so they cannot drift.
- Schema and docs remain readable by flagged users, as previously approved.
- API password reset and password change now clear `must_change_password`.
- All password-change and reset paths bump `token_version`, so old API access and refresh tokens stop working.
- Failed changes leave password, flag and token version unchanged.
- Web password reset through the forgot-password flow was not changed by this correction set.

## 4. Migration status

No migration was added or changed. `makemigrations --check --dry-run` reports no changes.

## 5. Remaining blockers

- Approved Terms of Service and Privacy Policy content and URLs are still missing.
- Owner approval is still pending for the commit groups below.

## 6. Exact changed files

Modified tracked files:

- `.gitignore`
- `apps/accounts/api_urls.py`
- `apps/accounts/api_views.py`
- `apps/accounts/forms.py`
- `apps/accounts/middleware.py`
- `apps/accounts/urls.py`
- `apps/accounts/views.py`
- `apps/bookings/views.py`
- `apps/core/apps.py`
- `apps/core/permissions.py`
- `apps/core/tokens.py`
- `apps/core/views.py`
- `apps/quotes/views.py`
- `atlas/settings.py`
- `locale/bn/LC_MESSAGES/django.mo`
- `locale/bn/LC_MESSAGES/django.po`
- `scripts/bn_system.py`
- `scripts/bn_travel.py`
- `templates/auth/login.html`
- `templates/auth/profile.html`
- `templates/auth/signup.html`
- `templates/base.html`
- `templates/bookings/detail.html`
- `templates/bookings/my_bookings.html`
- `templates/bookings/pay.html`
- `templates/core/home.html`
- `templates/notifications/preferences.html`
- `templates/quotes/my_quotes.html`
- `templates/quotes/request.html`
- `tests/test_api_auth.py`

New untracked source, template and test files:

- `apps/core/templatetags/__init__.py`
- `apps/core/templatetags/atlas_labels.py`
- `templates/auth/account_settings.html`
- `templates/auth/password_change.html`
- `templates/core/dashboard.html`
- `tests/test_customer_portal.py`

Selected reports to track are listed in commit group 5. QA screenshots, database dumps, delivery archives and other phase reports stay untracked.

## 7. Proposed commit groups and messages

Group 1 — Earlier B2C polish:

- `scripts/bn_travel.py`
- `templates/bookings/pay.html`
- `templates/core/home.html`
- `templates/quotes/request.html`

Message: `B2C polish: pay label, hero heading, quote date prefill and Bengali strings`

Group 2 — Customer portal core, API security and `.gitignore`:

- `.gitignore`
- `apps/accounts/forms.py`
- `apps/accounts/middleware.py`
- `apps/accounts/urls.py`
- `apps/accounts/views.py`
- `apps/accounts/api_urls.py`
- `apps/accounts/api_views.py`
- `apps/bookings/views.py`
- `apps/core/apps.py`
- `apps/core/permissions.py`
- `apps/core/tokens.py`
- `apps/core/views.py`
- `apps/quotes/views.py`
- `atlas/settings.py`
- `templates/bookings/my_bookings.html`
- `templates/quotes/my_quotes.html`
- `apps/core/templatetags/__init__.py`
- `apps/core/templatetags/atlas_labels.py`
- `templates/auth/account_settings.html`
- `templates/auth/password_change.html`
- `templates/core/dashboard.html`

Message: `B2C customer portal: dashboard, My Trips, enquiries, settings and must-change-password API policy`

Group 3 — Shared navigation and translations:

- `templates/base.html`
- `templates/auth/login.html`
- `templates/auth/profile.html`
- `templates/auth/signup.html`
- `templates/bookings/detail.html`
- `templates/notifications/preferences.html`
- `scripts/bn_system.py`
- `locale/bn/LC_MESSAGES/django.po`
- `locale/bn/LC_MESSAGES/django.mo`

Message: `B2C shared navigation and Bengali labels`

Group 4 — Tests:

- `tests/test_customer_portal.py`
- `tests/test_api_auth.py`

Message: `Tests: customer portal and API authentication policy`

Group 5 — Selected B2C completion reports:

- `reports/B2C_COMPLETION/B2C_CUSTOMER_PORTAL_IMPLEMENTATION_REPORT.md`
- `reports/B2C_COMPLETION/B2C_CUSTOMER_PORTAL_BROWSER_QA.md`
- `reports/B2C_COMPLETION/B2C_CUSTOMER_PORTAL_REMAINING_GAPS.md`
- `reports/B2C_COMPLETION/B2C_FINAL_CHANGE_CONTROL_REVIEW.md`
- `reports/B2C_COMPLETION/B2C_OWNER_DECISION_AND_COMMIT_BOUNDARY.md`
- `reports/B2C_COMPLETION/B2C_FINAL_PRE_COMMIT_REVIEW.md`
- `reports/B2C_COMPLETION/B2C_FINAL_CORRECTIONS_VERIFICATION.md`

Message: `Docs: B2C customer portal completion reports`

## 8. Final Git status and HEAD

- Branch: `freebuff/ece2a8e4f2c60ec51861a15a`
- HEAD: `c486bdb846b3b9d16e2acfc1ec5185b138a8da36`
- No files were staged. No commit, push, merge, force push or deployment was performed.
- Stop and wait for owner approval.