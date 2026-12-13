# Atlas — B2C Customer Account Portal Audit

**Date:** 2026-12-09
**Mode:** read-only. No source, template, translation, model, migration, database, dependency or B2B change. No commit, push or deploy.
**Git HEAD:** `c486bdb846b3b9d16e2acfc1ec5185b138a8da36`
**Working tree:** the eight B2C files changed in the previous phase are still modified; this audit changed nothing.
**Method:** code trace of every route, view, form, service, middleware and template; inspection of the test suite; live read-only browser checks with two customer accounts on the local build.

---

## 1. Summary

The account system is real and mostly well built. Signup, login, logout, e-mail verification, password reset, profile editing, booking list, booking detail, cancellation, quote list/detail and notification preferences all work and enforce ownership. I confirmed with a live test that a second customer gets 404 on another customer's booking and payment page, and is redirected with an error from another customer's quote.

It is **not** a complete customer portal. There is no customer dashboard, no change-password screen, no account-settings page, no e-mail change, no account deletion, and no navigation to My Quotes or Notification Preferences. My Trips is a booking list only. Signup drops the intended destination. Three profile fields are stored but never used.

---

## 2. Feature-by-feature findings

### 2.1 Customer signup — IMPLEMENTED

| Item | Detail |
|---|---|
| URL / route | `/en/accounts/signup/` · `accounts:signup` (also `/bn/...`) |
| View | `apps/accounts/views.py::signup` |
| Form | `apps/accounts/forms.py::SignupForm` |
| Service | `apps/accounts/services.py::issue_email_verification` |
| Template | `templates/auth/signup.html` |
| Auth required | No; an authenticated user is redirected to `core:dashboard` |
| Ownership | Creates only the caller's own account; role is forced to `CUSTOMER`; `agree_terms` required |
| EN / BN | Both; Bengali labels confirmed live ("আপনার অ্যাকাউন্ট তৈরি করুন") |
| Tests | `tests/test_security.py::test_signup_sends_a_verification_email`; API equivalent in `tests/test_api_auth.py::test_registration_creates_a_customer_and_never_accepts_a_role` |
| Browser evidence | `qa_artifacts/b2c/signup_form.png`, `signup_after.png` |

Defects:
- **`next` is ignored.** The login page links to signup without `next`, and the signup view always redirects to `core:dashboard`. A visitor who starts from a package page and creates an account lands on My Bookings, not back on the package.
- Duplicate e-mail returns "An account with this email already exists", which confirms whether an address is registered. Login is deliberately generic; signup is not.
- The consent checkbox refers to terms of service and a privacy policy that do not exist.
- The form shows two "Language" labels (header language selector and the `locale` field).
- The chosen `locale` is saved but does not change the interface language (see 2.11).

### 2.2 Customer login — IMPLEMENTED

| Item | Detail |
|---|---|
| URL / route | `/en/accounts/login/` · `accounts:login` |
| View | `apps/accounts/views.py::AtlasLoginView` |
| Form | `apps/accounts/forms.py::AtlasAuthenticationForm`; backend `apps/accounts/backends.py::EmailBackend` |
| Template | `templates/auth/login.html` |
| Auth required | No; authenticated users are redirected |
| Ownership | N/A |
| EN / BN | Both; Bengali confirmed live ("আবার স্বাগতম") |
| Tests | `tests/test_security.py` (lockout, IP throttle, hash upgrade, forwarded-for); `tests/test_api_auth.py` (token login, generic failure, rate limit) |
| Browser evidence | `qa_artifacts/b2c/mobile390__en_accounts_login_.png` |

Verified live: `?next=/en/packages/coxs-bazar-long-weekend/` is honoured after login. `_safe_next` rejects external hosts and requires HTTPS when the request is secure. Session fixation is handled by Django's `login()`; the session expiry is set per role.

Defects: none found in the login path itself. The "Keep me signed in" checkbox is rendered disabled, so it is decorative.

