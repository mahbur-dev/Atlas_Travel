# SSLCommerz payment integration

Status: **sandbox adapter implemented; live mode is not activated**. No real
payment is sent or captured in this workspace. The owner must approve live
credentials and live activation separately.

## Architecture

The existing payment ledger stays authoritative:

- `apps/payments/gateways.py` contains the adapter boundary, `SandboxGateway`
  and `SSLCommerzGateway`.
- `apps/payments/services.py` creates one `Payment` row, records provider events
  as `PaymentEvent` rows, and reuses the existing idempotent allocation,
  booking confirmation, refund and audit services.
- The browser success, failure and cancel callbacks are at
  `/payments/sslcommerz/callback/success/`, `/fail/` and `/cancel/`.
- The provider IPN is at `/payments/sslcommerz/ipn/`.
- The browser callback is never trusted on its own. A success is applied only
  after the server calls the SSLCommerz Order Validation API and checks the
  transaction id, amount and currency.

## Environment variables

Set these in the deployment environment or the server `.env`. Do not commit
real credentials. Do not create or edit the local `.env` from this repository.

| Variable | Purpose |
| --- | --- |
| `PAYMENT_GATEWAY=sslcommerz` | Select the SSLCommerz adapter instead of the local sandbox adapter. |
| `SSLCOMMERZ_MODE=sandbox` | Select the sandbox endpoints. Use `live` only after separate owner approval and live credentials. |
| `SSLCOMMERZ_STORE_ID` | SSLCommerz store id (sandbox store first). |
| `SSLCOMMERZ_STORE_PASSWORD` | SSLCommerz store password (sandbox store first). |
| `SSLCOMMERZ_TIMEOUT_SECONDS=15` | API timeout in seconds, 1 to 120. |
| `SSLCOMMERZ_CALLBACK_RATE=120/min` | Per-source-address rate limit for public browser callbacks. |
| `SSLCOMMERZ_IPN_RATE=120/min` | Per-source-address rate limit for public IPN requests. Keep this budget generous enough for provider retries. |
| `ATLAS_SITE_URL=https://atlastravel.mahburrahman.online` | Canonical public origin used to build callback and IPN URLs. Live mode requires HTTPS. |

The adapter selects these endpoints from `SSLCOMMERZ_MODE`:

- Sandbox session: `https://sandbox.sslcommerz.com/gwprocess/v4/api.php`
- Sandbox validation: `https://sandbox.sslcommerz.com/validator/api/validationserverAPI.php`
- Live session: `https://securepay.sslcommerz.com/gwprocess/v4/api.php`
- Live validation: `https://securepay.sslcommerz.com/validator/api/validationserverAPI.php`

Keep `SSLCOMMERZ_MODE=sandbox` until the owner approves live activation.

## Provider setup

1. Create or open an SSLCommerz **sandbox** store in the provider dashboard.
2. Copy the sandbox store id and store password into the server environment
   variable names above. Do not paste them into a committed file or a chat.
3. Keep `PAYMENT_GATEWAY=sslcommerz` and `SSLCOMMERZ_MODE=sandbox`.
4. Run the verification steps in the final report and make one sandbox test
   payment from a staging or development checkout. Confirm the callback and IPN
   are reachable and the booking changes state only after validation.
5. For live activation later, the owner must provide live credentials, approve
   the change, and separately set `SSLCOMMERZ_MODE=live`.

## Security checks implemented

- Session creation uses the provider hosted checkout page; the checkout URL is
  accepted only when it uses HTTPS on the expected SSLCommerz host.
- `tran_id` is the unique Atlas payment reference, so it maps to one existing
  `Payment`.
- Success requires server-side validation. The adapter verifies transaction id,
  amount, currency and, when SSLCommerz returns it, `store_id` before the ledger
  changes.
- Merchant binding uses the mandatory authenticated `store_id` and
  `store_passwd` fields in the Order Validation API request. The official
  validation response may omit `store_id`; when it is present it must match the
  configured store id.
- Unverified fail/cancel callbacks without a `val_id` never change payment
  state. They are stored as `payment.reconciliation` evidence only. Validated
  provider failures may still move the payment to failed.
- Failed, cancelled, invalid, pending and risk-level results do not confirm a
  booking. Missing, empty or unparseable `risk_level` values go to manual
  review. Only explicitly recognized safe values can proceed automatically.
  Risk-level payments stay pending and create a `payment.manual_review` outbox
  event for manual verification.
- Public callback and IPN endpoints have per-source-address rate limits. A
  limited request returns HTTP 429 with `Retry-After` before any outbound
  validation call or state change. Accepted requests always run full provider
  validation. Normal provider retries stay inside the default allowance.
