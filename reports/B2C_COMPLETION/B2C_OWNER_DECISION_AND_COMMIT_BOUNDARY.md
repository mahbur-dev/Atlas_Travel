# B2C Customer Portal — Owner Decision Preparation and Commit Boundary

Date: 10 December 2026
Type: read-only investigation. No source file, `.gitignore`, index or data was changed.
Baseline: HEAD `c486bdb` (`c486bdb846b3b9d16e2acfc1ec5185b138a8da36`), branch
`freebuff/ece2a8e4f2c60ec51861a15a`, 24 tracked files modified, working tree
unchanged by this investigation.

This report answers four owner-decision questions. It does not repeat the full
change-control audit; see `B2C_FINAL_CHANGE_CONTROL_REVIEW.md` for that.

## 1. My Trips compatibility

### 1.1 How the old implementation worked

- View: `apps/bookings/views.py::my_bookings` (HEAD version).
- Queryset: `Booking.objects.filter(customer=request.user)` ordered by
  `-created_at`, with `select_related("hotel", "package_version__package")`.
- Filter: `status = request.GET.get("status", "").strip()`. If the value was in
  `BookingStatus.values`, the queryset was filtered to that status. Any other
  value (including empty) returned all bookings.
- Pagination: `Paginator(bookings, 10)`; page from `request.GET.get("page")`.
  Context keys: `page_obj`, `bookings` (the page's `object_list`), `status`,
  `statuses` (`BookingStatus.choices`).
- Template `templates/bookings/my_bookings.html` (HEAD version):
  - Title "My bookings".
  - A `GET` form with a status `<select>` that auto-submits.
  - A card per booking showing reference, product, destination, status chip,
    price.
  - `{% include "partials/pagination.html" %}` rendering `?page=` links.

So the old behaviour was a single flat list, filterable by one booking status
and paginated at 10 items per page.

### 1.2 What the new grouped implementation changed

- View: same function, rewritten. No `?status=` handling and no `Paginator`.
  All of the customer's bookings are loaded once (ordered `-created_at`,
  with extra prefetches), then split in Python into four groups:
  - `upcoming`: status in {CONFIRMED, IN_PROGRESS} and trip date >= today,
    sorted by trip date ascending.
  - `pending`: status in {DRAFT, PENDING_PAYMENT, PAYMENT_RECEIVED_UNFULFILLED}.
  - `completed`: status in {COMPLETED, CHECKED_OUT}.
  - `cancelled`: status in {CANCELLED, EXPIRED, REFUNDED}.
- Each booking gets `customer_next_action` and `customer_destination`
  (presentation only; rules unchanged).
- Rendered under `_customer_timezone(request.user)` so dates use the customer's
  preferred timezone only during render.
- Context keys: `groups`, `total`, `has_any_booking`. Empty groups are hidden in
  the template.
- Template: grouped sections with counts, status and payment chips, next-action
  button, "No trips yet" empty state, "Find a trip" call to action. No status
  dropdown and no pagination controls.

### 1.3 Can grouping coexist with filtering and pagination?

Partial. The three features conflict in different ways:

- Grouping vs. pagination: groups are computed in Python over the full
  queryset. Paginating the flattened list would cut a group across page
  boundaries and break the "one section per stage" layout. Paginating inside each
  group would need one paginator per group and many query/URL parameters.
- Grouping vs. status filter: the groups are themselves status buckets. A
  `?status=CONFIRMED` filter would collapse the page to the "Upcoming" group
  (plus nothing else), which removes the value of grouping.
- Grouping vs. `?status=` as a pre-filter: this works. Apply the filter to the
  base queryset first, then group the smaller result. Old bookmarks keep working
  and still narrow the list. This is the only low-cost combination.

So: grouping + a status pre-filter can coexist; grouping + pagination cannot
coexist cleanly without redesigning the page.

### 1.4 Affected workflows and URL compatibility

- Old bookmarks and links of the form
  `/en/booking/my/?status=CONFIRMED&page=2` still load with HTTP 200. Django
  ignores unknown query parameters; no error is raised.
- The status filter is silently ignored: a user who expected "only confirmed"
  now sees all trips grouped. The confirmed ones still appear, but under
  "Upcoming", mixed with in-progress trips.
