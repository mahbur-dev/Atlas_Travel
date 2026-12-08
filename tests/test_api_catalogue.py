"""Commerce API catalogue: destinations, packages, hotels and availability."""
from __future__ import annotations

import pytest
from rest_framework.test import APIClient

from apps.destinations.models import Country, Destination

pytestmark = pytest.mark.django_db


def test_destinations_are_paginated_with_the_contract_envelope(db, destination):
    client = APIClient()
    response = client.get("/api/v1/destinations/?page_size=1")
    assert response.status_code == 200, response.content
    assert set(response.data) == {"data", "meta"}
    assert response.data["meta"]["page"] == 1
    assert response.data["meta"]["page_size"] == 1
    assert response.data["data"][0]["slug"] == "coxs-bazar"


def test_destination_detail_includes_related_content(db, destination, package):
    client = APIClient()
    response = client.get("/api/v1/destinations/coxs-bazar/")
    assert response.status_code == 200
    row = response.data["data"]
    assert row["country_code"] == "BD"
    assert "related_destinations" in row and row["related_destinations"] == []
    slugs = [item["slug"] for item in row["related_packages"]]
    assert "test-package" in slugs
    # Money is a decimal string, never a float.
    assert isinstance(row["related_packages"][0]["from_price"], str)


def test_package_catalogue_hides_unpublished_packages(db, package, draft_package):
    client = APIClient()
    response = client.get("/api/v1/packages/")
    assert response.status_code == 200
    slugs = [row["slug"] for row in response.data["data"]]
    assert "test-package" in slugs
    assert "test-package-draft" not in slugs

    draft = client.get("/api/v1/packages/test-package-draft/")
    assert draft.status_code == 404
    assert draft.data["error"]["code"] == "NOT_FOUND"


def test_package_detail_has_itinerary_and_never_leaks_supplier_cost(db, package):
    client = APIClient()
    response = client.get("/api/v1/packages/test-package/")
    assert response.status_code == 200, response.content
    row = response.data["data"]
    assert row["duration_days"] == 4
    assert row["duration_nights"] == 3
    assert row["itinerary"][0]["title"] == "Day 1"
    assert row["hotels"][0]["hotel"] == "Test Resort"
    assert "cost_per_night" not in row["hotels"][0]
    assert "cost" not in str(row["hotels"][0]).lower()
    assert row["reviews"] == [] and row["faqs"] == []
    assert row["traveller_profile"] == {"adults": 2, "children": 1, "rooms": 1,
                                        "max_children_age": 11}
    assert row["from_price"] == "149000.00"
    assert isinstance(row["from_price"], str)
    assert "quote_request_url" in row


def test_package_availability_lists_departures_and_capacity(db, package):
    client = APIClient()
    response = client.get("/api/v1/packages/test-package/availability/")
    assert response.status_code == 200, response.content
    departures = response.data["data"]["departures"]
    assert len(departures) == 1
    assert departures[0]["seats_available"] == 10

    dated = client.get(
        "/api/v1/packages/test-package/availability/"
        f"?date={departures[0]['departure_date']}&adults=2&children=1")
    assert dated.status_code == 200
    assert dated.data["data"]["departures"][0]["sellable_parties"] >= 1


def test_hotel_list_and_detail_expose_room_types_but_no_cost(db, hotel, room_type,
                                                              inventory):
    client = APIClient()
    listing = client.get("/api/v1/hotels/")
    assert listing.status_code == 200
    assert listing.data["data"][0]["slug"] == "test-resort"

    detail = client.get("/api/v1/hotels/test-resort/")
    assert detail.status_code == 200, detail.content
    assert detail.data["data"]["room_types"][0]["name"] == "Deluxe"
    assert "cost" not in str(detail.data).lower()


def test_hotel_availability_refuses_invalid_dates(db, hotel, room_type, inventory):
    client = APIClient()
    response = client.get(
        "/api/v1/hotels/test-resort/availability/?check_in=2030-01-10"
        "&check_out=2030-01-09")
    assert response.status_code == 422
    assert response.data["error"]["code"] == "INVALID_STAY_DATES"


def test_destination_filters_and_search(db, destination, package):
    # Bali is genuinely a different country: filtering by BD must exclude it.
    indonesia = Country.objects.create(iso2="ID", iso3="IDN", name="Indonesia",
                                       slug="indonesia", currency_code="IDR")
    Destination.objects.create(name="Bali", slug="bali", country=indonesia,
                               is_domestic=False, short_description="Island")
    client = APIClient()
    response = client.get("/api/v1/destinations/?country=BD&featured=0")
    assert response.status_code == 200
    assert [row["slug"] for row in response.data["data"]] == ["coxs-bazar"]

    missing = client.get("/api/v1/packages/?q=nothing-matches-this")
    assert missing.status_code == 200
    assert missing.data["data"] == []
