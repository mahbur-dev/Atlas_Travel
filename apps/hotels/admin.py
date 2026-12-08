"""Hotel admin: hotels, rooms, rates, facilities and meal plans."""
from __future__ import annotations

from django.contrib import admin, messages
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
    fields = ("image", "caption", "is_cover", "sort_order")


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


@admin.register(Hotel)
class HotelAdmin(admin.ModelAdmin):
    list_display = ("name", "destination", "star_rating", "property_type", "status",
                    "is_featured", "room_count")
    list_filter = ("status", "star_rating", "property_type", "is_featured",
                   "destination__country")
    search_fields = ("name", "name_bn", "address", "destination__name", "email", "phone")
    prepopulated_fields = {"slug": ("name",)}
    autocomplete_fields = ("destination", "city")
    readonly_fields = ("verified_at", "verified_by", "created_at", "updated_at")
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
        (_("SEO"), {"fields": ("meta_title", "meta_description")}),
    )

    @admin.display(description=_("Rooms"))
    def room_count(self, obj):
        return obj.room_types.count()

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
