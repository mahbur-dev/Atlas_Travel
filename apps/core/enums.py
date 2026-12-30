"""Shared enumerations.

Defined once in ``core`` so every module and the API speak the same values.
`BookingStatus` is deliberately one enum shared by package and hotel bookings;
product-specific states are guarded by ``product_type`` (see BOOKING_WORKFLOW §5).
"""
from __future__ import annotations

from django.db import models


class ActiveStatus(models.TextChoices):
    ACTIVE = "ACTIVE", "Active"
    INACTIVE = "INACTIVE", "Inactive"


class Locale(models.TextChoices):
    EN = "en", "English"
    BN = "bn", "বাংলা"


class ProductType(models.TextChoices):
    PACKAGE = "PACKAGE", "Travel package"
    HOTEL = "HOTEL", "Standalone hotel stay"
    ACTIVITY = "ACTIVITY", "Activity"
    EXPERIENCE = "EXPERIENCE", "Experience"
    TRANSFER = "TRANSFER", "Transfer"
    GUIDE = "GUIDE", "Guide"
    EXCURSION = "EXCURSION", "Excursion"


class BookingType(models.TextChoices):
    """How the booking came into existence (flow), not what was sold."""

    INSTANT = "INSTANT", "Instant booking"
    QUOTE = "QUOTE", "Converted from quote"
    MANUAL = "MANUAL", "Created manually by staff"


class BookingStatus(models.TextChoices):
    DRAFT = "DRAFT", "Draft"
    PENDING_PAYMENT = "PENDING_PAYMENT", "Pending payment"
    PAYMENT_RECEIVED_UNFULFILLED = (
        "PAYMENT_RECEIVED_UNFULFILLED", "Payment received, inventory unavailable"
    )
    CONFIRMED = "CONFIRMED", "Confirmed"
    CHECKED_IN = "CHECKED_IN", "Checked in (hotel)"
    CHECKED_OUT = "CHECKED_OUT", "Checked out (hotel)"
    NO_SHOW = "NO_SHOW", "No show (hotel)"
    IN_PROGRESS = "IN_PROGRESS", "In progress (package)"
    COMPLETED = "COMPLETED", "Completed"
    CANCELLED = "CANCELLED", "Cancelled"
    EXPIRED = "EXPIRED", "Expired"
    REFUNDED = "REFUNDED", "Refunded"


class PaymentStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    SUCCEEDED = "SUCCEEDED", "Succeeded"
    FAILED = "FAILED", "Failed"
    REFUNDED = "REFUNDED", "Refunded"
    PARTIALLY_REFUNDED = "PARTIALLY_REFUNDED", "Partially refunded"


class PaymentEventOutcome(models.TextChoices):
    APPLIED = "APPLIED", "Applied"
    IGNORED_DUPLICATE = "IGNORED_DUPLICATE", "Ignored (duplicate)"
    IGNORED_STALE = "IGNORED_STALE", "Ignored (stale)"
    REQUIRES_RECONCILIATION = "REQUIRES_RECONCILIATION", "Requires reconciliation"
    REJECTED = "REJECTED", "Rejected"


class HoldKind(models.TextChoices):
    CHECKOUT = "CHECKOUT", "Checkout hold"
    BOOKING = "BOOKING", "Booking payment hold"


class HoldStatus(models.TextChoices):
    ACTIVE = "ACTIVE", "Active"
    CONSUMED = "CONSUMED", "Consumed"
    EXPIRED = "EXPIRED", "Expired"
    RELEASED = "RELEASED", "Released"


class ReservationStatus(models.TextChoices):
    ACTIVE = "ACTIVE", "Active"
    RELEASED = "RELEASED", "Released"
    CONSUMED = "CONSUMED", "Consumed"


class ReservationSource(models.TextChoices):
    PACKAGE = "PACKAGE", "Package booking"
    HOTEL = "HOTEL", "Standalone hotel booking"
    ACTIVITY = "ACTIVITY", "Activity booking"
    EXPERIENCE = "EXPERIENCE", "Experience booking"
    TRANSFER = "TRANSFER", "Transfer booking"
    GUIDE = "GUIDE", "Guide booking"
    EXCURSION = "EXCURSION", "Excursion booking"


class DocumentType(models.TextChoices):
    INVOICE = "INVOICE", "Invoice"
    VOUCHER = "VOUCHER", "Voucher"
    CREDIT_NOTE = "CREDIT_NOTE", "Credit note"
    REFUND_NOTE = "REFUND_NOTE", "Refund note"
    RECEIPT = "RECEIPT", "Payment receipt"
    ADJUSTMENT = "ADJUSTMENT", "Adjustment document"


class DocumentStatus(models.TextChoices):
    DRAFT = "DRAFT", "Draft"
    ISSUED = "ISSUED", "Issued"
    VOID = "VOID", "Void"
    SUPERSEDED = "SUPERSEDED", "Superseded"


class QuoteStatus(models.TextChoices):
    REQUESTED = "REQUESTED", "Requested"
    IN_REVIEW = "IN_REVIEW", "In review"
    PROPOSED = "PROPOSED", "Proposed"
    ACCEPTED = "ACCEPTED", "Accepted"
    REJECTED = "REJECTED", "Rejected"
    EXPIRED = "EXPIRED", "Expired"
    CONVERTED = "CONVERTED", "Converted to booking"


class RefundStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    APPROVED = "APPROVED", "Approved"
    PROCESSING = "PROCESSING", "Processing"
    COMPLETED = "COMPLETED", "Completed"
    FAILED = "FAILED", "Failed"
    REJECTED = "REJECTED", "Rejected"


class RefundReason(models.TextChoices):
    CUSTOMER_REQUEST = "CUSTOMER_REQUEST", "Customer request"
    OVERPAYMENT = "OVERPAYMENT", "Overpayment"
    INVENTORY_LOST = "INVENTORY_LOST", "Inventory lost"
    BOOKING_CANCELLED = "BOOKING_CANCELLED", "Booking cancelled"
    GOODWILL = "GOODWILL", "Goodwill"
    GATEWAY_DISPUTE = "GATEWAY_DISPUTE", "Gateway dispute"


class AllocationMode(models.TextChoices):
    """How agency bookings are billed."""

    RESELLER = "RESELLER", "Reseller (net rate)"
    AGENT = "AGENT", "Agent (commission)"


class PriceSegment(models.TextChoices):
    B2C = "B2C", "Retail (B2C)"
    B2B = "B2B", "Agency (B2B)"


class PriceRuleKind(models.TextChoices):
    BASE = "BASE", "Base price"
    SEASONAL = "SEASONAL", "Seasonal adjustment"
    PROMO = "PROMO", "Promotion"
