"""SSLCommerz sandbox integration tests with mocked provider responses."""
from __future__ import annotations

import json
import ssl
import threading

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import close_old_connections, connection
from django.test import Client
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.bookings.services import create_hotel_booking
from apps.core.enums import BookingStatus, PaymentStatus
from apps.core.models import OutboxEvent
from apps.payments.gateways import (
    GatewayError,
    SSLCommerzGateway,
    SandboxGateway,
)
from apps.payments.models import Payment, PaymentEvent
from apps.payments.services import payment_checkout_url, start_payment

pytestmark = pytest.mark.django_db


@pytest.fixture
def ssl_settings(settings):
    settings.ATLAS = {
        **settings.ATLAS,
        "PAYMENT_GATEWAY": "sslcommerz",
        "SSLCOMMERZ": {
            "MODE": "sandbox",
            "STORE_ID": "test_store",
            "STORE_PASSWORD": "test_store_secret",
            "TIMEOUT_SECONDS": 5,
        },
    }
    settings.ATLAS_SITE_URL = "https://atlas.example.com"
    return settings


@pytest.fixture
def booking(customer, inventory, stay_dates):
    check_in, check_out = stay_dates
    return create_hotel_booking(
        customer=customer,
        room_type=inventory,
        check_in=check_in,
        check_out=check_out,
        rooms=1,
        adults=2,
        contact_name="SSL Tester",
        contact_email="ssl.tester@test.local",
        contact_phone="01712345678",
    )


def _mock_session(monkeypatch, response: dict | None = None):
    captured = {}

    def fake_post(self, url, params):
        captured["url"] = url
        captured["params"] = params
        data = {
            "status": "SUCCESS",
            "GatewayPageURL": (
                "https://sandbox.sslcommerz.com/gwprocess/v4/checkout/session-1"
            ),
            "sessionkey": "session-1",
            "tran_id": params["tran_id"],
        }
        if response is not None:
            data = dict(response)
        return data

    monkeypatch.setattr(SSLCommerzGateway, "_post_form", fake_post)
    return captured


def _mock_validation(monkeypatch, payment, *, omit=(), **overrides):
    calls = []

    def fake_get(self, url, params):
        calls.append((url, params))
        data = {
            "status": "VALID",
            "tran_id": payment.reference,
            "val_id": params["val_id"],
            "amount": str(payment.amount),
            "currency": payment.currency,
            "risk_level": "0",
        }
        data.update(overrides)
        for key in omit:
            data.pop(key, None)
        return data

    monkeypatch.setattr(SSLCommerzGateway, "_get_json", fake_get)
    return calls


def _start(monkeypatch, booking, response: dict | None = None):
    _mock_session(monkeypatch, response)
    return start_payment(booking, actor=booking.customer)


def _callback_post(client, result, payment, *, val_id="val-1", status="VALID",
                   extra: dict | None = None):
    data = {
        "tran_id": payment.reference,
        "val_id": val_id,
        "status": status,
        "amount": str(payment.amount),
        "currency": payment.currency,
        "bank_tran_id": f"bank-{val_id}",
    }
    if extra:
        data.update(extra)
    return client.post(
        reverse("sslcommerz_callback", kwargs={"result": result}), data
    )


def test_session_creation_uses_sandbox_endpoint_and_linked_transaction(
    ssl_settings, booking, monkeypatch
):
    captured = _mock_session(monkeypatch)
    payment = start_payment(booking, actor=booking.customer)

    assert payment.gateway == "sslcommerz"
    assert payment.is_sandbox is True
    assert payment.status == PaymentStatus.PENDING
    assert payment.gateway_payment_id == "session-1"
    params = captured["params"]
    assert captured["url"] == SSLCommerzGateway.SANDBOX_SESSION_URL
    assert params["tran_id"] == payment.reference
    assert params["total_amount"] == str(payment.amount)
    assert params["currency"] == payment.currency
    assert params["store_id"] == "test_store"
    assert params["store_passwd"] == "test_store_secret"
    assert params["success_url"] == (
        "https://atlas.example.com/payments/sslcommerz/callback/success/"
    )
    assert params["fail_url"] == (
        "https://atlas.example.com/payments/sslcommerz/callback/fail/"
    )
    assert params["cancel_url"] == (
        "https://atlas.example.com/payments/sslcommerz/callback/cancel/"
    )
    assert params["ipn_url"] == "https://atlas.example.com/payments/sslcommerz/ipn/"
    assert payment.raw_response["checkout_url"] == (
        "https://sandbox.sslcommerz.com/gwprocess/v4/checkout/session-1"
    )
    assert payment_checkout_url(payment) == payment.raw_response["checkout_url"]
    assert "store_passwd" not in json.dumps(payment.raw_response)
    assert "test_store_secret" not in json.dumps(payment.raw_response)


