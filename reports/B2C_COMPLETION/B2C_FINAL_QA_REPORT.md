# B2C final QA report

Date: 10 December 2026. Read-only verification plus the fixes recorded in
`B2C_IMPLEMENTATION_PROGRESS.md`. No deployment, migration run on production, or
commit was performed.

## 1. Git state

| Item | Value |
| --- | --- |
| Branch | `freebuff/ece2a8e4f2c60ec51861a15a` |
| HEAD at start | `c486bdb846b3b9d16e2acfc1ec5185b138a8da36` |
| HEAD at end | `c486bdb846b3b9d16e2acfc1ec5185b138a8da36` (unchanged) |
| Staged files | none |
| Commits created | none |
| Untracked QA artifacts | `qa_artifacts/` (git-ignored), `reports/B2C_COMPLETION/` |

The owner asked for a verified release candidate, not a commit. Nothing was
staged, committed, pushed or deployed.

## 2. Test runs

| Command | Result |
| --- | --- |
| `DJANGO_ENV=test pytest -q` (full suite) | 770 passed, 3 skipped, 0 failed — final run |
| `DJANGO_ENV=test pytest tests/test_whatsapp.py -q` | 28 passed |
| `DJANGO_ENV=test pytest -k "quote or notification or whatsapp or enquiry"` | 70 passed |
| `DJANGO_ENV=test pytest tests/test_phase03d_b.py -q` | 16 passed |
| `DJANGO_ENV=test pytest tests/test_bengali.py -q` | 10 passed |
| `manage.py check` | no issues |
| `manage.py makemigrations --check --dry-run` | no changes detected |
| `extract_i18n.py --check --strict` | 895 strings, 895 translated |

Important environment note: the suite must run with `DJANGO_ENV=test`. With
`DJANGO_ENV=dev`, production throttle rates apply and 22 unrelated API tests fail
with HTTP 429. This is a test-invocation issue, not a code defect, and it is now
recorded so the next runner does not misread it.

## 3. Django deployment check

`manage.py check --deploy` reports 33 issues in the development environment.
They are configuration, not defects: `DEBUG=True`, weak development secret key,
HSTS and SSL redirect unset, secure cookies unset, `X_FRAME_OPTIONS` not `DENY`,
plus three `drf_spectacular` enum-naming warnings.

All the security settings are environment driven (`DJANGO_SECURE_SSL_REDIRECT`,
`DJANGO_SECURE_HSTS_SECONDS`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`,
`DJANGO_SECRET_KEY`). They must be set for `DJANGO_ENV=prod`; the deploy check
must be re-run there and must come back clean before launch.

## 4. Browser QA

Environment: Chromium via Playwright, local dev server on `127.0.0.1:8011`,
library path from the provisioned bundle. Measured with
`scrollWidth - innerWidth` on a full-page load.

| Page | 1440 | 768 | 390 | Status |
| --- | --- | --- | --- | --- |
| Home (`/en/`) | 0 | 0 | 0 | 200 |
| Destinations list | 0 | 0 | 0 | 200 |
| Destination detail | 0 | 0 | 0 | 200 |
| Packages list | 0 | 0 | 0 | 200 |
| Package detail | 0 | 0 | 0 | 200 |
| Guides list | 0 | 0 | 0 | 200 |
| Login | 0 | 0 | 0 | 200 |
| Signup | 0 | 0 | 0 | 200 |
| Dashboard | 0 | 0 | 0 | 200 |
| My Trips | 0 | 0 | 0 | 200 |
| My Enquiries | 0 | 0 | 0 | 200 |
| Notification preferences | 0 | 0 | 0 | 200 |
| Bengali home (`/bn/`) | 0 | — | — | 200 |
| Bengali packages | 0 | — | — | 200 |
| Bengali My Enquiries | 0 | — | — | 200 |

Screenshots: `qa_artifacts/redesign/` and `qa_artifacts/b2c_launch/`
(uncommitted, git-ignored).

I looked at these images myself: home at 1440 and 390, package detail at 1440,
My Trips at 1440, Bengali home at 1440, My Enquiries at 1440. They render the
new identity correctly, with no overflow and no broken type. I did not inspect
every page visually; the table above is a measurement, not a visual approval.

## 5. Functional journeys verified by automated tests

- Scheduled booking: create → pay (sandbox) → confirm → My Trips.
- ON_REQUEST: enquiry → quote → accept; no instant payment path.
- Payment failure, refund, idempotent replay, webhook signature.
- Ownership: API and web scoping to the signed-in customer.
- Password change and reset invalidate API tokens.
- Must-change-password blocks non-allow-listed endpoints.
- WhatsApp: consent required, dry-run logging, provider failure recorded, signed
  webhook accepted or rejected, status update, opt-out, OTP lifecycle.

## 6. Not verified, and why

- Real WhatsApp delivery: no WABA, number, template or credential exists. The
  transport is proven only against a fake/dry-run path.
- Real email delivery: console backend in development.
- Real card payments: sandbox gateway only.
- Production performance, TLS, HSTS, CDN and load: no production environment.
- Screen-reader walkthrough: no assistive-technology tester available.
- MySQL client tooling (`mysqldump`): the image's client is broken; ORM and
  PyMySQL checks were used instead.
- A human click-through of the new enquiry pages: screenshots were viewed, but I
  did not click through the enquiry flow in the browser this phase. The quote
  tests cover the behaviour.

## 7. Security checks

- No secret was added to the repository; `.env.example` lists names with empty
  values only.
- Webhook verification fails closed when the app secret is missing.
- OTP codes and reset secrets are stored as hashes only; the delivery log keeps
  variable names, not values.
- Consent and verified-phone checks run before any business-initiated message.
- No notification path can raise into a booking or payment transaction: every
  send is wrapped and logged.
- `git diff --check`: no whitespace errors.
