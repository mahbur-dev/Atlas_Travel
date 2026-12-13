"""Commerce API authentication, tokens, roles and password policy."""
from __future__ import annotations

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import CustomerProfile
from apps.core.exceptions import AtlasError
from apps.core.tokens import (
    load_access_token,
    issue_token_pair,
    revoke_tokens,
)

User = get_user_model()

pytestmark = pytest.mark.django_db

REGISTER = "/api/v1/auth/register/"
LOGIN = "/api/v1/auth/login/"
REFRESH = "/api/v1/auth/token/refresh/"
LOGOUT = "/api/v1/auth/logout/"
ME = "/api/v1/me/"


def _payload(email="new@test.local", password="A-strong-pass-2026!"):
    return {"email": email, "password": password, "first_name": "New",
            "agree_terms": True, "locale": "en"}


def test_registration_creates_a_customer_and_never_accepts_a_role(db):
    cache.clear()
    client = APIClient()
    body = {**_payload(), "role": "ADMIN", "is_staff": True}
    response = client.post(REGISTER, body, format="json")
    assert response.status_code == 201, response.content
    user = User.objects.get(email="new@test.local")
    assert user.role == "CUSTOMER"
    assert user.is_staff is False
    assert CustomerProfile.objects.filter(user=user).exists()
    assert response.data["data"]["user"]["role"] == "CUSTOMER"


def test_registration_hides_the_password_and_duplicate_email(db):
    cache.clear()
    client = APIClient()
    assert client.post(REGISTER, _payload(), format="json").status_code == 201
    again = client.post(REGISTER, _payload(), format="json")
    assert again.status_code == 400
    assert again.data["error"]["code"] == "VALIDATION_ERROR"
    assert "password" not in str(again.content)


def test_login_returns_a_bearer_token_and_generic_failure(db, customer):
    cache.clear()
    client = APIClient()
    ok = client.post(LOGIN, {"email": customer.email, "password": "TestPass!2026"},
                     format="json")
    assert ok.status_code == 200, ok.content
    access = ok.data["data"]["access_token"]
    claims = load_access_token(access)
    assert claims["uid"] == customer.pk
    assert claims["role"] == "CUSTOMER"

    bad = client.post(LOGIN, {"email": customer.email, "password": "wrong-pass-123"},
                       format="json")
    assert bad.status_code == 401
    assert bad.data["error"]["code"] == "AUTH_REQUIRED"
    message = bad.data["error"]["message"].lower()
    assert "incorrect" in message
    # Generic failure: it must not disclose which half of the credential pair
    # failed, nor whether the address exists at all.
    for leak in ("no account", "not found", "unknown", "does not exist",
                 "email exists", "no such"):
        assert leak not in message

    unknown = client.post(LOGIN, {"email": "nobody@test.local",
                                  "password": "whatever-123"}, format="json")
    assert unknown.status_code == 401
    assert unknown.data["error"]["code"] == bad.data["error"]["code"]
    assert unknown.data["error"]["message"] == bad.data["error"]["message"]


def test_logout_revokes_every_issued_token(db, customer):
    cache.clear()
    pair = issue_token_pair(customer)
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {pair['access_token']}")
    assert client.get(ME).status_code == 200
    assert client.post(LOGOUT).status_code == 204

    # Old token fails after the version bump, and so does its refresh token.
    assert client.get(ME).status_code == 401
    client.credentials()
    refreshed = APIClient().post(REFRESH, {"refresh_token": pair["refresh_token"]},
                                  format="json")
    assert refreshed.status_code == 401


def test_refresh_rotates_and_rechecks_the_user(db, customer):
    cache.clear()
    pair = issue_token_pair(customer)
    response = APIClient().post(REFRESH, {"refresh_token": pair["refresh_token"]},
                                 format="json")
    assert response.status_code == 200
    assert response.data["data"]["access_token"] != pair["access_token"]

    customer.role = "ADMIN"
    customer.is_staff = True
    customer.save(update_fields=["role", "is_staff"])
    stale = APIClient().post(REFRESH, {"refresh_token": pair["refresh_token"]},
                              format="json")
    assert stale.status_code == 401


