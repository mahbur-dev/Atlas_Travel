"""Commerce API pricing: server-authoritative totals, coupons and FX."""
from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.packages.models import PackageDeparture

pytestmark = pytest.mark.django_db


def _departure(package):
    return package.current_version.departures.first()


def test_package_price_is_server_side_and_coupon_is_previewed(
    db, package, coupon, fx_rate
):
    departure = _departure(package)
    client = APIClient()
    response = client.post("/api/v1/packages/test-package/price/", {
        "departure_date": departure.departure_date.isoformat(),
        "adults": 2, "children": 1, "parties": 1,
        "coupon_code": "TEN", "currency": "BDT",
    }, format="json")
    assert response.status_code == 200, response.content
    data = response.data["data"]
    # 149000 subtotal, 10% coupon, 5% tax on the subtotal and a 500 fee.
    assert data["totals"]["subtotal"] == "149000.00"
    assert data["totals"]["discount"] == "14900.00"
    assert data["totals"]["tax"] == "7450.00"
    assert data["totals"]["service_fee"] == "500.00"
    assert data["totals"]["grand_total"] == "142050.00"
    assert isinstance(data["totals"]["grand_total"], str)
    assert data["input_hash"].startswith("sha256:")
    # Previewing a coupon never consumes it.
    coupon.refresh_from_db()
    assert coupon.used_count == 0


def test_client_submitted_totals_are_ignored(db, package):
    departure = _departure(package)
    client = APIClient()
    response = client.post("/api/v1/packages/test-package/price/", {
        "departure_date": departure.departure_date.isoformat(),
        "adults": 2, "children": 1, "parties": 1,
        "total_amount": "1.00", "subtotal": "1.00",
    }, format="json")
    assert response.status_code == 200
    assert response.data["data"]["totals"]["grand_total"] == "156950.00"


def test_invalid_coupon_returns_409(db, package, coupon):
    departure = _departure(package)
    coupon.used_count = coupon.max_uses
    coupon.save(update_fields=["used_count"])
    response = APIClient().post("/api/v1/packages/test-package/price/", {
        "departure_date": departure.departure_date.isoformat(),
        "adults": 2, "coupon_code": "TEN",
    }, format="json")
    assert response.status_code == 409
    assert response.data["error"]["code"] == "COUPON_EXPIRED"


def test_package_price_rejects_an_unknown_departure(db, package):
    departure = _departure(package)
    response = APIClient().post("/api/v1/packages/test-package/price/", {
        "departure_date": (departure.departure_date + timedelta(days=1)).isoformat(),
        "adults": 2,
    }, format="json")
    assert response.status_code == 404
    assert response.data["error"]["code"] == "NOT_FOUND"


def test_hotel_price_returns_nightly_lines_and_hash(db, hotel, room_type, inventory,
                                                     stay_dates):
    start, end = stay_dates
    response = APIClient().post("/api/v1/hotels/test-resort/price/", {
        "room_type_id": str(room_type.public_id),
        "check_in": start.isoformat(), "check_out": end.isoformat(),
        "rooms": 1, "adults": 2, "children": 1,
    }, format="json")
    assert response.status_code == 200, response.content
    data = response.data["data"]
    assert len(data["nightly_lines"]) == 4
    assert all(isinstance(row["total_amount"], str) for row in data["nightly_lines"])
    # Domain rules (apps/hotels/services.stay_price_breakdown):
    #   rooms 38000 (4 × 9500) + one extra bed because the party of 3 exceeds
    #   max_adults 2 in a single room: 4 × 1500 = 6000 → taxable 44000.
    #   5% hotel tax on the taxable subtotal = 2200, plus a 500 service fee.
    assert data["stay_charges"]["room_subtotal"] == "38000.00"
    assert data["stay_charges"]["extra_beds"] == 1
    assert data["stay_charges"]["extra_bed_amount"] == "6000.00"
    assert data["totals"]["subtotal"] == "44000.00"
    assert data["totals"]["tax"] == "2200.00"
    assert data["totals"]["service_fee"] == "500.00"
    assert data["totals"]["grand_total"] == "46700.00"
    # The line items themselves add up to the subtotal.
    assert sum(Decimal(row["total_amount"]) for row in data["nightly_lines"]) == Decimal("38000.00")
    assert data["input_hash"].startswith("sha256:")


def test_hotel_price_refuses_more_rooms_than_the_party_fits(db, hotel, room_type,
                                                             inventory, stay_dates):
    start, end = stay_dates
    response = APIClient().post("/api/v1/hotels/test-resort/price/", {
        "room_type_id": str(room_type.public_id),
        "check_in": start.isoformat(), "check_out": end.isoformat(),
        "rooms": 1, "adults": 3, "children": 0,
    }, format="json")
    assert response.status_code == 422
    assert response.data["error"]["code"] == "OCCUPANCY_EXCEEDED"


def test_hotel_price_refuses_an_invalid_meal_plan(db, hotel, room_type, inventory,
                                                  stay_dates):
    start, end = stay_dates
    response = APIClient().post("/api/v1/hotels/test-resort/price/", {
        "room_type_id": str(room_type.public_id),
        "check_in": start.isoformat(), "check_out": end.isoformat(),
        "rooms": 1, "adults": 2, "meal_plan_id": "NOT-A-PLAN",
    }, format="json")
    assert response.status_code == 400
    assert response.data["error"]["code"] == "VALIDATION_ERROR"


def test_calendar_returns_bounded_nightly_rows(db, hotel, room_type, inventory):
    today = timezone.localdate()
    response = APIClient().get(
        f"/api/v1/hotels/test-resort/rooms/{room_type.public_id}/calendar/"
        f"?from={today.isoformat()}&to={(today + timedelta(days=6)).isoformat()}")
    assert response.status_code == 200, response.content
    nights = response.data["data"]["nights"]
    assert len(nights) == 7
    assert nights[0]["date"] == today.isoformat()

    too_long = APIClient().get(
        f"/api/v1/hotels/test-resort/rooms/{room_type.public_id}/calendar/"
        f"?from={today.isoformat()}&to={(today + timedelta(days=90)).isoformat()}")
    assert too_long.status_code == 400
