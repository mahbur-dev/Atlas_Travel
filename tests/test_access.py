"""HTTP-level access control, checkout pages and webhook behaviour."""
from __future__ import annotations

import json
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.bookings.services import create_hotel_booking
from apps.core.enums import BookingStatus
from apps.payments.gateways import get_gateway
from apps.payments.services import sandbox_payload, start_payment

User = get_user_model()
pytestmark = pytest.mark.django_db


@pytest.fixture
def booking(customer, inventory, stay_dates):
    check_in, check_out = stay_dates
    return create_hotel_booking(
        customer=customer, room_type=inventory, check_in=check_in, check_out=check_out,
        rooms=1, adults=2, contact_name="Test", contact_email="traveller@test.local",
    )


@pytest.fixture
def other_customer(db):
    return User.objects.create_user(email="other@test.local", password="TestPass!2026")


def test_booking_detail_is_private(client, booking, other_customer):
    client.force_login(other_customer)
    response = client.get(reverse("bookings:detail", args=[booking.reference]))
    assert response.status_code == 404


def test_owner_can_open_the_booking(client, customer, booking):
    client.force_login(customer)
    response = client.get(reverse("bookings:detail", args=[booking.reference]))
    assert response.status_code == 200
    assert booking.reference.encode() in response.content


def test_staff_can_open_any_booking(client, staff, booking):
    from apps.accounts.services import MFA_SESSION_KEY

    client.force_login(staff)
    session = client.session
    session[MFA_SESSION_KEY] = staff.pk
    session.save()
    response = client.get(reverse("bookings:detail", args=[booking.reference]))
    assert response.status_code == 200


def test_payment_page_is_private(client, booking, other_customer):
    client.force_login(other_customer)
    response = client.get(reverse("bookings:pay", args=[booking.reference]))
    assert response.status_code == 404


def test_anonymous_visitor_is_redirected_to_login(client, booking):
    response = client.get(reverse("bookings:detail", args=[booking.reference]))
    assert response.status_code == 302
    assert "/accounts/login/" in response["Location"]


def test_invoice_download_is_private(client, booking, other_customer):
    from apps.finance.services import issue_invoice

    document = issue_invoice(booking)
    client.force_login(other_customer)
    response = client.get(reverse("bookings:document",
                                  args=[booking.reference, document.public_id]))
    assert response.status_code == 404

    client.force_login(booking.customer)
    response = client.get(reverse("bookings:document",
                                  args=[booking.reference, document.public_id]))
    assert response.status_code == 200
    assert response["Content-Type"] == "application/pdf"


def test_webhook_rejects_a_bad_signature(client, booking):
    payment = start_payment(booking)
    payload = sandbox_payload(payment, success=True)
    response = client.post(
        reverse("payments:webhook", args=["sandbox"]),
        data=json.dumps(payload), content_type="application/json",
        HTTP_X_ATLAS_SIGNATURE="not-the-signature",
    )
    assert response.status_code == 400
    assert response.json()["outcome"] == "REJECTED"


def test_webhook_accepts_a_signed_callback(client, booking):
    payment = start_payment(booking)
    payload = sandbox_payload(payment, success=True)
    response = client.post(
        reverse("payments:webhook", args=["sandbox"]),
        data=json.dumps(payload), content_type="application/json",
        HTTP_X_ATLAS_SIGNATURE=get_gateway().sign(payload),
    )
    assert response.status_code == 202
    booking.refresh_from_db()
    assert booking.status == BookingStatus.CONFIRMED


def test_health_endpoints(client):
    assert client.get("/healthz/").status_code == 200
    ready = client.get("/readyz/")
    assert ready.status_code in {200, 503}
    assert "checks" in ready.json()


def test_admin_is_closed_to_customers(client, customer):
    client.force_login(customer)
    response = client.get("/admin/")
    assert response.status_code in {302, 403}


def test_quote_request_form_creates_a_request(client, customer):
    from apps.quotes.models import QuoteRequest

    client.force_login(customer)
    response = client.post(reverse("quotes:request"), {
        "contact_name": "Test", "contact_email": "traveller@test.local",
        "adults": "2", "children": "0", "currency": "BDT",
        "message": "Beach please",
    })
    assert response.status_code == 302
    assert QuoteRequest.objects.filter(contact_email="traveller@test.local").exists()


def test_package_pages_are_public(client, package):
    assert client.get(reverse("packages:list")).status_code == 200
    detail = client.get(reverse("packages:detail", args=[package.slug]))
    assert detail.status_code == 200
    assert package.name.encode() in detail.content


def test_public_package_page_does_not_leak_supplier_cost(client, package, staff):
    """Costs only appear for staff with the internal-cost permission."""
    anonymous = client.get(reverse("packages:detail", args=[package.slug])).content
    assert b"119200" not in anonymous
    assert b"final_cost" not in anonymous


def test_hotel_search_filters_availability(client, inventory, stay_dates):
    check_in, check_out = stay_dates
    response = client.get(reverse("hotels:list"), {
        "check_in": check_in.isoformat(), "check_out": check_out.isoformat(),
        "adults": 2, "children": 0,
    })
    assert response.status_code == 200
    assert b"Test Resort" in response.content


def test_hotel_search_with_no_stock_hides_the_hotel(client, inventory, stay_dates):
    from apps.inventory.services import get_or_create_inventory_day

    check_in, check_out = stay_dates
    for offset in range(4):
        day = get_or_create_inventory_day(inventory, check_in + __import__("datetime").timedelta(days=offset))
        day.stop_sell = True
        day.save(update_fields=["stop_sell"])

    response = client.get(reverse("hotels:list"), {
        "check_in": check_in.isoformat(), "check_out": check_out.isoformat(),
        "adults": 2,
    })
    assert b"Test Resort" not in response.content
