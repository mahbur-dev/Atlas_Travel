"""B2C browser regression: real Chromium journeys against a live server.

Each test drives the customer-facing pages in Playwright's Chromium through
pytest-django's ``live_server``, so no manual dev server or seeded demo data is
needed. The suite covers discovery, booking with sandbox payment, on-request
enquiries, signup with e-mail verification, dashboard/My Trips, filtering and
per-group pagination, account settings and password change, the
must-change-password gate on both web and API paths, and customer-to-customer
ownership isolation.

Browser start-up needs the shared libraries Chromium links against. Where they
are missing (no root in the sandbox), ``scripts/browser_libs_resolve.py``
extracts them into ``$ATLAS_INFRA/browserlibs``; the paths are added to
``LD_LIBRARY_PATH`` below before any browser launches. Run it with:

    .venv/bin/python -m pytest tests/test_browser_b2c.py -v

Every test skips with a clear message when Chromium cannot start, so a missing
browser never silently passes.
"""
from __future__ import annotations

import os
import re
import uuid
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from django.contrib.auth import get_user_model
from django.core import mail
from django.utils import timezone

User = get_user_model()

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture(scope="module", autouse=True)
def _allow_orm_under_playwright():
    """Playwright's sync API owns an event loop in this thread.

    The ORM needs Django's documented escape hatch to run fixture setup,
    assertions and teardown. It is scoped to this module and restored
    afterwards so the rest of the suite keeps the normal check.
    """
    previous = os.environ.get("DJANGO_ALLOW_ASYNC_UNSAFE")
    os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"
    yield
    if previous is None:
        os.environ.pop("DJANGO_ALLOW_ASYNC_UNSAFE", None)
    else:
        os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = previous

# ---------------------------------------------------------------------------
# Chromium runtime libraries (see module docstring)
# ---------------------------------------------------------------------------
def _browser_lib_dirs() -> list[str]:
    infra = Path(os.environ.get("ATLAS_INFRA", Path.home() / "atlas-infra"))
    candidates = (
        infra / "browserlibs/usr/lib/x86_64-linux-gnu",
        infra / "browserlibs/lib/x86_64-linux-gnu",
    )
    return [str(path) for path in candidates if path.is_dir()]


def _prepend_library_path() -> None:
    dirs = _browser_lib_dirs()
    if not dirs:
        return
    existing = [part for part in os.environ.get("LD_LIBRARY_PATH", "").split(os.pathsep) if part]
    os.environ["LD_LIBRARY_PATH"] = os.pathsep.join(dirs + [p for p in existing if p not in dirs])


def _use_local_fontconfig() -> None:
    """Point fontconfig at the extracted fonts.

    The sandbox has no system fonts and no fontconfig file. Without one,
    Skia aborts the renderer (``SkFontMgr_FontConfigInterface`` not
    implemented) as soon as a page draws text, so the page crashes.
    """
    infra = Path(os.environ.get("ATLAS_INFRA", Path.home() / "atlas-infra"))
    conf = infra / "fontconfig/fonts.conf"
    if conf.is_file() and not os.environ.get("FONTCONFIG_FILE"):
        os.environ["FONTCONFIG_FILE"] = str(conf)


_prepend_library_path()
_use_local_fontconfig()

DESKTOP = {"width": 1440, "height": 900}
MOBILE = {"width": 390, "height": 844}

PASSWORD = "TestPass!2026"
NEW_PASSWORD = "NewPass!2026x"


# ---------------------------------------------------------------------------
# Browser fixtures
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def browser():
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as api:
        try:
            instance = api.chromium.launch(
                headless=True,
                args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
            )
        except Exception as exc:  # noqa: BLE001 - reported as a skip, never a pass
            pytest.skip(f"Chromium cannot start in this environment: {str(exc)[:400]}")
        probe = instance.new_page()
        try:
            probe.set_content("<h1>probe</h1>")
            probe.inner_text("h1")
        except Exception as exc:  # noqa: BLE001 - renderer crash, not a test failure
            instance.close()
            pytest.skip(f"Chromium cannot render a page here: {str(exc)[:400]}")
        finally:
            probe.close()
        yield instance
        instance.close()


