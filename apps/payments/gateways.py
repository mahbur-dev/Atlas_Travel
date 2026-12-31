"""Payment gateway adapters.

The sandbox adapter is deterministic and local. The SSLCommerz adapter uses the
provider-hosted checkout page and always verifies a payment on the server before
the booking ledger is changed.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import secrets
import socket
import ssl
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from urllib import error as urllib_error
from urllib import parse as urllib_parse
from urllib import request as urllib_request

from django.conf import settings

logger = logging.getLogger("atlas.payments")


@dataclass
class GatewayInitResult:
    gateway_payment_id: str
    checkout_url: str
    raw: dict


@dataclass
class WebhookVerification:
    valid: bool
    reason: str = ""


@dataclass
class SSLCommerzValidation:
    valid: bool
    reason: str = ""
    code: str = ""
    data: dict = field(default_factory=dict)
    status: str = ""
    risk_level: str = ""


class GatewayError(ValueError):
    """A safe, operator-readable provider error.

    ``retryable`` is true when the provider outcome is unknown (timeout or
    transport failure) and the payment must stay pending. A non-retryable
    error means no provider session exists and the payment attempt failed.
    """

    def __init__(self, message: str, *, code: str = "provider_error",
                 retryable: bool = False):
        super().__init__(message)
        self.code = code
        self.retryable = retryable


class BaseGateway:
    code = "base"
    is_sandbox = True

    def initiate(self, payment) -> GatewayInitResult:  # pragma: no cover - interface
        raise NotImplementedError

    def verify_webhook(self, payload: dict, signature: str) -> WebhookVerification:
        raise NotImplementedError

    def verify_raw_webhook(self, raw_body: bytes, signature: str,
                           timestamp: str) -> WebhookVerification:
        return WebhookVerification(False, "raw webhook is not supported")

    def refund(self, refund) -> dict:  # pragma: no cover - interface
        raise NotImplementedError


class SandboxGateway(BaseGateway):
    """Deterministic local gateway: signs payloads with a dev-only secret."""

    code = "sandbox"
    is_sandbox = True

    def _secret(self) -> bytes:
        return (getattr(settings, "ATLAS", {}).get("SANDBOX_SECRET")
                or "dev-sandbox-secret").encode()

    def initiate(self, payment) -> GatewayInitResult:
        gateway_payment_id = f"SBX-{secrets.token_hex(6).upper()}"
        return GatewayInitResult(
            gateway_payment_id=gateway_payment_id,
            checkout_url=f"/payments/sandbox/{payment.reference}/",
            raw={"gateway": self.code, "gateway_payment_id": gateway_payment_id},
        )

    def sign(self, payload: dict) -> str:
        message = "|".join(
            str(payload.get(key, "")) for key in
            ("event_id", "payment_reference", "status", "amount", "currency")
        )
        return hmac.new(self._secret(), message.encode(), hashlib.sha256).hexdigest()

    def verify_webhook(self, payload: dict, signature: str) -> WebhookVerification:
        expected = self.sign(payload)
        if not signature:
            return WebhookVerification(False, "missing signature")
        if not hmac.compare_digest(expected, signature):
            return WebhookVerification(False, "signature mismatch")
        return WebhookVerification(True)

    def refund(self, refund) -> dict:
        # Sandbox refunds complete immediately and are clearly labelled.
        return {
            "gateway_refund_id": f"SBXRF-{secrets.token_hex(5).upper()}",
            "status": "refunded",
            "sandbox": True,
        }

    # -- raw-body webhook verification (API_CONTRACTS §8) -----------------
    def sign_raw(self, raw_body: bytes, timestamp: str) -> str:
        message = timestamp.encode() + b"." + raw_body
        return hmac.new(self._secret(), message, hashlib.sha256).hexdigest()

    def verify_raw_webhook(self, raw_body: bytes, signature: str,
                           timestamp: str) -> WebhookVerification:
        """Verify the signature over the raw body and the replay window."""
        if not signature:
            return WebhookVerification(False, "missing signature")
        if not timestamp or not str(timestamp).lstrip("-").isdigit():
            return WebhookVerification(False, "missing timestamp")
        tolerance = int(getattr(settings, "ATLAS", {}).get(
            "API_WEBHOOK_TOLERANCE_SECONDS", 300))
        try:
            from django.utils import timezone

            age = timezone.now().timestamp() - int(timestamp)
        except (TypeError, ValueError):
            return WebhookVerification(False, "invalid timestamp")
        if age > tolerance:
            return WebhookVerification(False, "timestamp outside the replay window")
        if age < -60:
            return WebhookVerification(False, "timestamp is in the future")
        expected = self.sign_raw(raw_body, str(timestamp))
        if not hmac.compare_digest(expected, signature):
            return WebhookVerification(False, "signature mismatch")
        return WebhookVerification(True)


class SSLCommerzGateway(BaseGateway):
    """SSLCommerz hosted checkout adapter with server-side order validation."""

    code = "sslcommerz"
    SANDBOX_SESSION_URL = "https://sandbox.sslcommerz.com/gwprocess/v4/api.php"
    LIVE_SESSION_URL = "https://securepay.sslcommerz.com/gwprocess/v4/api.php"
    SANDBOX_VALIDATION_URL = (
        "https://sandbox.sslcommerz.com/validator/api/validationserverAPI.php"
    )
    LIVE_VALIDATION_URL = (
        "https://securepay.sslcommerz.com/validator/api/validationserverAPI.php"
    )

    def __init__(self):
        config = dict(getattr(settings, "ATLAS", {}).get("SSLCOMMERZ", {}))
        self.mode = str(config.get("MODE", "sandbox")).strip().lower()
        if self.mode not in {"sandbox", "live"}:
            raise GatewayError(
                "SSLCommerz mode must be sandbox or live.",
                code="configuration_error",
            )
        self.is_sandbox = self.mode == "sandbox"
        self.store_id = str(config.get("STORE_ID", "")).strip()
        self.store_password = str(config.get("STORE_PASSWORD", "")).strip()
        try:
            self.timeout = float(config.get("TIMEOUT_SECONDS", 15))
        except (TypeError, ValueError) as exc:
            raise GatewayError(
                "SSLCommerz timeout must be a number.",
                code="configuration_error",
            ) from exc
        if not 1 <= self.timeout <= 120:
            raise GatewayError(
                "SSLCommerz timeout must be between 1 and 120 seconds.",
                code="configuration_error",
            )
        if not self.store_id or not self.store_password:
            raise GatewayError(
                "SSLCommerz credentials are not configured.",
                code="configuration_error",
            )

        if self.is_sandbox:
            self.session_url = self.SANDBOX_SESSION_URL
            self.validation_url = self.SANDBOX_VALIDATION_URL
            self.expected_host = "sandbox.sslcommerz.com"
        else:
            self.session_url = self.LIVE_SESSION_URL
            self.validation_url = self.LIVE_VALIDATION_URL
            self.expected_host = "securepay.sslcommerz.com"
        self._assert_https_endpoint(self.session_url)
        self._assert_https_endpoint(self.validation_url)

    def _assert_https_endpoint(self, url: str) -> None:
        parsed = urllib_parse.urlparse(url)
        if (
            parsed.scheme.lower() != "https"
            or not parsed.hostname
            or parsed.username
            or parsed.password
        ):
            raise GatewayError(
                "SSLCommerz endpoints must use HTTPS without embedded credentials.",
                code="configuration_error",
            )
        if parsed.hostname.lower() not in {
            "sandbox.sslcommerz.com", "securepay.sslcommerz.com",
        }:
            raise GatewayError(
                "SSLCommerz endpoint host is not recognised.",
                code="configuration_error",
            )

    @staticmethod
    def _tls_context() -> ssl.SSLContext:
        context = ssl.create_default_context()
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        return context

    def _request(self, url: str, params: dict, *, method: str) -> dict:
        self._assert_https_endpoint(url)
        encoded = urllib_parse.urlencode(params).encode("utf-8")
        if method == "GET":
            separator = "&" if "?" in url else "?"
            target = f"{url}{separator}{encoded.decode('ascii')}"
            data = None
        else:
            target = url
            data = encoded
        request = urllib_request.Request(
            target,
            data=data,
            method=method,
            headers={
                "Accept": "application/json",
                "Content-Type": "application/x-www-form-urlencoded",
                "User-Agent": "AtlasTravel/1.0",
            },
        )
        try:
            with urllib_request.urlopen(
                request, timeout=self.timeout, context=self._tls_context()
            ) as response:
                raw = response.read()
        except (TimeoutError, socket.timeout) as exc:
            raise GatewayError(
                "The payment provider timed out.",
                code="provider_timeout",
                retryable=True,
            ) from exc
        except urllib_error.HTTPError as exc:
            retryable = exc.code >= 500
            raise GatewayError(
                "The payment provider returned an HTTP error.",
                code="provider_http_error",
                retryable=retryable,
            ) from exc
        except urllib_error.URLError as exc:
            reason = getattr(exc, "reason", None)
            if isinstance(reason, (TimeoutError, socket.timeout)):
                raise GatewayError(
                    "The payment provider timed out.",
                    code="provider_timeout",
                    retryable=True,
                ) from exc
            if isinstance(reason, ssl.SSLError):
                raise GatewayError(
                    "Secure connection to the payment provider failed.",
                    code="provider_tls_error",
                    retryable=True,
                ) from exc
            raise GatewayError(
                "The payment provider is unavailable.",
                code="provider_unreachable",
                retryable=True,
            ) from exc
        except ssl.SSLError as exc:
            raise GatewayError(
                "Secure connection to the payment provider failed.",
                code="provider_tls_error",
                retryable=True,
            ) from exc
        except OSError as exc:
            raise GatewayError(
                "The payment provider is unavailable.",
                code="provider_unreachable",
                retryable=True,
            ) from exc

        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise GatewayError(
                "The payment provider returned an invalid response.",
                code="invalid_provider_response",
            ) from exc
        if not isinstance(data, dict):
            raise GatewayError(
                "The payment provider returned an invalid response.",
                code="invalid_provider_response",
            )
        return data

    def _post_form(self, url: str, params: dict) -> dict:
        return self._request(url, params, method="POST")

    def _get_json(self, url: str, params: dict) -> dict:
        return self._request(url, params, method="GET")

    def is_trusted_checkout_url(self, url: str) -> bool:
        parsed = urllib_parse.urlparse(str(url or ""))
        return (
            parsed.scheme.lower() == "https"
            and parsed.hostname is not None
            and parsed.hostname.lower() == self.expected_host
            and parsed.username is None
            and parsed.password is None
            and parsed.port in {None, 443}
            and bool(parsed.path)
        )

    SAFE_RISK_LEVELS = {"0", "0.0", "low", "safe", "green"}

    @classmethod
    def is_risky(cls, risk_level: str) -> bool:
        """Fail closed: missing or unknown risk levels need manual review."""
        text = str(risk_level or "").strip().lower()
        if not text:
            return True
        if text in cls.SAFE_RISK_LEVELS:
            return False
        try:
            value = Decimal(text)
        except (InvalidOperation, ValueError):
            return True
        if not value.is_finite():
            return True
        return value != 0

    def _callback_url(self, name: str, **kwargs) -> str:
        from django.urls import reverse

        site_url = str(getattr(settings, "ATLAS_SITE_URL", "")).strip().rstrip("/")
        parsed = urllib_parse.urlparse(site_url)
        if (
            parsed.scheme.lower() != "https"
            or not parsed.hostname
            or parsed.username
            or parsed.password
        ):
            if not self.is_sandbox:
                raise GatewayError(
                    "ATLAS_SITE_URL must use HTTPS for live SSLCommerz callbacks.",
                    code="configuration_error",
                )
            if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
                raise GatewayError(
                    "ATLAS_SITE_URL is not configured for payment callbacks.",
                    code="configuration_error",
                )
        return f"{site_url}{reverse(name, kwargs=kwargs)}"

    def initiate(self, payment) -> GatewayInitResult:
        booking = payment.booking
        customer = getattr(booking, "customer", None) if booking is not None else None
        if customer is None and payment.created_by_id:
            customer = payment.created_by
        contact_name = (
            getattr(booking, "contact_name", "")
            or (customer.get_full_name() if customer is not None else "")
            or "Atlas customer"
        )
        contact_email = (
            getattr(booking, "contact_email", "")
            or (getattr(customer, "email", "") if customer is not None else "")
            or str(settings.ATLAS.get("SUPPORT_EMAIL", "support@atlas.local"))
        )
        contact_phone = (
            getattr(booking, "contact_phone", "")
            or (getattr(customer, "phone", "") if customer is not None else "")
            or "01700000000"
        )
        tran_id = str(payment.reference)
        payload = {
            "store_id": self.store_id,
            "store_passwd": self.store_password,
            "total_amount": str(payment.amount),
            "currency": payment.currency,
            "tran_id": tran_id,
            "success_url": self._callback_url(
                "sslcommerz_callback", result="success"
            ),
            "fail_url": self._callback_url(
                "sslcommerz_callback", result="fail"
            ),
            "cancel_url": self._callback_url(
                "sslcommerz_callback", result="cancel"
            ),
            "ipn_url": self._callback_url("sslcommerz_ipn"),
            "cus_name": str(contact_name)[:100],
            "cus_email": str(contact_email)[:100],
            "cus_phone": str(contact_phone)[:30],
            "cus_add1": "Dhaka",
            "cus_city": "Dhaka",
            "cus_country": "Bangladesh",
            "shipping_method": "NO",
            "product_name": f"Atlas booking {booking.reference}" if booking else f"Atlas payment {payment.reference}",
            "product_category": "Travel",
            "product_profile": "general",
            "num_of_item": "1",
        }
        data = self._post_form(self.session_url, payload)
        status = str(data.get("status", "")).strip().upper()
        if status != "SUCCESS":
            raise GatewayError(
                "The payment session could not be started.",
                code="session_failed",
            )
        gateway_url = str(data.get("GatewayPageURL", "")).strip()
        if not gateway_url:
            raise GatewayError(
                "The payment provider returned an invalid checkout address.",
                code="invalid_provider_response",
            )
        if not self.is_trusted_checkout_url(gateway_url):
            raise GatewayError(
                "The payment provider returned an untrusted checkout address.",
                code="invalid_provider_response",
            )
        sessionkey = str(data.get("sessionkey") or "").strip()
        gateway_payment_id = (sessionkey or tran_id)[:80]
        raw = {
            "gateway": self.code,
            "mode": self.mode,
            "tran_id": tran_id,
            "status": "SUCCESS",
            "checkout_url": gateway_url,
        }
        return GatewayInitResult(
            gateway_payment_id=gateway_payment_id,
            checkout_url=gateway_url,
            raw=raw,
        )

    def validate_order(self, payment, val_id: str) -> SSLCommerzValidation:
        """Validate one transaction with SSLCommerz before any ledger update.

        Merchant binding uses the mandatory authenticated ``store_id`` and
        ``store_passwd`` credentials in the validation request. The official
        Order Validation response may omit ``store_id``; when it is returned it
        must match the configured store id.
        """
        val_id = str(val_id or "").strip()
        if not val_id:
            return SSLCommerzValidation(
                False, "missing validation id", "missing_val_id"
            )
        if payment.gateway != self.code or not payment.reference:
            return SSLCommerzValidation(
                False, "transaction does not belong to this gateway",
                "transaction_mismatch",
            )
        data = self._get_json(
            self.validation_url,
            {
                "val_id": val_id,
                "store_id": self.store_id,
                "store_passwd": self.store_password,
                "format": "json",
                "v": "1",
            },
        )
        if not data:
            return SSLCommerzValidation(
                False, "empty provider response", "invalid_provider_response", data
            )
        status = str(data.get("status", "")).strip().upper()
        risk_level = str(data.get("risk_level", "")).strip()
        if status not in {"VALID", "VALIDATED"}:
            return SSLCommerzValidation(
                False,
                f"provider status {status or 'missing'}",
                "provider_status",
                data,
                status,
                risk_level,
            )
        response_store_id = str(data.get("store_id", "")).strip()
        if response_store_id and response_store_id != self.store_id:
            return SSLCommerzValidation(
                False, "merchant store id mismatch", "merchant_mismatch",
                data, status, risk_level,
            )
        response_val_id = str(data.get("val_id", "")).strip()
        if response_val_id and response_val_id != val_id:
            return SSLCommerzValidation(
                False, "validation id mismatch", "transaction_mismatch",
                data, status, risk_level,
            )
        if str(data.get("tran_id", "")).strip() != payment.reference:
            return SSLCommerzValidation(
                False, "transaction id mismatch", "transaction_mismatch",
                data, status, risk_level,
            )
        try:
            amount = Decimal(str(data.get("amount", "")))
        except (InvalidOperation, TypeError, ValueError):
            return SSLCommerzValidation(
                False, "invalid amount", "amount_mismatch",
                data, status, risk_level,
            )
        if amount != payment.amount:
            return SSLCommerzValidation(
                False, "amount mismatch", "amount_mismatch",
                data, status, risk_level,
            )
        if str(data.get("currency", "")).strip().upper() != payment.currency.upper():
            return SSLCommerzValidation(
                False, "currency mismatch", "currency_mismatch",
                data, status, risk_level,
            )
        return SSLCommerzValidation(
            True, "", "", data, status, risk_level
        )

    def verify_webhook(self, payload: dict, signature: str) -> WebhookVerification:
        return WebhookVerification(
            False, "SSLCommerz notifications require server-side validation"
        )

    def verify_raw_webhook(self, raw_body: bytes, signature: str,
                           timestamp: str) -> WebhookVerification:
        return WebhookVerification(
            False, "SSLCommerz notifications require server-side validation"
        )

    def refund(self, refund) -> dict:
        raise GatewayError(
            "SSLCommerz refunds are not automated in this integration.",
            code="refund_not_supported",
        )


def get_gateway(code: str | None = None) -> BaseGateway:
    code = (code or settings.ATLAS.get("PAYMENT_GATEWAY", "sandbox")).lower()
    if code == "sandbox":
        return SandboxGateway()
    if code == "sslcommerz":
        return SSLCommerzGateway()
    # Never silently pretend an unknown gateway exists.
    raise ValueError(
        f"Gateway '{code}' is not configured. Available gateways: sandbox, sslcommerz."
    )