### 2.3 Logout — IMPLEMENTED

| Item | Detail |
|---|---|
| URL / route | `/en/accounts/logout/` · `accounts:logout` |
| View | `django.contrib.auth.views.LogoutView`, `next_page="core:home"` |
| Template | None (redirect) |
| Auth required | Session-based; POST only (Django 5 rejects GET with 405) |
| Ownership | N/A |
| EN / BN | N/A |
| Tests | API logout/revocation in `tests/test_api_auth.py::test_logout_revokes_every_issued_token`; no web logout test |
| Browser evidence | Used in QA to switch accounts; works |

Defect: web logout does not revoke API refresh tokens. `token_version` exists on the user and is used by the API, but the web logout path does not bump it. A stolen refresh token survives a web sign-out. This is a security gap, not a B2C display issue.

### 2.4 E-mail verification — IMPLEMENTED

| Item | Detail |
|---|---|
| URL / route | `/en/accounts/verify-email/<token>/` · `accounts:verify_email`; resend `/en/accounts/verify-email/resend/` · `accounts:resend_verification` |
| View | `apps/accounts/views.py::verify_email`, `resend_verification` |
| Service | `apps/accounts/services.py::issue_email_verification`, `verify_email_token`, `assert_email_verified` |
| Template | `templates/auth/profile.html` (resend button); e-mail body is built in the service |
| Auth required | Verification link: no. Resend: yes, POST only |
| Ownership | Token is bound to one user, single use, 48 h TTL (`EMAIL_VERIFICATION_TTL_HOURS`) |
| EN / BN | Page messages translated; the verification e-mail body is English only |
| Tests | `tests/test_security.py::test_verification_token_is_single_use_and_marks_the_user`, `test_expired_verification_token_is_refused`, `test_unverified_user_cannot_book`; `tests/test_api_auth.py::test_email_verification_token_is_single_use` |
| Browser evidence | Verified live: link → "Your email address is verified. You can book now." |

Enforcement is real: `assert_email_verified` is called in the package, hotel and quote-conversion booking services. The verification link is generated from `ATLAS_SITE_URL`, which defaults to `http://localhost:8000`.

Defect: the e-mail body is not translated for Bengali users, and the link host depends on `ATLAS_SITE_URL`.

### 2.5 Password reset — IMPLEMENTED (web + API), UNTESTED

| Item | Detail |
|---|---|
| URL / route | `/en/accounts/password/reset/` · `accounts:password_reset`; `/sent/` · `password_reset_done`; `/<uidb64>/<token>/` · `password_reset_confirm`; `/complete/` · `password_reset_complete` |
| View | `AtlasPasswordResetView`, `AtlasPasswordResetDoneView`, `AtlasPasswordResetConfirmView`, `AtlasPasswordResetCompleteView` in `apps/accounts/views.py` |
| Form | `AtlasPasswordResetForm`, `AtlasSetPasswordForm` in `apps/accounts/forms.py` |
| Template | `templates/auth/password_reset*.html`, `password_reset_email.txt`, `password_reset_subject.txt` |
| Auth required | No |
| Ownership | Token is user-bound; Django's default token generator; 30 min timeout (`PASSWORD_RESET_TIMEOUT`) |
| EN / BN | Templates translated; e-mail uses `{% trans %}` and follows the request language, not the user's saved locale |
| Tests | **None.** No test references the reset URL, the e-mail, the token or the confirm step |
| Browser evidence | `/en/accounts/password/reset/` and `/bn/accounts/password/reset/` render correctly ("Reset your password" / "আপনার পাসওয়ার্ড রিসেট করুন") |

API equivalents exist at `/api/v1/auth/password/reset/` and `/api/v1/auth/password/reset/confirm/`, also without tests.

### 2.6 Change password — MISSING

