# B2C Customer Portal — Final Change-Control Review

Date: 10 December 2026
Review type: read-only. No source file was edited. No commit, push, merge or deploy was made.
Reviewer: Buffy (coding agent) on the local workspace.

## 1. Baseline verified

| Item | Reviewed value |
|---|---|
| HEAD | `c486bdb` (`c486bdb846b3b9d16e2acfc1ec5185b138a8da36`) |
| Branch | `freebuff/ece2a8e4f2c60ec51861a15a` |
| Modified tracked files | 24 |
| Diff size | 1101 insertions, 477 deletions |
| Full tests | 712 passed, 3 skipped (181.81 s, `logs/full_suite_final.log`) |
| Portal tests | 36 collected, 36 passed |
| Strict i18n | 872 strings, 872 translated |
| Migration drift | No changes detected |
| Commit/push/deploy | None |

Review scratch files were written only under `logs/` (already git-ignored): `cc_full.diff`, `cc_names.txt`, `cc_old.po`. They are not source and are not part of the change set.

## 2. Review method

- Read the complete diff for all 24 tracked files, plus the new untracked source files.
- Compared the old and new Bengali catalogue programmatically with `polib`.
- Compared every status/type/role/document map against the model choice values.
- Ran the test collector only; no test data was created and no persistent project data was changed.
- Checked the three existing reports against the diff, the test log and the screenshots.

## 3. Tracked files: necessity and verdict

| File | Change | Necessary? | Verdict |
|---|---|---|---|
| `apps/accounts/forms.py` | Settings form, password-change form, generic duplicate-e-mail message, translated labels | Yes | OK. No business rule touched. |
| `apps/accounts/middleware.py` | `MustChangePasswordMiddleware` | Yes | OK. API exemption is a documented decision. |
| `apps/accounts/urls.py` | Settings, password change, custom logout | Yes | OK. |
| `apps/accounts/views.py` | `next` preservation, settings view, password change, token-revoking logout | Yes | OK. Safe-host checks present in both places. |
| `apps/bookings/views.py` | Grouped My Trips; translated cancellation message; `reverse` import | Yes | OK, but removes the old status filter and pager (see 8.2). |
| `apps/core/tokens.py` | Resolve the real user model in `revoke_tokens()` | Yes | OK. Fixes a real crash when the caller passes a lazy user. |
| `apps/core/views.py` | Real dashboard; timezone context manager | Yes | OK. Staff and agency redirects preserved. |
| `apps/quotes/views.py` | Enquiry rows and pagination; departure prefill; translated message | Yes | OK. No quote rule changed. |
| `atlas/settings.py` | Register one middleware | Yes | OK. |
| `locale/bn/LC_MESSAGES/django.po` | 6 obsolete entries removed, 105 added, 0 translations changed | Yes | OK. Large diff is mostly line-wrap normalisation; verified with `polib`. |
| `locale/bn/LC_MESSAGES/django.mo` | Compiled catalogue | Yes | OK. Matches the `.po`. |
| `scripts/bn_system.py` | Customer/status/channel Bengali entries | Mostly | One stale key remains (see 8.5). |
| `scripts/bn_travel.py` | 3 entries: price-hold label, quote and cancellation messages | Earlier B2C polish, not new portal logic | Keep only if this commit is meant to include the earlier polish batch. |
| `templates/auth/login.html` | Signup link carries `next` | Yes | OK. |
| `templates/auth/profile.html` | Role label filter | Yes | OK. |
| `templates/auth/signup.html` | Hidden `next` field | Yes | OK. |
| `templates/base.html` | Customer navigation and footer links | Yes | OK. Staff/agency branch untouched. |
| `templates/bookings/detail.html` | Display filters for status, payment, document and history | Yes | OK. One wording inconsistency remains (see 8.6). |
| `templates/bookings/my_bookings.html` | Grouped My Trips UI | Yes | OK. Empty groups hidden. |
| `templates/bookings/pay.html` | "Prices held until" for packages instead of "Rooms held until" | Earlier B2C polish | Correct label; keep with the same decision as `bn_travel.py`. |
| `templates/core/home.html` | Adds a real `<h1>` | Earlier B2C polish | Correct accessibility fix; no content change. |
| `templates/notifications/preferences.html` | Human channel/event labels | Yes | OK. POST field names still use raw keys. |
| `templates/quotes/my_quotes.html` | Enquiry table and pagination | Yes | OK. |
| `templates/quotes/request.html` | Prefill dates from a selected departure | Earlier B2C polish, used by the portal journey | OK. Values are escaped by the template engine. |

