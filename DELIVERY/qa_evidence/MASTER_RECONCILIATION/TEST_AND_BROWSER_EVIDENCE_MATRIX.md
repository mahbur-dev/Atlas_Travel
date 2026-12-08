# Test and Browser Evidence Matrix

**Document:** 08/10 of the Master Reconciliation set
**Date:** 2026-12-08

Everything below was executed in this workspace. No result is copied from a prior
report.

---

## 1. Automated checks

| # | Command | Environment | Result |
|---|---|---|---|
| 1 | `DJANGO_ENV=test python manage.py check` | test | **System check identified no issues (0 silenced).** |
| 2 | `DJANGO_ENV=test python manage.py makemigrations --check --dry-run` | test | **No changes detected** |
| 3 | `DJANGO_ENV=test pytest -q` (baseline, before edits) | real MySQL 8.0.46 | **595 passed, 3 skipped** in 280.28 s |
| 4 | `DJANGO_ENV=test pytest -q` (after all edits) | real MySQL 8.0.46 | **610 passed, 3 skipped** in 448.24 s |
| 5 | `DJANGO_ENV=test pytest tests/test_sw_remediation.py -q` | test | **9 passed** in 25.85 s |
| 6 | `DJANGO_ENV=test pytest tests/test_agency_kyc_portal.py -q` | test | **6 passed** in 79.19 s |
| 7 | `python scripts/verify_docs.py` | — | 90 files, 26,968 lines, **0 problems** |
| 8 | `python scripts/extract_i18n.py --check --strict` | — | **606 strings, 606 translated** |
| 9 | `python scripts/extract_i18n.py` | — | wrote `.po` and `.mo`; 0 untranslated |
| 10 | Manual dependency install from `requirements.txt` | fresh venv | succeeded; Django 5.2.19 |

The full-suite delta from 595 → 610 is exactly the 15 new tests
(9 + 6). No existing test was modified, skipped or deleted.

## 2. Browser evidence (Cloud browser, real running Django server)

Server: `DJANGO_ENV=dev manage.py runserver 0.0.0.0:3000`, MySQL 8.0.46, Redis 7.0.15,
data seeded by `manage.py seed_demo` (2 destinations, 3 hotels, 2 packages).
Origin: the chat's authenticated preview host.

| # | Journey | Action | Observed |
|---|---|---|---|
| B1 | Search autocomplete (English) | Typed `co` on `/en/search/` | 3 suggestions rendered: *Cox's Bazar* (DESTINATION), *Cox's Bazar Long Weekend* (PACKAGE), *Sundarbans Eco Lodge* (HOTEL) |
| B2 | Keyboard navigation | `ArrowDown` | `aria-expanded="true"`, `aria-activedescendant="site-search-option-0"`, one `.is-active` option |
| B3 | Enter selects | `Enter` | Navigated to `/en/destinations/coxs-bazar/`, H1 "Cox's Bazar" |
| B4 | Autocomplete (Bengali, mobile 390×844) | Typed `ba` on `/bn/search/` | 5 suggestions; `aria-label="সার্চ সাজেশন"`; drop-down 351 px wide inside 390 px; **no horizontal overflow**; badges Bengali (গন্তব্য / প্যাকেজ / হোটেল) |
| B5 | Notification preferences | Signed in as demo customer, opened `/en/notifications/preferences/`, pressed Save | Alert: **"Your notification preferences have been saved."** |
| B6 | Bengali package type | Opened `/bn/packages/bangkok-ayutthaya-five-days/` | Eyebrow reads **"আন্তর্জাতিক · 5 দিন / 4 রাত"** (was `INTERNATIONAL`) |
| B7 | Console cleanliness | During B1–B6 | **0 console messages** captured |
| B8 | Desktop presentation | 1440×900 autocomplete open | Rendered correctly, overlaid content, readable badges |

Screenshots written this pass:

* `qa_artifacts/ui/autocomplete-bn-390.png`
* `qa_artifacts/ui/autocomplete-en-1440.png`

## 3. What was **not** browser-tested in this pass

Stated plainly so no claim is overstated:

| Area | Why | Alternative evidence |
|---|---|---|
| SW-07 pay page for a custom booking | The seeded data has no quote-converted booking; creating one in the live DB would alter demo data | Regression test renders the page for a real custom booking and asserts no dangling separator |
| SW-09 MFA refresh | Needs an enrolled TOTP account; the demo customer is not enrolled | Regression test drives the real view with a confirmed device |
| SW-15 KYC page as an agency owner | Agency roles require MFA enrolment in this configuration; the demo agency login would stop at enrolment | 6 integration tests exercise the route, upload, status and access control against the real schema |
| Full hero animation stages | Not changed by this pass | CSS/HTML inspected: airport and map remain side-by-side at every breakpoint; prior stage screenshots remain in `qa_artifacts/ui/hero/` |
| Admin journeys | Not changed by this pass | `manage.py check` + previously verified admin |

## 4. Environment limitations recorded

| Limitation | Effect | Handling |
|---|---|---|
| No `sudo`/root | Could not install MySQL/Redis through the package manager | Installed distribution packages into a user-owned prefix; versions recorded (MySQL 8.0.46, Redis 7.0.15) |
| MySQL had to run as the workspace user | `--secure-file-priv` and datadir set under `$HOME` | Purely environmental; no project file changed |
| 5-minute per-command limit | Full suite (≈7.5 min) cannot run in one foreground call | Suite run detached to a log and its exit line read |
| No live payment gateway | Gateway cannot be exercised beyond sandbox | Sandbox webhook path is what the project implements and tests |
| No provider keys for email/SMS | Cannot send real email/SMS | Console email backend used; link content asserted in tests |

## 5. Test coverage of this pass's changes

| Change | Test(s) |
|---|---|
| SW-04 canonical email link | `test_verification_email_uses_the_configured_site_url`, `test_verification_email_without_a_request_is_still_absolute` |
| SW-05 save feedback | `test_saving_notification_preferences_confirms_the_save` |
| SW-07 heading | `test_payment_heading_has_no_dangling_separator_for_a_custom_booking` |
| SW-09 MFA routing | `test_verified_mfa_session_is_redirected_away_from_the_verify_page` |
| SW-11 Bengali label | `test_international_label_translates_to_bengali`, `test_bengali_package_detail_renders_the_translated_type` |
| SW-14 autocomplete | `test_search_form_is_wired_to_the_autocomplete_endpoint`, `test_search_autocomplete_labels_are_translated` |
| SW-15 KYC portal | 6 tests in `tests/test_agency_kyc_portal.py` |
| PRE-2A-01 untouched | `tests/test_on_request_gate.py` (still passing) |
