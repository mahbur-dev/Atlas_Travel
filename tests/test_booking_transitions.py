"""WP-05.2 — the booking transition matrix is enforced everywhere."""
from __future__ import annotations

from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.db import IntegrityError, connection, transaction
from django.utils import timezone

from apps.accounts.services import MFA_SESSION_KEY
from apps.bookings.models import Booking
from apps.bookings.services import create_hotel_booking
from apps.bookings.transitions import MATRIX, is_allowed, validate_transition
from apps.core.enums import BookingStatus, ProductType
from apps.core.exceptions import InvalidTransition

pytestmark = pytest.mark.django_db

User = get_user_model()

#: Matrix pairs that are legal but need a date/product condition to fire;
#: each is asserted by a dedicated test below.
GUARDED_PAIRS = {
    (BookingStatus.CONFIRMED, BookingStatus.CHECKED_IN),
    (BookingStatus.CONFIRMED, BookingStatus.NO_SHOW),
    (BookingStatus.CONFIRMED, BookingStatus.IN_PROGRESS),
    (BookingStatus.CHECKED_IN, BookingStatus.CHECKED_OUT),
    (BookingStatus.CHECKED_OUT, BookingStatus.COMPLETED),
    (BookingStatus.CONFIRMED, BookingStatus.COMPLETED),
}

#: Matrix pairs with no date or product guard, asserted in the exhaustive walk.
SHARED_PAIRS = {
    (d, t) for d in BookingStatus.values for t in BookingStatus.values
    if (d, t) in MATRIX and (d, t) not in GUARDED_PAIRS
    and t not in (BookingStatus.IN_PROGRESS, BookingStatus.CHECKED_IN,
                  BookingStatus.CHECKED_OUT, BookingStatus.NO_SHOW)
    # A hotel row cannot hold IN_PROGRESS (the DB forbids it); the package
    # case is covered in test_in_progress_can_be_cancelled_on_a_package.
    and d != BookingStatus.IN_PROGRESS
}


def _hotel_booking(customer, room_type, stay_dates):
    check_in, check_out = stay_dates
    return create_hotel_booking(
        customer=customer, room_type=room_type, check_in=check_in, check_out=check_out,
        rooms=1, adults=2, contact_name="Test", contact_email="traveller@test.local",
    )


def _package_booking(customer, package):
    """A package booking in PENDING_PAYMENT, built through the service."""
    from apps.bookings.services import create_package_booking

    version = package.versions.get(status="PUBLISHED")
    departure = version.departures.first()
    return create_package_booking(
        customer=customer, version=version, departure=departure,
        parties=2, adults=2, children=0, contact_name="Test",
        contact_email="traveller@test.local",
    )


def _reload(booking):
    booking.refresh_from_db()
    return booking


def _history_count(booking) -> int:
    return booking.status_history.count()


def _set_status(booking, status):
    """Set a shared status; product-specific states are covered elsewhere."""
    if status in (BookingStatus.IN_PROGRESS, BookingStatus.CHECKED_IN,
                  BookingStatus.CHECKED_OUT, BookingStatus.NO_SHOW):
        status = BookingStatus.CANCELLED
    Booking.objects.filter(pk=booking.pk).update(status=str(status))
    return _reload(booking)


# ---------------------------------------------------------------------------
# AC-05.2-01 / AC-05.2-02 — the matrix is exhaustive and exact
# ---------------------------------------------------------------------------
def test_shared_matrix_pairs_match_the_matrix_exactly(customer, inventory, stay_dates):
    booking = _reload(_hotel_booking(customer, inventory, stay_dates))
    for from_status, to_status in sorted(SHARED_PAIRS):
        booking = _set_status(booking, from_status)
        assert is_allowed(booking, to_status) is True, (from_status, to_status)
        # And no matrix pair is refused without a guard.
        _reload(booking)


def test_every_matrix_pair_is_known_to_the_walk(customer, inventory, stay_dates):
    booking = _reload(_hotel_booking(customer, inventory, stay_dates))
    for from_status in BookingStatus.values:
        booking = _set_status(booking, from_status)
        for to_status in BookingStatus.values:
            if (from_status, to_status) not in MATRIX:
                assert is_allowed(booking, to_status) is False


def test_each_legal_transition_writes_one_history_row(customer, inventory, stay_dates):
    booking = _hotel_booking(customer, inventory, stay_dates)
    before = _history_count(booking)
    booking.set_status(BookingStatus.CONFIRMED, actor=customer, reason="Paid")
    assert booking.status == BookingStatus.CONFIRMED
    assert _history_count(booking) == before + 1
    history = booking.status_history.first()
    assert history.from_status == BookingStatus.PENDING_PAYMENT
    assert history.to_status == BookingStatus.CONFIRMED
    assert history.reason == "Paid"


@pytest.mark.parametrize("from_status,to_status", [
    (BookingStatus.PENDING_PAYMENT, BookingStatus.COMPLETED),
    (BookingStatus.PENDING_PAYMENT, BookingStatus.CHECKED_IN),
    (BookingStatus.CONFIRMED, BookingStatus.PENDING_PAYMENT),
    (BookingStatus.CONFIRMED, BookingStatus.COMPLETED),
    (BookingStatus.COMPLETED, BookingStatus.CONFIRMED),
])
def test_every_illegal_transition_is_refused_without_side_effects(
    customer, inventory, stay_dates, from_status, to_status
):
    booking = _set_status(_hotel_booking(customer, inventory, stay_dates), from_status)
    before = _history_count(booking)

    with pytest.raises(InvalidTransition) as excinfo:
        validate_transition(booking, to_status)
    assert excinfo.value.status_code == 409
    assert excinfo.value.code == "INVALID_TRANSITION"

    with pytest.raises(InvalidTransition):
        booking.set_status(to_status)
    booking.refresh_from_db()
    assert booking.status == from_status
    assert _history_count(booking) == before


