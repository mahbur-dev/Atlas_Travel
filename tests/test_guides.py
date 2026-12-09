"""Phase 03B: travel guide model, public pages, SEO and preview."""
from __future__ import annotations

import json
import re
from io import BytesIO

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import Client
from django.urls import reverse
from django.utils import timezone, translation
from PIL import Image

from apps.accounts.services import MFA_SESSION_KEY
from apps.cms.models import BlogCategory, BlogPost, Tag

pytestmark = pytest.mark.django_db


def make_category(**kwargs):
    defaults = {
        "name": "Destination guides",
        "slug": "destination-guides",
        "description": "Practical destination advice",
        "display_order": 1,
    }
    defaults.update(kwargs)
    return BlogCategory.objects.create(**defaults)


def make_guide(category, **kwargs):
    defaults = {
        "title": "A weekend in Cox's Bazar",
        "slug": "weekend-in-coxs-bazar",
        "excerpt": "A practical weekend guide to the coast.",
        "body": "<p>Start with the beach and leave room for seafood.</p>",
        "meta_title": "Cox's Bazar weekend guide",
        "meta_description": "Plan a weekend in Cox's Bazar with practical local tips.",
        "category": category,
        "status": BlogPost.Status.PUBLISHED,
    }
    defaults.update(kwargs)
    return BlogPost.objects.create(**defaults)


def jsonld_blocks(html: str) -> list[dict]:
    matches = re.findall(
        r'<script type="application/ld\+json">(.*?)</script>', html, flags=re.S
    )
    blocks: list[dict] = []
    for block in matches:
        parsed = json.loads(block)
        blocks.extend(parsed if isinstance(parsed, list) else [parsed])
    return blocks


def png_bytes() -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (16, 16), "teal").save(buffer, format="PNG")
    return buffer.getvalue()


def test_publication_requires_complete_english_content_and_sets_date():
    category = make_category()
    guide = BlogPost.objects.create(
        title="Incomplete",
        slug="incomplete",
        excerpt="",
        body="<p>Text</p>",
        category=category,
    )

    with pytest.raises(ValidationError):
        guide.publish()

    guide.excerpt = "A complete excerpt."
    guide.meta_title = "Incomplete no more"
    guide.meta_description = "A complete meta description."
    guide.publish()

    assert guide.status == BlogPost.Status.PUBLISHED
    assert guide.published_at is not None
    assert guide.reading_minutes == 1


def test_rich_text_sanitizes_scripts_event_handlers_and_javascript_urls():
    category = make_category()
    guide = make_guide(
        category,
        body=(
            '<p onclick="alert(1)">Hello</p><script>alert(2)</script>'
            '<a href="javascript:alert(3)">bad</a>'
            '<iframe src="https://example.com"></iframe>'
        ),
    )
    assert "<script" not in guide.body
    assert "onclick" not in guide.body
    assert "javascript:" not in guide.body
    assert "<iframe" not in guide.body
    assert "<p>Hello</p>" in guide.body

    # A direct database write must still be safe at render time.
    BlogPost.objects.filter(pk=guide.pk).update(
        body='<script>alert(4)</script><p>Stored directly</p>'
    )
    guide.refresh_from_db()
    assert "<script" not in guide.display_body
    assert "<p>Stored directly</p>" in guide.display_body


def test_bengali_copy_falls_back_until_reviewed_then_displays():
    category = make_category()
    guide = make_guide(
        category,
        title_bn="কক্সবাজারে এক সপ্তাহান্ত",
        excerpt_bn="উপকূলের ব্যবহারিক গাইড।",
        body_bn="<p>সমুদ্র সৈকত দিয়ে শুরু করুন।</p>",
    )

    with translation.override("bn"):
        assert guide.display_title == guide.title
        assert guide.display_body == guide.body

    guide.approve_bengali()
    with translation.override("bn"):
        assert guide.display_title == "কক্সবাজারে এক সপ্তাহান্ত"
        assert "সমুদ্র সৈকত" in guide.display_body
    assert guide.bengali_reviewed is True
    assert guide.bengali_reviewed_at is not None


def test_images_require_alt_text_for_publication_and_are_validated():
    category = make_category()
    guide = BlogPost.objects.create(
        title="Image guide",
        slug="image-guide",
        excerpt="Excerpt",
        body="<p>Body</p>",
        category=category,
        meta_title="Image guide",
        meta_description="Image guide description",
        hero_image="guides/test.png",
    )

    with pytest.raises(ValidationError):
        guide.publish()

    guide.hero_image_alt = "A quiet beach at sunset"
    guide.publish()
    assert guide.hero_image_alt == "A quiet beach at sunset"


def test_draft_is_not_public_and_preview_is_staff_only(client, staff):
    category = make_category()
    guide = BlogPost.objects.create(
        title="Draft guide",
        slug="draft-guide",
        excerpt="Not ready",
        body="<p>Draft body</p>",
        category=category,
        meta_title="Draft guide",
        meta_description="Draft description",
    )

    assert client.get("/en/guides/").status_code == 200
    assert b"Draft guide" not in client.get("/en/guides/").content
    assert client.get(f"/en/guides/{guide.slug}/").status_code == 404
    assert client.get(reverse("guides:preview", args=[guide.public_id])).status_code == 302

    customer = get_user_model().objects.create_user(
        email="reader@test.local", password="TestPass!2026",
        email_verified_at=timezone.now(),
    )
    customer_client = Client()
    customer_client.force_login(customer)
    assert customer_client.get(
        reverse("guides:preview", args=[guide.public_id])
    ).status_code in {302, 403}

    staff.is_superuser = True
    staff.save(update_fields=["is_superuser"])
    staff_client = Client()
    staff_client.force_login(staff)
    session = staff_client.session
    session[MFA_SESSION_KEY] = staff.pk
    session.save()
    response = staff_client.get(reverse("guides:preview", args=[guide.public_id]))
    assert response.status_code == 200
    assert "Staff preview" in response.content.decode()
    assert "noindex,nofollow" in response.content.decode()
    guide.refresh_from_db()
    assert guide.view_count == 0


