"""Immutability guard for published and archived package versions.

One policy, applied everywhere: a version in an **immutable state**
(``IMMUTABLE_VERSION_STATUSES`` = PUBLISHED or ARCHIVED) and every record it
owns — itinerary days, hotel/transport/activity/meal/guide components, the cost
sheet, its cost components and its pricing — may no longer change. The only
lifecycle moves allowed afterwards are PUBLISHED → ARCHIVED (archiving) and a
no-op save of an already-archived row. ARCHIVED → DRAFT and ARCHIVED →
PUBLISHED are refused.

Strategy (defence in depth):

1. ``PackageVersion.save()`` compares every business field with the stored row and
   refuses changes for both immutable states, refuses every transition out of
   ARCHIVED and a direct DRAFT→PUBLISHED save. Only ``publish()`` and
   ``archive()`` may perform those transitions.
2. ``PackageVersionQuerySet`` refuses bulk delete of immutable versions, bulk
   status writes (use ``publish()``/``archive()``), writes to immutable columns
   and ``bulk_create()`` of a version created directly as PUBLISHED/ARCHIVED.
3. Every version-owned child uses ``PublishedVersionChild`` + the guarded
   queryset, which block ``save()``, ``delete()``, ``update()`` and bulk
   operations while the parent version is PUBLISHED or ARCHIVED.
4. The cost sheet, its components and pricing use the same state set.
5. The admin renders immutable versions read-only and refuses inline changes and
   deletes; publishing/archiving only happen through the audited actions.
6. MySQL triggers (migration
   ``packages.0005_archived_version_immutability``) enforce the same rules
   inside the database, so a raw ``UPDATE``/``DELETE`` from a console or a
   maintenance script is refused too. That migration supersedes the
   PUBLISHED-only child checks installed by ``packages.0004``. See
   ARCHITECTURE.md §Package versions for the exact rules and the deliberate
   exception (departure capacity/status stays operational).
"""
from __future__ import annotations

from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _

#: Version states whose content is frozen. Keep in sync with the MySQL triggers
#: in ``packages.0005_archived_version_immutability``.
IMMUTABLE_VERSION_STATUSES = ("PUBLISHED", "ARCHIVED")


class PublishedVersionImmutable(ValidationError):
    """Raised whenever an immutable version or one of its children is modified."""

    def __init__(self, message: str | None = None) -> None:
        super().__init__(
            message
            or _(
                "This package version is published or archived and immutable. "
                "Create a new version instead."
            )
        )


#: Every field that describes what was sold. Only lifecycle columns
#: (``status`` between PUBLISHED/ARCHIVED, ``published_at``, ``published_by``) may
#: move after publication, and only through ``publish()``/``archive()``.
def version_is_immutable(version_id) -> bool:
    """Read the version status from the database, never a cached relation.

    Related-object caches can hold the pre-publication instance inside a long
    request, so guards must ask the database.
    """
    if not version_id:
        return False
    from .models import PackageVersion

    return PackageVersion.objects.filter(
        pk=version_id, status__in=IMMUTABLE_VERSION_STATUSES
    ).exists()


#: Backwards-compatible name used by older call sites; same unified policy.
version_is_published = version_is_immutable


IMMUTABLE_VERSION_FIELDS = (
    "package_id",
    "version_number",
    "change_summary",
    "party_adults",
    "party_children",
    "party_rooms",
    "duration_days",
    "seat_capacity",
    "price_book_id",
    "tax_pct",
    "is_default",
)

#: Package fields that describe what the customer sees/buys. They are frozen as
#: soon as the package has a PUBLISHED or ARCHIVED version. Only merchandising
#: flags (``is_featured``/``sort_order``) and lifecycle state may move afterwards.
PACKAGE_CONTENT_FIELDS = (
    "name",
    "name_bn",
    "slug",
    "code",
    "category_id",
    "package_type",
    "summary",
    "summary_bn",
    "description",
    "description_bn",
    "highlights",
    "highlights_bn",
    "inclusions",
    "inclusions_bn",
    "exclusions",
    "exclusions_bn",
    "terms",
    "terms_bn",
    "cancellation_policy",
    "hero_image",
    "hero_image_alt",
    "hero_image_alt_bn",
    "meta_title",
    "meta_description",
    "meta_title_bn",
    "meta_description_bn",
)


def package_has_immutable_version(package_id) -> bool:
    if not package_id:
        return False
    from .models import PackageVersion

    return PackageVersion.objects.filter(
        package_id=package_id, status__in=IMMUTABLE_VERSION_STATUSES
    ).exists()


