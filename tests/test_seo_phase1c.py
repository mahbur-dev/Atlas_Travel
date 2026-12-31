from __future__ import annotations

import pytest
from django.core.management import call_command
from django.test import Client, override_settings

from apps.core.seo_quality import (
    completeness_for, duplicate_groups, slug_issues, normalize,
)
from apps.destinations.models import Destination
from apps.experiences.models import Activity, ActivitySellingMode


@pytest.fixture
def seo_client():
    return Client()


def test_completeness_detects_blank_bangla_despite_english_fallback(destination):
    activity = Activity.objects.create(
        name="Audit Activity", slug="audit-activity", destination=destination,
        description="English description.", price_per_person=0, is_active=True,
        meta_title="English title", meta_description="English description.",
    )
    result = completeness_for(activity)
    assert result["complete_en"] is True
    assert result["complete_bn"] is False
    assert "meta_title_bn" in result["missing"]
    assert "meta_description_bn" in result["missing"]


def test_completeness_bangla_complete_when_fields_present(destination):
    activity = Activity.objects.create(
        name="Audit Activity 2", slug="audit-activity-2", destination=destination,
        description="English description.", price_per_person=0, is_active=True,
        meta_title="English title", meta_description="English description.",
        meta_title_bn="বাংলা শিরোনাম", meta_description_bn="বাংলা বিবরণ",
        name_bn="বাংলা নাম",
    )
    result = completeness_for(activity)
    assert result["complete_bn"] is True


def test_duplicate_groups_normalize_and_ignore_empty():
    values = ["  Hello World  ", "hello world", "", "Other", "other", ""]
    groups = duplicate_groups(values)
    assert len(groups) == 2
    for group in groups:
        assert len(group) == 2


def test_slug_issues_reserved_invalid_and_empty():
    assert "reserved" in slug_issues("admin")
    assert "invalid" in slug_issues("Bad Slug")
    assert "empty" in slug_issues("")


def test_normalize_collapses_whitespace():
    assert normalize("  A   B  ") == "a b"


@pytest.mark.django_db
def test_seo_audit_command_runs():
    call_command("seo_audit")


@pytest.mark.django_db
def test_seo_audit_command_categorizes_findings():
    import io
    out = io.StringIO()
    call_command("seo_audit", stdout=out)
    text = out.getvalue()
    assert "BLOCKING:" in text
    assert "WARNING:" in text
    assert "INFORMATIONAL:" in text


@pytest.mark.django_db
def test_destination_admin_shows_na_for_non_public():
    from apps.destinations.admin import DestinationAdmin
    from apps.destinations.models import Country
    from django.contrib.admin.sites import AdminSite

    country = Country.objects.create(name="Bangladesh", iso2="BD", iso3="BGD")
    destination = Destination.objects.create(
        name="Inactive Destination", slug="inactive-destination",
        country=country, is_active=False,
    )
    admin = DestinationAdmin(Destination, AdminSite())
    result = str(admin.seo_completeness(destination))
    assert "N/A — Not Public" in result


def test_activity_admin_missing_seo_filters(seo_client, destination, settings):
    settings.ATLAS = {**settings.ATLAS, "MFA_ENFORCED": False}
    from django.contrib.auth import get_user_model

    admin_user = get_user_model().objects.create_superuser(
        email="phase1c-admin@test.local", password="TestPass!2026"
    )
    seo_client.force_login(admin_user)
    for value in ("missing_title", "missing_description", "missing_title_bn",
                  "missing_description_bn", "missing_name_bn", "missing_image_alt",
                  "missing_any"):
        response = seo_client.get(f"/admin/experiences/activity/?seo={value}")
        assert response.status_code == 200
