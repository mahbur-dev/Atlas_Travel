# B2C Customer Dashboard & Account Portal — Implementation Report

Date: 10 December 2026
Status: Implemented and verified in the local development environment. No commit, push or deploy was made.
Scope: B2C customer portal only. B2B pricing, agency workflows/KYC, reseller flows, SW-08 and SW-13 were not changed.

## 1. Git state

| Item | Value |
|---|---|
| HEAD | `c486bdb846b3b9d16e2acfc1ec5185b138a8da36` |
| Branch | `freebuff/ece2a8e4f2c60ec51861a15a` |
| Commit made in this phase | None |
| Tracked files changed | 24 |
| Diff size | 1101 insertions, 477 deletions |
| Untracked additions | portal templates, label tags, portal tests, QA screenshots, reports |

The working tree also still contains uncommitted changes from earlier phases that are outside this brief: `apps/bookings/views.py` (partly), `apps/quotes/views.py` (partly), `scripts/bn_travel.py`, `templates/bookings/pay.html`, `templates/core/home.html`, `templates/quotes/request.html`, and older QA artefacts.

## 2. Files changed or added

### Backend

- `apps/core/views.py` — real customer dashboard (scoped counts, upcoming trips, active enquiries, recent activity, pending payments); staff and agency redirects kept; `_customer_timezone()` context manager for display-only timezone.
- `apps/bookings/views.py` — grouped My Trips (upcoming, pending, completed, cancelled), destination line, one next action per booking, translated cancellation message.
- `apps/quotes/views.py` — My Enquiries rows with latest quote and latest update, ordered and paginated; quote form date prefill from a selected departure; translated success message.
- `apps/accounts/views.py` — signup keeps `next` (also after validation errors) and verifies it again after e-mail verification; account settings view; signed-in password change with audit; logout revokes API tokens.
- `apps/accounts/forms.py` — `AccountSettingsForm` (language, preferred currency, timezone), `AtlasPasswordChangeForm`, generic duplicate-e-mail message, translated settings labels.
- `apps/accounts/urls.py` — `settings/`, `password/change/`, custom logout view.
- `apps/accounts/middleware.py` — `MustChangePasswordMiddleware`.
- `apps/core/tokens.py` — `revoke_tokens()` now resolves the real user model, so it also works when `request.user` is a lazy object.
- `atlas/settings.py` — middleware registration.
- `apps/core/templatetags/__init__.py`, `apps/core/templatetags/atlas_labels.py` — display-only label filters with explicit maps for booking status, payment status, product type, booking type, quote status, document type, role, channel and event labels.
- `scripts/bn_system.py` — Bengali entries for the new customer strings, status labels, channels and settings labels.
- `locale/bn/LC_MESSAGES/django.po|.mo` — regenerated catalogue.
- `tests/test_customer_portal.py` — 36 new tests (see section 5).

### Templates

- New: `templates/core/dashboard.html`, `templates/auth/account_settings.html`, `templates/auth/password_change.html`.
- Rewritten: `templates/bookings/my_bookings.html`, `templates/quotes/my_quotes.html`.
- Edited: `templates/base.html` (customer navigation and footer), `templates/auth/login.html` (signup link keeps `next`), `templates/auth/signup.html` (hidden `next`), `templates/auth/profile.html` (role label), `templates/bookings/detail.html` (status/history labels), `templates/notifications/preferences.html` (human channel/event labels).

## 3. Implemented behaviour

1. **Customer dashboard** at `/dashboard/`: greeting, four scoped counters, up to three upcoming trips, active enquiries, recent booking activity, pending payments with pay links, quick links, empty state. Counts are per customer; the active-enquiry counter is a true total, not a page slice.
2. **My Trips** at `/booking/my/`: one page grouped by Upcoming, Pending confirmation, Completed and Cancelled. Empty groups are hidden. Each card shows reference, product, destination, dates, status, payment status, total, one action and a details link. Grouping is presentation only; cancellation and payment rules stay in models/services.
3. **My Enquiries** at `/quotes/mine/`: newest first, latest quote status and latest update, 10 per page, working Previous/Next.
4. **Account Settings** at `/accounts/settings/`: language, preferred currency and timezone; links to profile, password change, MFA and notification preferences.
5. **Change password** at `/accounts/password/change/`: current password required; clears `must_change_password`; writes an audit entry.
6. **Signup redirect**: `next` is kept through the signup form, login link, validation errors, e-mail verification and the final redirect. Unsafe external destinations fall back to the dashboard.
7. **Login redirect**: safe `next` is honoured; external targets are rejected.
8. **Bengali labels**: statuses, payment states, roles, channels, events, quote states and document types are translated in templates. Database values, model choices, API payloads and transitions are unchanged; no translation migration was added.
9. **Notification navigation**: account menu, footer and settings page link to notification preferences; the POST field names still use the raw channel/event keys.
10. **Logout and protection**: web logout ends the session and revokes issued API tokens (bumps `token_version`); protected pages redirect anonymous users to login with `next`.
11. **Must-change flag**: a flagged customer is redirected to change password, with exemptions for change-password, logout, login, static/media, health checks and `/api/`.

## 4. Verification results

| Check | Command | Result |
|---|---|---|
| Focused portal tests | `DJANGO_ENV=test .venv/bin/pytest -q tests/test_customer_portal.py` | **36 passed** |
| Full regression | `DJANGO_ENV=test .venv/bin/pytest -q` | **712 passed, 3 skipped** (181.81 s) |
| Django system check | `.venv/bin/python manage.py check` | No issues |
| Migration drift | `.venv/bin/python manage.py makemigrations --check --dry-run` | No changes detected |
| Strict i18n | `.venv/bin/python scripts/extract_i18n.py --check` | **872 strings, 872 translated** |

No test was weakened. During the work, two defects found by the new tests were fixed in code, not in the tests: lazy label maps were frozen at import time, and the settings locale redirect leaked the active language into later requests.

## 5. Test coverage added

`tests/test_customer_portal.py` covers:

- authentication gate for dashboard and portal pages;
- dashboard contents and per-customer counts;
- My Trips grouping and next action;
- booking, payment, cancellation, document and quote ownership (including accept);
- enquiry scoping and pagination (12 requests, two pages);
- profile update cannot touch another user;
- account settings preferences and locale switch;
- password change requires the current password; `must_change_password` redirect and clearing;
- signup and login preserve safe `next`; external `next` is rejected; duplicate e-mail gets a generic message;
- logout revokes API tokens;
- Bengali status labels render without the English value.

## 6. Notes and deviations

- The locale change redirect is built inside `translation.override()`, so the next request is localized without leaking language state.
- Timezone preference is applied with `timezone.override()` only while the response is rendered. Stored timestamps and business-date boundaries are unchanged.
- My Trips no longer supports the old `?status=` filter or pagination; the brief asked for groups instead, and a customer's booking list is small. This is recorded in the gaps report.
- Logout revoking API tokens is intentional: an explicit sign-out invalidates refresh tokens. API clients must sign in again.
- `.venv` and local MySQL/Redis were rebuilt after the workspace checkpoint; this affects only the environment, not source or data policy.

## 7. Conclusion

The B2C customer portal is implemented and passes all required checks in the local environment. Browser evidence is in `reports/B2C_COMPLETION/B2C_CUSTOMER_PORTAL_BROWSER_QA.md`. Remaining limitations are listed in `reports/B2C_COMPLETION/B2C_CUSTOMER_PORTAL_REMAINING_GAPS.md`. This report does not claim production readiness, because no production database, deploy, legal content or real e-mail delivery was used.
