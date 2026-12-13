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


class VerifiedPhone(TimeStampedModel):
    """A phone number confirmed by OTP for one customer.

    Only a verified number may receive WhatsApp messages or be used for
    account recovery. The number is stored in E.164 form.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="verified_phones"
    )
    phone = models.CharField(max_length=20, db_index=True)
    verified_at = models.DateTimeField()
    method = models.CharField(max_length=20, default="whatsapp")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "phone"], name="uq_verified_phone_user_phone"),
        ]
        ordering = ["-verified_at"]

    def __str__(self) -> str:
        return f"{self.user_id} {self.phone}"


class WhatsAppConsent(TimeStampedModel):
    """Explicit opt-in to business-initiated WhatsApp messages.

    The wording version and the screen that captured it are kept so the
    consent can be shown to the customer or a regulator later.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="whatsapp_consents"
    )
    phone = models.CharField(max_length=20, db_index=True)
    consent_version = models.CharField(max_length=32)
    source = models.CharField(max_length=60, default="account_settings")
    granted_at = models.DateTimeField(default=timezone.now)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "phone"], name="uq_whatsapp_consent_user_phone"),
        ]

    @property
    def is_active(self) -> bool:
        return self.revoked_at is None

    def __str__(self) -> str:
        return f"{self.user_id} {self.phone} {'active' if self.is_active else 'revoked'}"


class OtpChallenge(TimeStampedModel):
    """A single-use one-time code for signup, login, recovery or phone change.

    The code itself is never stored: the row keeps a SHA-256 hash bound to a
    random selector, the expiry, an attempt counter and the request IP.
    """

    class Purpose(models.TextChoices):
        SIGNUP = "signup", "Signup"
        LOGIN = "login", "Login"
        RESET = "reset", "Password reset"
        PHONE_CHANGE = "phone_change", "Phone change"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True,
        related_name="otp_challenges",
    )
    phone = models.CharField(max_length=20, db_index=True)
    purpose = models.CharField(max_length=16, choices=Purpose.choices, db_index=True)
    selector = models.CharField(max_length=24, unique=True)
    code_hash = models.CharField(max_length=64)
    expires_at = models.DateTimeField(db_index=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    consumed_at = models.DateTimeField(null=True, blank=True)
    request_ip = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["phone", "purpose", "created_at"])]

    def __str__(self) -> str:
        return f"{self.purpose} {self.phone}"


class WhatsAppMessage(TimeStampedModel):
    """Delivery log for one outbound WhatsApp template message.

    Template variables are not stored; only their names are kept, so a log
    export cannot leak a booking amount, address or other customer detail.
    """

    class Status(models.TextChoices):
        QUEUED = "QUEUED", "Queued"
        SENT = "SENT", "Sent"
        DELIVERED = "DELIVERED", "Delivered"
        READ = "READ", "Read"
        FAILED = "FAILED", "Failed"
        SKIPPED = "SKIPPED", "Skipped"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="whatsapp_messages",
    )
    booking_reference = models.CharField(max_length=32, blank=True, db_index=True)
    event_type = models.CharField(max_length=80, db_index=True)
    template_name = models.CharField(max_length=80)
    locale = models.CharField(max_length=5, default="en")
    phone = models.CharField(max_length=20, db_index=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.QUEUED,
                              db_index=True)
    provider_message_id = models.CharField(max_length=120, blank=True, db_index=True)
    error_code = models.CharField(max_length=40, blank=True)
    error_message = models.CharField(max_length=300, blank=True)
    variable_names = models.JSONField(default=list, blank=True)
    cost_amount = models.DecimalField(max_digits=10, decimal_places=4, null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "created_at"])]

    def __str__(self) -> str:
        return f"{self.event_type} → {self.status}"