def _new_page(browser, live_server, viewport: dict):
    context = browser.new_context(viewport=viewport, base_url=live_server.url)
    page = context.new_page()
    page.set_default_timeout(20_000)
    page.js_errors = []
    page.on("pageerror", lambda error: page.js_errors.append(str(error)))
    return context, page


@pytest.fixture
def page(browser, live_server):
    context, page = _new_page(browser, live_server, DESKTOP)
    yield page
    errors = page.js_errors
    context.close()
    assert errors == [], f"uncaught JavaScript errors: {errors}"


@pytest.fixture
def mobile_page(browser, live_server):
    context, page = _new_page(browser, live_server, MOBILE)
    yield page
    errors = page.js_errors
    context.close()
    assert errors == [], f"uncaught JavaScript errors: {errors}"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def login(page, email: str, password: str = PASSWORD) -> None:
    """Sign in through the real form.

    Every page header carries its own search form whose submit button is a
    ``button[type=submit]`` too, so the login form is submitted from the
    password field instead of clicking the first submit button on the page.
    """
    page.goto("/en/accounts/login/", wait_until="networkidle")
    page.fill("input[name=username]", email)
    page.fill("input[name=password]", password)
    page.press("input[name=password]", "Enter")
    page.wait_for_load_state("networkidle")
    assert "/accounts/login/" not in page.url, f"login failed for {email}: {page.url}"


def logout(page) -> None:
    page.goto("/en/", wait_until="networkidle")
    form = page.locator("form[action*='logout']").first
    if form.count():
        form.evaluate("f => f.submit()")
        page.wait_for_load_state("networkidle")


def text(page) -> str:
    return page.inner_text("body")


def overflow_px(page) -> int:
    return page.evaluate(
        "() => Math.max(0, document.documentElement.scrollWidth - window.innerWidth)"
    )


def book_package_through_sandbox(page, package_slug: str, email: str) -> str:
    """Package detail → booking → sandbox payment → confirmation. Returns the reference."""
    page.goto(f"/en/packages/{package_slug}/", wait_until="networkidle")
    assert page.locator("#contact_name").count() == 1, "booking form did not render"
    page.fill("#contact_name", "Browser Traveller")
    page.fill("#contact_email", email)
    page.click("button:has-text('Book now')")
    page.wait_for_load_state("networkidle")

    match = re.search(r"/booking/([A-Za-z0-9-]+)/pay/", page.url)
    assert match, f"expected the payment step, browser is at {page.url}"
    reference = match.group(1)

    page.click("button:has-text('Pay in sandbox gateway')")
    page.wait_for_load_state("networkidle")
    assert "/payments/sandbox/" in page.url, page.url

    page.click("button[value=success]")
    page.wait_for_load_state("networkidle")
    assert f"/booking/{reference}/" in page.url, page.url
    body = text(page).lower()
    assert "confirmed" in body, body[:300]
    return reference


def make_hotel_bookings(customer, inventory, stay_dates, count, status):
    """Create ``count`` bookings of the customer in one status (test data only)."""
    from apps.bookings.models import Booking
    from apps.bookings.services import create_hotel_booking
    from apps.inventory.models import RoomInventoryDay

    RoomInventoryDay.objects.filter(room_type=inventory).update(total_rooms=1000)
    check_in, check_out = stay_dates
    created = []
    for index in range(count):
        booking = create_hotel_booking(
            customer=customer, room_type=inventory, check_in=check_in,
            check_out=check_out, rooms=1, adults=2,
            contact_name=f"Browser {index}", contact_email=customer.email,
        )
        Booking.objects.filter(pk=booking.pk).update(status=status)
        created.append(booking)
    return created


