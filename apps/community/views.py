from __future__ import annotations

from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, render
from django.utils.translation import gettext as _

from apps.core.seo import breadcrumbs, jsonld, site_url

from .models import DemoCustomerProfile, TravellerExperience
from .services import (
    experiences_for_destination,
    experiences_for_profile,
    featured_experiences,
    featured_profiles,
    published_experiences,
    published_profiles,
)


def profile_list(request):
    qs = published_profiles().order_by("name")
    page = Paginator(qs, 12).get_page(request.GET.get("page"))
    context = {
        "page_obj": page,
        "profiles": page.object_list,
        "total": page.paginator.count,
        "seo_title": str(_("Demo traveller profiles")),
        "seo_description": str(
            _("Clearly marked demo traveller profiles and sample travel stories from Atlas.")
        ),
        "seo_jsonld": jsonld(breadcrumbs([(str(_("Home")), "/"), (str(_("Traveller profiles")), "/")])),
    }
    return render(request, "community/profile_list.html", context)


def profile_detail(request, slug: str):
    profile = get_object_or_404(published_profiles(), slug=slug)
    experiences = list(experiences_for_profile(profile, limit=12))
    context = {
        "profile": profile,
        "experiences": experiences,
        "seo_title": profile.name,
        "seo_description": profile.display_experience_summary or profile.display_bio,
        "seo_image": site_url() + profile.avatar.url if profile.avatar else None,
        "seo_jsonld": jsonld(breadcrumbs([
            (str(_("Home")), "/"),
            (str(_("Traveller profiles")), "/community/profiles/"),
            (profile.name, profile.get_absolute_url()),
        ])),
    }
    return render(request, "community/profile_detail.html", context)


def experience_list(request):
    qs = published_experiences().order_by("-created_at")
    destination_slug = request.GET.get("destination", "").strip()
    if destination_slug:
        from apps.destinations.models import Destination
        dest = Destination.objects.filter(slug=destination_slug, is_active=True).first()
        if dest:
            qs = qs.filter(destination=dest)
    page = Paginator(qs, 9).get_page(request.GET.get("page"))
    context = {
        "page_obj": page,
        "experiences": page.object_list,
        "total": page.paginator.count,
        "seo_title": str(_("Traveller experiences (demo)")),
        "seo_description": str(
            _("Clearly marked demo traveller experiences and sample stories.")
        ),
        "seo_jsonld": jsonld(breadcrumbs([(str(_("Home")), "/"), (str(_("Traveller experiences")), "/")])),
    }
    return render(request, "community/experience_list.html", context)


def experience_detail(request, public_id):
    experience = get_object_or_404(published_experiences(), public_id=public_id)
    related = list(
        published_experiences().filter(destination=experience.destination).exclude(pk=experience.pk)[:3]
    ) if experience.destination else []
    context = {
        "experience": experience,
        "related_experiences": related,
        "seo_title": experience.display_meta_title,
        "seo_description": experience.display_meta_description,
        "seo_image": site_url() + experience.image.url if experience.image else None,
        "seo_image_alt": experience.display_image_alt,
        "seo_type": "article",
        "seo_jsonld": jsonld(breadcrumbs([
            (str(_("Home")), "/"),
            (str(_("Traveller experiences")), "/community/experiences/"),
            (experience.display_title, experience.get_absolute_url()),
        ])),
    }
    return render(request, "community/experience_detail.html", context)
