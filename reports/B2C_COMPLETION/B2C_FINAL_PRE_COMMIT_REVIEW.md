# B2C Customer Portal — Final Pre-Commit Review

Date: 10 December 2026
Review type: read-only. No source file was edited by this review. No file was staged. No commit, push, merge, deploy or history rewrite was made.
Reviewer: Buffy (coding agent) on the local workspace.

Baseline: HEAD `c486bdb` (`c486bdb846b3b9d16e2acfc1ec5185b138a8da36`), branch `freebuff/ece2a8e4f2c60ec51861a15a`.

## 1. Working-tree changes

### 1.1 Current status

`git status --short` shows 29 modified tracked files and no deleted tracked files. `git diff --name-status` shows `M` for all 29 files and no `D`.

Modified tracked files:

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

Other untracked items are local-only deliverables and runtime data: `qa_artifacts/`, `dump.rdb`, `DELIVERY/`, `reports/` additions, `logs/` (already ignored), `.venv/` (already ignored) and `__pycache__/` (already ignored).

### 1.2 Comparison with the earlier 24-file review

The earlier change-control review listed 24 modified tracked files. The current tree has 29 modified tracked files. The difference is 5 files added by the approved API security correction:

- `apps/accounts/api_urls.py`
- `apps/accounts/api_views.py`
- `apps/core/apps.py`
- `apps/core/permissions.py`
- `tests/test_api_auth.py`

The earlier review predates those corrections. The original 24 files are otherwise unchanged in identity. The API security files belong with the portal core commit group because they edit the same account and core files already in that group.

### 1.3 "No changes to existing files"

If an earlier report said there were no changes to existing files, that wording referred to model, migration, agency, payment, pricing and business-rule files. It did not mean the working tree was clean. The working tree clearly contains modified existing view, form, template, middleware, settings, locale and test files. No tracked file was deleted, and no migration file was changed.

### 1.4 Unrelated changes and accidental deletions

- No tracked file was deleted.
- `git diff --check` reported no whitespace errors.
- No file under `apps/agencies/`, `apps/payments/` or `apps/pricing/` is modified.
- No model file and no migration file is modified.
- No debug statements, `TODO`, `FIXME` or `console.log` were added by the reviewed security code.
- No secret, API key or password value was added to source.

## 2. API security review

Inspected files:

- `apps/accounts/middleware.py`
- `apps/core/permissions.py`
- `apps/core/apps.py`
- `apps/accounts/api_views.py`
- `apps/accounts/api_urls.py`
- `tests/test_api_auth.py`

### 2.1 Enforcement layers

Two layers enforce the policy:

1. `MustChangePasswordMiddleware` in `apps/accounts/middleware.py`.
   - Authenticated session users are redirected to `accounts:password_change`.
   - Authenticated API requests receive JSON `403` with code `PASSWORD_CHANGE_REQUIRED`.
   - Only allow-listed fragments bypass it.

2. `MustChangePasswordPermission` in `apps/core/permissions.py`.
   - It is appended to every DRF view permission list by `CoreConfig.ready()` in `apps/core/apps.py`.
   - It raises `AtlasError("PASSWORD_CHANGE_REQUIRED", ..., status_code=403)`.
   - The global exception handler returns the JSON error envelope.

`apps/core/apps.py` captures the original `APIView.get_permissions` and wraps it. No view in the project overrides `get_permissions`, so the policy applies to all `APIView` subclasses, including generic views and viewsets.

### 2.2 Protected endpoints

Every authenticated API endpoint that is not on the allow list returns JSON 403 for a user with `must_change_password=True`. This was verified by `test_must_change_password_blocks_api_access`, which calls `GET /api/v1/me/` and expects 403 `PASSWORD_CHANGE_REQUIRED`.

The allow list is the same in both layers, except the permission uses `startswith` while the middleware uses substring matching. The effective policy is the stricter of the two.

### 2.3 Allow-list review

Allowed fragments:

- `/api/v1/auth/login/`
- `/api/v1/auth/token/refresh/`
- `/api/v1/auth/logout/`
- `/api/v1/auth/password/reset/` (covers request and confirm)
- `/api/v1/auth/password/change/`
- `/api/v1/auth/email/verify/`
- `/api/v1/auth/register/`
- `/api/v1/health/`
- `/api/v1/schema/`
- `/api/v1/docs/`
- `/api/v1/redoc/`

Middleware-only web fragments:

- `/accounts/password/change/`
- `/accounts/logout/`
- `/accounts/login/`
- `/static/`
- `/media/`
- `/healthz/`
- `/readyz/`