- The page parameter is silently ignored: all trips render on one page. For
  accounts with many bookings this is heavier than before (no 10-item cap).
- No API contract, model, or permission change. This is an HTML view only.
- The `/portal/` route (`portal:my_bookings`) points at the same view, so both
  URL namespaces are affected identically.
- Automated tests do not assert the old filter or pagination for bookings; the
  new tests assert grouping. So no test regression, but the behaviour change is
  real for users.

### 1.5 Recommended backward-compatible design

Recommendation: keep grouping as the primary UX (it is the approved scope) and
add a small compatibility shim rather than restoring the old page:

1. Accept `?status=` as an optional pre-filter on the base queryset. If the
   value is a valid `BookingStatus`, filter before grouping; otherwise ignore it
   (no error). This restores the old narrowing behaviour for bookmarks without
   changing the grouped layout.
2. Do not restore `?page=` pagination on the grouped view. Instead, if a
   customer has more than a threshold (for example 50) bookings, show a
   "show all / load more" control, or keep the flat paginated view as a separate
   optional URL (for example `?view=list`) for power users. Do not paginate the
   grouped page itself.
3. Keep `statuses` in context only if the filter shim is implemented, so the
   old template's dropdown can be reused; otherwise drop it.
4. Document in the report and changelog that `?page=` on My Trips is no longer
   supported and that the page now groups all trips.

This keeps the approved grouping, avoids a hard break for old links, and does
not reintroduce the status-bucket conflict.

Owner decision needed: accept the breaking change as documented, or approve the
compatibility shim above.

## 2. Logout API token revocation

### 2.1 Which tokens are revoked on web logout

- Web logout is `apps/accounts/views.py::AtlasLogoutView.post`. It calls
  `revoke_tokens(request.user)` when the user is authenticated, then delegates
  to Django's `LogoutView` (session logout).
- `revoke_tokens` in `apps/core/tokens.py` increments `User.token_version` by
  one for that user's row and refreshes the in-memory value.
- Every API token (access and refresh) carries `ver` = the user's
  `token_version` at issue time. `claims_match_user` rejects any token whose
  `ver` no longer matches. So the bump invalidates all access and refresh
  tokens issued before the logout.
- It also breaks the stored refresh-token slot: `api_refresh_jti` is not
  cleared, but the version mismatch rejects refresh attempts first, so the slot
  is effectively dead.

### 2.2 Scope: current customer or other sessions/devices too

- The bump is keyed on `user.pk`, so it affects every token issued to that user,
  across every device and session, not just the browser that signed out.
- It does not affect any other user.
- The web session itself is ended separately by Django's logout; the token bump
  is an additional, account-wide effect.

### 2.3 Existing frontend or external API workflows that depend on those tokens

- The same `revoke_tokens` call is already used by the API logout endpoint
  (`apps/accounts/api_views.py::LogoutAPIView`), which is documented as
  "Revoke every token for this account" and returns 204. So the API contract
  already treats logout as account-wide revocation.
- Password reset confirmation (`PasswordResetConfirmAPIView`) also bumps
  `token_version`, so a password reset already invalidates all tokens. Logout now
  matches that precedent.
- Password change through the web (`AtlasPasswordChangeView`) does not call
  `revoke_tokens`; only the flag is cleared. So a password change on the web
  leaves API tokens valid. This is an existing inconsistency worth noting but
  not part of this change.
- No external client in the repo depends on tokens surviving a web logout; the
  API tests assert revocation on API logout.

### 2.4 Security and compatibility implications

Security:
- Positive: a shared or stolen device's tokens die when the legitimate user
  signs out on any device. Reduces the window for token reuse after logout.
- Consistent with the API logout and password-reset behaviour.

Compatibility:
- A user signed in on a mobile app and a browser: signing out on the browser
  kills the mobile app's tokens too. The app must sign in again.
- There is no per-device token identity in this design (tokens are stateless and
  carry only `uid`, `role`, `agency_id`, `ver`). Revoking one device without
  affecting others is not possible without adding a device/session dimension.
- Access tokens remain valid until their TTL only if the version is not bumped;
  after the bump they fail immediately on the next `claims_match_user` check.

### 2.5 Recommendation

Keep it enabled. Reasons:

