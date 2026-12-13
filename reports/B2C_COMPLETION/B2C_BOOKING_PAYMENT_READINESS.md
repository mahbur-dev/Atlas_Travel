# Booking and payment readiness (B2C)

Date: 2026-12-11
Scope: the scheduled booking flow, the ON_REQUEST enquiry flow, and the
sandbox payment path. No live gateway exists and none was invented.

## What ships

| Piece | Where | State |
|---|---|---|
| Gateway adapter boundary | `apps/payments/gateways.py` | `SandboxGateway` only. `get_gateway()` raises for any other code, so a typo cannot silently produce a "live" gateway. |
| Payment page | `/payments/sandbox/<reference>/` | Login required, CSRF protected, ownership checked (another customer's payment returns 404). |
| Webhook (HTML) | `/payments/webhook/<gateway>/` | `csrf_exempt` (a gateway has no cookie), POST only, unknown gateway → 404, bad JSON → 400, HMAC checked. |
| Webhook (API) | `/api/v1/payments/webhook/...` | HMAC over the **raw body** plus a timestamp replay window (`API_WEBHOOK_TOLERANCE_SECONDS`, −60 s future skew). |
| Event store | `PaymentEvent` | `event_id` is unique per gateway, so a replay is `IGNORED_DUPLICATE`, never applied twice. |
| Confirmation | `_post_payment_state` | Full payment with a live inventory hold confirms the booking. Full payment with a lost hold moves to `PAYMENT_RECEIVED_UNFULFILLED` and creates a refund. Partial payment emits `payment.pending`. |
| Refunds | `create_refund`, `refundable_balance/available` + reserved pending requests | Overpayment and lost inventory create refunds automatically; concurrent requests cannot spend the same balance twice. |
| Customer messages | Outbox `payment.event`, `payment.pending`, `payment.fulfilment_failed` → dispatcher | Email and in-app now; WhatsApp only when enabled, consented and configured. |

## Callback security, verified by reading the code

1. `gateway.verify_webhook(payload, signature)` runs before any event row is
   written. The sandbox adapter signs `event_id|payment_reference|status|amount|currency`
   with HMAC-SHA256 and compares with `hmac.compare_digest`.
2. A missing signature is rejected with a logged reason.
3. The amount in the payload must equal the stored payment amount, and the
   currency must match, or the event becomes `REQUIRES_RECONCILIATION`. Money is
   never applied on a mismatch.
4. The success handler locks the payment row with `select_for_update`, so two
   callbacks cannot both allocate.
5. A failure after a success is `IGNORED_STALE` and logged; it cannot un-confirm
   a paid booking.

Known limit: the HTML webhook has no timestamp replay window. A replay is
neutralised by the unique `event_id` (no double credit), but it is not rejected
at the door. The API webhook does reject it. A real gateway should be wired to
the API webhook path or the timestamp check should be added to the HTML path
before that path is used with a live provider.

## What the customer sees

- **Scheduled booking**: package → travellers → booking created with an
  inventory hold → "Pay in sandbox gateway" → sandbox page with clearly labelled
  success/failure buttons → back to the booking. On success the page says the
  trip is confirmed; on partial payment it says confirmation is pending; on a
  duplicate or stale callback it says the payment was already processed.
- **ON_REQUEST**: the departure is `ON_REQUEST`. The booking page states that no
  payment is due until a travel designer confirms. The enquiry notification
  (`enquiry.received`) and quote notification (`quote.proposed`) now go through
  the same dispatcher.
- **Sandbox banner**: every page shows "Sandbox mode — payments are simulated
  locally. No real money moves." while `PAYMENT_GATEWAY=sandbox`. No page claims
  a live gateway.

## Deliberately not changed

- Prices, pricing snapshots, cancellation tiers, the service fee, the payment
  window and the hold extension rules.
- `PAYMENT_GATEWAY` defaults to `sandbox`.
- No live provider, no credentials, no production migration.

## Readiness

| Question | Answer |
|---|---|
| Can a customer book and "pay" end to end in the sandbox? | Yes. Covered by the browser suite (scheduled booking) and the API tests. |
| Is real money possible with this code? | No. Only the sandbox adapter exists. |
| Is the callback path safe to expose to a third party today? | The API path yes. The HTML path needs the timestamp check before a live provider calls it. |
| Is a live gateway ready? | **BLOCKED**. Needs provider selection, credentials, webhook allow-list, reconciliation owner and a finance sign-off. |
