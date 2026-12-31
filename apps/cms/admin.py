"""CMS admin: editorial workflow for travel guides."""
from __future__ import annotations

from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.db.models import Count, Q
from django.urls import reverse
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from apps.core.services import record_audit

from .forms import BlogPostAdminForm
from .models import BlogCategory, BlogPost, Tag


@admin.register(BlogCategory)
class BlogCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "display_order", "is_active", "published_count")
    list_editable = ("display_order", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "name_bn", "slug")
    prepopulated_fields = {"slug": ("name",)}
    ordering = ("display_order", "name")

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            _published_count=Count(
                "posts", filter=Q(posts__status=BlogPost.Status.PUBLISHED), distinct=True
            )
        )

    @admin.display(description=_("Published guides"), ordering="_published_count")
    def published_count(self, obj):
        return obj._published_count


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "published_count")
    search_fields = ("name", "name_bn", "slug")
    prepopulated_fields = {"slug": ("name",)}
    ordering = ("name",)

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            _published_count=Count(
                "posts", filter=Q(posts__status=BlogPost.Status.PUBLISHED), distinct=True
            )
        )

    @admin.display(description=_("Published guides"), ordering="_published_count")
    def published_count(self, obj):
        return obj._published_count


class MissingBlogSeoFilter(admin.SimpleListFilter):
    title = _("SEO metadata")
    parameter_name = "seo"

    def lookups(self, request, model_admin):
        return [
            ("missing_title", _("Missing meta title")),
            ("missing_description", _("Missing meta description")),
            ("missing_title_bn", _("Missing Bengali meta title")),
            ("missing_description_bn", _("Missing Bengali meta description")),
            ("missing_image_alt", _("Missing image alt text")),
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
        if value == "missing_image_alt":
            return queryset.filter(hero_image_alt="", hero_image_alt_bn="")
        if value == "missing_any":
            return queryset.filter(
                Q(meta_title="") | Q(meta_description="")
                | Q(meta_title_bn="") | Q(meta_description_bn="")
            )
        return queryset


@admin.register(BlogPost)
class BlogPostAdmin(admin.ModelAdmin):
    form = BlogPostAdminForm
    list_display = (
        "title", "category", "status", "is_featured", "bengali_reviewed",
        "author", "published_at", "destination_count", "package_count", "view_count",
        "content_completeness_display", "completeness_display",
    )
    list_filter = ("status", "category", "is_featured", "bengali_reviewed", "author",
                   MissingBlogSeoFilter)
    search_fields = (
        "title", "title_bn", "excerpt", "body", "slug",
        "destinations__name", "packages__name",
    )
    date_hierarchy = "published_at"
    ordering = ("-published_at", "-created_at")
    prepopulated_fields = {"slug": ("title",)}
    filter_horizontal = ("tags", "destinations", "packages")
    autocomplete_fields = ("category", "author")
    readonly_fields = (
        "public_id", "reading_minutes", "view_count", "preview_link",
        "hero_image_preview", "published_at", "published_by", "updated_by",
        "bengali_reviewed", "bengali_reviewed_by", "bengali_reviewed_at",
        "created_at", "updated_at", "content_completeness",
    )
    fieldsets = (
        (_("Content"), {
            "fields": ("title", "title_bn", "slug", "excerpt", "excerpt_bn",
                       "category", "tags"),
        }),
        (_("Article body"), {
            "fields": ("body", "body_bn"),
            "description": _(
                "Safe HTML only: headings, paragraphs, lists, links, emphasis and "
                "blockquotes. Scripts, iframes, styles and event handlers are removed."
            ),
        }),
        (_("Featured image"), {
            "fields": ("hero_image", "hero_image_preview", "hero_image_alt",
                       "hero_image_alt_bn"),
        }),
        (_("Related catalogue"), {
            "fields": ("destinations", "packages"),
            "description": _("Only published packages and active destinations appear publicly."),
        }),
        (_("Publishing"), {
            "fields": ("status", "is_featured", "published_at", "published_by",
                       "updated_by", "preview_link"),
        }),
        (_("Bengali editorial review"), {
            "fields": ("bengali_reviewed", "bengali_reviewed_by", "bengali_reviewed_at"),
            "description": _(
                "Bengali copy is shown on /bn/ only after an editor approves it. "
                "Use the “Approve Bengali translation” action; empty Bengali fields "
                "fall back to English."
            ),
        }),
        (_("SEO"), {
            "fields": ("meta_title", "meta_description", "meta_title_bn",
                       "meta_description_bn"),
        }),
        (_("Audit"), {
            "fields": ("public_id", "reading_minutes", "view_count",
                       "content_completeness", "created_at", "updated_at"),
        }),
    )
    actions = (
        "publish_selected", "unpublish_selected", "archive_selected",
        "feature_selected", "unfeature_selected", "approve_bengali_selected",
    )

    def get_queryset(self, request):
        return super().get_queryset(request).select_related(
            "category", "author"
        ).annotate(
            _destination_count=Count("destinations", distinct=True),
            _package_count=Count("packages", distinct=True),
        )

    @admin.display(description=_("Destinations"), ordering="_destination_count")
    def destination_count(self, obj):
        return obj._destination_count

    @admin.display(description=_("Packages"), ordering="_package_count")
    def package_count(self, obj):
        return obj._package_count

    @admin.display(description=_("Content completeness"))
    def content_completeness(self, obj):
        if not obj or not obj.pk:
            return "—"
        errors = obj._publication_errors()
        if not errors:
            return format_html(
                '<span class="text-success">{}</span>', _("Complete")
            )
        return format_html(
            '<span class="text-warning">{}: {}</span>',
            _("Incomplete"), ", ".join(errors.keys()),
        )

    @admin.display(description=_("Content"))
    def content_completeness_display(self, obj):
        if not obj or not obj.pk:
            return "—"
        errors = obj._publication_errors()
        if not errors:
            return "OK"
        return ", ".join(errors.keys())

    completeness = content_completeness
    completeness_display = content_completeness_display

    @admin.display(description=_("Preview"))
    def preview_link(self, obj):
        if not obj or not obj.pk:
            return "—"
        return format_html(
            '<a class="button" href="{}" target="_blank" rel="noopener">'
            "Open staff preview</a>",
            reverse("guides:preview", kwargs={"public_id": obj.public_id}),
        )

    @admin.display(description=_("Current image"))
    def hero_image_preview(self, obj):
        if not obj or not obj.hero_image:
            return "—"
        return format_html(
            '<img src="{}" alt="" style="max-height:120px;max-width:240px;'
            'object-fit:cover;border-radius:8px">',
            obj.hero_image.url,
        )

    def save_model(self, request, obj, form, change):
        if obj._state.adding and not obj.author_id:
            obj.author = request.user
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)

    # -- workflow actions -------------------------------------------------
    def publish_selected(self, request, queryset):
        published = 0
        for guide in queryset.select_related("category"):
            try:
                guide.publish(actor=request.user)
            except ValidationError as exc:
                self.message_user(
                    request,
                    _("“%(title)s” was not published: %(errors)s")
                    % {"title": guide.title, "errors": " ".join(exc.messages)},
                    level=messages.ERROR,
                )
                continue
            record_audit(
                actor=request.user,
                action="cms.guide.publish",
                entity=guide,
                summary=f"Published guide: {guide.title}"[:255],
                after={"status": guide.status, "slug": guide.slug},
                request=request,
            )
            published += 1
        if published:
            self.message_user(
                request,
                _("Published %(count)s guide(s).") % {"count": published},
                level=messages.SUCCESS,
            )

    publish_selected.short_description = _("Publish selected guides")

    def unpublish_selected(self, request, queryset):
        for guide in queryset:
            guide.unpublish(actor=request.user)
            record_audit(
                actor=request.user,
                action="cms.guide.unpublish",
                entity=guide,
                summary=f"Unpublished guide: {guide.title}"[:255],
                after={"status": guide.status},
                request=request,
            )
        self.message_user(
            request,
            _("Moved %(count)s guide(s) back to draft.") % {"count": queryset.count()},
            level=messages.SUCCESS,
        )

    unpublish_selected.short_description = _("Unpublish selected guides")

    def archive_selected(self, request, queryset):
        for guide in queryset:
            guide.archive(actor=request.user)
            record_audit(
                actor=request.user,
                action="cms.guide.archive",
                entity=guide,
                summary=f"Archived guide: {guide.title}"[:255],
                after={"status": guide.status},
                request=request,
            )
        self.message_user(
            request,
            _("Archived %(count)s guide(s).") % {"count": queryset.count()},
            level=messages.SUCCESS,
        )

    archive_selected.short_description = _("Archive selected guides")

    def _set_featured(self, request, queryset, featured: bool):
        for guide in queryset:
            guide.is_featured = featured
            guide.updated_by = request.user
            guide.save(update_fields=["is_featured", "updated_by", "updated_at"])
        action = "cms.guide.feature" if featured else "cms.guide.unfeature"
        for guide in queryset:
            record_audit(
                actor=request.user,
                action=action,
                entity=guide,
                summary=("Featured" if featured else "Unfeatured") + f" guide: {guide.title}",
                after={"is_featured": featured},
                request=request,
            )
        self.message_user(
            request,
            _("%(count)s guide(s) updated.")
            % {"count": queryset.count()},
            level=messages.SUCCESS,
        )

    def feature_selected(self, request, queryset):
        self._set_featured(request, queryset, True)

    feature_selected.short_description = _("Feature selected guides")

    def unfeature_selected(self, request, queryset):
        self._set_featured(request, queryset, False)

    unfeature_selected.short_description = _("Unfeature selected guides")

    def approve_bengali_selected(self, request, queryset):
        for guide in queryset:
            guide.approve_bengali(actor=request.user)
            record_audit(
                actor=request.user,
                action="cms.guide.bengali_approved",
                entity=guide,
                summary=f"Approved Bengali translation: {guide.title}"[:255],
                after={"bengali_reviewed": True},
                request=request,
            )
        self.message_user(
            request,
            _("Approved Bengali translation for %(count)s guide(s).")
            % {"count": queryset.count()},
            level=messages.SUCCESS,
        )

    approve_bengali_selected.short_description = _("Approve Bengali translation")
