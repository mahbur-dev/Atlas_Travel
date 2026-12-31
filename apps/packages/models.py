"""Travel packages: composition, immutable versions, departures and costing."""
from __future__ import annotations

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, transaction
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _

from apps.core.models import TimeStampedModel, UUIDModel
from apps.core.validators import validate_public_image
from apps.destinations.models import Destination
from apps.experiences.models import Activity, Guide, Restaurant
from apps.hotels.models import Hotel, MealPlan, RoomType
from apps.transport.models import TransportService

from .immutability import (
    IMMUTABLE_VERSION_FIELDS,
    IMMUTABLE_VERSION_STATUSES,
    PACKAGE_CONTENT_FIELDS,
    PackageVersionQuerySet,
    PublishedVersionChild,
    PublishedVersionImmutable,
    package_has_immutable_version,
)


def _content_value(value):
    """Normalise a stored value for the immutability comparison.

    ``ImageField`` hands back a ``FieldFile`` (``None``/``''`` when empty) while
    the database row is a string, so a plain ``!=`` would report a change on
    every save of an untouched package. Comparing file names keeps the guard
    strict without false positives.
    """
    from django.db.models.fields.files import FieldFile

    if isinstance(value, FieldFile):
        return value.name or ""
    return value


class PackageCategory(TimeStampedModel):
    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=90, unique=True, blank=True)
    description = models.CharField(max_length=200, blank=True)
    sort_order = models.PositiveSmallIntegerField(default=100)

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name_plural = "Package categories"

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)[:90]
        super().save(*args, **kwargs)


class PackageType(models.TextChoices):
    # SW-11: labels are lazy gettext so ``get_package_type_display`` renders in
    # the active language. The stored values are unchanged, so this is a
    # labels-only change (no data migration).
    DOMESTIC = "DOMESTIC", _("Domestic (Bangladesh)")
    INTERNATIONAL = "INTERNATIONAL", _("International")
    COMBO = "COMBO", _("Combo (multi-country)")


class PackageQuerySet(models.QuerySet):
    """Bulk paths cannot publish or rewrite published package content."""

    def _assert_content_mutable(self) -> None:
        if self.filter(versions__status__in=IMMUTABLE_VERSION_STATUSES).exists():
            raise PublishedVersionImmutable()

    def update(self, **kwargs):
        if kwargs.get("status") == PackageStatus.PUBLISHED:
            raise PublishedVersionImmutable(
                _("Use PackageVersion.publish() to publish a package.")
            )
        if set(kwargs) & set(PACKAGE_CONTENT_FIELDS):
            self._assert_content_mutable()
        return super().update(**kwargs)

    def bulk_update(self, objs, fields, **kwargs):
        fields = set(fields)
        if "status" in fields:
            raise PublishedVersionImmutable(
                _("Use PackageVersion.publish() to change package lifecycle state.")
            )
        if fields & set(PACKAGE_CONTENT_FIELDS):
            self._assert_content_mutable()
            if any(package_has_immutable_version(obj.pk) for obj in objs):
                raise PublishedVersionImmutable()
        return super().bulk_update(objs, fields, **kwargs)

    def bulk_create(self, objs, **kwargs):
        objs = list(objs)
        if any(getattr(obj, "status", None) == PackageStatus.PUBLISHED for obj in objs):
            raise PublishedVersionImmutable(
                _("Create the package as a draft and publish a version instead.")
            )
        return super().bulk_create(objs, **kwargs)


class PackageStatus(models.TextChoices):
    DRAFT = "DRAFT", "Draft"
    PUBLISHED = "PUBLISHED", "Published"
    ARCHIVED = "ARCHIVED", "Archived"


class VersionStatus(models.TextChoices):
    DRAFT = "DRAFT", "Draft"
    PUBLISHED = "PUBLISHED", "Published"
    ARCHIVED = "ARCHIVED", "Archived"


