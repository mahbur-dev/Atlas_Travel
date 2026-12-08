"""Commerce API agency (B2B) endpoints: scope, roles, credit and statements."""
from __future__ import annotations

import uuid

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIClient

from apps.agencies.models import Agency, AgencyMembership, AgencyStatus
from apps.agencies.services import manual_adjustment, post_entry

pytestmark = pytest.mark.django_db

User = get_user_model()


def _agency(code, name):
    return Agency.objects.create(name=name, slug=code.lower(), code=code,
                                 status=AgencyStatus.ACTIVE, tier="GOLD",
                                 billing_mode="RESELLER", currency="BDT",
                                 contact_name=name, contact_email=f"{code.lower()}@t.test")


def _member(email, agency, role):
    user = User.objects.create_user(email=email, password="TestPass!2026",
                                     first_name=role.title(), role=role,
                                     email_verified_at=timezone.now())
    AgencyMembership.objects.create(agency=agency, user=user, role=role,
                                     is_active=True)
    return user


def _client(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def test_agency_ledger_is_isolated_between_agencies(db, staff):
    agency_a = _agency("AGA", "Agency A")
    agency_b = _agency("AGB", "Agency B")
    owner_a = _member("a-owner@test.local", agency_a, "AGENCY_OWNER")
    owner_b = _member("b-owner@test.local", agency_b, "AGENCY_OWNER")
    agency_a.credit_limit = 50000
    agency_a.save(update_fields=["credit_limit"])
    agency_b.credit_limit = 50000
    agency_b.save(update_fields=["credit_limit"])

    post_entry(agency=agency_b, entry_kind="MANUAL_ADJUSTMENT", direction="DEBIT",
               amount="1000.00", reference="ADJ-B", reason="B only",
               actor=staff, idempotency_key="ledger-b-only")

    ledger_a = _client(owner_a).get("/api/v1/partner/ledger/")
    assert ledger_a.status_code == 200
    assert ledger_a.data["data"] == []

    ledger_b = _client(owner_b).get("/api/v1/partner/ledger/")
    assert ledger_b.status_code == 200
    assert len(ledger_b.data["data"]) == 1
    assert ledger_b.data["data"][0]["reference"] == "ADJ-B"


def test_agent_cannot_read_financials_and_owner_can(db):
    agency = _agency("AGC", "Agency C")
    agency.credit_limit = 10000
    agency.save(update_fields=["credit_limit"])
    owner = _member("c-owner@test.local", agency, "AGENCY_OWNER")
    agent = _member("c-agent@test.local", agency, "AGENCY_AGENT")

    assert _client(agent).get("/api/v1/partner/ledger/").status_code == 403
    assert _client(agent).get("/api/v1/partner/credit/").status_code == 403

    profile = _client(agent).get("/api/v1/partner/agency/")
    assert profile.status_code == 200, profile.content
    assert profile.data["data"]["credit"] is None

    owner_credit = _client(owner).get("/api/v1/partner/credit/")
    assert owner_credit.status_code == 200
    assert owner_credit.data["data"]["limit"] == "10000.00"
    assert owner_credit.data["data"]["available"] == "10000.00"


def test_statement_csv_contains_only_the_callers_entries(db, staff):
    agency = _agency("AGD", "Agency D")
    agency.credit_limit = 5000
    agency.save(update_fields=["credit_limit"])
    owner = _member("d-owner@test.local", agency, "AGENCY_OWNER")
    post_entry(agency=agency, entry_kind="MANUAL_ADJUSTMENT", direction="DEBIT",
               amount="250.00", reference="ADJ-D", reason="Statement row",
               actor=staff, idempotency_key="ledger-d")

    response = _client(owner).get("/api/v1/partner/statement.csv")
    assert response.status_code == 200
    assert response["Content-Type"] == "text/csv"
    body = response.content.decode()
    assert "ADJ-D" in body
    assert "reference,direction" not in body.replace("date,reference", "")


def test_partner_booking_uses_the_membership_agency_and_ignores_a_body_agency(
    db, package, fx_rate, b2b_price_book
):
    agency = _agency("AGE", "Agency E")
    agency.credit_limit = 1000000
    agency.save(update_fields=["credit_limit"])
    owner = _member("e-owner@test.local", agency, "AGENCY_OWNER")
    other = _agency("AGF", "Agency F")
    client = _client(owner)

    departure = package.current_version.departures.first()
    price = client.post("/api/v1/packages/test-package/price/", {
        "departure_date": departure.departure_date.isoformat(),
        "adults": 2, "children": 0, "parties": 1,
    }, format="json")
    assert price.status_code == 200, price.content
    response = client.post("/api/v1/partner/bookings/", {
        "package_slug": "test-package",
        "departure_date": departure.departure_date.isoformat(),
        "adults": 2, "children": 0, "parties": 1,
        "contact_name": "Agency Owner", "contact_email": owner.email,
        "input_hash": price.data["data"]["input_hash"],
        "agency": other.code, "agency_id": other.pk,
    }, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))
    assert response.status_code == 201, response.content

    from apps.bookings.models import Booking

    booking = Booking.objects.get(reference=response.data["data"]["reference"])
    assert booking.agency_id == agency.pk

    # The agency's own credit was debited, not the other agency's.
    assert agency.credit_entries.filter(direction="DEBIT").exists()
    assert not other.credit_entries.exists()


