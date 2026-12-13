# B2C launch readiness checklist

Date: 10 December 2026. Reference change set: working tree on
`freebuff/ece2a8e4f2c60ec51861a15a`, HEAD `c486bdb`.

Legend: **PASS** verified here. **PARTIAL** built, not fully verified.
**BLOCKED** needs an external account, credential or owner content.
**NOT REQUIRED** outside the approved B2C scope.

## 1. Application

| Item | State | Evidence / note |
| --- | --- | --- |
| Homepage, navigation, footer | PASS | Browser 1440/768/390, 0 overflow |
| Destination list and detail | PASS | Browser + Django tests |
| Package list and detail | PASS | Browser + Django tests |
| Departure, price and availability display | PASS | Package detail rail |
| Search, filters, sorting, pagination | PASS | Tests; destination and package list |
| Travel guides listing and detail | PASS | Pages work; catalogue is empty |
| Empty, error and unavailable states | PASS | Empty state on list pages and My Trips |
| Bengali UI and fonts | PASS | 895/895 strings; Noto Sans Bengali bundled |
| Scheduled booking journey | PASS | Automated end-to-end tests |
| ON_REQUEST enquiry journey | PASS | Enquiry, quote, accept tests; no pay path |
| Payment success and failure | PASS | Sandbox gateway tests |
| My Trips grouping, filter, pagination | PASS | Tests + browser |
| Dashboard, settings, notification preferences | PASS | Tests + browser |
| Signup, login, logout, verification, reset, password change | PASS | Tests |
| Ownership and access control | PASS | Scoped querysets; tests |
| Must-change-password policy | PASS | Web and API tests |
| API token revocation on password change | PASS | Tests |
| Visual consistency of auth and booking detail pages | PARTIAL | Inherit new tokens, older layout |

## 2. WhatsApp-first communication

| Item | State | Note |
| --- | --- | --- |
| Consent record model and API | PARTIAL | Model, service and tests done; no UI control yet |
| Verified phone model and OTP service | PARTIAL | 6-digit hashed OTP, TTL, attempts, resend, cap; no entry screen |
| Cloud API transport and templates | PARTIAL | Implemented, dry-run only |
| Delivery log | PASS | Status, provider id, error, cost field, variable names only |
| Signed webhook + status updates | PASS | Signature required; fails closed |
| Opt-out keyword handling | PASS | `STOP` revokes consent |
| Booking, payment, refund, cancellation messages | PARTIAL | Wired through the outbox; not sent for real |
| Enquiry and quote notifications | PASS | New events; in-app and email verified by tests |
| Trip reminders and updates | BLOCKED | Needs schedules approved and a live provider |
| Password reset / login over WhatsApp | BLOCKED | Needs the WABA plus an owner decision on login policy |
| Provider account, number, templates, credentials | BLOCKED | See `B2C_EXTERNAL_DEPENDENCIES.md` |

## 3. Production configuration

| Item | State | Note |
| --- | --- | --- |
| `manage.py check` | PASS | No issues |
| Migration drift | PASS | `makemigrations --check` clean |
| Full test suite | PASS | 770 passed, 3 skipped |
| `check --deploy` | BLOCKED | 33 warnings in dev; must be re-run under `DJANGO_ENV=prod` |
| `DEBUG` off, real secret key | BLOCKED | Environment values not set |
| Secure cookies, HSTS, SSL redirect | BLOCKED | Environment values not set |
| `ATLAS_SITE_URL` canonical origin | BLOCKED | Defaults to localhost |
| SMTP provider and sender domain | BLOCKED | Console backend in development |
| Redis, worker, beat in production | BLOCKED | Local services only |
| Database backup and restore rehearsal | BLOCKED | No production database |
| Monitoring and log aggregation | BLOCKED | Not configured |

## 4. Content and legal

| Item | State |
| --- | --- |
| Destination and package photography | BLOCKED — no owned assets; typographic plates shown |
| Package and destination alt text | BLOCKED — content |
| Travel guides (3 minimum) | BLOCKED — no records |
| 2027 price book and departures | BLOCKED — owner pricing schedule |
| Terms of Service | BLOCKED — no approved text |
| Privacy Policy | BLOCKED — no approved text |
| Cancellation and refund summary | BLOCKED — must match engine tiers |
| Company identity and complaint contact | BLOCKED |
| Cookie notice | NOT REQUIRED unless non-essential cookies are added |

## 5. Explicitly out of scope

Reviews and ratings, account deletion, email change, data export, live flight
booking, standalone hotel-room booking, supplier inventory, B2B pricing and KYC,
the MediaAsset library, Bengali SEO fields, editorial publication gates.

## 6. Exact steps before launch

1. Set production environment: `DJANGO_ENV=prod`, strong `DJANGO_SECRET_KEY`,
   `DJANGO_ALLOWED_HOSTS`, `ATLAS_SITE_URL`, secure-cookie and HSTS values,
   database, Redis, Celery worker and beat.
2. Run `manage.py check --deploy` in production and clear every warning.
3. Run `manage.py migrate --plan`, review, then migrate. Do not do this without
   an explicit deployment instruction.
4. Configure SMTP and send one verification email and one reset email to a real
   mailbox. Confirm SPF and DKIM.
5. Publish approved Terms, Privacy and refund pages; link them from signup and
   the footer.
6. Upload owned photography and alt text, or accept typographic plates at launch.
7. Publish at least three guides, or accept the empty guide state.
8. For WhatsApp: complete Meta Business verification, register the number,
   approve templates, set the secrets, register the webhook, then send one test
   message per template to an internal number and check the delivery log.
9. Send one sandbox payment and one refund in staging; confirm the documents.
10. Take a database backup immediately before the release.

## 7. Honest launch verdict

The B2C application code is in a deployable state: the suite is green, the
journeys work, and the pages render at all three widths. The launch is **not**
fully ready for customers until items in sections 2, 3 and 4 are cleared.
WhatsApp is Atlas's chosen primary channel and it is **not live**: it is built,
tested and disabled. Do not tell customers WhatsApp is active until the provider
setup is complete.
