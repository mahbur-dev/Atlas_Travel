"""Signed bearer tokens for the Commerce API (WP-05.4).

The project deliberately avoids a token table: an access token is a short-lived
signed payload (Django ``TimestampSigner``) and a refresh token is a longer-lived
one. Every token carries a unique ``jti`` (cryptographically secure random id),
so two tokens issued in the same second are never byte-identical.

Refresh tokens rotate on use and are single-use. The user row stores the ``jti``
of the one refresh token currently valid (``api_refresh_jti``); rotation is a
compare-and-swap on that value, so replaying a spent refresh token is refused
even when two callers race for it.

Revocation does not depend on a denylist:

* every token carries ``ver`` (the user's ``token_version``) and ``role``; a
  logout, password change or role change bumps/alters one of them and every
  token issued before that moment fails;
* the agency claim is compared with the current active membership, so leaving an
  agency invalidates the token immediately.

Tokens are never logged (see ``apps.core.logging.PIIFilter``) and are only read
from the ``Authorization`` header, never from a query string.
"""
from __future__ import annotations

import secrets

from django.conf import settings
from django.core import signing

ACCESS_SALT = "atlas.api.access.v1"
REFRESH_SALT = "atlas.api.refresh.v1"
ACCESS_TYPE = "access"
REFRESH_TYPE = "refresh"


class TokenError(Exception):
    """Raised when a token is missing, expired, tampered with or revoked."""


def _ttl(name: str, default: int) -> int:
    return int(settings.ATLAS.get(name, default))


def access_ttl() -> int:
    return _ttl("API_ACCESS_TTL_SECONDS", 3600)


def refresh_ttl() -> int:
    return _ttl("API_REFRESH_TTL_DAYS", 7) * 24 * 3600


def _claims(user) -> dict:
    agency = user.agency
    return {
        "uid": user.pk,
        "role": user.role,
        "agency_id": agency.pk if agency is not None else None,
        "ver": int(getattr(user, "token_version", 0) or 0),
    }


def _new_jti() -> str:
    """An unguessable, collision-free token id (never a timestamp)."""
    return secrets.token_urlsafe(24)


def _pair(user, refresh_jti: str) -> dict:
    claims = _claims(user)
    access = signing.dumps(
        {**claims, "typ": ACCESS_TYPE, "jti": _new_jti()},
        salt=ACCESS_SALT, compress=True,
    )
    refresh = signing.dumps(
        {**claims, "typ": REFRESH_TYPE, "jti": refresh_jti},
        salt=REFRESH_SALT, compress=True,
    )
    return {
        "access_token": access,
        "refresh_token": refresh,
        "token_type": "Bearer",
        "expires_in": access_ttl(),
    }


def _store_refresh_jti(user, jti: str) -> None:
    type(user).objects.filter(pk=user.pk).update(api_refresh_jti=jti)
    user.api_refresh_jti = jti


def issue_token_pair(user) -> dict:
    """Issue a fresh pair and make its refresh token the only valid one."""
    jti = _new_jti()
    _store_refresh_jti(user, jti)
    return _pair(user, jti)


def rotate_refresh_token(user, presented_jti: str) -> dict:
    """Consume a refresh token and issue a new pair (single use).

    The compare-and-swap on ``api_refresh_jti`` is the replay defence: a token
    that was already rotated no longer matches and is refused. Raises
    :class:`TokenError` for a spent, revoked or unknown refresh token.
    """
    if not presented_jti:
        raise TokenError("The token is not valid.")
    new_jti = _new_jti()
    updated = type(user).objects.filter(
        pk=user.pk, api_refresh_jti=presented_jti
    ).update(api_refresh_jti=new_jti)
    if not updated:
        raise TokenError("This refresh token has already been used or revoked.")
    user.api_refresh_jti = new_jti
    return _pair(user, new_jti)


def _load(token: str, *, salt: str, max_age: int) -> dict:
    if not token:
        raise TokenError("A bearer token is required.")
    try:
        payload = signing.loads(token, salt=salt, max_age=max_age)
    except signing.SignatureExpired as exc:
        raise TokenError("The token has expired.") from exc
    except signing.BadSignature as exc:
        raise TokenError("The token is not valid.") from exc
    if not isinstance(payload, dict):
        raise TokenError("The token is not valid.")
    return payload


def load_access_token(token: str) -> dict:
    payload = _load(token, salt=ACCESS_SALT, max_age=access_ttl())
    if payload.get("typ") != ACCESS_TYPE:
        raise TokenError("The token is not an access token.")
    return payload


def load_refresh_token(token: str) -> dict:
    payload = _load(token, salt=REFRESH_SALT, max_age=refresh_ttl())
    if payload.get("typ") != REFRESH_TYPE:
        raise TokenError("The token is not a refresh token.")
    if not payload.get("jti"):
        raise TokenError("The token is not valid.")
    return payload


def claims_match_user(claims: dict, user) -> bool:
    """Re-check mutable authority after the signature has been verified."""
    if user is None or not user.is_active:
        return False
    if int(claims.get("uid") or 0) != user.pk:
        return False
    if claims.get("role") != user.role:
        return False
    if int(claims.get("ver") or 0) != int(getattr(user, "token_version", 0) or 0):
        return False
    agency = user.agency
    if (claims.get("agency_id") or None) != (agency.pk if agency else None):
        return False
    return True


def revoke_tokens(user) -> None:
    """Invalidate every token issued to the user so far."""
    from django.contrib.auth import get_user_model
    from django.db.models import F

    # ``request.user`` can be a SimpleLazyObject; resolve the real model class.
    get_user_model().objects.filter(pk=user.pk).update(
        token_version=F("token_version") + 1
    )
    user.refresh_from_db(fields=["token_version"])