def test_live_mode_selects_live_endpoints_and_tls_12(ssl_settings):
    ssl_settings.ATLAS = {
        **ssl_settings.ATLAS,
        "SSLCOMMERZ": {
            **ssl_settings.ATLAS["SSLCOMMERZ"],
            "MODE": "live",
        },
    }
    gateway = SSLCommerzGateway()
    assert gateway.session_url == SSLCommerzGateway.LIVE_SESSION_URL
    assert gateway.validation_url == SSLCommerzGateway.LIVE_VALIDATION_URL
    assert gateway.is_sandbox is False
    assert gateway._tls_context().minimum_version == ssl.TLSVersion.TLSv1_2
    with pytest.raises(GatewayError):
        gateway._assert_https_endpoint(
            "http://sandbox.sslcommerz.com/gwprocess/v4/api.php"
        )


def test_session_creation_failure_marks_attempt_failed(
    ssl_settings, booking, monkeypatch
):
    with pytest.raises(GatewayError):
        _start(monkeypatch, booking, {"status": "FAILED", "failedreason": "bad store"})
    payment = Payment.objects.get()
    booking.refresh_from_db()
    assert payment.status == PaymentStatus.FAILED
    assert payment.failure_reason
    assert payment.raw_response["error"] == "session_failed"
    assert booking.status == BookingStatus.PENDING_PAYMENT
    assert booking.payment_status == PaymentStatus.FAILED
    assert "test_store_secret" not in json.dumps(payment.raw_response)


@pytest.mark.parametrize("response", [
    {"status": "SUCCESS"},
    {"status": "SUCCESS", "GatewayPageURL": "http://evil.example/checkout"},
    {"status": "SUCCESS", "GatewayPageURL": "https://evil.example/checkout"},
])
def test_invalid_provider_response_or_redirect_is_rejected(
    ssl_settings, booking, monkeypatch, response
):
    with pytest.raises(GatewayError) as exc:
        _start(monkeypatch, booking, response)
    payment = Payment.objects.get()
    assert exc.value.code == "invalid_provider_response"
    assert payment.status == PaymentStatus.FAILED
    assert payment.raw_response.get("checkout_url") is None


def test_session_creation_timeout_keeps_payment_pending(
    ssl_settings, booking, monkeypatch
):
    def timeout(self, url, params):
        raise GatewayError(
            "The payment provider timed out.",
            code="provider_timeout",
            retryable=True,
        )

    monkeypatch.setattr(SSLCommerzGateway, "_post_form", timeout)
    with pytest.raises(GatewayError):
        start_payment(booking, actor=booking.customer)
    payment = Payment.objects.get()
    assert payment.status == PaymentStatus.PENDING
    assert payment.failure_reason
    assert payment.raw_response["error"] == "provider_timeout"


def test_web_and_api_return_the_hosted_checkout_url(
    ssl_settings, booking, monkeypatch
):
    _mock_session(monkeypatch)
    expected = "https://sandbox.sslcommerz.com/gwprocess/v4/checkout/session-1"

    web = Client()
    web.force_login(booking.customer)
    response = web.post(
        reverse("bookings:pay", args=[booking.reference]),
        {"idempotency_key": "ssl-web-pay-1"},
    )
    assert response.status_code == 302
    assert response["Location"] == expected

    api = APIClient()
    api.force_authenticate(booking.customer)
    api_response = api.post(
        f"/api/v1/bookings/{booking.reference}/payments/",
        {},
        format="json",
        HTTP_IDEMPOTENCY_KEY="ssl-api-pay-1",
    )
    assert api_response.status_code == 201
    assert api_response.data["data"]["checkout_url"] == expected
    assert Payment.objects.filter(gateway="sslcommerz").count() == 2