def api_token(email: str) -> str:
    """A real signed access token for ``email``.

    The token service is used directly instead of the login endpoint: the
    login endpoint is rate limited per client IP, and the whole suite shares
    one, so a browser test would fail on the throttle rather than on the
    behaviour under test.
    """
    from apps.core.tokens import issue_token_pair

    return issue_token_pair(User.objects.get(email=email))["access_token"]


def api_get(page, path: str, token: str):
    return page.context.request.get(path, headers={"Authorization": f"Bearer {token}"})


# ---------------------------------------------------------------------------
# 1. Destination discovery → package detail
# ---------------------------------------------------------------------------
def test_destination_discovery_reaches_package_detail(page, destination, package):
    page.goto("/en/destinations/", wait_until="networkidle")
    assert destination.name.split(",")[0] in text(page)

    page.locator(f"a[href*='/destinations/{destination.slug}/']").first.click()
    page.wait_for_load_state("networkidle")
    assert f"/destinations/{destination.slug}/" in page.url
    assert package.name in text(page)

    page.locator(f"a[href*='/packages/{package.slug}/']").first.click()
    page.wait_for_load_state("networkidle")
    assert f"/packages/{package.slug}/" in page.url
    body = text(page)
    assert package.name in body
    assert "Day 1" in body  # itinerary rendered from the published version


# ---------------------------------------------------------------------------
# 2. Scheduled package → booking → sandbox payment → confirmation → My Trips
# ---------------------------------------------------------------------------
def test_scheduled_package_booking_pays_and_appears_in_my_trips(
    page, customer, package, destination, hotel, room_type, price_book
):
    login(page, customer.email)
    reference = book_package_through_sandbox(page, package.slug, customer.email)

    page.goto("/en/booking/my/", wait_until="networkidle")
    body = text(page)
    assert reference in body
    assert "Upcoming" in body

    page.locator(f"a[href*='/booking/{reference}/']").last.click()
    page.wait_for_load_state("networkidle")
    assert f"/booking/{reference}/" in page.url
    assert reference in text(page)


# ---------------------------------------------------------------------------
# 3. ON_REQUEST package → enquiry → My Enquiries
# ---------------------------------------------------------------------------
def test_on_request_departure_creates_enquiry_and_lists_it(page, customer, package):
    from apps.packages.models import DepartureStatus

    departure = package.current_version.departures.first()
    departure.status = DepartureStatus.ON_REQUEST
    departure.save(update_fields=["status", "updated_at"])

    from apps.quotes.models import QuoteRequest

    before = QuoteRequest.objects.count()

    login(page, customer.email)
    page.goto(f"/en/packages/{package.slug}/?departure={departure.pk}", wait_until="networkidle")
    body = text(page)
    assert "on request" in body.lower()
    assert page.locator("button:has-text('Book now')").count() == 0

    page.click("a:has-text('Request this departure')")
    page.wait_for_load_state("networkidle")
    assert "/quotes/request/" in page.url
    assert page.input_value("#travel_date") == departure.departure_date.isoformat()

    page.fill("#contact_phone", "+8801700000000")
    page.fill("#message", "Two adults, sea view if possible.")
    page.click("button:has-text('Send request')")
    page.wait_for_load_state("networkidle")
    assert "received" in text(page).lower()
    assert QuoteRequest.objects.count() == before + 1

    enquiry = QuoteRequest.objects.filter(customer=customer).latest("created_at")
    page.goto("/en/quotes/mine/", wait_until="networkidle")
    assert enquiry.reference in text(page)

    page.locator(f"a[href*='{enquiry.reference}']").first.click()
    page.wait_for_load_state("networkidle")
    detail = text(page)
    assert enquiry.reference in detail
    assert "Two adults, sea view if possible." in detail