- It matches the existing API logout contract and the password-reset behaviour,
  so it is not a new semantic, only a new trigger (web logout).
- It improves security on shared devices, which matters for a B2C travel portal.
- The cost (re-sign-in on other devices) is the same cost the API logout
  already imposes and is documented.

If the owner wants softer behaviour, the alternative is to revoke only the
refresh-token slot (`api_refresh_jti`) and leave access tokens to expire by TTL.
That requires a new code path and weakens security; not recommended without a
product reason. Record the owner's confirmation either way.

## 3. Must-change-password API exemption

### 3.1 Why `/api/` is exempt

- `apps/accounts/middleware.py::MustChangePasswordMiddleware` checks
  `request.path_info` for exempt fragments. `/api/` is in `EXEMPT_FRAGMENTS`.
- Reason evident from the code: the middleware redirects any non-exempt page to
  `accounts:password_change`. A browser redirect on an API request would return
  an HTML 302 instead of a JSON error, breaking API clients. Exempting `/api/`
  avoids that.
- There is no API password-change endpoint in `apps/accounts/api_urls.py` (only
  register, login, logout, refresh, verify-email, password reset request and
  confirm, and `me/`). So a flagged API user has no in-band way to clear the
  flag; the exemption is also an escape hatch that keeps them working.

### 3.2 Which API endpoints are accessible while `must_change_password=True`

All of them. The exemption is a substring match on `/api/`, so every route under
`/api/v1/` is reachable, including:

- Authentication: register, login, logout, token refresh, email verify,
  password reset request/confirm.
- Account: `me/` (profile read and update).
- Catalogue: destinations, packages, hotels, search autocomplete.
- Commerce: booking creation (`hotel-bookings/`), booking collection
  (`me/bookings/`), booking payments, refunds, quote requests, quote accept/
  decline.
- Agency (B2B): `partner/` routes.
- Notifications, inventory, webhooks, schema/docs (non-prod).

In short, a flagged user (customer or staff) can still create bookings, pay,
request refunds, manage agencies and update their profile through the API. The
web guard does not apply.

### 3.3 Can authenticated customer or staff APIs expose protected operations?

Yes. Specifically:

- A customer flagged `must_change_password` can still call `me/` PATCH to update
  profile fields, create hotel bookings, initiate payments, request refunds, and
  accept quotes via the API.
- A staff user flagged the same way can still use every staff-gated API route
  (agency partner, inventory, etc.) because the middleware never runs for `/api/`.
- The flag is only ever set by staff (admin field; no self-service setter), so
  exposure requires a staff-initiated flag. But once set, the API path bypasses
  the intended forced change.
- The API authentication layer (`AtlasTokenAuthentication`, `claims_match_user`)
  does not check `must_change_password` either, so a bearer token for a flagged
  user is fully usable.

### 3.4 Is the exemption necessary for any legitimate workflow?

- For token refresh and logout: yes, a flagged user must be able to refresh or
  revoke tokens, otherwise they are locked out of the API with no recovery
  except password reset.
- For password reset confirm: yes, that is how a flagged user (or support)
  clears the flag via e-mail.
- For everything else: no. The exemption is broader than these three needs.
  The redirect problem is real, but the answer is to return a JSON error, not to
  open all endpoints.

### 3.5 Safe alternative (without weakening security)

Recommended replacement for the broad `/api/` exemption:

1. Keep `/api/` exempt from the *redirect* (no HTML 302 on API routes).
2. Add a DRF permission or middleware check that, when
   `user.must_change_password` is true, allows only:
   - `POST /api/v1/auth/token/refresh/`
   - `POST /api/v1/auth/logout/`
   - `POST /api/v1/auth/password/reset/` and `.../confirm/`
   - `GET /api/v1/auth/...` health/schema routes
   and returns `403` with a machine-readable code (for example
   `PASSWORD_CHANGE_REQUIRED`) for all other routes.
3. Add an API password-change endpoint (for example
   `POST /api/v1/auth/password/change/` requiring the current password) so a
   flagged user can clear the flag in-band without a reset e-mail. This mirrors
   `AtlasPasswordChangeView` and reuses `AtlasPasswordChangeForm` logic.
4. Clear `must_change_password` in that endpoint, bumping `token_version` so old
   tokens die after the change (consistent with password reset).