class Package(UUIDModel, TimeStampedModel):
    """The product identity. Bookable content lives on its versions."""

    name = models.CharField(max_length=180)
    name_bn = models.CharField(max_length=180, blank=True)
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    code = models.CharField(max_length=16, unique=True)
    category = models.ForeignKey(PackageCategory, null=True, blank=True,
                                 on_delete=models.SET_NULL, related_name="packages")
    package_type = models.CharField(max_length=14, choices=PackageType.choices,
                                    default=PackageType.DOMESTIC, db_index=True)
    destinations = models.ManyToManyField(Destination, related_name="packages", blank=True)

    summary = models.CharField(max_length=280, blank=True)
    summary_bn = models.CharField(max_length=280, blank=True)
    description = models.TextField(blank=True)
    description_bn = models.TextField(blank=True)
    highlights = models.JSONField(default=list, blank=True,
                                  help_text="List of short highlight strings")
    highlights_bn = models.JSONField(default=list, blank=True)
    inclusions = models.JSONField(default=list, blank=True)
    inclusions_bn = models.JSONField(default=list, blank=True)
    exclusions = models.JSONField(default=list, blank=True)
    exclusions_bn = models.JSONField(default=list, blank=True)
    terms = models.TextField(blank=True)
    terms_bn = models.TextField(blank=True)
    cancellation_policy = models.JSONField(default=list, blank=True)

    hero_image = models.ImageField(upload_to="packages/", blank=True, null=True,
                                   validators=[validate_public_image])
    hero_image_alt = models.CharField(
        _("hero image alt text"), max_length=255, blank=True,
        help_text=_("Alt text for the hero image. Leave blank to render an empty alt attribute."),
    )
    hero_image_alt_bn = models.CharField(
        _("hero image alt text (Bengali)"), max_length=255, blank=True,
    )
    status = models.CharField(max_length=10, choices=PackageStatus.choices,
                              default=PackageStatus.DRAFT, db_index=True)
    current_version = models.ForeignKey("packages.PackageVersion", null=True, blank=True,
                                        on_delete=models.SET_NULL,
                                        related_name="current_for_packages")
    is_featured = models.BooleanField(default=False)
    is_sample = models.BooleanField(
        default=False, db_index=True,
        help_text=_("Show this DRAFT package in the customer-facing sample catalogue. "
                    "Does not publish it or make it bookable."),
    )
    published_at = models.DateTimeField(null=True, blank=True)
    sort_order = models.PositiveSmallIntegerField(default=100)

    meta_title = models.CharField(max_length=160, blank=True)
    meta_description = models.CharField(max_length=320, blank=True)
    meta_title_bn = models.CharField(max_length=160, blank=True)
    meta_description_bn = models.CharField(max_length=320, blank=True)

    objects = PackageQuerySet.as_manager()

    class Meta:
        ordering = ["sort_order", "name"]
        indexes = [models.Index(fields=["status", "package_type"]),
                   models.Index(fields=["status", "is_featured"])]

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        """Freeze customer-visible content once any version is published.

        ``_publishing`` is private to ``PackageVersion.publish()``; no caller can
        pass it to edit content. Merchandising flags (``is_featured``,
        ``sort_order``) and lifecycle columns stay mutable.
        """
        publishing = kwargs.pop("_publishing", False)
        if not self.slug:
            self.slug = slugify(self.name)[:200]
        if self.pk and not publishing:
            previous = type(self).objects.filter(pk=self.pk).values(
                *(PACKAGE_CONTENT_FIELDS + ("status", "current_version_id"))
            ).first()
            if previous and package_has_immutable_version(self.pk):
                changed = [
                    field for field in PACKAGE_CONTENT_FIELDS
                    if _content_value(getattr(self, field)) != _content_value(previous[field])
                ]
                if changed:
                    raise ValidationError(
                        _("This package has a published version; content cannot change: "
                          "%(fields)s. Create a new version instead.")
                        % {"fields": ", ".join(sorted(changed))}
                    )
            if self.status == PackageStatus.PUBLISHED:
                version = PackageVersion.objects.filter(
                    pk=previous["current_version_id"] if previous else None,
                    status=VersionStatus.PUBLISHED,
                ).exists()
                if not version:
                    raise ValidationError(
                        _("Use PackageVersion.publish() so readiness is checked.")
                    )
        elif self.status == PackageStatus.PUBLISHED and not publishing:
            raise ValidationError(
                _("Create the package as a draft and publish a version instead.")
            )
        super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        return reverse("packages:detail", kwargs={"slug": self.slug})

    # -- bilingual display helpers -----------------------------------------
    @property
    def display_name(self) -> str:
        from apps.core.i18n import localized

        return localized(self.name, self.name_bn)

    @property
    def display_summary(self) -> str:
        from apps.core.i18n import localized

        return localized(self.summary, self.summary_bn)

    @property
    def display_description(self) -> str:
        from apps.core.i18n import localized

        return localized(self.description, self.description_bn)

    @property
    def display_highlights(self) -> list:
        from apps.core.i18n import localized_list

        return localized_list(self.highlights, self.highlights_bn)

    @property
    def display_inclusions(self) -> list:
        from apps.core.i18n import localized_list

        return localized_list(self.inclusions, self.inclusions_bn)

    @property
    def display_exclusions(self) -> list:
        from apps.core.i18n import localized_list

        return localized_list(self.exclusions, self.exclusions_bn)

    @property
    def display_terms(self) -> str:
        from apps.core.i18n import localized

        return localized(self.terms, self.terms_bn)

    @property
    def display_meta_title(self) -> str:
        from apps.core.i18n import localized

        return localized(self.meta_title, self.meta_title_bn).strip() or self.display_name

    @property
    def display_meta_description(self) -> str:
        from apps.core.i18n import localized

        return (
            localized(self.meta_description, self.meta_description_bn).strip()
            or self.display_summary
            or self.display_description[:160]
        )

    @property
    def display_hero_alt(self) -> str:
        from apps.core.i18n import localized

        return localized(self.hero_image_alt, self.hero_image_alt_bn)

    # -- display helpers (read from the published version) -----------------
    @property
    def published_version(self):
        # Sample catalogue packages are DRAFTs that are intentionally shown to
        # customers; their (draft) version carries the descriptive content.
        # They are never treated as published for booking or pricing. Drafts
        # have no ``current_version`` pointer until they are published, so fall
        # back to the latest draft version.
        if self.is_sample:
            if self.current_version is not None:
                return self.current_version
            return self.versions.order_by("-version_number").first()
        if self.current_version and self.current_version.status == VersionStatus.PUBLISHED:
            return self.current_version
        return self.versions.filter(status=VersionStatus.PUBLISHED).order_by(
            "-version_number"
        ).first()

    @property
    def duration_days(self) -> int:
        version = self.published_version
        return version.duration_days if version else 0

    @property
    def duration_nights(self) -> int:
        version = self.published_version
        return version.duration_nights if version else 0

    @property
    def from_price(self):
        # Sample catalogue packages never expose a (draft) price: only a
        # published, booking-ready package has a confirmed selling price.
        if self.is_sample:
            return None
        version = self.published_version
        if not version:
            return None
        sheet = getattr(version, "cost_sheet", None)
        pricing = getattr(sheet, "pricing", None) if sheet else None
        return pricing.b2c_selling_price if pricing else None


