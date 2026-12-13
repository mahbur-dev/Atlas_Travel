# B2C implementation progress

Date: 10 December 2026. No commit, push, merge, deploy or history change.
Baseline HEAD stays `c486bdb846b3b9d16e2acfc1ec5185b138a8da36`.

## 1. WhatsApp-first communication (new)

| Item | File |
| --- | --- |
| Consent, verified phone, OTP challenge, delivery log models | `apps/notifications/models.py` |
| Migration | `apps/notifications/migrations/0002_otpchallenge_verifiedphone_whatsappconsent_and_more.py` |
| Cloud API transport, template registry, phone normalisation, dry run | `apps/notifications/whatsapp.py` |
| OTP issue and verify service | `apps/notifications/otp.py` |
| Signed webhook, status updates, opt-out | `apps/notifications/webhooks.py` |
| Root route `/webhooks/whatsapp/` | `atlas/urls.py` |
| Configuration block and env names | `atlas/settings.py`, `.env.example` |
| Dispatcher integration | `apps/notifications/tasks.py` |
| Tests (28) | `tests/test_whatsapp.py` |

Behaviour:

- `WHATSAPP_ENABLED` defaults to false. Nothing is sent and no row is written
  while it is off.
- When enabled without a token, the service records `SKIPPED` rows (dry run), so
  the wiring can be proven before a WABA exists.
- Only an approved template is sent. A message is eligible only when the
  customer has a verified number **and** an active consent row.
- OTP: six digits from a CSPRNG, SHA-256 hash with a random selector, 5-minute
  TTL, single use, 3–5 attempts, 60-second resend window, daily cap.
- Webhook: `X-Hub-Signature-256` verified over the raw body with
  `hmac.compare_digest`; missing app secret fails closed; delivery statuses
  update the log; `STOP` revokes consent.
- The delivery log stores template variable **names** only, never values, so a
  log export cannot leak an amount or a reference.
- A provider failure marks the row `FAILED` and returns; the booking, payment
  and email copy are untouched.

Not done, and not claimed: no real message was sent, no template was submitted,
and no customer UI for entering an OTP exists yet.

## 2. Enquiry and quote notifications (new)

- `apps/quotes/services.py` now writes `enquiry.received` when an enquiry is
  created and `quote.proposed` when staff propose a quote, inside the same
  transaction.
- `apps/notifications/tasks.py` resolves a `QuoteRequest` or `Quote` payload, so
  the in-app row, the email and the WhatsApp template all reach the customer.
  Before this, both events were silently dropped.
- `templates/notifications/enquiry_received.txt` added; subject mapping updated.

## 3. Regression fixes from the redesign

| Defect | Cause | Fix |
| --- | --- | --- |
| Missing `alt=""` on images without alt text | Plate partial defaulted alt to the title | `_plate.html` now renders only the supplied alt |
| Designed image fallback class missing | Detail hero was rebuilt without it | `atlas-destination-hero-fallback` restored on the hero figure when no image exists |
| Attraction images not shown | Rebuilt section dropped them | Attraction plate added with its alt text |
| "Packages: 1" count missing | Replaced by a plural phrase | Card, index and hero now read "Packages: N", which also fixes "1 packages" |
| 2 SEO alt tests failing | Same alt default | Covered by the plate fix |

## 4. Pages restyled

- `templates/quotes/my_quotes.html` — ruled enquiry index with status, dates and
  quoted total.
- `templates/notifications/preferences.html` — table inside the summary surface,
  labelled checkboxes, WhatsApp explainer.
- `static/css/atlas.css` — enquiry row styles and small-screen behaviour.

## 5. Translations

`scripts/bn_travel.py` gained 7 strings (trip, gateway, enquiry copy, WhatsApp
copy, quote). Regenerated `.po` and `.mo`; strict check reports zero untranslated.

## 6. Testing summary

| Command | Result |
| --- | --- |
| `pytest tests/test_whatsapp.py` | 28 passed |
| `pytest -k "quote or notification or whatsapp or enquiry"` | 70 passed |
| `pytest tests/test_phase03d_b.py` | 16 passed |
| `pytest tests/test_destinations.py tests/test_bengali.py` | passed |
| `manage.py check` | no issues |
| `manage.py makemigrations --check --dry-run` | no changes |
| Full suite, `DJANGO_ENV=test` | see QA report |

Note: the suite must run with `DJANGO_ENV=test`. Under `DJANGO_ENV=dev` the
production throttle rates apply and unrelated API tests fail with HTTP 429.

## 7. Files changed in this phase

Modified: `apps/notifications/models.py`, `tasks.py`, `apps/quotes/services.py`,
`atlas/settings.py`, `atlas/urls.py`, `templates/partials/_plate.html`,
`templates/destinations/{_card,detail,list}.html`,
`templates/quotes/my_quotes.html`, `templates/notifications/preferences.html`,
`static/css/atlas.css`, `scripts/bn_travel.py`,
`locale/bn/LC_MESSAGES/django.{po,mo}`.

New: `apps/notifications/{whatsapp,otp,webhooks}.py`, the notifications
migration, `templates/notifications/enquiry_received.txt`,
`tests/test_whatsapp.py`, `docs/WHATSAPP_ARCHITECTURE_PLAN.md`, this report set.

`.env.example` now lists the empty WhatsApp variable names.
