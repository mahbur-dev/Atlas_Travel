"""Force a second factor for staff and financially-authorised agency users.

The middleware is deny-by-default: an authenticated user who is in an
MFA-required role cannot reach any page (admin, storefront, agency portal) until
the session is marked verified for that user. Only the MFA endpoints themselves,
logout, static assets and health probes are exempt.
"""
from __future__ import annotations

from django.shortcuts import redirect
from django.urls import reverse

from .services import MFA_SESSION_KEY

#: Substrings, not prefixes: URLs are mounted under a language prefix (/en/…).
EXEMPT_FRAGMENTS = (
    "/accounts/mfa/",
    "/accounts/logout/",
    "/accounts/verify-email/",
    "/static/",
    "/media/",
    "/healthz/",
    "/readyz/",
    "/api/v1/health",
)


class MFAEnforcementMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is None or not user.is_authenticated:
            return self.get_response(request)
        if not getattr(user, "requires_mfa", False):
            return self.get_response(request)
        if any(fragment in request.path_info for fragment in EXEMPT_FRAGMENTS):
            return self.get_response(request)
        if request.session.get(MFA_SESSION_KEY) == user.pk:
            return self.get_response(request)

        device = getattr(user, "totp_device", None)
        if device is not None and device.confirmed_at is not None:
            return redirect(f"{reverse('accounts:mfa_verify')}?next={request.get_full_path()}")
        return redirect(f"{reverse('accounts:mfa_setup')}?next={request.get_full_path()}")