Review of each exemption:

- Login and register: needed so a flagged user can obtain or create a token. Safe.
- Refresh: needed so a flagged user is not permanently locked out before changing the password. Safe, but it still cannot bypass the policy for other endpoints.
- Logout: needed so a flagged user can revoke tokens. Safe.
- Password reset request and confirm: needed as recovery. Safe.
- Password change: this is the compliance path. Safe.
- Email verify: needed to complete registration. Safe.
- Health: read-only status. Safe.
- Schema: read-only OpenAPI document. See 2.4.
- Docs and redoc: read-only interactive documentation. They are mounted only when `IS_PROD` is false.
- Web login, logout and password change: these are the web compliance and session paths. Safe.

No commerce, booking, payment, quote, notification, agency, inventory or customer profile endpoint is exempt.

### 2.4 Schema and docs exposure

The schema endpoint uses `SERVE_PERMISSIONS = ["rest_framework.permissions.AllowAny"]` and `SERVE_AUTHENTICATION = []`. Therefore a flagged user can read the OpenAPI document without authentication.

The schema exposes endpoint paths, parameters, request and response shapes. It does not expose customer data, bookings, payments, secrets or configuration values. The interactive docs are disabled in production by the `if not IS_PROD` guard.

Conclusion: this is an endpoint-inventory exposure, not a data exposure. It matches the approved allow list. If the owner wants a stricter policy, remove `/api/v1/schema/`, `/api/v1/docs/` and `/api/v1/redoc/` from the allow list.

### 2.5 Password change validation

`PasswordChangeAPIView`:

- Requires authentication.
- Reads `old_password` (or `current_password`) and `new_password` (or aliases).
- Rejects the request with 400 `VALIDATION_ERROR` if either is missing.
- Calls `user.check_password(old_password)`. A wrong current password returns 400 `VALIDATION_ERROR`.
- Requires confirmation when supplied. If no confirmation alias is supplied, it defaults to the new password.
- Calls `validate_password(new_password, user)`.
- Sets `must_change_password = False`.
- Increments `token_version`.
- Saves `password`, `must_change_password` and `token_version`.
- Issues a new token pair.

The web view uses `AtlasPasswordChangeForm`, which wraps Django's `PasswordChangeForm` and therefore also requires the current password.

### 2.6 Token invalidation and new token issuance

- API password change increments `token_version` and saves it.
- Every token carries `ver` from the user's `token_version` at issue time.
- `claims_match_user` rejects any token whose `ver` no longer matches.
- `issue_token_pair` stores a new refresh-token `jti` and returns a new access and refresh token.
- Old access tokens fail with 401 on the next request.
- Old refresh tokens fail because of both the version mismatch and the changed refresh `jti`.

`revoke_tokens` in `apps/core/tokens.py` was also corrected to resolve the real user model before updating. This prevents a crash when the caller passes a lazy user object.

### 2.7 Permission boundaries

- `IsStaffUser` is unchanged.
- The global permission only adds the must-change-password policy. It does not grant any permission.
- `MeAPIView` remains `IsAuthenticated`.
- Role, staff and agency checks remain in their existing permission classes and views.
- No serializer was changed to allow role or email escalation. `test_profile_update_cannot_escalate_role_or_email` still passes.

### 2.8 Bypass and trailing-slash review

- The middleware runs before URL resolution. For any path containing `/api/` that is not allow-listed, it returns JSON 403 immediately.
- A request without a trailing slash, such as `/api/v1/me`, is not on the allow list and contains `/api/`. It is blocked before Django can redirect or resolve it.
- The permission uses `startswith`, so a path that merely contains an allow fragment cannot bypass it.
- All API views inherit from `APIView`, and no view overrides `get_permissions`.
- Webhook endpoint `PaymentWebhookAPIView` is `AllowAny` with no authentication classes. It is therefore not a user-authenticated endpoint and is not subject to this user policy. It is protected by its own webhook handling.
- The main looseness is in the middleware: it uses substring matching for the allow list. A hypothetical future route whose path contained an allow fragment could pass the middleware, but it would still be blocked by the permission unless it starts with an allowed prefix. Recommendation: change middleware matching to `startswith` for both the web and API allow lists to remove this ambiguity.

### 2.9 Additional security findings

