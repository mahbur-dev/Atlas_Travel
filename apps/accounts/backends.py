"""Email authentication with account/IP throttling and lockout.

Every attempt — accepted, rejected or throttled — is recorded in ``LoginAttempt``
so operators can investigate credential stuffing without relying on logs alone.
"""
from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.utils import timezone

from .models import LoginAttempt
from .throttle import (
    account_lock_seconds,
    client_ip,
    ip_lock_seconds,
    register_failure,
    register_success,
)

MAX_FAILURES = 5
LOCKOUT_WINDOW_MINUTES = 15


def _attempt(request, email: str, *, successful: bool, reason: str = "", user=None) -> None:
    LoginAttempt.objects.create(
        email=email,
        user=user,
        successful=successful,
        reason=reason,
        ip_address=client_ip(request),
        user_agent=(request.META.get("HTTP_USER_AGENT", "")[:255] if request else ""),
    )


class EmailBackend(ModelBackend):
    """Authenticate by email, recording every attempt and enforcing throttles."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        User = get_user_model()
        email = (username or kwargs.get("email") or "").strip().lower()
        if not email or password is None:
            return None

        ip = client_ip(request)
        if ip_lock_seconds(ip) > 0:
            _attempt(request, email, successful=False, reason="ip_throttled")
            return None
        if account_lock_seconds(email) > 0:
            _attempt(request, email, successful=False, reason="locked_out")
            return None

        window_start = timezone.now() - timedelta(minutes=LOCKOUT_WINDOW_MINUTES)
        recent_failures = LoginAttempt.objects.filter(
            email=email, successful=False, created_at__gte=window_start
        ).count()
        if recent_failures >= MAX_FAILURES:
            _attempt(request, email, successful=False, reason="locked_out")
            register_failure(email, ip)
            return None

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            User().set_password(password)  # constant-ish work factor
            _attempt(request, email, successful=False, reason="unknown_email")
            register_failure(email, ip)
            return None

        if not user.check_password(password):
            _attempt(request, email, successful=False, reason="bad_password", user=user)
            register_failure(email, ip)
            return None

        if not user.is_active:
            _attempt(request, email, successful=False, reason="inactive", user=user)
            register_failure(email, ip)
            return None

        _attempt(request, email, successful=True, user=user)
        register_success(email, ip)
        if ip:
            User.objects.filter(pk=user.pk).update(last_login_ip=ip)
        return user

    def user_can_authenticate(self, user) -> bool:  # noqa: D102
        return bool(user.is_active)
