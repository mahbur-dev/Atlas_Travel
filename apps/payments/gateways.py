"""Payment gateway adapter boundary.

Only a sandbox adapter ships with this project: no live credentials exist, so no
code path can move real money. A real gateway is added later behind the same
interface without touching the booking or ledger logic (ADR-044).
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from decimal import Decimal

from django.conf import settings


@dataclass
class GatewayInitResult:
    gateway_payment_id: str
    checkout_url: str
    raw: dict


@dataclass
class WebhookVerification:
    valid: bool
    reason: str = ""


class BaseGateway:
    code = "base"

    def initiate(self, payment) -> GatewayInitResult:  # pragma: no cover - interface
        raise NotImplementedError

    def verify_webhook(self, payload: dict, signature: str) -> WebhookVerification:
        raise NotImplementedError

    def refund(self, refund) -> dict:  # pragma: no cover - interface
        raise NotImplementedError


class SandboxGateway(BaseGateway):
    """Deterministic local gateway: signs payloads with a dev-only secret."""

    code = "sandbox"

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


def get_gateway(code: str | None = None) -> BaseGateway:
    code = (code or settings.ATLAS.get("PAYMENT_GATEWAY", "sandbox")).lower()
    if code != "sandbox":
        # Never silently pretend a live gateway exists.
        raise ValueError(
            f"Gateway '{code}' is not configured. Only the sandbox adapter is available."
        )
    return SandboxGateway()
