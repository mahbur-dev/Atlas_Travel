"""Customer portal: dashboard, My Trips, enquiries, settings and security."""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone

from apps.bookings.models import Booking
from apps.bookings.services import create_hotel_booking
from apps.core.enums import BookingStatus, QuoteStatus
from apps.quotes.models import Quote, QuoteRequest

User = get_user_model()
pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def reset_active_language():
    """Requests to /bn/ activate Bengali process-wide; reset after each test."""
    from django.utils import translation

    yield
    translation.deactivate_all()


@pytest.fixture
def other_customer(db):
    return User.objects.create_user(
        email="other.portal@test.local", password="TestPass!2026",
        first_name="Other", last_name="Customer",
        email_verified_at=timezone.now(),
    )


@pytest.fixture
def booking(customer, inventory, stay_dates):
    check_in, check_out = stay_dates
    return create_hotel_booking(
        customer=customer, room_type=inventory, check_in=check_in, check_out=check_out,
        rooms=1, adults=2, contact_name="Test", contact_email="traveller@test.local",
    )


@pytest.fixture
def other_booking(other_customer, inventory, stay_dates):
    check_in, check_out = stay_dates
    return create_hotel_booking(
        customer=other_customer, room_type=inventory, check_in=check_in, check_out=check_out,
        rooms=1, adults=2, contact_name="Other", contact_email="other.portal@test.local",
    )


@pytest.fixture
def quote_request(customer):
    return QuoteRequest.objects.create(
        customer=customer, contact_name="Test Traveller",
        contact_email="traveller@test.local", adults=2,
        travel_date=date.today() + timedelta(days=30),
        return_date=date.today() + timedelta(days=34),
    )


@pytest.fixture
def other_quote_request(other_customer):
    return QuoteRequest.objects.create(
        customer=other_customer, contact_name="Other Traveller",
        contact_email="other.portal@test.local", adults=2,
    )


# ---------------------------------------------------------------------------
# Authentication gate
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("name", [
    "core:dashboard", "bookings:my_bookings", "quotes:my_quotes",
    "accounts:settings", "accounts:password_change", "accounts:profile",
    "notifications:preferences", "notifications:inbox",
])
def test_protected_pages_require_login(client, name):
    response = client.get(reverse(name))
    assert response.status_code == 302
    assert reverse("accounts:login") in response["Location"]


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------
def test_dashboard_shows_only_own_bookings(client, customer, booking, other_booking):
    client.force_login(customer)
    response = client.get(reverse("core:dashboard"))
    assert response.status_code == 200
    body = response.content.decode()
    assert booking.reference in body
    assert other_booking.reference not in body


def test_dashboard_empty_state_has_discovery_cta(client, customer):
    client.force_login(customer)
    response = client.get(reverse("core:dashboard"))
    body = response.content.decode()
    assert response.status_code == 200
    assert "Browse packages" in body
    assert "Request a quote" in body


def test_dashboard_counts_are_customer_scoped(client, customer, booking, other_booking):
    Booking.objects.filter(pk=booking.pk).update(status=BookingStatus.CONFIRMED)
    Booking.objects.filter(pk=other_booking.pk).update(status=BookingStatus.CONFIRMED)
    client.force_login(customer)
    response = client.get(reverse("core:dashboard"))
    assert response.context["counts"]["upcoming"] == 1


# ---------------------------------------------------------------------------
# My Trips
# ---------------------------------------------------------------------------
def test_my_trips_groups_bookings(client, customer, booking):
    Booking.objects.filter(pk=booking.pk).update(status=BookingStatus.CONFIRMED)
    client.force_login(customer)
    response = client.get(reverse("bookings:my_bookings"))
    assert response.status_code == 200
    groups = {group["key"]: group["bookings"] for group in response.context["groups"]}
    assert booking in groups["upcoming"]
    assert booking not in groups["cancelled"]


def test_my_trips_cancelled_group(client, customer, booking):
    Booking.objects.filter(pk=booking.pk).update(status=BookingStatus.CANCELLED)
    client.force_login(customer)
    response = client.get(reverse("bookings:my_bookings"))
    groups = {group["key"]: group["bookings"] for group in response.context["groups"]}
    assert booking in groups["cancelled"]


def test_my_trips_does_not_show_another_customer(client, customer, other_booking):
    client.force_login(customer)
    response = client.get(reverse("bookings:my_bookings"))
    assert other_booking.reference not in response.content.decode()


