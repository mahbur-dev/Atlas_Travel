"""Browser QA: eight real user journeys in Chromium across five viewports.

Run with MySQL/Redis and the dev server up:

    FONTCONFIG_FILE=$HOME/atlas-infra/fontconfig/fonts.conf \
    LD_LIBRARY_PATH=$HOME/atlas-infra/browserlibs/usr/lib/x86_64-linux-gnu \
    .venv/bin/python scripts/browser_qa.py

Every journey step is recorded with a screenshot and a horizontal-overflow
measurement. A failure captures the page, the console log and the exception,
then stops that viewport so later steps do not cascade.
"""
from __future__ import annotations

import json
import os
import re
import sys
import traceback
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
# Playwright's sync API owns an event loop, so the ORM needs the documented
# escape hatch for synchronous queries inside this QA harness.
os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "atlas.settings")

import django  # noqa: E402

django.setup()

from playwright.sync_api import sync_playwright  # noqa: E402

BASE = os.environ.get("QA_BASE_URL", "http://127.0.0.1:8000")
OUT = ROOT / "artifacts" / "qa"
OUT.mkdir(parents=True, exist_ok=True)

VIEWPORTS = {
    "mobile-360": {"width": 360, "height": 800},
    "mobile-390": {"width": 390, "height": 844},
    "tablet-768": {"width": 768, "height": 1024},
    "laptop-1024": {"width": 1024, "height": 768},
    "desktop-1440": {"width": 1440, "height": 900},
}

ADMIN = ("admin@atlas.local", "AtlasDemo!2026")
CUSTOMER = ("customer@atlas.local", "AtlasDemo!2026")
AGENCY = ("agency@atlas.local", "AtlasDemo!2026")

STAMP = datetime.now().strftime("%d%H%M%S")
DEST_NAME = f"QA Lagoon {STAMP}"
HOTEL_NAME = f"QA Bay Resort {STAMP}"
ROOM_NAME = "QA Deluxe Sea View"
PKG_NAME = f"QA Heritage Trail {STAMP}"
PKG_CODE = f"QA{STAMP}"

STAY_IN = date.today() + timedelta(days=45)
DEPARTURE = date.today() + timedelta(days=20)
RETURN = DEPARTURE + timedelta(days=2)

report: dict = {
    "base": BASE,
    "started_at": datetime.now().isoformat(timespec="seconds"),
    "fixtures": {"destination": DEST_NAME, "hotel": HOTEL_NAME, "package": PKG_NAME,
                 "code": PKG_CODE, "stay_in": STAY_IN.isoformat(),
                 "departure": DEPARTURE.isoformat()},
    "journeys": [],
    "screens": [],
    "checks": [],
    "failures": [],
}


class JourneyFailed(Exception):
    pass


