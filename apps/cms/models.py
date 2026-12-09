"""Travel-guide CMS: categories, tags and published editorial guides.

This is a deliberately small subset of the CMS design in
``docs/DATABASE_DESIGN.md`` §13. Phase 03B needs article content that links the
commercial catalogue (destinations and packages) to useful travel context; it
does not need a page builder, a media library or a second content app.
"""
from __future__ import annotations

import math

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.html import strip_tags
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _

from apps.core.i18n import localized
from apps.core.models import TimeStampedModel, UUIDModel
from apps.core.validators import validate_public_image

from .sanitizers import sanitize_rich_text


class BlogCategory(TimeStampedModel):
    """Editorial section such as Destination guides or Travel tips."""

    name = models.CharField(max_length=80)
    name_bn = models.CharField(max_length=80, blank=True)
    slug = models.SlugField(max_length=90, unique=True, db_index=True)
    description = models.CharField(max_length=220, blank=True)
    description_bn = models.CharField(max_length=220, blank=True)
    icon = models.CharField(
        max_length=40,
        blank=True,
        help_text="Optional Bootstrap icon class, for example bi-compass.",
    )
    display_order = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "name"]
        verbose_name = _("Guide category")
        verbose_name_plural = _("Guide categories")

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)[:90]
        super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        return reverse("guides:category", kwargs={"slug": self.slug})

    @property
    def display_name(self) -> str:
        return localized(self.name, self.name_bn)

    @property
    def display_description(self) -> str:
        return localized(self.description, self.description_bn)


class Tag(TimeStampedModel):
    """Cross-cutting filter such as beach, family, budget or food."""

    name = models.CharField(max_length=60)
    name_bn = models.CharField(max_length=60, blank=True)
    slug = models.SlugField(max_length=70, unique=True, db_index=True)

    class Meta:
        ordering = ["name"]
        verbose_name = _("Guide tag")
        verbose_name_plural = _("Guide tags")

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)[:70]
        super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        return reverse("guides:tag", kwargs={"slug": self.slug})

    @property
    def display_name(self) -> str:
        return localized(self.name, self.name_bn)


class BlogPostQuerySet(models.QuerySet):
    def published(self) -> "BlogPostQuerySet":
        return self.filter(status=BlogPost.Status.PUBLISHED)


