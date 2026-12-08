"""Scheduled booking maintenance."""
from __future__ import annotations

import logging

from celery import shared_task

logger = logging.getLogger("atlas.bookings")


@shared_task(name="apps.bookings.tasks.expire_unpaid_bookings")
def expire_unpaid_bookings() -> int:
    """Expire pending bookings whose hold is gone (belt and braces with holds)."""
    from django.utils import timezone

    from apps.core.enums import BookingStatus
    from .models import Booking

    expired = 0
    for booking in Booking.objects.filter(
        status=BookingStatus.PENDING_PAYMENT, expires_at__lte=timezone.now()
    ):
        if booking.holds.filter(status="ACTIVE").exists():
            continue
        booking.set_status(BookingStatus.EXPIRED, reason="Payment window elapsed")
        # An unpaid booking must not keep holding agency credit.
        from apps.agencies.services import release_booking_credit

        release_booking_credit(booking, reason="Payment window elapsed")
        expired += 1
    return expired
