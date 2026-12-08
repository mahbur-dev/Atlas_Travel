"""Commerce API contract: schema, envelope, data exposure and CSRF policy."""
from __future__ import annotations

import io
import json
import re
import uuid
from pathlib import Path

import pytest
import yaml
from django.core.cache import cache
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _fresh_throttle_window():
    """Start every contract test with empty throttle counters.

    The scoped throttles count in the shared cache, so a module that makes more
    than one scope's allowance of requests per minute would otherwise see 429s
    left behind by an earlier test or by a previous run.
    """
    cache.clear()


def _client(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def test_openapi_schema_generates_and_validates(tmp_path):
    target = tmp_path / "schema.yaml"
    call_command("spectacular", "--validate", "--file", str(target))
    schema = yaml.safe_load(target.read_text())
    assert schema["openapi"].startswith("3.1")
    paths = schema["paths"]
    for path in (
        "/api/v1/auth/login/",
        "/api/v1/destinations/",
        "/api/v1/packages/",
        "/api/v1/hotels/",
        "/api/v1/bookings/",
        "/api/v1/hotel-bookings/",
        "/api/v1/payments/{reference}/",
        "/api/v1/refunds/{public_id}/",
        "/api/v1/quote-requests/",
        "/api/v1/partner/agency/",
    ):
        assert path in paths, path
    schemes = schema["components"]["securitySchemes"]
    assert schemes["bearerAuth"]["scheme"] == "bearer"
    assert schemes["cookieAuth"]["name"] == "sessionid"


def test_rendered_http_json_uses_the_documented_envelope(db, customer, destination,
                                                        package):
    """The envelope is checked on the rendered bytes, not only on ``response.data``."""
    from apps.core.tokens import issue_token_pair

    pair = issue_token_pair(customer)
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {pair['access_token']}")

    listing = client.get("/api/v1/destinations/?page_size=1")
    assert listing.status_code == 200
    body = listing.json()
    assert set(body) == {"data", "meta"}
    assert isinstance(body["data"], list)
    assert {"page", "page_size", "total", "total_pages"} <= set(body["meta"])

    detail = client.get(f"/api/v1/destinations/{destination.slug}/")
    assert detail.status_code == 200
    assert detail.json()["meta"] == {}
    assert detail.json()["data"]["slug"] == destination.slug

    updated = client.patch("/api/v1/me/", {"first_name": "Renamed"}, format="json")
    assert updated.status_code == 200
    assert updated.json()["data"]["first_name"] == "Renamed"
    assert updated.json()["meta"] == {}

    created = client.post("/api/v1/quote-requests/", {
        "contact_name": "Envelope", "contact_email": customer.email,
        "adults": 2, "children": 0,
    }, format="json")
    assert created.status_code == 201, created.content
    assert set(created.json()) == {"data", "meta"}
    assert created.json()["data"]["public_id"]

    error = APIClient().get("/api/v1/packages/no-such-package/")
    assert error.status_code == 404
    assert set(error.json()) == {"error"}
    assert error.json()["error"]["code"] == "NOT_FOUND"

    logout = client.post("/api/v1/auth/logout/")
    assert logout.status_code == 204
    assert logout.content == b""


def test_detail_payloads_are_never_double_wrapped(db, destination, package):
    """A list envelope and a detail envelope have exactly one ``data`` level."""
    client = APIClient()
    detail = client.get(f"/api/v1/destinations/{destination.slug}/").json()
    assert "data" not in detail["data"]
    assert detail["data"]["slug"] == destination.slug

    package_detail = client.get("/api/v1/packages/test-package/").json()
    assert package_detail["meta"] == {}
    assert package_detail["data"]["slug"] == "test-package"


def test_swagger_and_redoc_render(db):
    client = APIClient()
    swagger = client.get("/api/v1/docs/")
    assert swagger.status_code == 200
    assert b"swagger" in swagger.content.lower()
    redoc = client.get("/api/v1/redoc/")
    assert redoc.status_code == 200
    assert b"redoc" in redoc.content.lower()
    schema = client.get("/api/v1/schema/")
    assert schema.status_code == 200
    assert b"openapi" in schema.content.lower()


def test_errors_use_one_envelope_with_a_request_id(db):
    client = APIClient()
    missing = client.get("/api/v1/packages/no-such-package/")
    assert missing.status_code == 404
    body = missing.data["error"]
    assert set(body) >= {"code", "message", "fields", "request_id"}
    assert body["code"] == "NOT_FOUND"
    assert body["request_id"]
    assert missing["X-Request-ID"] == body["request_id"]


def test_validation_errors_are_field_scoped(db):
    response = APIClient().post("/api/v1/auth/register/", {
        "email": "not-an-email", "password": "A-strong-pass-2026!",
        "first_name": "", "agree_terms": False,
    }, format="json")
    assert response.status_code == 400
    assert response.data["error"]["code"] == "VALIDATION_ERROR"
    assert set(response.data["error"]["fields"]) >= {"email", "first_name",
                                                     "agree_terms"}

    # The password policy is reported on its own field (DRF stops at the field
    # errors above before running the object-level policy check).
    weak = APIClient().post("/api/v1/auth/register/", {
        "email": "weak@test.local", "password": "x", "first_name": "Weak",
        "agree_terms": True,
    }, format="json")
    assert weak.status_code == 400
    assert "password" in weak.data["error"]["fields"]


def test_no_cost_margin_or_raw_passport_is_exposed(db, customer, package,
                                                    fx_rate):
    client = _client(customer)
    detail = client.get("/api/v1/packages/test-package/")
    text = str(detail.content).lower()
    assert "cost_per_night" not in text
    assert "margin" not in text
    assert "b2b_selling" not in text

    departure = package.current_version.departures.first()
    price = client.post("/api/v1/packages/test-package/price/", {
        "departure_date": departure.departure_date.isoformat(),
        "adults": 2, "children": 1,
    }, format="json").data["data"]
    booking = client.post("/api/v1/bookings/", {
        "package_slug": "test-package",
        "departure_date": departure.departure_date.isoformat(),
        "adults": 2, "children": 1,
        "contact_name": "Masked", "contact_email": customer.email,
        "input_hash": price["input_hash"],
        "travellers": [{"traveler_type": "ADULT", "first_name": "A",
                        "passport_number": "ZZ9988776"}],
    }, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))
    assert booking.status_code == 201, booking.content
    text = str(booking.content)
    assert "ZZ9988776" not in text
    assert "cost_total" not in text
    assert "margin_amount" not in text


