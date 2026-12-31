"""Destinations: countries, regions, cities, destinations and attractions."""
from __future__ import annotations

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _

from apps.core.enums import ActiveStatus
from apps.core.i18n import localized
from apps.core.models import TimeStampedModel, UUIDModel
from apps.core.validators import validate_public_image


class Country(TimeStampedModel):
    iso2 = models.CharField(max_length=2, unique=True, help_text="ISO 3166-1 alpha-2")
    iso3 = models.CharField(max_length=3, unique=True, blank=True)
    name = models.CharField(max_length=120)
    name_bn = models.CharField(max_length=120, blank=True)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    dial_code = models.CharField(max_length=8, blank=True)
    currency_code = models.CharField(max_length=3, blank=True)
    is_active = models.BooleanField(default=True)
    is_popular = models.BooleanField(default=False)
    sort_order = models.PositiveSmallIntegerField(default=100)

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name_plural = "Countries"

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)[:140]
        super().save(*args, **kwargs)

    @property
    def display_name(self) -> str:
        return localized(self.name, self.name_bn)


class Region(TimeStampedModel):
    """State, province, division or any first-level administrative area."""

    country = models.ForeignKey(Country, on_delete=models.CASCADE, related_name="regions")
    name = models.CharField(max_length=120)
    name_bn = models.CharField(max_length=120, blank=True)
    slug = models.SlugField(max_length=150)
    code = models.CharField(max_length=12, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["country__name", "name"]
        unique_together = [("country", "slug")]

    def __str__(self) -> str:
        return f"{self.name}, {self.country.name}"


class City(TimeStampedModel):
    country = models.ForeignKey(Country, on_delete=models.CASCADE, related_name="cities")
    region = models.ForeignKey(Region, null=True, blank=True, on_delete=models.SET_NULL,
                               related_name="cities")
    name = models.CharField(max_length=120)
    name_bn = models.CharField(max_length=120, blank=True)
    slug = models.SlugField(max_length=150)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    timezone = models.CharField(max_length=64, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        unique_together = [("country", "slug")]
        verbose_name_plural = "Cities"

    def __str__(self) -> str:
        return self.name

    @property
    def display_name(self) -> str:
        return localized(self.name, self.name_bn)


class DestinationCategory(TimeStampedModel):
    name = models.CharField(max_length=80, unique=True)
    name_bn = models.CharField(max_length=80, blank=True)
    slug = models.SlugField(max_length=90, unique=True, blank=True)
    icon = models.CharField(max_length=40, blank=True, help_text="Bootstrap icon name")
    description = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "Destination categories"

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)[:90]
        super().save(*args, **kwargs)

    @property
    def display_name(self) -> str:
        return localized(self.name, self.name_bn)


class Destination(UUIDModel, TimeStampedModel):
    """A bookable place: the unit customers browse and packages reference."""

    name = models.CharField(max_length=140)
    name_bn = models.CharField(max_length=140, blank=True)
    slug = models.SlugField(max_length=160, unique=True, blank=True)
    city = models.ForeignKey(City, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="destinations")
    country = models.ForeignKey(Country, on_delete=models.PROTECT, related_name="destinations")
    region = models.ForeignKey(Region, null=True, blank=True, on_delete=models.SET_NULL,
                               related_name="destinations")
    categories = models.ManyToManyField(DestinationCategory, blank=True,
                                        related_name="destinations")

    short_description = models.CharField(max_length=220, blank=True)
    short_description_bn = models.CharField(max_length=220, blank=True)
    description = models.TextField(blank=True)
    description_bn = models.TextField(blank=True)
    hero_image = models.ImageField(upload_to="destinations/", blank=True, null=True,
                                   validators=[validate_public_image])
    hero_image_alt = models.CharField(
        _("hero image alt text"), max_length=255, blank=True,
        help_text=_("Alt text for the hero image. Leave blank to render an empty alt attribute."),
    )
    hero_image_alt_bn = models.CharField(
        _("hero image alt text (Bengali)"), max_length=255, blank=True,
    )
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    best_season = models.CharField(max_length=80, blank=True)
    average_temp_c = models.SmallIntegerField(null=True, blank=True)
    is_domestic = models.BooleanField(default=True, help_text="Domestic to Bangladesh")
    is_active = models.BooleanField(default=True, db_index=True)
    is_featured = models.BooleanField(default=False)
    sort_order = models.PositiveSmallIntegerField(default=100)

    meta_title = models.CharField(max_length=160, blank=True)
    meta_description = models.CharField(max_length=320, blank=True)
    meta_title_bn = models.CharField(max_length=160, blank=True)
    meta_description_bn = models.CharField(max_length=320, blank=True)

    class Meta:
        ordering = ["sort_order", "name"]
        indexes = [models.Index(fields=["is_active", "is_featured"])]

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)[:160]
        super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        return reverse("destinations:detail", kwargs={"slug": self.slug})

    @property
    def display_name(self) -> str:
        return localized(self.name, self.name_bn)

    @property
    def display_short_description(self) -> str:
        return localized(self.short_description, self.short_description_bn)

    @property
    def display_description(self) -> str:
        return localized(self.description, self.description_bn)

    @property
    def display_meta_title(self) -> str:
        return localized(self.meta_title, self.meta_title_bn).strip() or self.display_name

    @property
    def display_meta_description(self) -> str:
        return (
            localized(self.meta_description, self.meta_description_bn).strip()
            or self.display_short_description
            or self.display_description[:160]
        )

    @property
    def display_hero_alt(self) -> str:
        from apps.core.i18n import localized

        return localized(self.hero_image_alt, self.hero_image_alt_bn)


class Attraction(UUIDModel, TimeStampedModel):
    destination = models.ForeignKey(Destination, on_delete=models.CASCADE,
                                    related_name="attractions")
    name = models.CharField(max_length=140)
    name_bn = models.CharField(max_length=140, blank=True)
    slug = models.SlugField(max_length=160, blank=True)
    description = models.TextField(blank=True)
    entry_fee = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    currency = models.CharField(max_length=3, default="BDT")
    opening_hours = models.CharField(max_length=120, blank=True)
    image = models.ImageField(upload_to="attractions/", blank=True, null=True,
                              validators=[validate_public_image])
    image_alt = models.CharField(
        _("image alt text"), max_length=255, blank=True,
        help_text=_("Alt text for the attraction image. Leave blank to render an empty alt attribute."),
    )
    image_alt_bn = models.CharField(
        _("image alt text (Bengali)"), max_length=255, blank=True,
    )
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    sort_order = models.PositiveSmallIntegerField(default=100)

    class Meta:
        ordering = ["sort_order", "name"]
        unique_together = [("destination", "slug")]

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)[:160]
        super().save(*args, **kwargs)

    @property
    def display_name(self) -> str:
        return localized(self.name, self.name_bn)

    @property
    def display_image_alt(self) -> str:
        from apps.core.i18n import localized

        return localized(self.image_alt, self.image_alt_bn)
