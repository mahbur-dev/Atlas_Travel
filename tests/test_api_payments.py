"""Commerce API payments, webhooks, refunds and their failure modes."""
from __future__ import annotations

import json
import uuid
from datetime import timedelta

import pytest
from django.conf import settings
from django.core.cache import cache
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.bookings.models import Booking
from apps.core.enums import PaymentStatus, RefundStatus
from apps.payments.gateways import SandboxGateway

pytestmark = pytest.mark.django_db


def _client(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def _confirmed_booking(db, customer, package, fx_rate):
    departure = package.current_version.departures.first()
    price = APIClient().post("/api/v1/packages/test-package/price/", {
        "departure_date": departure.departure_date.isoformat(),
        "adults": 2, "children": 1, "parties": 1,
    }, format="json").data["data"]
    client = _client(customer)
    response = client.post("/api/v1/bookings/", {
        "package_slug": "test-package",
        "departure_date": departure.departure_date.isoformat(),
        "adults": 2, "children": 1, "parties": 1,
        "contact_name": "Payer", "contact_email": customer.email,
        "input_hash": price["input_hash"],
    }, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))
    assert response.status_code == 201, response.content
    reference = response.data["data"]["reference"]

    payment = client.post(f"/api/v1/bookings/{reference}/payments/", {},
                           format="json",
                           HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))
    assert payment.status_code == 201, payment.content
    payload = {
        "event_id": f"evt_{uuid.uuid4().hex[:12]}",
        "payment_reference": payment.data["data"]["reference"],
        "gateway_payment_id": payment.data["data"].get("gateway_payment_id", ""),
        "status": "succeeded",
        "amount": payment.data["data"]["amount"],
        "currency": payment.data["data"]["currency"],
        "event_type": "payment.succeeded",
    }
    return client, reference, payment.data["data"], payload


def _webhook(client, payload, *, timestamp=None, signature=None):
    raw = json.dumps(payload).encode()
    gateway = SandboxGateway()
    stamp = str(timestamp if timestamp is not None
                else int(timezone.now().timestamp()))
    sign = signature if signature is not None else gateway.sign_raw(raw, stamp)
    return client.post("/api/v1/webhooks/payments/sandbox/", data=raw,
                        content_type="application/json",
                        HTTP_X_ATLAS_SIGNATURE=sign,
                        HTTP_X_ATLAS_TIMESTAMP=stamp)


def test_webhook_signature_is_verified_over_the_raw_body(db, customer, package,
                                                           fx_rate):
    client, reference, payment, payload = _confirmed_booking(
        db, customer, package, fx_rate)
    unsigned = APIClient()
    missing = _webhook(unsigned, payload, signature="")
    assert missing.status_code == 401
    assert missing.data["error"]["code"] == "WEBHOOK_SIGNATURE_INVALID"

    # Signed bytes vs. delivered bytes: keep the signature of the original body
    # and change the body, which must fail verification over the raw request.
    original = json.dumps(payload).encode()
    stamp = str(int(timezone.now().timestamp()))
    signature = SandboxGateway().sign_raw(original, stamp)
    tampered_raw = json.dumps({**payload, "amount": "1.00"}).encode()
    tampered = unsigned.post("/api/v1/webhooks/payments/sandbox/", data=tampered_raw,
                             content_type="application/json",
                             HTTP_X_ATLAS_SIGNATURE=signature,
                             HTTP_X_ATLAS_TIMESTAMP=stamp)
    assert tampered.status_code == 401
    assert tampered.data["error"]["code"] == "WEBHOOK_SIGNATURE_INVALID"
    assert Booking.objects.get(reference=reference).amount_paid == 0


def test_verified_webhook_confirms_the_booking_and_replays_idempotently(
    db, customer, package, fx_rate
):
    client, reference, payment, payload = _confirmed_booking(
        db, customer, package, fx_rate)
    first = _webhook(APIClient(), payload)
    assert first.status_code == 200, first.content
    booking = Booking.objects.get(reference=reference)
    assert booking.status == "CONFIRMED"
    assert booking.amount_paid == booking.total_amount
    assert booking.payment_status == PaymentStatus.SUCCEEDED

    # A retry of the same provider event is accepted but not applied twice.
    second = _webhook(APIClient(), payload)
    assert second.status_code == 200
    assert second.data["data"]["outcome"] == "IGNORED_DUPLICATE"
    assert Booking.objects.get(reference=reference).allocations.count() == 1


def test_stale_webhook_timestamp_is_rejected(db, customer):
    payload = {"event_id": f"evt_{uuid.uuid4().hex[:8]}",
               "payment_reference": "PAY-UNKNOWN", "status": "succeeded"}
    old = int((timezone.now() - timedelta(minutes=10)).timestamp())
    response = _webhook(APIClient(), payload, timestamp=old)
    assert response.status_code == 401


