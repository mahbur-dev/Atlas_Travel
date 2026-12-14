"""Public contact form.

The form only validates and sanitises input. Delivery happens in the view so a
mail failure is reported to the sender instead of silently losing the message.
"""
from __future__ import annotations

from django import forms
from django.utils.translation import gettext_lazy as _


class ContactForm(forms.Form):
    name = forms.CharField(
        label=_("Your name"), max_length=120,
        widget=forms.TextInput(attrs={"class": "form-control", "autocomplete": "name", "placeholder": _("Full name")}),
    )
    email = forms.EmailField(
        label=_("Email address"),
        widget=forms.EmailInput(attrs={"class": "form-control", "autocomplete": "email", "placeholder": "you@example.com"}),
    )
    phone = forms.CharField(
        label=_("Phone (optional)"), max_length=32, required=False,
        widget=forms.TextInput(attrs={"class": "form-control", "autocomplete": "tel", "placeholder": "+880…"}),
    )
    subject = forms.CharField(
        label=_("Subject"), max_length=160,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": _("How can we help?")}),
    )
    message = forms.CharField(
        label=_("Message"), max_length=5000,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 6, "placeholder": _("Dates, destinations, party size and anything else that helps.")}),
    )
    #: Hidden honeypot. Real people never fill it in.
    company = forms.CharField(required=False, widget=forms.HiddenInput, label="")

    def clean_company(self):
        if self.cleaned_data.get("company"):
            raise forms.ValidationError(_("This message could not be sent."))
        return ""

    def clean_name(self):
        return self.cleaned_data["name"].strip()

    def clean_subject(self):
        return self.cleaned_data["subject"].strip()

    def clean_message(self):
        return self.cleaned_data["message"].strip()