def test_session_mutation_requires_csrf_and_refuses_cross_origin(db, customer):
    cache.clear()
    client = APIClient(enforce_csrf_checks=True)
    client.force_login(customer)
    no_token = client.post("/api/v1/bookings/", {}, format="json")
    assert no_token.status_code == 403

    cross_origin = client.post("/api/v1/bookings/", {}, format="json",
                                HTTP_ORIGIN="https://evil.example")
    assert cross_origin.status_code == 403


def test_unknown_query_parameters_are_ignored(db, destination):
    response = APIClient().get("/api/v1/destinations/?unknown=1&page=1")
    assert response.status_code == 200
    assert response.data["data"]


def test_page_size_is_clamped_not_rejected(db, destination):
    response = APIClient().get("/api/v1/destinations/?page_size=1000")
    assert response.status_code == 200
    assert response.data["meta"]["page_size"] == 100


# ---------------------------------------------------------------------------
# PRE-2A-05 — API contract reconciliation
#
# ``docs/API_CONTRACTS.md`` is read directly, so the document and the code are
# checked against each other: editing one without the other fails here. The
# parameter sets below are the contract; the behavioural assertions exercise
# the views, so a change in any of the three (document, list, code) is caught.
# ---------------------------------------------------------------------------

CONTRACT_DOC = Path(__file__).resolve().parents[1] / "docs" / "API_CONTRACTS.md"

PACKAGE_LIST_IMPLEMENTED = {"q", "destination", "theme", "package_type",
                            "duration_min", "duration_max", "ordering", "sort"}
PACKAGE_LIST_PLANNED = {"country", "price_min", "price_max", "star_rating",
                        "departure_from", "departure_to", "pax"}
HOTEL_LIST_IMPLEMENTED = {"q", "destination", "star_rating", "min_star",
                          "facility", "property_type", "min_price", "max_price",
                          "ordering", "sort"}
HOTEL_LIST_PLANNED = {"check_in", "check_out", "adults", "children_ages",
                      "rooms", "meal_plan", "refundable"}
