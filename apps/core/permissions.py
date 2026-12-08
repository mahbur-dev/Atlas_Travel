"""Reusable DRF permission classes for the Commerce API."""
from __future__ import annotations

from rest_framework.permissions import BasePermission, SAFE_METHODS


class IsStaffUser(BasePermission):
    message = "This operation is limited to platform staff."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and (user.is_staff or user.is_superuser))


class ReadOnly(BasePermission):
    def has_permission(self, request, view):
        return request.method in SAFE_METHODS


class IsAgencyFinance(BasePermission):
    message = "Agency owner, manager or finance role is required."

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if user.is_staff:
            return True
        membership = user.agency_memberships.filter(is_active=True).first()
        return bool(membership and membership.role in {
            "AGENCY_OWNER", "AGENCY_MANAGER", "AGENCY_FINANCE"})