#: Backwards-compatible name used by older call sites; same unified policy.
package_has_published_version = package_has_immutable_version


class PackageVersionQuerySet(models.QuerySet):
    def bulk_create(self, objs, **kwargs):
        objs = list(objs)
        if any(getattr(obj, "status", None) in IMMUTABLE_VERSION_STATUSES
               for obj in objs):
            raise PublishedVersionImmutable(
                _("Create the version as a draft, then publish it through publish().")
            )
        return super().bulk_create(objs, **kwargs)

    def bulk_update(self, objs, fields, **kwargs):
        fields = set(fields)
        # Publishing/archiving is never a bulk column write.
        if "status" in fields:
            raise PublishedVersionImmutable(
                _("Use PackageVersion.publish()/archive() to change lifecycle state.")
            )
        forbidden = fields & set(IMMUTABLE_VERSION_FIELDS)
        objs = list(objs)
        if forbidden and (
            self.filter(status__in=IMMUTABLE_VERSION_STATUSES).exists()
            or any(getattr(obj, "status", None) in IMMUTABLE_VERSION_STATUSES
                   for obj in objs)
        ):
            raise PublishedVersionImmutable(
                _("Published or archived versions cannot change %(fields)s.")
                % {"fields": ", ".join(sorted(forbidden))}
            )
        return super().bulk_update(objs, fields, **kwargs)

    def update(self, **kwargs):
        # Publishing/archiving is a domain operation (readiness + package state),
        # never a bulk column write.
        if "status" in kwargs:
            raise PublishedVersionImmutable(
                _("Use PackageVersion.publish() or PackageVersion.archive() "
                  "to change lifecycle state.")
            )
        if self.filter(status__in=IMMUTABLE_VERSION_STATUSES).exists():
            forbidden = set(kwargs) & set(IMMUTABLE_VERSION_FIELDS)
            if forbidden:
                raise PublishedVersionImmutable(
                    _("Published or archived versions cannot change %(fields)s.")
                    % {"fields": ", ".join(sorted(forbidden))}
                )
        return super().update(**kwargs)

    def delete(self):
        if self.filter(status__in=IMMUTABLE_VERSION_STATUSES).exists():
            raise PublishedVersionImmutable(
                _("Published or archived versions cannot be deleted.")
            )
        return super().delete()


class PublishedChildQuerySet(models.QuerySet):
    """Blocks bulk mutation of child rows whose parent version is immutable."""

    published_lookup = "version__status"

    def _immutable_lookup(self) -> dict:
        return {f"{self.published_lookup}__in": IMMUTABLE_VERSION_STATUSES}

    def _assert_mutable(self) -> None:
        if self.filter(**self._immutable_lookup()).exists():
            raise PublishedVersionImmutable()

    def _assert_versions_mutable(self, version_ids) -> None:
        from .models import PackageVersion

        ids = {version_id for version_id in version_ids if version_id}
        if ids and PackageVersion.objects.filter(
            pk__in=ids, status__in=IMMUTABLE_VERSION_STATUSES
        ).exists():
            raise PublishedVersionImmutable()

    def bulk_create(self, objs, **kwargs):
        objs = list(objs)
        self._assert_versions_mutable(getattr(obj, "version_id", None) for obj in objs)
        return super().bulk_create(objs, **kwargs)

    def bulk_update(self, objs, fields, **kwargs):
        objs = list(objs)
        self._assert_versions_mutable(getattr(obj, "version_id", None) for obj in objs)
        self._assert_mutable()
        return super().bulk_update(objs, fields, **kwargs)

    def update(self, **kwargs):
        self._assert_mutable()
        return super().update(**kwargs)

    def delete(self):
        self._assert_mutable()
        return super().delete()


class PublishedChildManager(models.Manager.from_queryset(PublishedChildQuerySet)):
    pass


class PublishedVersionChild(models.Model):
    """Mixin for records that belong to a ``PackageVersion``.

    Subclasses inherit the guarded ``objects`` manager and cannot be created,
    saved or deleted while their version is published or archived.
    """

    objects = PublishedChildManager()

    class Meta:
        abstract = True

    def _immutable_parent(self) -> bool:
        return version_is_immutable(getattr(self, "version_id", None))

    def save(self, *args, **kwargs):
        if self._immutable_parent():
            raise PublishedVersionImmutable()
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        if self._immutable_parent():
            raise PublishedVersionImmutable()
        return super().delete(*args, **kwargs)
