"""Focused tests for Phase 1B bilingual SEO fields for activities and experiences."""
from __future__ import annotations

import pytest
from decimal import Decimal
from io import BytesIO

from PIL import Image
from django.test import Client, override_settings
from django.utils import translation

from apps.experiences.models import Activity, ActivitySellingMode
from django.core.files.uploadedfile import SimpleUploadedFile

SITE = "https://atlas.example"


@pytest.fixture
def seo_client():
    return Client()


def _activity(destination, *, slug, selling_mode=ActivitySellingMode.DIRECT, **kwargs):
    return Activity.objects.create(
        name=kwargs.pop("name", "Sunset Walk"),
        slug=slug,
        destination=destination,
        description=kwargs.pop("description", "An evening walk."),
        price_per_person=kwargs.pop("price_per_person", Decimal("1200.00")),
        is_active=kwargs.pop("is_active", True),
        selling_mode=selling_mode,
        **kwargs,
    )


@override_settings(ATLAS_SITE_URL=SITE)
def test_activity_english_metadata(seo_client, destination):
    activity = _activity(
        destination, slug="activity-en", meta_title="Activity EN title",
        meta_description="Activity EN description",
    )
    response = seo_client.get(activity.get_absolute_url())
    html = response.content.decode()
    assert "Activity EN title" in html
    assert "Activity EN description" in html


@override_settings(ATLAS_SITE_URL=SITE)
def test_activity_bangla_metadata(seo_client, destination):
    activity = _activity(
        destination, slug="activity-bn", name_bn="সানসেট হাঁটা",
        meta_title_bn="কার্যক্রম শিরোনাম", meta_description_bn="কার্যক্রম বিবরণ",
    )
    with translation.override("bn"):
        response = seo_client.get(activity.get_absolute_url())
    html = response.content.decode()
    assert "কার্যক্রম শিরোনাম" in html
    assert "কার্যক্রম বিবরণ" in html


@override_settings(ATLAS_SITE_URL=SITE)
def test_activity_bangla_metadata_fallback(seo_client, destination):
    activity = _activity(destination, slug="activity-fallback")
    with translation.override("bn"):
        response = seo_client.get(activity.get_absolute_url())
    html = response.content.decode()
    assert activity.display_name in html


@override_settings(ATLAS_SITE_URL=SITE)
def test_experience_english_and_bangla_metadata(seo_client, destination):
    activity = _activity(
        destination, slug="experience-seo", name="Night Market Tour",
        selling_mode=ActivitySellingMode.SESSION,
        meta_title="Experience EN title", meta_description="Experience EN description",
        meta_title_bn="অভিজ্ঞতা শিরোনাম", meta_description_bn="অভিজ্ঞতা বিবরণ",
    )
    response = seo_client.get(activity.get_absolute_url())
    html = response.content.decode()
    assert "Experience EN title" in html
    assert "Experience EN description" in html

    with translation.override("bn"):
        response = seo_client.get(activity.get_absolute_url())
    html = response.content.decode()
    assert "অভিজ্ঞতা শিরোনাম" in html
    assert "অভিজ্ঞতা বিবরণ" in html


def test_activity_admin_missing_seo_filter(db, seo_client, settings, destination):
    settings.ATLAS = {**settings.ATLAS, "MFA_ENFORCED": False}
    from django.contrib.auth import get_user_model

    admin_user = get_user_model().objects.create_superuser(
        email="activity-admin@test.local", password="TestPass!2026"
    )
    seo_client.force_login(admin_user)
    response = seo_client.get("/admin/experiences/activity/?seo=missing_title")
    assert response.status_code == 200


def _upload_image():
    buffer = BytesIO()
    Image.new("RGB", (2, 2), "white").save(buffer, format="PNG")
    buffer.seek(0)
    return SimpleUploadedFile("activity.png", buffer.read(), content_type="image/png")


