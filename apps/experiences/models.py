"""Guides, activities, experiences and restaurants used by packages."""
from __future__ import annotations

from decimal import Decimal

from django.db import models
from django.db.models import Q
from django.urls import reverse
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _

from apps.agencies.models import Supplier
from apps.core.i18n import localized
from apps.core.models import TimeStampedModel, UUIDModel
from apps.destinations.models import Destination


class Guide(UUIDModel, TimeStampedModel):
    supplier = models.ForeignKey(Supplier, null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name="guides")
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    phone = models.CharField(max_length=24, blank=True)
    email = models.EmailField(blank=True)
    languages = models.JSONField(default=list, blank=True,
                                 help_text="List of ISO codes, e.g. ['en', 'bn']")
    specialities = models.JSONField(default=list, blank=True)
    experience_years = models.PositiveSmallIntegerField(default=0)
    day_rate = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    half_day_rate = models.DecimalField(max_digits=10, decimal_places=2,
                                        default=Decimal("0.00"))
    currency = models.CharField(max_length=3, default="BDT")
    licence_number = models.CharField(max_length=40, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    rating = models.DecimalField(max_digits=3, decimal_places=2, null=True, blank=True)
    photo = models.ImageField(upload_to="guides/", blank=True, null=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)[:140]
        super().save(*args, **kwargs)

    def speaks(self, code: str) -> bool:
        return code in (self.languages or [])


class GuideAvailability(TimeStampedModel):
    guide = models.ForeignKey(Guide, on_delete=models.CASCADE, related_name="availability")
    date = models.DateField()
    is_available = models.BooleanField(default=True)
    note = models.CharField(max_length=120, blank=True)

    class Meta:
        unique_together = [("guide", "date")]
        ordering = ["date"]
        verbose_name_plural = "Guide availability"


class ActivityCategory(TimeStampedModel):
    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=90, unique=True, blank=True)
    icon = models.CharField(max_length=40, blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "Activity categories"

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)[:90]
        super().save(*args, **kwargs)


class Activity(UUIDModel, TimeStampedModel):
    """A bookable activity or experience, priced per person."""

    name = models.CharField(max_length=140)
    slug = models.SlugField(max_length=160, unique=True, blank=True)
    destination = models.ForeignKey(Destination, on_delete=models.PROTECT,
                                    related_name="activities")
    supplier = models.ForeignKey(Supplier, null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name="activities")
    category = models.ForeignKey(ActivityCategory, null=True, blank=True,
                                 on_delete=models.SET_NULL, related_name="activities")
    description = models.TextField(blank=True)
    description_bn = models.TextField(blank=True)
    duration_hours = models.DecimalField(max_digits=4, decimal_places=1,
                                         default=Decimal("2.0"))
    price_per_person = models.DecimalField(max_digits=10, decimal_places=2,
                                           default=Decimal("0.00"))
    cost_per_person = models.DecimalField(max_digits=10, decimal_places=2,
                                          default=Decimal("0.00"),
                                          help_text="Internal supplier cost")
    currency = models.CharField(max_length=3, default="BDT")
    min_pax = models.PositiveSmallIntegerField(default=1)
    max_pax = models.PositiveSmallIntegerField(default=0, help_text="0 = no limit")
    includes = models.TextField(blank=True)
    excludes = models.TextField(blank=True)
    image = models.ImageField(upload_to="activities/", blank=True, null=True)
    is_active = models.BooleanField(default=True, db_index=True)
    is_featured = models.BooleanField(default=False)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(condition=Q(price_per_person__gte=0),
                                   name="ck_activity_price_nonneg"),
        ]
        indexes = [models.Index(fields=["destination", "is_active"])]

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)[:160]
        super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        return reverse("experiences:activity_detail", kwargs={"slug": self.slug})

    @property
    def display_description(self) -> str:
        return localized(self.description, self.description_bn)

    def total_for(self, pax: int) -> Decimal:
        return self.price_per_person * max(pax, self.min_pax)


class Restaurant(UUIDModel, TimeStampedModel):
    name = models.CharField(max_length=140)
    destination = models.ForeignKey(Destination, on_delete=models.PROTECT,
                                    related_name="restaurants")
    supplier = models.ForeignKey(Supplier, null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name="restaurants")
    cuisine = models.CharField(max_length=80, blank=True)
    address = models.CharField(max_length=200, blank=True)
    phone = models.CharField(max_length=24, blank=True)
    meal_price = models.DecimalField(max_digits=10, decimal_places=2,
                                     default=Decimal("0.00"),
                                     help_text="Typical set-meal price per person")
    currency = models.CharField(max_length=3, default="BDT")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name