def test_successful_validated_transaction_confirms_booking(
    ssl_settings, booking, monkeypatch
):
    payment = _start(monkeypatch, booking)
    validation_calls = _mock_validation(monkeypatch, payment)
    response = _callback_post(
        Client(), "success", payment, val_id="val-success"
    )
    assert response.status_code == 302
    payment.refresh_from_db()
    booking.refresh_from_db()
    assert payment.status == PaymentStatus.SUCCEEDED
    assert payment.verified_at is not None
    assert booking.status == BookingStatus.CONFIRMED
    assert booking.amount_paid == booking.total_amount
    assert payment.allocations.count() == 1
    assert PaymentEvent.objects.get(
        gateway="sslcommerz", event_id="val-success"
    ).outcome == "APPLIED"
    assert validation_calls[0][1]["val_id"] == "val-success"
    assert validation_calls[0][1]["store_id"] == "test_store"
    assert booking.documents.filter(document_type="INVOICE").count() == 1


def test_failed_provider_status_does_not_confirm_booking(
    ssl_settings, booking, monkeypatch
):
    payment = _start(monkeypatch, booking)
    _mock_validation(monkeypatch, payment, status="FAILED")
    response = _callback_post(
        Client(), "fail", payment, val_id="val-failed", status="FAILED"
    )
    assert response.status_code == 302
    payment.refresh_from_db()
    booking.refresh_from_db()
    assert payment.status == PaymentStatus.FAILED
    assert payment.allocations.count() == 0
    assert booking.status == BookingStatus.PENDING_PAYMENT
    assert booking.payment_status == PaymentStatus.FAILED


@pytest.mark.parametrize("result,status", [
    ("cancel", "CANCELLED"),
    ("fail", "FAILED"),
])
def test_unverified_failure_callback_leaves_payment_unchanged(
    ssl_settings, booking, monkeypatch, result, status
):
    payment = _start(monkeypatch, booking)
    response = Client().post(
        reverse("sslcommerz_callback", kwargs={"result": result}),
        {
            "tran_id": payment.reference,
            "status": status,
            "bank_tran_id": f"bank-unverified-{result}",
        },
    )
    assert response.status_code == 302
    payment.refresh_from_db()
    booking.refresh_from_db()
    assert payment.status == PaymentStatus.PENDING
    assert payment.failure_reason == ""
    assert payment.allocations.count() == 0
    assert booking.status == BookingStatus.PENDING_PAYMENT
    assert booking.payment_status == PaymentStatus.PENDING
    event = PaymentEvent.objects.get(
        gateway="sslcommerz",
        event_id=(
            f"{payment.reference}:{status}:bank-unverified-{result}"
        ),
    )
    assert event.event_type == "payment.reconciliation"
    assert event.outcome == "REQUIRES_RECONCILIATION"


def test_unknown_or_mismatched_transaction_is_rejected(
    ssl_settings, booking, monkeypatch
):
    unknown = Client().post(
        reverse("sslcommerz_callback", kwargs={"result": "success"}),
        {
            "tran_id": "PAY-UNKNOWN",
            "val_id": "val-unknown",
            "status": "VALID",
        },
    )
    assert unknown.status_code == 400

    payment = _start(monkeypatch, booking)
    _mock_validation(monkeypatch, payment, tran_id="PAY-OTHER")
    response = _callback_post(
        Client(), "success", payment, val_id="val-mismatch"
    )
    assert response.status_code == 400
    payment.refresh_from_db()
    booking.refresh_from_db()
    assert payment.status == PaymentStatus.PENDING
    assert booking.status == BookingStatus.PENDING_PAYMENT
    assert payment.allocations.count() == 0


def test_amount_mismatch_holds_payment_for_reconciliation(
    ssl_settings, booking, monkeypatch
):
    payment = _start(monkeypatch, booking)
    _mock_validation(monkeypatch, payment, amount="1.00")
    response = _callback_post(Client(), "success", payment, val_id="val-amount")
    assert response.status_code == 302
    payment.refresh_from_db()
    booking.refresh_from_db()
    assert payment.status == PaymentStatus.PENDING
    assert payment.allocations.count() == 0
    assert booking.status == BookingStatus.PENDING_PAYMENT
    assert PaymentEvent.objects.get(
        gateway="sslcommerz", event_id="val-amount"
    ).outcome == "REQUIRES_RECONCILIATION"