New untracked source files (all necessary for the portal):

- `apps/core/templatetags/__init__.py`
- `apps/core/templatetags/atlas_labels.py`
- `tests/test_customer_portal.py`
- `templates/core/dashboard.html`
- `templates/auth/account_settings.html`
- `templates/auth/password_change.html`

## 4. Unrelated changes, debug code, secrets, artifacts

- No debug statements, `pdb`, `breakpoint()`, `TODO`, `FIXME` or `console.log` in the changed source or the new files.
- No secret, API key or hardcoded password was added. The only credential-like strings are the existing QA account values used in the QA report, which are local development accounts.
- No file under `apps/agencies/`, no model file and no migration is changed.
- No changes to `apps/payments/` or `apps/pricing/`.
- `.po` semantic comparison: **0 translations changed**, 6 obsolete entries removed, 105 new entries added, 0 empty translations. The 797-line diff is line-wrap normalisation.
- Temporary review files exist only in the git-ignored `logs/` directory.
- **Commit hygiene risk:** `qa_artifacts/` (about 11 MB of screenshots), `reports/B2C_COMPLETION/`, `dump.rdb` and the `DELIVERY/` archives are untracked and **not** covered by `.gitignore`. A careless `git add -A` would commit 40 screenshots, a Redis dump and delivery archives. They must be excluded or ignored before committing.

## 5. B2B and business-rule review

- No agricultural, agency, KYC, reseller, SW-08 or SW-13 code changed. The only B2B-adjacent edit is Bengali labels for agency role names in `atlas_labels.py` and `bn_system.py`; it is display-only.
- Booking, payment, pricing, cancellation and quote rules are unchanged. The diff touches views, forms, labels, middleware, templates and the token-revocation helper.
- Cancellation eligibility still comes from `booking.can_be_cancelled`; the next-action helper only chooses a link.
- The quote prefill reads a `PackageDeparture` by id and only fills form values; it does not create or price anything.
- `revoke_tokens()` keeps the same `token_version` behaviour; only the model lookup changed.
- No API serializer, URL contract or payload name changed.

## 6. Security checks

| Check | Result |
|---|---|
| Cross-customer booking, payment, quote and document access | Denied with 404; covered by tests and observed in the browser. |
| Cross-customer profile modification | The profile view only saves `request.user`; covered by a test. |
| Password change requires the current password | Covered by a test; Django's `PasswordChangeForm` enforces it. |
| Unsafe external `next` | Rejected for login and signup by `url_has_allowed_host_and_scheme`; covered by tests. |
| E-mail verification requirement | Existing booking gate unchanged; portal pages remain behind login. |
| Anonymous access | Portal pages redirect to login with `next`. |
| Logout token revocation | POST logout bumps `token_version`, so API tokens stop working. Intended, but broad. |

## 7. Previously reported polish gaps

| Gap | Status |
|---|---|
| Bengali status and payment labels | Closed. All model choice values have a map entry; the maps were compared with the model values. |
| Notification preference labels | Closed. `email`, `inapp`, `sms`, `whatsapp` and every event key are mapped and translated. |
| Pluralization | No pluralised UI strings are used in the portal. The catalogue has a `Plural-Forms` header. The old `room(s)` workaround in `pay.html` remains, but it is outside the portal pages. |
| Responsive layout | Closed for the audited pages. No horizontal overflow at 768 or 390 px in English or Bengali; screenshots exist for every listed page. |
| Bengali dashboard heading | Fixed during QA. |
| Empty My Trips groups | Hidden. |
| Raw `sms` / `whatsapp` labels | Fixed. |

## 8. Findings

### 8.1 Report inaccuracy (low, documentation only)

`B2C_CUSTOMER_PORTAL_BROWSER_QA.md` labels `qa_artifacts/b2c_portal/dashboard_en_desktop.png` as signup/verification evidence. The image is a dashboard screenshot, not verification evidence. The verification result itself was observed, but no screenshot of it was saved. Correct the report or add a real screenshot before publishing it.

### 8.2 My Trips loses the status filter and pagination (medium, accepted scope change)

