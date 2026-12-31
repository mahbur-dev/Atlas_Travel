"""Package admin: versioned composition, costing and the pricing workspace."""
from __future__ import annotations

from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.db.models import Count, Q
from django.urls import reverse
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from apps.core.admin_mixins import InternalCostAdminMixin
from apps.core.services import record_audit

from .immutability import IMMUTABLE_VERSION_STATUSES, PACKAGE_CONTENT_FIELDS
from .forms import PackageAdminForm
from .models import (
    CostSheetStatus,
    Package,
    PackageActivityComponent,
    PackageCategory,
    PackageCostComponent,
    PackageCostSheet,
    PackageDay,
    PackageDeparture,
    PackageGuideComponent,
    PackageHotelComponent,
    PackageMealComponent,
    PackagePricing,
    PackageTransportComponent,
    PackageVersion,
    PricingOverrideLog,
    VersionStatus,
)


class PublishedVersionInlineGuard:
    """Published versions are read-only in the admin: no add, change or delete."""

    def _parent(self, obj):
        return obj

    def has_add_permission(self, request, obj=None):
        parent = self._parent(obj)
        if parent is not None and getattr(parent, "status", None) in IMMUTABLE_VERSION_STATUSES:
            return False
        return super().has_add_permission(request, obj)

    def has_change_permission(self, request, obj=None):
        parent = self._parent(obj)
        if parent is not None and getattr(parent, "status", None) in IMMUTABLE_VERSION_STATUSES:
            return False
        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        parent = self._parent(obj)
        if parent is not None and getattr(parent, "status", None) in IMMUTABLE_VERSION_STATUSES:
            return False
        return super().has_delete_permission(request, obj)


class PackageDayInline(PublishedVersionInlineGuard, admin.StackedInline):
    model = PackageDay
    extra = 0
    fields = ("day_number", "title", "title_bn", "description", "description_bn",
              "meals_included", "overnight_at", "notes")
    help_texts = {
        "meals_included": "List of meals included on this day, for example ['breakfast', 'dinner'].",
        "overnight_at": "Where the party stays overnight, for example 'Dhaka' or 'Cox's Bazar'.",
        "notes": "Short editorial note shown to customers, for example 'Early start'.",
    }


class PackageHotelInline(PublishedVersionInlineGuard, InternalCostAdminMixin, admin.TabularInline):
    model = PackageHotelComponent
    extra = 0
    fields = ("day_from", "day_to", "hotel", "room_type", "rooms", "meal_plan",
              "cost_per_night", "currency")


class PackageTransportInline(PublishedVersionInlineGuard, InternalCostAdminMixin, admin.TabularInline):
    model = PackageTransportComponent
    extra = 0


class PackageMealInline(PublishedVersionInlineGuard, InternalCostAdminMixin, admin.TabularInline):
    model = PackageMealComponent
    extra = 0


class PackageGuideInline(PublishedVersionInlineGuard, InternalCostAdminMixin, admin.TabularInline):
    model = PackageGuideComponent
    extra = 0


class PackageActivityInline(PublishedVersionInlineGuard, InternalCostAdminMixin, admin.TabularInline):
    model = PackageActivityComponent
    extra = 0


@admin.register(PackageCategory)
class PackageCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "sort_order")
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


class MissingPackageSeoFilter(admin.SimpleListFilter):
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


class PackageReadinessFilter(admin.SimpleListFilter):
    title = _("Publish readiness")
    parameter_name = "readiness"

    def lookups(self, request, model_admin):
        return [
            ("ready", _("Ready to publish")),
            ("incomplete", _("Incomplete")),
        ]

    def queryset(self, request, queryset):
        from .readiness import version_readiness

        value = self.value()
        if value not in ("ready", "incomplete"):
            return queryset
        ready_ids = []
        for package in queryset:
            version = package.versions.order_by("-version_number").first()
            if version is None:
                is_ready = False
            else:
                try:
                    is_ready = bool(version_readiness(version).get("ready"))
                except Exception:  # pragma: no cover - defensive
                    is_ready = False
            if (value == "ready") == is_ready:
                ready_ids.append(package.pk)
        return queryset.filter(pk__in=ready_ids)