There is no change-password route, view, form or template for a signed-in customer. `grep` finds `PasswordChangeView` nowhere; the only password change is the admin form and the reset flow. A customer who knows their password cannot change it without signing out and using "Forgot password?". The profile page has no password section.

### 2.7 Customer dashboard — MISSING (redirect only)

| Item | Detail |
|---|---|
| URL / route | `/en/dashboard/` · `core:dashboard` |
| View | `apps/core/views.py::dashboard` |
| Behaviour | Staff → `core:staff_dashboard`; agency user → `agencies:dashboard`; everyone else → `bookings:my_bookings` |
| Template | None for customers |
| Tests | None |

There is no customer dashboard page. The URL is a router, not a dashboard. There is no "next trip", upcoming/past split, outstanding payment, enquiry summary or document shortcut.

### 2.8 My Trips — IMPLEMENTED AS A BOOKING LIST ONLY

| Item | Detail |
|---|---|
| URL / route | `/en/booking/my/` · `bookings:my_bookings`; duplicate `/en/portal/bookings/` · `portal:my_bookings` |
| View | `apps/bookings/views.py::my_bookings` |
| Template | `templates/bookings/my_bookings.html` |
| Auth required | `@login_required` |
| Ownership | `Booking.objects.filter(customer=request.user)`; no staff or agency rows leak into a customer list |
| EN / BN | Page translated; status labels and product-type labels are English (see 2.15) |
| Tests | **None** for the page or its scoping |
| Browser evidence | `qa_artifacts/b2c/journeyC_1_my_trips.png`, `booking_my.png`, `bn_bn_booking_my_.png` |

The page shows a status filter, a card per booking (reference, product, date, status, total) and pagination. It does **not** show: enquiries, upcoming vs past grouping, payment due, documents, traveller names, a link to profile or preferences, or a notification count. It is a booking list, not a portal.

### 2.9 My Bookings and booking details — IMPLEMENTED

| Item | Detail |
|---|---|
| URL / route | Detail `/en/booking/<reference>/` · `bookings:detail`; pay `/pay/` · `bookings:pay`; cancel `/cancel/` · `bookings:cancel`; document `/documents/<id>/` · `bookings:document` |
| View | `apps/bookings/views.py::booking_detail`, `pay`, `cancel`, `download_document` |
| Service | `apps/bookings/services.py` (cancel, payment start), `apps/payments/services.py::start_payment` |
| Template | `templates/bookings/detail.html`, `pay.html` |
| Auth required | `@login_required` on all four |
| Ownership | `_can_view`: customer id match, agency membership, or staff; otherwise **404**. `pay` and `cancel` reuse `_can_view`; `download_document` checks the booking first, then the document belongs to that booking |
| EN / BN | Page translated; status, product type, document type and payment status labels are English |
| Tests | `tests/test_access.py::test_booking_detail_is_private`, `test_owner_can_open_the_booking`, `test_staff_can_open_any_booking`, `test_payment_page_is_private`, `test_anonymous_visitor_is_redirected_to_login`, `test_invoice_download_is_private`; `tests/test_api_bookings.py::test_booking_detail_hides_another_customers_booking` |
| Browser evidence | `journeyA_4_confirmation.png`, `journeyC_2_detail.png`, `booking_detail.png`, `bn_bn_booking_ATL-2026-186454_.png` |

**Live cross-account check (read-only):** signed in as a second customer, `GET /en/booking/ATL-2026-186454/` → **404**, `GET .../pay/` → **404**, no other customer's e-mail or amount appeared. Ownership is enforced.

### 2.10 ON_REQUEST My Enquiries — IMPLEMENTED BUT ORPHANED

