# WhatsApp-first customer communication — discovery and architecture plan

Status: proposal only. Read-only discovery. No source file, dependency, migration,
provider, credential, template or message was created or changed.

Date: 10 December 2026.

---

## A. Existing communication architecture

### A.1 What exists today

| Layer | Implementation | File |
| --- | --- | --- |
| Event capture | `OutboxEvent` transactional outbox, written inside the same transaction as the business change | `apps/core/models.py` |
| Event producers | bookings and payments services, through a local `_outbox()` helper | `apps/bookings/services.py`, `apps/payments/services.py` |
| Dispatcher | Celery task `apps.notifications.tasks.dispatch_outbox`, beat every 60 s | `apps/notifications/tasks.py`, `atlas/settings.py` |
| Channel abstraction | `NotificationChannel` enum (email, inapp, sms, whatsapp) and `CHANNELS` adapter map | `apps/notifications/models.py`, `apps/notifications/channels.py` |
| In-app inbox | `Notification` rows, unique `(user, dedup_key)` | `apps/notifications/models.py` |
| Preferences | `NotificationPreference` per user, channel and event type | `apps/notifications/models.py`, `apps/notifications/views.py` |
| Body templates | Plain-text email bodies, English and Bengali | `templates/notifications/*.txt`, `templates/notifications/bn/*.txt` |
| Delivery retry | `MAX_ATTEMPTS = 5`, exponential backoff in minutes, `last_error` kept | `apps/notifications/tasks.py` |
| Queue | Celery with Redis broker, beat schedule already defined | `atlas/celery.py`, `atlas/settings.py` |

### A.2 Events already emitted

`booking.created`, `booking.confirmed`, `booking.cancelled`, `booking.<status>`,
`payment.pending`, `payment.succeeded`, `refund.initiated`, `refund.completed`,
plus internal payment events (`payment.event`, `payment.unmatched`,
`payment.stale_failure`, `payment.fulfilment_failed`) that the dispatcher
deliberately ignores.

`handle_event` maps eight of these to an email subject and body template and
writes one in-app notification when the preference allows it. Everything else
is dropped.

### A.3 Channels in practice

- **Email** — real. Django mail backend, `DEFAULT_FROM_EMAIL`, English or Bengali
  body by `user.locale`. Sends happen inside the Celery task, never in the
  request.
- **In-app** — real. Deduplicated by `dedup_key`.
- **SMS** — stub. `SmsChannel.send` logs and returns `False`.
- **WhatsApp** — stub. `WhatsAppChannel.send` logs and returns `False`.

No provider SDK, no provider credential, no webhook endpoint, no delivery-status
table. `grep` finds no Twilio, Meta, 360dialog or Infobip code anywhere.

### A.4 Authentication and account security

| Concern | Current state |
| --- | --- |
| Identity | Email + password only. Email is the `USERNAME_FIELD` and is unique. |
| Phone | `User.phone` is free text, max 24, blank allowed. Never verified. |
| Booking phone | `Booking.contact_phone` free text, blank allowed. |
| Email verification | `EmailVerificationToken`: random selector + secret, SHA-256 of the secret, single use, 48 h TTL, emailed link built from `ATLAS_SITE_URL`. Enforced at checkout by `assert_email_verified`. |
| Password reset | Django `PasswordResetView` family at `/accounts/password/reset/`, email link with `PASSWORD_RESET_TIMEOUT`. |
| Second factor | TOTP only (`TOTPDevice`, encrypted secret, recovery codes). `MFA_ENFORCED` defaults true. No SMS or WhatsApp factor. |
| Login throttling | Per-account and per-IP progressive lockout in cache, trusted-proxy aware. |
| OTP | None. No OTP model, no code hashing, no attempt counter, no resend window. |

### A.5 Gaps in the current design

1. `handle_event` is email-centric: it resolves `booking.contact_email`, renders
   a text body and calls `send_mail`. It has no template concept, no message
   variable set and no per-channel rendering.