# ---------------------------------------------------------------------------
# Ownership: bookings, payments, cancellation
# ---------------------------------------------------------------------------
def test_cannot_read_another_customers_booking(client, other_customer, booking):
    client.force_login(other_customer)
    response = client.get(reverse("bookings:detail", args=[booking.reference]))
    assert response.status_code == 404


def test_cannot_read_another_customers_payment_page(client, other_customer, booking):
    client.force_login(other_customer)
    response = client.get(reverse("bookings:pay", args=[booking.reference]))
    assert response.status_code == 404


def test_cannot_cancel_another_customers_booking(client, other_customer, booking):
    client.force_login(other_customer)
    response = client.post(reverse("bookings:cancel", args=[booking.reference]),
                           {"reason": "not mine"})
    assert response.status_code == 404
    booking.refresh_from_db()
    assert booking.status != BookingStatus.CANCELLED


def test_cannot_download_another_customers_document(client, other_customer, booking):
    client.force_login(other_customer)
    response = client.get(reverse("bookings:document",
                                  args=[booking.reference, "00000000-0000-0000-0000-000000000000"]))
    assert response.status_code == 404


# ---------------------------------------------------------------------------
# Ownership: enquiries
# ---------------------------------------------------------------------------
def test_enquiry_list_is_customer_scoped(client, customer, quote_request, other_quote_request):
    client.force_login(customer)
    response = client.get(reverse("quotes:my_quotes"))
    body = response.content.decode()
    assert quote_request.reference in body
    assert other_quote_request.reference not in body


def test_cannot_read_another_customers_enquiry(client, other_customer, quote_request):
    client.force_login(other_customer)
    response = client.get(reverse("quotes:detail", args=[quote_request.reference]))
    assert response.status_code == 302
    assert response["Location"] == reverse("quotes:my_quotes")


def test_cannot_accept_another_customers_quote(client, other_customer, quote_request):
    quote = Quote.objects.create(
        request=quote_request, valid_until=date.today() + timedelta(days=7),
        status=QuoteStatus.PROPOSED, total_amount=Decimal("1000.00"),
    )
    client.force_login(other_customer)
    response = client.post(reverse("quotes:accept", args=[quote.reference]))
    assert response.status_code == 302
    assert response["Location"] == reverse("quotes:my_quotes")
    assert not Booking.objects.filter(quote=quote).exists()


def test_enquiry_list_paginates(client, customer):
    for _ in range(12):
        QuoteRequest.objects.create(
            customer=customer, contact_name="Test", contact_email="traveller@test.local",
        )
    client.force_login(customer)
    response = client.get(reverse("quotes:my_quotes"))
    assert response.context["page_obj"].paginator.num_pages == 2
    assert "page=2" in response.content.decode()


# ---------------------------------------------------------------------------
# Profile and settings
# ---------------------------------------------------------------------------
def test_profile_update_never_touches_another_user(client, customer, other_customer):
    client.force_login(customer)
    response = client.post(reverse("accounts:profile"), {
        "first_name": "Changed", "last_name": "Name", "phone": "+8801700000000",
        "locale": "en", "preferred_currency": "BDT",
    })
    assert response.status_code == 302
    customer.refresh_from_db()
    other_customer.refresh_from_db()
    assert customer.first_name == "Changed"
    assert other_customer.first_name == "Other"


def test_account_settings_saves_preferences(client, customer):
    client.force_login(customer)
    response = client.post(reverse("accounts:settings"), {
        "locale": "bn", "preferred_currency": "USD", "timezone": "Asia/Bangkok",
    })
    assert response.status_code == 302
    customer.refresh_from_db()
    assert customer.locale == "bn"
    assert customer.preferred_currency == "USD"
    assert customer.timezone == "Asia/Bangkok"


# ---------------------------------------------------------------------------
# Change password
# ---------------------------------------------------------------------------
def test_change_password_requires_current_password(client, customer):
    client.force_login(customer)
    before = customer.token_version
    response = client.post(reverse("accounts:password_change"), {
        "old_password": "wrong-password", "new_password1": "NewPass!2026x",
        "new_password2": "NewPass!2026x",
    })
    assert response.status_code == 200
    customer.refresh_from_db()
    assert customer.check_password("TestPass!2026")
    assert customer.token_version == before


