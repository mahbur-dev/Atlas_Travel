"""Notification channel adapters (WP-05.6).

Providers are intentionally abstract: email uses Django's mail backend, in-app
writes a ``Notification`` row, and SMS/WhatsApp are no-op stubs until a provider
is approved and configured.
"""

from __future__ import annotations

import logging

from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils import timezone

from .models import Notification, NotificationChannel, NotificationPreference

logger = logging.getLogger("atlas.notifications")


MANDATORY_EVENTS = {
    "booking.created", "booking.confirmed", "booking.cancelled",
    "payment.pending", "payment.succeeded", "payment.failed",
    "refund.initiated", "refund.completed",
}


def is_mandatory(event_type: str) -> bool:
    return event_type in MANDATORY_EVENTS


def preference_enabled(user, channel: str, event_type: str) -> bool:
    """Return whether ``channel`` is enabled for ``event_type`` for ``user``.

    Defaults: email + in-app enabled; SMS/WhatsApp disabled. Mandatory events
    cannot be disabled for email or in-app.
    """
    from .models import NotificationPreference

    if is_mandatory(event_type) and channel in (NotificationChannel.EMAIL, NotificationChannel.INAPP):
        return True
    pref = NotificationPreference.objects.filter(
        user=user, channel=channel, event_type=event_type
    ).first()
    if pref is not None:
        return bool(pref.enabled)
    # wildcard fallback
    pref = NotificationPreference.objects.filter(
        user=user, channel=channel, event_type="*"
    ).first()
    if pref is not None:
        return bool(pref.enabled)
    return channel in (NotificationChannel.EMAIL, NotificationChannel.INAPP)


class NotificationChannelAdapter:
    key = ""

    def send(self, user, *, event_type, title, body, link="", payload=None,
             locale="en", context=None, dedup_key=""):
        raise NotImplementedError


class InAppChannel(NotificationChannelAdapter):
    key = NotificationChannel.INAPP

    def send(self, user, *, event_type, title, body, link="", payload=None,
             locale="en", context=None, dedup_key=""):
        from .models import Notification

        notification, created = Notification.objects.get_or_create(
            user=user,
            dedup_key=dedup_key or f"{event_type}:{id(context)}",
            defaults={
                "event_type": event_type,
                "title": title,
                "body": body,
                "link": link,
                "payload": payload or {},
            },
        )
        return notification, created


class EmailChannel(NotificationChannelAdapter):
    key = NotificationChannel.EMAIL

    def send(self, user, *, event_type, title, body, link="", payload=None,
             locale="en", context=None, dedup_key=""):
        # Rendering is handled by the outbox dispatcher; this adapter is a
        # thin wrapper used by direct callers.
        from django.conf import settings as dj_settings

        recipient = getattr(user, "email", None) or (context or {}).get("email")
        if not recipient:
            return False
        try:
            send_mail(
                subject=title,
                message=body,
                from_email=None,
                recipient_list=[recipient],
                fail_silently=False,
            )
        except Exception:  # noqa: BLE001
            logger.exception("Email send failed for %s", user)
            return False
        return True


class SmsChannel(NotificationChannelAdapter):
    key = NotificationChannel.SMS

    def send(self, user, *, event_type, title, body, link="", payload=None,
             locale="en", context=None, dedup_key=""):
        # No provider configured; log and no-op.
        logger.info("SMS channel not configured; skipping event %s", event_type)
        return False


class WhatsAppChannel(NotificationChannelAdapter):
    key = NotificationChannel.WHATSAPP

    def send(self, user, *, event_type, title, body, link="", payload=None,
             locale="en", context=None, dedup_key=""):
        # WhatsApp is delivered through the dedicated transport, which owns
        # consent, template and delivery-log handling. This adapter only bridges
        # direct callers; the outbox dispatcher calls the transport directly.
        try:
            from . import whatsapp

            if not whatsapp.is_enabled():
                logger.info("WhatsApp channel not configured; skipping event %s", event_type)
                return False
            phone = whatsapp.verified_phone_for(user)
            if not phone or not whatsapp.has_active_consent(user, phone):
                logger.info("WhatsApp skipped for %s: no verified, opted-in phone", event_type)
                return False
            row = whatsapp.deliver(
                event_type, user=user, phone=phone, locale=locale,
                context=context or {}, booking_reference=(payload or {}).get("reference", ""),
            )
            return row is not None
        except Exception as exc:  # noqa: BLE001 - a message must never break the caller
            # The full exception is logged (with traceback) for operators, but
            # no token, credential or message body is included in the message.
            logger.exception("WhatsApp channel failed for %s: %s", event_type, exc)
            return False


CHANNELS = {
    NotificationChannel.EMAIL: EmailChannel(),
    NotificationChannel.INAPP: InAppChannel(),
    NotificationChannel.SMS: SmsChannel(),
    NotificationChannel.WHATSAPP: WhatsAppChannel(),
}