def test_payment_status_is_scoped_to_its_owner(db, customer, package, fx_rate):
    _, _, payment, _ = _confirmed_booking(db, customer, package, fx_rate)
    assert _client(customer).get(
        f"/api/v1/payments/{payment['reference']}/").status_code == 200

    from django.contrib.auth import get_user_model

    other = get_user_model().objects.create_user(
        email="pay-other@test.local", password="TestPass!2026", first_name="Other",
        email_verified_at=timezone.now())
    assert _client(other).get(
        f"/api/v1/payments/{payment['reference']}/").status_code == 404


def test_payment_initiation_is_idempotent(db, customer, package, fx_rate):
    _, reference, _, _ = _confirmed_booking(db, customer, package, fx_rate)
    key = str(uuid.uuid4())
    client = _client(customer)
    first = client.post(f"/api/v1/bookings/{reference}/payments/", {},
                         format="json", HTTP_IDEMPOTENCY_KEY=key)
    second = client.post(f"/api/v1/bookings/{reference}/payments/", {},
                          format="json", HTTP_IDEMPOTENCY_KEY=key)
    assert first.status_code == 201
    assert second.status_code == 201
    assert second["Idempotent-Replay"] == "true"
    assert first.data["data"]["reference"] == second.data["data"]["reference"]


def test_refund_cannot_exceed_the_refundable_balance(db, customer, package, fx_rate):
    client, reference, _, payload = _confirmed_booking(db, customer, package, fx_rate)
    # Confirm the payment first: only paid money can be refunded.
    assert _webhook(APIClient(), payload).status_code == 200
    too_much = client.post(f"/api/v1/bookings/{reference}/refunds/", {
        "amount": "999999.00", "reason": "CUSTOMER_REQUEST",
    }, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))
    assert too_much.status_code == 400
    assert too_much.data["error"]["code"] == "VALIDATION_ERROR"

    ok = client.post(f"/api/v1/bookings/{reference}/refunds/", {
        "amount": "1000.00", "reason": "CUSTOMER_REQUEST",
        "note": "Goodwill",
    }, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))
    assert ok.status_code == 201, ok.content
    public_id = ok.data["data"]["public_id"]
    assert ok.data["data"]["status"] == RefundStatus.PENDING

    detail = client.get(f"/api/v1/refunds/{public_id}/")
    assert detail.status_code == 200
    assert detail.data["data"]["amount"] == "1000.00"


def test_refund_reason_must_be_an_allowed_code(db, customer, package, fx_rate):
    client, reference, _, payload = _confirmed_booking(db, customer, package, fx_rate)
    assert _webhook(APIClient(), payload).status_code == 200
    response = client.post(
        f"/api/v1/bookings/{reference}/refunds/",
        {"reason": "BECAUSE"}, format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))
    assert response.status_code == 400
    assert response.data["error"]["code"] == "VALIDATION_ERROR"


def _unknown_event() -> dict:
    return {"event_id": f"evt_{uuid.uuid4().hex[:8]}",
            "payment_reference": "PAY-UNKNOWN", "status": "succeeded"}


def test_webhook_rate_limit_is_configurable_and_bounds_abuse(db, customer):
    """The webhook throttle reads its rate per request, not at import."""
    rates = {**settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"],
             "webhook": "2/min"}
    with override_settings(REST_FRAMEWORK={
        **settings.REST_FRAMEWORK, "DEFAULT_THROTTLE_RATES": rates,
    }):
        cache.clear()
        try:
            client = APIClient()
            payload = _unknown_event()
            for _ in range(2):
                rejected = _webhook(client, payload, signature="not-a-signature")
                assert rejected.status_code == 401
            limited = _webhook(client, payload, signature="not-a-signature")
            assert limited.status_code == 429
            assert limited.data["error"]["code"] == "RATE_LIMITED"
            assert limited.data["error"]["request_id"]
            assert int(limited["Retry-After"]) >= 0
        finally:
            # Do not leak the strict budget into the shared test cache.
            cache.clear()


def test_a_valid_retry_after_a_rejected_attempt_is_accepted(
    db, customer, package, fx_rate
):
    _, reference, _, payload = _confirmed_booking(
        db, customer, package, fx_rate)
    rejected = _webhook(APIClient(), payload, signature="wrong-signature")
    assert rejected.status_code == 401
    assert rejected.data["error"]["code"] == "WEBHOOK_SIGNATURE_INVALID"

    accepted = _webhook(APIClient(), payload)
    assert accepted.status_code == 200, accepted.content
    assert accepted.data["data"]["outcome"] == "APPLIED"
    assert Booking.objects.get(reference=reference).status == "CONFIRMED"