def test_change_password_updates_and_keeps_session(client, customer):
    client.force_login(customer)
    before = customer.token_version
    response = client.post(reverse("accounts:password_change"), {
        "old_password": "TestPass!2026", "new_password1": "NewPass!2026x",
        "new_password2": "NewPass!2026x",
    })
    assert response.status_code == 302
    customer.refresh_from_db()
    assert customer.check_password("NewPass!2026x")
    assert customer.token_version == before + 1
    # The session survives the password change.
    assert client.get(reverse("core:dashboard")).status_code == 200


def test_must_change_password_blocks_the_portal(client, customer):
    customer.must_change_password = True
    customer.save(update_fields=["must_change_password"])
    client.force_login(customer)
    response = client.get(reverse("core:dashboard"))
    assert response.status_code == 302
    assert reverse("accounts:password_change") in response["Location"]
    # The change page itself stays reachable.
    assert client.get(reverse("accounts:password_change")).status_code == 200


def test_changing_password_clears_the_flag(client, customer):
    customer.must_change_password = True
    customer.save(update_fields=["must_change_password"])
    client.force_login(customer)
    before = customer.token_version
    client.post(reverse("accounts:password_change"), {
        "old_password": "TestPass!2026", "new_password1": "NewPass!2026x",
        "new_password2": "NewPass!2026x",
    })
    customer.refresh_from_db()
    assert customer.must_change_password is False
    assert customer.token_version == before + 1


# ---------------------------------------------------------------------------
# Redirects
# ---------------------------------------------------------------------------
def test_login_preserves_safe_next(client, customer):
    response = client.post(
        reverse("accounts:login") + "?next=/en/packages/",
        {"username": customer.email, "password": "TestPass!2026", "next": "/en/packages/"},
    )
    assert response.status_code == 302
    assert response["Location"] == "/en/packages/"


def test_login_rejects_external_next(client, customer):
    response = client.post(
        reverse("accounts:login"),
        {"username": customer.email, "password": "TestPass!2026",
         "next": "https://evil.example/steal"},
    )
    assert response.status_code == 302
    assert "evil.example" not in response["Location"]


def test_signup_preserves_safe_next(client):
    response = client.post(reverse("accounts:signup"), {
        "first_name": "New", "last_name": "Customer",
        "email": "new.portal@test.local", "phone": "+8801700000001",
        "locale": "en", "password1": "NewPass!2026x", "password2": "NewPass!2026x",
        "agree_terms": "on", "next": "/en/packages/",
    })
    assert response.status_code == 302
    assert response["Location"] == "/en/packages/"


def test_signup_rejects_external_next(client):
    response = client.post(reverse("accounts:signup"), {
        "first_name": "New", "last_name": "Customer",
        "email": "new.portal2@test.local", "phone": "+8801700000002",
        "locale": "en", "password1": "NewPass!2026x", "password2": "NewPass!2026x",
        "agree_terms": "on", "next": "https://evil.example/steal",
    })
    assert response.status_code == 302
    assert "evil.example" not in response["Location"]


def test_signup_duplicate_email_does_not_confirm_the_account(client, customer):
    response = client.post(reverse("accounts:signup"), {
        "first_name": "Dup", "last_name": "Customer",
        "email": customer.email, "phone": "+8801700000003",
        "locale": "en", "password1": "NewPass!2026x", "password2": "NewPass!2026x",
        "agree_terms": "on",
    })
    body = response.content.decode().lower()
    assert "already exists" not in body
    assert "could not create an account" in body


# ---------------------------------------------------------------------------
# Logout revokes API tokens
# ---------------------------------------------------------------------------
def test_web_logout_revokes_api_tokens(client, customer):
    client.force_login(customer)
    before = customer.token_version
    response = client.post(reverse("accounts:logout"))
    assert response.status_code == 302
    customer.refresh_from_db()
    assert customer.token_version == before + 1


# ---------------------------------------------------------------------------
# Bengali presentation
# ---------------------------------------------------------------------------
def test_booking_status_is_translated_in_bengali(client, customer, booking):
    Booking.objects.filter(pk=booking.pk).update(status=BookingStatus.CANCELLED)
    client.force_login(customer)
    response = client.get(f"/bn/booking/{booking.reference}/")
    body = response.content.decode()
    assert "বাতিল হয়েছে" in body
    assert "Cancelled" not in body


