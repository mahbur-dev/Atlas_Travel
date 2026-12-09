"""Phase 03D-B: hero/primary image alt-text fields and rendering."""
from __future__ import annotations

import io

import pytest
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from PIL import Image

from apps.destinations.admin import AttractionInline, DestinationAdmin
from apps.destinations.models import Attraction, Destination
from apps.packages.admin import PackageAdmin
from apps.packages.models import Package, PackageStatus

pytestmark = pytest.mark.django_db


def _image_bytes(fmt: str = "PNG", size: tuple[int, int] = (8, 8)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, "white").save(buffer, format=fmt)
    return buffer.getvalue()


def test_destination_alt_fields_blank_by_default(country):
    destination = Destination.objects.create(name="Alt Test", slug="alt-test", country=country)
    assert destination.hero_image_alt == ""
    assert destination.hero_image_alt_bn == ""
    assert destination.display_hero_alt == ""


def test_attraction_alt_fields_blank_by_default(country):
    destination = Destination.objects.create(name="Alt Test 2", slug="alt-test-2", country=country)
    attraction = Attraction.objects.create(name="Rock", slug="rock", destination=destination)
    assert attraction.image_alt == ""
    assert attraction.image_alt_bn == ""
    assert attraction.display_image_alt == ""


def test_package_alt_fields_blank_by_default(destination, hotel, room_type, price_book):
    from tests.conftest import _build_package

    package = _build_package(destination, hotel, room_type, price_book,
                            slug="alt-pkg", code="ALT-1", published=False)
    assert package.hero_image_alt == ""
    assert package.hero_image_alt_bn == ""
    assert package.display_hero_alt == ""


def test_destination_admin_exposes_alt_fields():
    content_fields = DestinationAdmin.fieldsets[1][1]["fields"]
    assert "hero_image_alt" in content_fields
    assert "hero_image_alt_bn" in content_fields
    assert "image_alt" in AttractionInline.fields
    assert "image_alt_bn" in AttractionInline.fields


def test_package_admin_exposes_alt_fields():
    identity_fields = PackageAdmin.fieldsets[0][1]["fields"]
    assert "hero_image_alt" in identity_fields
    assert "hero_image_alt_bn" in identity_fields


def test_destination_detail_renders_populated_alt(client, country):
    destination = Destination.objects.create(
        name="Alt Beach", slug="alt-beach", country=country,
        hero_image="destinations/alt.png", hero_image_alt="A sunny beach",
    )
    response = client.get(f"/en/destinations/{destination.slug}/")
    html = response.content.decode()
    assert 'alt="A sunny beach"' in html


def test_destination_detail_renders_empty_alt(client, country):
    destination = Destination.objects.create(
        name="Empty Alt Beach", slug="empty-alt-beach", country=country,
        hero_image="destinations/empty.png",
    )
    response = client.get(f"/en/destinations/{destination.slug}/")
    html = response.content.decode()
    assert 'alt=""' in html


def test_attraction_renders_populated_alt(client, country):
    destination = Destination.objects.create(name="Attr Host", slug="attr-host", country=country)
    Attraction.objects.create(
        name="Waterfall", slug="waterfall", destination=destination,
        image="attractions/wf.png", image_alt="A tall waterfall",
    )
    destination.hero_image = "destinations/h.png"
    destination.save(update_fields=["hero_image"])
    response = client.get(f"/en/destinations/{destination.slug}/")
    html = response.content.decode()
    assert 'alt="A tall waterfall"' in html


def test_attraction_renders_empty_alt(client, country):
    destination = Destination.objects.create(name="Attr Host 2", slug="attr-host-2", country=country)
    Attraction.objects.create(
        name="Cave", slug="cave", destination=destination,
        image="attractions/cave.png",
    )
    response = client.get(f"/en/destinations/{destination.slug}/")
    html = response.content.decode()
    assert 'alt=""' in html


def test_package_list_renders_populated_alt(client, destination, hotel, room_type, price_book):
    from tests.conftest import _build_package

    package = _build_package(destination, hotel, room_type, price_book,
                            slug="alt-pkg-list", code="ALT-L", published=False)
    package.hero_image = "packages/alt.png"
    package.hero_image_alt = "Package hero alt"
    package.save(update_fields=["hero_image", "hero_image_alt"])
    package.versions.order_by("-version_number").first().publish(None)
    response = client.get("/en/packages/")
    html = response.content.decode()
    assert 'alt="Package hero alt"' in html


def test_package_list_renders_empty_alt(client, destination, hotel, room_type, price_book):
    from tests.conftest import _build_package

    package = _build_package(destination, hotel, room_type, price_book,
                            slug="empty-alt-pkg", code="ALT-E", published=False)
    package.hero_image = "packages/empty.png"
    package.save(update_fields=["hero_image"])
    package.versions.order_by("-version_number").first().publish(None)
    response = client.get("/en/packages/")
    html = response.content.decode()
    assert 'alt=""' in html


def test_destination_admin_change_page_renders_alt_inputs(client, country, settings):
    settings.ATLAS = {**settings.ATLAS, "MFA_ENFORCED": False}
    from django.contrib.auth import get_user_model

    User = get_user_model()
    admin_user = User.objects.create_superuser(email="admin2@test.local", password="TestPass!2026")
    client.force_login(admin_user)
    destination = Destination.objects.create(name="Admin Alt", slug="admin-alt", country=country)
    from django.urls import reverse

    response = client.get(reverse("admin:destinations_destination_change", args=[destination.pk]))
    html = response.content.decode()
    assert response.status_code == 200
    assert "hero_image_alt" in html


def test_attraction_admin_inline_renders_alt_inputs(client, country, settings):
    settings.ATLAS = {**settings.ATLAS, "MFA_ENFORCED": False}
    from django.contrib.auth import get_user_model
    from django.urls import reverse

    User = get_user_model()
    admin_user = User.objects.create_superuser(email="admin3@test.local", password="TestPass!2026")
    client.force_login(admin_user)
    destination = Destination.objects.create(name="Inline Alt", slug="inline-alt", country=country)
    response = client.get(reverse("admin:destinations_destination_change", args=[destination.pk]))
    html = response.content.decode()
    assert response.status_code == 200
    assert "image_alt" in html


def test_package_admin_change_page_renders_alt_inputs(client, destination, hotel, room_type, price_book, settings):
    settings.ATLAS = {**settings.ATLAS, "MFA_ENFORCED": False}
    from tests.conftest import _build_package
    from django.contrib.auth import get_user_model
    from django.urls import reverse

    User = get_user_model()
    admin_user = User.objects.create_superuser(email="admin4@test.local", password="TestPass!2026")
    client.force_login(admin_user)
    package = _build_package(destination, hotel, room_type, price_book,
                            slug="admin-pkg", code="ADM-1", published=False)
    response = client.get(reverse("admin:packages_package_change", args=[package.pk]))
    html = response.content.decode()
    assert response.status_code == 200
    assert "hero_image_alt" in html


def test_upload_validation_still_works():
    from apps.destinations.forms import DestinationAdminForm

    bad = SimpleUploadedFile("bad.png", b"not an image", content_type="image/png")
    form = DestinationAdminForm(data={}, files={"hero_image": bad})
    # Trigger validation
    assert not form.is_valid()
    assert "hero_image" in form.errors


def test_existing_records_without_alt_keep_images(client, country):
    destination = Destination.objects.create(
        name="Legacy", slug="legacy", country=country, hero_image="destinations/legacy.png",
    )
    response = client.get(f"/en/destinations/{destination.slug}/")
    html = response.content.decode()
    assert "destinations/legacy.png" in html
    assert 'alt=""' in html