PACKAGE_PRICE_BODY = {"departure_date", "adults", "children", "parties",
                      "coupon_code", "currency"}
HOTEL_PRICE_BODY = {"room_type_id", "room_type_public_id", "meal_plan_id",
                    "meal_plan_code", "check_in", "check_out", "rooms", "adults",
                    "children", "coupon_code", "currency"}


def _doc_line(prefix: str) -> str:
    """The one line of the contract document that starts with ``prefix``."""
    for line in CONTRACT_DOC.read_text(encoding="utf-8").splitlines():
        if line.startswith(prefix):
            return line
    raise AssertionError(f"documented line not found: {prefix!r}")


def _doc_named_set(prefix: str) -> set[str]:
    """The backticked names documented after ``prefix`` on one line."""
    return set(re.findall(r"`([^`]+)`", _doc_line(prefix).split(":", 1)[1]))


def _doc_body_fields(row_prefix: str) -> set[str]:
    """The backticked body fields in the fourth cell of a documented row."""
    cells = [c.strip() for c in _doc_line(row_prefix).strip().strip("|").split("|")]
    return set(re.findall(r"`([^`]+)`", cells[3]))


def _doc_json_after(marker: str) -> dict:
    """The first ```json block after ``marker``."""
    text = CONTRACT_DOC.read_text(encoding="utf-8")
    start = text.index(marker)
    fence = text.index("```json", start)
    body = text.index("\n", fence) + 1
    return json.loads(text[body:text.index("```", body)])


def test_documented_package_list_parameters_are_the_implemented_set(db, package):
    assert _doc_named_set("Implemented on `GET /packages`:") == PACKAGE_LIST_IMPLEMENTED
    assert _doc_named_set("Not implemented on `GET /packages`:") == PACKAGE_LIST_PLANNED

    client = APIClient()
    assert client.get("/api/v1/packages/").json()["meta"]["total"] == 1
    assert client.get("/api/v1/packages/?q=Test").json()["meta"]["total"] == 1
    assert client.get("/api/v1/packages/?q=nowhere").json()["meta"]["total"] == 0
    assert client.get("/api/v1/packages/?destination=coxs-bazar").json()["meta"]["total"] == 1
    assert client.get("/api/v1/packages/?destination=elsewhere").json()["meta"]["total"] == 0
    assert client.get("/api/v1/packages/?duration_min=4").json()["meta"]["total"] == 1
    assert client.get("/api/v1/packages/?duration_min=5").json()["meta"]["total"] == 0
    assert client.get("/api/v1/packages/?duration_max=3").json()["meta"]["total"] == 0
    assert client.get("/api/v1/packages/?theme=DOMESTIC").json()["meta"]["total"] == 1
    assert client.get("/api/v1/packages/?theme=INTERNATIONAL").json()["meta"]["total"] == 0
    assert client.get("/api/v1/packages/?package_type=DOMESTIC").json()["meta"]["total"] == 1
    assert client.get("/api/v1/packages/?ordering=duration").json()["meta"]["total"] == 1
    assert client.get("/api/v1/packages/?sort=duration").json()["meta"]["total"] == 1
    # An unknown ordering value falls back to ``recommended``; it is not an error.
    assert client.get("/api/v1/packages/?ordering=bogus").json()["meta"]["total"] == 1


def test_documented_but_planned_package_filters_are_ignored(db, package):
    client = APIClient()
    for query in ("country=ZZ", "price_min=99999999", "price_max=1",
                  "star_rating=5", "departure_from=2099-01-01",
                  "departure_to=2000-01-01", "pax=99"):
        response = client.get(f"/api/v1/packages/?{query}")
        assert response.status_code == 200, query
        assert response.json()["meta"]["total"] == 1, query


def test_documented_package_price_body_matches_serializer_and_openapi(db, tmp_path):
    from apps.packages.api_serializers import PackagePriceRequestSerializer
    documented = _doc_body_fields("| POST | `/packages/{slug}/price` |")
    assert documented == PACKAGE_PRICE_BODY
    assert set(PackagePriceRequestSerializer().fields) == PACKAGE_PRICE_BODY

    target = tmp_path / "schema.yaml"
    call_command("spectacular", "--validate", "--file", str(target))
    schema = yaml.safe_load(target.read_text())
    component = schema["components"]["schemas"]["PackagePriceRequestRequest"]
    assert set(component["properties"]) == PACKAGE_PRICE_BODY


