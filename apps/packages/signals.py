"""Protect published package content from many-to-many edits.

``Package.destinations`` is not saved by ``Model.save()``; Django updates the
join table directly. The admin renders the field read-only once a version is
published, and this signal closes the direct ``.add()/.remove()/.set()`` path.
"""
from __future__ import annotations

from django.core.exceptions import ValidationError
from django.db.models.signals import m2m_changed
from django.dispatch import receiver

from .immutability import package_has_immutable_version
from .models import Package


@receiver(m2m_changed, sender=Package.destinations.through)
def protect_published_destinations(sender, instance, action, reverse, **kwargs):
    if action not in {"pre_add", "pre_remove", "pre_clear"}:
        return
    package = instance if not reverse else None
    if package is not None and package_has_immutable_version(package.pk):
        raise ValidationError(
            "Destinations belong to the published version and cannot change. "
            "Create a new version instead."
        )
