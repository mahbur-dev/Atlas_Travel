"""Authentication and profile forms."""
from __future__ import annotations

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import (
    AuthenticationForm,
    PasswordChangeForm,
    PasswordResetForm,
    SetPasswordForm,
)
from django.utils.translation import gettext_lazy as _

from apps.notifications.whatsapp import config, normalize_phone

from .models import CustomerProfile

User = get_user_model()


class MFAForm(forms.Form):
    code = forms.CharField(
        label=_("Authenticator code"),
        max_length=20,
        widget=forms.TextInput(attrs={
            "class": "form-control form-control-lg", "autocomplete": "one-time-code",
            "inputmode": "numeric", "autofocus": True, "placeholder": "123 456",
        }),
        help_text=_("Enter the 6-digit code from your authenticator app, or a recovery code."),
    )

    def clean_code(self) -> str:
        return self.cleaned_data["code"].strip()


class AtlasAuthenticationForm(AuthenticationForm):
    username = forms.EmailField(
        label=_("Email address"),
        widget=forms.EmailInput(attrs={
            "autocomplete": "email", "class": "form-control form-control-lg",
            "placeholder": "you@example.com", "autofocus": True,
        }),
    )
    password = forms.CharField(
        label=_("Password"),
        widget=forms.PasswordInput(attrs={
            "autocomplete": "current-password", "class": "form-control form-control-lg",
            "placeholder": "••••••••",
        }),
    )

    error_messages = {
        "invalid_login": _("Email or password is incorrect."),
        "inactive": _("This account is inactive."),
    }