@admin.register(Package)
class PackageAdmin(admin.ModelAdmin):
    form = PackageAdminForm
    list_display = ("name", "code", "category", "package_type", "status", "current_version",
                    "versions_count", "from_price_display", "is_featured", "is_sample",
                    "seo_completeness_display", "publish_readiness_display",
                    "readiness_display")
    list_filter = ("status", "package_type", "category", "is_featured", "is_sample",
                   MissingPackageSeoFilter, PackageReadinessFilter)
    actions = ("mark_as_sample", "unmark_as_sample")
    search_fields = ("name", "name_bn", "code", "summary", "summary_bn")
    prepopulated_fields = {"slug": ("name",)}
    autocomplete_fields = ("destinations",)
    # Status and the live version are owned by PackageVersion.publish(); editing
    # them by hand could expose an unpublished draft (audit finding E).
    readonly_fields = ("public_id", "status", "current_version", "published_at",
                       "created_at", "updated_at", "seo_completeness",
                       "publish_readiness")
    fieldsets = (
        ("Identity", {"fields": ("name", "name_bn", "slug", "code", "category",
                                 "package_type", "summary", "hero_image",
                                 "hero_image_alt", "hero_image_alt_bn")}),
        ("Content", {"fields": ("description", "description_bn", "highlights",
                                "inclusions", "exclusions", "terms",
                                "cancellation_policy")}),
        ("Publishing", {"fields": ("status", "current_version", "destinations",
                                   "is_featured", "is_sample", "sort_order", "published_at",
                                   "publish_readiness")}),
        ("SEO", {"fields": ("meta_title", "meta_title_bn", "meta_description",
                       "meta_description_bn", "seo_completeness"),
                 "description": _(
                     "Meta title and description improve search results. Leave them "
                     "blank to fall back to the package name and summary. Warnings "
                     "only: missing metadata does not block publication."
                 )}),
        ("Audit", {"fields": ("public_id", "created_at", "updated_at")}),
    )

    @admin.display(description=_("SEO completeness"))
    def seo_completeness(self, obj):
        if not obj or not obj.pk:
            return "—"
        if getattr(obj, "status", None) != "PUBLISHED":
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

    @admin.display(description=_("SEO"))
    def seo_completeness_display(self, obj):
        if getattr(obj, "status", None) != "PUBLISHED":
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

    def _package_readiness_version(self, obj):
        try:
            versions = list(obj.versions.all())
        except Exception:
            versions = []
        if not versions:
            return None
        return max(versions, key=lambda v: getattr(v, "version_number", 0))

    @admin.display(description=_("Publish readiness"))
    def publish_readiness(self, obj):
        if not obj or not obj.pk:
            return "—"
        from .readiness import version_readiness

        version = self._package_readiness_version(obj)
        if version is None:
            return format_html(
                '<span class="text-warning">{}</span>', _("No versions")
            )
        try:
            result = version_readiness(version, user=None)
        except Exception as exc:  # pragma: no cover - defensive
            return format_html(
                '<span class="text-danger">{}</span>', str(exc)
            )
        if result.get("ready"):
            return format_html(
                '<span class="text-success">{}</span>', _("Ready")
            )
        problems = result.get("problems") or []
        return format_html(
            '<span class="text-warning">{}: {}</span>',
            _("Incomplete"), ", ".join(problems),
        )

    @admin.display(description=_("Publish readiness"))
    def publish_readiness_display(self, obj):
        if not obj or not obj.pk:
            return "—"
        from .readiness import version_readiness

        version = self._package_readiness_version(obj)
        if version is None:
            return "No versions"
        try:
            result = version_readiness(version, user=None)
        except Exception:  # pragma: no cover - defensive
            return "Error"
        problems = result.get("problems") or []
        if not problems:
            return "OK"
        return ", ".join(problems)

    readiness = publish_readiness
    readiness_display = publish_readiness_display

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        record_audit(
            actor=request.user,
            action="packages.package." + ("create" if not change else "update"),
            entity=obj,
            summary=("Created" if not change else "Updated") + f" package: {obj.name}"[:255],
            after={
                "name": obj.name,
                "status": obj.status,
                "has_meta_title": bool((obj.meta_title or "").strip()),
                "has_meta_description": bool((obj.meta_description or "").strip()),
                "has_hero_image": bool(obj.hero_image),
            },
            request=request,
        )

    def get_queryset(self, request):
        from django.db.models import Prefetch

        from .models import PackageVersion

        qs = super().get_queryset(request).annotate(_versions=Count("versions"))
        return qs.prefetch_related(
            Prefetch(
                "versions",
                queryset=PackageVersion.objects.order_by("-version_number")
                .select_related("cost_sheet", "cost_sheet__pricing")
                .prefetch_related(
                    "days", "hotel_components", "cost_sheet__components"
                ),
            )
        )

    def get_prepopulated_fields(self, request, obj=None):
        """Disable slug prepopulation once content is frozen (slug becomes readonly)."""
        if obj is not None and obj.versions.filter(
            status__in=IMMUTABLE_VERSION_STATUSES
        ).exists():
            return {}
        return super().get_prepopulated_fields(request, obj)

    def get_readonly_fields(self, request, obj=None):
        """Freeze customer-visible content once a version is published or archived.

        Versioning strategy: Package is stable identity; content belongs to the
        published version. Editing content would silently change what historical
        bookings bought, so a new version is required instead.
        """
        readonly = list(super().get_readonly_fields(request, obj))
        if obj is not None and obj.versions.filter(
            status__in=IMMUTABLE_VERSION_STATUSES
        ).exists():
            names = {
                field.replace("category_id", "category")
                for field in PACKAGE_CONTENT_FIELDS
            }
            readonly += [name for name in sorted(names) if name not in readonly]
            readonly.append("destinations")
        return readonly

    @admin.display(description="Versions", ordering="_versions")
    def versions_count(self, obj):
        return obj._versions

    @admin.display(description="From (B2C)")
    def from_price_display(self, obj):
        price = obj.from_price
        return f"{price:,.2f} BDT" if price else "—"

    @admin.action(description="Mark selected packages as sample catalogue")
    def mark_as_sample(self, request, queryset):
        updated = queryset.update(is_sample=True)
        self.message_user(request, f"Marked {updated} package(s) as sample.")

    @admin.action(description="Unmark selected packages as sample catalogue")
    def unmark_as_sample(self, request, queryset):
        updated = queryset.update(is_sample=False)
        self.message_user(request, f"Unmarked {updated} package(s) as sample.")