- Duplicate callbacks and IPNs reuse `PaymentEvent` uniqueness and the existing
  idempotent allocation path. Replayed successes do not allocate twice.
- Provider timeouts and malformed responses return a retryable failure and leave
  the payment pending.
- Cross-gateway callbacks are rejected. The local sandbox page rejects
  non-sandbox payments.
- Provider requests enforce HTTPS and TLS 1.2 or higher.
- Store credentials are sent only in server-side provider requests. They are
  not stored in `Payment.raw_response` and are not written to logs.
- No user-supplied redirect URL is accepted. Callback URLs come from
  `ATLAS_SITE_URL`.

Automated SSLCommerz tests use mocked provider HTTP responses only. No real
transaction is made.

## Other launch configuration

### SMTP email

Production already refuses the console, locmem and dummy email backends. Set:

```dotenv
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=mail.example.com
EMAIL_PORT=587
EMAIL_USE_TLS=true
EMAIL_USE_SSL=false
EMAIL_HOST_USER=no-reply@example.com
EMAIL_HOST_PASSWORD=<mailbox password>
DEFAULT_FROM_EMAIL=Atlas <no-reply@example.com>
```

Owner action: provide the real SMTP mailbox and its credentials. No email is
sent in this workspace.

### SQLite database path and backups

`DJANGO_DB_PATH` is already supported and production refuses a path under a
public directory, static root or media root. Keep the database outside
`public_html`.

```dotenv
DJANGO_DB_ENGINE=sqlite
DJANGO_DB_PATH=/home/mahburra/repositories/Atlas_Travel/db.sqlite3
SQLITE_BUSY_TIMEOUT=30
```

Create a consistent online backup and check the backup copy separately:

```bash
.venv/bin/python scripts/sqlite_backup.py --keep 14
cp backups/atlas-YYYYMMDDTHHMMSSZ.sqlite3 /tmp/atlas-integrity-check.sqlite3
.venv/bin/python -c "import sqlite3; c=sqlite3.connect('file:/tmp/atlas-integrity-check.sqlite3?mode=ro', uri=True); print('integrity:', c.execute('PRAGMA integrity_check').fetchone()[0]); print('tables:', c.execute(\"SELECT count(*) FROM sqlite_master WHERE type='table'\").fetchone()[0])"
```

Verify a restore on a separate copy, never over the live database:

```bash
cp backups/atlas-YYYYMMDDTHHMMSSZ.sqlite3 /tmp/atlas-restore-drill.sqlite3
DJANGO_DB_PATH=/tmp/atlas-restore-drill.sqlite3 .venv/bin/python manage.py migrate --check
```

Copy backups off the server on a schedule. A backup on the same disk is not a
backup.

### Persistent media

Public uploads and private KYC documents can be placed on persistent storage
with explicit paths:

```dotenv
DJANGO_MEDIA_ROOT=/home/mahburra/repositories/Atlas_Travel/media
DJANGO_PRIVATE_MEDIA_ROOT=/home/mahburra/repositories/Atlas_Travel/private_media
```

`DJANGO_PRIVATE_MEDIA_ROOT` must never be linked into `public_html`. Production
startup rejects private media that equals or sits inside `MEDIA_ROOT`,
`STATIC_ROOT` or `STATICFILES_DIRS`. It also rejects public or private media
paths under `public_html`, `public`, `www` or `htdocs`. Back up both directories;
encrypt private-document backups.

### Celery and Redis outbox worker

The notification outbox is dispatched by
`apps.notifications.tasks.dispatch_outbox`.

With Redis and Celery:

```dotenv
REDIS_URL=redis://127.0.0.1:6379/0
CELERY_BROKER_URL=redis://127.0.0.1:6379/1
CELERY_RESULT_BACKEND=redis://127.0.0.1:6379/2
CELERY_TASK_ALWAYS_EAGER=false
```

```bash
.venv/bin/celery -A atlas worker -l info --concurrency=2
.venv/bin/celery -A atlas beat -l info
```

Without Redis on cPanel, keep `CELERY_TASK_ALWAYS_EAGER=true` and schedule the
existing task from cron at least once per minute:

```bash
.venv/bin/python manage.py shell -c "from apps.notifications.tasks import dispatch_outbox; print(dispatch_outbox())"
```

Owner action: choose Redis/Celery or the scheduled-command option and enable
it on the server.

### Legal pages

The CMS currently holds editorial travel guides only; it has no approved legal
page content. The footer and signup links remain hidden while these values are
empty:

```dotenv
ATLAS_TERMS_URL=
ATLAS_PRIVACY_URL=
ATLAS_REFUND_POLICY_URL=
```

Owner approval is required for the terms, privacy and refund policy text and
URLs. Do not invent legal commitments or publish placeholder policies.