def test_notification_preferences_use_human_labels(client, customer):
    client.force_login(customer)
    response = client.get(reverse("notifications:preferences"))
    body = response.content.decode()
    assert "E-mail" in body
    assert "Booking created" in body
    # The POST field name still carries the raw key; the visible cell must not.
    assert ">booking.created<" not in body


def test_my_trips_includes_checked_in_and_no_show(client, customer, booking):
    Booking.objects.filter(pk=booking.pk).update(status=BookingStatus.CHECKED_IN)
    client.force_login(customer)
    response = client.get(reverse("bookings:my_bookings"))
    groups = {group["key"]: group["bookings"] for group in response.context["groups"]}
    assert booking in groups["upcoming"]

    Booking.objects.filter(pk=booking.pk).update(status=BookingStatus.NO_SHOW)
    response = client.get(reverse("bookings:my_bookings"))
    groups = {group["key"]: group["bookings"] for group in response.context["groups"]}
    assert booking in groups["completed"]


def test_my_trips_filtered_empty_state(client, customer, booking):
    Booking.objects.filter(pk=booking.pk).update(status=BookingStatus.CONFIRMED)
    client.force_login(customer)
    response = client.get(reverse("bookings:my_bookings") + "?status=REFUNDED")
    body = response.content.decode()
    assert response.status_code == 200
    assert "No trips match this status." in body
    assert "Clear filters" in body


# ---------------------------------------------------------------------------
# My Trips: pagination
# ---------------------------------------------------------------------------
def _make_bookings(customer, inventory, stay_dates, count, status):
    """Create ``count`` hotel bookings for ``customer`` in the given status."""
    from apps.bookings.services import create_hotel_booking

    from apps.inventory.models import RoomInventoryDay

    RoomInventoryDay.objects.filter(room_type=inventory).update(total_rooms=1000)
    check_in, check_out = stay_dates
    created = []
    for i in range(count):
        b = create_hotel_booking(
            customer=customer, room_type=inventory, check_in=check_in, check_out=check_out,
            rooms=1, adults=2, contact_name=f"Test {i}",
            contact_email="traveller@test.local",
        )
        Booking.objects.filter(pk=b.pk).update(status=status)
        created.append(b)
    return created


def test_my_trips_upcoming_page(client, customer, inventory, stay_dates):
    _make_bookings(customer, inventory, stay_dates, 25, BookingStatus.CONFIRMED)
    client.force_login(customer)
    response = client.get(reverse("bookings:my_bookings") + "?upcoming_page=2")
    assert response.status_code == 200
    upcoming = next(g for g in response.context["groups"] if g["key"] == "upcoming")
    assert upcoming["page_obj"].number == 2
    assert len(upcoming["bookings"]) == 10


def test_my_trips_pending_page(client, customer, inventory, stay_dates):
    _make_bookings(customer, inventory, stay_dates, 25, BookingStatus.PENDING_PAYMENT)
    client.force_login(customer)
    response = client.get(reverse("bookings:my_bookings") + "?pending_page=3")
    assert response.status_code == 200
    pending = next(g for g in response.context["groups"] if g["key"] == "pending")
    assert pending["page_obj"].number == 3
    assert len(pending["bookings"]) == 5


def test_my_trips_completed_page(client, customer, inventory, stay_dates):
    _make_bookings(customer, inventory, stay_dates, 25, BookingStatus.COMPLETED)
    client.force_login(customer)
    response = client.get(reverse("bookings:my_bookings") + "?completed_page=2")
    assert response.status_code == 200
    completed = next(g for g in response.context["groups"] if g["key"] == "completed")
    assert completed["page_obj"].number == 2
    assert len(completed["bookings"]) == 10


def test_my_trips_cancelled_page(client, customer, inventory, stay_dates):
    _make_bookings(customer, inventory, stay_dates, 25, BookingStatus.CANCELLED)
    client.force_login(customer)
    response = client.get(reverse("bookings:my_bookings") + "?cancelled_page=2")
    assert response.status_code == 200
    cancelled = next(g for g in response.context["groups"] if g["key"] == "cancelled")
    assert cancelled["page_obj"].number == 2
    assert len(cancelled["bookings"]) == 10


def test_my_trips_legacy_page_param(client, customer, inventory, stay_dates):
    _make_bookings(customer, inventory, stay_dates, 25, BookingStatus.CONFIRMED)
    client.force_login(customer)
    response = client.get(reverse("bookings:my_bookings") + "?page=2")
    assert response.status_code == 200
    upcoming = next(g for g in response.context["groups"] if g["key"] == "upcoming")
    assert upcoming["page_obj"].number == 2
    # context top-level page_obj mirrors the legacy group.
    assert response.context["page_obj"].number == 2


