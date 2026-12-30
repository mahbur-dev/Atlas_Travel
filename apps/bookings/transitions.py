"""Explicit booking transition matrix (WP-05.2).

`Booking.set_status()` used to write any string it was given. This module is the
single source of truth for which moves are legal, which are product-specific
(hotel check-in/out/no-show versus package in-progress) and which date guards
must hold. Services, views, the admin and the Phase 05 API all call
``validate_transition``.

Terminal states are never left, except that a captured late payment may still be
recorded as ``PAYMENT_RECEIVED_UNFULFILLED`` after expiry so it can be refunded
or rebooked (BOOKING_WORKFLOW §5.1). An expired, cancelled or refunded booking
can never be confirmed.
"""
from __future__ import annotations

from django.utils import timezone

from apps.core.enums import BookingStatus, ProductType
from apps.core.exceptions import InvalidTransition

HOTEL_ONLY_STATUSES = frozenset({
    BookingStatus.CHECKED_IN,
    BookingStatus.CHECKED_OUT,
    BookingStatus.NO_SHOW,
})
PACKAGE_ONLY_STATUSES = frozenset({BookingStatus.IN_PROGRESS})
NEW_PRODUCT_COMPLETION_TYPES = frozenset({
    ProductType.ACTIVITY, ProductType.EXPERIENCE, ProductType.TRANSFER,
    ProductType.GUIDE, ProductType.EXCURSION,
})
TERMINAL_STATUSES = frozenset({
    BookingStatus.COMPLETED,
    BookingStatus.CANCELLED,
    BookingStatus.EXPIRED,
    BookingStatus.REFUNDED,
    BookingStatus.NO_SHOW,
})

#: (from_status, to_status) → guard names that must all pass.
MATRIX: dict[tuple[str, str], tuple[str, ...]] = {
    (BookingStatus.DRAFT, BookingStatus.PENDING_PAYMENT): (),
    (BookingStatus.DRAFT, BookingStatus.CANCELLED): (),

    (BookingStatus.PENDING_PAYMENT, BookingStatus.PAYMENT_RECEIVED_UNFULFILLED): (),
    (BookingStatus.PENDING_PAYMENT, BookingStatus.CONFIRMED): (),
    (BookingStatus.PENDING_PAYMENT, BookingStatus.EXPIRED): (),
    (BookingStatus.PENDING_PAYMENT, BookingStatus.CANCELLED): (),

    (BookingStatus.PAYMENT_RECEIVED_UNFULFILLED, BookingStatus.CONFIRMED): (),
    (BookingStatus.PAYMENT_RECEIVED_UNFULFILLED, BookingStatus.CANCELLED): (),
    (BookingStatus.PAYMENT_RECEIVED_UNFULFILLED, BookingStatus.EXPIRED): (),

    # A late payment is recorded for reconciliation; it cannot confirm.
    (BookingStatus.EXPIRED, BookingStatus.PAYMENT_RECEIVED_UNFULFILLED): (),

    (BookingStatus.CONFIRMED, BookingStatus.CANCELLED): (),
    (BookingStatus.CONFIRMED, BookingStatus.COMPLETED): ("service_ended",),
    (BookingStatus.CONFIRMED, BookingStatus.IN_PROGRESS): ("departure_started",),
    (BookingStatus.CONFIRMED, BookingStatus.CHECKED_IN): ("check_in_date_reached",),
    (BookingStatus.CONFIRMED, BookingStatus.NO_SHOW): ("no_show_window",),

    (BookingStatus.CHECKED_IN, BookingStatus.CHECKED_OUT): ("within_stay",),
    (BookingStatus.CHECKED_OUT, BookingStatus.COMPLETED): (),

    (BookingStatus.IN_PROGRESS, BookingStatus.COMPLETED): (),
    (BookingStatus.IN_PROGRESS, BookingStatus.CANCELLED): (),
}


def _today():
    return timezone.localdate()


def _check_in_date_reached(booking) -> bool:
    return booking.check_in is not None and _today() >= booking.check_in


def _within_stay(booking) -> bool:
    """Check-out is allowed from check-in day up to the check-out date."""
    return booking.check_out is not None and _today() <= booking.check_out


def _no_show_window(booking) -> bool:
    if booking.check_in is None or _today() <= booking.check_in:
        return False
    return not booking.status_history.filter(to_status=BookingStatus.CHECKED_IN).exists()


def _departure_started(booking) -> bool:
    return booking.departure_date is not None and _today() >= booking.departure_date


def _service_ended(booking) -> bool:
    return booking.return_date is not None and _today() >= booking.return_date


GUARDS = {
    "check_in_date_reached": _check_in_date_reached,
    "within_stay": _within_stay,
    "no_show_window": _no_show_window,
    "departure_started": _departure_started,
    "service_ended": _service_ended,
}


def product_allows(booking, to_status: str) -> bool:
    if to_status in HOTEL_ONLY_STATUSES:
        return booking.product_type == ProductType.HOTEL
    if to_status in PACKAGE_ONLY_STATUSES:
        return booking.product_type == ProductType.PACKAGE
    return True


def validate_transition(booking, to_status: str) -> None:
    """Raise ``InvalidTransition`` unless this move is legal right now."""
    to_status = str(to_status)
    guard_names = MATRIX.get((booking.status, to_status))
    if guard_names is None:
        raise InvalidTransition(booking.status, to_status)
    if not product_allows(booking, to_status):
        raise InvalidTransition(
            booking.status, to_status,
            reason=f"{to_status} applies only to one product type.",
        )
    if (booking.status == BookingStatus.CONFIRMED
            and to_status == BookingStatus.COMPLETED
            and booking.product_type not in NEW_PRODUCT_COMPLETION_TYPES):
        raise InvalidTransition(
            booking.status, to_status,
            reason=f"{to_status} applies only to the new product types.",
        )
    for name in guard_names:
        if not GUARDS[name](booking):
            raise InvalidTransition(
                booking.status, to_status,
                reason=f"The {name.replace('_', ' ')} condition is not met.",
            )


def is_allowed(booking, to_status: str) -> bool:
    try:
        validate_transition(booking, to_status)
    except InvalidTransition:
        return False
    return True


def allowed_next_statuses(booking) -> list[str]:
    """Statuses this booking may move to now (used by templates and admin)."""
    candidates = {
        BookingStatus.DRAFT: (BookingStatus.PENDING_PAYMENT, BookingStatus.CANCELLED),
        BookingStatus.PENDING_PAYMENT: (
            BookingStatus.PAYMENT_RECEIVED_UNFULFILLED, BookingStatus.CONFIRMED,
            BookingStatus.EXPIRED, BookingStatus.CANCELLED,
        ),
        BookingStatus.PAYMENT_RECEIVED_UNFULFILLED: (
            BookingStatus.CONFIRMED, BookingStatus.CANCELLED, BookingStatus.EXPIRED,
        ),
        BookingStatus.EXPIRED: (BookingStatus.PAYMENT_RECEIVED_UNFULFILLED,),
        BookingStatus.CONFIRMED: (
            BookingStatus.CANCELLED, BookingStatus.IN_PROGRESS,
            BookingStatus.CHECKED_IN, BookingStatus.NO_SHOW,
            BookingStatus.COMPLETED,
        ),
        BookingStatus.CHECKED_IN: (BookingStatus.CHECKED_OUT,),
        BookingStatus.CHECKED_OUT: (BookingStatus.COMPLETED,),
        BookingStatus.IN_PROGRESS: (BookingStatus.COMPLETED, BookingStatus.CANCELLED),
    }.get(booking.status, ())
    return [status for status in candidates if is_allowed(booking, status)]