This keeps API clients working, removes the bypass, and gives flagged users a
path to comply. It requires owner approval because it adds an endpoint and
changes API behaviour.

Owner decision needed: accept the broad exemption as documented, or approve the
scoped alternative above.

## 4. Exact commit boundary

### 4.1 The 24 modified tracked files

Earlier B2C polish (4 files):

1. `scripts/bn_travel.py` — 3 Bengali entries: "Prices held until", quote
   request received message, cancellation penalty/refund message.
2. `templates/bookings/pay.html` — "Prices held until" for package bookings
   instead of "Rooms held until".
3. `templates/core/home.html` — adds a real `<h1>` to the hero.
4. `templates/quotes/request.html` — prefills travel/return dates from a
   selected departure.

Customer portal core (13 files):

5. `apps/accounts/forms.py` — `AccountSettingsForm`, `AtlasPasswordChangeForm`,
   generic duplicate-e-mail message, translated labels.
6. `apps/accounts/middleware.py` — `MustChangePasswordMiddleware`.
7. `apps/accounts/urls.py` — settings, password change, custom logout routes.
8. `apps/accounts/views.py` — `next` preservation, settings view, password
   change, token-revoking logout, `_safe_next`.
9. `apps/bookings/views.py` — grouped My Trips, translated cancellation
   message, `reverse` import.
10. `apps/core/tokens.py` — resolve the real user model in `revoke_tokens()`.
11. `apps/core/views.py` — real dashboard, timezone context manager.
12. `apps/quotes/views.py` — enquiry rows and pagination, departure prefill,
    translated message.
13. `atlas/settings.py` — register `MustChangePasswordMiddleware`.
14. `templates/auth/account_settings.html` — new (untracked) settings page.
15. `templates/auth/password_change.html` — new (untracked) password page.
16. `templates/core/dashboard.html` — new (untracked) dashboard page.
17. `templates/bookings/my_bookings.html` — grouped My Trips UI.
18. `templates/quotes/my_quotes.html` — enquiry table and pagination.

Shared navigation and translation changes (5 files):

19. `templates/base.html` — customer navigation and footer links; staff/agency
    branch untouched.
20. `templates/auth/login.html` — signup link carries `next`.
21. `templates/auth/profile.html` — role label filter.
22. `templates/auth/signup.html` — hidden `next` field.
23. `templates/bookings/detail.html` — display filters for status, payment,
    document and history; breadcrumb still says "My bookings".
24. `templates/notifications/preferences.html` — human channel/event labels.

Translation catalogues (2 files, counted inside the 24):

25. `locale/bn/LC_MESSAGES/django.po` — 6 obsolete removed, 105 added,
    0 translations changed.
26. `locale/bn/LC_MESSAGES/django.mo` — compiled catalogue.

Tests (1 untracked file):

27. `tests/test_customer_portal.py` — 36 portal tests.

Note: the count above is 24 modified tracked files plus 3 new source/template
files and 1 new test file that are untracked. The 24 tracked files are exactly
the list from `git status` (24 modified). The grouping puts 4 + 13 (9 tracked
portal files + 4 new template/test files counted separately) + 6 + 2 = 24
tracked files; the new untracked files are listed under section 4.2.

Correction of the grouping count for the 24 tracked files only:

- Earlier B2C polish: 4 (`scripts/bn_travel.py`, `templates/bookings/pay.html`,
  `templates/core/home.html`, `templates/quotes/request.html`).
- Customer portal core (tracked): 9 (`apps/accounts/forms.py`,
  `apps/accounts/middleware.py`, `apps/accounts/urls.py`,
  `apps/accounts/views.py`, `apps/bookings/views.py`, `apps/core/tokens.py`,
  `apps/core/views.py`, `apps/quotes/views.py`, `atlas/settings.py`) plus the
  templates `templates/bookings/my_bookings.html` and
  `templates/quotes/my_quotes.html` (2) = 11.
- Shared navigation/translation (tracked): 6 (`templates/base.html`,
  `templates/auth/login.html`, `templates/auth/profile.html`,
  `templates/auth/signup.html`, `templates/bookings/detail.html`,
  `templates/notifications/preferences.html`) plus `scripts/bn_system.py` and the
  two locale files (`locale/bn/LC_MESSAGES/django.po`,
  `locale/bn/LC_MESSAGES/django.mo`) = 9.