def test_my_trips_preserves_other_groups_page_params(client, customer, inventory, stay_dates):
    _make_bookings(customer, inventory, stay_dates, 25, BookingStatus.CONFIRMED)
    _make_bookings(customer, inventory, stay_dates, 25, BookingStatus.PENDING_PAYMENT)
    client.force_login(customer)
    response = client.get(
        reverse("bookings:my_bookings") + "?upcoming_page=1&pending_page=2"
    )
    body = response.content.decode()
    # Upcoming "Next" link must keep pending_page=2.
    assert "pending_page=2" in body
    pending = next(g for g in response.context["groups"] if g["key"] == "pending")
    assert pending["page_obj"].number == 2


def test_my_trips_invalid_page_values(client, customer, inventory, stay_dates):
    _make_bookings(customer, inventory, stay_dates, 25, BookingStatus.CONFIRMED)
    client.force_login(customer)
    # Non-numeric falls back to first page.
    response = client.get(reverse("bookings:my_bookings") + "?upcoming_page=abc")
    upcoming = next(g for g in response.context["groups"] if g["key"] == "upcoming")
    assert upcoming["page_obj"].number == 1
    # Out of range clamps to last page.
    response = client.get(reverse("bookings:my_bookings") + "?upcoming_page=999")
    upcoming = next(g for g in response.context["groups"] if g["key"] == "upcoming")
    assert upcoming["page_obj"].number == upcoming["page_obj"].paginator.num_pages


def test_my_trips_pagination_with_status_filter(client, customer, inventory, stay_dates):
    _make_bookings(customer, inventory, stay_dates, 25, BookingStatus.CONFIRMED)
    _make_bookings(customer, inventory, stay_dates, 10, BookingStatus.CANCELLED)
    client.force_login(customer)
    response = client.get(
        reverse("bookings:my_bookings") + "?status=CONFIRMED&upcoming_page=2"
    )
    assert response.status_code == 200
    upcoming = next(g for g in response.context["groups"] if g["key"] == "upcoming")
    assert upcoming["page_obj"].number == 2
    assert len(upcoming["bookings"]) == 10
    # Status filter restricts the base queryset.
    cancelled = next(g for g in response.context["groups"] if g["key"] == "cancelled")
    assert cancelled["bookings"] == []


def test_my_trips_pagination_customer_isolation(client, customer, other_customer, inventory, stay_dates):
    _make_bookings(customer, inventory, stay_dates, 12, BookingStatus.CONFIRMED)
    other_bookings = _make_bookings(other_customer, inventory, stay_dates, 5,
                                    BookingStatus.CONFIRMED)
    other_refs = {b.reference for b in other_bookings}
    client.force_login(customer)
    response = client.get(reverse("bookings:my_bookings") + "?upcoming_page=1")
    body = response.content.decode()
    for ref in other_refs:
        assert ref not in body
    upcoming = next(g for g in response.context["groups"] if g["key"] == "upcoming")
    assert all(b.customer_id == customer.pk for b in upcoming["bookings"])

def _groups_for(client, customer):
    response = client.get(reverse("bookings:my_bookings"))
    assert response.status_code == 200
    return {group["key"]: group["bookings"] for group in response.context["groups"]}


# ---------------------------------------------------------------------------
# My Trips: exhaustive status mapping (all 12 BookingStatus values)
# ---------------------------------------------------------------------------
def test_my_trips_every_hotel_status_maps_to_exactly_one_group(client, customer, booking):
    """Each hotel-compatible status lands in exactly one group."""
    expected = {
        BookingStatus.DRAFT: "pending",
        BookingStatus.PENDING_PAYMENT: "pending",
        BookingStatus.PAYMENT_RECEIVED_UNFULFILLED: "pending",
        BookingStatus.CONFIRMED: "upcoming",
        BookingStatus.CHECKED_IN: "upcoming",
        BookingStatus.CHECKED_OUT: "completed",
        BookingStatus.NO_SHOW: "completed",
        BookingStatus.COMPLETED: "completed",
        BookingStatus.CANCELLED: "cancelled",
        BookingStatus.EXPIRED: "cancelled",
        BookingStatus.REFUNDED: "cancelled",
    }
    for status, group_key in expected.items():
        Booking.objects.filter(pk=booking.pk).update(status=status)
        client.force_login(customer)
        groups = _groups_for(client, customer)
        found = [key for key, bs in groups.items() if booking in bs]
        assert found == [group_key], (status, found)