class BlogPost(UUIDModel, TimeStampedModel):
    """A travel guide/article with bilingual editorial fields."""

    class Status(models.TextChoices):
        DRAFT = "DRAFT", _("Draft")
        PUBLISHED = "PUBLISHED", _("Published")
        ARCHIVED = "ARCHIVED", _("Archived")

    slug = models.SlugField(max_length=200, unique=True, db_index=True)
    title = models.CharField(max_length=200)
    title_bn = models.CharField(max_length=200, blank=True)
    excerpt = models.CharField(max_length=320)
    excerpt_bn = models.CharField(max_length=320, blank=True)
    body = models.TextField(help_text="Safe article HTML; scripts and iframes are removed.")
    body_bn = models.TextField(blank=True)

    category = models.ForeignKey(
        BlogCategory, on_delete=models.PROTECT, related_name="posts"
    )
    tags = models.ManyToManyField(Tag, blank=True, related_name="posts")
    destinations = models.ManyToManyField(
        "destinations.Destination", blank=True, related_name="guides"
    )
    packages = models.ManyToManyField(
        "packages.Package", blank=True, related_name="guides"
    )

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="authored_guides",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="updated_guides",
    )

    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.DRAFT, db_index=True
    )
    published_at = models.DateTimeField(null=True, blank=True, db_index=True)
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="published_guides",
    )
    is_featured = models.BooleanField(default=False, db_index=True)
    reading_minutes = models.PositiveSmallIntegerField(default=0, editable=False)
    view_count = models.PositiveIntegerField(default=0, editable=False)

    hero_image = models.ImageField(
        upload_to="guides/%Y/%m/",
        blank=True,
        null=True,
        validators=[validate_public_image],
    )
    hero_image_alt = models.CharField(max_length=255, blank=True)
    hero_image_alt_bn = models.CharField(max_length=255, blank=True)

    meta_title = models.CharField(max_length=160, blank=True)
    meta_description = models.CharField(max_length=320, blank=True)
    meta_title_bn = models.CharField(max_length=160, blank=True)
    meta_description_bn = models.CharField(max_length=320, blank=True)

    # Bengali copy is not exposed on the Bengali storefront until a staff
    # reviewer has approved it. Empty Bengali fields always fall back to English.
    bengali_reviewed = models.BooleanField(default=False)
    bengali_reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="bengali_reviewed_guides",
    )
    bengali_reviewed_at = models.DateTimeField(null=True, blank=True)

    objects = BlogPostQuerySet.as_manager()

    class Meta:
        ordering = ["-published_at", "-created_at"]
        verbose_name = _("Travel guide")
        verbose_name_plural = _("Travel guides")
        indexes = [
            models.Index(fields=["status", "published_at"]),
            models.Index(fields=["category", "status"]),
        ]

    def __str__(self) -> str:
        return self.title

    def _publication_errors(self) -> dict[str, str]:
        errors: dict[str, str] = {}
        required = {
            "title": self.title,
            "slug": self.slug,
            "excerpt": self.excerpt,
            "body": self.body,
            "category": self.category_id,
            "meta_title": self.meta_title,
            "meta_description": self.meta_description,
        }
        for field, value in required.items():
            if not value:
                errors[field] = str(
                    _("%(field)s is required for publication.") % {"field": field}
                )
        if self.hero_image and not self.hero_image_alt.strip():
            errors["hero_image_alt"] = str(
                _("Alt text is required when a featured image is set.")
            )
        return errors

    def clean(self):
        super().clean()
        if self.status == self.Status.PUBLISHED:
            errors = self._publication_errors()
            if errors:
                raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)[:200]
        self.body = sanitize_rich_text(self.body)
        self.body_bn = sanitize_rich_text(self.body_bn)
        self.reading_minutes = self._calculate_reading_minutes()
        if self.status == self.Status.PUBLISHED:
            errors = self._publication_errors()
            if errors:
                raise ValidationError(errors)
            if self.published_at is None:
                self.published_at = timezone.now()
        super().save(*args, **kwargs)

    def _calculate_reading_minutes(self) -> int:
        text = strip_tags(self.body or self.body_bn or "")
        words = len(text.split())
        return max(1, math.ceil(words / 200)) if words else 0

    @property
    def is_published(self) -> bool:
        return self.status == self.Status.PUBLISHED

    def get_absolute_url(self) -> str:
        return reverse("guides:detail", kwargs={"slug": self.slug})

    # -- Bengali review-aware display ------------------------------------
    def _public_text(self, english: str, bengali: str) -> str:
        if not self.bengali_reviewed:
            return english or ""
        return localized(english, bengali)

    @property
    def display_title(self) -> str:
        return self._public_text(self.title, self.title_bn)

    @property
    def display_excerpt(self) -> str:
        return self._public_text(self.excerpt, self.excerpt_bn)

    @property
    def display_body(self) -> str:
        # Sanitise again at render time. Normal saves already clean the body,
        # but this keeps direct database edits from ever reaching ``|safe``.
        return sanitize_rich_text(self._public_text(self.body, self.body_bn))

    @property
    def display_hero_alt(self) -> str:
        return self._public_text(self.hero_image_alt, self.hero_image_alt_bn)

    @property
    def display_meta_title(self) -> str:
        return self._public_text(self.meta_title, self.meta_title_bn) or self.display_title

    @property
    def display_meta_description(self) -> str:
        return (
            self._public_text(self.meta_description, self.meta_description_bn)
            or self.display_excerpt
        )

    @property
    def author_name(self) -> str:
        if self.author:
            return self.author.get_full_name() or self.author.email
        return str(_("Atlas editorial team"))

    # -- editorial workflow ----------------------------------------------
    def publish(self, actor=None) -> None:
        """Publish after validating the fields a public article needs."""
        if not self.slug:
            self.slug = slugify(self.title)[:200]
        errors = self._publication_errors()
        if errors:
            raise ValidationError(list(errors.values()))
        self.status = self.Status.PUBLISHED
        if self.published_at is None:
            self.published_at = timezone.now()
        if actor is not None and getattr(actor, "is_authenticated", False):
            self.published_by = actor
        self.save()

    def unpublish(self, actor=None) -> None:
        self.status = self.Status.DRAFT
        if actor is not None and getattr(actor, "is_authenticated", False):
            self.updated_by = actor
        self.save()

    def archive(self, actor=None) -> None:
        self.status = self.Status.ARCHIVED
        if actor is not None and getattr(actor, "is_authenticated", False):
            self.updated_by = actor
        self.save()

    def approve_bengali(self, actor=None) -> None:
        self.bengali_reviewed = True
        self.bengali_reviewed_at = timezone.now()
        if actor is not None and getattr(actor, "is_authenticated", False):
            self.bengali_reviewed_by = actor
            self.updated_by = actor
        self.save()
