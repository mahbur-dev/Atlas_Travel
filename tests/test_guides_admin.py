"""Phase 03B: CMS staff permissions, workflow actions and upload validation."""
from __future__ import annotations

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from io import BytesIO

from apps.accounts.services import MFA_SESSION_KEY
from apps.cms.forms import BlogPostAdminForm
from apps.cms.models import BlogCategory, BlogPost

pytestmark = pytest.mark.django_db


def content_manager():
    user = get_user_model().objects.create_user(
        email="content@test.local",
        password="TestPass!2026",
        is_staff=True,
        role="CONTENT_MANAGER",
        email_verified_at=timezone.now(),
    )
    user.user_permissions.set(
        Permission.objects.filter(content_type__app_label="cms")
    )
    return user


def package_manager():
    return get_user_model().objects.create_user(
        email="packages@test.local",
        password="TestPass!2026",
        is_staff=True,
        role="PACKAGE_MANAGER",
        email_verified_at=timezone.now(),
    )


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


def login_staff(client, user):
    client.force_login(user)
    session = client.session
    session[MFA_SESSION_KEY] = user.pk
    session.save()


def png_upload():
    buffer = BytesIO()
    Image.new("RGB", (16, 16), "navy").save(buffer, format="PNG")
    return SimpleUploadedFile("hero.png", buffer.getvalue(), content_type="image/png")


def test_content_manager_can_open_guide_admin(client):
    user = content_manager()
    login_staff(client, user)

    assert client.get(reverse("admin:cms_blogpost_changelist")).status_code == 200
    assert client.get(reverse("admin:cms_blogpost_add")).status_code == 200
    assert client.get(reverse("admin:cms_blogcategory_changelist")).status_code == 200


def test_package_manager_cannot_open_guide_admin(client):
    user = package_manager()
    login_staff(client, user)
    assert client.get(reverse("admin:cms_blogpost_add")).status_code == 403


def test_admin_publish_action_sets_published_status(client):
    category = BlogCategory.objects.create(name="Tips", slug="tips")
    guide = make_guide(category)
    user = content_manager()
    login_staff(client, user)

    response = client.post(
        reverse("admin:cms_blogpost_changelist"),
        {
            "action": "publish_selected",
            "_selected_action": [str(guide.pk)],
            "index": "0",
        },
        follow=True,
    )
    assert response.status_code == 200
    guide.refresh_from_db()
    assert guide.status == BlogPost.Status.PUBLISHED
    assert guide.published_at is not None
    assert guide.published_by_id == user.pk


def test_admin_publish_action_reports_incomplete_guide(client):
    category = BlogCategory.objects.create(name="Tips", slug="tips")
    guide = make_guide(category, meta_title="", meta_description="")
    user = content_manager()
    login_staff(client, user)

    response = client.post(
        reverse("admin:cms_blogpost_changelist"),
        {
            "action": "publish_selected",
            "_selected_action": [str(guide.pk)],
            "index": "0",
        },
        follow=True,
    )
    assert response.status_code == 200
    guide.refresh_from_db()
    assert guide.status == BlogPost.Status.DRAFT


def test_admin_bengali_review_action_approves_translation(client):
    category = BlogCategory.objects.create(name="Tips", slug="tips")
    guide = make_guide(category, title_bn="বাংলা শিরোনাম", body_bn="<p>বাংলা লিখুন</p>")
    user = content_manager()
    login_staff(client, user)

    response = client.post(
        reverse("admin:cms_blogpost_changelist"),
        {
            "action": "approve_bengali_selected",
            "_selected_action": [str(guide.pk)],
            "index": "0",
        },
        follow=True,
    )
    assert response.status_code == 200
    guide.refresh_from_db()
    assert guide.bengali_reviewed is True
    assert guide.bengali_reviewed_by_id == user.pk


def test_admin_image_form_reencodes_valid_png():
    category = BlogCategory.objects.create(name="Tips", slug="tips")
    form = BlogPostAdminForm(
        data={
            "title": "Image guide",
            "slug": "image-guide",
            "excerpt": "Excerpt",
            "body": "<p>Body</p>",
            "category": category.pk,
            "status": "DRAFT",
            "meta_title": "Image guide",
            "meta_description": "Image guide description",
            "hero_image_alt": "A blue square",
        },
        files={"hero_image": png_upload()},
    )
    assert form.is_valid(), form.errors
    assert form.cleaned_data["hero_image"].name.endswith(".png")


def test_admin_image_form_rejects_fake_png():
    category = BlogCategory.objects.create(name="Tips", slug="tips")
    form = BlogPostAdminForm(
        data={
            "title": "Bad image guide",
            "slug": "bad-image-guide",
            "excerpt": "Excerpt",
            "body": "<p>Body</p>",
            "category": category.pk,
            "status": "DRAFT",
            "meta_title": "Bad image guide",
            "meta_description": "Bad image guide description",
            "hero_image_alt": "Not an image",
        },
        files={
            "hero_image": SimpleUploadedFile(
                "hero.png", b"this is not a png", content_type="image/png"
            )
        },
    )
    assert not form.is_valid()
    assert "hero_image" in form.errors
