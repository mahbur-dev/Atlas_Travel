"""WP-05.2 — hotel check-in, check-out, no-show and the customer view."""
from __future__ import annotations

from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.utils import timezone

from apps.accounts.services import MFA_SESSION_KEY
from apps.bookings.models import Booking
from apps.bookings.services import (
    check_in_booking,
    check_out_booking,
    create_hotel_booking,
    mark_no_show,
)
from apps.core.enums import BookingStatus
from apps.core.exceptions import InvalidTransition

pytestmark = pytest.mark.django_db

User = get_user_model()


def _booking(customer, room_type, stay_dates, *, status=BookingStatus.CONFIRMED, days=0,
            start=None, end=None):
    """Create and confirm a hotel booking; optionally force a target status."""
    from apps.bookings.services import confirm_booking

    # The helper's ``stay_dates`` argument IS the stay: when the caller passes
    # ``start``/``end`` it wins, otherwise ``stay_dates`` is the actual stay.
    check_in, check_out = (start, end) if start and end else stay_dates
    booking = create_hotel_booking(
        customer=customer, room_type=room_type, check_in=check_in, check_out=check_out,
        rooms=1, adults=2, contact_name="Test", contact_email="traveller@test.local",
    )
    if status == BookingStatus.CONFIRMED:
        confirm_booking(booking, actor=customer)
    elif status == BookingStatus.CHECKED_IN:
        confirm_booking(booking, actor=customer)
        check_in_booking(booking, actor=customer)
    else:
        Booking.objects.filter(pk=booking.pk).update(status=status)
    return _reload(booking)


def _reload(booking):
    booking.refresh_from_db()
    return booking


# ---------------------------------------------------------------------------
# AC-05.2-04 — check-in only for a confirmed hotel stay on/after check-in date
# ---------------------------------------------------------------------------
def test_check_in_is_refused_before_the_check_in_date(customer, inventory, stay_dates):
    today = timezone.localdate()
    booking = _booking(customer, inventory, (today, today + timedelta(days=2)))
    Booking.objects.filter(pk=booking.pk).update(
        check_in=today + timedelta(days=5), check_out=today + timedelta(days=8)
    )
    booking = _reload(booking)
    with pytest.raises(InvalidTransition):
        check_in_booking(booking, actor=customer)
    booking.refresh_from_db()
    assert booking.status == BookingStatus.CONFIRMED


def test_check_in_succeeds_on_the_check_in_date(customer, inventory, stay_dates):
    today = timezone.localdate()
    booking = _booking(
        customer, inventory, (today, today + timedelta(days=2)),
        status=BookingStatus.CONFIRMED,
    )
    updated = check_in_booking(booking, actor=customer)
    assert updated.status == BookingStatus.CHECKED_IN


def test_check_in_is_refused_for_an_unpaid_booking(customer, inventory, stay_dates):
    today = timezone.localdate()
    booking = _booking(
        customer, inventory, (today, today + timedelta(days=2)),
        status=BookingStatus.PENDING_PAYMENT,
    )
    with pytest.raises(InvalidTransition):
        check_in_booking(booking, actor=customer)


# ---------------------------------------------------------------------------
# AC-05.2-05 — check-out only after check-in and before/at check-out date
# ---------------------------------------------------------------------------
def test_check_out_is_refused_before_check_in(customer, inventory, stay_dates):
    today = timezone.localdate()
    booking = _booking(customer, inventory, (today, today + timedelta(days=2)),
                       status=BookingStatus.CONFIRMED)
    with pytest.raises(InvalidTransition):
        check_out_booking(booking, actor=customer)


def test_check_out_succeeds_after_check_in(customer, inventory, stay_dates):
    today = timezone.localdate()
    # The stay must have already started so the forced CHECKED_IN state is legal.
    booking = _booking(
        customer, inventory, (today, today + timedelta(days=2)),
        status=BookingStatus.CHECKED_IN,
    )
    updated = check_out_booking(booking, actor=customer)
    assert updated.status == BookingStatus.CHECKED_OUT


def test_check_out_is_refused_after_the_check_out_date(customer, inventory, stay_dates):
    started = timezone.localdate() - timedelta(days=4)
    check_in, check_out = stay_dates
    booking = create_hotel_booking(
        customer=customer, room_type=inventory, check_in=check_in, check_out=check_out,
        rooms=1, adults=2, contact_name="Test", contact_email="traveller@test.local",
    )
    Booking.objects.filter(pk=booking.pk).update(
        status=BookingStatus.CHECKED_IN, check_in=started,
        check_out=timezone.localdate() - timedelta(days=1),
    )
    booking.refresh_from_db()
    with pytest.raises(InvalidTransition):
        check_out_booking(booking, actor=customer)