def test_agency_bookings_are_isolated_between_agencies(db, package, fx_rate,
                                                     b2b_price_book):
    agency_a = _agency("AGJ", "Agency J")
    agency_a.credit_limit = 1000000
    agency_a.save(update_fields=["credit_limit"])
    agency_b = _agency("AGK", "Agency K")
    owner_a = _member("j-owner@test.local", agency_a, "AGENCY_OWNER")
    owner_b = _member("k-owner@test.local", agency_b, "AGENCY_OWNER")

    departure = package.current_version.departures.first()
    client_a = _client(owner_a)
    price = client_a.post("/api/v1/packages/test-package/price/", {
        "departure_date": departure.departure_date.isoformat(),
        "adults": 2, "children": 0, "parties": 1,
    }, format="json")
    created = client_a.post("/api/v1/partner/bookings/", {
        "package_slug": "test-package",
        "departure_date": departure.departure_date.isoformat(),
        "adults": 2, "children": 0, "parties": 1,
        "contact_name": "Agency J", "contact_email": owner_a.email,
        "input_hash": price.data["data"]["input_hash"],
    }, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))
    assert created.status_code == 201, created.content
    reference = created.data["data"]["reference"]

    own = client_a.get("/api/v1/partner/bookings/")
    assert [row["reference"] for row in own.data["data"]] == [reference]
    # Another agency sees none of it through any partner endpoint.
    other = _client(owner_b)
    assert other.get("/api/v1/partner/bookings/").data["data"] == []
    assert other.get(f"/api/v1/bookings/{reference}/").status_code == 404


def test_agency_quotes_are_scoped_to_the_membership(db):
    from apps.quotes.services import create_request

    agency_a = _agency("AGG", "Agency G")
    agency_b = _agency("AGH", "Agency H")
    owner_a = _member("g-owner@test.local", agency_a, "AGENCY_OWNER")
    create_request(data={"contact_name": "G", "contact_email": "g@t.test"},
                   agency=agency_a)
    create_request(data={"contact_name": "H", "contact_email": "h@t.test"},
                   agency=agency_b)

    response = _client(owner_a).get("/api/v1/partner/quotes/")
    assert response.status_code == 200
    assert [row["contact_name"] for row in response.data["data"]] == ["G"]


def test_only_platform_finance_may_move_credit(db):
    agency = _agency("AGI", "Agency I")
    owner = _member("i-owner@test.local", agency, "AGENCY_OWNER")
    from apps.agencies.services import AccessDenied

    try:
        manual_adjustment(agency, actor=owner, direction="CREDIT", amount="10.00",
                          reason="Owner tries a credit", reference="NOPE")
    except AccessDenied:
        pass
    else:  # pragma: no cover - the owner must never be able to post
        raise AssertionError("An agency owner posted a manual credit entry")