@override_settings(ATLAS_SITE_URL=SITE)
def test_activity_gallery_alt_text_template(seo_client, destination):
    activity = _activity(
        destination, slug="activity-alt", image=_upload_image(),
        image_alt="Activity English alt", image_alt_bn="কার্যক্রম বাংলা অল্ট",
    )
    response = seo_client.get(activity.get_absolute_url())
    html = response.content.decode()
    assert 'alt="Activity English alt"' in html

    with translation.override("bn"):
        response = seo_client.get(activity.get_absolute_url())
    html = response.content.decode()
    assert 'alt="কার্যক্রম বাংলা অল্ট"' in html


@override_settings(ATLAS_SITE_URL=SITE)
def test_activity_image_alt_text_fallback(seo_client, destination):
    activity = _activity(
        destination, slug="activity-alt-fallback", image=_upload_image(),
        image_alt="Fallback English alt", image_alt_bn="",
    )
    with translation.override("bn"):
        response = seo_client.get(activity.get_absolute_url())
    html = response.content.decode()
    assert 'alt="Fallback English alt"' in html


@override_settings(ATLAS_SITE_URL=SITE)
def test_activity_sitemap_inclusion(seo_client, destination):
    active = _activity(destination, slug="sitemap-active")
    inactive = _activity(destination, slug="sitemap-inactive", is_active=False)

    response = seo_client.get("/sitemap.xml")
    xml = response.content.decode()
    assert f"/experiences/activities/{active.slug}/" in xml
    assert f"/experiences/activities/{inactive.slug}/" not in xml


@override_settings(ATLAS_SITE_URL=SITE)
def test_activity_canonical_and_hreflang(seo_client, destination):
    activity = _activity(destination, slug="hreflang-activity")
    response = seo_client.get(activity.get_absolute_url())
    html = response.content.decode()
    assert f'hreflang="en" href="{SITE}/en/experiences/activities/{activity.slug}/"' in html
    assert f'hreflang="bn" href="{SITE}/bn/experiences/activities/{activity.slug}/"' in html
    assert f'hreflang="x-default" href="{SITE}/en/experiences/activities/{activity.slug}/"' in html


@override_settings(ATLAS_SITE_URL=SITE)
def test_activity_get_absolute_url_direct(destination):
    activity = _activity(destination, slug="gaa-direct")
    assert activity.get_absolute_url() == f"/en/experiences/activities/{activity.slug}/"


@override_settings(ATLAS_SITE_URL=SITE)
def test_experience_get_absolute_url_session(destination):
    activity = _activity(
        destination, slug="gaa-session", selling_mode=ActivitySellingMode.SESSION
    )
    assert activity.get_absolute_url() == f"/en/experiences/experiences/{activity.slug}/"


@override_settings(ATLAS_SITE_URL=SITE)
def test_direct_activity_sitemap_route(seo_client, destination):
    active = _activity(destination, slug="sitemap-direct")
    response = seo_client.get("/sitemap.xml")
    xml = response.content.decode()
    assert f"/experiences/activities/{active.slug}/" in xml
    assert f"/experiences/experiences/{active.slug}/" not in xml


@override_settings(ATLAS_SITE_URL=SITE)
def test_session_activity_sitemap_route(seo_client, destination):
    active = _activity(
        destination, slug="sitemap-session", selling_mode=ActivitySellingMode.SESSION
    )
    response = seo_client.get("/sitemap.xml")
    xml = response.content.decode()
    assert f"/experiences/experiences/{active.slug}/" in xml
    assert f"/experiences/activities/{active.slug}/" not in xml


@override_settings(ATLAS_SITE_URL=SITE)
def test_wrong_route_access_returns_404(seo_client, destination):
    direct = _activity(destination, slug="wrong-direct")
    session = _activity(
        destination, slug="wrong-session", selling_mode=ActivitySellingMode.SESSION
    )
    assert seo_client.get(f"/en/experiences/experiences/{direct.slug}/").status_code == 404
    assert seo_client.get(f"/en/experiences/activities/{session.slug}/").status_code == 404