def test_published_guide_detail_lists_related_content_and_article_jsonld(
    client, destination, package
):
    category = make_category()
    tag = Tag.objects.create(name="Beach", slug="beach")
    guide = make_guide(category)
    guide.destinations.add(destination)
    guide.packages.add(package)
    guide.tags.add(tag)

    response = client.get(f"/en/guides/{guide.slug}/")
    html = response.content.decode()

    assert response.status_code == 200
    assert guide.title in html
    assert destination.name in html
    assert package.name in html
    assert "Related packages" in html
    assert "Related guides" not in html  # no second published guide
    assert "article:published_time" in html
    assert 'rel="canonical"' in html
    assert 'hreflang="bn"' in html
    payloads = jsonld_blocks(html)
    assert any(payload.get("@type") == "Article" for payload in payloads)
    assert any(payload.get("@type") == "BreadcrumbList" for payload in payloads)


def test_guide_list_sections_category_tag_and_view_counter(client):
    category = make_category()
    featured = make_guide(category, title="Featured guide", slug="featured-guide", is_featured=True)
    popular = make_guide(category, title="Popular guide", slug="popular-guide")
    popular.view_count = 4
    popular.save(update_fields=["view_count"])
    draft = BlogPost.objects.create(
        title="Draft only", slug="draft-only", excerpt="Draft", body="<p>Draft</p>",
        category=category, meta_title="Draft", meta_description="Draft",
    )

    response = client.get("/en/guides/")
    html = response.content.decode()
    assert response.status_code == 200
    assert "Featured guides" in html
    assert "Popular guides" in html
    assert "Latest guides" in html
    assert featured.title in html
    assert popular.title in html
    assert draft.title not in html
    assert "Destination guides" in html

    assert client.get(f"/en/guides/category/{category.slug}/").status_code == 200
    tag = Tag.objects.create(name="Coast", slug="coast")
    featured.tags.add(tag)
    tag_response = client.get(f"/en/guides/tag/{tag.slug}/")
    assert tag_response.status_code == 200
    assert featured.title in tag_response.content.decode()

    client.get(f"/en/guides/{featured.slug}/")
    client.get(f"/en/guides/{featured.slug}/")
    featured.refresh_from_db()
    assert featured.view_count == 2


def test_sitemap_includes_only_published_guides(client):
    category = make_category()
    published = make_guide(category, title="Published", slug="published-guide")
    draft = BlogPost.objects.create(
        title="Secret draft", slug="secret-guide", excerpt="Draft", body="<p>Draft</p>",
        category=category, meta_title="Draft", meta_description="Draft",
    )
    response = client.get("/sitemap.xml")
    body = response.content.decode()
    assert response.status_code == 200
    assert f"/en/guides/{published.slug}/" in body
    assert draft.slug not in body


def test_archived_guide_is_not_public(client):
    category = make_category()
    guide = make_guide(category, title="Archived story", slug="archived-story")
    guide.archive()
    assert client.get(f"/en/guides/{guide.slug}/").status_code == 404
    assert b"Archived story" not in client.get("/en/guides/").content
    assert guide.slug not in client.get("/sitemap.xml").content.decode()


def test_homepage_and_navigation_show_guides(client):
    category = make_category()
    guide = make_guide(category, title="Homepage guide", slug="homepage-guide", is_featured=True)
    response = client.get("/en/")
    html = response.content.decode()
    assert response.status_code == 200
    assert "Featured travel guides" in html
    assert guide.title in html
    assert 'href="/en/guides/"' in html
    assert "Travel guides" in html


def test_package_page_shows_only_published_guides(client, package):
    category = make_category()
    published = make_guide(category, title="Published package guide", slug="published-package-guide")
    published.packages.add(package)
    draft = BlogPost.objects.create(
        title="Draft package guide", slug="draft-package-guide", excerpt="Draft",
        body="<p>Draft</p>", category=category, meta_title="Draft", meta_description="Draft",
    )
    draft.packages.add(package)

    response = client.get(package.get_absolute_url())
    html = response.content.decode()
    assert "Published package guide" in html
    assert "Draft package guide" not in html
    assert "Guides for this trip" in html


def test_destination_page_shows_only_published_guides(client, destination):
    category = make_category()
    published = make_guide(category, title="Published destination guide", slug="published-destination-guide")
    published.destinations.add(destination)
    draft = BlogPost.objects.create(
        title="Draft destination guide", slug="draft-destination-guide", excerpt="Draft",
        body="<p>Draft</p>", category=category, meta_title="Draft", meta_description="Draft",
    )
    draft.destinations.add(destination)

    response = client.get(f"/en/destinations/{destination.slug}/")
    html = response.content.decode()
    assert "Published destination guide" in html
    assert "Draft destination guide" not in html
    assert "Travel guides for" in html
