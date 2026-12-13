"""One-time codes sent over WhatsApp.

A code is six digits, generated with a CSPRNG, stored only as a SHA-256 hash
bound to a random selector, valid for one short window and usable once. The
attempt counter and the resend window stop guessing and message flooding.
"""

from __future__ import annotations

import hashlib
import logging
import secrets
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from .models import OtpChallenge
from .whatsapp import WhatsAppError, config, deliver_authentication, normalize_phone

logger = logging.getLogger("atlas.notifications.otp")


class OtpError(Exception):
    """A code cannot be issued or verified. ``code`` is a stable reason."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _hash(selector: str, code: str) -> str:
    return hashlib.sha256(f"{selector}:{code}".encode("utf-8")).hexdigest()


def _int(cfg: dict, key: str, default: int) -> int:
    """Read an integer, keeping an explicit 0 (0 seconds is a valid window)."""
    value = cfg.get(key)
    if value is None or value == "":
        return default
    return int(value)


def _settings() -> tuple[int, int, int, int]:
    cfg = config()
    return (
        _int(cfg, "OTP_TTL_SECONDS", 300),
        _int(cfg, "OTP_MAX_ATTEMPTS", 5),
        _int(cfg, "OTP_RESEND_SECONDS", 60),
        _int(cfg, "OTP_MAX_PER_DAY", 10),
    )


def issue_otp(phone: str, purpose: str, *, user=None, request_ip=None, locale: str = "en",
              send: bool = True) -> OtpChallenge:
    """Create a challenge and send the code. Raises :class:`OtpError`."""
    number = normalize_phone(phone)
    if not number:
        raise OtpError("invalid_phone")
    if not config().get("ENABLED", False):
        raise OtpError("channel_disabled")

    ttl, _max_attempts, resend_seconds, max_per_day = _settings()
    now = timezone.now()

    last = OtpChallenge.objects.filter(phone=number, purpose=purpose).order_by("-created_at").first()
    if last is not None and (now - last.created_at).total_seconds() < resend_seconds:
        raise OtpError("resend_too_soon")
    issued_today = OtpChallenge.objects.filter(
        phone=number, purpose=purpose, created_at__gte=now - timedelta(hours=24)
    ).count()
    if issued_today >= max_per_day:
        raise OtpError("too_many_requests")

    # Only the newest code may work.
    OtpChallenge.objects.filter(
        phone=number, purpose=purpose, consumed_at__isnull=True
    ).update(consumed_at=now)

    code = f"{secrets.randbelow(10**6):06d}"
    selector = secrets.token_urlsafe(12).replace("-", "").replace("_", "")[:16]
    challenge = OtpChallenge.objects.create(
        user=user if getattr(user, "pk", None) else None,
        phone=number,
        purpose=purpose,
        selector=selector,
        code_hash=_hash(selector, code),
        expires_at=now + timedelta(seconds=ttl),
        request_ip=request_ip,
    )
    if send:
        try:
            deliver_authentication(number, code, purpose=purpose, locale=locale)
        except WhatsAppError as exc:
            challenge.consumed_at = timezone.now()
            challenge.save(update_fields=["consumed_at"])
            logger.warning("OTP delivery failed for %s: %s", purpose, exc)
            raise OtpError("delivery_failed") from exc
    return challenge


def verify_otp(phone: str, purpose: str, code: str, *, mark_verified_for=None) -> OtpChallenge:
    """Consume a valid code. Raises :class:`OtpError` with a stable reason."""
    number = normalize_phone(phone)
    code = (code or "").strip()
    if not number or not code.isdigit():
        raise OtpError("invalid_code")

    _ttl, max_attempts, _resend, _cap = _settings()
    now = timezone.now()
    challenge = OtpChallenge.objects.filter(
        phone=number, purpose=purpose, consumed_at__isnull=True
    ).order_by("-created_at").first()
    if challenge is None:
        raise OtpError("invalid_code")
    if challenge.expires_at <= now:
        challenge.consumed_at = now
        challenge.save(update_fields=["consumed_at"])
        raise OtpError("expired")
    if challenge.attempts >= max_attempts:
        challenge.consumed_at = now
        challenge.save(update_fields=["consumed_at"])
        raise OtpError("too_many_attempts")

    if not secrets.compare_digest(challenge.code_hash, _hash(challenge.selector, code)):
        challenge.attempts += 1
        challenge.save(update_fields=["attempts"])
        raise OtpError("invalid_code")

    challenge.consumed_at = now
    challenge.save(update_fields=["consumed_at"])

    user = mark_verified_for or challenge.user
    if user is not None and getattr(user, "pk", None):
        from .models import VerifiedPhone

        VerifiedPhone.objects.update_or_create(
            user=user, phone=number, defaults={"verified_at": now, "method": "whatsapp"},
        )
        # The phone on the account follows the number the customer proved.
        # ``request.user`` is a SimpleLazyObject, so unwrap before using the
        # model manager.
        concrete = getattr(user, "_wrapped", user)
        type(concrete).objects.filter(pk=concrete.pk).update(phone=number)
    return challenge
