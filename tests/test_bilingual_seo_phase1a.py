"""Focused tests for Phase 1A bilingual SEO fields."""
from __future__ import annotations

import pytest
from django.test import Client, override_settings
from django.utils import translation

from apps.packages.models import PackageStatus

SITE = "https://atlas.example"


@pytest.fixture
def seo_client():
    return Client()


@override_settings(ATLAS_SITE_URL=SITE)
def test_destination_english_metadata(seo_client, destination):
    destination.meta_title = "Destination EN title"
    destination.meta_description = "Destination EN description"
    destination.save(update_fields=["meta_title", "meta_description", "updated_at"])

    response = seo_client.get(f"/en/destinations/{destination.slug}/")
    html = response.content.decode()
    assert "Destination EN title" in html
    assert "Destination EN description" in html


@override_settings(ATLAS_SITE_URL=SITE)
def test_destination_bangla_metadata(seo_client, destination):
    destination.meta_title_bn = "বাংলা শিরোনাম"
    destination.meta_description_bn = "বাংলা বিবরণ"
    destination.save(update_fields=["meta_title_bn", "meta_description_bn", "updated_at"])

    with translation.override("bn"):
        response = seo_client.get(f"/bn/destinations/{destination.slug}/")
    html = response.content.decode()
    assert "বাংলা শিরোনাম" in html
    assert "বাংলা বিবরণ" in html


@override_settings(ATLAS_SITE_URL=SITE)
def test_destination_bangla_metadata_fallback(seo_client, destination):
    response = seo_client.get(f"/bn/destinations/{destination.slug}/")
    html = response.content.decode()
    assert destination.display_name in html


def test_destination_admin_missing_seo_filter(seo_client, destination, settings):
    settings.ATLAS = {**settings.ATLAS, "MFA_ENFORCED": False}
    from django.contrib.auth import get_user_model

    admin_user = get_user_model().objects.create_superuser(
        email="seo-admin@test.local", password="TestPass!2026"
    )
    seo_client.force_login(admin_user)
    response = seo_client.get("/admin/destinations/destination/?seo=missing_title")
    assert response.status_code == 200


@override_settings(ATLAS_SITE_URL=SITE)
def test_package_english_and_bangla_metadata(seo_client, draft_package):
    draft_package.meta_title = "Package EN title"
    draft_package.meta_description = "Package EN description"
    draft_package.meta_title_bn = "প্যাকেজ শিরোনাম"
    draft_package.meta_description_bn = "প্যাকেজ বিবরণ"
    draft_package.is_sample = True
    draft_package.save()

    response = seo_client.get(f"/en/packages/{draft_package.slug}/")
    html = response.content.decode()
    assert "Package EN title" in html
    assert "Package EN description" in html

    with translation.override("bn"):
        response = seo_client.get(f"/bn/packages/{draft_package.slug}/")
    html = response.content.decode()
    assert "প্যাকেজ শিরোনাম" in html
    assert "প্যাকেজ বিবরণ" in html


@override_settings(ATLAS_SITE_URL=SITE)
def test_package_bangla_metadata_fallback(seo_client, draft_package):
    draft_package.is_sample = True
    draft_package.save(update_fields=["is_sample", "updated_at"])

    with translation.override("bn"):
        response = seo_client.get(f"/bn/packages/{draft_package.slug}/")
    html = response.content.decode()
    assert draft_package.display_name in html


def test_package_seo_fields_are_immutable(package):
    from django.core.exceptions import ValidationError

    package.meta_title_bn = "Should not save"
    with pytest.raises(ValidationError):
        package.save()


def test_package_seo_fields_in_content_fields():
    from apps.packages.immutability import PACKAGE_CONTENT_FIELDS

    assert "meta_title_bn" in PACKAGE_CONTENT_FIELDS
    assert "meta_description_bn" in PACKAGE_CONTENT_FIELDS


def test_package_admin_missing_seo_filter(db, seo_client, settings):
    settings.ATLAS = {**settings.ATLAS, "MFA_ENFORCED": False}
    from django.contrib.auth import get_user_model

    admin_user = get_user_model().objects.create_superuser(
        email="seo-package-admin@test.local", password="TestPass!2026"
    )
    seo_client.force_login(admin_user)
    response = seo_client.get("/admin/packages/package/?seo=missing_title")
    assert response.status_code == 200


@override_settings(ATLAS_SITE_URL=SITE)
def test_hotel_english_and_bangla_metadata(seo_client, hotel):
    hotel.meta_title = "Hotel EN title"
    hotel.meta_description = "Hotel EN description"
    hotel.meta_title_bn = "হোটেল শিরোনাম"
    hotel.meta_description_bn = "হোটেল বিবরণ"
    hotel.save()

    response = seo_client.get(f"/en/hotels/{hotel.slug}/")
    html = response.content.decode()
    assert "Hotel EN title" in html
    assert "Hotel EN description" in html

    with translation.override("bn"):
        response = seo_client.get(f"/bn/hotels/{hotel.slug}/")
    html = response.content.decode()
    assert "হোটেল শিরোনাম" in html
    assert "হোটেল বিবরণ" in html


@override_settings(ATLAS_SITE_URL=SITE)
def test_hotel_metadata_fallback(seo_client, hotel):
    with translation.override("bn"):
        response = seo_client.get(f"/bn/hotels/{hotel.slug}/")
    html = response.content.decode()
    assert hotel.display_name in html


