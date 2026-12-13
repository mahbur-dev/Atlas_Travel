# B2C external dependencies

Date: 10 December 2026. Nothing here was invented or assumed to exist.

## 1. Legal pages — BLOCKING

The signup checkbox asks the customer to accept terms and a privacy policy. No
such page exists and no approved text was supplied. No placeholder was
published, because a fake policy is worse than a missing one.

Required, per document: final text, page slug, title, meta title, meta
description, effective date, version. If Bengali is required, Bengali text too;
otherwise state that English is shown on both locales.

| Document | Content that must be in it |
| --- | --- |
| Terms of Service | Booking contract, payment terms, cancellation and refund rules, traveller responsibility, visa and passport duty, liability limit, governing law |
| Privacy Policy | Data collected (name, email, phone, passport/identity, payment reference), purpose, legal basis, retention, processors, cross-border position, customer rights |
| Cancellation and refund summary | Must match the engine's configured penalty tiers exactly |
| Cookie notice | Only if cookies beyond session and CSRF are used |
| Company block | Legal entity, registration number, registered address, support email, phone, complaints contact |

Once supplied: add the routes, link the signup label and the footer, and add the
Bengali versions if provided.

## 2. WhatsApp Business Platform — BLOCKING for live messaging

Nothing is configured. The code path exists and runs in dry-run mode.

1. Meta Business portfolio with two admins, plus business verification
   (registration documents, address, website on the same domain, business email).
2. Meta app of type Business with the WhatsApp product.
3. WhatsApp Business Account linked to the portfolio.
4. A business phone number that is not on the consumer WhatsApp app.
5. Display name approval for the brand.
6. Payment method on the WABA.
7. System user with a long-lived token scoped to the WABA.
8. Templates submitted and approved: one authentication template for OTP and one
   utility template per event, in English and Bengali.

Then set these in the deployment secret store, never in the repo:
`WHATSAPP_ENABLED=true`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_BUSINESS_ACCOUNT_ID`,
`WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_APP_SECRET`, `WHATSAPP_WEBHOOK_VERIFY_TOKEN`,
`WHATSAPP_SUPPORT_NUMBER`, plus `WHATSAPP_AUTH_TEMPLATE` if the approved name
differs.

Webhook URL to register in the Meta app: `https://<domain>/webhooks/whatsapp/`
with the same verify token. Subscribe to `messages` field events.

Product decisions still open: login OTP policy, whether a phone is mandatory at
signup, reminder timing, support staffing hours, monthly spend cap.

## 3. Email delivery — BLOCKING for production email

Development uses the console backend. Needed: SMTP host, port, user, password,
TLS mode, `DEFAULT_FROM_EMAIL`, and SPF/DKIM records for the sending domain.
Until then, verification and reset links only appear in the server log.

## 4. Payments — BLOCKING for real money

Only the sandbox gateway exists. Needed: a live gateway account, credentials,
a public TLS callback URL, and a signed test transaction in staging. Amounts,
rules and status transitions must not change.

## 5. Content — BLOCKING for a polished launch

- 2 destination hero images and alt text (English and Bengali).
- 2 package hero images and alt text.
- At least 3 travel guides with body, image, author and Bengali versions.
- The 2027 B2C price book and departure schedule for dates beyond 3 Feb 2027.
- Recommended image size: 1600×900, under 300 KB, licence cleared.

Until then every image slot shows a typographic plate with the place name. This
is deliberate: no stock or generated photo was added to pretend the catalogue is
complete.

## 6. Infrastructure — BLOCKING for deployment

- Production domain, DNS and TLS certificate.
- `ATLAS_SITE_URL` set to the canonical origin (verification links use it).
- Production database, `DJANGO_ENV=prod`, strong `DJANGO_SECRET_KEY`,
  `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `DJANGO_SECURE_SSL_REDIRECT`,
  `DJANGO_SECURE_HSTS_SECONDS`, trusted proxy list.
- Redis for cache, Celery broker and result backend; Celery worker and beat.
- Media storage and cache policy.
- Log aggregation, uptime check on `/healthz/` and `/readyz/`.
- Backup and restore rehearsal.

## 7. Decisions carried over

- D-B2C-05: status labels stay English on Bengali pages. Option A (translated
  enums with migrations) remains available but was not taken.
- Pricing policy approval is still pending per `docs/PRICING_POLICY_APPROVAL.md`.