class PackageVersion(UUIDModel, TimeStampedModel):
    """An immutable-once-published composition of the package.

    Editing a published version is refused in ``save()``; the admin creates a
    new version instead (PACKAGE_ENGINE §3).
    """

    package = models.ForeignKey(Package, on_delete=models.CASCADE, related_name="versions")
    version_number = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=10, choices=VersionStatus.choices,
                              default=VersionStatus.DRAFT, db_index=True)
    change_summary = models.CharField(max_length=255, blank=True)

    #: Occupancy profile used for capacity maths (Rev 1.2 §3).
    party_adults = models.PositiveSmallIntegerField(default=2,
                                                    validators=[MinValueValidator(1)])
    party_children = models.PositiveSmallIntegerField(default=1)
    party_rooms = models.PositiveSmallIntegerField(default=1,
                                                   validators=[MinValueValidator(1)])

    duration_days = models.PositiveSmallIntegerField(default=1,
                                                     validators=[MinValueValidator(1)])
    seat_capacity = models.PositiveSmallIntegerField(default=0,
                                                     help_text="Passengers per departure")
    price_book = models.ForeignKey("pricing.PriceBook", null=True, blank=True,
                                   on_delete=models.SET_NULL, related_name="versions")
    tax_pct = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("5.00"))

    published_at = models.DateTimeField(null=True, blank=True)
    published_by = models.ForeignKey("accounts.User", null=True, blank=True,
                                     on_delete=models.SET_NULL, related_name="+")
    is_default = models.BooleanField(default=False)

    objects = PackageVersionQuerySet.as_manager()

    class Meta:
        ordering = ["package", "-version_number"]
        unique_together = [("package", "version_number")]
        constraints = [
            models.CheckConstraint(condition=Q(duration_days__gte=1), name="ck_version_duration"),
            models.CheckConstraint(condition=Q(party_rooms__gte=1), name="ck_version_party_rooms"),
        ]
        indexes = [models.Index(fields=["package", "status"])]

    def __str__(self) -> str:
        return f"{self.package.code} v{self.version_number}"

    @property
    def duration_nights(self) -> int:
        return max(self.duration_days - 1, 0)

    @property
    def is_editable(self) -> bool:
        return self.status == VersionStatus.DRAFT

    @property
    def party_pax(self) -> int:
        return self.party_adults + self.party_children

    def save(self, *args, **kwargs):
        """Refuse every business change once published or archived.

        The only lifecycle moves allowed after publication are PUBLISHED →
        ARCHIVED and a no-op save of an already-archived row; ARCHIVED → DRAFT
        and ARCHIVED → PUBLISHED are refused. There is deliberately no keyword
        that lets a caller bypass this guard. ``_publishing`` is private to the
        atomic ``publish()``/``archive()`` operations.
        """
        publishing = kwargs.pop("_publishing", False)

        if self.pk:
            previous = type(self).objects.filter(pk=self.pk).values(
                *(IMMUTABLE_VERSION_FIELDS + ("status",))
            ).first()
            if previous and previous["status"] in IMMUTABLE_VERSION_STATUSES:
                changed = [
                    field for field in IMMUTABLE_VERSION_FIELDS
                    if getattr(self, field) != previous[field]
                ]
                if changed:
                    raise PublishedVersionImmutable(
                        _("Published or archived versions cannot change: %(fields)s.")
                        % {"fields": ", ".join(sorted(changed))}
                    )
                if previous["status"] == VersionStatus.PUBLISHED:
                    if self.status not in {VersionStatus.PUBLISHED,
                                           VersionStatus.ARCHIVED}:
                        raise PublishedVersionImmutable(
                            _("A published version can only be archived, not unpublished.")
                        )
                elif self.status != VersionStatus.ARCHIVED:
                    raise PublishedVersionImmutable(
                        _("An archived version cannot be unarchived or republished.")
                    )
            elif previous and self.status == VersionStatus.PUBLISHED and not publishing:
                raise ValidationError(
                    _("Use PackageVersion.publish() so readiness is checked.")
                )
        elif self.status in IMMUTABLE_VERSION_STATUSES and not publishing:
            raise ValidationError(
                _("Create the version as a draft, then publish it through publish().")
            )
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        if self.status in IMMUTABLE_VERSION_STATUSES:
            raise PublishedVersionImmutable(
                _("Published or archived versions cannot be deleted.")
            )
        if self.pk and type(self).objects.filter(
            pk=self.pk, status__in=IMMUTABLE_VERSION_STATUSES
        ).exists():
            raise PublishedVersionImmutable(
                _("Published or archived versions cannot be deleted.")
            )
        return super().delete(*args, **kwargs)

    @transaction.atomic
    def publish(self, user) -> None:
        """The only supported draft→published transition, in one transaction.

        The version and package rows are locked, readiness is checked against the
        locked data, then the version, package pointer, status and timestamps are
        written together. A failure anywhere rolls all of it back; a concurrent
        caller either waits and sees PUBLISHED or publishes exactly once.
        """
        locked = type(self).objects.select_for_update().get(pk=self.pk)
        if locked.status == VersionStatus.PUBLISHED:
            self._sync_from(locked)
            return
        if locked.status == VersionStatus.ARCHIVED:
            raise PublishedVersionImmutable(
                _("An archived version cannot be republished.")
            )
        package = Package.objects.select_for_update().get(pk=locked.package_id)

        from .readiness import assert_publishable

        assert_publishable(locked, user=user)

        now = timezone.now()
        locked.status = VersionStatus.PUBLISHED
        locked.published_at = now
        locked.published_by = user
        locked.save(_publishing=True)

        package.current_version = locked
        package.status = PackageStatus.PUBLISHED

        try:
            from apps.core.cache import bump_catalogue_version
            bump_catalogue_version()
        except Exception:  # noqa: BLE001
            pass
        package.published_at = now
        package.save(_publishing=True,
                     update_fields=["current_version", "status", "published_at",
                                    "updated_at"])
        # Keep the caller's package instance (and its cached current_version) in
        # sync so tests/requests do not need an immediate refresh.
        cached_package = self.package
        if cached_package.pk != package.pk:
            cached_package = package
        cached_package.current_version = locked
        cached_package.status = PackageStatus.PUBLISHED
        cached_package.published_at = now
        self.package = cached_package
        self._sync_from(locked)

    @transaction.atomic
    def archive(self) -> None:
        """The only supported PUBLISHED → ARCHIVED transition.

        The row is locked, re-checked and archived in one transaction. Archiving
        an already-archived version is a no-op; a draft cannot be archived
        (publish or delete it instead). The package row and the departure rows
        stay operational.
        """
        locked = type(self).objects.select_for_update().get(pk=self.pk)
        if locked.status == VersionStatus.ARCHIVED:
            self._sync_from(locked)
            return
        if locked.status != VersionStatus.PUBLISHED:
            raise ValidationError(
                _("Only a published version can be archived.")
            )
        locked.status = VersionStatus.ARCHIVED
        locked.save(_publishing=True)
        self._sync_from(locked)

        try:
            from apps.core.cache import bump_catalogue_version
            bump_catalogue_version()
        except Exception:  # noqa: BLE001
            pass

    def _sync_from(self, other) -> None:
        for field in ("status", "published_at", "published_by"):
            setattr(self, field, getattr(other, field))


