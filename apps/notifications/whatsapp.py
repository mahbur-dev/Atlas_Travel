"""Official WhatsApp Business Platform transport (Cloud API).

Design rules:

* The provider is Meta's Graph API. No WhatsApp Web or browser automation.
* Nothing here runs inside a booking or payment transaction. The outbox
  dispatcher calls :func:`deliver`, and every failure is swallowed so a
  message can never undo a committed business change.
* When ``ATLAS["WHATSAPP_ENABLED"]`` is false, nothing is sent and no log row
  is written. When it is true but no access token exists, the message is
  recorded as ``SKIPPED`` (dry run) so the wiring can be verified without
  credentials.
* Only approved templates are used for business-initiated messages.
"""

from __future__ import annotations

import json
import logging
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from django.conf import settings

logger = logging.getLogger("atlas.notifications.whatsapp")

GRAPH_BASE = "https://graph.facebook.com"

_PHONE_ALLOWED = re.compile(r"[^0-9+]")


class WhatsAppError(Exception):
    """Provider or configuration error for one send attempt."""


@dataclass(frozen=True)
class Template:
    name: str
    category: str
    variables: tuple[str, ...] = field(default_factory=tuple)


# Event type -> approved template. These names must exist in the WhatsApp
# Business Account and match the Django event one to one. A missing entry
# means the event is not sent over WhatsApp.
TEMPLATES: dict[str, Template] = {
    "booking.created": Template(
        "atlas_booking_received", "utility", ("customer_name", "reference", "package")),
    "booking.confirmed": Template(
        "atlas_booking_confirmed", "utility", ("customer_name", "reference", "departure")),
    "booking.cancelled": Template(
        "atlas_booking_cancelled", "utility", ("customer_name", "reference", "package")),
    "payment.pending": Template(
        "atlas_payment_pending", "utility", ("customer_name", "reference", "amount")),
    "payment.succeeded": Template(
        "atlas_payment_received", "utility", ("customer_name", "reference", "amount")),
    "refund.initiated": Template(
        "atlas_refund_update", "utility", ("customer_name", "reference", "amount")),
    "refund.completed": Template(
        "atlas_refund_update", "utility", ("customer_name", "reference", "amount")),
    "quote.proposed": Template(
        "atlas_quote_ready", "utility", ("customer_name", "reference")),
    "enquiry.received": Template(
        "atlas_enquiry_received", "utility", ("customer_name", "reference")),
}


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
def config() -> dict:
    return (getattr(settings, "ATLAS", None) or {}).get("WHATSAPP", {}) or {}


def is_enabled() -> bool:
    return bool(config().get("ENABLED", False))


def is_dry_run() -> bool:
    """Enabled without a token means: build and log, do not call the provider."""
    cfg = config()
    return bool(cfg.get("ENABLED", False)) and not cfg.get("ACCESS_TOKEN")


def normalize_phone(raw: str | None, default_country_code: str | None = None) -> str:
    """Return an E.164 number, or an empty string when the input is not usable."""
    if not raw:
        return ""
    cc = (default_country_code or config().get("DEFAULT_COUNTRY_CODE") or "880").lstrip("+")
    value = _PHONE_ALLOWED.sub("", str(raw).strip())
    if value.startswith("+"):
        digits = value[1:]
    elif value.startswith("00"):
        digits = value[2:]
    elif value.startswith("0"):
        digits = cc + value[1:]
    elif len(value) <= 10:
        digits = cc + value
    else:
        digits = value
    if not digits.isdigit() or not 8 <= len(digits) <= 15:
        return ""
    return "+" + digits


# ---------------------------------------------------------------------------
# Consent and verified numbers
# ---------------------------------------------------------------------------
def verified_phone_for(user) -> str:
    """The newest verified number for a user, or an empty string."""
    if user is None or not getattr(user, "pk", None):
        return ""
    from .models import VerifiedPhone

    row = VerifiedPhone.objects.filter(user=user).order_by("-verified_at").first()
    return row.phone if row is not None else ""


def has_active_consent(user, phone: str) -> bool:
    if not phone:
        return False
    from .models import WhatsAppConsent

    return WhatsAppConsent.objects.filter(
        user=user, phone=phone, revoked_at__isnull=True
    ).exists()


def record_consent(user, phone: str, *, version: str, source: str = "account_settings"):
    from django.utils import timezone

    from .models import WhatsAppConsent

    row, _ = WhatsAppConsent.objects.update_or_create(
        user=user, phone=phone,
        defaults={"consent_version": version, "source": source, "revoked_at": None,
                  "granted_at": timezone.now()},
    )
    return row


def revoke_consent(user, phone: str) -> int:
    from django.utils import timezone

    from .models import WhatsAppConsent

    return WhatsAppConsent.objects.filter(
        user=user, phone=phone, revoked_at__isnull=True
    ).update(revoked_at=timezone.now())


