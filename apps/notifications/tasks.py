"""Outbox dispatcher: notifications are side effects, never blocking requests."""

from __future__ import annotations

import logging
from datetime import timedelta

from celery import shared_task
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils import timezone

logger = logging.getLogger("atlas.notifications")

MAX_ATTEMPTS = 5


@shared_task(name="apps.notifications.tasks.dispatch_outbox")
def dispatch_outbox(limit: int = 50) -> int:
    from apps.core.models import OutboxEvent

    now = timezone.now()
    # Retry previously failed events that are still eligible.
    failed = OutboxEvent.objects.filter(
        status=OutboxEvent.Status.FAILED,
        attempts__lt=MAX_ATTEMPTS,
        available_at__lte=now,
    )[:limit]
    for event in failed:
        event.status = OutboxEvent.Status.PENDING
        event.save(update_fields=["status"])

    sent = 0
    events = OutboxEvent.objects.filter(
        status=OutboxEvent.Status.PENDING, available_at__lte=now
    )[:limit]
    for event in events:
        try:
            handle_event(event)
        except Exception as exc:  # noqa: BLE001 - recorded, retried later
            event.status = OutboxEvent.Status.FAILED
            event.last_error = str(exc)[:500]
            event.attempts += 1
            delay = min(2 ** event.attempts, 60)
            event.available_at = now + timedelta(minutes=delay)
            event.save(update_fields=["status", "last_error", "attempts", "available_at"])
            logger.warning("Outbox event %s failed: %s", event.pk, exc)
        else:
            event.status = OutboxEvent.Status.SENT
            event.processed_at = timezone.now()
            event.attempts += 1
            event.save(update_fields=["status", "processed_at", "attempts"])
            sent += 1
    return sent


def _locale_for_booking(booking) -> str:
    user = getattr(booking, "customer", None)
    locale = getattr(user, "locale", None) if user is not None else None
    return locale or "en"


def _template_name(base: str, locale: str) -> str:
    if locale and locale != "en":
        return f"notifications/{locale}/{base}"
    return f"notifications/{base}"


SUBJECTS = {
    "booking.created": ("Booking received", "booking_created.txt"),
    "booking.confirmed": ("Booking confirmed", "booking_confirmed.txt"),
    "booking.cancelled": ("Booking cancelled", "booking_cancelled.txt"),
    "payment.pending": ("Payment pending", "payment_pending.txt"),
    "payment.succeeded": ("Payment received", "payment_received.txt"),
    "refund.initiated": ("Refund initiated", "refund_initiated.txt"),
    "refund.completed": ("Refund completed", "refund_completed.txt"),
    "quote.proposed": ("Your quote is ready", "quote_proposed.txt"),
}


def handle_event(event) -> None:
    """Send one notification. Console email in development; no live provider."""
    from apps.bookings.models import Booking

    payload = event.payload or {}
    reference = payload.get("booking") or payload.get("refund")
    booking = None
    if payload.get("booking"):
        booking = Booking.objects.filter(reference=payload["booking"]).select_related("customer").first()
    refund = None
    if payload.get("refund"):
        from apps.payments.models import Refund

        refund = Refund.objects.filter(reference=payload["refund"]).select_related("booking", "booking__customer").first()
        if refund is not None and booking is None:
            booking = refund.booking

    if booking is None and refund is None:
        # Allow events without a booking (none currently) to no-op.
        return

    event_type = event.event_type
    # Normalise generic event types.
    if event_type.startswith("payment.") and event_type not in SUBJECTS:
        # map payment.event etc. to nothing
        if event_type in {"payment.event", "payment.unmatched", "payment.stale_failure",
                          "payment.fulfilment_failed"}:
            return
    if event_type.startswith("booking.") and event_type not in SUBJECTS:
        # booking status changes -> use booking.confirmed? skip unknown
        if event_type not in SUBJECTS:
            # still notify as status change using booking_confirmed template? skip to avoid spam
            pass

    subject_template = SUBJECTS.get(event_type)
    if subject_template is None:
        return
    subject, template_base = subject_template

    from django.conf import settings as dj_settings

    locale = _locale_for_booking(booking) if booking is not None else "en"

    voucher_url = None
    if booking is not None:
        voucher = booking.documents.filter(document_type="VOUCHER", status="ISSUED").first()
        if voucher is not None:
            from django.urls import reverse

            path = reverse("bookings:document", kwargs={
                "reference": booking.reference, "document_id": str(voucher.public_id),
            })
            voucher_url = f"{dj_settings.ATLAS_SITE_URL.rstrip('/')}" + path

    context = {
        "booking": booking,
        "event": event,
        "voucher_url": voucher_url,
        "refund": refund,
    }

    template_name = _template_name(template_base, locale)
    try:
        body = render_to_string(template_name, context)
    except Exception:  # noqa: BLE001
        body = render_to_string(f"notifications/{template_base}", context)

    # In-app notification (idempotent).
    from .channels import preference_enabled, InAppChannel
    from .models import Notification

    title = f"{subject} — {booking.reference if booking else ''}".strip()
    if booking is not None and preference_enabled(booking.customer, "inapp", event_type):
        InAppChannel().send(
            booking.customer,
            event_type=event_type,
            title=title,
            body=body,
            link=voucher_url or "",
            payload={"booking": booking.reference, "voucher_url": voucher_url},
            dedup_key=f"outbox:{event.pk}",
        )

    # Email.
    recipient = None
    if booking is not None:
        recipient = booking.contact_email
    if not recipient:
        return
    if not preference_enabled(booking.customer, "email", event_type):
        return
    send_mail(
        subject=f"{subject} — {booking.reference}",
        message=body,
        from_email=None,
        recipient_list=[recipient],
        fail_silently=False,
    )