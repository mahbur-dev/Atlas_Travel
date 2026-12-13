"""Presentation-only label filters for customer-facing status and type values.

The database values, model choices and API contracts are unchanged. These
filters translate the *display* label at render time, so Bengali customers see
Bengali statuses without a migration that would alter every ``choices`` field.

The maps are written out explicitly (rather than reading ``enum.label``) so the
project's i18n extractor sees every string and the strict coverage check keeps
working.
"""
from __future__ import annotations

from django import template
from django.utils.translation import gettext_lazy as _

register = template.Library()

BOOKING_STATUS = {
    "DRAFT": _("Draft"),
    "PENDING_PAYMENT": _("Pending payment"),
    "PAYMENT_RECEIVED_UNFULFILLED": _("Payment received, inventory unavailable"),
    "CONFIRMED": _("Confirmed"),
    "CHECKED_IN": _("Checked in (hotel)"),
    "CHECKED_OUT": _("Checked out (hotel)"),
    "NO_SHOW": _("No show (hotel)"),
    "IN_PROGRESS": _("In progress (package)"),
    "COMPLETED": _("Completed"),
    "CANCELLED": _("Cancelled"),
    "EXPIRED": _("Expired"),
    "REFUNDED": _("Refunded"),
}

PAYMENT_STATUS = {
    "PENDING": _("Pending"),
    "SUCCEEDED": _("Succeeded"),
    "FAILED": _("Failed"),
    "REFUNDED": _("Refunded"),
    "PARTIALLY_REFUNDED": _("Partially refunded"),
}

PRODUCT_TYPE = {
    "PACKAGE": _("Travel package"),
    "HOTEL": _("Standalone hotel stay"),
}

BOOKING_TYPE = {
    "INSTANT": _("Instant booking"),
    "QUOTE": _("Converted from quote"),
    "MANUAL": _("Created manually by staff"),
}

QUOTE_STATUS = {
    "REQUESTED": _("Requested"),
    "IN_REVIEW": _("In review"),
    "PROPOSED": _("Proposed"),
    "ACCEPTED": _("Accepted"),
    "REJECTED": _("Rejected"),
    "EXPIRED": _("Expired"),
    "CONVERTED": _("Converted to booking"),
}

DOCUMENT_TYPE = {
    "INVOICE": _("Invoice"),
    "VOUCHER": _("Voucher"),
    "CREDIT_NOTE": _("Credit note"),
    "REFUND_NOTE": _("Refund note"),
    "RECEIPT": _("Payment receipt"),
    "ADJUSTMENT": _("Adjustment document"),
}

ROLE = {
    "CUSTOMER": _("Customer"),
    "AGENCY_OWNER": _("Agency owner"),
    "AGENCY_AGENT": _("Agency agent"),
    "BOOKING_MANAGER": _("Booking manager"),
    "FINANCE": _("Finance"),
    "SUPER_ADMIN": _("Super admin"),
}

CHANNEL = {
    "email": _("E-mail"),
    "inapp": _("In-app"),
    "sms": _("SMS"),
    "whatsapp": _("WhatsApp"),
}

EVENT = {
    "booking.created": _("Booking created"),
    "booking.confirmed": _("Booking confirmed"),
    "booking.cancelled": _("Booking cancelled"),
    "payment.pending": _("Payment pending"),
    "payment.succeeded": _("Payment succeeded"),
    "refund.initiated": _("Refund initiated"),
    "refund.completed": _("Refund completed"),
}


def _lookup(mapping, value) -> str:
    return mapping.get(str(value or ""), str(value or ""))


@register.filter
def booking_status(value):
    return _lookup(BOOKING_STATUS, value)


@register.filter
def payment_status(value):
    return _lookup(PAYMENT_STATUS, value)


@register.filter
def product_type(value):
    return _lookup(PRODUCT_TYPE, value)


@register.filter
def booking_type(value):
    return _lookup(BOOKING_TYPE, value)


@register.filter
def quote_status(value):
    return _lookup(QUOTE_STATUS, value)


@register.filter
def document_type(value):
    return _lookup(DOCUMENT_TYPE, value)


@register.filter
def role_label(value):
    return _lookup(ROLE, value)


@register.filter
def channel_label(value):
    return _lookup(CHANNEL, value)


@register.filter
def event_label(value):
    return _lookup(EVENT, value)
