"""Traveller community: clearly-marked DEMO customer profiles and experiences.

This app holds editorial/demo content only. It never creates login accounts,
bookings or payments, and every record is flagged ``is_demo=True`` so it cannot
be mistaken for a verified customer.
"""
from __future__ import annotations

from django.db import models
from django.urls import reverse
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _

from apps.core.i18n import localized
from apps.core.models import TimeStampedModel, UUIDModel
from apps.core.validators import validate_public_image
from apps.destinations.models import Destination


class DemoCustomerProfile(UUIDModel, TimeStampedModel):
    """A clearly identified DEMO customer profile (not a real account)."""

    class TravelStyle(models.TextChoices):
        BUDGET = "BUDGET", _("Budget")
        COMFORT = "COMFORT", _("Comfort")
        LUXURY = "LUXURY", _("Luxury")
        FAMILY = "FAMILY", _("Family")
        SOLO = "SOLO", _("Solo")
        GROUP = "GROUP", _("Group")

    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True, db_index=True, blank=True)
    country = models.CharField(max_length=80, blank=True)
    bio = models.TextField(blank=True)
    bio_bn = models.TextField(blank=True)
    travel_interests = models.JSONField(default=list, blank=True)
    travel_interests_bn = models.JSONField(default=list, blank=True)
    travel_style = models.CharField(
        max_length=12, choices=TravelStyle.choices, default=TravelStyle.COMFORT
    )
    visited_destinations = models.ManyToManyField(
        Destination, blank=True, related_name="demo_visitors"
    )
    avatar = models.ImageField(
        upload_to="community/profiles/%Y/%m/",
        blank=True,
        null=True,
        validators=[validate_public_image],
    )
    avatar_alt = models.CharField(max_length=255, blank=True)
    avatar_alt_bn = models.CharField(max_length=255, blank=True)
    is_demo = models.BooleanField(default=True, db_index=True, editable=False)
    is_featured = models.BooleanField(default=False, db_index=True)
    sample_travel_history = models.TextField(blank=True)
    sample_travel_history_bn = models.TextField(blank=True)
    experience_summary = models.TextField(blank=True)
    experience_summary_bn = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name = _("Demo customer profile")
        verbose_name_plural = _("Demo customer profiles")

    def __str__(self) -> str:
        return f"{self.name} (DEMO)"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)[:140]
        super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        return reverse("community:profile_detail", kwargs={"slug": self.slug})

    @property
    def display_name(self) -> str:
        return self.name

    @property
    def display_bio(self) -> str:
        return localized(self.bio, self.bio_bn)

    @property
    def display_interests(self) -> list:
        from apps.core.i18n import localized_list
        return localized_list(self.travel_interests or [], self.travel_interests_bn or [])

    @property
    def display_avatar_alt(self) -> str:
        return localized(self.avatar_alt, self.avatar_alt_bn) or self.name

    @property
    def display_history(self) -> str:
        return localized(self.sample_travel_history, self.sample_travel_history_bn)

    @property
    def display_experience_summary(self) -> str:
        return localized(self.experience_summary, self.experience_summary_bn)


class TravellerExperience(UUIDModel, TimeStampedModel):
    """A clearly marked DEMO traveller experience/story."""

    class TravelType(models.TextChoices):
        LEISURE = "LEISURE", _("Leisure")
        FAMILY = "FAMILY", _("Family")
        HONEYMOON = "HONEYMOON", _("Honeymoon")
        ADVENTURE = "ADVENTURE", _("Adventure")
        CULTURAL = "CULTURAL", _("Cultural")
        BUSINESS = "BUSINESS", _("Business")

    profile = models.ForeignKey(
        DemoCustomerProfile, on_delete=models.CASCADE, related_name="experiences"
    )
    destination = models.ForeignKey(
        Destination, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="traveller_experiences",
    )
    title = models.CharField(max_length=180)
    title_bn = models.CharField(max_length=180, blank=True)
    story = models.TextField()
    story_bn = models.TextField(blank=True)
    travel_date = models.DateField(null=True, blank=True)
    travel_type = models.CharField(
        max_length=12, choices=TravelType.choices, default=TravelType.LEISURE
    )
    image = models.ImageField(
        upload_to="community/experiences/%Y/%m/",
        blank=True,
        null=True,
        validators=[validate_public_image],
    )
    image_alt = models.CharField(max_length=255, blank=True)
    image_alt_bn = models.CharField(max_length=255, blank=True)
    is_demo = models.BooleanField(default=True, db_index=True, editable=False)
    is_featured = models.BooleanField(default=False, db_index=True)
    meta_title = models.CharField(max_length=160, blank=True)
    meta_description = models.CharField(max_length=320, blank=True)
    meta_title_bn = models.CharField(max_length=160, blank=True)
    meta_description_bn = models.CharField(max_length=320, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("Traveller experience")
        verbose_name_plural = _("Traveller experiences")

    def __str__(self) -> str:
        return f"{self.title} (DEMO)"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        return reverse("community:experience_detail", kwargs={"public_id": self.public_id})

    @property
    def slug(self) -> str:
        # Experiences are addressed by public_id; expose a stable-ish slug for templates.
        return str(self.public_id)

    @property
    def display_title(self) -> str:
        return localized(self.title, self.title_bn)

    @property
    def display_story(self) -> str:
        return localized(self.story, self.story_bn)

    @property
    def display_image_alt(self) -> str:
        return localized(self.image_alt, self.image_alt_bn) or self.display_title

    @property
    def display_meta_title(self) -> str:
        return localized(self.meta_title, self.meta_title_bn).strip() or self.display_title

    @property
    def display_meta_description(self) -> str:
        return (
            localized(self.meta_description, self.meta_description_bn).strip()
            or self.display_story[:160]
        )


class ExperienceImage(UUIDModel, TimeStampedModel):
    """A gallery image attached to a traveller experience."""

    experience = models.ForeignKey(
        TravellerExperience, on_delete=models.CASCADE, related_name="gallery"
    )
    image = models.ImageField(
        upload_to="community/experiences/gallery/%Y/%m/",
        validators=[validate_public_image],
    )
    alt = models.CharField(max_length=255, blank=True)
    alt_bn = models.CharField(max_length=255, blank=True)
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "created_at"]
        verbose_name = _("Experience image")
        verbose_name_plural = _("Experience images")

    def __str__(self) -> str:
        return f"Image for {self.experience.title}"

    @property
    def display_alt(self) -> str:
        return localized(self.alt, self.alt_bn) or self.experience.display_title
