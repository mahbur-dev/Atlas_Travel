"""Materialise the documented business defaults as editable SiteSetting rows.

Run after the first migration. Idempotent: existing keys are left untouched, so
a value edited in the admin is never overwritten by a later run.
"""
from __future__ import annotations

from django.conf import settings as django_settings
from django.core.management.base import BaseCommand

from apps.core.models import SiteSetting

LABELS = {
    "DEFAULT_CURRENCY": ("Default currency", "ISO code used when nothing else is specified."),
    "CHECKOUT_HOLD_MINUTES": ("Checkout hold (minutes)",
                              "Inventory hold while the customer is on checkout (Rev 1.2 §2)."),
    "PAYMENT_WINDOW_HOURS": ("Payment window (hours)",
                             "How long inventory stays reserved awaiting payment."),
    "PAYMENT_HOLD_EXTENSION_MINUTES": ("Hold extension (minutes)",
                                       "Added once per payment attempt."),
    "PAYMENT_HOLD_MAX_EXTENSIONS": ("Max hold extensions", "Upper bound per booking."),
    "MARGIN_WARN_PCT": ("Margin warning threshold (%)", "Warn below this gross margin."),
    "MARGIN_BLOCK_PCT": ("Margin block threshold (%)",
                         "Block publishing below this margin without approval."),
    "ALLOTMENT_RELEASE_DAYS": ("Allotment release (days before stay)",
                               "Unsold allotment returns to general sale."),
    "CHILD_AGE_MAX": ("Maximum child age", "Ages above this are adults."),
    "INFANT_AGE_MAX": ("Maximum infant age", "Infants below this are free."),
    "FISCAL_YEAR_START_MONTH": ("Fiscal year start month", "1–12; default July."),
    "ALLOW_GUEST_CHECKOUT": ("Allow guest checkout (disabled)", "Deferred: booking requires an authenticated, verified account."),
    "PAYMENT_GATEWAY": ("Payment gateway", "Only the sandbox adapter ships with this project."),
    "HOTEL_TAX_PCT": ("Hotel tax (%)", "Applied to the stay subtotal by default."),
    "HOTEL_TAX_ON": ("Hotel tax base", "STAY_SUBTOTAL or ROOM_SUBTOTAL."),
    "SERVICE_FEE": ("Service fee", "Flat booking service fee."),
    "PACKAGE_CANCEL_TIERS": ("Package cancellation tiers",
                             "List of {days_before, penalty_pct}, contiguous and descending."),
    "HOTEL_CANCEL_POLICY_DEFAULT": ("Hotel cancellation default",
                                    "Applied when a property has no policy of its own."),
    "AGENCY_BILLING_MODES": ("Agency billing modes", "RESELLER and/or AGENT."),
    "FX_SOURCE_DEFAULT": ("Default FX source", "MANUAL until a provider is integrated."),
}


class Command(BaseCommand):
    help = "Seed admin-editable business settings from settings.ATLAS."

    def handle(self, *args, **options):
        created = skipped = 0
        for key, value in django_settings.ATLAS.items():
            if not isinstance(value, (str, int, float, bool, list, dict)):
                continue
            label, help_text = LABELS.get(key, (key.replace("_", " ").title(), ""))
            _, was_created = SiteSetting.objects.get_or_create(
                key=key,
                defaults={
                    "value": value,
                    "label": label,
                    "help_text": help_text,
                    "is_public": key in {"DEFAULT_CURRENCY", "PAYMENT_GATEWAY"},
                },
            )
            created += int(was_created)
            skipped += int(not was_created)
        self.stdout.write(self.style.SUCCESS(
            f"Settings: {created} created, {skipped} already present."
        ))
