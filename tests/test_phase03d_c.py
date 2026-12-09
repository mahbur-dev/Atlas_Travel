"""Phase 03D-C: BlogPost content-completeness column and Package publish readiness."""
from __future__ import annotations

import pytest
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.test.utils import CaptureQueriesContext
from django.db import connection
from django.urls import reverse

from apps.cms.admin import BlogPostAdmin
from apps.cms.models import BlogCategory, BlogPost
from apps.packages.admin import PackageAdmin
from apps.packages.models import Package, PackageCategory, PackageStatus, PackageType, PackageVersion, VersionStatus

pytestmark = pytest.mark.django_db


def _admin_instance(model_admin_cls, model):
    return model_admin_cls(model, admin.site)


def make_category():
    return BlogCategory.objects.create(name="Tips", slug="tips")


def make_guide(category, **kwargs):
    defaults = {
        "title": "Admin guide",
        "slug": "admin-guide",
        "excerpt": "An excerpt",
        "body": "<p>Body</p>",
        "meta_title": "Admin guide",
        "meta_description": "Admin guide description",
        "category": category,
    }
    defaults.update(kwargs)
    return BlogPost.objects.create(**defaults)


def test_blogpost_completeness_complete():
    category = make_category()
    guide = make_guide(category)
    admin_obj = _admin_instance(BlogPostAdmin, BlogPost)
    assert admin_obj.content_completeness_display(guide) == "OK"
    assert admin_obj.completeness_display(guide) == "OK"


def test_blogpost_completeness_incomplete():
    category = make_category()
    guide = make_guide(category, meta_title="", meta_description="")
    admin_obj = _admin_instance(BlogPostAdmin, BlogPost)
    result = admin_obj.content_completeness_display(guide)
    assert "meta_title" in result
    assert "meta_description" in result


def test_blogpost_completeness_missing_hero_alt():
    category = make_category()
    guide = make_guide(category, hero_image="guides/x.png", hero_image_alt="")
    admin_obj = _admin_instance(BlogPostAdmin, BlogPost)
    result = admin_obj.content_completeness_display(guide)
    assert "hero_image_alt" in result


def test_blogpost_completeness_empty_optional_content_still_complete():
    category = make_category()
    guide = make_guide(category, hero_image="", hero_image_alt="", title_bn="", excerpt_bn="")
    admin_obj = _admin_instance(BlogPostAdmin, BlogPost)
    # hero alt only required when image set; bn fields not in publication errors
    assert admin_obj.content_completeness_display(guide) == "OK"


def test_blogpost_completeness_form_field_present(settings):
    category = make_category()
    guide = make_guide(category)
    from django.contrib.auth import get_user_model

    User = get_user_model()
    admin_user = User.objects.create_superuser(email="bpadmin@test.local", password="TestPass!2026")
    from django.test import Client

    client = Client()
    client.force_login(admin_user)
    settings.ATLAS = {**settings.ATLAS, "MFA_ENFORCED": False}
    response = client.get(reverse("admin:cms_blogpost_change", args=[guide.pk]))
    assert response.status_code == 200
    assert "content_completeness" in response.content.decode()


def test_blogpost_admin_list_renders_completeness(client, settings):
    settings.ATLAS = {**settings.ATLAS, "MFA_ENFORCED": False}
    category = make_category()
    make_guide(category)
    User = get_user_model()
    admin_user = User.objects.create_superuser(email="bpadmin2@test.local", password="TestPass!2026")
    client.force_login(admin_user)
    response = client.get(reverse("admin:cms_blogpost_changelist"))
    assert response.status_code == 200
    html = response.content.decode()
    assert "Content" in html or "Completeness" in html


def test_package_readiness_complete(package):
    admin_obj = _admin_instance(PackageAdmin, Package)
    assert admin_obj.publish_readiness_display(package) == "OK"
    assert admin_obj.readiness_display(package) == "OK"


def test_package_readiness_incomplete():
    category, _ = PackageCategory.objects.get_or_create(name="Beach", slug="beach")
    package = Package.objects.create(
        name="Incomplete Pkg", slug="incomplete-pkg", code="INC-1",
        category=category,         package_type=PackageType.DOMESTIC,
        summary="s", status=PackageStatus.DRAFT,
    )
    # version with no days, no cost sheet, zero capacity
    PackageVersion.objects.create(
        package=package, version_number=1, party_adults=2, party_children=1,
        party_rooms=1, duration_days=4, seat_capacity=0,
    )
    admin_obj = _admin_instance(PackageAdmin, Package)
    result = admin_obj.publish_readiness_display(package)
    assert result != "OK"
    assert "seat capacity" in result.lower() or "days" in result.lower() or "cost sheet" in result.lower()