# ---------------------------------------------------------------------------
# 4. Signup → e-mail verification → login
# ---------------------------------------------------------------------------
def test_signup_verifies_email_and_then_logs_in(page, db):
    email = f"browser.signup.{uuid.uuid4().hex[:8]}@test.local"

    page.goto("/en/accounts/signup/", wait_until="networkidle")
    page.fill("#id_first_name", "Browser")
    page.fill("#id_last_name", "Signup")
    page.fill("#id_email", email)
    page.fill("#id_phone", "+8801700000099")
    page.fill("#id_password1", NEW_PASSWORD)
    page.fill("#id_password2", NEW_PASSWORD)
    page.check("#id_agree_terms")
    page.click("button:has-text('Create account')")
    page.wait_for_load_state("networkidle")

    user = User.objects.get(email=email)
    assert user.email_verified_at is None
    assert "verification link" in text(page).lower()

    # The e-mail link uses the canonical origin; open its path on the live server.
    assert mail.outbox, "no verification e-mail was sent"
    link = re.search(r"https?://\S+/accounts/verify-email/\S+", mail.outbox[-1].body)
    assert link, mail.outbox[-1].body[:300]
    page.goto(urlsplit(link.group(0)).path, wait_until="networkidle")
    user.refresh_from_db()
    assert user.email_verified_at is not None
    assert "verified" in text(page).lower()

    page.context.clear_cookies()
    login(page, email, NEW_PASSWORD)
    page.goto("/en/dashboard/", wait_until="networkidle")
    assert "/accounts/login" not in page.url
    assert "Welcome back" in text(page)


# ---------------------------------------------------------------------------
# 5. Dashboard → My Trips → booking detail
# ---------------------------------------------------------------------------
def test_dashboard_links_to_my_trips_and_booking_detail(page, customer, booking):
    from apps.bookings.models import Booking
    from apps.core.enums import BookingStatus

    Booking.objects.filter(pk=booking.pk).update(status=BookingStatus.CONFIRMED)
    login(page, customer.email)

    page.goto("/en/dashboard/", wait_until="networkidle")
    body = text(page)
    assert "Welcome back" in body
    assert booking.reference in body

    page.locator("main a:has-text('View booking')").first.click()
    page.wait_for_load_state("networkidle")
    assert f"/booking/{booking.reference}/" in page.url

    page.goto("/en/dashboard/", wait_until="networkidle")
    # The header dropdown also carries a "My Trips" link, so scope to the page body.
    page.locator("main a:has-text('My Trips')").first.click()
    page.wait_for_load_state("networkidle")
    assert "/booking/my/" in page.url
    assert booking.reference in text(page)

    page.locator(f"a[href='/en/booking/{booking.reference}/']").first.click()
    page.wait_for_load_state("networkidle")
    assert booking.reference in text(page)


# ---------------------------------------------------------------------------
# 6. My Trips filtering and independent pagination
# ---------------------------------------------------------------------------
def test_my_trips_filter_and_group_pagination(page, customer, inventory, stay_dates):
    from apps.core.enums import BookingStatus

    make_hotel_bookings(customer, inventory, stay_dates, 25, BookingStatus.CONFIRMED)
    login(page, customer.email)

    page.goto("/en/booking/my/", wait_until="networkidle")
    body = text(page)
    assert "1 / 3" in body, "upcoming group should paginate at 10 per page"

    page.click("a.page-link:has-text('Next')")
    page.wait_for_load_state("networkidle")
    assert "upcoming_page=2" in page.url
    assert "2 / 3" in text(page)

    page.goto("/en/booking/my/?status=CONFIRMED", wait_until="networkidle")
    assert "1 / 3" in text(page)
    assert page.input_value("#trip-status-filter") == "CONFIRMED"

    page.select_option("#trip-status-filter", "REFUNDED")
    page.wait_for_url(re.compile(r"status=REFUNDED"))
    page.wait_for_load_state("networkidle")
    assert "REFUNDED" in page.url
    assert "No trips match this status." in text(page)

    page.click("a:has-text('Clear filters')")
    page.wait_for_load_state("networkidle")
    assert "status=" not in page.url
    assert "1 / 3" in text(page)


