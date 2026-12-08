"""Authentication and profile forms."""
from __future__ import annotations

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, PasswordResetForm, SetPasswordForm
from django.utils.translation import gettext_lazy as _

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
            raise forms.ValidationError(_("An account with this email already exists."))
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