def test_documented_package_price_response_matches_the_payload(db, package):
    departure = package.current_version.departures.first()
    response = APIClient().post("/api/v1/packages/test-package/price/", {
        "departure_date": departure.departure_date.isoformat(),
        "adults": 2, "children": 1, "parties": 1,
    }, format="json")
    assert response.status_code == 200, response.content
    rendered = response.json()["data"]
    documented = _doc_json_after(
        "**`POST /packages/{slug}/price` response (implemented shape, abridged):**"
    )["data"]

    assert set(documented) == set(rendered)
    for key in ("package", "departure", "pax", "availability", "totals"):
        assert set(documented[key]) == set(rendered[key]), key
    assert set(documented["package_lines"][0]) == set(rendered["package_lines"][0])
    assert set(documented["taxes"][0]) == set(rendered["taxes"][0])
    assert set(documented["service_fee"]) == set(rendered["service_fee"])
    assert documented["discounts"] == rendered["discounts"] == []


def test_documented_but_unaccepted_price_fields_are_ignored(db, package):
    departure = package.current_version.departures.first()
    client = APIClient()
    plain = client.post("/api/v1/packages/test-package/price/", {
        "departure_date": departure.departure_date.isoformat(), "adults": 2,
    }, format="json").json()["data"]
    extra = client.post("/api/v1/packages/test-package/price/", {
        "departure_date": departure.departure_date.isoformat(), "adults": 2,
        "children_ages": [7], "infants": 2, "addon_ids": [1],
    }, format="json").json()["data"]

    assert extra["pax"] == {"adults": 2, "children": 0, "parties": 1}
    assert "infants" not in extra["pax"]
    assert "addon_lines" not in extra
    assert extra["totals"] == plain["totals"]


def test_documented_hotel_list_parameters_are_the_implemented_set(db, hotel, room_type):
    assert _doc_named_set("Implemented on `GET /hotels`:") == HOTEL_LIST_IMPLEMENTED
    assert _doc_named_set("Not implemented on `GET /hotels`:") == HOTEL_LIST_PLANNED

    client = APIClient()
    assert client.get("/api/v1/hotels/").json()["meta"]["total"] == 1
    assert client.get("/api/v1/hotels/?star_rating=4").json()["meta"]["total"] == 1
    assert client.get("/api/v1/hotels/?star_rating=5").json()["meta"]["total"] == 0
    assert client.get("/api/v1/hotels/?min_price=9000").json()["meta"]["total"] == 1
    assert client.get("/api/v1/hotels/?max_price=9000").json()["meta"]["total"] == 0
    assert client.get("/api/v1/hotels/?property_type=RESORT").json()["meta"]["total"] == 1
    for query in ("check_in=2026-03-14", "check_out=2026-03-18", "adults=2",
                  "children_ages=7", "rooms=1", "meal_plan=BB", "refundable=1"):
        assert client.get(f"/api/v1/hotels/?{query}").json()["meta"]["total"] == 1, query


def test_documented_hotel_price_body_and_unaccepted_fields(db, hotel, room_type,
                                                           inventory, stay_dates):
    assert _doc_body_fields("| POST | `/hotels/{slug}/price` |") == HOTEL_PRICE_BODY

    start, end = stay_dates
    payload = {"room_type_id": str(room_type.public_id),
               "check_in": start.isoformat(), "check_out": end.isoformat(),
               "rooms": 1, "adults": 2, "children": 1}
    client = APIClient()
    plain = client.post("/api/v1/hotels/test-resort/price/", payload, format="json")
    assert plain.status_code == 200, plain.content
    echoed = client.post("/api/v1/hotels/test-resort/price/", {
        **payload, "extra_beds": 2, "market": "AE",
        "children_ages": [7], "infants": 1,
    }, format="json")
    assert echoed.status_code == 200, echoed.content

    assert echoed.json()["data"]["totals"] == plain.json()["data"]["totals"]
    assert echoed.json()["data"]["stay_charges"] == plain.json()["data"]["stay_charges"]
    assert "infants" not in echoed.json()["data"]["pax"]