# ---------------------------------------------------------------------------
# 7. Account settings and password change
# ---------------------------------------------------------------------------
def test_account_settings_and_password_change(page, customer):
    login(page, customer.email)

    page.goto("/en/accounts/settings/", wait_until="networkidle")
    page.select_option("#id_preferred_currency", "USD")
    page.select_option("#id_timezone", "Asia/Bangkok")
    page.click("button:has-text('Save preferences')")
    page.wait_for_load_state("networkidle")
    customer.refresh_from_db()
    assert customer.preferred_currency == "USD"
    assert customer.timezone == "Asia/Bangkok"

    page.click("a:has-text('Change password')")
    page.wait_for_load_state("networkidle")
    assert "/accounts/password/change/" in page.url

    page.fill("#id_old_password", PASSWORD)
    page.fill("#id_new_password1", NEW_PASSWORD)
    page.fill("#id_new_password2", NEW_PASSWORD)
    page.click("button:has-text('Save new password')")
    page.wait_for_load_state("networkidle")
    customer.refresh_from_db()
    assert customer.check_password(NEW_PASSWORD)

    page.context.clear_cookies()
    login(page, customer.email, NEW_PASSWORD)
    assert "/accounts/login" not in page.url
    assert "Welcome back" in text(page)


# ---------------------------------------------------------------------------
# 8. Must-change-password enforcement (web and API)
# ---------------------------------------------------------------------------
def test_must_change_password_blocks_web_and_api(page, db):
    email = f"browser.flag.{uuid.uuid4().hex[:8]}@test.local"
    user = User.objects.create_user(
        email=email, password=PASSWORD, first_name="Flagged", last_name="Customer",
        email_verified_at=timezone.now(), must_change_password=True,
    )

    login(page, email)
    assert "/accounts/password/change/" in page.url
    page.goto("/en/dashboard/", wait_until="networkidle")
    assert "/accounts/password/change/" in page.url
    page.goto("/en/booking/my/", wait_until="networkidle")
    assert "/accounts/password/change/" in page.url

    token = api_token(email)
    blocked = api_get(page, "/api/v1/me/", token)
    assert blocked.status == 403, f"{blocked.status} {blocked.text()[:200]}"
    assert blocked.json()["error"]["code"] == "PASSWORD_CHANGE_REQUIRED"
    health = api_get(page, "/api/v1/health/", token)
    assert health.status == 200

    page.goto("/en/accounts/password/change/", wait_until="networkidle")
    page.fill("#id_old_password", PASSWORD)
    page.fill("#id_new_password1", NEW_PASSWORD)
    page.fill("#id_new_password2", NEW_PASSWORD)
    page.click("button:has-text('Save new password')")
    page.wait_for_load_state("networkidle")
    user.refresh_from_db()
    assert user.must_change_password is False

    page.goto("/en/dashboard/", wait_until="networkidle")
    assert "/accounts/password/change/" not in page.url

    fresh = api_token(email)
    allowed = api_get(page, "/api/v1/me/", fresh)
    assert allowed.status == 200, f"{allowed.status} {allowed.text()[:200]}"


# ---------------------------------------------------------------------------
# 9. Customer-to-customer ownership isolation
# ---------------------------------------------------------------------------
def test_another_customers_booking_is_not_reachable(
    page, customer, other_customer, other_booking
):
    login(page, customer.email)

    page.goto("/en/booking/my/", wait_until="networkidle")
    assert other_booking.reference not in text(page)

    response = page.goto(f"/en/booking/{other_booking.reference}/", wait_until="networkidle")
    assert response is not None and response.status == 404, response and response.status

    response = page.goto(f"/en/booking/{other_booking.reference}/pay/", wait_until="networkidle")
    assert response is not None and response.status == 404, response and response.status


# ---------------------------------------------------------------------------
# 10. Mobile layout: package booking journey at 390 px
# ---------------------------------------------------------------------------
def test_mobile_package_booking_has_no_horizontal_overflow(
    mobile_page, customer, package, destination, hotel, room_type, price_book
):
    page = mobile_page
    login(page, customer.email)

    page.goto(f"/en/packages/{package.slug}/", wait_until="networkidle")
    assert overflow_px(page) <= 2, "package detail is wider than a 390 px viewport"

    reference = book_package_through_sandbox(page, package.slug, customer.email)
    assert reference

    page.goto("/en/booking/my/", wait_until="networkidle")
    assert overflow_px(page) <= 2, "My Trips is wider than a 390 px viewport"
    assert reference in text(page)


