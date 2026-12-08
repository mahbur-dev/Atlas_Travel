"""Agency portal forms.

The KYC form is a thin boundary: it collects the files and their kinds, and
``apps.agencies.services.submit_kyc`` performs every validation, storage and
audit step. Nothing here trusts a filename or a content type on its own.
"""
from __future__ import annotations

from django import forms
from django.utils.translation import gettext_lazy as _

#: (field name, document kind recorded on the KycDocument, label)
KYC_DOCUMENT_SLOTS = (
    ("trade_licence", "TRADE_LICENCE", _("Trade licence or incorporation certificate")),
    ("identity", "IDENTITY", _("Owner identity document")),
    ("other", "OTHER", _("Supporting document (optional)")),
)


class KycSubmissionForm(forms.Form):
    """At least one private document, validated by the KYC service on submit."""

    trade_licence = forms.FileField(required=False,
                                    label=KYC_DOCUMENT_SLOTS[0][2])
    identity = forms.FileField(required=False, label=KYC_DOCUMENT_SLOTS[1][2])
    other = forms.FileField(required=False, label=KYC_DOCUMENT_SLOTS[2][2])

    def clean(self):
        cleaned = super().clean()
        if not any(cleaned.get(field) for field, _kind, _label in KYC_DOCUMENT_SLOTS):
            raise forms.ValidationError(
                _("Attach at least one document so the review can start.")
            )
        return cleaned

    def documents(self) -> list[dict]:
        """The service's ``documents`` shape, one entry per attached file."""
        return [
            {"kind": kind, "uploaded_file": self.cleaned_data[field]}
            for field, kind, _label in KYC_DOCUMENT_SLOTS
            if self.cleaned_data.get(field)
        ]