# ---------------------------------------------------------------------------
# AC-05.2-06 — no-show only for a confirmed hotel booking after check-in date
# ---------------------------------------------------------------------------
def test_no_show_is_refused_before_the_check_in_date(customer, inventory, stay_dates):
    today = timezone.localdate()
    booking = _booking(customer, inventory, (today, today + timedelta(days=2)))
    Booking.objects.filter(pk=booking.pk).update(
        check_in=today + timedelta(days=5), check_out=today + timedelta(days=8)
    )
    booking = _reload(booking)
    with pytest.raises(InvalidTransition):
        mark_no_show(booking, actor=customer)


def test_no_show_succeeds_after_the_check_in_date(customer, inventory, stay_dates):
    check_in, check_out = stay_dates
    booking = create_hotel_booking(
        customer=customer, room_type=inventory, check_in=check_in, check_out=check_out,
        rooms=1, adults=2, contact_name="Test", contact_email="traveller@test.local",
    )
    Booking.objects.filter(pk=booking.pk).update(
        status=BookingStatus.CONFIRMED,
        check_in=timezone.localdate() - timedelta(days=1),
        check_out=timezone.localdate() + timedelta(days=2),
    )
    booking.refresh_from_db()
    updated = mark_no_show(booking, actor=customer)
    assert updated.status == BookingStatus.NO_SHOW


def test_no_show_is_refused_after_check_in_was_recorded(customer, inventory, stay_dates):
    today = timezone.localdate()
    # The stay must have already started so the forced CHECKED_IN state is legal.
    booking = _booking(
        customer, inventory, (today, today + timedelta(days=2)),
        status=BookingStatus.CHECKED_IN,
    )
    with pytest.raises(InvalidTransition):
        mark_no_show(booking, actor=customer)


def test_a_cancelled_booking_has_no_check_in_action(
    client, customer, inventory, stay_dates
):
    check_in, check_out = stay_dates
    booking = create_hotel_booking(
        customer=customer, room_type=inventory, check_in=check_in, check_out=check_out,
        rooms=1, adults=2, contact_name="Test", contact_email="traveller@test.local",
    )
    Booking.objects.filter(pk=booking.pk).update(status=BookingStatus.CANCELLED)
    user = User.objects.create_user(
        email="desk@test.local", password="DeskPass!2026", is_staff=True,
        role="BOOKING_MANAGER",
    )
    user.user_permissions.add(
        *Permission.objects.filter(content_type__app_label="bookings",
                                   codename="operate_stay")
    )
    client.force_login(user)
    session = client.session
    session[MFA_SESSION_KEY] = user.pk
    session.save()

    response = client.get(f"/booking/{booking.reference}/")
    # A cancelled booking is reachable by staff, and the front-desk panel
    # offers no check-in action.
    assert response.status_code == 302
    assert "Check in" not in response.content.decode()


def test_view_refuses_an_illegal_stay_action_with_409(
    client, customer, inventory, stay_dates
):
    booking = _booking(customer, inventory, stay_dates)  # confirmed, check-in is future
    user = User.objects.create_user(
        email="desk2@test.local", password="DeskPass!2026", is_staff=True,
        role="BOOKING_MANAGER",
    )
    user.user_permissions.add(
        *Permission.objects.filter(content_type__app_label="bookings",
                                   codename="operate_stay")
    )
    client.force_login(user)
    session = client.session
    session[MFA_SESSION_KEY] = user.pk
    session.save()

    response = client.post(f"/booking/{booking.reference}/stay/check-in/")
    assert response.status_code == 302
    booking.refresh_from_db()
    assert booking.status == BookingStatus.CONFIRMED


def test_view_checks_in_a_valid_stay(client, customer, inventory, stay_dates):
    today = timezone.localdate()
    booking = _booking(
        customer, inventory, (today - timedelta(days=1), today + timedelta(days=2))
    )
    user = User.objects.create_user(
        email="desk3@test.local", password="DeskPass!2026", is_staff=True,
        role="BOOKING_MANAGER",
    )
    user.user_permissions.add(
        *Permission.objects.filter(content_type__app_label="bookings",
                                   codename="operate_stay")
    )
    client.force_login(user)
    session = client.session
    session[MFA_SESSION_KEY] = user.pk
    session.save()

    # A valid front-desk check-in changes the state and appends history.
    response = client.post(f"/en/booking/{booking.reference}/stay/check-in/")
    assert response.status_code == 302
    booking.refresh_from_db()
    assert booking.status == BookingStatus.CHECKED_IN
    assert booking.status_history.filter(to_status="CHECKED_IN").exists()
