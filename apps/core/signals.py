"""Catalogue cache invalidation signals (WP-05.7)."""

from __future__ import annotations

from django.db.models.signals import post_save
from django.dispatch import receiver


def _bump():
    try:
        from .cache import bump_catalogue_version

        bump_catalogue_version()
    except Exception:  # noqa: BLE001
        pass


@receiver(post_save, sender="hotels.Hotel")
def _hotel_changed(sender, instance, **kwargs):
    _bump()


@receiver(post_save, sender="destinations.Destination")
def _destination_changed(sender, instance, **kwargs):
    _bump()


@receiver(post_save, sender="hotels.RoomType")
def _roomtype_changed(sender, instance, **kwargs):
    _bump()
