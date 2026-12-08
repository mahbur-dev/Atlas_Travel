"""In-app notifications, preferences and channel metadata (WP-05.6)."""

from __future__ import annotations

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.core.models import TimeStampedModel


class NotificationChannel(models.TextChoices):
    EMAIL = "email", "Email"
    INAPP = "inapp", "In-app"
    SMS = "sms", "SMS"
    WHATSAPP = "whatsapp", "WhatsApp"


class Notification(TimeStampedModel):
    """One in-app notification row for one user."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    event_type = models.CharField(max_length=80, db_index=True)
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    link = models.CharField(max_length=400, blank=True)
    payload = models.JSONField(default=dict, blank=True)
    dedup_key = models.CharField(max_length=128, db_index=True)
    is_read = models.BooleanField(default=False, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "dedup_key"], name="uq_notification_user_dedup"
            ),
        ]
        indexes = [
            models.Index(fields=["user", "is_read", "-created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.event_type} → {self.user_id}"

    def mark_read(self) -> None:
        if not self.is_read:
            self.is_read = True
            self.read_at = timezone.now()
            self.save(update_fields=["is_read", "read_at"])


class NotificationPreference(TimeStampedModel):
    """Per-user, per-channel, per-event-type opt-in/out."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="notification_preferences",
    )
    channel = models.CharField(max_length=12, choices=NotificationChannel.choices)
    event_type = models.CharField(max_length=80, default="*")
    enabled = models.BooleanField(default=True)

    class Meta:
        ordering = ["channel", "event_type"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "channel", "event_type"],
                name="uq_notification_pref_user_channel_event",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.user_id} {self.channel}/{self.event_type} = {self.enabled}"