def test_tokens_issued_in_the_same_second_stay_unique(db, customer):
    """``TimestampSigner`` has second precision; the ``jti`` makes each token unique."""
    first = issue_token_pair(customer)
    second = issue_token_pair(customer)
    assert first["access_token"] != second["access_token"]
    assert first["refresh_token"] != second["refresh_token"]
    assert load_access_token(first["access_token"])["jti"] != load_access_token(
        second["access_token"])["jti"]


def test_refresh_token_is_single_use(db, customer):
    """Rotation is a compare-and-swap: a spent refresh token cannot be replayed."""
    pair = issue_token_pair(customer)
    client = APIClient()
    first = client.post(REFRESH, {"refresh_token": pair["refresh_token"]},
                        format="json")
    assert first.status_code == 200, first.content
    rotated = first.data["data"]["refresh_token"]
    assert rotated != pair["refresh_token"]

    replay = client.post(REFRESH, {"refresh_token": pair["refresh_token"]},
                         format="json")
    assert replay.status_code == 401
    assert replay.data["error"]["code"] == "AUTH_REQUIRED"

    # The rotated token is the one that works, exactly once.
    second = client.post(REFRESH, {"refresh_token": rotated}, format="json")
    assert second.status_code == 200, second.content
    assert client.post(REFRESH, {"refresh_token": rotated},
                       format="json").status_code == 401


def test_access_token_cannot_be_used_as_a_refresh_token(db, customer):
    pair = issue_token_pair(customer)
    response = APIClient().post(REFRESH, {"refresh_token": pair["access_token"]},
                                format="json")
    assert response.status_code == 401
    assert response.data["error"]["code"] == "AUTH_REQUIRED"


def test_tampered_access_token_is_rejected(db, customer):
    pair = issue_token_pair(customer)
    tampered = pair["access_token"][:-3] + "abc"
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tampered}")
    response = client.get(ME)
    assert response.status_code == 401
    assert response.data["error"]["code"] == "AUTH_REQUIRED"


def test_profile_update_cannot_escalate_role_or_email(db, customer):
    cache.clear()
    client = APIClient()
    client.force_authenticate(customer)
    response = client.patch(ME, {"first_name": "Renamed", "role": "ADMIN",
                                  "email": "hijack@test.local", "token_version": 0},
                             format="json")
    assert response.status_code == 200, response.content
    customer.refresh_from_db()
    assert customer.first_name == "Renamed"
    assert customer.role == "CUSTOMER"
    assert customer.email == "traveller@test.local"


def test_email_verification_token_is_single_use(db, customer):
    cache.clear()
    from apps.accounts.services import issue_email_verification

    token = issue_email_verification(customer)
    client = APIClient()
    first = client.post("/api/v1/auth/email/verify/", {"token": token}, format="json")
    assert first.status_code == 200
    second = client.post("/api/v1/auth/email/verify/", {"token": token}, format="json")
    assert second.status_code == 400
    assert second.data["error"]["code"] == "EMAIL_VERIFICATION_INVALID"


def test_missing_token_is_401_with_the_error_envelope():
    response = APIClient().get(ME)
    assert response.status_code == 401
    assert response.data["error"]["code"] == "AUTH_REQUIRED"
    assert "request_id" in response.data["error"]


def test_staff_without_mfa_cannot_obtain_an_api_token(db, staff):
    cache.clear()
    response = APIClient().post(
        LOGIN, {"email": staff.email, "password": "TestPass!2026"}, format="json")
    assert response.status_code == 403
    assert response.data["error"]["code"] == "MFA_ENROLLMENT_REQUIRED"


def test_login_is_rate_limited(monkeypatch, db, customer):
    """The real login endpoint throttles with the contract error envelope.

    DRF binds ``SimpleRateThrottle.THROTTLE_RATES`` to the settings dict at class
    creation time, so overriding ``REST_FRAMEWORK`` after import never reaches
    the throttle class. The test installs a scoped throttle with an explicit
    rate budget on the view itself; ``monkeypatch`` restores it afterwards, so
    no global or cached DRF setting is mutated.
    """
    from rest_framework.throttling import ScopedRateThrottle

    from apps.accounts.api_views import LoginAPIView

    class StrictAuthThrottle(ScopedRateThrottle):
        THROTTLE_RATES = {"auth": "2/min"}

    monkeypatch.setattr(LoginAPIView, "throttle_classes", [StrictAuthThrottle])
    cache.clear()
    client = APIClient()
    for _ in range(2):
        allowed = client.post(LOGIN, {"email": customer.email,
                                      "password": "wrong-pass-123"}, format="json")
        assert allowed.status_code == 401
    response = client.post(LOGIN, {"email": customer.email,
                                    "password": "wrong-pass-123"}, format="json")
    assert response.status_code == 429
    assert response.data["error"]["code"] == "RATE_LIMITED"
    assert response.data["error"]["request_id"]
    assert int(response["Retry-After"]) >= 0