2. Channel adapters take already-rendered `title`/`body`. A WhatsApp template
   needs named variables and an approved template name, so the adapter inputs
   are the wrong shape.
3. No phone verification, no OTP store, no consent record, no delivery log, no
   provider webhook handling.
4. No reminder scheduling. `CELERY_BEAT_SCHEDULE` has holds, allotments and
   outbox only.
5. `quote.proposed` exists as an email subject but no service emits it. Quote
   proposal only writes an audit row.
6. Staff have no outbound WhatsApp support path and there is no support contact
   page; the footer shows `support@atlas.local`.

---

## B. Missing WhatsApp capabilities

| # | Requirement | Missing pieces |
| --- | --- | --- |
| 1 | Signup phone verification (OTP) | Verified-phone field and timestamp, OTP model, send/verify service, resend and rate limits, UI step |
| 2 | Login OTP | Policy decision (who must use it), OTP challenge on the login path, session binding, recovery when delivery fails |
| 3 | Password reset by WhatsApp | Reset-token delivery channel choice, new token store or reuse of the email token pattern, WhatsApp-first view |
| 4 | Booking confirmation | Utility template, variable mapping, send on `booking.confirmed` |
| 5 | Payment confirmation / receipt | Receipt URL or PDF link, utility template, send on `payment.succeeded` |
| 6 | Booking cancellation | Utility template on `booking.cancelled`, plus refund state wording |
| 7 | ON_REQUEST enquiry confirmation | New event from the quote/enquiry service; today no event exists |
| 8 | Quote received | New event on quote proposal (`quote.proposed` is already a subject stub) |
| 9 | Booking and travel reminders | Scheduled tasks at T-7/T-2/T-0, per-booking idempotency, quiet hours |
| 10 | Important trip updates | Staff-triggered utility template from the booking detail screen, with audit |
| 11 | Customer support contact | Outbound link to a staffed WhatsApp number, inbox/handoff decision, reply window handling |

Cross-cutting missing pieces: consent records, template registry mapped to
locales, delivery-status webhook, per-message cost logging, kill switch,
feature flag per channel and per event.

---

## C. Recommended provider and integration architecture

### C.1 Provider choice

Use the **official WhatsApp Business Platform**, not WhatsApp Web or any browser
automation. Two valid shapes:

1. **Meta WhatsApp Cloud API direct** (recommended first).
   - Graph API `POST /{phone-number-id}/messages`.
   - No per-message platform markup; Meta's published rates apply.
   - Webhooks delivered to our own endpoint.
   - Needs a system user token, Meta app, WABA, verified business and approved
     display name.
   - Downside: we own template management, 24-hour window logic, retry and
     quality monitoring.
2. **An official Business Solution Provider** (Twilio, 360dialog, Infobip,
   Gupshup, Wati and similar).
   - Faster onboarding, local support and invoicing, sometimes local payment
     methods.
   - Costs more per message and adds a vendor dependency.

Recommendation: build against Cloud API behind the existing adapter interface.
Keep the adapter narrow so a BSP can replace the transport later without
touching business code. The adapter is already the right seam; nothing else
needs to know the provider.

### C.2 Where WhatsApp fits into the current design

```
business service  →  OutboxEvent (inside the transaction, unchanged)
                          │
                    dispatch_outbox (Celery, existing)
                          │
                    NotificationRouter  (new, thin)
                    ├── inapp adapter   (existing)
                    ├── email adapter   (existing)
                    └── whatsapp adapter (new: template + variables)
                              │
                        WhatsAppClient  (Graph API, signed webhook back)
                              │
                        WhatsAppMessage (delivery log, status, cost)
```

Rules:

- The outbox stays the only place a notification is born. No provider call is
  ever made inside a booking or payment transaction.
- `handle_event` gains a template mapping instead of growing more `if`s. Email
  keeps its text template; WhatsApp gets a template name plus an ordered
  variable list, rendered from the same context.
- Failures stay inside the dispatcher. The booking is already committed before
  any send attempt, so a provider outage cannot reverse a payment or a booking.