def test_currency_mismatch_holds_payment_for_reconciliation(
    ssl_settings, booking, monkeypatch
):
    payment = _start(monkeypatch, booking)
    _mock_validation(monkeypatch, payment, currency="USD")
    response = _callback_post(Client(), "success", payment, val_id="val-currency")
    assert response.status_code == 302
    payment.refresh_from_db()
    booking.refresh_from_db()
    assert payment.status == PaymentStatus.PENDING
    assert payment.allocations.count() == 0
    assert booking.status == BookingStatus.PENDING_PAYMENT
    assert PaymentEvent.objects.get(
        gateway="sslcommerz", event_id="val-currency"
    ).outcome == "REQUIRES_RECONCILIATION"


def test_duplicate_ipn_is_ignored_and_allocation_is_idempotent(
    ssl_settings, booking, monkeypatch
):
    payment = _start(monkeypatch, booking)
    _mock_validation(monkeypatch, payment)
    payload = {
        "tran_id": payment.reference,
        "val_id": "val-ipn-1",
        "status": "VALID",
        "amount": str(payment.amount),
        "currency": payment.currency,
    }
    first = Client().post(reverse("sslcommerz_ipn"), payload)
    second = Client().post(reverse("sslcommerz_ipn"), payload)
    assert first.status_code == 200
    assert second.status_code == 200
    assert PaymentEvent.objects.filter(
        gateway="sslcommerz", event_id="val-ipn-1"
    ).count() == 1
    payment.refresh_from_db()
    booking.refresh_from_db()
    assert payment.status == PaymentStatus.SUCCEEDED
    assert payment.allocations.count() == 1
    assert booking.amount_paid == booking.total_amount
    assert booking.status == BookingStatus.CONFIRMED


def test_replayed_success_with_new_event_id_does_not_double_allocate(
    ssl_settings, booking, monkeypatch
):
    payment = _start(monkeypatch, booking)
    _mock_validation(monkeypatch, payment)
    first = _callback_post(Client(), "success", payment, val_id="val-replay-1")
    second = _callback_post(Client(), "success", payment, val_id="val-replay-2")
    assert first.status_code == 302
    assert second.status_code == 302
    payment.refresh_from_db()
    booking.refresh_from_db()
    assert payment.allocations.count() == 1
    assert booking.amount_paid == booking.total_amount
    assert PaymentEvent.objects.get(
        gateway="sslcommerz", event_id="val-replay-2"
    ).outcome == "IGNORED_DUPLICATE"


def test_risk_level_payment_is_held_for_manual_verification(
    ssl_settings, booking, monkeypatch
):
    payment = _start(monkeypatch, booking)
    _mock_validation(monkeypatch, payment, risk_level="1")
    response = _callback_post(Client(), "success", payment, val_id="val-risk")
    assert response.status_code == 302
    payment.refresh_from_db()
    booking.refresh_from_db()
    assert payment.status == PaymentStatus.PENDING
    assert payment.allocations.count() == 0
    assert booking.status == BookingStatus.PENDING_PAYMENT
    assert PaymentEvent.objects.get(
        gateway="sslcommerz", event_id="val-risk"
    ).outcome == "REQUIRES_RECONCILIATION"
    assert payment.raw_response["risk_review"]["risk_level"] == "1"
    assert OutboxEvent.objects.filter(event_type="payment.manual_review").exists()


def test_provider_validation_timeout_returns_retryable_failure(
    ssl_settings, booking, monkeypatch
):
    payment = _start(monkeypatch, booking)

    def timeout(self, url, params):
        raise GatewayError(
            "The payment provider timed out.",
            code="provider_timeout",
            retryable=True,
        )

    monkeypatch.setattr(SSLCommerzGateway, "_get_json", timeout)
    response = Client().post(
        reverse("sslcommerz_ipn"),
        {
            "tran_id": payment.reference,
            "val_id": "val-timeout",
            "status": "VALID",
            "amount": str(payment.amount),
            "currency": payment.currency,
        },
    )
    assert response.status_code == 503
    payment.refresh_from_db()
    booking.refresh_from_db()
    assert payment.status == PaymentStatus.PENDING
    assert payment.allocations.count() == 0
    assert booking.status == BookingStatus.PENDING_PAYMENT