The old page accepted `?status=` and paginated at 10. The new page groups all bookings on one page. Old bookmarks still load without error but ignore the parameter. This matches the approved grouping brief; record it as an intentional behaviour change, not a defect.

### 8.3 Logout revokes API tokens (medium, intended side effect)

A web sign-out also invalidates refresh tokens for API clients of the same user. This is documented in the code and the reports. Confirm the product owner accepts it before release.

### 8.4 `must_change_password` does not block `/api/` (medium, decision needed)

A flagged user can still use API endpoints. The exemption is documented. Decide whether this is acceptable.

### 8.5 Stale Bengali key (low, cleanup)

`scripts/bn_system.py` still contains `"Welcome back, {{ name }}"`, which no template uses. It is not in the compiled catalogue. Remove it when convenient; no runtime effect.

### 8.6 Wording inconsistency (low, polish)

The booking detail breadcrumb still says "My bookings" while the navigation and page title say "My Trips". The string is shared with the older `/portal/` area. Align it in a later polish pass.

### 8.7 Dead dashboard context (low, cleanup)

`apps/core/views.py` builds `past_trips` and `pending_bookings`, but `templates/core/dashboard.html` does not use them. Remove or use them later.

### 8.8 Commit hygiene (blocker for commit, not for code)

See section 4. The untracked QA screenshots, `dump.rdb` and `reports/` are not ignored. Decide what belongs in the repository and update `.gitignore` or stage files explicitly.

### 8.9 Earlier-phase files in the same change set (process)

`scripts/bn_travel.py`, `templates/bookings/pay.html`, `templates/core/home.html` and `templates/quotes/request.html` contain earlier B2C polish, not new portal logic. They are correct but make the commit broader than the portal. Either include them under a combined "B2C polish + portal" message or split the commit.

### 8.10 Currency choices (low)

`AccountSettingsForm` offers BDT, USD, EUR and GBP, matching the existing profile form. The value is a display preference only and does not affect pricing or snapshots.

## 9. Final status

### Verified complete

- Customer dashboard with per-customer data, empty state and quick links.
- Grouped My Trips with status, payment status, next action and details.
- My Enquiries with latest quote, latest update and working pagination.
- Account Settings, signed-in password change and must-change-password guard.
- Signup and login `next` preservation, including after verification and validation errors.
- Safe-host rejection for external redirects.
- Bengali labels for status, payment, product, booking type, quote status, document, role, channel and event values.
- Notification labels and navigation.
- Logout plus protected-page redirect.
- Ownership checks for booking, payment, document, quote and profile.
- 36 portal tests; 712 passed, 3 skipped overall; no migration drift; 872/872 i18n.
- Browser evidence at 1440, 768 and 390 px in English and Bengali.

### Remaining technical gaps

- My Trips has no filter or pagination.
- Logout revokes API tokens (intended, but broad).
- `/api/` is exempt from the must-change-password guard.
- Stale Bengali key, unused dashboard context, breadcrumb wording.
- Commit hygiene: untracked QA artefacts and `dump.rdb` are not ignored.
- Report labels one screenshot incorrectly.
- No automated visual regression; screenshots are point-in-time evidence.
- No accessibility audit (keyboard, screen reader, contrast).

### Owner-input blockers

- Approved Terms of Service and Privacy Policy content and final URLs. The signup consent checkbox still has no approved destination. No legal text was invented or published.

### External / production verification pending

- Production database, hostnames, TLS and deploy.
- Real e-mail delivery for verification and reset.
- Real payment provider redirect and callback (only the sandbox was exercised).
- Production-sized data volumes and caching behaviour.

## 10. Recommendation

The code is consistent with the approved B2C portal scope and passes the stated checks. Do not commit yet. First:

1. Decide the commit boundary (include or exclude the earlier B2C polish files).
2. Exclude or ignore `qa_artifacts/`, `dump.rdb` and the delivery archives.
3. Correct the screenshot label in the browser QA report.
4. Confirm the product owner accepts API-token revocation on logout and the `/api/` exemption.
5. Keep the missing legal content as an owner-input blocker; do not publish placeholder text and do not change the consent flow.

After those decisions, the reviewed change set is suitable for a controlled commit. HEAD remains `c486bdb` and the working tree is unchanged by this review.
