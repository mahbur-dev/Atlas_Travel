"""Force a second factor for staff and financially-authorised agency users.

The middleware is deny-by-default: an authenticated user who is in an
MFA-required role cannot reach any page (admin, storefront, agency portal) until
the session is marked verified for that user. Only the MFA endpoints themselves,
logout, static assets and health probes are exempt.
"""
from __future__ import annotations

import json

from django.http import JsonResponse
from django.shortcuts import redirect
from django.urls import reverse

from apps.core.permissions import MUST_CHANGE_PASSWORD_API_ALLOWED_PREFIXES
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


class MustChangePasswordMiddleware:
    """Force a password change when an account is flagged.

    Web requests are redirected to the change-password page. API requests
    never receive an HTML redirect; they get a JSON 403 with the code
    ``PASSWORD_CHANGE_REQUIRED`` unless the endpoint is on the allow list.
    """

    EXEMPT_FRAGMENTS = (
        "/accounts/password/change/",
        "/accounts/password/reset/",
        "/accounts/logout/",
        "/accounts/login/",
        "/static/",
        "/media/",
        "/healthz/",
        "/readyz/",
    )

    API_ALLOWED_PREFIXES = MUST_CHANGE_PASSWORD_API_ALLOWED_PREFIXES
    # Backwards-compatible alias for callers/tests that still use the old name.
    API_ALLOWED_FRAGMENTS = API_ALLOWED_PREFIXES

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is None or not user.is_authenticated:
            return self.get_response(request)
        if not getattr(user, "must_change_password", False):
            return self.get_response(request)
        path = request.path_info
        if any(fragment in path for fragment in self.EXEMPT_FRAGMENTS):
            return self.get_response(request)
        if "/api/" in path:
            if any(path.startswith(prefix) for prefix in self.API_ALLOWED_PREFIXES):
                return self.get_response(request)
            payload = {
                "error": {
                    "code": "PASSWORD_CHANGE_REQUIRED",
                    "message": "You must change your password before using this endpoint.",
                    "request_id": str(getattr(request, "request_id", "") or ""),
                }
            }
            return JsonResponse(payload, status=403)
        return redirect(f"{reverse('accounts:password_change')}")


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