"""Agency (partner/B2B) API serializers.

Nothing returned here is another agency's data, and no ledger mutation is exposed:
an agency can read its own profile, credit and statement only.
"""
from __future__ import annotations

from rest_framework import serializers

from .kyc import CreditLedgerEntry
from .models import Agency, AgencyMembership


class AgencyMembershipSerializer(serializers.ModelSerializer):
    email = serializers.CharField(source="user.email", read_only=True)

    class Meta:
        model = AgencyMembership
        fields = ("email", "role", "is_active", "can_view_financials")


class AgencyProfileSerializer(serializers.ModelSerializer):
    memberships = AgencyMembershipSerializer(many=True, read_only=True)
    kyc = serializers.SerializerMethodField()
    country = serializers.CharField(source="country.name", read_only=True,
                                     default=None)
    credit = serializers.SerializerMethodField()

    class Meta:
        model = Agency
        fields = ("code", "name", "slug", "status", "tier", "billing_mode",
                  "currency", "commission_pct", "contact_name", "contact_email",
                  "contact_phone", "address", "city", "country", "website",
                  "approved_at", "kyc", "credit", "memberships")

    def get_kyc(self, obj):
        submission = obj.kyc_submissions.order_by("-created_at").first()
        if submission is None:
            return {"status": "NOT_SUBMITTED"}
        return {"status": submission.status,
                "submitted_at": submission.created_at,
                "reviewed_at": submission.reviewed_at}

    def get_credit(self, obj):
        request = self.context.get("request")
        if request is None:
            return None
        membership = request.user.agency_memberships.filter(
            agency=obj, is_active=True).first()
        if not (request.user.is_staff or (
            membership and membership.role in {"AGENCY_OWNER", "AGENCY_MANAGER",
                                                "AGENCY_FINANCE"})):
            return None
        from .services import available_credit, ledger_balance

        return {
            "limit": str(obj.credit_limit),
            "outstanding": str(ledger_balance(obj)),
            "available": str(available_credit(obj)),
        }


class AgencyCreditSerializer(serializers.Serializer):
    currency = serializers.CharField()
    limit = serializers.DecimalField(max_digits=12, decimal_places=2)
    outstanding = serializers.DecimalField(max_digits=14, decimal_places=2)
    available = serializers.DecimalField(max_digits=14, decimal_places=2)
    prepaid = serializers.BooleanField()
    held = serializers.BooleanField()
    reconciled = serializers.BooleanField()


class LedgerEntrySerializer(serializers.ModelSerializer):
    booking = serializers.CharField(source="booking.reference", read_only=True,
                                      default=None)

    class Meta:
        model = CreditLedgerEntry
        fields = ("created_at", "reference", "entry_kind", "direction", "amount",
                  "reason", "balance_after", "booking")


class PartnerPackageBookingCreateSerializer(serializers.Serializer):
    package_slug = serializers.SlugField()
    departure_date = serializers.DateField()
    adults = serializers.IntegerField(min_value=1, max_value=50)
    children = serializers.IntegerField(min_value=0, max_value=50, default=0)
    parties = serializers.IntegerField(min_value=1, max_value=50, default=1)
    coupon_code = serializers.CharField(max_length=32, required=False, allow_blank=True)
    contact_name = serializers.CharField(max_length=160)
    contact_email = serializers.EmailField()
    contact_phone = serializers.CharField(max_length=24, required=False, allow_blank=True)
    special_requests = serializers.CharField(required=False, allow_blank=True,
                                             max_length=2000)
    travellers = serializers.ListField(child=serializers.DictField(), required=False)
    input_hash = serializers.CharField(max_length=80)