class PackageDay(PublishedVersionChild, TimeStampedModel):
    version = models.ForeignKey(PackageVersion, on_delete=models.CASCADE, related_name="days")
    day_number = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    title = models.CharField(max_length=160)
    title_bn = models.CharField(max_length=160, blank=True)
    description = models.TextField(blank=True)
    description_bn = models.TextField(blank=True)
    meals_included = models.JSONField(default=list, blank=True,
                                      help_text="e.g. ['breakfast', 'dinner']")
    overnight_at = models.CharField(max_length=160, blank=True)
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["version", "day_number"]
        unique_together = [("version", "day_number")]

    def __str__(self) -> str:
        return f"Day {self.day_number}: {self.title}"

    @property
    def display_title(self) -> str:
        from apps.core.i18n import localized

        return localized(self.title, self.title_bn)

    @property
    def display_description(self) -> str:
        from apps.core.i18n import localized

        return localized(self.description, self.description_bn)


class CostComponentType(models.TextChoices):
    HOTEL = "HOTEL", "Hotel accommodation"
    MEAL = "MEAL", "Meals"
    TRANSPORT = "TRANSPORT", "Transport"
    GUIDE = "GUIDE", "Guide"
    ACTIVITY = "ACTIVITY", "Activity / experience"
    TICKET = "TICKET", "Entry tickets"
    OTHER = "OTHER", "Other"