def test_unauthorized_payment_and_gateway_paths_are_blocked(
    ssl_settings, booking, monkeypatch
):
    payment = _start(monkeypatch, booking)
    other = get_user_model().objects.create_user(
        email="ssl-other@test.local",
        password="TestPass!2026",
        first_name="Other",
        email_verified_at=timezone.now(),
    )

    web = Client()
    web.force_login(other)
    assert web.get(
        reverse("bookings:pay", args=[booking.reference])
    ).status_code == 404

    api = APIClient()
    api.force_authenticate(other)
    assert api.get(f"/api/v1/payments/{payment.reference}/").status_code == 404

    owner_api = APIClient()
    owner_api.force_authenticate(booking.customer)
    assert owner_api.get(
        f"/api/v1/payments/{payment.reference}/"
    ).status_code == 200

    owner_web = Client()
    owner_web.force_login(booking.customer)
    assert owner_web.get(
        reverse("payments:sandbox", args=[payment.reference])
    ).status_code == 404

    payload = {
        "event_id": "evt-cross-gateway",
        "payment_reference": payment.reference,
        "status": "succeeded",
        "amount": str(payment.amount),
        "currency": payment.currency,
    }
    sandbox_response = Client().post(
        reverse("payments:webhook", args=["sandbox"]),
        data=json.dumps(payload),
        content_type="application/json",
        HTTP_X_ATLAS_SIGNATURE=SandboxGateway().sign(payload),
    )
    assert sandbox_response.status_code == 400
    assert sandbox_response.json()["outcome"] == "REJECTED"
    payment.refresh_from_db()
    assert payment.status == PaymentStatus.PENDING
    assert payment.allocations.count() == 0


def test_success_callback_without_validation_id_is_rejected(
    ssl_settings, booking, monkeypatch
):
    payment = _start(monkeypatch, booking)
    response = _callback_post(
        Client(), "success", payment, val_id="", status="VALID"
    )
    assert response.status_code == 400
    payment.refresh_from_db()
    assert payment.status == PaymentStatus.PENDING
    assert payment.allocations.count() == 0


def test_matching_store_id_validation_is_accepted(
    ssl_settings, booking, monkeypatch
):
    payment = _start(monkeypatch, booking)
    _mock_validation(monkeypatch, payment, store_id="test_store")
    response = _callback_post(
        Client(), "success", payment, val_id="val-store-match"
    )
    assert response.status_code == 302
    payment.refresh_from_db()
    booking.refresh_from_db()
    assert payment.status == PaymentStatus.SUCCEEDED
    assert payment.allocations.count() == 1
    assert booking.status == BookingStatus.CONFIRMED


def test_store_id_mismatch_is_rejected(
    ssl_settings, booking, monkeypatch
):
    payment = _start(monkeypatch, booking)
    _mock_validation(monkeypatch, payment, store_id="other_store")
    response = _callback_post(
        Client(), "success", payment, val_id="val-store-mismatch"
    )
    assert response.status_code == 400
    payment.refresh_from_db()
    booking.refresh_from_db()
    assert payment.status == PaymentStatus.PENDING
    assert payment.allocations.count() == 0
    assert booking.status == BookingStatus.PENDING_PAYMENT
    assert PaymentEvent.objects.get(
        gateway="sslcommerz", event_id="val-store-mismatch"
    ).outcome == "REJECTED"


@pytest.mark.parametrize("risk_level", [
    "", None, "   ", "unknown", "1", "0.5", "-1", "NaN",
])
def test_missing_empty_unknown_or_unsafe_risk_level_is_risky(risk_level):
    assert SSLCommerzGateway.is_risky(risk_level) is True


@pytest.mark.parametrize("risk_level", [
    "0", "0.0", "0.00", "low", "LOW", "safe", "green",
])
def test_recognized_safe_risk_levels_are_not_risky(risk_level):
    assert SSLCommerzGateway.is_risky(risk_level) is False


@pytest.mark.parametrize("case,omit,overrides", [
    ("missing", ("risk_level",), {}),
    ("empty", (), {"risk_level": ""}),
    ("unknown", (), {"risk_level": "unknown"}),
])
def test_missing_empty_or_unknown_risk_level_goes_to_manual_review(
    ssl_settings, booking, monkeypatch, case, omit, overrides
):
    payment = _start(monkeypatch, booking)
    _mock_validation(monkeypatch, payment, omit=omit, **overrides)
    response = _callback_post(
        Client(), "success", payment, val_id=f"val-risk-{case}"
    )
    assert response.status_code == 302
    payment.refresh_from_db()
    booking.refresh_from_db()
    assert payment.status == PaymentStatus.PENDING
    assert payment.allocations.count() == 0
    assert booking.status == BookingStatus.PENDING_PAYMENT
    assert PaymentEvent.objects.get(
        gateway="sslcommerz", event_id=f"val-risk-{case}"
    ).outcome == "REQUIRES_RECONCILIATION"
    assert "risk_review" in payment.raw_response
    assert OutboxEvent.objects.filter(
        event_type="payment.manual_review"
    ).exists()