1. Medium: `PasswordResetConfirmAPIView` changes the password and bumps `token_version`, but it does not clear `must_change_password`. A flagged user who resets the password through the API remains flagged. They can still clear the flag through `/api/v1/auth/password/change/`, but reset alone does not satisfy the forced change. Align this endpoint with the password-change endpoint if password reset should clear the flag.
2. Medium: `AtlasPasswordChangeView` clears `must_change_password` but does not bump `token_version`. Therefore API tokens issued before a web password change remain valid. This is an existing inconsistency. If a web password change is a response to a compromised password, bump `token_version` there too or document the accepted risk.
3. Low: the middleware allow list uses substring matching. See 2.8.
4. Low: schema and docs expose endpoint inventory to flagged users. See 2.4.
5. Low: the permission's `message` and `code` are class attributes, while the raised `AtlasError` uses the same code. The API response code is `PASSWORD_CHANGE_REQUIRED`, as required.

## 3. My Trips review

### 3.1 Grouping and status pre-filter

`my_bookings` in `apps/bookings/views.py`:

- Reads `status` from the query string.
- Resets it to empty if it is not one of `BookingStatus.choices`.
- Filters the customer's bookings before grouping.
- Groups the filtered bookings into `upcoming`, `pending`, `completed` and `cancelled`.

Status sets:

- `upcoming`: `CONFIRMED` or `IN_PROGRESS`, with a trip date on or after today.
- `pending`: `DRAFT`, `PENDING_PAYMENT` or `PAYMENT_RECEIVED_UNFULFILLED`.
- `completed`: `COMPLETED` or `CHECKED_OUT`.
- `cancelled`: `CANCELLED`, `EXPIRED` or `REFUNDED`.

Grouping and filtering work together because the filter is applied to the base queryset first. An invalid status is ignored, so the page still renders.

### 3.2 Independent pagination

- Each group has its own `Paginator` with 10 items.
- Query parameters are `upcoming_page`, `pending_page`, `completed_page` and `cancelled_page`.
- The template preserves the other groups' current page numbers in each pagination link.
- `Paginator.get_page` handles missing, invalid and out-of-range values safely.
- Empty groups receive an empty page 1. Their pagination block is hidden because `num_pages` is 1.

### 3.3 Legacy `?page=`

- The first non-empty group is identified before pagination.
- If `page` is supplied and the current group is that first non-empty group, the legacy value is used.
- If there are no bookings, an empty page 1 is used.
- Invalid legacy page values are handled by `Paginator.get_page`.

### 3.4 Empty groups and empty filtered results

- Empty groups are hidden in the template.
- If the customer has no bookings at all, `has_any_booking` is false and the template shows the no-trips state with discovery links.
- If the customer has bookings but the status filter matches none, every group is empty and no section is rendered. The page still returns 200. This is a UX gap: there is no "no trips match this status" message.
- If the customer has only bookings whose status is not in any group, those bookings do not appear. See 3.5.

### 3.5 Duplicate bookings

No booking can appear in more than one group because the four status sets are disjoint. The grouping is presentation only; cancellation and payment rules still come from the booking model and services.

### 3.6 Findings

1. Medium: `CHECKED_IN` and `NO_SHOW` are valid booking statuses but are not included in any group. A booking with one of those statuses is absent from My Trips, even when filtering to that status. Map them to appropriate groups if customers need to see them.
2. Low: a status filter that matches no booking renders an empty page with no empty-state message.
3. Low: the page chip shows `group.bookings|length`, which is the current page size, not the total group size. This is acceptable for a paginated list but should be understood as page count.
4. Low: `has_any_booking` queries all of the customer's bookings, including statuses not shown. This is intentional for the no-trips state.

## 4. Regression and scope

### 4.1 Checks run in this review

- `python manage.py check`: no issues.
- `python manage.py makemigrations --check --dry-run`: no changes detected.
- Focused tests: `tests/test_customer_portal.py` and `tests/test_api_auth.py`: 52 passed.
- Full suite: 714 passed, 3 skipped in 382.35 seconds.
- `git diff --check`: no whitespace errors.

### 4.2 Scope

- No B2B, agency, KYC, reseller, SW-08 or SW-13 code was changed. The only B2B-adjacent edits are display labels.
- No booking, payment, pricing, cancellation or quote business rule was changed.
- No legal Terms/Privacy content or consent flow was changed.
- No production configuration or production data was changed.
- No migration was added or changed.
- The legal content blocker remains: approved Terms of Service and Privacy Policy text and URLs are still missing.

### 4.3 What was not rerun

- Browser QA was not rerun in this review. Earlier browser evidence exists in `qa_artifacts/b2c_portal/`. That evidence should not be committed.
- The Bengali catalogue comparison from the earlier change-control review was not rerun. This review relied on the existing report for that item.

## 5. Commit preparation

No file was staged during this review. No `.gitignore` change was made.

