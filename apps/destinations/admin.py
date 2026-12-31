from django.contrib import admin
from django.db.models import Count, Q
from django.urls import reverse
from apps.core.services import record_audit
from django.utils.html import format_html, format_html_join
from django.utils.translation import gettext_lazy as _

from .forms import AttractionAdminForm, DestinationAdminForm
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
    form = AttractionAdminForm
    extra = 0
    fields = ("name", "name_bn", "description", "image", "image_alt", "image_alt_bn",
              "entry_fee", "currency", "opening_hours", "is_active", "sort_order")


class MissingDestinationSeoFilter(admin.SimpleListFilter):
    title = _("SEO metadata")
    parameter_name = "seo"

    def lookups(self, request, model_admin):
        return [
            ("missing_title", _("Missing meta title")),
            ("missing_description", _("Missing meta description")),
            ("missing_title_bn", _("Missing Bengali meta title")),
            ("missing_description_bn", _("Missing Bengali meta description")),
            ("missing_name_bn", _("Missing Bengali name")),
            ("missing_image_alt", _("Missing image alt text")),
            ("missing_any", _("Missing any SEO field")),
            ("missing_hero", _("Missing hero image")),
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
            return queryset.filter(hero_image_alt="", hero_image_alt_bn="")
        if value == "missing_any":
            return queryset.filter(
                Q(meta_title="") | Q(meta_description="")
                | Q(meta_title_bn="") | Q(meta_description_bn="")
                | Q(name_bn="")
            )
        if value == "missing_hero":
            return queryset.filter(hero_image="")
        return queryset


@admin.register(Destination)
class DestinationAdmin(admin.ModelAdmin):
    form = DestinationAdminForm
    list_display = ("name", "country", "city", "is_domestic", "is_active", "is_featured",
                    "package_count_display", "sort_order", "seo_completeness_display")
    list_filter = ("is_active", "is_featured", "is_domestic", "country", "categories",
                   MissingDestinationSeoFilter)
    search_fields = ("name", "name_bn", "country__name", "city__name")
    prepopulated_fields = {"slug": ("name",)}
    autocomplete_fields = ("country", "city", "region")
    filter_horizontal = ("categories",)
    inlines = [AttractionInline]
    readonly_fields = ("hero_image_preview", "published_packages", "seo_completeness")
    fieldsets = (
        (None, {"fields": ("name", "name_bn", "slug", "country", "region", "city",
                           "categories", "is_domestic")}),
        (_("Content"), {"fields": ("short_description", "short_description_bn",
                                   "description", "description_bn", "hero_image",
                                   "hero_image_preview", "hero_image_alt",
                                   "hero_image_alt_bn", "best_season", "average_temp_c")}),
        (_("Map"), {"fields": ("latitude", "longitude")}),
        (_("Publication"), {"fields": ("is_active", "is_featured", "sort_order")}),
        (_("Related packages"), {"fields": ("published_packages",)}),
        (_("SEO"), {"fields": ("meta_title", "meta_title_bn", "meta_description",
                       "meta_description_bn", "seo_completeness"),
                    "description": _(
                        "Meta title and description improve search results. Leave them "
                        "blank to fall back to the destination name and description. "
                        "Warnings only: missing metadata does not block activation."
                    )}),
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

    @admin.display(description=_("SEO completeness"))
    def seo_completeness(self, obj):
        if not obj or not obj.pk:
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
        if not obj.hero_image:
            missing.append(str(_("hero image")))
        if not (obj.name_bn or "").strip():
            missing.append(str(_("Bengali name")))
        if missing:
            return format_html(
                '<span class="text-warning">{}: {}</span>',
                _("Incomplete"), ", ".join(missing),
            )
        return format_html('<span class="text-success">{}</span>', _("Complete"))

    @admin.display(description=_("SEO"), ordering="meta_title")
    def seo_completeness_display(self, obj):
        if not getattr(obj, "is_active", True):
            return "N/A — Not Public"
        missing = []
        if not (obj.meta_title or "").strip():
            missing.append("title")
        if not (obj.meta_description or "").strip():
            missing.append("description")
        if not (obj.meta_title_bn or "").strip():
            missing.append("title_bn")
        if not (obj.meta_description_bn or "").strip():
            missing.append("description_bn")
        if not obj.hero_image:
            missing.append("image")
        return ", ".join(missing) if missing else "OK"

    def save_model(self, request, obj, form, change):
        before = None
        if change and obj.pk:
            before = {
                "name": obj.name,
                "is_active": obj.is_active,
                "is_featured": obj.is_featured,
            }
        super().save_model(request, obj, form, change)
        record_audit(
            actor=request.user,
            action="destinations.destination." + ("create" if not change else "update"),
            entity=obj,
            summary=("Created" if not change else "Updated") + f" destination: {obj.name}"[:255],
            before=before or {},
            after={
                "name": obj.name,
                "is_active": obj.is_active,
                "is_featured": obj.is_featured,
                "has_meta_title": bool((obj.meta_title or "").strip()),
                "has_meta_description": bool((obj.meta_description or "").strip()),
                "has_hero_image": bool(obj.hero_image),
            },
            request=request,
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
    form = AttractionAdminForm
    list_display = ("name", "destination", "entry_fee", "currency", "is_active")
    list_filter = ("is_active", "destination__country")
    search_fields = ("name", "destination__name")
    autocomplete_fields = ("destination",)
