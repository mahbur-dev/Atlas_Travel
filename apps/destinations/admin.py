from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from .models import Attraction, City, Country, Destination, DestinationCategory, Region


class RegionInline(admin.TabularInline):
    model = Region
    extra = 0
    fields = ("name", "code", "is_active")


@admin.register(Country)
class CountryAdmin(admin.ModelAdmin):
    list_display = ("name", "iso2", "iso3", "currency_code", "is_active", "is_popular", "sort_order")
    list_filter = ("is_active", "is_popular")
    search_fields = ("name", "name_bn", "iso2", "iso3")
    prepopulated_fields = {"slug": ("name",)}
    inlines = [RegionInline]


@admin.register(Region)
class RegionAdmin(admin.ModelAdmin):
    list_display = ("name", "country", "code", "is_active")
    list_filter = ("country", "is_active")
    search_fields = ("name", "country__name")


@admin.register(City)
class CityAdmin(admin.ModelAdmin):
    list_display = ("name", "country", "region", "timezone", "is_active")
    list_filter = ("country", "is_active")
    search_fields = ("name", "country__name")
    autocomplete_fields = ("country", "region")


@admin.register(DestinationCategory)
class DestinationCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "icon")
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}


class AttractionInline(admin.TabularInline):
    model = Attraction
    extra = 0
    fields = ("name", "entry_fee", "currency", "opening_hours", "is_active", "sort_order")


@admin.register(Destination)
class DestinationAdmin(admin.ModelAdmin):
    list_display = ("name", "country", "city", "is_domestic", "is_active", "is_featured", "sort_order")
    list_filter = ("is_active", "is_featured", "is_domestic", "country", "categories")
    search_fields = ("name", "name_bn", "country__name", "city__name")
    prepopulated_fields = {"slug": ("name",)}
    autocomplete_fields = ("country", "city", "region")
    filter_horizontal = ("categories",)
    inlines = [AttractionInline]
    fieldsets = (
        (None, {"fields": ("name", "name_bn", "slug", "country", "region", "city",
                           "categories", "is_domestic")}),
        (_("Content"), {"fields": ("short_description", "description", "description_bn",
                                   "hero_image", "best_season", "average_temp_c")}),
        (_("Map"), {"fields": ("latitude", "longitude")}),
        (_("Publication"), {"fields": ("is_active", "is_featured", "sort_order")}),
        (_("SEO"), {"fields": ("meta_title", "meta_description")}),
    )


@admin.register(Attraction)
class AttractionAdmin(admin.ModelAdmin):
    list_display = ("name", "destination", "entry_fee", "currency", "is_active")
    list_filter = ("is_active", "destination__country")
    search_fields = ("name", "destination__name")
    autocomplete_fields = ("destination",)