class _FakeResponse:
    def __init__(self, body: bytes):
        self.body = body

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False


@pytest.mark.parametrize("body", [b"not json", b"[]", b"null"])
def test_malformed_provider_response_is_rejected(
    ssl_settings, monkeypatch, body
):
    def fake_urlopen(request, timeout=None, context=None):
        return _FakeResponse(body)

    monkeypatch.setattr(
        "apps.payments.gateways.urllib_request.urlopen", fake_urlopen
    )
    gateway = SSLCommerzGateway()
    with pytest.raises(GatewayError) as exc:
        gateway._get_json(gateway.validation_url, {"val_id": "val-malformed"})
    assert exc.value.code == "invalid_provider_response"


def test_malformed_validation_response_returns_503_and_keeps_payment_pending(
    ssl_settings, booking, monkeypatch
):
    payment = _start(monkeypatch, booking)

    def invalid(self, url, params):
        raise GatewayError(
            "The payment provider returned an invalid response.",
            code="invalid_provider_response",
        )

    monkeypatch.setattr(SSLCommerzGateway, "_get_json", invalid)
    response = _callback_post(
        Client(), "success", payment, val_id="val-malformed-callback"
    )
    assert response.status_code == 503
    payment.refresh_from_db()
    booking.refresh_from_db()
    assert payment.status == PaymentStatus.PENDING
    assert payment.allocations.count() == 0
    assert booking.status == BookingStatus.PENDING_PAYMENT


@pytest.mark.parametrize("overrides,fragment", [
    ({"STORE_ID": ""}, "credentials are not configured"),
    ({"STORE_PASSWORD": ""}, "credentials are not configured"),
    ({"MODE": "staging"}, "mode must be sandbox or live"),
    ({"TIMEOUT_SECONDS": "not-a-number"}, "timeout must be a number"),
    ({"TIMEOUT_SECONDS": 0}, "timeout must be between 1 and 120"),
    ({"TIMEOUT_SECONDS": 121}, "timeout must be between 1 and 120"),
])
def test_invalid_sslcommerz_configuration_is_rejected(
    ssl_settings, overrides, fragment
):
    ssl_settings.ATLAS = {
        **ssl_settings.ATLAS,
        "SSLCOMMERZ": {
            **ssl_settings.ATLAS["SSLCOMMERZ"],
            **overrides,
        },
    }
    with pytest.raises(GatewayError) as exc:
        SSLCommerzGateway()
    assert exc.value.code == "configuration_error"
    assert fragment in str(exc.value)


def test_callback_rate_limit_blocks_excessive_validation_calls(
    ssl_settings, booking, monkeypatch
):
    ssl_settings.ATLAS = {
        **ssl_settings.ATLAS,
        "SSLCOMMERZ": {
            **ssl_settings.ATLAS["SSLCOMMERZ"],
            "CALLBACK_RATE_LIMIT": "2/min",
        },
    }
    payment = _start(monkeypatch, booking)
    calls = _mock_validation(monkeypatch, payment, status="PENDING")
    cache.clear()
    try:
        client = Client()
        for _ in range(2):
            response = _callback_post(
                client, "success", payment, val_id="val-rate-callback",
                status="PENDING",
            )
            assert response.status_code == 302
        assert len(calls) == 2
        limited = _callback_post(
            client, "success", payment, val_id="val-rate-callback",
            status="PENDING",
        )
        assert limited.status_code == 429
        assert int(limited["Retry-After"]) >= 1
        assert len(calls) == 2
        payment.refresh_from_db()
        assert payment.status == PaymentStatus.PENDING
        assert payment.allocations.count() == 0
    finally:
        cache.clear()