### 5.1 Proposed commit groups

Group 1 — Earlier B2C polish (optional, independent):

- `scripts/bn_travel.py`
- `templates/bookings/pay.html`
- `templates/core/home.html`
- `templates/quotes/request.html`

Group 2 — Customer portal core, including must-change-password API enforcement:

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

Group 4 — Tests:

- `tests/test_customer_portal.py`
- `tests/test_api_auth.py`

Group 5 — Selected B2C completion reports:

- `reports/B2C_COMPLETION/B2C_CUSTOMER_PORTAL_IMPLEMENTATION_REPORT.md`
- `reports/B2C_COMPLETION/B2C_CUSTOMER_PORTAL_BROWSER_QA.md`
- `reports/B2C_COMPLETION/B2C_CUSTOMER_PORTAL_REMAINING_GAPS.md`
- `reports/B2C_COMPLETION/B2C_FINAL_CHANGE_CONTROL_REVIEW.md`
- `reports/B2C_COMPLETION/B2C_OWNER_DECISION_AND_COMMIT_BOUNDARY.md`
- `reports/B2C_COMPLETION/B2C_FINAL_PRE_COMMIT_REVIEW.md`

### 5.2 Files to exclude from staging

- `qa_artifacts/` and all files under it.
- `dump.rdb`.
- `DELIVERY/` and all files under it.
- `logs/` (already ignored).
- `.venv/` and other virtual environments (already ignored).
- `__pycache__/` (already ignored).
- `reports/MASTER_COMPLETION_AUDIT/`.
- `reports/PHASE03B_CMS/`.
- `reports/PHASE03D_SEO_CONTENT/`.
- `ATLAS_TRAVEL.zip` and any other root-level archive not intended for source control.

### 5.3 Reports to track

Track the B2C completion reports in Group 5. They are project records for this delivery. Do not track the master audit or phase 03B/03D reports with this change set because they belong to other phases.

Before publishing, correct the wrong screenshot label in `B2C_CUSTOMER_PORTAL_BROWSER_QA.md`. The report labels `qa_artifacts/b2c_portal/dashboard_en_desktop.png` as signup/verification evidence, but the image is a dashboard screenshot.

### 5.4 QA artifacts and database dumps

Keep these local only. They are point-in-time evidence and runtime data, not source:

- `qa_artifacts/`
- `dump.rdb`
- `DELIVERY/`

### 5.5 `.gitignore` change

`.gitignore` does not currently ignore `qa_artifacts/`, `dump.rdb` or `DELIVERY/`. A narrowly scoped change is recommended if the owner wants protection against accidental staging:

```
qa_artifacts/
dump.rdb
DELIVERY/
```

This review did not edit `.gitignore`.

### 5.6 Proposed commit messages

Group 1:

`B2C polish: pay label, hero heading, quote date prefill and Bengali strings`

Group 2:

`B2C customer portal: dashboard, My Trips, enquiries, settings and must-change-password API policy`

Group 3:

`B2C shared navigation and Bengali labels`

Group 4:

`Tests: customer portal and API authentication policy`

Group 5:

`Docs: B2C customer portal completion reports`

### 5.7 Dependencies between groups

- Group 2 depends on none of the other groups.
- Group 3 can be committed after Group 2 because it links to portal pages, but it does not depend on Group 1.
- Group 4 depends on Groups 2 and 3 because the tests exercise their code and templates.
- Group 5 depends on Groups 2 to 4 because the reports describe that work.
- Group 1 is independent. It can be committed first or combined with Group 2. If it is excluded, the portal still works.
- The API security changes are in the same files as portal core changes, such as `apps/accounts/middleware.py`, `apps/core/apps.py` and `atlas/settings.py`. They should not be split into a separate commit unless partial file staging is used. Partial staging is not recommended here.
- `locale/bn/LC_MESSAGES/django.mo` must be committed with `django.po` because it is the compiled catalogue.
- `scripts/bn_system.py` must be committed with the locale files because it supplies keys used by the templates.

## 6. Owner decisions still required

1. Approve or reject the commit groups and messages above.
2. Decide whether to include Group 1 or handle it separately.
3. Decide whether to add the narrowly scoped `.gitignore` entries.
4. Decide whether the schema/docs allow list should remain.
5. Decide whether password reset and web password change should also clear `must_change_password` and bump `token_version`.
6. Provide approved Terms of Service and Privacy Policy text and URLs.
7. Confirm whether `CHECKED_IN` and `NO_SHOW` bookings should appear in My Trips.

No staging or commit was performed. HEAD remains `c486bdb`.
