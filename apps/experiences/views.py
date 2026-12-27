"""Public activity (experience) detail view."""
from __future__ import annotations

from django.shortcuts import get_object_or_404, render

from .models import Activity


def activity_detail(request, slug):
    activity = get_object_or_404(
        Activity.objects.filter(is_active=True).select_related(
            "destination", "destination__country", "category"
        ),
        slug=slug,
    )
    context = {
        "activity": activity,
        "seo_title": activity.name,
        "seo_description": str(activity.display_description)[:320],
    }
    return render(request, "experiences/activity_detail.html", context)