- Total: 4 + 11 + 9 = 24. Tests are untracked.

### 4.2 New untracked source, template and test files

Necessary for the portal and should be tracked:

- `apps/core/templatetags/__init__.py`
- `apps/core/templatetags/atlas_labels.py`
- `templates/core/dashboard.html`
- `templates/auth/account_settings.html`
- `templates/auth/password_change.html`
- `tests/test_customer_portal.py`

### 4.3 Untracked files and directories

`qa_artifacts/` (about 11 MB of screenshots, including `b2c_portal/` with 40
screenshots):
- Recommendation: keep local only. They are point-in-time browser evidence, not
  source. Add `qa_artifacts/` to `.gitignore` (or at least `qa_artifacts/**/*.png`
  and the `b2c_portal/` directory). Do not commit. The report references them
  by path; the report itself is the durable record.

`dump.rdb` (Redis dump):
- Recommendation: keep local only / delete. It is runtime data, not source. Add
  `dump.rdb` to `.gitignore`. Do not commit.

`reports/` (mixed tracked and untracked):
- The `reports/` directory is already a tracked project deliverable area: 36
  report files are tracked from earlier phases. So do not ignore the whole
  `reports/` directory.
- Recommendation for the new untracked reports:
  - Track the B2C portal deliverables that are intended project records:
    - `reports/B2C_COMPLETION/B2C_CUSTOMER_PORTAL_IMPLEMENTATION_REPORT.md`
    - `reports/B2C_COMPLETION/B2C_CUSTOMER_PORTAL_BROWSER_QA.md`
    - `reports/B2C_COMPLETION/B2C_CUSTOMER_PORTAL_REMAINING_GAPS.md`
    - `reports/B2C_COMPLETION/B2C_FINAL_CHANGE_CONTROL_REVIEW.md`
    - `reports/B2C_COMPLETION/B2C_OWNER_DECISION_AND_COMMIT_BOUNDARY.md` (this file)
    - Optionally `B2C_BROWSER_QA_REPORT.md`, `B2C_IMPLEMENTATION_REPORT.md`,
      `B2C_CUSTOMER_ACCOUNT_PORTAL_AUDIT.md`, `B2C_REMAINING_OWNER_INPUTS.md`
      if they are part of the same B2C delivery.
  - Keep local only (or track separately) the reports that belong to other
    phases and are not part of this change set:
    - `reports/MASTER_COMPLETION_AUDIT/`
    - `reports/PHASE03B_CMS/PHASE03B_FINAL_VERIFICATION_AND_PHASE03C_READINESS.md`
    - `reports/PHASE03D_SEO_CONTENT/*` (5 files)
  - Do not commit delivery archives. `DELIVERY/` contains zip archives and
    checksums; the `.gitignore` already ignores `atlas-*.zip` and
    `atlas-*.sha256` but not the `DELIVERY/` names. Add `DELIVERY/` to
    `.gitignore` or keep them out of the commit. The existing tracked
    `DELIVERY/*.zip` files are from prior phases; do not add the new ones.

`DELIVERY/`:
- Recommendation: keep local only. Add `DELIVERY/` to `.gitignore` for the new
  archives, or stage nothing from it. Do not run `git add -A`.

### 4.4 Earlier B2C polish: commit together or separately

The four files contain small, correct, earlier B2C polish that is not new
portal logic:

- `scripts/bn_travel.py`: 3 Bengali strings needed by the pay page and the
  quote request page.
- `templates/bookings/pay.html`: "Prices held until" label for packages.
- `templates/core/home.html`: accessibility `<h1>`.
- `templates/quotes/request.html`: departure date prefill (used by the portal
  enquiry journey).

Options:

- A) Commit them together with the portal under one message such as
  "B2C customer portal plus earlier B2C polish". Simpler, one review boundary.
  Cost: the commit mixes two batches of work, which makes later blame/revert
  harder.
- B) Commit them separately first (or as a separate commit) with a message such
  as "B2C polish: pay label, hero heading, quote date prefill, Bengali
  strings", then commit the portal on top. Cleaner history and easier revert.