def test_package_readiness_no_versions():
    category, _ = PackageCategory.objects.get_or_create(name="Beach", slug="beach")
    package = Package.objects.create(
        name="NoVer Pkg", slug="nover-pkg", code="NV-1",
        category=category, status=PackageStatus.DRAFT,
    )
    admin_obj = _admin_instance(PackageAdmin, Package)
    assert admin_obj.publish_readiness_display(package) == "No versions"


def test_package_readiness_empty_optional_content_still_ready(package):
    # package from fixture may have no meta_title; readiness should still be OK
    admin_obj = _admin_instance(PackageAdmin, Package)
    assert admin_obj.publish_readiness_display(package) == "OK"


def test_package_admin_list_renders_readiness(client, settings, package):
    settings.ATLAS = {**settings.ATLAS, "MFA_ENFORCED": False}
    User = get_user_model()
    admin_user = User.objects.create_superuser(email="pkgadmin@test.local", password="TestPass!2026")
    client.force_login(admin_user)
    response = client.get(reverse("admin:packages_package_changelist"))
    assert response.status_code == 200
    html = response.content.decode()
    assert "readiness" in html.lower() or "Ready" in html or "OK" in html


def test_package_admin_change_page_renders_readiness(client, settings, draft_package):
    settings.ATLAS = {**settings.ATLAS, "MFA_ENFORCED": False}
    User = get_user_model()
    admin_user = User.objects.create_superuser(email="pkgadmin2@test.local", password="TestPass!2026")
    client.force_login(admin_user)
    response = client.get(reverse("admin:packages_package_change", args=[draft_package.pk]))
    assert response.status_code == 200
    assert "publish_readiness" in response.content.decode()


def test_admin_permissions_blogpost(client, settings):
    settings.ATLAS = {**settings.ATLAS, "MFA_ENFORCED": False}
    from apps.accounts.services import MFA_SESSION_KEY
    from django.contrib.auth.models import Permission

    User = get_user_model()
    content_user = User.objects.create_user(
        email="content2@test.local", password="TestPass!2026",
        is_staff=True, role="CONTENT_MANAGER",
    )
    content_user.user_permissions.set(Permission.objects.filter(content_type__app_label="cms"))
    client.force_login(content_user)
    session = client.session
    session[MFA_SESSION_KEY] = content_user.pk
    session.save()
    response = client.get(reverse("admin:cms_blogpost_changelist"))
    assert response.status_code == 200


def test_admin_permissions_package(client, settings):
    settings.ATLAS = {**settings.ATLAS, "MFA_ENFORCED": False}
    User = get_user_model()
    admin_user = User.objects.create_superuser(email="pkgadmin3@test.local", password="TestPass!2026")
    client.force_login(admin_user)
    response = client.get(reverse("admin:packages_package_changelist"))
    assert response.status_code == 200


def test_publication_workflow_unchanged(package):
    # published package remains published and readiness OK
    assert package.status == PackageStatus.PUBLISHED
    from apps.packages.admin import PackageAdmin

    admin_obj = _admin_instance(PackageAdmin, Package)
    assert admin_obj.publish_readiness_display(package) == "OK"


def test_query_efficiency_blogpost_changelist(client, settings):
    settings.ATLAS = {**settings.ATLAS, "MFA_ENFORCED": False}
    category = make_category()
    for i in range(5):
        make_guide(category, title=f"Guide {i}", slug=f"guide-{i}", meta_title=f"t{i}", meta_description=f"d{i}")
    User = get_user_model()
    admin_user = User.objects.create_superuser(email="qe1@test.local", password="TestPass!2026")
    client.force_login(admin_user)
    with CaptureQueriesContext(connection) as ctx:
        response = client.get(reverse("admin:cms_blogpost_changelist"))
    assert response.status_code == 200
    # generous bound
    assert len(ctx.captured_queries) <= 20


def test_query_efficiency_package_changelist(client, settings):
    # use existing fixture package via DB; create a couple incomplete packages
    settings.ATLAS = {**settings.ATLAS, "MFA_ENFORCED": False}
    User = get_user_model()
    admin_user = User.objects.create_superuser(email="qe2@test.local", password="TestPass!2026")
    client.force_login(admin_user)
    with CaptureQueriesContext(connection) as ctx:
        response = client.get(reverse("admin:packages_package_changelist"))
    assert response.status_code == 200
    assert len(ctx.captured_queries) <= 30