class PackageHotelComponent(PublishedVersionChild, TimeStampedModel):
    """A hotel stay segment inside a version. Several per version are allowed."""

    version = models.ForeignKey(PackageVersion, on_delete=models.CASCADE,
                                related_name="hotel_components")
    day_from = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    day_to = models.PositiveSmallIntegerField(validators=[MinValueValidator(2)])
    hotel = models.ForeignKey(Hotel, on_delete=models.PROTECT, related_name="package_components")
    room_type = models.ForeignKey(RoomType, on_delete=models.PROTECT,
                                  related_name="package_components")
    rooms = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1)])
    meal_plan = models.ForeignKey(MealPlan, null=True, blank=True, on_delete=models.SET_NULL,
                                  related_name="+")
    cost_per_night = models.DecimalField(max_digits=12, decimal_places=2,
                                         default=Decimal("0.00"),
                                         help_text="Supplier cost per room per night")
    currency = models.CharField(max_length=3, default="BDT")

    class Meta:
        ordering = ["version", "day_from"]

    def __str__(self) -> str:
        return f"{self.hotel.name} D{self.day_from}-D{self.day_to}"

    @property
    def nights(self) -> int:
        return max(self.day_to - self.day_from, 0)

    def clean(self):
        if self.day_to <= self.day_from:
            raise ValidationError({"day_to": _("Checkout day must be after check-in day.")})
        if self.room_type_id and self.hotel_id and self.room_type.hotel_id != self.hotel_id:
            raise ValidationError({"room_type": _("Room type does not belong to this hotel.")})


class PackageTransportComponent(PublishedVersionChild, TimeStampedModel):
    version = models.ForeignKey(PackageVersion, on_delete=models.CASCADE,
                                related_name="transport_components")
    day_number = models.PositiveSmallIntegerField(default=1)
    service = models.ForeignKey(TransportService, on_delete=models.PROTECT,
                                related_name="package_components")
    seats = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1)])
    cost_per_seat = models.DecimalField(max_digits=12, decimal_places=2,
                                        default=Decimal("0.00"))
    currency = models.CharField(max_length=3, default="BDT")
    note = models.CharField(max_length=160, blank=True)

    class Meta:
        ordering = ["version", "day_number"]

    def __str__(self) -> str:
        return f"{self.service.name} x{self.seats}"


class PackageActivityComponent(PublishedVersionChild, TimeStampedModel):
    version = models.ForeignKey(PackageVersion, on_delete=models.CASCADE,
                                related_name="activity_components")
    day_number = models.PositiveSmallIntegerField(default=1)
    activity = models.ForeignKey(Activity, on_delete=models.PROTECT,
                                 related_name="package_components")
    pax = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1)])
    cost_per_person = models.DecimalField(max_digits=12, decimal_places=2,
                                          default=Decimal("0.00"))
    currency = models.CharField(max_length=3, default="BDT")

    class Meta:
        ordering = ["version", "day_number"]

    def __str__(self) -> str:
        return f"{self.activity.name} x{self.pax}"


class PackageMealComponent(PublishedVersionChild, TimeStampedModel):
    version = models.ForeignKey(PackageVersion, on_delete=models.CASCADE,
                                related_name="meal_components")
    day_number = models.PositiveSmallIntegerField(default=1)
    meal_type = models.CharField(max_length=20, default="DINNER")
    restaurant = models.ForeignKey(Restaurant, null=True, blank=True,
                                   on_delete=models.SET_NULL, related_name="+")
    pax = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1)])
    cost_per_person = models.DecimalField(max_digits=12, decimal_places=2,
                                          default=Decimal("0.00"))
    currency = models.CharField(max_length=3, default="BDT")

    class Meta:
        ordering = ["version", "day_number"]