def test_hotel_image_alt_text_behavior(hotel):
    from apps.hotels.models import HotelImage
    from django.utils import translation

    image = HotelImage(hotel=hotel, alt_text="Hotel image", alt_text_bn="হোটেল ছবি")
    with translation.override("en"):
        assert image.display_alt == "Hotel image"
    with translation.override("bn"):
        assert image.display_alt == "হোটেল ছবি"


def test_hotel_image_alt_text_fallback(hotel):
    from apps.hotels.models import HotelImage

    image = HotelImage(hotel=hotel, caption="Lobby")
    assert image.display_alt == "Lobby"


def test_hotel_admin_missing_seo_filter(db, seo_client, settings):
    settings.ATLAS = {**settings.ATLAS, "MFA_ENFORCED": False}
    from django.contrib.auth import get_user_model

    admin_user = get_user_model().objects.create_superuser(
        email="seo-hotel-admin@test.local", password="TestPass!2026"
    )
    seo_client.force_login(admin_user)
    response = seo_client.get("/admin/hotels/hotel/?seo=missing_title")
    assert response.status_code == 200


@override_settings(ATLAS_SITE_URL=SITE)
def test_destination_preview_english_metadata(seo_client, destination, settings):
    settings.ATLAS = {**settings.ATLAS, "MFA_ENFORCED": False}
    from django.contrib.auth import get_user_model

    admin_user = get_user_model().objects.create_superuser(
        email="preview-admin@test.local", password="TestPass!2026"
    )
    destination.meta_title = "Preview EN title"
    destination.meta_description = "Preview EN description"
    destination.save(update_fields=["meta_title", "meta_description", "updated_at"])
    seo_client.force_login(admin_user)

    response = seo_client.get(f"/en/destinations/preview/{destination.public_id}/")
    html = response.content.decode()
    assert response.status_code == 200
    assert "Preview EN title" in html
    assert "Preview EN description" in html
    assert 'content="noindex,nofollow"' in html


@override_settings(ATLAS_SITE_URL=SITE)
def test_destination_preview_bangla_metadata(seo_client, destination, settings):
    settings.ATLAS = {**settings.ATLAS, "MFA_ENFORCED": False}
    from django.contrib.auth import get_user_model

    admin_user = get_user_model().objects.create_superuser(
        email="preview-bn-admin@test.local", password="TestPass!2026"
    )
    destination.meta_title_bn = "প্রিভিউ শিরোনাম"
    destination.meta_description_bn = "প্রিভিউ বিবরণ"
    destination.save(update_fields=["meta_title_bn", "meta_description_bn", "updated_at"])
    seo_client.force_login(admin_user)

    with translation.override("bn"):
        response = seo_client.get(f"/bn/destinations/preview/{destination.public_id}/")
    html = response.content.decode()
    assert response.status_code == 200
    assert "প্রিভিউ শিরোনাম" in html
    assert "প্রিভিউ বিবরণ" in html
    assert 'content="noindex,nofollow"' in html


@override_settings(ATLAS_SITE_URL=SITE)
def test_destination_preview_bangla_fallback(seo_client, destination, settings):
    settings.ATLAS = {**settings.ATLAS, "MFA_ENFORCED": False}
    from django.contrib.auth import get_user_model

    admin_user = get_user_model().objects.create_superuser(
        email="preview-fallback-admin@test.local", password="TestPass!2026"
    )
    seo_client.force_login(admin_user)

    with translation.override("bn"):
        response = seo_client.get(f"/bn/destinations/preview/{destination.public_id}/")
    html = response.content.decode()
    assert response.status_code == 200
    assert response.context["seo_title"] == destination.display_name
    assert 'content="noindex,nofollow"' in html


def test_hotel_gallery_alt_text_template(hotel, seo_client):
    from io import BytesIO

    from PIL import Image
    from django.core.files.uploadedfile import SimpleUploadedFile

    from apps.hotels.models import HotelImage

    image_buffer = BytesIO()
    Image.new("RGB", (2, 2), "white").save(image_buffer, format="PNG")
    image_buffer.seek(0)
    upload = SimpleUploadedFile(
        "gallery.png", image_buffer.read(), content_type="image/png"
    )
    HotelImage.objects.create(
        hotel=hotel, image=upload, alt_text="Gallery English alt",
        alt_text_bn="গ্যালারি বাংলা অল্ট",
    )

    response = seo_client.get(f"/en/hotels/{hotel.slug}/")
    html = response.content.decode()
    assert 'alt="Gallery English alt"' in html

    with translation.override("bn"):
        response = seo_client.get(f"/bn/hotels/{hotel.slug}/")
    html = response.content.decode()
    assert 'alt="গ্যালারি বাংলা অল্ট"' in html


def test_hotel_gallery_alt_text_template_fallback(hotel, seo_client):
    from io import BytesIO

    from PIL import Image
    from django.core.files.uploadedfile import SimpleUploadedFile

    from apps.hotels.models import HotelImage

    image_buffer = BytesIO()
    Image.new("RGB", (2, 2), "white").save(image_buffer, format="PNG")
    image_buffer.seek(0)
    upload = SimpleUploadedFile(
        "gallery-fallback.png", image_buffer.read(), content_type="image/png"
    )
    HotelImage.objects.create(
        hotel=hotel, image=upload, alt_text="Fallback English alt",
        alt_text_bn="",
    )

    with translation.override("bn"):
        response = seo_client.get(f"/bn/hotels/{hotel.slug}/")
    html = response.content.decode()
    assert 'alt="Fallback English alt"' in html
