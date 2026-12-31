"""Admin configuration for the experiences app."""
from __future__ import annotations

from django.contrib import admin
from django.db.models import Count, Q
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from .models import (
    Activity, ActivityAvailabilitySlot, ActivityCategory, ExperienceSession,
    Guide, GuideAvailability, Restaurant,
)
from .readiness import activity_readiness


class ActivityReadinessFilter(admin.SimpleListFilter):
    title = _("Publish readiness")
    parameter_name = "readiness"

    def lookups(self, request, model_admin):
        return [("ready", _("Ready to publish")), ("incomplete", _("Incomplete"))]

    def queryset(self, request, queryset):
        value = self.value()
        if value not in ("ready", "incomplete"):
            return queryset
        ready_ids = []
        for activity in queryset:
            try:
                is_ready = bool(activity_readiness(activity).get("ready"))
            except Exception:
                is_ready = False
            if (value == "ready") == is_ready:
                ready_ids.append(activity.pk)
        return queryset.filter(pk__in=ready_ids)


@admin.register(ActivityCategory)
class ActivityCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


class MissingActivitySeoFilter(admin.SimpleListFilter):
    title = _("SEO metadata")
    parameter_name = "seo"

    def lookups(self, request, model_admin):
        return [
            ("missing_title", _("Missing meta title")),
            ("missing_description", _("Missing meta description")),
            ("missing_title_bn", _("Missing Bengali meta title")),
            ("missing_description_bn", _("Missing Bengali meta description")),
            ("missing_name_bn", _("Missing Bengali name")),
            ("missing_any", _("Missing any SEO field")),
            ("missing_image_alt", _("Missing image alt text")),
        ]

    def queryset(self, request, queryset):
        value = self.value()
        if value == "missing_title":
            return queryset.filter(meta_title="")
        if value == "missing_description":
            return queryset.filter(meta_description="")
        if value == "missing_title_bn":
            return queryset.filter(meta_title_bn="")
        if value == "missing_description_bn":
            return queryset.filter(meta_description_bn="")
        if value == "missing_name_bn":
            return queryset.filter(name_bn="")
        if value == "missing_image_alt":
            return queryset.filter(image_alt="", image_alt_bn="")
        if value == "missing_any":
            return queryset.filter(
                Q(meta_title="") | Q(meta_description="")
                | Q(meta_title_bn="") | Q(meta_description_bn="")
                | Q(name_bn="")
            )
        return queryset


@admin.register(Activity)
class ActivityAdmin(admin.ModelAdmin):
    list_display = ("name", "destination", "product_kind", "selling_mode",
                    "price_per_person", "currency", "is_active", "is_featured",
                    "publish_readiness_display")
    list_filter = ("is_active", "is_featured", "product_kind", "selling_mode",
                   "destination", ActivityReadinessFilter, MissingActivitySeoFilter)
    search_fields = ("name", "name_bn", "slug")
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = ("publish_readiness_display", "readiness_problems", "seo_completeness")

    @admin.display(description=_("SEO completeness"))
    def seo_completeness(self, obj):
        if obj is None or not obj.pk:
            return "—"
        if not getattr(obj, "is_active", True):
            return format_html('<span class="text-muted">{}</span>', "N/A — Not Public")
        missing = []
        if not (obj.meta_title or "").strip():
            missing.append(str(_("meta title")))
        if not (obj.meta_description or "").strip():
            missing.append(str(_("meta description")))
        if not (obj.meta_title_bn or "").strip():
            missing.append(str(_("Bengali meta title")))
        if not (obj.meta_description_bn or "").strip():
            missing.append(str(_("Bengali meta description")))
        if not (obj.name_bn or "").strip():
            missing.append(str(_("Bengali name")))
        if obj.image and not (obj.image_alt or "").strip():
            missing.append(str(_("image alt")))
        if obj.image and not (obj.image_alt_bn or "").strip():
            missing.append(str(_("Bengali image alt")))
        if missing:
            return format_html(
                '<span class="text-warning">{}: {}</span>',
                _("Incomplete"), ", ".join(missing),
            )
        return format_html('<span class="text-success">{}</span>', _("Complete"))

    def publish_readiness_display(self, obj):
        if obj is None or not obj.pk:
            return "-"
        result = activity_readiness(obj)
        if result["ready"]:
            return format_html('<span style="color:green">Ready</span>')
        return format_html('<span style="color:red">Incomplete</span>')
    publish_readiness_display.short_description = "Readiness"

    def readiness_problems(self, obj):
        if obj is None or not obj.pk:
            return "-"
        return "; ".join(activity_readiness(obj)["problems"]) or "None"
    readiness_problems.short_description = "Readiness problems"


@admin.register(ActivityAvailabilitySlot)
class ActivityAvailabilitySlotAdmin(admin.ModelAdmin):
    list_display = ("activity", "slot_date", "start_time", "end_time", "capacity", "is_active")
    list_filter = ("is_active", "slot_date")
    search_fields = ("activity__name",)


@admin.register(ExperienceSession)
class ExperienceSessionAdmin(admin.ModelAdmin):
    list_display = ("activity", "session_date", "start_time", "end_time", "capacity", "price_override", "is_active")
    list_filter = ("is_active", "session_date")
    search_fields = ("activity__name",)


class GuideReadinessFilter(admin.SimpleListFilter):
    title = _("Publish readiness")
    parameter_name = "readiness"

    def lookups(self, request, model_admin):
        return [("ready", _("Ready")), ("incomplete", _("Incomplete"))]

    def queryset(self, request, queryset):
        from .readiness import guide_readiness
        value = self.value()
        if value not in ("ready", "incomplete"):
            return queryset
        ids = []
        for g in queryset:
            try:
                is_ready = bool(guide_readiness(g).get("ready"))
            except Exception:
                is_ready = False
            if (value == "ready") == is_ready:
                ids.append(g.pk)
        return queryset.filter(pk__in=ids)


@admin.register(Guide)
class GuideAdmin(admin.ModelAdmin):
    list_display = ("name", "day_rate", "currency", "is_active", "readiness")
    list_filter = ("is_active", GuideReadinessFilter)
    search_fields = ("name",)
    readonly_fields = ("readiness", "readiness_problems")

    def readiness(self, obj):
        if not obj or not obj.pk:
            return "-"
        from .readiness import guide_readiness
        r = guide_readiness(obj)
        if r["ready"]:
            return format_html('<span style="color:green">Ready</span>')
        return format_html('<span style="color:red">Incomplete</span>')

    def readiness_problems(self, obj):
        if not obj or not obj.pk:
            return "-"
        from .readiness import guide_readiness
        return "; ".join(guide_readiness(obj)["problems"]) or "None"


@admin.register(GuideAvailability)
class GuideAvailabilityAdmin(admin.ModelAdmin):
    list_display = ("guide", "date", "is_available")
    list_filter = ("is_available", "date")


@admin.register(Restaurant)
class RestaurantAdmin(admin.ModelAdmin):
    list_display = ("name", "destination", "cuisine", "is_active")
    list_filter = ("is_active", "destination")
    search_fields = ("name",)