def test_must_change_password_blocks_api_access(db, customer):
    cache.clear()
    customer.must_change_password = True
    customer.save(update_fields=["must_change_password"])
    pair = issue_token_pair(customer)
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {pair['access_token']}")
    response = client.get(ME)
    assert response.status_code == 403
    assert response.data["error"]["code"] == "PASSWORD_CHANGE_REQUIRED"


def test_api_password_change_clears_must_change_flag(db, customer):
    cache.clear()
    customer.must_change_password = True
    customer.save(update_fields=["must_change_password"])
    pair = issue_token_pair(customer)
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {pair['access_token']}")
    response = client.post(
        "/api/v1/auth/password/change/",
        {"old_password": "TestPass!2026", "new_password": "NewPass!2026x",
         "new_password2": "NewPass!2026x"},
        format="json",
    )
    assert response.status_code == 200, response.content
    assert response.data["data"]["changed"] is True
    customer.refresh_from_db()
    assert customer.must_change_password is False


def test_api_password_reset_confirm_clears_flag_and_invalidates_tokens(db, customer):
    cache.clear()
    from django.contrib.auth.tokens import default_token_generator
    from django.utils.encoding import force_bytes
    from django.utils.http import urlsafe_base64_encode

    customer.must_change_password = True
    customer.save(update_fields=["must_change_password"])
    pair = issue_token_pair(customer)
    before_version = customer.token_version

    uid = urlsafe_base64_encode(force_bytes(customer.pk))
    token = default_token_generator.make_token(customer)
    client = APIClient()
    response = client.post(
        "/api/v1/auth/password/reset/confirm/",
        {"uid": uid, "token": token, "new_password": "NewPass!2026x"},
        format="json",
    )
    assert response.status_code == 200, response.content
    customer.refresh_from_db()
    assert customer.must_change_password is False
    assert customer.check_password("NewPass!2026x")
    assert customer.token_version == before_version + 1

    # Old tokens are invalidated.
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {pair['access_token']}")
    assert client.get(ME).status_code == 401


def test_api_password_change_failure_does_not_modify_state(db, customer):
    cache.clear()
    customer.must_change_password = True
    customer.save(update_fields=["must_change_password"])
    pair = issue_token_pair(customer)
    before_version = customer.token_version

    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {pair['access_token']}")
    response = client.post(
        "/api/v1/auth/password/change/",
        {"old_password": "wrong-password", "new_password": "NewPass!2026x",
         "new_password2": "NewPass!2026x"},
        format="json",
    )
    assert response.status_code == 400
    customer.refresh_from_db()
    assert customer.check_password("TestPass!2026")
    assert customer.must_change_password is True
    assert customer.token_version == before_version


def test_api_allow_list_exact_prefixes():
    from apps.core.permissions import MustChangePasswordPermission
    from apps.core.exceptions import AtlasError

    perm = MustChangePasswordPermission()
    user = None
    # Build a minimal request-like object.
    class Req:
        pass

    flagged = type("U", (), {"is_authenticated": True, "must_change_password": True})()
    allowed = ["/api/v1/auth/login/", "/api/v1/auth/login", "/api/v1/health/"]
    # allowed exact prefixes
    for path in ["/api/v1/auth/login/", "/api/v1/health/"]:
        req = Req()
        req.user = flagged
        req.path_info = path
        assert perm.has_permission(req, None) is True, path
    # similar prefix and no-slash variants are not allowed
    for path in ["/api/v1/auth/loginXYZ/", "/api/v1/auth/login", "/api/v1/me/", "/api/v1/me"]:
        req = Req()
        req.user = flagged
        req.path_info = path
        try:
            perm.has_permission(req, None)
            raised = False
        except AtlasError as exc:
            raised = (exc.code == "PASSWORD_CHANGE_REQUIRED")
        assert raised, path