# ---------------------------------------------------------------------------
# Fixtures shared with tests/test_customer_portal.py
# ---------------------------------------------------------------------------
@pytest.fixture
def booking(customer, inventory, stay_dates):
    from apps.bookings.services import create_hotel_booking

    check_in, check_out = stay_dates
    return create_hotel_booking(
        customer=customer, room_type=inventory, check_in=check_in, check_out=check_out,
        rooms=1, adults=2, contact_name="Browser", contact_email=customer.email,
    )


@pytest.fixture
def other_customer(db):
    return User.objects.create_user(
        email="browser.other@test.local", password=PASSWORD,
        first_name="Other", last_name="Customer",
        email_verified_at=timezone.now(),
    )


@pytest.fixture
def other_booking(other_customer, inventory, stay_dates):
    from apps.bookings.services import create_hotel_booking

    check_in, check_out = stay_dates
    return create_hotel_booking(
        customer=other_customer, room_type=inventory, check_in=check_in,
        check_out=check_out, rooms=1, adults=2,
        contact_name="Other", contact_email=other_customer.email,
    )


@pytest.fixture
def quote_request(customer):
    from apps.quotes.models import QuoteRequest

    return QuoteRequest.objects.create(
        customer=customer, contact_name="Browser Enquiry",
        contact_email=customer.email, contact_phone="+8801712345678",
        adults=2, message="A quiet beach week in February.",
    )


# ---------------------------------------------------------------------------
# WhatsApp number verification and opt-in (transport in dry-run mode)
# ---------------------------------------------------------------------------
def _whatsapp_enabled():
    from django.conf import settings as django_settings
    from django.test import override_settings

    cfg = {
        **(django_settings.ATLAS.get("WHATSAPP") or {}),
        "ENABLED": True,
        "ACCESS_TOKEN": "",  # dry run: nothing leaves the process
        "OTP_RESEND_SECONDS": 0,
        "CONSENT_VERSION": "2026-12",
    }
    return override_settings(ATLAS={**django_settings.ATLAS, "WHATSAPP": cfg})


def test_whatsapp_number_verification_and_opt_in(page, customer, monkeypatch):
    from apps.notifications import otp as otp_module
    from apps.notifications.models import VerifiedPhone, WhatsAppConsent

    codes: list[str] = []
    monkeypatch.setattr(
        otp_module, "deliver_authentication",
        lambda phone, code, *, purpose, locale="en": codes.append(code),
    )

    login(page, customer.email)
    with _whatsapp_enabled():
        page.goto("/en/accounts/settings/", wait_until="networkidle")
        assert "Not verified" in text(page)
        page.click("text=Verify WhatsApp number")
        page.wait_for_load_state("networkidle")
        assert "/accounts/whatsapp/" in page.url, page.url

        page.fill("input[name=phone]", "01712345678")
        page.check("input[name=consent]")
        page.click("button:has-text('Send code on WhatsApp')")
        page.wait_for_load_state("networkidle")

        assert "/accounts/whatsapp/verify/" in page.url, page.url
        assert "+8801712345678" in text(page)
        assert len(codes) == 1

        page.fill("input[name=code]", codes[0])
        page.click("button:has-text('Verify number')")
        page.wait_for_load_state("networkidle")

        assert "/accounts/settings/" in page.url, page.url
        body = text(page)
        assert "+8801712345678" in body
        assert "opted in" in body.lower()

    assert VerifiedPhone.objects.filter(user=customer, phone="+8801712345678").exists()
    consent = WhatsAppConsent.objects.get(user=customer, phone="+8801712345678")
    assert consent.consent_version == "2026-12"