class PackageGuideComponent(PublishedVersionChild, TimeStampedModel):
    version = models.ForeignKey(PackageVersion, on_delete=models.CASCADE,
                                related_name="guide_components")
    day_from = models.PositiveSmallIntegerField(default=1)
    day_to = models.PositiveSmallIntegerField(default=1)
    guide = models.ForeignKey(Guide, on_delete=models.PROTECT, related_name="package_components")
    days = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1)])
    cost_per_day = models.DecimalField(max_digits=12, decimal_places=2,
                                       default=Decimal("0.00"))
    currency = models.CharField(max_length=3, default="BDT")

    class Meta:
        ordering = ["version", "day_from"]


class DepartureStatus(models.TextChoices):
    SCHEDULED = "SCHEDULED", "Scheduled"
    ON_REQUEST = "ON_REQUEST", "On request"
    SOLD_OUT = "SOLD_OUT", "Sold out"
    CANCELLED = "CANCELLED", "Cancelled"
    COMPLETED = "COMPLETED", "Completed"


class PackageDeparture(UUIDModel, TimeStampedModel):
    version = models.ForeignKey(PackageVersion, on_delete=models.CASCADE,
                                related_name="departures")
    departure_date = models.DateField(db_index=True)
    return_date = models.DateField()
    seat_capacity = models.PositiveSmallIntegerField(default=0)
    booked_seats = models.PositiveSmallIntegerField(default=0)
    held_seats = models.PositiveSmallIntegerField(default=0)
    status = models.CharField(max_length=12, choices=DepartureStatus.choices,
                              default=DepartureStatus.SCHEDULED, db_index=True)
    price_override = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["departure_date"]
        unique_together = [("version", "departure_date")]
        constraints = [
            models.CheckConstraint(condition=Q(return_date__gt=models.F("departure_date")),
                                   name="ck_departure_dates"),
            models.CheckConstraint(
                condition=Q(booked_seats__gte=0) & Q(held_seats__gte=0)
                & Q(seat_capacity__gte=0),
                name="ck_departure_counters_nonneg",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.version} {self.departure_date}"

    @property
    def sellable_seats(self) -> int:
        return max(self.seat_capacity - self.booked_seats - self.held_seats, 0)


# ---------------------------------------------------------------------------
# Hybrid costing (BD-02): calculated → adjustments → final → markup → price
# ---------------------------------------------------------------------------
    @property
    def seats_available(self) -> int:
        return max(self.seat_capacity - self.booked_seats - self.held_seats, 0)

    @property
    def is_bookable(self) -> bool:
        """Instantly bookable (PRE-2A-01, OD-01).

        ``ON_REQUEST`` departures are sold through enquiry only, so they are
        discoverable but never instantly bookable — capacity alone is not enough.
        """
        return self.status == DepartureStatus.SCHEDULED and self.seats_available > 0

class CostSheetStatus(models.TextChoices):
    DRAFT = "DRAFT", "Draft"
    APPROVED = "APPROVED", "Approved"
    PUBLISHED = "PUBLISHED", "Published"
    SUPERSEDED = "SUPERSEDED", "Superseded"


class PackageCostSheetQuerySet(models.QuerySet):
    """Freeze the sheet once its version is published, including bulk paths."""

    def _assert_mutable(self) -> None:
        if self.filter(version__status__in=IMMUTABLE_VERSION_STATUSES).exists():
            raise PublishedVersionImmutable()

    def _assert_versions_mutable(self, version_ids) -> None:
        ids = {version_id for version_id in version_ids if version_id}
        if ids and PackageVersion.objects.filter(
            pk__in=ids, status__in=IMMUTABLE_VERSION_STATUSES
        ).exists():
            raise PublishedVersionImmutable()

    def update(self, **kwargs):
        self._assert_mutable()
        return super().update(**kwargs)

    def delete(self):
        self._assert_mutable()
        return super().delete()

    def bulk_create(self, objs, **kwargs):
        objs = list(objs)
        self._assert_versions_mutable(getattr(obj, "version_id", None) for obj in objs)
        return super().bulk_create(objs, **kwargs)

    def bulk_update(self, objs, fields, **kwargs):
        objs = list(objs)
        self._assert_versions_mutable(getattr(obj, "version_id", None) for obj in objs)
        self._assert_mutable()
        return super().bulk_update(objs, fields, **kwargs)


class PackageCostSheet(UUIDModel, TimeStampedModel):
    """Cost sheet of a version. Frozen as soon as the version is published."""
    version = models.OneToOneField(PackageVersion, on_delete=models.CASCADE,
                                   related_name="cost_sheet")
    currency = models.CharField(max_length=3, default="BDT")
    status = models.CharField(max_length=12, choices=CostSheetStatus.choices,
                              default=CostSheetStatus.DRAFT)
    calculated_cost = models.DecimalField(max_digits=14, decimal_places=2,
                                          default=Decimal("0.00"))
    manual_adjustment = models.DecimalField(max_digits=14, decimal_places=2,
                                            default=Decimal("0.00"))
    final_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    markup_pct = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("20.00"))
    target_margin_pct = models.DecimalField(max_digits=6, decimal_places=2,
                                            default=Decimal("15.00"))
    computed_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey("accounts.User", null=True, blank=True,
                                    on_delete=models.SET_NULL, related_name="+")
    approved_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        permissions = [
            ("manage_cost_sheet", "Can create and edit package cost sheets"),
            ("override_component_cost", "Can override an individual component cost"),
            ("override_total_cost", "Can override the total package cost"),
            ("set_markup", "Can set markup and target margin"),
            ("set_b2b_price", "Can set B2B selling prices and floors"),
            ("approve_negative_margin", "Can approve a package priced below cost"),
            ("view_internal_cost", "Can view internal cost and margin figures"),
        ]

    objects = PackageCostSheetQuerySet.as_manager()

    def __str__(self) -> str:
        return f"Cost sheet {self.version}"

    def _assert_version_mutable(self) -> None:
        from .immutability import version_is_immutable

        if version_is_immutable(self.version_id):
            raise PublishedVersionImmutable(
                _("The cost sheet of a published version cannot be changed.")
            )

    def save(self, *args, **kwargs):
        self._assert_version_mutable()
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        self._assert_version_mutable()
        return super().delete(*args, **kwargs)