@override_settings(ATLAS_SITE_URL=SITE)
def test_inactive_activity_returns_404_both_routes(seo_client, destination):
    direct = _activity(destination, slug="inactive-direct", is_active=False)
    session = _activity(
        destination, slug="inactive-session", is_active=False,
        selling_mode=ActivitySellingMode.SESSION,
    )
    assert seo_client.get(f"/en/experiences/activities/{direct.slug}/").status_code == 404
    assert seo_client.get(f"/en/experiences/experiences/{session.slug}/").status_code == 404


@override_settings(ATLAS_SITE_URL=SITE)
def test_experience_canonical_and_hreflang(seo_client, destination):
    activity = _activity(
        destination, slug="hreflang-experience", selling_mode=ActivitySellingMode.SESSION
    )
    response = seo_client.get(activity.get_absolute_url())
    html = response.content.decode()
    assert f'hreflang="en" href="{SITE}/en/experiences/experiences/{activity.slug}/"' in html
    assert f'hreflang="bn" href="{SITE}/bn/experiences/experiences/{activity.slug}/"' in html
    assert f'hreflang="x-default" href="{SITE}/en/experiences/experiences/{activity.slug}/"' in html


@override_settings(ATLAS_SITE_URL=SITE)
def test_activity_english_h1_and_breadcrumb(seo_client, destination):
    activity = _activity(destination, slug="en-h1", name="English H1 Name")
    response = seo_client.get(activity.get_absolute_url())
    html = response.content.decode()
    assert f"<h1>{activity.display_name}</h1>" in html
    assert f">{activity.display_name}</li>" in html


@override_settings(ATLAS_SITE_URL=SITE)
def test_activity_bangla_h1_and_breadcrumb(seo_client, destination):
    activity = _activity(
        destination, slug="bn-h1", name="English H1 Name", name_bn="বাংলা শিরোনাম"
    )
    with translation.override("bn"):
        response = seo_client.get(activity.get_absolute_url())
    html = response.content.decode()
    assert '<h1>বাংলা শিরোনাম</h1>' in html
    assert '>বাংলা শিরোনাম</li>' in html


@override_settings(ATLAS_SITE_URL=SITE)
def test_experience_image_alt_text(seo_client, destination):
    activity = _activity(
        destination, slug="experience-alt", selling_mode=ActivitySellingMode.SESSION,
        image=_upload_image(), image_alt="Experience English alt",
        image_alt_bn="অভিজ্ঞতা বাংলা অল্ট",
    )
    response = seo_client.get(activity.get_absolute_url())
    html = response.content.decode()
    assert 'alt="Experience English alt"' in html

    with translation.override("bn"):
        response = seo_client.get(activity.get_absolute_url())
    html = response.content.decode()
    assert 'alt="অভিজ্ঞতা বাংলা অল্ট"' in html


@override_settings(ATLAS_SITE_URL=SITE)
def test_activity_bangla_description_fallback(seo_client, destination):
    activity = _activity(
        destination, slug="desc-fallback", description="A long English description for fallback."
    )
    with translation.override("bn"):
        response = seo_client.get(activity.get_absolute_url())
    html = response.content.decode()
    assert "A long English description for fallback."[:40] in html


def test_activity_admin_all_seo_filters(db, seo_client, settings):
    settings.ATLAS = {**settings.ATLAS, "MFA_ENFORCED": False}
    from django.contrib.auth import get_user_model

    admin_user = get_user_model().objects.create_superuser(
        email="activity-admin-all@test.local", password="TestPass!2026"
    )
    seo_client.force_login(admin_user)
    for value in (
        "missing_description", "missing_title_bn", "missing_description_bn",
        "missing_name_bn", "missing_image_alt", "missing_any",
    ):
        response = seo_client.get(f"/admin/experiences/activity/?seo={value}")
        assert response.status_code == 200
