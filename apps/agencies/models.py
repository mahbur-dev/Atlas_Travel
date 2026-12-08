"""Agencies (B2B partners) and suppliers of travel services.

Suppliers live here because a supplier is a *partner* record used by hotels,
transport, experiences and packages alike; keeping them in one module avoids
four near-identical supplier tables.

The WP-05.3 onboarding, KYC, credit-ledger and retention models live in
``apps/agencies/kyc.py`` and are re-exported here so that
``apps.agencies.models`` is the canonical import path; importing it is what
registers the models with this app.
"""
from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.urls import reverse
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _

from apps.core.enums import AllocationMode
from apps.core.models import TimeStampedModel, UUIDModel
from apps.destinations.models import Country, Destination

from .kyc import (  # noqa: F401  (re-exported, registered by kyc.py)
    AGENCY_MUTABLE_STATES,
    CLOSED_STATES,
    DOCUMENT_MUTABLE_STATES,
    INVITABLE_ROLES,
    AgencyInvitation,
    CreditLedgerEntry,
    CreditLedgerEntryKind,
    CreditLimitChange,
    CreditOverdueHold,
    KycDocument,
    KycReviewAction,
    KycSubmission,
    KycSubmissionStatus,
    RetentionPolicy,
)

__all__ = [
    "Agency", "AgencyMembership", "Supplier",
    "AGENCY_MUTABLE_STATES", "CLOSED_STATES", "DOCUMENT_MUTABLE_STATES",
    "INVITABLE_ROLES", "AgencyInvitation", "CreditLedgerEntry",
    "CreditLedgerEntryKind",
    "CreditLimitChange", "CreditOverdueHold", "KycDocument", "KycReviewAction",
    "KycSubmission", "KycSubmissionStatus", "RetentionPolicy",
]


class AgencyStatus(models.TextChoices):
    PENDING = "PENDING", "Pending approval"
    ACTIVE = "ACTIVE", "Active"
    SUSPENDED = "SUSPENDED", "Suspended"
    CLOSED = "CLOSED", "Closed"


class AgencyTier(models.TextChoices):
    STANDARD = "STANDARD", "Standard"
    SILVER = "SILVER", "Silver"
    GOLD = "GOLD", "Gold"
    PLATINUM = "PLATINUM", "Platinum"


class Agency(UUIDModel, TimeStampedModel):
    name = models.CharField(max_length=160)
    slug = models.SlugField(max_length=180, unique=True, blank=True)
    code = models.CharField(max_length=12, unique=True, help_text="Short partner code")
    legal_name = models.CharField(max_length=200, blank=True)
    status = models.CharField(max_length=10, choices=AgencyStatus.choices,
                              default=AgencyStatus.PENDING, db_index=True)
    tier = models.CharField(max_length=10, choices=AgencyTier.choices,
                            default=AgencyTier.STANDARD)

    billing_mode = models.CharField(max_length=10, choices=AllocationMode.choices,
                                    default=AllocationMode.RESELLER)
    commission_pct = models.DecimalField(max_digits=5, decimal_places=2,
                                         default=Decimal("0.00"),
                                         validators=[MinValueValidator(Decimal("0"))])
    currency = models.CharField(max_length=3, default="BDT")
    # Approved credit limit (A-5). The authoritative outstanding amount is the
    # credit ledger, NOT credit_used, which is kept only for migration display.
    credit_limit = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    credit_used = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))

    contact_name = models.CharField(max_length=120)
    contact_email = models.EmailField()
    contact_phone = models.CharField(max_length=24)
    address = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=80, blank=True)
    country = models.ForeignKey(Country, null=True, blank=True, on_delete=models.SET_NULL,
                               related_name="agencies")
    website = models.URLField(blank=True)
    tax_id = models.CharField(max_length=40, blank=True)
    trade_licence = models.CharField(max_length=80, blank=True)

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                             on_delete=models.SET_NULL, related_name="owned_agencies")
    approved_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "Agencies"
        indexes = [models.Index(fields=["status", "tier"])]
        constraints = [
            models.CheckConstraint(condition=Q(credit_limit__gte=0), name="ck_agency_credit_limit"),
            models.CheckConstraint(condition=Q(credit_used__gte=0), name="ck_agency_credit_used"),
        ]
        # Credit is platform-admin-controlled (A-5): approving a limit change
        # and moving money manually are separately grantable, never implied
        # by an agency membership.
        permissions = [
            ("approve_credit_limit", "Can approve agency credit limit changes"),
            ("adjust_agency_credit", "Can make manual agency credit adjustments"),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.code})"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)[:180]
        super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        return reverse("agencies:dashboard")

    @property
    def is_active_partner(self) -> bool:
        return self.status == AgencyStatus.ACTIVE

    @property
    def available_credit(self) -> Decimal:
        # Read-only convenience for templates: the ledger is authoritative,
        # and the real check happens under the agency lock in the service.
        from .services import ledger_balance

        return max(self.credit_limit - ledger_balance(self), Decimal("0.00"))

    def can_book(self, amount: Decimal) -> bool:
        """Whether an amount may be booked now, using the ledger balance.

        NOTE: the authoritative check must also take the agency row lock
        (``services.authorise_booking_credit``); this property is for
        non-racy display and pre-checks only.
        """
        from .services import available_credit, has_active_hold

        if not self.is_active_partner:
            return False
        if has_active_hold(self):
            return False
        if self.credit_limit == 0 and self.credit_used == 0 and not self.credit_entries.exists():
            # Prepaid agency: no approved credit limit, no ledger balance, so
            # every booking is treated as prepaid (unchanged behaviour).
            return True
        return available_credit(self) >= amount


