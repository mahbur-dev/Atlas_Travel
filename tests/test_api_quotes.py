"""Commerce API quote requests, offers, acceptance and decline."""
from __future__ import annotations

import uuid

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.bookings.models import Booking
from apps.quotes.services import create_quote

pytestmark = pytest.mark.django_db


def _client(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def _request(client, **overrides):
    body = {
        "package_slug": "test-package",
        "contact_name": "Quote Customer",
        "contact_email": "traveller@test.local",
        "adults": 2, "children": 0,
    }
    body.update(overrides)
    return client.post("/api/v1/quote-requests/", body, format="json")


def test_quote_request_is_scoped_to_its_customer(db, customer, package):
    client = _client(customer)
    response = _request(client)
    assert response.status_code == 201, response.content
    public_id = response.data["data"]["public_id"]

    from django.contrib.auth import get_user_model

    other = get_user_model().objects.create_user(
        email="quote-other@test.local", password="TestPass!2026", first_name="Other",
        email_verified_at=timezone.now())
    assert _client(other).get(
        f"/api/v1/quote-requests/{public_id}/").status_code == 404


def test_offer_can_be_read_and_accepted_into_exactly_one_booking(db, customer,
                                                                 package):
    client = _client(customer)
    request_response = _request(client)
    request_id = request_response.data["data"]["public_id"]

    from apps.quotes.models import QuoteRequest

    request_row = QuoteRequest.objects.get(public_id=request_id)
    quote = create_quote(
        request=request_row, actor=None,
        items=[{"description": "Hotel", "quantity": 1, "unit_price": "100000.00"}],
        valid_days=7,
    )
    detail = client.get(f"/api/v1/quotes/{quote.public_id}/")
    assert detail.status_code == 200, detail.content
    assert detail.data["data"]["total_amount"] == "105000.00"
    assert "internal_notes" not in detail.data["data"]

    accepted = client.post(f"/api/v1/quotes/{quote.public_id}/accept/", {},
                            format="json",
                            HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))
    assert accepted.status_code == 200, accepted.content
    reference = accepted.data["data"]["reference"]
    assert accepted.data["data"]["product_type"] == "PACKAGE"
    assert Booking.objects.filter(quote=quote).count() == 1

    # A repeat acceptance with a different idempotency key returns the same
    # booking instead of creating a second one (the unique quote index holds).
    again = client.post(f"/api/v1/quotes/{quote.public_id}/accept/", {},
                         format="json",
                         HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))
    assert again.status_code == 200
    assert again.data["data"]["reference"] == reference
    assert Booking.objects.filter(quote=quote).count() == 1


def test_declined_quote_cannot_be_accepted(db, customer, package):
    client = _client(customer)
    request_id = _request(client).data["data"]["public_id"]
    from apps.quotes.models import QuoteRequest

    quote = create_quote(
        request=QuoteRequest.objects.get(public_id=request_id),
        items=[{"description": "Hotel", "quantity": 1, "unit_price": "1000.00"}],
    )
    decline = client.post(f"/api/v1/quotes/{quote.public_id}/decline/",
                           {"reason": "Too expensive"}, format="json")
    assert decline.status_code == 200
    assert decline.data["data"]["status"] == "REJECTED"

    accept = client.post(f"/api/v1/quotes/{quote.public_id}/accept/", {},
                          format="json",
                          HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))
    assert accept.status_code == 409
    assert accept.data["error"]["code"] == "INVALID_TRANSITION"


def test_messages_are_visible_and_internal_notes_stay_with_the_agency(
    db, customer, package, agency
):
    client = _client(customer)
    request_id = _request(client).data["data"]["public_id"]
    message = client.post(f"/api/v1/quote-requests/{request_id}/messages/",
                           {"body": "Can you add an extra night?"}, format="json")
    assert message.status_code == 201, message.content

    customer_internal = client.post(
        f"/api/v1/quote-requests/{request_id}/messages/",
        {"body": "Secret margin note", "internal": True}, format="json")
    assert customer_internal.status_code == 403
    assert customer_internal.data["error"]["code"] == "FORBIDDEN"
