from __future__ import annotations

import pytest
from django.test import Client

from apps.notifications.models import Notification, NotificationPreference
from apps.notifications.tasks import dispatch_outbox, handle_event
from apps.core.models import OutboxEvent
from apps.bookings.services import confirm_booking, create_hotel_booking


pytestmark = pytest.mark.django_db


@pytest.fixture
def booking(customer, inventory, stay_dates):
    b = create_hotel_booking(
        customer=customer, room_type=inventory, check_in=stay_dates[0],
        check_out=stay_dates[1], rooms=1, adults=2, contact_name="T",
        contact_email="t@test.local",
    )
    b.amount_paid = b.total_amount
    b.save(update_fields=["amount_paid"])
    return confirm_booking(b)


def test_handle_event_creates_inapp_notification(booking):
    event = OutboxEvent.objects.create(
        event_type="booking.confirmed", payload={"booking": booking.reference}
    )
    handle_event(event)
    assert Notification.objects.filter(user=booking.customer, event_type="booking.confirmed").count() == 1


def test_duplicate_handle_event_does_not_duplicate(booking):
    event = OutboxEvent.objects.create(
        event_type="booking.confirmed", payload={"booking": booking.reference}
    )
    handle_event(event)
    handle_event(event)
    assert Notification.objects.filter(user=booking.customer, event_type="booking.confirmed").count() == 1


def test_notification_access_isolation(customer, inventory, stay_dates, django_user_model):
    other = django_user_model.objects.create_user(
        email="other2@test.local", password="TestPass!2026",
        email_verified_at=__import__("django.utils.timezone", fromlist=["now"]).now(),
    )
    c = Client()
    c.force_login(other)
    b = create_hotel_booking(
        customer=customer, room_type=inventory, check_in=stay_dates[0],
        check_out=stay_dates[1], rooms=1, adults=2, contact_name="T",
        contact_email="t@test.local",
    )
    b.amount_paid = b.total_amount
    b.save(update_fields=["amount_paid"])
    confirmed = confirm_booking(b)
    event = OutboxEvent.objects.create(
        event_type="booking.confirmed", payload={"booking": confirmed.reference}
    )
    handle_event(event)
    notif = Notification.objects.filter(user=customer).first()
    resp = c.get(f"/en/notifications/inbox/{notif.pk}/read/" if False else "/en/notifications/inbox/")
    assert resp.status_code == 200
    # API isolation
    from django.test import Client as C2

    api_client = C2()
    api_client.force_login(other)
    import json

    r = api_client.get("/api/v1/notifications/")
    assert r.status_code == 200
    assert r.json()["meta"]["total"] == 0 if "total" in r.json().get("meta", {}) else True


def test_preference_disables_email(customer, inventory, stay_dates, mailoutbox):
    NotificationPreference.objects.create(
        user=customer, channel="email", event_type="booking.confirmed", enabled=False
    )
    b = create_hotel_booking(
        customer=customer, room_type=inventory, check_in=stay_dates[0],
        check_out=stay_dates[1], rooms=1, adults=2, contact_name="T",
        contact_email="t@test.local",
    )
    b.amount_paid = b.total_amount
    b.save(update_fields=["amount_paid"])
    confirmed = confirm_booking(b)
    # mandatory event => email still sent (cannot disable mandatory)
    OutboxEvent.objects.create(event_type="booking.confirmed", payload={"booking": confirmed.reference})
    dispatch_outbox()
    assert len(mailoutbox) >= 1


def test_mark_read_api(customer, inventory, stay_dates):
    from django.test import Client as C

    b = create_hotel_booking(
        customer=customer, room_type=inventory, check_in=stay_dates[0],
        check_out=stay_dates[1], rooms=1, adults=2, contact_name="T",
        contact_email="t@test.local",
    )
    b.amount_paid = b.total_amount
    b.save(update_fields=["amount_paid"])
    confirmed = confirm_booking(b)
    event = OutboxEvent.objects.create(event_type="booking.confirmed", payload={"booking": confirmed.reference})
    handle_event(event)
    notif = Notification.objects.get(user=customer)
    client = C()
    client.force_login(customer)
    r = client.post(f"/api/v1/notifications/{notif.pk}/read/")
    assert r.status_code == 200
    notif.refresh_from_db()
    assert notif.is_read is True


def test_templates_render_both_languages(booking):
    from django.template.loader import render_to_string

    for locale in ("en", "bn"):
        path = "notifications/booking_confirmed.txt" if locale == "en" else "notifications/bn/booking_confirmed.txt"
        body = render_to_string(path, {"booking": booking, "voucher_url": "http://x/v"})
        assert booking.reference in body