class PackageCostComponentQuerySet(models.QuerySet):
    def _assert_mutable(self) -> None:
        if self.filter(
            cost_sheet__version__status__in=IMMUTABLE_VERSION_STATUSES
        ).exists():
            raise PublishedVersionImmutable()

    def _assert_sheets_mutable(self, sheet_ids) -> None:
        ids = {sheet_id for sheet_id in sheet_ids if sheet_id}
        if ids and PackageCostSheet.objects.filter(
            pk__in=ids, version__status__in=IMMUTABLE_VERSION_STATUSES
        ).exists():
            raise PublishedVersionImmutable()

    def update(self, **kwargs):
        self._assert_mutable()
        return super().update(**kwargs)

    def delete(self):
        self._assert_mutable()
        return super().delete()

    def bulk_create(self, objs, **kwargs):
        objs = list(objs)
        self._assert_sheets_mutable(getattr(obj, "cost_sheet_id", None) for obj in objs)
        return super().bulk_create(objs, **kwargs)

    def bulk_update(self, objs, fields, **kwargs):
        objs = list(objs)
        self._assert_sheets_mutable(getattr(obj, "cost_sheet_id", None) for obj in objs)
        self._assert_mutable()
        return super().bulk_update(objs, fields, **kwargs)


class PackageCostComponent(TimeStampedModel):
    """One cost line, always stored with its converted amount and FX snapshot."""

    cost_sheet = models.ForeignKey(PackageCostSheet, on_delete=models.CASCADE,
                                   related_name="components")
    component_type = models.CharField(max_length=12, choices=CostComponentType.choices)
    description = models.CharField(max_length=200)
    source_model = models.CharField(max_length=60, blank=True)
    source_id = models.CharField(max_length=64, blank=True)
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("1.00"))
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2,
                                    default=Decimal("0.00"))
    amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"),
                                 help_text="Original amount in the component currency")
    currency = models.CharField(max_length=3, default="BDT")
    converted_amount = models.DecimalField(max_digits=14, decimal_places=2,
                                           default=Decimal("0.00"),
                                           help_text="Amount in the cost sheet currency")
    fx_rate = models.ForeignKey("pricing.FxRate", null=True, blank=True,
                                on_delete=models.PROTECT, related_name="+")
    fx_rate_value = models.DecimalField(max_digits=20, decimal_places=8, null=True, blank=True)
    fx_rate_date = models.DateField(null=True, blank=True)
    fx_derived = models.BooleanField(default=False)

    is_manual_override = models.BooleanField(default=False)
    calculated_amount = models.DecimalField(max_digits=14, decimal_places=2,
                                            default=Decimal("0.00"))
    override_reason = models.CharField(max_length=255, blank=True)
    override_by = models.ForeignKey("accounts.User", null=True, blank=True,
                                    on_delete=models.SET_NULL, related_name="+")
    override_at = models.DateTimeField(null=True, blank=True)

    objects = PackageCostComponentQuerySet.as_manager()

    class Meta:
        ordering = ["component_type", "pk"]

    def __str__(self) -> str:
        return f"{self.get_component_type_display()}: {self.description} ({self.amount})"

    def _assert_mutable(self) -> None:
        from .immutability import version_is_immutable

        if self.cost_sheet_id and version_is_immutable(self.cost_sheet.version_id):
            raise PublishedVersionImmutable(
                _("Cost components of a published version cannot be changed.")
            )

    def save(self, *args, **kwargs):
        self._assert_mutable()
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        self._assert_mutable()
        return super().delete(*args, **kwargs)


