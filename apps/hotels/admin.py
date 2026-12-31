"""Hotel admin: hotels, rooms, rates, facilities and meal plans."""
from __future__ import annotations

from django.contrib import admin, messages
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from apps.core.services import record_audit

from .models import (
    Amenity,
    Hotel,
    HotelFacility,
    HotelFacilityLink,
    HotelImage,
    MealPlan,
    RoomRate,
    RoomType,
)


class HotelImageInline(admin.TabularInline):
    model = HotelImage
    extra = 1
    fields = ("image", "caption", "alt_text", "alt_text_bn", "is_cover", "sort_order")


class HotelFacilityInline(admin.TabularInline):
    model = HotelFacilityLink
    extra = 1
    autocomplete_fields = ("facility",)
    fields = ("facility", "is_free", "note")


class RoomTypeInline(admin.TabularInline):
    model = RoomType
    extra = 0
    fields = ("name", "code", "max_adults", "max_children", "max_occupancy", "base_price",
              "default_inventory", "is_active")
    show_change_link = True


class MissingHotelSeoFilter(admin.SimpleListFilter):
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
        if value == "missing_any":
            return queryset.filter(
                Q(meta_title="") | Q(meta_description="")
                | Q(meta_title_bn="") | Q(meta_description_bn="")
                | Q(name_bn="")
            )
        return queryset


@admin.register(Hotel)
class HotelAdmin(admin.ModelAdmin):
    list_display = ("name", "destination", "star_rating", "property_type", "status",
                    "is_featured", "room_count")
    list_filter = ("status", "star_rating", "property_type", "is_featured",
                   "destination__country", MissingHotelSeoFilter)
    search_fields = ("name", "name_bn", "address", "destination__name", "email", "phone")
    prepopulated_fields = {"slug": ("name",)}
    autocomplete_fields = ("destination", "city")
    readonly_fields = ("verified_at", "verified_by", "created_at", "updated_at", "seo_completeness")
    inlines = [RoomTypeInline, HotelFacilityInline, HotelImageInline]
    actions = ["verify_hotels"]
    fieldsets = (
        (None, {"fields": ("name", "name_bn", "slug", "destination", "city", "property_type",
                           "star_rating", "status", "is_featured", "sort_order")}),
        (_("Contact & location"), {"fields": ("address", "latitude", "longitude", "phone",
                                              "email", "website")}),
        (_("Content"), {"fields": ("short_description", "description", "description_bn",
                                   "hero_image")}),
        (_("Stay rules"), {"fields": ("check_in_time", "check_out_time", "child_age_max",
                                      "infant_age_max", "tax_pct", "cancellation_policy")}),
        (_("Verification"), {"fields": ("verified_at", "verified_by", "created_at",
                                        "updated_at")}),
        (_("SEO"), {"fields": ("meta_title", "meta_title_bn", "meta_description",
                       "meta_description_bn", "seo_completeness")}),
    )

    @admin.display(description=_("Rooms"))
    def room_count(self, obj):
        return obj.room_types.count()

    @admin.display(description=_("SEO completeness"))
    def seo_completeness(self, obj):
        if not obj or not obj.pk:
            return "—"
        if getattr(obj, "status", None) != "ACTIVE":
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
        if missing:
            return format_html(
                '<span class="text-warning">{}: {}</span>',
                _("Incomplete"), ", ".join(missing),
            )
        return format_html('<span class="text-success">{}</span>', _("Complete"))

    @admin.action(description=_("Verify and publish selected hotels"))
    def verify_hotels(self, request, queryset):
        if not request.user.has_perm("hotels.verify_hotel"):
            self.message_user(request, _("You cannot verify hotels."), messages.ERROR)
            return
        verified = 0
        for hotel in queryset:
            hotel.verify(request.user)
            verified += 1
            record_audit(actor=request.user, action="hotel.verified", entity=hotel,
                         summary=f"Hotel {hotel.name} verified", request=request)
        self.message_user(request, f"{verified} hotel(s) verified.", messages.SUCCESS)


@admin.register(RoomType)
class RoomTypeAdmin(admin.ModelAdmin):
    list_display = ("name", "hotel", "code", "max_adults", "max_children", "max_occupancy",
                    "base_price", "default_inventory", "is_active")
    list_filter = ("is_active", "hotel__destination", "hotel")
    search_fields = ("name", "code", "hotel__name")
    autocomplete_fields = ("hotel",)
    filter_horizontal = ("amenities", "meal_plans")


@admin.register(RoomRate)
class RoomRateAdmin(admin.ModelAdmin):
    list_display = ("room_type", "name", "date_from", "date_to", "price_per_night",
                    "priority", "is_active")
    list_filter = ("is_active", "room_type__hotel")
    search_fields = ("room_type__name", "room_type__hotel__name", "name")
    autocomplete_fields = ("room_type", "meal_plan")
    date_hierarchy = "date_from"


@admin.register(HotelFacility)
class HotelFacilityAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "is_filterable", "sort_order")
    list_filter = ("is_filterable",)
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Amenity)
class AmenityAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "slug")
    list_filter = ("category",)
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}


@admin.register(MealPlan)
class MealPlanAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "price_per_person_per_night", "currency", "is_active")
    list_filter = ("is_active",)
    search_fields = ("code", "name")


@admin.register(HotelImage)
class HotelImageAdmin(admin.ModelAdmin):
    list_display = ("hotel", "caption", "is_cover", "sort_order")
    list_filter = ("is_cover",)
    search_fields = ("hotel__name", "caption")
    autocomplete_fields = ("hotel",)
