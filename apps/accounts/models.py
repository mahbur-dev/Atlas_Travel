"""Accounts: the custom user model, profiles and login auditing.

The custom user model exists before the first migration (Phase 01 requirement).
Identity is email-based; authorization is role-group based (``apps.core.roles``).
"""
from __future__ import annotations

from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.core.validators import MinLengthValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone as dj_timezone
from django.utils.translation import gettext_lazy as _

from apps.core.encrypted import EncryptedCharField
from apps.core.enums import Locale
from apps.core.models import TimeStampedModel
from apps.core.roles import (
    AGENCY_ROLE_CODES,
    CUSTOMER_ROLE_CODES,
    ROLE_CHOICES,
    STAFF_ROLE_CODES,
)

from .managers import UserManager


class User(AbstractBaseUser, PermissionsMixin):
    """Platform identity for customers, agency users and staff."""

    email = models.EmailField(_("email address"), unique=True, db_index=True)
    first_name = models.CharField(_("first name"), max_length=80)
    last_name = models.CharField(_("last name"), max_length=80, blank=True)
    phone = models.CharField(max_length=24, blank=True)
    role = models.CharField(max_length=24, choices=ROLE_CHOICES, default="CUSTOMER", db_index=True)
    locale = models.CharField(max_length=5, choices=Locale.choices, default=Locale.EN)
    preferred_currency = models.CharField(max_length=3, default="BDT")
    timezone = models.CharField(max_length=64, default="Asia/Dhaka")

    is_staff = models.BooleanField(
        _("staff status"), default=False,
        help_text=_("Designates whether the user can log into the admin site."),
    )
    is_active = models.BooleanField(_("active"), default=True)
    must_change_password = models.BooleanField(default=False)
    email_verified_at = models.DateTimeField(null=True, blank=True)
    last_login_ip = models.GenericIPAddressField(null=True, blank=True)
    date_joined = models.DateTimeField(default=dj_timezone.now)
    #: Bumped on logout or a security change; tokens carrying an older value
    #: are refused by the API authentication class (WP-05.4).
    token_version = models.PositiveIntegerField(default=0)
    #: The ``jti`` of the single refresh token that is currently valid. Refresh
    #: rotation is a compare-and-swap on this value, so a spent refresh token
    #: cannot be replayed (WP-05.4).
    api_refresh_jti = models.CharField(max_length=64, blank=True, default="")

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name"]

    class Meta:
        verbose_name = _("user")
        verbose_name_plural = _("users")
        ordering = ["email"]
        constraints = [
            # A staff role and staff access must agree; a customer role is never staff.
            models.CheckConstraint(
                condition=(
                    Q(role__in=list(STAFF_ROLE_CODES), is_staff=True)
                    | Q(role__in=list(CUSTOMER_ROLE_CODES), is_staff=False)
                ),
                name="ck_user_role_matches_staff_flag",
            ),
            models.CheckConstraint(
                condition=Q(is_superuser=False) | Q(is_staff=True),
                name="ck_superuser_is_staff",
            ),
        ]

    def __str__(self) -> str:
        return self.email

    # -- identity helpers --------------------------------------------------
    def get_full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip() or self.email

    def get_short_name(self) -> str:
        return self.first_name or self.email.split("@")[0]

    @property
    def display_name(self) -> str:
        return self.get_full_name()

    @property
    def is_customer(self) -> bool:
        return self.role in CUSTOMER_ROLE_CODES

    @property
    def is_agency_user(self) -> bool:
        return self.role in AGENCY_ROLE_CODES

    @property
    def is_staff_role(self) -> bool:
        return self.role in STAFF_ROLE_CODES

    @property
    def agency(self):
        """The active agency membership's agency, or ``None``."""
        membership = self.agency_memberships.filter(is_active=True).select_related("agency").first()
        return membership.agency if membership else None

    @property
    def can_view_internal_cost(self) -> bool:
        return self.is_superuser or self.has_perm("pricing.view_internal_cost")

    # -- security helpers --------------------------------------------------
    @property
    def requires_mfa(self) -> bool:
        """Staff and financially-authorised agency roles must use a second factor.

        SECURITY.md §3: MFA is mandatory for staff and for agency OWNER/FINANCE.
        """
        from django.conf import settings as dj_settings

        if not dj_settings.ATLAS.get("MFA_ENFORCED", True):
            return False
        required = set(STAFF_ROLE_CODES) | {"AGENCY_OWNER", "AGENCY_FINANCE"}
        return self.role in required or self.is_superuser

    @property
    def email_verified(self) -> bool:
        return self.email_verified_at is not None

    @property
    def mfa_enabled(self) -> bool:
        device = getattr(self, "totp_device", None)
        return bool(device and device.confirmed_at)

    # -- admin helpers -----------------------------------------------------
    @property
    def is_platform_admin(self) -> bool:
        return self.is_superuser or self.role in {"SUPER_ADMIN", "ADMIN"}