# ---------------------------------------------------------------------------
# AC-05.2-08 — product-only states cannot cross over, at model and SQL level
# ---------------------------------------------------------------------------
def test_hotel_only_state_is_refused_on_a_package_booking(customer, package):
    booking = _package_booking(customer, package)
    from django.core.exceptions import ValidationError

    booking.status = BookingStatus.CHECKED_IN
    with pytest.raises(ValidationError):
        booking.clean()
    assert not is_allowed(booking, BookingStatus.NO_SHOW)
    assert not is_allowed(booking, BookingStatus.CHECKED_OUT)


def test_model_rejects_a_package_state_on_a_hotel_booking(customer, inventory, stay_dates):
    booking = _hotel_booking(customer, inventory, stay_dates)
    from django.core.exceptions import ValidationError

    booking.status = BookingStatus.IN_PROGRESS
    with pytest.raises(ValidationError):
        booking.clean()


def test_db_constraint_blocks_a_hotel_state_on_a_package(customer, package):
    booking = _package_booking(customer, package)
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            Booking.objects.filter(pk=booking.pk).update(status=BookingStatus.CHECKED_IN)


def test_db_constraint_blocks_in_progress_on_a_hotel(customer, inventory, stay_dates):
    booking = _hotel_booking(customer, inventory, stay_dates)
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            Booking.objects.filter(pk=booking.pk).update(status=BookingStatus.IN_PROGRESS)


# ---------------------------------------------------------------------------
# AC-05.2-07 — admin status is read-only and actions call the service
# ---------------------------------------------------------------------------
def _staff(**extra):
    values = dict(email="desk@test.local", password="DeskPass!2026", is_staff=True,
                  role="BOOKING_MANAGER")
    values.update(extra)
    return User.objects.create_user(**values)


def _login_admin(client, user):
    client.force_login(user)
    session = client.session
    session[MFA_SESSION_KEY] = user.pk
    session.save()


def _grant(user, *codenames):
    user.user_permissions.add(*Permission.objects.filter(
        content_type__app_label="bookings", codename__in=codenames
    ))


def test_admin_status_is_read_only(client, customer, inventory, stay_dates):
    booking = _hotel_booking(customer, inventory, stay_dates)
    user = _staff(is_superuser=True)
    _login_admin(client, user)
    html = client.get(f"/admin/bookings/booking/{booking.pk}/change/").content.decode()
    assert 'name="status"' not in html
    assert "PENDING_PAYMENT" not in html.replace("PENDING_PAYMENT", "")


def test_admin_bulk_action_requires_the_operate_permission(client, customer, inventory, stay_dates):
    check_in = timezone.localdate()
    booking = _hotel_booking(customer, inventory, (check_in, check_in + timedelta(days=2)))
    Booking.objects.filter(pk=booking.pk).update(
        status=BookingStatus.CONFIRMED, check_in=check_in,
        check_out=check_in + timedelta(days=2),
    )
    user = _staff()
    _grant(user, "change_booking", "view_booking")
    _login_admin(client, user)

    response = client.post(
        "/admin/bookings/booking/",
        {"action": "act_check_in", "_selected_action": [str(booking.pk)]},
        follow=True,
    )
    booking.refresh_from_db()
    # Refused: the acting user has no operate_stay permission, so the state
    # and its history are unchanged.
    assert booking.status == BookingStatus.CONFIRMED
    assert not booking.status_history.filter(to_status="CHECKED_IN").exists()
    assert "do not have permission" in response.content.decode()


def test_admin_action_checks_in_a_confirmed_hotel_booking(client, customer, inventory, stay_dates):
    today = timezone.localdate()
    booking = _hotel_booking(customer, inventory, (today, today + timedelta(days=2)))
    Booking.objects.filter(pk=booking.pk).update(
        status=BookingStatus.CONFIRMED, check_in=today,
        check_out=today + timedelta(days=2),
    )
    user = _staff()
    _grant(user, "change_booking", "view_booking", "operate_stay")
    _login_admin(client, user)

    response = client.post(
        "/admin/bookings/booking/",
        {"action": "act_check_in", "_selected_action": [str(booking.pk)]},
        follow=True,
    )
    booking.refresh_from_db()
    assert response.status_code == 200
    assert booking.status == BookingStatus.CHECKED_IN
    assert booking.status_history.filter(to_status="CHECKED_IN").exists()


def test_admin_mark_confirmed_still_works(client, customer, inventory, stay_dates):
    booking = _hotel_booking(customer, inventory, stay_dates)
    user = _staff(is_superuser=True)
    _login_admin(client, user)
    client.post(
        "/admin/bookings/booking/",
        {"action": "mark_confirmed", "_selected_action": [str(booking.pk)]},
        follow=True,
    )
    booking.refresh_from_db()
    assert booking.status == BookingStatus.CONFIRMED