@admin.register(PackageVersion)
class PackageVersionAdmin(admin.ModelAdmin):
    list_display = ("package", "version_number", "status", "duration_days", "party_adults",
                    "party_children", "party_rooms", "seat_capacity", "published_at")
    list_filter = ("status",)
    search_fields = ("package__name", "package__code", "change_summary")
    readonly_fields = ("public_id", "published_at", "published_by", "created_at",
                       "updated_at", "is_default")
    inlines = [PackageDayInline, PackageHotelInline, PackageTransportInline,
               PackageMealInline, PackageGuideInline, PackageActivityInline]
    fieldsets = (
        ("Version", {"fields": ("package", "version_number", "status", "change_summary")}),
        ("Party profile", {"fields": ("party_adults", "party_children", "party_rooms",
                                      "duration_days", "seat_capacity")}),
        ("Pricing basis", {"fields": ("price_book", "tax_pct")}),
        ("Publishing", {"fields": ("published_at", "published_by", "is_default")}),
        ("Audit", {"fields": ("public_id", "created_at", "updated_at")}),
    )
    actions = ("publish_versions", "archive_versions")

    def get_readonly_fields(self, request, obj=None):
        readonly = list(super().get_readonly_fields(request, obj))
        if obj is not None and obj.status in IMMUTABLE_VERSION_STATUSES:
            readonly += [field.name for field in PackageVersion._meta.fields]
        return readonly

    def has_delete_permission(self, request, obj=None):
        if obj is not None and obj.status in IMMUTABLE_VERSION_STATUSES:
            return False
        return super().has_delete_permission(request, obj)

    @admin.action(description="Publish selected draft versions")
    def publish_versions(self, request, queryset):
        """Publish through the model so the package flips to PUBLISHED too."""
        published = 0
        for version in queryset.filter(status=VersionStatus.DRAFT):
            try:
                version.publish(request.user)
            except ValidationError as exc:
                self.message_user(request, f"{version}: {' '.join(exc.messages)}",
                                  messages.ERROR)
            else:
                record_audit(
                    actor=request.user,
                    action="packages.version.publish",
                    entity=version,
                    summary=f"Published version: {version}"[:255],
                    after={"status": version.status, "package": version.package.slug},
                    request=request,
                )
                published += 1
        self.message_user(request, f"{published} version(s) published.", messages.SUCCESS)

    @admin.action(description="Archive selected published versions")
    def archive_versions(self, request, queryset):
        """Archive through the model so the archived state is re-checked."""
        archived = 0
        for version in queryset.filter(status=VersionStatus.PUBLISHED):
            try:
                version.archive()
            except ValidationError as exc:
                self.message_user(request, f"{version}: {' '.join(exc.messages)}",
                                  messages.ERROR)
            else:
                record_audit(
                    actor=request.user,
                    action="packages.version.archive",
                    entity=version,
                    summary=f"Archived version: {version}"[:255],
                    after={"status": version.status},
                    request=request,
                )
                archived += 1
        self.message_user(request, f"{archived} version(s) archived.", messages.SUCCESS)


