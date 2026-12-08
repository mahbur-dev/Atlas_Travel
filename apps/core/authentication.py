"""DRF authentication for the Commerce API.

Bearer clients use the signed tokens from :mod:`apps.core.tokens`; same-origin
HTML clients may keep using the session cookie, but a session-authenticated
request is always CSRF-checked and is refused when its ``Origin``/``Referer`` is
not this host.
"""
from __future__ import annotations

from urllib.parse import urlparse

from rest_framework import authentication, exceptions
from rest_framework.permissions import SAFE_METHODS

from .tokens import TokenError, claims_match_user, load_access_token


class APIUnauthorized(exceptions.AuthenticationFailed):
    default_code = "AUTH_REQUIRED"


class AtlasTokenAuthentication(authentication.BaseAuthentication):
    """``Authorization: Bearer <access_token>``."""

    keyword = "Bearer"

    def authenticate(self, request):
        header = authentication.get_authorization_header(request).split()
        if not header or header[0].lower() != self.keyword.lower().encode():
            return None
        if len(header) != 2:
            raise APIUnauthorized("Send the token as 'Bearer <token>'.")
        try:
            token = header[1].decode()
        except UnicodeDecodeError as exc:
            raise APIUnauthorized("The token is not valid.") from exc

        try:
            claims = load_access_token(token)
        except TokenError as exc:
            raise APIUnauthorized(str(exc)) from exc

        from django.contrib.auth import get_user_model

        user = get_user_model().objects.filter(pk=claims.get("uid")).first()
        if user is None or not claims_match_user(claims, user):
            raise APIUnauthorized("The token is no longer valid.")
        return user, claims

    def authenticate_header(self, request):
        return self.keyword


class SameOriginSessionAuthentication(authentication.SessionAuthentication):
    """Session auth for same-origin calls, with CSRF and origin checks."""

    def authenticate(self, request):
        result = super().authenticate(request)
        if result is None:
            return None
        user, _ = result
        if request.method not in SAFE_METHODS:
            self._enforce_same_origin(request)
        return user, None

    @staticmethod
    def _enforce_same_origin(request) -> None:
        origin = request.headers.get("Origin") or ""
        referer = request.headers.get("Referer") or ""
        candidate = origin or referer
        if not candidate:
            # A non-browser client has no Origin; CSRF still applies because
            # DRF's SessionAuthentication enforces it for every session call.
            return
        host = request.get_host().lower()
        source = urlparse(candidate).netloc.lower()
        if source and source != host:
            raise exceptions.PermissionDenied(
                "Cross-origin session requests are not accepted on the API."
            )
