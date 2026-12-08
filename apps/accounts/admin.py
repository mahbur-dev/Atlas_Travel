"""Accounts admin — role-aware, with passwords never displayed."""
from __future__ import annotations

from django import forms
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import AdminPasswordChangeForm
from django.utils.translation import gettext_lazy as _

from apps.core.admin_mixins import PIIRevealAdminMixin
from apps.core.roles import ROLE_CHOICES

from .models import CustomerProfile, LoginAttempt, StaffProfile, User


class UserCreationForm(forms.ModelForm):
    password1 = forms.CharField(label=_("Password"), widget=forms.PasswordInput)
    password2 = forms.CharField(label=_("Password confirmation"), widget=forms.PasswordInput)

    class Meta:
        model = User
        fields = ("email", "first_name", "last_name", "role", "is_staff", "is_active")

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("password1") != cleaned.get("password2"):
            self.add_error("password2", _("The two passwords do not match."))
        role = cleaned.get("role")
        if role and role != "CUSTOMER" and not cleaned.get("is_staff"):
            self.add_error("is_staff", _("A staff role requires staff status."))
        if role == "CUSTOMER" and cleaned.get("is_staff"):
            self.add_error("is_staff", _("A customer role cannot have staff status."))
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
        return user


class CustomerProfileInline(admin.StackedInline):
    model = CustomerProfile
    can_delete = False
    verbose_name_plural = "Customer profile"
    fk_name = "user"
    # The stored passport column is ciphertext and is never rendered; staff
    # see the masked form here and a reveal only on the profile change page.
    fields = ("date_of_birth", "nationality", "masked_passport", "passport_expiry",
              "address_line", "city", "country", "postal_code",
              "emergency_contact_name", "emergency_contact_phone",
              "marketing_opt_in", "loyalty_points")
    readonly_fields = ("masked_passport",)


class StaffProfileInline(admin.StackedInline):
    model = StaffProfile
    can_delete = False
    verbose_name_plural = "Staff profile"
    fk_name = "user"


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    add_form = UserCreationForm
    change_password_form = AdminPasswordChangeForm
    inlines = [CustomerProfileInline, StaffProfileInline]
    list_display = ("email", "full_name", "role", "is_staff", "is_active", "date_joined")
    list_filter = ("role", "is_staff", "is_active", "locale")
    search_fields = ("email", "first_name", "last_name", "phone")
    ordering = ("email",)
    readonly_fields = ("date_joined", "last_login", "last_login_ip", "email_verified_at")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        (_("Identity"), {"fields": ("first_name", "last_name", "phone", "locale",
                                    "preferred_currency", "timezone")}),
        (_("Role"), {"fields": ("role", "is_staff", "is_active", "is_superuser",
                                "groups", "user_permissions")}),
        (_("Security"), {"fields": ("must_change_password", "email_verified_at",
                                    "last_login", "last_login_ip", "date_joined")}),
    )
    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": ("email", "first_name", "last_name", "role", "is_staff",
                       "is_active", "password1", "password2"),
        }),
    )

    @admin.display(description=_("Name"), ordering="first_name")
    def full_name(self, obj):
        return obj.get_full_name()


@admin.register(CustomerProfile)
class CustomerProfileAdmin(PIIRevealAdminMixin, admin.ModelAdmin):
    list_display = ("user", "nationality", "city", "masked_passport",
                    "marketing_opt_in", "loyalty_points")
    search_fields = ("user__email", "user__first_name", "user__last_name", "city")
    list_filter = ("marketing_opt_in", "nationality")
    autocomplete_fields = ("user",)
    reveal_permission = "accounts.view_pii"
    readonly_fields = ("masked_passport",)

    @admin.display(description=_("Passport"))
    def masked_passport(self, obj):
        return obj.masked_passport


@admin.register(StaffProfile)
class StaffProfileAdmin(admin.ModelAdmin):
    list_display = ("employee_code", "user", "job_title", "department", "started_on")
    search_fields = ("employee_code", "user__email", "job_title")
    list_filter = ("department",)
    autocomplete_fields = ("user",)


@admin.register(LoginAttempt)
class LoginAttemptAdmin(admin.ModelAdmin):
    list_display = ("created_at", "email", "successful", "reason", "ip_address")
    list_filter = ("successful", "reason")
    search_fields = ("email", "ip_address")
    date_hierarchy = "created_at"
    readonly_fields = tuple(f.name for f in LoginAttempt._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