class PackageCostComponentInline(InternalCostAdminMixin, admin.TabularInline):
    model = PackageCostComponent
    extra = 0
    fields = ("component_type", "description", "quantity", "unit_cost", "amount", "currency",
              "converted_amount", "fx_rate_value", "is_manual_override", "override_reason")
    readonly_fields = ("calculated_amount", "fx_rate_date")

    def _frozen(self, obj) -> bool:
        return bool(obj and getattr(obj.version, "status", None)
                    in IMMUTABLE_VERSION_STATUSES)

    def has_add_permission(self, request, obj=None):
        return not self._frozen(obj) and super().has_add_permission(request, obj)

    def has_change_permission(self, request, obj=None):
        return not self._frozen(obj) and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        if self._frozen(obj):
            return False
        return request.user.has_perm("packages.change_packagescostsheet")


@admin.register(PackageCostSheet)
class PackageCostSheetAdmin(admin.ModelAdmin):
    list_display = ("version", "currency", "status", "calculated_cost", "manual_adjustment",
                    "final_cost", "markup_pct", "computed_at")
    list_filter = ("status", "currency")
    search_fields = ("version__package__name", "version__package__code")
    readonly_fields = ("public_id", "calculated_cost", "final_cost", "computed_at",
                       "approved_by", "approved_at", "created_at", "updated_at")
    inlines = [PackageCostComponentInline]
    actions = ("recalculate", "approve")

    def get_readonly_fields(self, request, obj=None):
        readonly = list(super().get_readonly_fields(request, obj))
        if obj is not None and obj.version.status in IMMUTABLE_VERSION_STATUSES:
            readonly += [field.name for field in PackageCostSheet._meta.fields]
        return readonly

    def save_related(self, request, form, formsets, change):
        """Turn inline manual overrides into audited PricingOverrideLog rows."""
        super().save_related(request, form, formsets, change)
        sheet = form.instance
        from django.utils import timezone

        from .costing import recalculate_totals

        logged = False
        for component in sheet.components.filter(is_manual_override=True,
                                                 override_at__isnull=True):
            if not component.override_reason:
                self.message_user(
                    request,
                    "Override without a reason was ignored for "
                    f"{component.description or component.pk}.",
                    messages.WARNING,
                )
                component.is_manual_override = False
                component.save(update_fields=["is_manual_override", "updated_at"])
                continue
            previous = component.calculated_amount or component.converted_amount
            component.override_by = request.user
            component.override_at = timezone.now()
            component.save(update_fields=["override_by", "override_at", "updated_at"])
            PricingOverrideLog.objects.create(
                cost_sheet=sheet, component=component, field="component_cost",
                previous_value=str(previous), new_value=str(component.converted_amount),
                reason=component.override_reason, actor=request.user,
            )
            logged = True
        if logged:
            recalculate_totals(sheet, actor=request.user)

    @admin.action(description="Recalculate selected cost sheets")
    def recalculate(self, request, queryset):
        from .costing import recalculate_totals

        for sheet in queryset:
            try:
                recalculate_totals(sheet, actor=request.user)
            except ValidationError as exc:
                self.message_user(request, f"{sheet}: {' '.join(exc.messages)}", messages.ERROR)
        self.message_user(request, f"{queryset.count()} sheet(s) processed.", messages.SUCCESS)

    @admin.action(description="Approve selected cost sheets")
    def approve(self, request, queryset):
        from django.utils import timezone

        updated = queryset.update(status=CostSheetStatus.APPROVED, approved_by=request.user,
                                  approved_at=timezone.now())
        self.message_user(request, f"{updated} sheet(s) approved.", messages.SUCCESS)