| Item | Detail |
|---|---|
| URL / route | List `/en/quotes/mine/` · `quotes:my_quotes`; detail `/en/quotes/<reference>/` · `quotes:detail`; accept POST `/en/quotes/<reference>/accept/` · `quotes:accept`; new request `/en/quotes/request/` · `quotes:request` |
| View | `apps/quotes/views.py::my_quotes`, `quote_detail`, `accept`, `quote_request` |
| Service | `apps/quotes/services.py::create_request`, `accept_and_convert_quote` |
| Template | `templates/quotes/my_quotes.html`, `detail.html`, `request.html` |
| Auth required | List/detail/accept: login (detail redirects anonymous to login). Request: no login needed |
| Ownership | List filters `customer=request.user`; detail and accept compare `customer_id` and allow staff; otherwise redirect with "That quote does not belong to your account." |
| EN / BN | Pages translated; quote status labels are English |
| Tests | **None** for quote list, detail or ownership. Only `tests/test_access.py::test_quote_request_form_creates_a_request` covers creation |
| Browser evidence | `journeyB_3_quote_sent.png`, `bn_bn_quotes_mine_.png` |

**Live cross-account check:** signed in as a second customer, `GET /en/quotes/QT-202612-AFFDF9/` → redirected to `/en/quotes/mine/` with "That quote does not belong to your account." No data leaked.

Defects:
- **No navigation link to My Quotes anywhere.** `grep` finds no template reference to `quotes:my_quotes`. A customer can only reach their enquiries by typing the URL.
- The list paginates but the template does not render the pagination control, so enquiries after the tenth are unreachable.
- An anonymous quote request is created with `customer=None`; the customer can never retrieve it later, and there is no reference lookup.
- The accept success message is an English f-string (not translated).

### 2.11 Customer profile — IMPLEMENTED (partial)

| Item | Detail |
|---|---|
| URL / route | `/en/accounts/profile/` · `accounts:profile` |
| View | `apps/accounts/views.py::profile` |
| Form | `apps/accounts/forms.py::ProfileForm` |
| Template | `templates/auth/profile.html` |
| Auth required | `@login_required`; always edits `request.user`, so no id parameter exists to tamper with |
| Ownership | Inherent — the form instance is the session user |
| EN / BN | Page translated; role label ("Customer") is English |
| Tests | **None** for the profile page or form |
| Browser evidence | `qa_artifacts/b2c/profile_en.png`, `bn_bn_accounts_profile_.png` |

Editable: first name, last name, phone, locale, preferred currency. Read-only: e-mail, role, member since, verification state, MFA state.

Defects:
- **`locale`, `preferred_currency` and `timezone` are stored but never used.** `grep` finds no consumer outside the form, serializer and admin. Changing the language here does not change the interface; changing the currency does not change displayed prices.
- No e-mail change, no password change, no account deletion, no data export.
- No link to notification preferences or My Quotes.

### 2.12 Account settings — MISSING

There is no account-settings page. Settings are split across the profile page (personal data), the notification preferences page (orphaned) and the MFA pages. There is no single place for password, e-mail, language, currency, notifications, sessions or account closure.

### 2.13 Notification preferences — IMPLEMENTED BUT ORPHANED

| Item | Detail |
|---|---|
| URL / route | `/en/notifications/preferences/` · `notifications:preferences`; inbox `/en/notifications/inbox/` · `notifications:inbox`; mark read `/inbox/<pk>/read/` · `notifications:mark_read`; read all `/inbox/read-all/` · `notifications:mark_all_read` |
| View | `apps/notifications/views.py::preferences`, `inbox`, `mark_read`, `mark_all_read` |
| Service | `apps/notifications/services.py` (event handling, dispatch) |
| Template | `templates/notifications/preferences.html`, `inbox.html` |
| Auth required | `@login_required` on all |
| Ownership | Preferences read/write filtered by `request.user`; `mark_read` uses `get_object_or_404(..., user=request.user)` |
| EN / BN | Headings translated; channel and event values are raw identifiers in both languages |
| Tests | `tests/test_notifications.py::test_notification_access_isolation`, `test_preference_disables_email`, `test_mark_read_api`, `test_templates_render_both_languages`; `tests/test_sw_remediation.py::test_saving_notification_preferences_confirms_the_save` |
| Browser evidence | `qa_artifacts/b2c/notification_prefs.png`, `bn_bn_notifications_preferences_.png` |