- Every send is recorded with provider message id, status and cost so support
  can answer "did the customer get it?".

### C.3 New data model (proposal, not built)

| Model | Purpose |
| --- | --- |
| `PhoneVerification` | Verified phone per user: E.164 number, verified_at, method, provider message id |
| `OtpChallenge` | Purpose (SIGNUP, LOGIN, RESET, PHONE_CHANGE), hashed code, phone, user, expires_at, attempts, consumed_at, request_ip |
| `WhatsAppConsent` | user, phone, consent text version, source, granted_at, revoked_at, opt-out keyword handling |
| `WhatsAppMessage` | direction, template, locale, provider id, status, error code, cost, redacted variables |
| `WhatsAppTemplate` | name, locale, category, status (approved/pending/rejected), variable order |

No OTP or reset secret is stored in clear text. Only a hash, the same pattern
already used for `EmailVerificationToken`.

---

## D. Required owner accounts, credentials and decisions

### D.1 Accounts and access

1. Meta Business portfolio (Business Manager) for the company, with two admins.
2. Meta app of type Business, with the WhatsApp product added.
3. WhatsApp Business Account (WABA) linked to that portfolio.
4. A business phone number that can receive SMS or a voice call for verification
   and is **not** currently registered with the consumer WhatsApp app. A new
   number is cleaner than migrating an existing one.
5. Business verification: legal name, address, business registration documents,
   website with matching domain, and a business email on the same domain.
6. Display name approval for the brand name shown to customers.
7. A system user with a long-lived token, scoped to the WABA only.
8. A payment method on the WABA for per-message billing.

### D.2 Secrets to add later (never committed)

`WHATSAPP_ENABLED`, `WHATSAPP_PROVIDER`, `WHATSAPP_PHONE_NUMBER_ID`,
`WHATSAPP_BUSINESS_ACCOUNT_ID`, `WHATSAPP_ACCESS_TOKEN`,
`WHATSAPP_APP_SECRET`, `WHATSAPP_WEBHOOK_VERIFY_TOKEN`,
`WHATSAPP_API_VERSION`, plus per-locale template names and the support number.
Store them in the deployment secret store, not in the repository.

### D.3 Product decisions the owner must make

1. **Login OTP**: replace password login for customers, or keep password and
   use WhatsApp only for verification and recovery, or require OTP only on a
   new device? Recommendation: keep password, add verified phone and WhatsApp
   recovery first. Replace login later if the data supports it.
2. **Phone as identity**: is a verified phone mandatory at signup, or optional
   until checkout? Recommendation: optional at signup, required at checkout.
3. **Fallback order**: if WhatsApp fails, send email, then SMS, then show a
   staff callback request? Recommendation: email fallback always, no SMS until
   a second provider is contracted.
4. **Consent wording** and whether marketing messages will ever be sent. This
   plan assumes transactional only.
5. **Support model**: a staffed WhatsApp inbox with 24-hour reply expectations,
   or a link to a human number that is answered during business hours only?
6. **Reminder timing**: 7 days, 2 days and the morning of departure? Local time
   is Asia/Dhaka.
7. **Budget cap** per month and the alert threshold.

---

## E. Phased implementation plan

Each phase ends with tests, a feature flag, and no change to booking or payment
outcomes. No phase sends a real message until the owner turns the flag on.

**Phase 0 — owner unblockers (no code).**
Business verification, WABA, number, display name, payment method, template
submissions, consent wording. Blocks everything external.

**Phase 1 — transport and safety rails.**
Provider client, template registry, `WhatsAppMessage` delivery log, webhook
endpoint with `X-Hub-Signature-256` verification, idempotent send, kill switch,
dry-run mode that renders and logs but does not send. Unit tests with a fake
transport. No template goes live yet.

**Phase 2 — phone identity.**
E.164 normalisation, verified-phone field, `OtpChallenge`, signup verification
step, phone change flow, consent record, resend and rate limits. Authentication
templates only. Existing email signup keeps working while the flag is off.