class SignupForm(forms.ModelForm):
    password1 = forms.CharField(
        label=_("Password"),
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password",
                                          "class": "form-control"}),
        help_text=_("At least 10 characters, not entirely numeric."),
    )
    password2 = forms.CharField(
        label=_("Confirm password"),
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password",
                                          "class": "form-control"}),
    )
    agree_terms = forms.BooleanField(
        label=_("I accept the terms of service and privacy policy"),
        error_messages={"required": _("You must accept the terms to create an account.")},
    )

    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "phone", "locale"]
        widgets = {
            "first_name": forms.TextInput(attrs={"class": "form-control"}),
            "last_name": forms.TextInput(attrs={"class": "form-control"}),
            "email": forms.EmailInput(attrs={"class": "form-control",
                                             "autocomplete": "email"}),
            "phone": forms.TextInput(attrs={"class": "form-control",
                                            "placeholder": "+8801XXXXXXXXX"}),
            "locale": forms.Select(attrs={"class": "form-select"}),
        }

    def clean_email(self) -> str:
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email=email).exists():
            # Do not confirm that an address is registered. The wording is
            # deliberately the same for every rejected signup.
            raise forms.ValidationError(_(
                "We could not create an account with these details. "
                "If you already have an account, sign in or reset your password."
            ))
        return email

    def clean(self):
        cleaned = super().clean()
        password1 = cleaned.get("password1")
        password2 = cleaned.get("password2")
        if password1 and password2 and password1 != password2:
            self.add_error("password2", _("The two passwords do not match."))
        return cleaned

    def save(self, commit: bool = True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.role = "CUSTOMER"
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
            CustomerProfile.objects.get_or_create(user=user)
        return user


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["first_name", "last_name", "phone", "locale", "preferred_currency"]
        widgets = {
            "first_name": forms.TextInput(attrs={"class": "form-control"}),
            "last_name": forms.TextInput(attrs={"class": "form-control"}),
            "phone": forms.TextInput(attrs={"class": "form-control"}),
            "locale": forms.Select(attrs={"class": "form-select"}),
            "preferred_currency": forms.Select(
                choices=[("BDT", "BDT"), ("USD", "USD"), ("EUR", "EUR"), ("GBP", "GBP")],
                attrs={"class": "form-select"},
            ),
        }


class AccountSettingsForm(forms.ModelForm):
    """Language, currency and timezone preferences.

    These are presentation preferences. They never change stored prices,
    booking snapshots or business-date boundaries.
    """

    timezone = forms.ChoiceField(
        label=_("Timezone"),
        choices=[
            ("Asia/Dhaka", "Asia/Dhaka (GMT+6)"),
            ("Asia/Kolkata", "Asia/Kolkata (GMT+5:30)"),
            ("Asia/Bangkok", "Asia/Bangkok (GMT+7)"),
            ("Asia/Dubai", "Asia/Dubai (GMT+4)"),
            ("Asia/Singapore", "Asia/Singapore (GMT+8)"),
            ("Europe/London", "Europe/London"),
            ("UTC", "UTC"),
        ],
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    class Meta:
        model = User
        fields = ["locale", "preferred_currency", "timezone"]
        labels = {
            "locale": _("Language"),
            "preferred_currency": _("Preferred currency"),
        }
        widgets = {
            "locale": forms.Select(attrs={"class": "form-select"}),
            "preferred_currency": forms.Select(
                choices=[("BDT", "BDT"), ("USD", "USD"), ("EUR", "EUR"), ("GBP", "GBP")],
                attrs={"class": "form-select"},
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Keep a saved zone that is not in the short list selectable.
        current = getattr(self.instance, "timezone", "") or "Asia/Dhaka"
        choices = list(self.fields["timezone"].choices)
        if current not in {value for value, _label in choices}:
            choices.append((current, current))
        self.fields["timezone"].choices = choices


class PhoneVerifyForm(forms.Form):
    """A WhatsApp number plus the explicit opt-in shown next to it."""

    phone = forms.CharField(
        label=_("WhatsApp number"),
        max_length=20,
        widget=forms.TextInput(attrs={
            "class": "form-control form-control-lg", "autocomplete": "tel",
            "inputmode": "tel", "placeholder": "+8801XXXXXXXXX", "autofocus": True,
        }),
        help_text=_("Include the country code, for example +8801XXXXXXXXX."),
    )
    consent = forms.BooleanField(
        required=False,
        label=_(
            "Send me booking, payment and trip updates on WhatsApp. "
            "You can stop at any time."
        ),
    )

    def clean_phone(self) -> str:
        raw = self.cleaned_data["phone"].strip()
        number = normalize_phone(raw)
        if not number:
            raise forms.ValidationError(
                _("Enter a valid phone number with its country code.")
            )
        cc = str(config().get("DEFAULT_COUNTRY_CODE") or "880").lstrip("+")
        if len(number.lstrip("+")) < len(cc) + 6:
            raise forms.ValidationError(
                _("That number is too short. Include the country code.")
            )
        return number


class OtpForm(forms.Form):
    """The six digits from the WhatsApp message."""

    code = forms.CharField(
        label=_("6-digit code"),
        max_length=10,
        widget=forms.TextInput(attrs={
            "class": "form-control form-control-lg atlas-otp-input",
            "autocomplete": "one-time-code", "inputmode": "numeric",
            "pattern": "[0-9 ]*", "maxlength": "7", "autofocus": True,
            "placeholder": "123 456",
        }),
        help_text=_("The code expires five minutes after we send it."),
    )

    def clean_code(self) -> str:
        raw = self.cleaned_data["code"]
        digits = "".join(ch for ch in raw if ch.isdigit())
        if len(digits) != 6:
            raise forms.ValidationError(_("Enter the 6-digit code from the message."))
        return digits


class WhatsAppResetForm(forms.Form):
    """A verified WhatsApp number used to recover an account."""

    phone = forms.CharField(
        label=_("WhatsApp number"),
        max_length=20,
        widget=forms.TextInput(attrs={
            "class": "form-control form-control-lg", "autocomplete": "tel",
            "inputmode": "tel", "placeholder": "+8801XXXXXXXXX", "autofocus": True,
        }),
    )

    def clean_phone(self) -> str:
        number = normalize_phone(self.cleaned_data["phone"].strip())
        if not number:
            raise forms.ValidationError(
                _("Enter a valid phone number with its country code.")
            )
        return number


class AtlasPasswordChangeForm(PasswordChangeForm):
    """Signed-in password change with the project's form styling."""

    old_password = forms.CharField(
        label=_("Current password"),
        widget=forms.PasswordInput(attrs={"class": "form-control",
                                          "autocomplete": "current-password"}),
    )
    new_password1 = forms.CharField(
        label=_("New password"),
        widget=forms.PasswordInput(attrs={"class": "form-control",
                                          "autocomplete": "new-password"}),
    )
    new_password2 = forms.CharField(
        label=_("Confirm new password"),
        widget=forms.PasswordInput(attrs={"class": "form-control",
                                          "autocomplete": "new-password"}),
    )


class AtlasPasswordResetForm(PasswordResetForm):
    email = forms.EmailField(
        label=_("Email address"),
        widget=forms.EmailInput(attrs={"class": "form-control", "autocomplete": "email"}),
    )


class AtlasSetPasswordForm(SetPasswordForm):
    new_password1 = forms.CharField(
        label=_("New password"),
        widget=forms.PasswordInput(attrs={"class": "form-control",
                                          "autocomplete": "new-password"}),
    )
    new_password2 = forms.CharField(
        label=_("Confirm new password"),
        widget=forms.PasswordInput(attrs={"class": "form-control",
                                          "autocomplete": "new-password"}),
    )