Defects:
- **No navigation link** to preferences or the inbox anywhere in `base.html`.
- The table shows `email / booking.created` instead of human labels.
- The inbox shows the raw `created_at` datetime and caps at 50 items with no pagination.
- No unread badge in the header.

### 2.14 Customer session and access control — IMPLEMENTED

| Control | Implementation | Evidence |
|---|---|---|
| Login required | `@login_required` on profile, bookings, quotes, notifications | Code trace; anonymous booking detail redirects to login |
| Booking ownership | `_can_view` → 404 | `tests/test_access.py`; live 404 |
| Payment ownership | `_can_view` in `pay`; API checks `booking.customer_id` | `tests/test_access.py`; live 404 |
| Document ownership | Booking check, then document belongs to booking | `test_invoice_download_is_private` |
| Quote ownership | `customer_id` comparison, staff exception | Live redirect with error |
| Notification ownership | Queryset and `get_object_or_404` scoped to user | `test_notification_access_isolation` |
| Profile ownership | No object id in the URL | Code trace |
| Session idle | Customer 30 days, staff 8 h (`apply_session_policy`) | `tests/test_session_and_guest.py` |
| Absolute cap | Staff 12 h; customers have no absolute cap (by design) | `test_staff_session_absolute_limit_logs_out` |
| MFA | Deny-by-default middleware for `requires_mfa` roles; customers unaffected | `tests/test_security.py` |
| CSRF | Django middleware; all state-changing forms use `{% csrf_token %}` | Code trace |
| API auth | Bearer tokens, refresh rotation, single use, revocation on logout | `tests/test_api_auth.py` |

Gaps:
- Web logout does not revoke API tokens (`token_version` is not bumped).
- `must_change_password` exists on the user model but nothing enforces it.
- No "sign out all devices" and no session list.
- No test for the web logout path.

### 2.15 English and Bengali presentation — PARTIAL

Translated and verified live: login, signup, password reset, profile, My Bookings, booking detail, quote pages, notification pages, cancellation and quote messages (fixed in the previous phase).

Not translated on Bengali pages:
- Booking status, payment status, product type, booking type, document type, quote status, role name. These are model `TextChoices` labels without `gettext`. Fixing them changes field `choices` and generates migrations across many apps.
- Notification channel and event identifiers.
- Verification and password-reset e-mail bodies (English only).
- Plural copy: "1 nights", "1 room(s)", "1 children".

---

## 3. Redirect behaviour

| Path | Result |
|---|---|
| Login with `?next=/en/packages/…` | Returns to the package page (verified live) |
| Login without `next` | `core:dashboard` → My Bookings |
| Login with an external `next` | Rejected by `url_has_allowed_host_and_scheme` |
| Signup from the login page | `next` is not carried; lands on My Bookings |
| Signup with `?next=…` | Ignored; lands on My Bookings |
| Anonymous booking detail | Redirect to login with `next` back to the booking |
| Anonymous quote detail | Redirect to login (no `next`) |
| MFA-required user | Redirect to MFA verify/setup with `next` |
| Staff/agency login | Routed to their own dashboard |

The login journey is preserved. The signup journey is not.

---

## 4. Automated test coverage map

| Area | Tests | Verdict |
|---|---|---|
| Signup (web) | 1 (`test_signup_sends_a_verification_email`) | Thin |
| Signup (API) | 2 | Good |
| Login / lockout / throttle | 6+ | Good |
| Logout (web) | 0 | Missing |
| E-mail verification | 4 | Good |
| Password reset (web + API) | 0 | **Missing** |
| Change password | N/A (feature missing) | — |
| Profile page / form | 0 | **Missing** |
| My Bookings page + scoping | 0 | **Missing** |
| Booking detail / payment / document ownership | 6 | Good |
| Quote list / detail / ownership | 0 | **Missing** |
| Notification preferences / inbox / isolation | 5 | Good |
| Session policy | 4 | Good |
| MFA | 7 | Good |
| Bengali catalogue | `tests/test_bengali.py` (catalogue coverage, not pages) | Partial |