# ---------------------------------------------------------------------------
# Graph API transport
# ---------------------------------------------------------------------------
def _post(payload: dict) -> dict:
    cfg = config()
    phone_number_id = cfg.get("PHONE_NUMBER_ID")
    token = cfg.get("ACCESS_TOKEN")
    if not phone_number_id or not token:
        raise WhatsAppError("provider_not_configured")
    url = f"{GRAPH_BASE}/{cfg.get('API_VERSION') or 'v23.0'}/{phone_number_id}/messages"
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310
            return json.loads(response.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:  # provider said no
        detail = ""
        try:
            detail = exc.read().decode("utf-8")[:300]
        except Exception:  # noqa: BLE001
            pass
        raise WhatsAppError(f"http_{exc.code}: {detail}") from exc
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise WhatsAppError(f"transport: {exc}") from exc


def _template_payload(phone: str, template: Template, locale: str, params: list[str]) -> dict:
    return {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": phone.lstrip("+"),
        "type": "template",
        "template": {
            "name": template.name,
            "language": {"code": "bn" if locale == "bn" else "en"},
            "components": [
                {
                    "type": "body",
                    "parameters": [{"type": "text", "text": p} for p in params],
                }
            ],
        },
    }


def _params_for(template: Template, context: dict) -> list[str]:
    values = []
    for key in template.variables:
        raw = context.get(key, "")
        text = "" if raw is None else str(raw)
        values.append(text[:180] or "—")
    return values


# ---------------------------------------------------------------------------
# Delivery
# ---------------------------------------------------------------------------
def deliver(event_type: str, *, user=None, phone: str = "", context: dict | None = None,
            booking_reference: str = "", locale: str = "en"):
    """Send one template message and record the attempt.

    Returns the ``WhatsAppMessage`` row, or ``None`` when the message is not
    eligible. Never raises: a notification is a side effect.
    """
    if not is_enabled():
        return None
    template = TEMPLATES.get(event_type)
    if template is None:
        return None

    from .models import WhatsAppMessage

    context = context or {}
    number = normalize_phone(phone)
    if not number:
        logger.info("WhatsApp skipped for %s: no usable phone", event_type)
        return None
    if user is not None and not has_active_consent(user, number):
        logger.info("WhatsApp skipped for %s: no consent on file", event_type)
        return None

    # Idempotency: a retried or concurrently dispatched outbox event must not
    # send the same template twice. The check and the insert run in one
    # transaction, and the user row is locked so two concurrent attempts
    # serialise instead of both creating a message. Reuse an existing
    # non-failed row; a failed attempt is allowed to retry.
    from django.db import transaction

    with transaction.atomic():
        if user is not None and getattr(user, "pk", None):
            from django.contrib.auth import get_user_model

            get_user_model().objects.select_for_update().get(pk=user.pk)
            existing = WhatsAppMessage.objects.filter(
                user=user, event_type=event_type,
                booking_reference=booking_reference[:32],
                status__in=[
                    WhatsAppMessage.Status.QUEUED, WhatsAppMessage.Status.SENT,
                    WhatsAppMessage.Status.DELIVERED, WhatsAppMessage.Status.READ,
                    WhatsAppMessage.Status.SKIPPED,
                ],
            ).order_by("-created_at").first()
            if existing is not None:
                return existing
        row = WhatsAppMessage.objects.create(
        user=user if getattr(user, "pk", None) else None,
        booking_reference=booking_reference[:32],
        event_type=event_type,
        template_name=template.name,
        locale="bn" if locale == "bn" else "en",
        phone=number,
        variable_names=list(template.variables),
    )

    if is_dry_run():
        row.status = WhatsAppMessage.Status.SKIPPED
        row.error_code = "dry_run"
        row.error_message = "No access token configured; message not sent."
        row.save(update_fields=["status", "error_code", "error_message"])
        return row

    params = _params_for(template, context)
    try:
        result = _post(_template_payload(number, template, row.locale, params))
    except WhatsAppError as exc:
        row.status = WhatsAppMessage.Status.FAILED
        row.error_code = str(exc)[:40]
        row.error_message = str(exc)[:300]
        row.save(update_fields=["status", "error_code", "error_message"])
        logger.warning("WhatsApp send failed for %s: %s", event_type, exc)
        return row

    message_id = ""
    try:
        message_id = (result.get("messages") or [{}])[0].get("id", "")
    except (AttributeError, IndexError, TypeError):
        message_id = ""
    row.provider_message_id = message_id[:120]
    row.status = WhatsAppMessage.Status.SENT
    row.save(update_fields=["provider_message_id", "status"])
    return row


def deliver_authentication(phone: str, code: str, *, purpose: str, locale: str = "en"):
    """Send a one-time code with an approved authentication template.

    Authentication templates carry the code alone. The code is written to the
    provider request but never to the log row or to application logs.
    """
    if not is_enabled():
        return None
    from .models import WhatsAppMessage

    number = normalize_phone(phone)
    if not number:
        raise WhatsAppError("invalid_phone")
    template_name = config().get("AUTH_TEMPLATE") or "atlas_verification_code"
    row = WhatsAppMessage.objects.create(
        event_type=f"otp.{purpose}",
        template_name=template_name,
        locale="bn" if locale == "bn" else "en",
        phone=number,
        variable_names=["code"],
    )
    if is_dry_run():
        row.status = WhatsAppMessage.Status.SKIPPED
        row.error_code = "dry_run"
        row.error_message = "No access token configured; code not sent."
        row.save(update_fields=["status", "error_code", "error_message"])
        return row

    payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": number.lstrip("+"),
        "type": "template",
        "template": {
            "name": template_name,
            "language": {"code": row.locale},
            "components": [
                {"type": "body", "parameters": [{"type": "text", "text": str(code)}]},
            ],
        },
    }
    try:
        result = _post(payload)
    except WhatsAppError as exc:
        row.status = WhatsAppMessage.Status.FAILED
        row.error_code = str(exc)[:40]
        row.error_message = str(exc)[:300]
        row.save(update_fields=["status", "error_code", "error_message"])
        logger.warning("WhatsApp OTP send failed for %s", purpose)
        return row

    row.provider_message_id = str((result.get("messages") or [{}])[0].get("id", ""))[:120]
    row.status = WhatsAppMessage.Status.SENT
    row.save(update_fields=["provider_message_id", "status"])
    return row


def support_link() -> str:
    number = str(config().get("SUPPORT_NUMBER") or "").lstrip("+")
    return f"https://wa.me/{number}" if number else ""