def slug(view: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", view.lower()).strip("-")[:60]


def overflow(page) -> int:
    return page.evaluate(
        "() => Math.max(0, document.documentElement.scrollWidth - window.innerWidth)"
    )


def snap(page, viewport: str, journey: str, name: str) -> None:
    path = OUT / f"{viewport}__{slug(journey)}__{slug(name)}.png"
    page.screenshot(path=str(path), full_page=False)
    width = overflow(page)
    report["screens"].append({
        "viewport": viewport, "journey": journey, "step": name,
        "file": str(path.relative_to(ROOT)), "overflow_px": width, "url": page.url,
    })
    if width > 2:
        report["failures"].append({
            "kind": "horizontal-overflow", "viewport": viewport, "journey": journey,
            "step": name, "detail": f"{width}px wider than the viewport", "url": page.url,
        })


def check(name: str, ok: bool, detail: str = "") -> None:
    report["checks"].append({"check": name, "ok": bool(ok), "detail": detail})
    if not ok:
        raise JourneyFailed(f"{name}: {detail}")



def _ensure_mfa(page, email: str) -> None:
    """Complete TOTP enrolment/verification when the app demands a second factor."""
    import time as _time

    from apps.accounts.models import TOTPDevice
    from apps.accounts.totp import STEP_SECONDS, hotp, time_counter

    for _ in range(3):
        url = page.url
        if "/accounts/mfa/setup/" in url:
            device = TOTPDevice.objects.filter(user__email=email).first()
            if device is None:
                raise JourneyFailed(f"MFA setup page shown but no device exists for {email}")
            fill_admin(page, "#id_code", hotp(device.raw_secret, time_counter()))
            page.click("#mfa-confirm")
            page.wait_for_load_state("networkidle")
            cont = page.locator("a:has-text('Continue')").first
            if cont.count():
                cont.click()
                page.wait_for_load_state("networkidle")
        elif "/accounts/mfa/verify/" in url:
            device = TOTPDevice.objects.filter(user__email=email).first()
            if device is None or not device.confirmed_at:
                raise JourneyFailed(f"MFA verify page shown without a confirmed device for {email}")
            last = device.last_counter or 0
            current = time_counter()
            if last >= current:
                # Replay protection rejects an older counter; wait for the next
                # 30-second step exactly as a human's authenticator would.
                _time.sleep(STEP_SECONDS - (_time.time() % STEP_SECONDS) + 1)
                current = time_counter()
            counter = current if current > last else last + 1
            fill_admin(page, "#id_code", hotp(device.raw_secret, counter))
            page.click("#mfa-verify")
            page.wait_for_load_state("networkidle")
        else:
            return
    raise JourneyFailed(f"MFA could not be completed for {email} (still at {page.url})")

def _login_page(page, path: str = "/en/accounts/login/") -> None:
    """Open the login form even when a previous journey left a session behind."""
    page.goto(f"{BASE}{path}", wait_until="networkidle")
    if path in page.url:
        return
    logout(page)
    page.goto(f"{BASE}{path}", wait_until="networkidle")
    if path not in page.url:
        raise JourneyFailed(f"login form not reachable; browser is at {page.url}")


def login(page, email: str, password: str) -> None:
    _login_page(page)
    fill_admin(page, "#id_username", email)
    fill_admin(page, "#id_password", password)
    page.click("button[type=submit]")
    page.wait_for_load_state("networkidle")
    _ensure_mfa(page, email)


def logout(page) -> None:
    """Sign out through the nav form; Django's LogoutView rejects GET."""
    page.goto(f"{BASE}/en/", wait_until="networkidle")
    form = page.locator("form[action*='logout']").first
    if form.count():
        form.evaluate("f => f.submit()")
        page.wait_for_load_state("networkidle")


def customer_login(page, email: str = CUSTOMER[0], password: str = CUSTOMER[1]) -> None:
    _login_page(page)
    fill_admin(page, "#id_username", email)
    fill_admin(page, "#id_password", password)
    page.click("button[type=submit]")
    page.wait_for_load_state("networkidle")
    check("customer login", "/accounts/login" not in page.url, page.url)


def agency_login(page, email: str = AGENCY[0], password: str = AGENCY[1]) -> None:
    _login_page(page)
    fill_admin(page, "#id_username", email)
    fill_admin(page, "#id_password", password)
    page.click("button[type=submit]")
    page.wait_for_load_state("networkidle")
    _ensure_mfa(page, email)
    check("agency login", "/accounts/login" not in page.url, page.url)


def admin_login(page, email: str = ADMIN[0], password: str = ADMIN[1]) -> None:
    page.goto(f"{BASE}/admin/login/", wait_until="networkidle")
    # Jazzmin renders the admin login without element ids.
    if page.locator("input[name=username]").count():
        fill_admin(page, "input[name=username]", email)
        fill_admin(page, "input[name=password]", password)
        page.click("button[type=submit]")
        page.wait_for_load_state("networkidle")
        _ensure_mfa(page, email)
    check("admin login", "/admin/login" not in page.url, page.url)


def admin_save(page, *, expect: str = "") -> None:
    """Submit a Django admin form and fail loudly if the form came back with errors."""
    url_before = page.url
    page.click("input[name=_save]")
    page.wait_for_load_state("networkidle")
    errors = page.locator(".errorlist li").all_inner_texts()
    if errors:
        raise JourneyFailed(f"admin form errors on {url_before}: {errors}")
    if expect and expect not in page.content():
        raise JourneyFailed(f"expected '{expect}' after saving {url_before}")
    if page.url.rstrip("/") == url_before.rstrip("/") and "/add/" in page.url:
        raise JourneyFailed(f"admin form did not save: {url_before}")


def _reveal(page, selector: str):
    """Jazzmin puts each fieldset in a tab; open the tab that holds the field."""
    loc = page.locator(selector).first
    if loc.is_visible():
        return loc
    tabs = page.locator("ul.nav-tabs a")
    for index in range(tabs.count()):
        tabs.nth(index).click()
        page.wait_for_timeout(120)
        if loc.is_visible():
            return loc
    return loc


def fill_admin(page, selector: str, value: str) -> None:
    _reveal(page, selector).fill(value)


def select_admin(page, selector: str, **kwargs) -> None:
    _reveal(page, selector).select_option(**kwargs)


def check_admin(page, selector: str) -> None:
    _reveal(page, selector).check()


def inline_prefix(page, field: str) -> str:
    """Find the formset prefix Django generated for an inline field."""
    names = page.eval_on_selector_all(
        "input,select,textarea",
        "els => els.map(e => e.getAttribute('name') || '')",
    )
    pattern = re.compile(rf"^(.+)-0-{re.escape(field)}$")
    for name in names:
        match = pattern.match(name)
        if match:
            return match.group(1)
    raise JourneyFailed(f"no inline prefix found for field {field}")


def set_fk(page, selector: str, pk) -> None:
    """Set a foreign key field, including Django admin select2 autocompletes.

    Autocomplete widgets hide the real <select>, so adding the option and firing
    change is more reliable than driving the select2 search box.
    """
    page.evaluate(
        """([sel, value]) => {
            const select = document.querySelector(sel);
            if (!select) throw new Error('missing select ' + sel);
            for (const option of Array.from(select.options)) {
                option.selected = option.value === value;
            }
            if (!Array.from(select.options).some(o => o.value === value)) {
                select.add(new Option(value, value, true, true));
            }
            select.value = value;
            select.dispatchEvent(new Event('change', {bubbles: true}));
        }""",
        [selector, str(pk)],
    )


def add_inline_row(page, group_text: str) -> None:
    """Jazzmin shows each inline as a tab; open it before adding a row."""
    tab = page.locator("ul.nav-tabs a", has_text=group_text).first
    if tab.count():
        tab.click()
        page.wait_for_timeout(250)
    pane = page.locator(".tab-pane.active div.inline-group").first
    if pane.count() == 0:
        pane = page.locator("div.inline-group").first
    link = pane.locator("tr.add-row a, div.add-row a, a.add-row").first
    link.wait_for(state="attached")
    # Jazzmin's tab panes can leave the link under a sticky header, so click it
    # through the DOM instead of fighting hit-testing.
    link.evaluate("el => el.click()")
    page.wait_for_timeout(300)


# --------------------------------------------------------------------------
# Authoring journeys (admin) — run once, at desktop size
# --------------------------------------------------------------------------
def journey_01_admin_creates_property(page, vp: str) -> dict:
    """Admin creates a destination, a hotel, a room type and a room night."""
    admin_login(page)
    page.goto(f"{BASE}/admin/destinations/destination/add/", wait_until="networkidle")
    fill_admin(page, "#id_name", DEST_NAME)
    fill_admin(page, "#id_short_description", "Quiet lagoon for the QA journey.")
    fill_admin(page, "#id_best_season", "November to March")
    from apps.destinations.models import Country

    set_fk(page, "#id_country", Country.objects.get(iso2="BD").pk)
    admin_save(page, expect="was added successfully")
    snap(page, vp, "J1 admin authoring", "destination saved")

    from apps.destinations.models import Destination

    destination = Destination.objects.get(name=DEST_NAME)

    page.goto(f"{BASE}/admin/hotels/hotel/add/", wait_until="networkidle")
    fill_admin(page, "#id_name", HOTEL_NAME)
    set_fk(page, "#id_destination", destination.pk)
    select_admin(page, "#id_property_type", value="RESORT")
    fill_admin(page, "#id_star_rating", "4")
    fill_admin(page, "#id_address", "12 Lagoon Road, QA Bay")
    fill_admin(page, "#id_short_description", "Beachfront resort created through the admin.")
    select_admin(page, "#id_status", value="ACTIVE")
    admin_save(page, expect="was added successfully")
    snap(page, vp, "J1 admin authoring", "hotel saved")

    from apps.hotels.models import Hotel

    hotel = Hotel.objects.get(name=HOTEL_NAME)

    page.goto(f"{BASE}/admin/hotels/roomtype/add/", wait_until="networkidle")
    set_fk(page, "#id_hotel", hotel.pk)
    fill_admin(page, "#id_name", ROOM_NAME)
    fill_admin(page, "#id_code", "QADX")
    fill_admin(page, "#id_base_price", "9500")
    fill_admin(page, "#id_default_inventory", "10")
    fill_admin(page, "#id_max_adults", "2")
    fill_admin(page, "#id_max_children", "1")
    fill_admin(page, "#id_max_occupancy", "3")
    admin_save(page, expect="was added successfully")
    snap(page, vp, "J1 admin authoring", "room type saved")

    page.goto(f"{BASE}/admin/inventory/roominventoryday/add/", wait_until="networkidle")
    from apps.hotels.models import RoomType as _RoomType

    set_fk(page, "#id_room_type", _RoomType.objects.get(hotel=hotel, name=ROOM_NAME).pk)
    fill_admin(page, "#id_stay_date", STAY_IN.isoformat())
    fill_admin(page, "#id_total_rooms", "10")
    fill_admin(page, "#id_note", "QA seeded night")
    admin_save(page, expect="was added successfully")
    snap(page, vp, "J1 admin authoring", "inventory night saved")

    from apps.hotels.models import RoomType

    room_type = RoomType.objects.get(hotel=hotel, name=ROOM_NAME)
    report["checks"].append({"check": "J1 hotel is bookable", "ok": hotel.is_bookable,
                             "detail": hotel.status})
    check("J1 room inventory exists", room_type.inventory_days.filter(
        stay_date=STAY_IN, total_rooms=10).exists())
    return {"destination": destination, "hotel": hotel, "room_type": room_type}


def journey_02_admin_creates_package(page, vp: str, fixture: dict) -> dict:
    """Admin builds a package: itinerary, cost sheet, manual override, publish."""
    from apps.packages.models import Package, PackageVersion

    page.goto(f"{BASE}/admin/packages/package/add/", wait_until="networkidle")
    fill_admin(page, "#id_name", PKG_NAME)
    fill_admin(page, "#id_code", PKG_CODE)
    select_admin(page, "#id_package_type", value="DOMESTIC")
    fill_admin(page, "#id_summary", "Three-day lagoon and heritage loop built by QA.")
    set_fk(page, "#id_destinations", fixture["destination"].pk)
    admin_save(page, expect="was added successfully")
    snap(page, vp, "J2 admin pricing", "package saved")

    package = Package.objects.get(code=PKG_CODE)

    page.goto(f"{BASE}/admin/packages/packageversion/add/", wait_until="networkidle")
    set_fk(page, "#id_package", package.pk)
    fill_admin(page, "#id_version_number", "1")
    select_admin(page, "#id_status", value="DRAFT")
    fill_admin(page, "#id_change_summary", "Initial QA version")
    fill_admin(page, "#id_party_adults", "2")
    fill_admin(page, "#id_party_children", "1")
    fill_admin(page, "#id_party_rooms", "1")
    fill_admin(page, "#id_duration_days", "3")
    fill_admin(page, "#id_seat_capacity", "60")
    fill_admin(page, "#id_tax_pct", "5")
    add_inline_row(page, "Package days")
    prefix = inline_prefix(page, "day_number")
    fill_admin(page, f"#id_{prefix}-0-day_number", "1")
    fill_admin(page, f"#id_{prefix}-0-title", "Arrive and settle in")
    fill_admin(page, f"#id_{prefix}-0-overnight_at", "QA Bay Resort")
    add_inline_row(page, "Package days")
    fill_admin(page, f"#id_{prefix}-1-day_number", "2")
    fill_admin(page, f"#id_{prefix}-1-title", "Lagoon boat and heritage walk")
    fill_admin(page, f"#id_{prefix}-1-overnight_at", "QA Bay Resort")
    add_inline_row(page, "Package days")
    fill_admin(page, f"#id_{prefix}-2-day_number", "3")
    fill_admin(page, f"#id_{prefix}-2-title", "Slow morning, transfer out")
    admin_save(page, expect="was added successfully")
    snap(page, vp, "J2 admin pricing", "version and itinerary saved")

    version = PackageVersion.objects.get(package=package, version_number=1)

    page.goto(f"{BASE}/admin/packages/packagecostsheet/add/", wait_until="networkidle")
    set_fk(page, "#id_version", version.pk)
    fill_admin(page, "#id_currency", "BDT")
    fill_admin(page, "#id_markup_pct", "30")
    select_admin(page, "#id_status", value="DRAFT")
    add_inline_row(page, "Package cost components")
    prefix = inline_prefix(page, "component_type")
    page.select_option(f"#id_{prefix}-0-component_type", value="HOTEL")
    fill_admin(page, f"#id_{prefix}-0-description", "QA Bay Resort — 2 nights")
    fill_admin(page, f"#id_{prefix}-0-quantity", "2")
    fill_admin(page, f"#id_{prefix}-0-unit_cost", "50000")
    fill_admin(page, f"#id_{prefix}-0-amount", "100000")
    fill_admin(page, f"#id_{prefix}-0-currency", "BDT")
    fill_admin(page, f"#id_{prefix}-0-converted_amount", "100000")
    page.check(f"#id_{prefix}-0-is_manual_override")
    fill_admin(page, f"#id_{prefix}-0-override_reason", "Negotiated QA supplier rate")
    admin_save(page, expect="was added successfully")
    snap(page, vp, "J2 admin pricing", "cost sheet saved with override")

    from apps.packages.models import PackageCostSheet, PricingOverrideLog

    sheet = PackageCostSheet.objects.get(version=version)
    check("J2 cost sheet totals", sheet.final_cost > 0, str(sheet.final_cost))
    check("J2 manual override audited",
          PricingOverrideLog.objects.filter(cost_sheet=sheet, field="component_cost").exists())
    check("J2 selling price derived", sheet.pricing.b2c_selling_price > 0,
          str(sheet.pricing.b2c_selling_price))

    page.goto(f"{BASE}/admin/packages/packagedeparture/add/", wait_until="networkidle")
    set_fk(page, "#id_version", version.pk)
    fill_admin(page, "#id_departure_date", DEPARTURE.isoformat())
    fill_admin(page, "#id_return_date", RETURN.isoformat())
    select_admin(page, "#id_status", value="SCHEDULED")
    fill_admin(page, "#id_seat_capacity", "60")
    admin_save(page, expect="was added successfully")
    snap(page, vp, "J2 admin pricing", "departure scheduled")

    # Draft must not be public, and publishing an unapproved sheet must be refused.
    from apps.packages.services import package_queryset

    check("J2 draft package is not public", not package_queryset().filter(
        pk=package.pk).exists(), package.status)

    page.goto(f"{BASE}/admin/packages/packageversion/", wait_until="networkidle")
    row = page.locator("tr", has_text=PKG_NAME).first
    row.locator("input.action-select").check()
    select_admin(page, "select[name=action]", value="publish_versions")
    page.click("button[name=index]")
    page.wait_for_load_state("networkidle")
    version.refresh_from_db()
    package.refresh_from_db()
    check("J2 unapproved sheet blocks publication", version.status == "DRAFT",
          version.status)
    snap(page, vp, "J2 admin pricing", "invalid publication refused")

    # Approve the cost sheet, then publish for real.
    page.goto(f"{BASE}/admin/packages/packagecostsheet/", wait_until="networkidle")
    row = page.locator("tr", has_text=PKG_CODE).first
    row.locator("input.action-select").check()
    select_admin(page, "select[name=action]", value="approve")
    page.click("button[name=index]")
    page.wait_for_load_state("networkidle")
    sheet.refresh_from_db()
    check("J2 cost sheet approved", sheet.status == "APPROVED", sheet.status)

    page.goto(f"{BASE}/admin/packages/packageversion/", wait_until="networkidle")
    row = page.locator("tr", has_text=PKG_NAME).first
    row.locator("input.action-select").check()
    select_admin(page, "select[name=action]", value="publish_versions")
    page.click("button[name=index]")
    page.wait_for_load_state("networkidle")
    snap(page, vp, "J2 admin pricing", "version published")

    package.refresh_from_db()
    version.refresh_from_db()
    check("J2 version published", version.status == "PUBLISHED", version.status)
    check("J2 package live", package.status == "PUBLISHED"
          and package.current_version_id == version.pk, package.status)
    check("J2 published package is public", package_queryset().filter(
        pk=package.pk).exists())
    return {"package": package, "version": version}


# --------------------------------------------------------------------------
# Customer journeys
# --------------------------------------------------------------------------
def journey_03_search_package(page, vp: str, fixture: dict) -> str:
    page.goto(f"{BASE}/en/packages/?q={PKG_NAME.replace(' ', '+')}", wait_until="networkidle")
    snap(page, vp, "J3 search package", "search results")
    card = page.locator("article.atlas-card", has_text=PKG_NAME).first
    check("J3 package appears in search", card.count() == 1, PKG_NAME)
    card.locator("a").first.click()
    page.wait_for_load_state("networkidle")
    body = page.inner_text("body")
    check("J3 result page is the package", PKG_NAME in body)
    check("J3 itinerary rendered", "Arrive and settle in" in body)
    check("J3 departure offered", DEPARTURE.strftime("%d %b %Y") in body)
    snap(page, vp, "J3 search package", "package detail")
    return page.url


def journey_04_package_booking(page, vp: str, fixture: dict) -> dict:
    customer_login(page)
    page.goto(fixture["package_url"], wait_until="networkidle")
    fill_admin(page, "#contact_name", "Rafi Traveller")
    fill_admin(page, "#contact_email", CUSTOMER[0])
    fill_admin(page, "#coupon_code", "")
    page.click("button:has-text('Book now')")
    page.wait_for_load_state("networkidle")
    snap(page, vp, "J4 package booking", "payment step")

    reference = page.url.rstrip("/").split("/")[-2]
    page.click("button:has-text('Pay in sandbox gateway')")
    page.wait_for_load_state("networkidle")
    snap(page, vp, "J4 package booking", "sandbox gateway")
    page.click("button[value=success]")
    page.wait_for_load_state("networkidle")
    body = page.inner_text("body")
    check("J4 booking confirmed by webhook", "CONFIRMED" in body or "Confirmed" in body, body[:200])
    check("J4 invoice issued", "Invoice" in body)
    snap(page, vp, "J4 package booking", "booking confirmed")

    pdf = page.locator("a:has-text('PDF')").first
    href = pdf.get_attribute("href")
    response = page.context.request.get(f"{BASE}{href}")
    check("J4 invoice PDF downloads", response.status == 200
          and response.headers.get("content-type", "").startswith("application/pdf"),
          f"{response.status} {response.headers.get('content-type')}")
    return {"reference": reference}


def journey_05_hotel_booking(page, vp: str, fixture: dict) -> dict:
    checkout = STAY_IN + timedelta(days=1)
    page.goto(
        f"{BASE}/en/hotels/?q={HOTEL_NAME.replace(' ', '+')}"
        f"&check_in={STAY_IN}&check_out={checkout}&adults=2",
        wait_until="networkidle",
    )
    snap(page, vp, "J5 hotel booking", "hotel search")
    card = page.locator("article.atlas-card", has_text=HOTEL_NAME).first
    check("J5 new hotel is searchable", card.count() == 1, HOTEL_NAME)
    card.locator("a").first.click()
    page.wait_for_load_state("networkidle")
    snap(page, vp, "J5 hotel booking", "hotel detail")

    page.locator("a[href*='/select/']").first.click()
    page.wait_for_load_state("networkidle")
    check("J5 review shows the room", ROOM_NAME in page.inner_text("body"))
    snap(page, vp, "J5 hotel booking", "room review")

    fill_admin(page, "#contact_name", "Rafi Traveller")
    fill_admin(page, "#contact_email", CUSTOMER[0])
    page.click("button:has-text('Hold rooms')")
    page.wait_for_load_state("networkidle")
    reference = page.url.rstrip("/").split("/")[-2]
    snap(page, vp, "J5 hotel booking", "payment step")

    page.click("button:has-text('Pay in sandbox gateway')")
    page.wait_for_load_state("networkidle")
    page.click("button[value=success]")
    page.wait_for_load_state("networkidle")
    body = page.inner_text("body")
    check("J5 hotel booking confirmed", "CONFIRMED" in body, body[:200])
    snap(page, vp, "J5 hotel booking", "booking confirmed")

    fill_admin(page, "#reason", "QA cancellation to exercise the refund ledger")
    page.click("button:has-text('Request cancellation')")
    page.wait_for_load_state("networkidle")
    body = page.inner_text("body")
    check("J5 cancellation recorded", "CANCELLED" in body or "Cancelled" in body, body[:200])
    check("J5 refund queued", "Refund" in body)
    snap(page, vp, "J5 hotel booking", "after cancellation")
    return {"reference": reference}


def journey_06_quote_to_booking(page, vp: str, fixture: dict) -> dict:
    """Customer asks for a custom quote; staff price it; acceptance books it."""
    logout(page)
    login(page, *CUSTOMER)
    page.goto(f"{BASE}/en/quotes/request/", wait_until="networkidle")
    fill_admin(page, "#contact_name", "Rafi Traveller")
    fill_admin(page, "#contact_email", CUSTOMER[0])
    fill_admin(page, "#contact_phone", "+8801700000000")
    fill_admin(page, "#travel_date", (date.today() + timedelta(days=70)).isoformat())
    fill_admin(page, "#return_date", (date.today() + timedelta(days=76)).isoformat())
    fill_admin(page, "#adults", "2")
    fill_admin(page, "#children", "1")
    fill_admin(page, "#budget_amount", "220000")
    fill_admin(page, "#message", "Slow pace, seafood, one beach day.")
    page.click("button:has-text('Send request')")
    page.wait_for_load_state("networkidle")
    check("J6 request acknowledged",
          "received" in page.inner_text("body").lower())
    snap(page, vp, "J6 quote to booking", "request submitted")

    from apps.quotes.models import QuoteRequest

    quote_request = QuoteRequest.objects.filter(contact_email=CUSTOMER[0]).latest("created_at")

    logout(page)
    admin_login(page)
    page.goto(f"{BASE}/admin/quotes/quote/add/", wait_until="networkidle")
    set_fk(page, "#id_request", quote_request.pk)
    fill_admin(page, "#id_version_number", "1")
    fill_admin(page, "#id_currency", "BDT")
    fill_admin(page, "#id_valid_until", (date.today() + timedelta(days=7)).isoformat())
    fill_admin(page, "#id_notes", "Custom six-night lagoon itinerary.")
    add_inline_row(page, "Quote line items")
    prefix = inline_prefix(page, "description")
    fill_admin(page, f"#id_{prefix}-0-description", "Custom 6-night lagoon itinerary for 3")
    fill_admin(page, f"#id_{prefix}-0-quantity", "1")
    fill_admin(page, f"#id_{prefix}-0-unit_price", "180000")
    admin_save(page, expect="was added successfully")
    snap(page, vp, "J6 quote to booking", "proposal priced")

    from apps.quotes.models import Quote

    quote = Quote.objects.filter(request=quote_request).latest("created_at")
    check("J6 quote total computed", quote.total_amount > 0, str(quote.total_amount))

    logout(page)
    login(page, *CUSTOMER)
    page.goto(f"{BASE}/en/quotes/mine/", wait_until="networkidle")
    page.locator(f"a[href*='{quote_request.reference}']").first.click()
    page.wait_for_load_state("networkidle")
    check("J6 proposal visible", f"{quote.total_amount}" in page.inner_text("body"))
    page.click("button:has-text('Accept this quote')")
    page.wait_for_load_state("networkidle")
    check("J6 acceptance opens payment", "/booking/" in page.url and "/pay/" in page.url, page.url)
    snap(page, vp, "J6 quote to booking", "quote accepted into booking")

    reference = page.url.rstrip("/").split("/")[-2]
    page.click("button:has-text('Pay in sandbox gateway')")
    page.wait_for_load_state("networkidle")
    page.click("button[value=success]")
    page.wait_for_load_state("networkidle")
    body = page.inner_text("body")
    check("J6 converted booking confirmed", "CONFIRMED" in body, body[:200])
    check("J6 custom itinerary shown", "Custom itinerary" in body)
    snap(page, vp, "J6 quote to booking", "converted booking confirmed")
    return {"reference": reference, "quote": quote.reference}


def _fresh_qa_agency(vp: str):
    """Give each viewport its own agency so five J7 bookings stay within the
    approved 500,000 credit limit instead of exhausting one shared agency.

    This is QA fixture isolation, not a relaxation: the credit rule still runs
    on every booking, and ``tests/test_agencies.py`` covers limit enforcement.
    """
    from django.contrib.auth import get_user_model
    from django.utils import timezone

    from apps.agencies.models import Agency, AgencyMembership
    from apps.destinations.models import Country

    user = get_user_model().objects.get(email=AGENCY[0])
    AgencyMembership.objects.filter(user=user, is_active=True).update(is_active=False)
    suffix = uuid.uuid4().hex[:6].upper()
    agency = Agency.objects.create(
        name=f"QA Agency {vp} {suffix}", code=f"QA{suffix}",
        status="ACTIVE", tier="GOLD", billing_mode="RESELLER",
        commission_pct=Decimal("8.00"), currency="BDT",
        credit_limit=Decimal("500000.00"),
        contact_name="Agency Desk", contact_email=AGENCY[0],
        contact_phone="+8801800000000", city="Dhaka",
        country=Country.objects.get(iso2="BD"),
        owner=user, approved_at=timezone.now(),
    )
    AgencyMembership.objects.create(
        agency=agency, user=user, role="AGENCY_OWNER", can_view_financials=True,
    )
    return agency


def journey_07_agency_b2b(page, vp: str, fixture: dict) -> dict:
    from apps.agencies.models import AgencyMembership
    from apps.bookings.models import Booking
    from apps.packages.services import price_party

    _fresh_qa_agency(vp)
    logout(page)
    login(page, *AGENCY)
    page.goto(fixture["package_url"], wait_until="networkidle")
    body = page.inner_text("body")
    membership = AgencyMembership.objects.select_related("agency").get(
        user__email=AGENCY[0], is_active=True)
    expected = price_party(
        fixture["version"], departure=fixture["departure"], parties=1,
        adults=fixture["version"].party_adults, children=fixture["version"].party_children,
        segment="B2B", agency=membership.agency,
    )
    shown = f"{expected['unit_price']:,.2f}"
    check("J7 B2B price shown to agency", shown in body, f"{shown} not in price block")
    snap(page, vp, "J7 agency B2B", "package price for agency")

    fill_admin(page, "#contact_name", "Agency Desk")
    fill_admin(page, "#contact_email", AGENCY[0])
    page.click("button:has-text('Book now')")
    page.wait_for_load_state("networkidle")
    reference = page.url.rstrip("/").split("/")[-2]
    page.click("button:has-text('Pay in sandbox gateway')")
    page.wait_for_load_state("networkidle")
    page.click("button[value=success]")
    page.wait_for_load_state("networkidle")
    snap(page, vp, "J7 agency B2B", "agency booking confirmed")

    booking = Booking.objects.get(reference=reference)
    check("J7 booking belongs to the agency", booking.agency_id == membership.agency_id,
          f"agency_id={booking.agency_id}")
    check("J7 B2B total charged", booking.total_amount == expected["total_amount"],
          f"{booking.total_amount} vs {expected['total_amount']}")
    check("J7 B2B is below B2C", booking.total_amount < price_party(
        fixture["version"], departure=fixture["departure"], parties=1,
        adults=fixture["version"].party_adults, children=fixture["version"].party_children,
        segment="B2C")["total_amount"])

    page.goto(f"{BASE}/en/agency/", wait_until="networkidle")
    check("J7 agency dashboard lists booking", reference in page.inner_text("body"))
    snap(page, vp, "J7 agency B2B", "agency dashboard")
    return {"reference": reference, "b2b_total": str(booking.total_amount)}


def journey_08_admin_verification(page, vp: str, refs: dict) -> None:
    logout(page)
    admin_login(page)

    from apps.bookings.models import Booking
    from apps.finance.models import FinancialDocument  # noqa: F401 (existence check)
    from apps.payments.models import Payment, Refund

    package_booking = Booking.objects.get(reference=refs["package"])
    hotel_booking = Booking.objects.get(reference=refs["hotel"])
    quote_booking = Booking.objects.get(reference=refs["quote"])
    agency_booking = Booking.objects.get(reference=refs["agency"])

    page.goto(f"{BASE}/admin/bookings/booking/", wait_until="networkidle")
    listing = page.inner_text("body")
    for reference in refs.values():
        check(f"J8 admin booking list has {reference}", reference in listing)
    snap(page, vp, "J8 admin verification", "bookings list")

    page.goto(f"{BASE}/admin/bookings/booking/{package_booking.pk}/change/",
              wait_until="networkidle")
    snap(page, vp, "J8 admin verification", "booking record")

    page.goto(f"{BASE}/admin/payments/payment/", wait_until="networkidle")
    payments = page.inner_text("body")
    check("J8 payments recorded",
          Payment.objects.filter(booking__reference__in=refs.values()).count() >= 4,
          str(Payment.objects.filter(booking__reference__in=refs.values()).count()))
    snap(page, vp, "J8 admin verification", "payments list")

    page.goto(f"{BASE}/admin/payments/refund/", wait_until="networkidle")
    refunds = page.inner_text("body")
    refund_exists = Refund.objects.filter(booking=hotel_booking).exists()
    check("J8 refund ledger row exists", refund_exists)
    check("J8 refund visible in admin", "Refund" in refunds or str(
        hotel_booking.reference) in refunds)
    snap(page, vp, "J8 admin verification", "refunds list")

    page.goto(f"{BASE}/admin/inventory/roomreservation/", wait_until="networkidle")
    reservations = page.inner_text("body")
    check("J8 inventory reservations recorded",
          hotel_booking.rooms.exists() and "Room reservation" in reservations)
    snap(page, vp, "J8 admin verification", "inventory reservations")

    page.goto(f"{BASE}/admin/finance/financialdocument/", wait_until="networkidle")
    documents = page.inner_text("body")
    check("J8 invoice on record", package_booking.documents.filter(
        document_type="INVOICE").exists())
    check("J8 credit note on record", hotel_booking.documents.filter(
        document_type="CREDIT_NOTE").exists())
    check("J8 document numbers in admin", package_booking.documents.first().number in documents)
    snap(page, vp, "J8 admin verification", "financial documents")

    check("J8 agency booking shows agency", agency_booking.agency_id is not None)
    check("J8 quote booking is custom", quote_booking.is_custom and quote_booking.quote_id)
    check("J8 hotel booking cancelled with refund",
          hotel_booking.status == "CANCELLED" and hotel_booking.refunds.exists(),
          hotel_booking.status)


# --------------------------------------------------------------------------
# Runner
# --------------------------------------------------------------------------
def record(journey: str, viewport: str, status: str, detail: str = "", **extra) -> None:
    entry = {"journey": journey, "viewport": viewport, "status": status, "detail": detail,
             "at": datetime.now().isoformat(timespec="seconds")}
    entry.update(extra)
    report["journeys"].append(entry)


def run_journey(page, vp: str, name: str, fn, *args, **kwargs):
    try:
        result = fn(page, vp, *args, **kwargs)
    except Exception as exc:  # noqa: BLE001 - recorded, then the viewport stops
        OUT.mkdir(parents=True, exist_ok=True)
        failure_png = OUT / f"{vp}__FAILED__{slug(name)}.png"
        try:
            page.screenshot(path=str(failure_png), full_page=False)
        except Exception:  # noqa: BLE001 - screenshot is best effort
            failure_png = None
        detail = f"{type(exc).__name__}: {exc}"
        report["failures"].append({
            "kind": "journey", "journey": name, "viewport": vp, "detail": detail,
            "url": page.url, "screenshot": str(failure_png) if failure_png else None,
            "traceback": traceback.format_exc(limit=6),
        })
        record(name, vp, "FAILED", detail)
        raise JourneyFailed(name) from exc
    record(name, vp, "PASSED", "", result=result if isinstance(result, dict) else None)
    return result


def main() -> int:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
        )
        console_errors: list[str] = []

        # --- authoring, once, at desktop size ------------------------------
        context = browser.new_context(viewport=VIEWPORTS["desktop-1440"])
        page = context.new_page()
        page.set_default_timeout(20_000)
        page.on("console", lambda msg: console_errors.append(f"{msg.type}: {msg.text}")
                if msg.type == "error" else None)
        try:
            fixture = run_journey(page, "desktop-1440", "J1 admin creates property",
                                  journey_01_admin_creates_property)
            fixture.update(run_journey(page, "desktop-1440",
                                       "J2 admin creates and publishes package",
                                       journey_02_admin_creates_package, fixture))
            fixture["departure"] = fixture["version"].departures.first()
        except JourneyFailed:
            context.close()
            browser.close()
            report["aborted"] = "authoring journeys failed; dependent journeys not run"
            (OUT / "browser-qa-report.json").write_text(json.dumps(report, indent=2, default=str))
            print("ABORTED:", json.dumps(report["failures"], indent=2))
            return 1
        fixture["package_url"] = f"{BASE}{fixture['package'].get_absolute_url()}"
        context.close()

        # --- everything else, at every viewport ---------------------------
        for label, size in VIEWPORTS.items():
            print(f"=== {label} {size['width']}×{size['height']} ===", flush=True)
            context = browser.new_context(viewport=size, device_scale_factor=1)
            page = context.new_page()
            page.set_default_timeout(20_000)
            page.on("console", lambda msg, lbl=label: console_errors.append(
                f"{lbl} {msg.type}: {msg.text}") if msg.type == "error" else None)
            try:
                run_journey(page, label, "J3 customer searches package",
                            journey_03_search_package, fixture)
                refs = {}
                refs["package"] = run_journey(page, label, "J4 package booking",
                                              journey_04_package_booking,
                                              fixture)["reference"]
                refs["hotel"] = run_journey(page, label, "J5 hotel booking",
                                            journey_05_hotel_booking, fixture)["reference"]
                refs["quote"] = run_journey(page, label, "J6 quote to booking",
                                            journey_06_quote_to_booking,
                                            fixture)["reference"]
                refs["agency"] = run_journey(page, label, "J7 agency B2B booking",
                                             journey_07_agency_b2b,
                                             fixture)["reference"]
                run_journey(page, label, "J8 admin verification",
                            journey_08_admin_verification, refs)
            except JourneyFailed:
                print(f"  viewport {label} stopped after a failure", flush=True)
            finally:
                context.close()

        browser.close()

    report["finished_at"] = datetime.now().isoformat(timespec="seconds")
    report["console_errors"] = console_errors[:40]
    report["summary"] = {
        "journeys_run": len(report["journeys"]),
        "passed": sum(1 for j in report["journeys"] if j["status"] == "PASSED"),
        "failed": sum(1 for j in report["journeys"] if j["status"] == "FAILED"),
        "screens": len(report["screens"]),
        "max_overflow_px": max((s["overflow_px"] for s in report["screens"]), default=0),
        "checks": len(report["checks"]),
        "checks_failed": sum(1 for c in report["checks"] if not c["ok"]),
        "failures": len(report["failures"]),
    }
    (OUT / "browser-qa-report.json").write_text(json.dumps(report, indent=2, default=str))
    print(json.dumps(report["summary"], indent=2))
    return 0 if report["summary"]["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