I ran the account-related suites read-only: `test_access.py`, `test_api_auth.py`, `test_security.py`, `test_notifications.py`, `test_session_and_guest.py`, `test_sw_remediation.py` → **70 passed**.

---

## 5. Prioritized gap list

### P0 — blocks a credible customer portal

1. **No change-password for signed-in customers.** Add a password section (current password + new password) or a `PasswordChangeView` route. Today the only path is sign-out → forgot password.
2. **My Trips is only a booking list.** No enquiries, no upcoming/past split, no payment due, no documents, no links to profile or preferences. Decide whether My Trips becomes the portal home or a dashboard is added.
3. **No customer dashboard.** `/dashboard/` is a redirect. Customers have no landing page that summarises their account.
4. **No account-settings page.** Password, e-mail, language, currency, notifications, sessions and account closure have no single home.
5. **Signup loses the intended journey.** Carry `next` from the login page into signup and honour it after account creation.
6. **My Quotes and Notification Preferences are unreachable from the UI.** Add navigation entries (account dropdown or My Trips tabs).
7. **Profile settings do nothing.** `locale`, `preferred_currency` and `timezone` are stored but never applied. Either wire them up or remove them from the form.
8. **Legal pages still missing** while signup requires consent to terms and privacy policy.

### P1 — correctness, security and Bengali quality

9. **No tests for password reset, profile, My Bookings scoping or quote ownership.** These are the exact places where a regression would leak data or break account recovery.
10. **Web logout does not revoke API refresh tokens.** Bump `token_version` on web logout.
11. **Bengali status and type labels are English.** Needs a planned migration decision (already recorded as D-B2C-05).
12. **Quote list pagination is not rendered**, so enquiries after the tenth are unreachable.
13. **Anonymous quote requests cannot be retrieved.** Either require login for enquiries or add a reference lookup.
14. **`must_change_password` is never enforced.**
15. **Signup reveals whether an e-mail is registered.**
16. **No e-mail change flow.**
17. **No account deletion or data export**, which a privacy policy will normally promise.
18. **Notification preferences show raw identifiers**; the inbox shows raw timestamps and caps at 50.

### P2 — polish

19. Duplicate My Bookings URL (`/portal/bookings/` and `/booking/my/`).
20. "Keep me signed in" checkbox is disabled.
21. Two "Language" labels on signup.
22. No unread-notification badge in the header.
23. "My Trips" is never used as a label; the page is called "My bookings".
24. Verification and reset e-mails are English only.

---

## 6. What is solid (do not rebuild)

- Ownership enforcement on bookings, payments, documents, quotes and notifications is correct and tested where it matters most.
- Login `next` handling is safe and works.
- E-mail verification is single-use, expiring and enforced at booking time.
- Password reset uses Django's token generator with a 30-minute timeout.
- Session policy matches the documented 30-day customer / 8-hour staff idle rule.
- MFA is deny-by-default for sensitive roles and does not affect customers.
- The API has token rotation, single-use refresh tokens and revocation.
- Bengali coverage of the account templates themselves is complete.

---

## 7. Limits of this audit

- I did not send a real password-reset e-mail (that would write a token row). The reset flow is assessed from code and templates only.
- I did not POST a quote acceptance or a cancellation as the wrong customer, because that would change data. Ownership was verified with GET requests and by code trace.
- I did not run the full regression suite; I ran the six account-related test files (70 passed).
- The live checks used the local demo database and the two QA customer accounts created in the previous phase.
