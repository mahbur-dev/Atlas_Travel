from django.contrib import admin
from django.db.models import Count, Q
from django.urls import reverse
from django.utils.html import format_html, format_html_join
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
    fields = ("name", "name_bn", "description", "image", "entry_fee", "currency",
              "opening_hours", "is_active", "sort_order")


@admin.register(Destination)
class DestinationAdmin(admin.ModelAdmin):
    list_display = ("name", "country", "city", "is_domestic", "is_active", "is_featured",
                    "package_count_display", "sort_order")
    list_filter = ("is_active", "is_featured", "is_domestic", "country", "categories")
    search_fields = ("name", "name_bn", "country__name", "city__name")
    prepopulated_fields = {"slug": ("name",)}
    autocomplete_fields = ("country", "city", "region")
    filter_horizontal = ("categories",)
    inlines = [AttractionInline]
    readonly_fields = ("hero_image_preview", "published_packages")
    fieldsets = (
        (None, {"fields": ("name", "name_bn", "slug", "country", "region", "city",
                           "categories", "is_domestic")}),
        (_("Content"), {"fields": ("short_description", "short_description_bn",
                                   "description", "description_bn", "hero_image",
                                   "hero_image_preview", "best_season", "average_temp_c")}),
        (_("Map"), {"fields": ("latitude", "longitude")}),
        (_("Publication"), {"fields": ("is_active", "is_featured", "sort_order")}),
        (_("Related packages"), {"fields": ("published_packages",)}),
        (_("SEO"), {"fields": ("meta_title", "meta_description")}),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            _package_count=Count(
                "packages",
                filter=Q(
                    packages__status="PUBLISHED",
                    packages__current_version__status="PUBLISHED",
                ),
                distinct=True,
            )
        )

    @admin.display(description=_("Packages"), ordering="_package_count")
    def package_count_display(self, obj):
        return obj._package_count

    @admin.display(description=_("Current hero image"))
    def hero_image_preview(self, obj):
        if obj and obj.hero_image:
            return format_html(
                '<img src="{}" alt="" style="max-width:320px;height:auto;border-radius:8px">',
                obj.hero_image.url,
            )
        return _("No image uploaded")

    @admin.display(description=_("Published packages"))
    def published_packages(self, obj):
        if not obj or not obj.pk:
            return _("Save the destination first.")
        from apps.packages.services import package_queryset

        packages = package_queryset().filter(destinations=obj).order_by("sort_order", "name")[:10]
        if not packages:
            return _("No published packages linked to this destination.")
        return format_html_join(
            "",
            '<a href="{}">{}</a><br>',
            (
                (reverse("admin:packages_package_change", args=[package.pk]), package.name)
                for package in packages
            ),
        )


@admin.register(Attraction)
class AttractionAdmin(admin.ModelAdmin):
    list_display = ("name", "destination", "entry_fee", "currency", "is_active")
    list_filter = ("is_active", "destination__country")
    search_fields = ("name", "destination__name")
    autocomplete_fields = ("destination",)