def test_my_trips_confirmed_past_trip_date_goes_to_completed(client, customer, booking):
    future = timezone.localdate() + timedelta(days=30)
    past = timezone.localdate() - timedelta(days=5)
    Booking.objects.filter(pk=booking.pk).update(
        status=BookingStatus.CONFIRMED, departure_date=past, check_in=past,
        check_out=future,
    )
    client.force_login(customer)
    groups = _groups_for(client, customer)
    assert booking in groups["completed"]
    assert booking not in groups["upcoming"]


def test_my_trips_confirmed_unknown_trip_date_stays_upcoming(client, customer, booking):
    Booking.objects.filter(pk=booking.pk).update(
        status=BookingStatus.CONFIRMED, departure_date=None, check_in=None,
        check_out=None,
    )
    client.force_login(customer)
    groups = _groups_for(client, customer)
    assert booking in groups["upcoming"]


def test_my_trips_in_progress_maps_correctly(client, customer, package):
    from apps.bookings.services import create_package_booking

    version = package.current_version
    departure = version.departures.first()
    pbooking = create_package_booking(
        customer=customer, version=version, departure=departure, parties=1,
        adults=2, children=1, contact_name="Test", contact_email="traveller@test.local",
    )
    # Upcoming while the departure is still ahead.
    Booking.objects.filter(pk=pbooking.pk).update(status=BookingStatus.IN_PROGRESS)
    client.force_login(customer)
    response = client.get(reverse("bookings:my_bookings"))
    groups = {g["key"]: g["bookings"] for g in response.context["groups"]}
    assert pbooking in groups["upcoming"]
    # Past departure date moves it to Completed/Past.
    past_date = timezone.localdate() - timedelta(days=5)
    Booking.objects.filter(pk=pbooking.pk).update(
        status=BookingStatus.IN_PROGRESS, departure_date=past_date,
    )
    response = client.get(reverse("bookings:my_bookings"))
    groups = {g["key"]: g["bookings"] for g in response.context["groups"]}
    assert pbooking in groups["completed"]
    assert pbooking not in groups["upcoming"]




# ---------------------------------------------------------------------------
# Must-change-password policy
# ---------------------------------------------------------------------------
def test_must_change_password_allows_web_password_reset_pages(client, customer):
    customer.must_change_password = True
    customer.save(update_fields=["must_change_password"])
    client.force_login(customer)
    for name in ("accounts:password_reset", "accounts:password_reset_done",
                 "accounts:password_reset_complete"):
        assert client.get(reverse(name)).status_code == 200, name


def test_must_change_password_allows_api_allow_listed_endpoints(client, customer):
    customer.must_change_password = True
    customer.save(update_fields=["must_change_password"])
    client.force_login(customer)
    assert client.get("/api/v1/health/").status_code == 200
    assert client.get(reverse("accounts:password_change")).status_code == 200


def test_web_password_reset_clears_flag_and_invalidates_tokens(client, customer):
    from django.contrib.auth.tokens import default_token_generator
    from django.utils.encoding import force_bytes
    from django.utils.http import urlsafe_base64_encode
    from apps.core.tokens import issue_token_pair

    pair = issue_token_pair(customer)
    customer.must_change_password = True
    customer.save(update_fields=["must_change_password"])
    before_version = customer.token_version

    uid = urlsafe_base64_encode(force_bytes(customer.pk))
    token = default_token_generator.make_token(customer)
    confirm_url = reverse("accounts:password_reset_confirm", args=[uid, token])
    response = client.get(confirm_url)
    assert response.status_code == 302
    set_url = response["Location"]

    response = client.post(set_url, {
        "new_password1": "NewPass!2026x", "new_password2": "NewPass!2026x",
    })
    assert response.status_code == 302
    customer.refresh_from_db()
    assert customer.check_password("NewPass!2026x")
    assert customer.must_change_password is False
    assert customer.token_version == before_version + 1

    from rest_framework.test import APIClient

    api = APIClient()
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {pair['access_token']}")
    assert api.get("/api/v1/me/").status_code == 401