@admin.register(PackagePricing)
class PackagePricingAdmin(InternalCostAdminMixin, admin.ModelAdmin):
    """The pricing workspace: cost, margin, B2C and B2B in one screen."""

    list_display = ("sheet_version", "currency", "calculated_selling_price",
                    "b2c_selling_price", "b2b_selling_price", "margin_display", "approved_by")
    list_filter = ("currency",)
    search_fields = ("cost_sheet__version__package__name",)
    readonly_fields = ("calculated_selling_price", "margin_readout", "created_at", "updated_at")
    fields = ("cost_sheet", "currency", "calculated_selling_price", "b2c_selling_price",
              "b2b_selling_price", "b2b_floor_price", "price_override_reason",
              "margin_readout", "approved_by", "approved_at")

    def get_readonly_fields(self, request, obj=None):
        readonly = list(super().get_readonly_fields(request, obj))
        if obj is not None and obj.cost_sheet.version.status in IMMUTABLE_VERSION_STATUSES:
            readonly += [field.name for field in PackagePricing._meta.fields]
        return readonly

    @admin.display(description="Version")
    def sheet_version(self, obj):
        return str(obj.cost_sheet.version)

    @admin.display(description="Margin")
    def margin_display(self, obj):
        from .costing import margin_status

        status = margin_status(obj.cost_sheet)
        return format_html("{}% <span class='help'>{}</span>",
                           status["margin_pct"], status["band"])

    @admin.display(description="Margin analysis")
    def margin_readout(self, obj):
        from .costing import margin_status

        if not obj.cost_sheet_id:
            return "—"
        status = margin_status(obj.cost_sheet)
        link = reverse("admin:packages_packagescostsheet_change", args=[obj.cost_sheet_id])
        return format_html(
            "Cost {} · selling {} · margin {}% ({}) — "
            "<a href='{}'>open cost sheet</a>",
            f"{obj.cost_sheet.final_cost:,.2f}",
            f"{obj.b2c_selling_price:,.2f}",
            status["margin_pct"],
            status["band"],
            link,
        )


@admin.register(PricingOverrideLog)
class PricingOverrideLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "cost_sheet", "component", "field", "previous_value",
                    "new_value", "actor", "reason")
    list_filter = ("field",)
    search_fields = ("reason", "field")
    readonly_fields = [f.name for f in PricingOverrideLog._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(PackageDeparture)
class PackageDepartureAdmin(admin.ModelAdmin):
    list_display = ("version", "departure_date", "return_date", "status", "seat_capacity",
                    "booked_seats", "held_seats", "seats_available", "price_override")
    list_filter = ("status",)
    search_fields = ("version__package__name",)
    date_hierarchy = "departure_date"
    autocomplete_fields = ("version",)
    readonly_fields = ("public_id", "created_at", "updated_at")


@admin.register(PackageCostComponent)
class PackageCostComponentAdmin(InternalCostAdminMixin, admin.ModelAdmin):
    list_display = ("cost_sheet", "component_type", "description", "amount", "currency",
                    "converted_amount", "is_manual_override", "override_by")
    list_filter = ("component_type", "currency", "is_manual_override")
    search_fields = ("description",)