class PackagePricingQuerySet(models.QuerySet):
    """Selling prices freeze with their cost sheet, including bulk paths."""

    def _assert_mutable(self) -> None:
        if self.filter(
            cost_sheet__version__status__in=IMMUTABLE_VERSION_STATUSES
        ).exists():
            raise PublishedVersionImmutable()

    def update(self, **kwargs):
        self._assert_mutable()
        return super().update(**kwargs)

    def delete(self):
        self._assert_mutable()
        return super().delete()

    def bulk_create(self, objs, **kwargs):
        objs = list(objs)
        sheet_ids = {obj.cost_sheet_id for obj in objs if obj.cost_sheet_id}
        if sheet_ids and PackageCostSheet.objects.filter(
            pk__in=sheet_ids, version__status__in=IMMUTABLE_VERSION_STATUSES
        ).exists():
            raise PublishedVersionImmutable()
        return super().bulk_create(objs, **kwargs)

    def bulk_update(self, objs, fields, **kwargs):
        objs = list(objs)
        sheet_ids = {obj.cost_sheet_id for obj in objs if obj.cost_sheet_id}
        if sheet_ids and PackageCostSheet.objects.filter(
            pk__in=sheet_ids, version__status__in=IMMUTABLE_VERSION_STATUSES
        ).exists():
            raise PublishedVersionImmutable()
        self._assert_mutable()
        return super().bulk_update(objs, fields, **kwargs)


class PackagePricing(TimeStampedModel):
    """Selling prices derived from the approved cost sheet."""

    cost_sheet = models.OneToOneField(PackageCostSheet, on_delete=models.CASCADE,
                                      related_name="pricing")
    currency = models.CharField(max_length=3, default="BDT")
    calculated_selling_price = models.DecimalField(max_digits=14, decimal_places=2,
                                                   default=Decimal("0.00"))
    b2c_selling_price = models.DecimalField(max_digits=14, decimal_places=2,
                                            default=Decimal("0.00"))
    b2b_selling_price = models.DecimalField(max_digits=14, decimal_places=2,
                                            default=Decimal("0.00"))
    b2b_floor_price = models.DecimalField(max_digits=14, decimal_places=2,
                                          default=Decimal("0.00"))
    price_override_reason = models.CharField(max_length=255, blank=True)
    approved_by = models.ForeignKey("accounts.User", null=True, blank=True,
                                    on_delete=models.SET_NULL, related_name="+")
    approved_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = PackagePricingQuerySet.as_manager()

    def __str__(self) -> str:
        return f"Pricing for {self.cost_sheet.version}"

    def _assert_mutable(self) -> None:
        from .immutability import version_is_immutable

        if self.cost_sheet_id and version_is_immutable(self.cost_sheet.version_id):
            raise PublishedVersionImmutable(
                _("Pricing of a published version cannot be changed.")
            )

    def save(self, *args, **kwargs):
        self._assert_mutable()
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        self._assert_mutable()
        return super().delete(*args, **kwargs)

    @property
    def margin_amount(self):
        return self.b2c_selling_price - self.cost_sheet.final_cost

    @property
    def margin_pct(self):
        from apps.core.money import margin_pct

        return margin_pct(self.b2c_selling_price, self.cost_sheet.final_cost)

    @property
    def is_negative_margin(self) -> bool:
        return self.b2c_selling_price < self.cost_sheet.final_cost


class PricingOverrideLog(models.Model):
    """Append-only record of every manual pricing change (BD-02)."""

    cost_sheet = models.ForeignKey(PackageCostSheet, on_delete=models.CASCADE,
                                   related_name="override_logs")
    component = models.ForeignKey(PackageCostComponent, null=True, blank=True,
                                  on_delete=models.SET_NULL, related_name="override_logs")
    field = models.CharField(max_length=60)
    previous_value = models.CharField(max_length=120, blank=True)
    new_value = models.CharField(max_length=120, blank=True)
    reason = models.CharField(max_length=255)
    actor = models.ForeignKey("accounts.User", null=True, blank=True,
                              on_delete=models.SET_NULL, related_name="pricing_overrides")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.field}: {self.previous_value} → {self.new_value}"

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise ValueError("PricingOverrideLog is append-only.")
        super().save(*args, **kwargs)
