# Atlas B2C — Release Candidate Report

Date: 11 December 2026. Branch `freebuff/ece2a8e4f2c60ec51861a15a`. HEAD `c486bdb846b3b9d16e2acfc1ec5185b138a8da36`. No commit, push, deploy or production migration was performed.

## 1. PASS

- Customer authentication and registration: signup, login, logout, email verification, password reset, password change, MFA, session policy.
- Must-change-password policy: no blanket `/api/` exemption. Only the exact allow-listed authentication, password, health and documentation prefixes pass; all other API endpoints return JSON 403 `PASSWORD_CHANGE_REQUIRED`. Web password reset and password change clear the flag and revoke API tokens.
- Customer portal: dashboard, My Trips, My Enquiries, account settings, notification preferences, profile, password change.
- Ownership and customer isolation: booking, payment, document, quote and profile access are scoped to the signed-in customer; tests cover cross-customer denial.
- Booking and quote workflows: scheduled and ON_REQUEST rules are preserved; ON_REQUEST bookings show “no payment due until confirmed”; cancellation penalties and refund rules are unchanged.
- WhatsApp backend: verified phone, explicit opt-in with consent version, hashed single-use OTPs, delivery logging, signed webhook, status updates, STOP opt-out, dry-run when enabled without a token. Disabled by default.
- WhatsApp UI: phone verification, OTP entry, consent, opt-out, WhatsApp password recovery, account settings status, English and Bengali labels.
- Editorial frontend: home, destinations, packages, guides, checkout, dashboard, My Trips, booking detail, quote detail, My Enquiries, account settings, preferences, inbox, auth pages, error pages, responsive layout.
- Bengali translations: 968 strings, 968 translated; strict check passes.
- Database and migrations: Django system check passes; migration drift check reports no changes.
- Production settings contract: production-like `check --deploy` reports 0 security warnings; only non-blocking OpenAPI schema warnings remain.
- Security headers: `X_FRAME_OPTIONS` is `DENY` in production and `SAMEORIGIN` in development.
- Payment sandbox identification: sandbox gateway and pay pages state that no money moves and no card details are collected.
- Git hygiene: `qa_artifacts/`, `dump.rdb` and `DELIVERY/` are ignored; no tracked file was deleted.

## 2. PARTIAL

- WhatsApp: implementation and tests pass, but no real Meta message was sent and no approved template exists. Real delivery remains unverified.
- Email delivery: verification and reset links were read from the server log; production SMTP deliverability is unverified.
- Browser QA: 18 automated browser tests pass; screenshots exist, but no repeatable visual regression baseline and no accessibility audit.
- OpenAPI schema: 26 non-blocking `drf_spectacular.W001` warnings remain.
- Production-like check: 2 optional HSTS warnings remain until HSTS is explicitly enabled after HTTPS works.
- Content volume: catalogue has 2 destinations, 2 packages, 3 hotels and 0 guides.
- Photography: no real photography; image slots render typographic plates.
- Legal links: wired through `ATLAS_TERMS_URL`, `ATLAS_PRIVACY_URL` and `ATLAS_REFUND_POLICY_URL`; links render only when set.

## 3. BLOCKED

- Approved Terms of Service text and URL.
- Approved Privacy Policy text and URL.
- Approved refund/cancellation policy text and URL.
- Company legal identity, registration number, address and support contact details.
- Real destination, package, hotel and guide content and approved prices/departure dates.
- Marketing claims approval.
- Meta WhatsApp Business account, verified phone number, app secret, access token, webhook verify token and approved templates.
- Live payment gateway and credentials.
- Production hosting, domain, TLS, database, Redis, Celery, SMTP and backups.
- Real email delivery testing.
- Production-sized data and cache behaviour.

## 4. Exact owner actions

1. Supply approved legal text and final URLs; set `ATLAS_TERMS_URL`, `ATLAS_PRIVACY_URL` and `ATLAS_REFUND_POLICY_URL`.
2. Supply real catalogue facts, approved prices, departure dates, guide content, marketing claims and support contact details.
3. Create the Meta WhatsApp Business account, verify the phone number, create and approve templates, then set `WHATSAPP_ENABLED=true` and the WhatsApp variables.
4. Provide the live payment gateway and credentials, or keep the site in sandbox/enquiry-only mode.
5. Provision production MySQL, Redis, Celery, SMTP, domain, TLS and backups.
6. Generate and store `DJANGO_SECRET_KEY`, `TOTP_ENCRYPTION_KEY` and `PII_ENCRYPTION_KEY`.
7. Approve or reject the proposed commit groups in `B2C_FINAL_PRE_COMMIT_REVIEW.md`.
8. Decide whether `qa_artifacts/`, `dump.rdb` and `DELIVERY/` stay local only.

## 5. Exact production configuration checklist

Required environment variables:

- `DJANGO_ENV=prod`
- `DJANGO_SECRET_KEY` (random, at least 50 characters)
- `DJANGO_DEBUG=false`
- `DJANGO_ALLOWED_HOSTS` (no wildcard)
- `DJANGO_CSRF_TRUSTED_ORIGINS` (HTTPS origins only)
- `DJANGO_SECURE_SSL_REDIRECT=true`
- `DJANGO_SECURE_HSTS_SECONDS` (at least 3600, only after HTTPS works)
- `DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS`
- `DJANGO_SECURE_HSTS_PRELOAD`
- `DJANGO_TRUST_PROXY_SSL_HEADER=true`
- `DJANGO_TRUSTED_PROXIES`
- `SESSION_COOKIE_SECURE=true`
- `CSRF_COOKIE_SECURE=true`
- `ATLAS_SITE_URL` (HTTPS origin, not localhost)
- `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_DATABASE`, `MYSQL_USER`, `MYSQL_PASSWORD`
- `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`
- `EMAIL_BACKEND` (real SMTP backend)
- `DEFAULT_FROM_EMAIL`
- `TOTP_ENCRYPTION_KEY` (Fernet key)
- `PII_ENCRYPTION_KEY` (Fernet key)
- `PII_ENCRYPTION_KEY_OLD` (optional rotation key)
- `WHATSAPP_ENABLED` and the WhatsApp variables (leave disabled until ready)
- `ATLAS_TERMS_URL`, `ATLAS_PRIVACY_URL`, `ATLAS_REFUND_POLICY_URL`
- `SANDBOX_SECRET` (non-development value if sandbox is retained)

Secret generation:

- `DJANGO_SECRET_KEY`: `openssl rand -base64 64`
- `TOTP_ENCRYPTION_KEY` and `PII_ENCRYPTION_KEY`: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`

Domain and hosts:

- Set `DJANGO_ALLOWED_HOSTS` to the production hostnames only.
- Set `ATLAS_SITE_URL` to the canonical HTTPS origin.

CSRF:

- Set `DJANGO_CSRF_TRUSTED_ORIGINS` to HTTPS origins only.

TLS and secure cookies:

- Terminate TLS at the proxy.
- Set `DJANGO_TRUST_PROXY_SSL_HEADER=true` and `DJANGO_TRUSTED_PROXIES` to known peers.
- Set `SESSION_COOKIE_SECURE=true` and `CSRF_COOKIE_SECURE=true`.

HSTS:

- Enable `DJANGO_SECURE_SSL_REDIRECT=true` first.
- Set `DJANGO_SECURE_HSTS_SECONDS` to at least 3600 only after HTTPS is confirmed.
- Enable subdomains and preload only when all subdomains use HTTPS.

MySQL, Redis and Celery:

- Use MySQL 8 with the configured database user and a non-development password.
- Use Redis for cache, broker and result backend.
- Run Celery workers and beat with the configured schedule.

SMTP:

- Use a real SMTP backend; console and locmem backends are refused in production.

Media and static:

- Collect static files into `STATIC_ROOT`.
- Serve media from configured storage; keep private media outside the web root.
- Configure backups for database, media and private media.

TOTP and PII keys:

- Generate separate Fernet keys.
- Do not reuse development-derived keys.
- Keep old keys for rotation.

Backup and monitoring:

- Back up MySQL, media, private media and encryption keys.
- Monitor application logs, Celery, Redis, MySQL and payment webhook failures.
- Track request IDs for support.

## 6. Final test results

- Full Django suite (`DJANGO_ENV=test`): 807 passed, 3 skipped, 663.12 s.
- Browser regression suite (`DJANGO_ENV=test`): 18 passed, 151.06 s.
- WhatsApp tests: 54 passed.
- API authentication tests: 19 passed.
- Django system check: no issues.
- Migration drift check: no changes detected.
- Strict Bengali check: 968 strings, 968 translated.
- Production-like `check --deploy`: 0 security warnings, 28 total warnings (26 OpenAPI schema warnings plus 2 optional HSTS warnings).

## 7. Browser QA evidence

- Screenshots: `qa_artifacts/b2c_launch2/` and `qa_artifacts/redesign/`.
- Covered pages at 1440, 768 and 390 px, English and Bengali where applicable.
- No JavaScript errors recorded in the browser suite.
- Pages covered include login, signup, dashboard, My Trips, booking detail, quote detail, My Enquiries, account settings, notification preferences, inbox, search, home, destinations, packages and error pages.

## 8. Final Git status

- Branch: `freebuff/ece2a8e4f2c60ec51861a15a`
- HEAD: `c486bdb846b3b9d16e2acfc1ec5185b138a8da36`
- Tracked modified files: 55
- Untracked files: 62
- No tracked file deleted
- No commit, push, merge, deploy or production migration performed

Required source files include the WhatsApp backend, OTP, webhook, views, forms, templates, settings, middleware, permissions and token helpers. The required migration is `apps/notifications/migrations/0002_otpchallenge_verifiedphone_whatsappconsent_and_more.py`. Required tests include `tests/test_whatsapp.py`, `tests/test_whatsapp_ui.py`, `tests/test_browser_b2c.py`, `tests/test_customer_portal.py` and `tests/test_api_auth.py`. Required assets include `static/css/atlas-fonts.css` and the bundled fonts. Required documentation includes the B2C completion reports and WhatsApp architecture plan. QA artifacts under `qa_artifacts/`, `dump.rdb` and `DELIVERY/` remain local-only and ignored. Unrelated phase reports and archives should be excluded from this change set.

## 9. Launch suitability

- Public catalogue-only launch: SUITABLE, subject to production hosting and domain setup.
- Customer registration: SUITABLE in code, but email deliverability must be tested first.
- Enquiry-only operation: SUITABLE.
- Scheduled booking: SUITABLE in code, with sandbox payment clearly labelled.
- Live payment: NOT SUITABLE. The gateway is sandbox-only and no live credentials exist.
- Full transactional launch: NOT SUITABLE until legal content, real payment, production hosting, email, WhatsApp credentials and content are complete.
PY