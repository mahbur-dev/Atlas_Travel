"""Per-role session lifetime and absolute expiry.

SECURITY.md §3 promises staff 8 h idle / 12 h absolute and customers 30 days.
Django's global ``SESSION_COOKIE_AGE`` alone cannot express that, so this module
sets a per-session expiry at login and enforces the absolute cap in middleware.
"""
from __future__ import annotations

from django.conf import settings
from django.contrib.auth import logout
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone

SESSION_STARTED_KEY = "atlas_session_started"


def _is_sensitive(user) -> bool:
    return bool(getattr(user, "requires_mfa", False))


def apply_session_policy(request, user) -> None:
    """Set the idle expiry for this session based on the role."""
    if _is_sensitive(user):
        idle = int(settings.ATLAS["STAFF_SESSION_IDLE_SECONDS"])
    else:
        idle = int(settings.ATLAS["CUSTOMER_SESSION_IDLE_SECONDS"])
    request.session.set_expiry(idle)
    request.session.setdefault(SESSION_STARTED_KEY, timezone.now().timestamp())


class SessionPolicyMiddleware:
    """Log out a sensitive role once the absolute session lifetime is reached."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            started = request.session.get(SESSION_STARTED_KEY)
            if started is None:
                request.session[SESSION_STARTED_KEY] = timezone.now().timestamp()
            elif _is_sensitive(user):
                absolute = int(settings.ATLAS["STAFF_SESSION_ABSOLUTE_SECONDS"])
                if timezone.now().timestamp() - float(started) > absolute:
                    logout(request)
                    return redirect(f"{reverse('accounts:login')}?expired=1")
        return self.get_response(request)