def test_whatsapp_wrong_code_stays_on_the_page(page, customer, monkeypatch):
    from apps.notifications import otp as otp_module
    from apps.notifications.models import VerifiedPhone

    monkeypatch.setattr(
        otp_module, "deliver_authentication",
        lambda phone, code, *, purpose, locale="en": None,
    )
    login(page, customer.email)
    with _whatsapp_enabled():
        page.goto("/en/accounts/whatsapp/", wait_until="networkidle")
        page.fill("input[name=phone]", "01712345678")
        page.click("button:has-text('Send code on WhatsApp')")
        page.wait_for_load_state("networkidle")
        page.fill("input[name=code]", "000000")
        page.click("button:has-text('Verify number')")
        page.wait_for_load_state("networkidle")
    assert "/accounts/whatsapp/verify/" in page.url
    assert "not correct" in text(page).lower()
    assert not VerifiedPhone.objects.exists()


def test_whatsapp_disabled_state_is_explained(mobile_page, customer):
    login(mobile_page, customer.email)
    mobile_page.goto("/en/accounts/settings/", wait_until="networkidle")
    assert "WhatsApp is not open yet" in text(mobile_page)
    mobile_page.click("text=Verify WhatsApp number")
    mobile_page.wait_for_load_state("networkidle")
    assert "WhatsApp is not open yet" in text(mobile_page)
    assert overflow_px(mobile_page) == 0


def test_whatsapp_recovery_falls_back_to_email_when_disabled(page):
    page.goto("/en/accounts/password/reset/whatsapp/", wait_until="networkidle")
    assert "/accounts/password/reset/" in page.url
    assert "not open yet" in text(page).lower()


def test_whatsapp_pages_render_in_bengali(page, customer):
    login(page, customer.email)
    with _whatsapp_enabled():
        page.goto("/bn/accounts/whatsapp/", wait_until="networkidle")
        assert page.locator("input[name=phone]").count() == 1
        body = text(page)
        assert "হোয়াটসঅ্যাপ" in body


# ---------------------------------------------------------------------------
# Redesigned portal pages
# ---------------------------------------------------------------------------
def test_quote_detail_and_enquiry_list(page, customer, quote_request):
    login(page, customer.email)
    page.goto("/en/quotes/mine/", wait_until="networkidle")
    assert quote_request.reference in text(page)
    page.locator(f"a[href*='{quote_request.reference}']").first.click()
    page.wait_for_load_state("networkidle")
    assert quote_request.reference in page.url
    body = text(page)
    assert "Your brief" in body
    assert "being prepared" in body.lower()
    assert overflow_px(page) == 0


def test_notification_inbox_renders(page, customer):
    from apps.notifications.models import Notification

    Notification.objects.create(
        user=customer, event_type="booking.confirmed", title="Your trip is confirmed",
        body="Reference ATL-TEST-1", dedup_key="browser-test-1",
    )
    login(page, customer.email)
    page.goto("/en/notifications/inbox/", wait_until="networkidle")
    body = text(page)
    assert "Your trip is confirmed" in body
    assert "Unread" in body
    page.click("button:has-text('Mark all read')")
    page.wait_for_load_state("networkidle")
    assert "Your trip is confirmed" in text(page)


def test_branded_pages_have_no_mobile_overflow(mobile_page, customer, booking, quote_request):
    from apps.notifications.models import Notification

    Notification.objects.create(
        user=customer, event_type="payment.succeeded", title="Payment received",
        dedup_key="browser-overflow-1",
    )
    login(mobile_page, customer.email)
    for path in (
        "/en/",
        "/en/accounts/settings/",
        "/en/accounts/profile/",
        f"/en/booking/{booking.reference}/",
        "/en/quotes/mine/",
        f"/en/quotes/{quote_request.reference}/",
        "/en/notifications/inbox/",
        "/en/notifications/preferences/",
        "/en/search/?q=coxs",
        "/bn/accounts/settings/",
    ):
        response = mobile_page.goto(path, wait_until="networkidle")
        assert response.status == 200, f"{path} returned {response.status}"
        assert overflow_px(mobile_page) == 0, f"horizontal overflow on {path}"