class CustomerProfile(TimeStampedModel):
    """B2C customer data, separated from the login identity."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="customer_profile")
    date_of_birth = models.DateField(null=True, blank=True)
    nationality = models.CharField(max_length=2, blank=True, help_text="ISO 3166-1 alpha-2")
    passport_number = EncryptedCharField(max_length=512, blank=True)
    passport_expiry = models.DateField(null=True, blank=True)
    address_line = models.CharField(max_length=200, blank=True)
    city = models.CharField(max_length=80, blank=True)
    country = models.CharField(max_length=80, blank=True)
    postal_code = models.CharField(max_length=20, blank=True)
    emergency_contact_name = models.CharField(max_length=120, blank=True)
    emergency_contact_phone = models.CharField(max_length=24, blank=True)
    marketing_opt_in = models.BooleanField(default=False)
    loyalty_points = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = _("customer profile")
        verbose_name_plural = _("customer profiles")
        permissions = [
            ("view_pii", "Can reveal full identity-document numbers"),
        ]

    def __str__(self) -> str:
        return f"Profile of {self.user.email}"

    @property
    def masked_passport(self) -> str:
        if not self.passport_number:
            return ""
        return f"{'*' * max(len(self.passport_number) - 4, 0)}{self.passport_number[-4:]}"


class StaffProfile(TimeStampedModel):
    """Internal staff data. Never exposed through customer-facing APIs."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="staff_profile")
    employee_code = models.CharField(max_length=20, unique=True, validators=[MinLengthValidator(3)])
    job_title = models.CharField(max_length=80, blank=True)
    department = models.CharField(max_length=80, blank=True)
    phone_extension = models.CharField(max_length=10, blank=True)
    default_dashboard = models.CharField(max_length=40, blank=True)
    started_on = models.DateField(null=True, blank=True)

    class Meta:
        verbose_name = _("staff profile")
        verbose_name_plural = _("staff profiles")

    def __str__(self) -> str:
        return f"{self.employee_code} — {self.user.get_full_name()}"


class TOTPDevice(models.Model):
    """A confirmed (or pending) TOTP authenticator for one user."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="totp_device")
    #: Fernet ciphertext (prefixed) or, for legacy rows, the original base32 string.
    secret = models.CharField(max_length=255)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    last_counter = models.BigIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("TOTP device")
        verbose_name_plural = _("TOTP devices")

    @property
    def raw_secret(self) -> str:
        from .crypto import decrypt_secret

        return decrypt_secret(self.secret)

    def set_secret(self, value: str) -> None:
        from .crypto import encrypt_secret

        self.secret = encrypt_secret(value)

    def save(self, *args, **kwargs):
        from .crypto import encrypt_secret, is_encrypted

        if self.secret and not is_encrypted(self.secret):
            self.secret = encrypt_secret(self.secret)
            update_fields = kwargs.get("update_fields")
            if update_fields is not None and "secret" not in update_fields:
                kwargs["update_fields"] = list(update_fields) + ["secret"]
        return super().save(*args, **kwargs)

    def __str__(self) -> str:
        state = "confirmed" if self.confirmed_at else "pending"
        return f"TOTP {self.user.email} ({state})"


class RecoveryCode(models.Model):
    """Single-use MFA recovery code, stored only as a SHA-256 hash."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="recovery_codes")
    code_hash = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]
        verbose_name = _("recovery code")
        verbose_name_plural = _("recovery codes")

    def __str__(self) -> str:
        return f"Recovery code for {self.user.email}"


class EmailVerificationToken(models.Model):
    """Selector + hashed secret so a leaked database row cannot verify an email."""

    user = models.ForeignKey(User, on_delete=models.CASCADE,
                             related_name="email_verification_tokens")
    selector = models.CharField(max_length=24, unique=True)
    token_hash = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("email verification token")
        verbose_name_plural = _("email verification tokens")

    def __str__(self) -> str:
        return f"Verification for {self.user.email}"


class LoginAttempt(models.Model):
    """Every authentication attempt, successful or not (security §5)."""

    email = models.EmailField(db_index=True)
    user = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="login_attempts")
    successful = models.BooleanField(default=False)
    reason = models.CharField(max_length=40, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("login attempt")
        verbose_name_plural = _("login attempts")
        indexes = [models.Index(fields=["email", "created_at"])]

    def __str__(self) -> str:
        state = "ok" if self.successful else "fail"
        return f"{self.email} {state} {self.created_at:%Y-%m-%d %H:%M}"
