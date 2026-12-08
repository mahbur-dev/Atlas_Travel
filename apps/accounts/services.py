"""Account security services: email verification and MFA lifecycle.

These functions are the authoritative implementation of SECURITY.md §3. Views and
middleware call them; nothing here trusts client-supplied identity.
"""
from __future__ import annotations

import hashlib
import logging
import secrets
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import constant_time_compare

from .models import (
    EmailVerificationToken,
    RecoveryCode,
    TOTPDevice,
)
from .totp import (
    generate_recovery_code,
    generate_secret,
    hash_recovery_code,
    provisioning_uri,
    verify as verify_totp,
)

MFA_SESSION_KEY = "mfa_verified_user_id"

logger = logging.getLogger("atlas.accounts")


# ---------------------------------------------------------------------------
# Email verification
# ---------------------------------------------------------------------------
def _hash_token(secret: str) -> str:
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()


def issue_email_verification(user, *, request=None) -> str:
    """Create a single-use token and email its link. Returns the raw token."""
    ttl = int(settings.ATLAS["EMAIL_VERIFICATION_TTL_HOURS"])
    now = timezone.now()
    EmailVerificationToken.objects.filter(user=user, used_at__isnull=True).update(used_at=now)

    selector = secrets.token_urlsafe(12).replace("-", "").replace("_", "")[:16]
    secret = secrets.token_urlsafe(32)
    EmailVerificationToken.objects.create(
        user=user,
        selector=selector,
        token_hash=_hash_token(secret),
        expires_at=now + timedelta(hours=ttl),
    )
    token = f"{selector}.{secret}"
    path = reverse("accounts:verify_email", kwargs={"token": token})
    # SW-04: an outbound link always points at the configured canonical origin.
    # Building it from the request host leaks an internal/preview hostname into
    # the e-mail (and the linked host may not be reachable by the recipient).
    # ``request`` stays in the signature for callers, but never supplies the host.
    link = f"{settings.ATLAS_SITE_URL.rstrip('/')}{path}"
    send_mail(
        subject="Verify your Atlas email address",
        message=(
            f"Hello {user.get_short_name()},\n\n"
            "Confirm your email address to finish setting up your Atlas account:\n\n"
            f"{link}\n\n"
            f"This link can be used once and expires in {ttl} hours.\n"
            "If you did not create an Atlas account you can ignore this message."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=False,
    )
    return token


def verify_email_token(token: str):
    """Consume a verification token. Raises ``ValidationError`` when invalid."""
    selector, _, secret = (token or "").partition(".")
    if not selector or not secret:
        raise ValidationError("This verification link is not valid.")
    try:
        row = EmailVerificationToken.objects.select_related("user").get(selector=selector)
    except EmailVerificationToken.DoesNotExist as exc:
        raise ValidationError("This verification link is not valid.") from exc
    if row.used_at is not None:
        raise ValidationError("This verification link has already been used.")
    if row.expires_at <= timezone.now():
        raise ValidationError("This verification link has expired. Request a new one.")
    if not constant_time_compare(row.token_hash, _hash_token(secret)):
        raise ValidationError("This verification link is not valid.")

    now = timezone.now()
    with transaction.atomic():
        updated = EmailVerificationToken.objects.filter(pk=row.pk, used_at__isnull=True).update(
            used_at=now
        )
        if not updated:
            raise ValidationError("This verification link has already been used.")
        type(row.user).objects.filter(pk=row.user.pk).update(email_verified_at=now)
    return row.user


def email_of_unverified(user) -> str:
    return getattr(user, "email", "")


def assert_email_verified(user) -> None:
    """Enforce the booking policy in the service layer, not just the UI."""
    if not settings.ATLAS.get("EMAIL_VERIFICATION_ENFORCED", True):
        return
    if user is None or not getattr(user, "is_authenticated", True):
        # Guest checkout is deliberately disabled (ALLOW_GUEST_CHECKOUT=False):
        # callers must supply an authenticated account, never an anonymous user.
        raise ValidationError("Sign in to your account before creating a booking.")
    if getattr(user, "email_verified", False):
        return
    raise ValidationError(
        "Please verify your email address before booking. "
        "We sent you a verification link when you signed up."
    )


# ---------------------------------------------------------------------------
# TOTP / MFA
# ---------------------------------------------------------------------------
def pending_device(user) -> TOTPDevice:
    """Return the user's device, creating an unconfirmed one when needed."""
    device, _ = TOTPDevice.objects.get_or_create(
        user=user, defaults={"secret": generate_secret()}
    )
    return device


def enrollment_payload(user) -> dict:
    """Provisioning payload for the setup screen.

    If a *pending* row cannot be decrypted (for example the key was rotated
    without the previous key), a fresh pending secret is issued. A confirmed row
    is never silently replaced: that would lock the user out of their existing
    authenticator, so the caller is told to reset MFA instead.
    """
    from .crypto import SecretDecryptionError

    device = pending_device(user)
    try:
        secret = device.raw_secret
    except SecretDecryptionError:
        if device.confirmed_at is not None:
            raise ValidationError(
                "The stored authenticator secret cannot be read. "
                "Ask an administrator to reset your two-factor authentication."
            )
        device.set_secret(generate_secret())
        device.save(update_fields=["secret"])
        secret = device.raw_secret
    issuer = settings.ATLAS["MFA_ISSUER"]
    return {
        "secret": secret,
        "uri": provisioning_uri(secret, user.email, issuer),
        "issuer": issuer,
        "confirmed": device.confirmed_at is not None,
    }


@transaction.atomic
def confirm_mfa_enrollment(user, code: str) -> list[str]:
    """Confirm the pending secret and return fresh recovery codes (shown once)."""
    device = TOTPDevice.objects.select_for_update().filter(user=user).first()
    if device is None:
        raise ValidationError("Start MFA setup first.")
    if device.confirmed_at is not None:
        raise ValidationError("MFA is already enabled for this account.")
    counter = verify_totp(
        device.raw_secret, code, window=settings.ATLAS["MFA_VERIFY_WINDOW"],
        last_counter=None,
    )
    if counter is None:
        raise ValidationError("That code is not valid. Check your authenticator app.")

    device.confirmed_at = timezone.now()
    device.last_counter = counter
    device.save(update_fields=["confirmed_at", "last_counter"])
    return _issue_recovery_codes(user)


def _issue_recovery_codes(user) -> list[str]:
    count = int(settings.ATLAS["MFA_RECOVERY_CODE_COUNT"])
    RecoveryCode.objects.filter(user=user, used_at__isnull=True).delete()
    codes: list[str] = []
    for _ in range(count):
        code = generate_recovery_code()
        RecoveryCode.objects.create(user=user, code_hash=hash_recovery_code(code))
        codes.append(code)
    return codes


@transaction.atomic
def verify_mfa_code(user, code: str) -> bool:
    """Accept a TOTP code (replay-protected) or consume one recovery code."""
    device = TOTPDevice.objects.select_for_update().filter(
        user=user, confirmed_at__isnull=False
    ).first()
    if device is None:
        return False

    code = (code or "").strip()
    from .crypto import SecretDecryptionError

    try:
        secret = device.raw_secret
    except SecretDecryptionError:
        # Fail closed and keep the recovery-code path usable. The exception text
        # names no secret material, and only the device id is logged.
        logger.error("totp secret undecryptable for device %s; recovery codes only",
                     device.pk)
        secret = None
    counter = None
    if secret:
        counter = verify_totp(
            secret, code, window=settings.ATLAS["MFA_VERIFY_WINDOW"],
            last_counter=device.last_counter,
        )
    if counter is not None:
        device.last_counter = counter
        device.save(update_fields=["last_counter"])
        return True

    digest = hash_recovery_code(code)
    recovery = RecoveryCode.objects.select_for_update().filter(
        user=user, code_hash=digest, used_at__isnull=True
    ).first()
    if recovery is None:
        return False
    recovery.used_at = timezone.now()
    recovery.save(update_fields=["used_at"])
    return True


def disable_mfa(user) -> None:
    TOTPDevice.objects.filter(user=user).delete()
    RecoveryCode.objects.filter(user=user).delete()
