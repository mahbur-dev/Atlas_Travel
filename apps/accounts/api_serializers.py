"""Serializers for the Commerce API authentication and profile endpoints."""
from __future__ import annotations

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    agency = serializers.SerializerMethodField()
    agency_role = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ("email", "first_name", "last_name", "phone", "role", "locale",
                  "preferred_currency", "timezone", "email_verified", "agency",
                  "agency_role")
        read_only_fields = fields

    def get_agency(self, obj):
        agency = obj.agency
        return {"code": agency.code, "name": agency.name,
                "status": agency.status} if agency else None

    def get_agency_role(self, obj):
        membership = obj.agency_memberships.filter(is_active=True).first()
        return membership.role if membership else None


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    first_name = serializers.CharField(max_length=80)
    last_name = serializers.CharField(max_length=80, required=False, allow_blank=True)
    phone = serializers.CharField(max_length=24, required=False, allow_blank=True)
    locale = serializers.ChoiceField(choices=("en", "bn"), default="en")
    agree_terms = serializers.BooleanField()

    def validate_email(self, value):
        email = value.strip().lower()
        if User.objects.filter(email=email).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return email

    def validate_agree_terms(self, value):
        if not value:
            raise serializers.ValidationError(
                "You must accept the terms of service and privacy policy."
            )
        return value

    def validate(self, attrs):
        candidate = User(email=attrs["email"], first_name=attrs.get("first_name", ""),
                         last_name=attrs.get("last_name", ""))
        try:
            validate_password(attrs["password"], candidate)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)}) from exc
        return attrs

    def create(self, validated_data):
        from apps.accounts.models import CustomerProfile

        validated_data.pop("agree_terms", None)
        password = validated_data.pop("password")
        # The role is never taken from the request: self-registration is always
        # a customer account.
        user = User(**validated_data, role="CUSTOMER")
        user.set_password(password)
        user.save()
        CustomerProfile.objects.get_or_create(user=user)
        return user


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    otp_code = serializers.CharField(required=False, allow_blank=True, max_length=20)


class ProfileUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("first_name", "last_name", "phone", "locale", "preferred_currency")
        # Role, email, staff flags and token_version are deliberately absent:
        # an API client can never escalate itself.