**Phase 3 — transactional messages.**
Booking confirmation, payment receipt, cancellation, enquiry received, quote
received. Utility templates, English and Bengali, one template name per locale.
Wire into the existing outbox events; add the missing enquiry and quote events.
Email stays on as fallback and as the archive copy.

**Phase 4 — recovery and login.**
Password reset over WhatsApp with a single-use expiring link, and login OTP for
the policy decided in D.3. Safe fallback path if delivery fails.

**Phase 5 — reminders and trip updates.**
Scheduled reminder task with per-booking idempotency and quiet hours, plus a
staff action on the booking screen for trip updates. Audit row per send.

**Phase 6 — support and reporting.**
Support entry point, inbound message handling, delivery and cost dashboard,
quality-rating monitoring, and alerting on template rejections or rising
failures.

Rough effort: Phase 1–2 is the bulk of the engineering; Phase 3 is mostly
template drafting and mapping; Phase 4 touches the most sensitive code and needs
a security review.

---

## F. Security, compliance and fallback

1. **Opt-in and consent.** Record consent before any business-initiated message:
   who, which phone, the exact wording version, timestamp, source screen, IP.
   Honour an inbound "STOP" by revoking consent and blocking all non-essential
   templates. OTP the user requested is not marketing, but still record it.
2. **Verified numbers only.** E.164, normalise on input, verify by OTP before
   use for account recovery. Never let a recovered account point at an
   unverified number.
3. **OTP hygiene.** Six digits, CSPRNG, hashed at rest, 5-minute TTL, single use,
   maximum 5 attempts per challenge, resend cooldown 60 s, per-phone and per-IP
   daily caps, constant-time comparison, no code in logs or analytics. Bind a
   challenge to its purpose and to the user or signup attempt.
4. **Reset safety.** Reuse the selector-plus-secret pattern already proven for
   email verification: single use, short TTL, hashed secret, link built from
   `ATLAS_SITE_URL`, absolute expiry, and invalidate all other open reset tokens
   for that user on success.
5. **No sensitive data in logs or templates.** Message bodies stay out of
   application logs. Log the template name, provider id, status and a redacted
   variable set. Never put passport, card, password or full address data in a
   WhatsApp message. Booking reference and amount are acceptable.
6. **Webhook verification.** Verify `X-Hub-Signature-256` with the app secret
   over the raw body, reject unknown phone-number ids, deduplicate on provider
   message id, and return 200 fast while processing asynchronously.
7. **Failures and retries.** Keep the existing bounded retry with backoff. Treat
   permanent provider errors (invalid number, template rejected, opted out) as
   terminal and mark them for staff review instead of retrying forever. Alert
   when failure rate crosses a threshold.
8. **Safe fallback.** Email remains the default fallback for every event, and
   the in-app inbox always carries the same information. If both fail, the My
   Trips page and a staff callback route still give the customer the facts. No
   authentication flow may depend on WhatsApp alone: password login and emailed
   reset stay available, and recovery codes stay for staff and MFA users.
9. **Business logic untouched.** Notification sending stays inside the outbox
   dispatcher, after commit. No send result may change a booking status, a
   payment status, a price, ownership or an enquiry's ON_REQUEST behaviour.
   A failed send must not fail the transaction, and must not trigger a retry of
   the business operation.
10. **Template discipline.** Only approved templates for business-initiated
    messages. Free-form replies only inside the 24-hour customer service window.
    Track template status and locale coverage; a missing Bengali template must
    fail over to English, not to a raw text body.
11. **Cost and abuse control.** Per-message cost recorded per send. Daily spend
    cap, anomaly alert, and per-number send caps so a loop cannot drain budget.
12. **Data protection.** Phone numbers and consent records are personal data.
    Restrict access to staff roles, add them to the existing retention and
    deletion path, and include them in any data export for a customer request.

---

## Open items for the owner

- Business verification documents and a decision on the WhatsApp number.
- Answers to the seven product decisions in D.3.
- Monthly budget cap.
- Approval to start Phase 1.
