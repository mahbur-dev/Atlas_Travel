"""WP-05.4 remediation: concurrent refresh replay is refused exactly once.

The rotation is a compare-and-swap on ``User.api_refresh_jti``; these tests use
real threads against MySQL and the real refresh endpoint.
"""
from __future__ import annotations

import threading

import pytest
from django.db import close_old_connections, connection
from rest_framework.test import APIClient

from apps.core.tokens import (
    claims_match_user,
    issue_token_pair,
    load_access_token,
    load_refresh_token,
)

pytestmark = pytest.mark.django_db

REFRESH = "/api/v1/auth/token/refresh/"
ME = "/api/v1/me/"


def _refresh(token: str):
    return APIClient().post(REFRESH, {"refresh_token": token}, format="json")


@pytest.mark.mysql_only
@pytest.mark.slow
@pytest.mark.django_db(transaction=True)
def test_one_concurrent_refresh_wins_and_every_replay_is_refused(customer):
    pair = issue_token_pair(customer)
    token = pair["refresh_token"]
    results: list[tuple[int, dict]] = []

    def attempt():
        close_old_connections()
        try:
            response = _refresh(token)
            assert response["Content-Type"].startswith("application/json")
            results.append((response.status_code, response.data))
        finally:
            connection.close()

    threads = [threading.Thread(target=attempt) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert len(results) == 4, results
    statuses = [status for status, _ in results]
    assert statuses.count(200) == 1, results
    assert statuses.count(401) == 3, results
    for status, body in results:
        if status == 401:
            assert body["error"]["code"] == "AUTH_REQUIRED"
            assert body["error"]["request_id"]

    winner = next(body for status, body in results if status == 200)
    new_refresh = winner["data"]["refresh_token"]
    assert new_refresh != token

    # The presented token is spent: replaying it is refused, even alone.
    assert _refresh(token).status_code == 401

    # Exactly one new refresh token is valid, and it rotates once.
    new_claims = load_refresh_token(new_refresh)
    assert new_claims["uid"] == customer.pk
    assert new_claims["typ"] == "refresh"
    rotated = _refresh(new_refresh)
    assert rotated.status_code == 200, rotated.content

    # The winner's access token stays valid and bound to the same user.
    access = load_access_token(winner["data"]["access_token"])
    assert access["uid"] == customer.pk
    assert access["typ"] == "access"
    assert claims_match_user(access, customer)
    authorized = APIClient()
    authorized.credentials(
        HTTP_AUTHORIZATION=f"Bearer {winner['data']['access_token']}")
    assert authorized.get(ME).status_code == 200

    # An access token is never accepted where a refresh token is required, and
    # a tampered refresh token is refused.
    assert _refresh(winner["data"]["access_token"]).status_code == 401
    assert _refresh(f"{new_refresh}tampered").status_code == 401
