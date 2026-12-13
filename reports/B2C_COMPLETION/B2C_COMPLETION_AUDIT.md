# B2C completion audit — reconciled state

Date: 10 December 2026. Baseline: branch `freebuff/ece2a8e4f2c60ec51861a15a`,
HEAD `c486bdb846b3b9d16e2acfc1ec5185b138a8da36`, 63 changed or untracked paths,
nothing staged. Every statement below was checked against the code, not taken
from an older report.

## 1. What the older reports said, and what is true now

| Older claim | Current code | Verdict |
| --- | --- | --- |
| Customer portal, grouped My Trips, status filter and independent pagination are done | `apps/bookings/views.py` groups by status, pages each group, keeps `?status=` and legacy `?page=`, shows the filtered empty state | **PASS** |
| Must-change-password policy is enforced on web and API | Shared exact-prefix allow list used by middleware and DRF permission; password change and reset bump `token_version` | **PASS** |
| Notification system is "email only" | In-app plus email plus four channel adapters, outbox and Celery retry already existed; SMS and WhatsApp were no-op stubs | **PASS (with note)** |
| WhatsApp does not exist | Confirmed: no provider, no credentials, no OTP, no consent, no delivery log, no webhook | **PARTIAL → implemented this phase** |
| Quote and enquiry notifications reach the customer | No `enquiry.received` event existed and `quote.proposed` was never emitted; the dispatcher dropped payloads without a booking | **Fixed this phase** |
| Premium redesign complete | Home, destinations, packages, guides and booking pages redesigned; auth, quote and notification pages still carried the old markup | **PARTIAL** |
| Terms and Privacy exist | No legal route, no template, no approved text anywhere in the repo | **BLOCKED** |
| Bengali is complete | 895 strings extracted, all translated; enum status labels remain English by prior decision D-B2C-05 | **PARTIAL by design** |

## 2. PASS — implemented and verified

- Signup, login, logout, email verification, password reset and password change,
  with MFA and session policy unchanged.
- Customer ownership: bookings, quotes, documents and notifications are always
  scoped to `request.user`.
- Scheduled booking: package → departure → booking → sandbox payment → confirm →
  My Trips.
- ON_REQUEST flow: enquiry request → enquiry detail → staff quote → customer
  accept. No instant pay path exists for an enquiry.
- Payment success and failure handling, refunds, idempotency and webhook
  signature checks.
- Grouped My Trips, status filtering, independent per-group pagination.
- In-app notification inbox, deduplicated by `(user, dedup_key)`.
- Outbox dispatch with bounded retry; a failed send never touches the business
  transaction.
- SEO, sitemap, robots, hreflang, Bengali UI and bundled local fonts.
- Redesigned home, destination list and detail, package list and detail, guide
  list, guide detail, guide card, payment step, sandbox gateway, dashboard,
  My Trips, My Enquiries, notification preferences.

## 3. Incomplete but launch-critical — fixed in this phase

1. **No WhatsApp capability.** Added consent, verified-phone and OTP models,
   Cloud API transport with template registry, delivery log with status
   webhook, signed webhook verification and opt-out handling. Disabled by
   default until a WABA exists.
2. **No enquiry or quote notification.** Added the `enquiry.received` and
   `quote.proposed` outbox events and taught the dispatcher to resolve a
   `QuoteRequest` or `Quote`, so confirmation and quote-ready messages actually
   reach the customer.
3. **Template regressions from the redesign.** The designed image fallback,
   alt-text semantics, attraction images and the per-destination package count
   had been dropped. Restored, with the plural bug ("1 packages") fixed.
4. **Enquiry list and notification preferences were unstyled tables.** Rebuilt
   to the Atlas system.

## 4. Incomplete but non-blocking

- Auth pages (login, signup, password reset) and booking detail still use the
  older card layout, though they inherit the new tokens, type and controls.
- Quote detail page is unchanged.
- Hotel list and detail pages are unchanged (standalone module preserved).
- Notification preference labels for statuses are English on Bengali pages
  (decision D-B2C-05, not reversed).
- Dashboard loads all bookings to compute counts; fine at current volume.
- No account activity or session list.
- No customer-facing phone verification screen. The OTP service and consent
  API exist and are tested, but there is no page to enter a code yet.

## 5. BLOCKED — external input required

- Terms of Service, Privacy Policy, cookie notice and the cancellation/refund
  policy text are not supplied. No route, no template, no placeholder was
  invented.
- WhatsApp Business Account, phone number, Meta Business verification, approved
  templates and API credentials do not exist. The integration runs in dry-run
  mode and no real message was sent.
- No live payment gateway account. Only the sandbox gateway exists.
- No production SMTP provider, domain or TLS. Email is console in development.
- No owned travel photography. Only `qa.png` placeholders exist; cards render
  typographic plates instead of fabricated images.
- No published travel guides (zero records).

## 6. NOT REQUIRED — outside the approved B2C scope

- Reviews and ratings.
- Account deletion, email change, data export.
- Live flight booking, standalone hotel-room booking, supplier inventory.
- B2B agency pricing, KYC, credit and settlement.
- Central `MediaAsset` library and created_by/updated_by foreign keys (rejected).
- Bengali SEO fields (skipped) and editorial/publication gates (deferred).
- Second authentication, notification or booking system.

## 7. Conflicts with earlier owner decisions

None were found. The WhatsApp work reuses the existing outbox and channel
adapter instead of building a new notification system, and it does not touch
booking, payment, pricing or ON_REQUEST behaviour.