class AgencyMembership(TimeStampedModel):
    agency = models.ForeignKey(Agency, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name="agency_memberships")
    role = models.CharField(max_length=24, default="AGENCY_AGENT")
    booking_limit = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True,
                                        help_text="Per-booking ceiling; blank means no limit.")
    can_view_financials = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    invited_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                   on_delete=models.SET_NULL, related_name="+")

    class Meta:
        unique_together = [("agency", "user")]
        ordering = ["agency", "user__email"]

    def __str__(self) -> str:
        return f"{self.user.email} @ {self.agency.code}"

    def clean(self):
        if self.role not in {"AGENCY_OWNER", "AGENCY_MANAGER", "AGENCY_AGENT",
                             "AGENCY_FINANCE"}:
            raise ValidationError({"role": _("Not an agency role.")})
        if self.role == "AGENCY_AGENT" and self.can_view_financials:
            raise ValidationError(
                {"can_view_financials": _("Agents cannot see agency financials.")}
            )


class SupplierType(models.TextChoices):
    HOTEL = "HOTEL", "Hotel"
    TRANSPORT = "TRANSPORT", "Transport operator"
    GUIDE = "GUIDE", "Tour guide"
    ACTIVITY = "ACTIVITY", "Activity provider"
    RESTAURANT = "RESTAURANT", "Restaurant / meal provider"
    OTHER = "OTHER", "Other"


class Supplier(UUIDModel, TimeStampedModel):
    """A vendor we buy from. Cost data here is internal-only."""

    name = models.CharField(max_length=160)
    slug = models.SlugField(max_length=180, unique=True, blank=True)
    code = models.CharField(max_length=16, unique=True)
    supplier_type = models.CharField(max_length=16, choices=SupplierType.choices,
                                    db_index=True)
    destination = models.ForeignKey(Destination, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="suppliers")
    contact_name = models.CharField(max_length=120, blank=True)
    contact_phone = models.CharField(max_length=24, blank=True)
    contact_email = models.EmailField(blank=True)
    address = models.CharField(max_length=255, blank=True)
    country = models.ForeignKey(Country, null=True, blank=True, on_delete=models.SET_NULL,
                               related_name="suppliers")
    currency = models.CharField(max_length=3, default="BDT")
    payment_terms_days = models.PositiveSmallIntegerField(default=0)
    tax_id = models.CharField(max_length=40, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    rating = models.DecimalField(max_digits=3, decimal_places=2, null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]
        indexes = [models.Index(fields=["supplier_type", "is_active"])]

    def __str__(self) -> str:
        return f"{self.name} ({self.get_supplier_type_display()})"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)[:180]
        super().save(*args, **kwargs)