def test_ipn_rate_limit_blocks_excessive_validation_calls(
    ssl_settings, booking, monkeypatch
):
    ssl_settings.ATLAS = {
        **ssl_settings.ATLAS,
        "SSLCOMMERZ": {
            **ssl_settings.ATLAS["SSLCOMMERZ"],
            "IPN_RATE_LIMIT": "2/min",
        },
    }
    payment = _start(monkeypatch, booking)
    calls = _mock_validation(monkeypatch, payment, status="PENDING")
    payload = {
        "tran_id": payment.reference,
        "val_id": "val-rate-ipn",
        "status": "PENDING",
        "amount": str(payment.amount),
        "currency": payment.currency,
    }
    cache.clear()
    try:
        client = Client()
        for _ in range(2):
            response = client.post(reverse("sslcommerz_ipn"), payload)
            assert response.status_code == 200
        assert len(calls) == 2
        limited = client.post(reverse("sslcommerz_ipn"), payload)
        assert limited.status_code == 429
        assert int(limited["Retry-After"]) >= 1
        assert len(calls) == 2
        payment.refresh_from_db()
        assert payment.status == PaymentStatus.PENDING
        assert payment.allocations.count() == 0
    finally:
        cache.clear()


@pytest.mark.mysql_only
@pytest.mark.slow
@pytest.mark.django_db(transaction=True)
def test_concurrent_duplicate_ipn_allocates_once(
    ssl_settings, booking, monkeypatch
):
    payment = _start(monkeypatch, booking)
    _mock_validation(monkeypatch, payment)
    barrier = threading.Barrier(2)
    results = []
    payload = {
        "tran_id": payment.reference,
        "val_id": "val-concurrent-same",
        "status": "VALID",
        "amount": str(payment.amount),
        "currency": payment.currency,
    }

    def attempt(label):
        close_old_connections()
        try:
            barrier.wait(timeout=5)
            response = Client().post(reverse("sslcommerz_ipn"), payload)
            results.append((label, response.status_code))
        except Exception as exc:  # noqa: BLE001 - reported by the assertion
            results.append((label, f"error:{exc}"))
        finally:
            connection.close()

    threads = [
        threading.Thread(target=attempt, args=(f"ipn-{index}",))
        for index in range(2)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert len(results) == 2, results
    assert all(code == 200 for _, code in results), results
    payment.refresh_from_db()
    booking.refresh_from_db()
    assert payment.status == PaymentStatus.SUCCEEDED
    assert payment.allocations.count() == 1
    assert PaymentEvent.objects.filter(
        gateway="sslcommerz", event_id="val-concurrent-same"
    ).count() == 1
    assert booking.amount_paid == booking.total_amount
    assert booking.status == BookingStatus.CONFIRMED


@pytest.mark.mysql_only
@pytest.mark.slow
@pytest.mark.django_db(transaction=True)
def test_concurrent_callback_and_ipn_cannot_double_allocate(
    ssl_settings, booking, monkeypatch
):
    payment = _start(monkeypatch, booking)
    _mock_validation(monkeypatch, payment)
    barrier = threading.Barrier(2)
    results = []

    def attempt(label):
        close_old_connections()
        try:
            barrier.wait(timeout=5)
            if label == "callback":
                response = _callback_post(
                    Client(), "success", payment,
                    val_id="val-concurrent-callback",
                )
            else:
                response = Client().post(
                    reverse("sslcommerz_ipn"),
                    {
                        "tran_id": payment.reference,
                        "val_id": "val-concurrent-ipn",
                        "status": "VALID",
                        "amount": str(payment.amount),
                        "currency": payment.currency,
                    },
                )
            results.append((label, response.status_code))
        except Exception as exc:  # noqa: BLE001 - reported by the assertion
            results.append((label, f"error:{exc}"))
        finally:
            connection.close()

    threads = [
        threading.Thread(target=attempt, args=(label,))
        for label in ("callback", "ipn")
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert dict(results) == {"callback": 302, "ipn": 200}, results
    payment.refresh_from_db()
    booking.refresh_from_db()
    assert payment.status == PaymentStatus.SUCCEEDED
    assert payment.allocations.count() == 1
    assert booking.amount_paid == booking.total_amount
    assert booking.status == BookingStatus.CONFIRMED
    outcomes = set(PaymentEvent.objects.filter(
        gateway="sslcommerz",
        event_id__in=["val-concurrent-callback", "val-concurrent-ipn"],
    ).values_list("outcome", flat=True))
    assert outcomes == {"APPLIED", "IGNORED_DUPLICATE"}
