"""Core building blocks: audit, settings, outbox, sequences and base models."""
from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

from django.conf import settings
from django.core.cache import cache
from django.db import models
from django.utils import timezone

CACHE_PREFIX = "atlas:setting:"


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class UUIDModel(models.Model):
    """Public identifier used in URLs so integer PKs are never exposed."""

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False, db_index=True)

    class Meta:
        abstract = True


class SoftDeleteQuerySet(models.QuerySet):
    def alive(self) -> "SoftDeleteQuerySet":
        return self.filter(is_deleted=False)

    def dead(self) -> "SoftDeleteQuerySet":
        return self.filter(is_deleted=True)


class SoftDeleteModel(models.Model):
    is_deleted = models.BooleanField(default=False, db_index=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    deleted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
    )

    objects = SoftDeleteQuerySet.as_manager()

    class Meta:
        abstract = True

    def soft_delete(self, user=None) -> None:
        self.is_deleted = True
        self.deleted_at = timezone.now()
        self.deleted_by = user
        self.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])


class SiteSetting(models.Model):
    """Admin-editable runtime configuration (Rev 1.2 §15).

    Values are JSON so a setting can hold a number, string, boolean, decimal
    string or a list (e.g. cancellation tiers). Reads are cached; saving
    invalidates the cache immediately.
    """

    key = models.CharField(max_length=80, unique=True)
    value = models.JSONField(default=dict, blank=True)
    label = models.CharField(max_length=160, blank=True)
    help_text = models.TextField(blank=True)
    is_public = models.BooleanField(
        default=False, help_text="Expose to templates and anonymous users."
    )
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
    )

    class Meta:
        ordering = ["key"]
        verbose_name = "Site setting"
        verbose_name_plural = "Site settings"

    def __str__(self) -> str:
        return self.key

    def save(self, *args: Any, **kwargs: Any) -> None:
        super().save(*args, **kwargs)
        cache.delete(f"{CACHE_PREFIX}{self.key}")

    def delete(self, *args: Any, **kwargs: Any) -> None:
        cache.delete(f"{CACHE_PREFIX}{self.key}")
        super().delete(*args, **kwargs)

    # -- typed accessors ---------------------------------------------------
    @classmethod
    def get(cls, key: str, default: Any = None) -> Any:
        cached = cache.get(f"{CACHE_PREFIX}{key}")
        if cached is not None:
            return cached
        try:
            row = cls.objects.get(key=key)
        except cls.DoesNotExist:
            value = settings.ATLAS.get(key, default) if hasattr(settings, "ATLAS") else default
        else:
            value = row.value if row.value not in ("", None) else default
        cache.set(f"{CACHE_PREFIX}{key}", value, 300)
        return value

    @classmethod
    def get_int(cls, key: str, default: int = 0) -> int:
        try:
            return int(cls.get(key, default))
        except (TypeError, ValueError):
            return default

    @classmethod
    def get_bool(cls, key: str, default: bool = False) -> bool:
        value = cls.get(key, default)
        if isinstance(value, bool):
            return value
        return str(value).strip().lower() in {"1", "true", "yes", "on"}

    @classmethod
    def get_decimal(cls, key: str, default: str | Decimal = "0") -> Decimal:
        try:
            return Decimal(str(cls.get(key, default)))
        except (TypeError, ValueError):
            return Decimal(str(default))


class AuditEvent(models.Model):
    """Append-only record of every sensitive action.

    Rows are never updated or deleted; ``save`` refuses to modify an existing row.
    """

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="audit_events",
    )
    action = models.CharField(max_length=80, db_index=True)
    entity_type = models.CharField(max_length=80, blank=True, db_index=True)
    entity_id = models.CharField(max_length=64, blank=True, db_index=True)
    summary = models.CharField(max_length=255, blank=True)
    before = models.JSONField(default=dict, blank=True)
    after = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=255, blank=True)
    request_id = models.CharField(max_length=64, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Audit event"
        verbose_name_plural = "Audit events"

    def __str__(self) -> str:
        return f"{self.action} {self.entity_type}:{self.entity_id}".strip()

    def save(self, *args: Any, **kwargs: Any) -> None:
        if self.pk is not None:
            raise ValueError("AuditEvent rows are append-only and cannot be modified.")
        super().save(*args, **kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> None:
        raise ValueError("AuditEvent rows are append-only and cannot be deleted.")


class OutboxEvent(models.Model):
    """Transactional outbox for notifications and side effects."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        PROCESSING = "PROCESSING", "Processing"
        SENT = "SENT", "Sent"
        FAILED = "FAILED", "Failed"

    event_type = models.CharField(max_length=80, db_index=True)
    payload = models.JSONField(default=dict)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING,
                              db_index=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    available_at = models.DateTimeField(default=timezone.now, db_index=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [models.Index(fields=["status", "available_at"])]

    def __str__(self) -> str:
        return f"{self.event_type} [{self.status}]"


class ApiIdempotencyRecord(models.Model):
    """One claimed ``Idempotency-Key`` for a money-creating API call.

    The row is written in the same transaction as the business operation and
    carries the stored response, so a retry replays it instead of creating a
    second booking or payment. The unique key is what serialises concurrent
    duplicates.
    """

    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE,
                             related_name="api_idempotency_records")
    scope = models.CharField(max_length=40)
    key = models.CharField(max_length=64)
    request_hash = models.CharField(max_length=64)
    status_code = models.PositiveSmallIntegerField(null=True, blank=True)
    response_body = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "API idempotency record"
        verbose_name_plural = "API idempotency records"
        constraints = [
            models.UniqueConstraint(fields=["user", "scope", "key"],
                                    name="uq_api_idempotency_user_scope_key"),
        ]

    def __str__(self) -> str:
        return f"{self.scope}:{self.key}"


class DocumentSequence(models.Model):
    """Per-type, per-fiscal-year counter for financial document numbers."""

    document_type = models.CharField(max_length=20)
    fiscal_year = models.CharField(max_length=9)  # e.g. 2026-27
    last_number = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = [("document_type", "fiscal_year")]

    def __str__(self) -> str:
        return f"{self.document_type} {self.fiscal_year}: {self.last_number}"

    @classmethod
    def next_number(cls, document_type: str, fiscal_year: str, prefix: str) -> str:
        """Allocate the next number atomically (``SELECT ... FOR UPDATE``)."""
        from django.db import transaction

        with transaction.atomic():
            row, _ = cls.objects.select_for_update().get_or_create(
                document_type=document_type, fiscal_year=fiscal_year
            )
            row.last_number += 1
            row.save(update_fields=["last_number"])
            return f"{prefix}-{fiscal_year[:4]}-{row.last_number:06d}"
