"""Inbound WhatsApp webhook: verification, signature check and status updates.

Meta signs every callback with ``X-Hub-Signature-256`` over the raw body. A
callback that fails the check is rejected before any parsing, and a missing app
secret fails closed instead of skipping verification.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging

from django.http import HttpResponse, HttpResponseForbidden, JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from .models import WhatsAppConsent, WhatsAppMessage
from .whatsapp import config

logger = logging.getLogger("atlas.notifications.whatsapp")

_STATUS_MAP = {
    "sent": WhatsAppMessage.Status.SENT,
    "delivered": WhatsAppMessage.Status.DELIVERED,
    "read": WhatsAppMessage.Status.READ,
    "failed": WhatsAppMessage.Status.FAILED,
}

_OPT_OUT_WORDS = {"stop", "unsubscribe", "opt out", "বন্ধ"}


def _signature_ok(request) -> bool:
    secret = config().get("APP_SECRET")
    if not secret:
        return False
    provided = request.headers.get("X-Hub-Signature-256", "")
    expected = "sha256=" + hmac.new(
        secret.encode("utf-8"), request.body, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, provided)


@csrf_exempt
@require_http_methods(["GET", "POST"])
def whatsapp_webhook(request):
    if request.method == "GET":
        cfg = config()
        mode = request.GET.get("hub.mode")
        token = request.GET.get("hub.verify_token")
        challenge = request.GET.get("hub.challenge", "")
        expected = cfg.get("WEBHOOK_VERIFY_TOKEN")
        if mode == "subscribe" and expected and token and hmac.compare_digest(str(token), str(expected)):
            return HttpResponse(challenge, content_type="text/plain")
        return HttpResponseForbidden("verification failed")

    if not _signature_ok(request):
        return HttpResponseForbidden("invalid signature")

    try:
        payload = json.loads(request.body or b"{}")
    except ValueError:
        return JsonResponse({"ok": False, "error": "bad_json"}, status=400)

    handled = 0
    for entry in payload.get("entry") or []:
        for change in entry.get("changes") or []:
            value = change.get("value") or {}
            for status in value.get("statuses") or []:
                handled += _apply_status(status)
            for message in value.get("messages") or []:
                _apply_inbound(message)

    return JsonResponse({"ok": True, "handled": handled})


def _apply_status(status: dict) -> int:
    provider_id = str(status.get("id") or "")
    state = str(status.get("status") or "").lower()
    mapped = _STATUS_MAP.get(state)
    if not provider_id or mapped is None:
        return 0
    row = WhatsAppMessage.objects.filter(provider_message_id=provider_id).first()
    if row is None:
        return 0
    row.status = mapped
    update = ["status"]
    errors = status.get("errors") or []
    if mapped == WhatsAppMessage.Status.FAILED and errors:
        first = errors[0] or {}
        row.error_code = str(first.get("code", ""))[:40]
        row.error_message = str(first.get("title") or first.get("message") or "")[:300]
        update += ["error_code", "error_message"]
    if mapped in (WhatsAppMessage.Status.DELIVERED, WhatsAppMessage.Status.READ):
        row.error_code = ""
        row.error_message = ""
        update += ["error_code", "error_message"]
    row.save(update_fields=update)
    return 1


def _apply_inbound(message: dict) -> None:
    """Record an opt-out keyword. Inbound text is never stored."""
    text = ""
    for item in (message.get("text") or {},):
        text = str(item.get("body") or "").strip().lower()
    if text not in _OPT_OUT_WORDS:
        return
    sender = str(message.get("from") or "")
    if not sender:
        return
    phone = "+" + sender.lstrip("+")
    revoked = WhatsAppConsent.objects.filter(
        phone=phone, revoked_at__isnull=True
    ).update(revoked_at=timezone.now())
    logger.info("WhatsApp opt-out received; revoked %s consent rows", revoked)