Recommendation: option B. Commit the four polish files separately (or exclude
them from this commit and handle them in the next polish commit). They are
independent of the portal and do not depend on any portal code; the portal does
not depend on them except that `templates/quotes/request.html` prefill is used
by the enquiry journey. Excluding them would not break the portal. If the owner
prefers one commit, option A is acceptable and is the lower-friction choice.

### 4.5 Proposed commit groups (if authorized)

Group 1 — Earlier B2C polish (optional, separate commit):
- `scripts/bn_travel.py`
- `templates/bookings/pay.html`
- `templates/core/home.html`
- `templates/quotes/request.html`

Group 2 — Customer portal core:
- `apps/accounts/forms.py`
- `apps/accounts/middleware.py`
- `apps/accounts/urls.py`
- `apps/accounts/views.py`
- `apps/bookings/views.py`
- `apps/core/tokens.py`
- `apps/core/views.py`
- `apps/quotes/views.py`
- `atlas/settings.py`
- `templates/bookings/my_bookings.html`
- `templates/quotes/my_quotes.html`
- `apps/core/templatetags/__init__.py`
- `apps/core/templatetags/atlas_labels.py`
- `templates/core/dashboard.html`
- `templates/auth/account_settings.html`
- `templates/auth/password_change.html`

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

Group 5 — Reports (if approved as deliverables):
- `reports/B2C_COMPLETION/*` (selected files above).

Staging rule: stage each file by explicit path. Do not use `git add -A` or
`git add .`. Exclude `qa_artifacts/`, `dump.rdb`, `DELIVERY/` and any
unwanted report files from staging.

## 5. Decisions requiring owner approval

1. Commit boundary: include or exclude the four earlier B2C polish files
   (Group 1). Recommendation: separate commit (option B).
2. My Trips compatibility: accept the breaking change (no filter/pagination) or
   approve the compatibility shim (status pre-filter only). Recommendation:
   approve the shim for `?status=`; keep no pagination.
3. Logout API token revocation: keep account-wide revocation on web logout, or
   soften to refresh-slot only. Recommendation: keep enabled.
4. `must_change_password` API exemption: accept the broad `/api/` exemption, or
   approve the scoped alternative (JSON 403 on non-allow-listed routes plus a
   new API password-change endpoint). Recommendation: approve the scoped
   alternative; it closes a real bypass.
5. Commit hygiene: which of `qa_artifacts/`, `dump.rdb`, `DELIVERY/` and the
   new report files are tracked or ignored. Recommendation: ignore the first
   three; track the B2C completion reports listed in 4.3.
6. Legal content: approved Terms of Service and Privacy Policy text and final
   URLs are still missing. The signup consent checkbox still has no approved
   destination. No legal text was invented. This is an owner-input blocker, not
   a code decision.
7. Optional cleanups (low priority): stale `"Welcome back, {{ name }}"` key in
   `scripts/bn_system.py`; unused `past_trips`/`pending_bookings` in
   `apps/core/views.py`; breadcrumb "My bookings" vs "My Trips" in
   `templates/bookings/detail.html`; web password change does not call
   `revoke_tokens()` while API logout does.

## 6. Recommended decisions

- Commit the portal in three groups (core, navigation/translations, tests) and
  handle the four polish files as a separate commit or exclude them.
- Keep logout token revocation enabled.
- Replace the broad `/api/` exemption with the scoped alternative (owner
  approval required before implementation).
- Add `?status=` pre-filter compatibility to My Trips; do not restore
  pagination on the grouped page.
- Ignore `qa_artifacts/`, `dump.rdb` and `DELIVERY/`; track the B2C completion
  reports; do not ignore the whole `reports/` directory.
- Fix the screenshot label in `B2C_CUSTOMER_PORTAL_BROWSER_QA.md` before
  publishing.
- Keep legal content as a blocker; do not publish placeholder text.

## 7. Remaining blockers

- Owner approval for items 1 to 5 above.
- Approved Terms of Service and Privacy Policy content and URLs (owner input).
- Production verification: database, hostnames, TLS, deploy, real e-mail
  delivery, real payment provider, production data volumes.
- No commit, push, merge or deploy has been made. HEAD remains `c486bdb`.
  Stop and wait for owner approval.