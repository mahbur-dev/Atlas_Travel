"""Reusable DRF permission classes for the Commerce API."""
from __future__ import annotations

from rest_framework.permissions import BasePermission, SAFE_METHODS

#: Single source of truth for the API endpoints that a user who still has to
#: change their password may reach. Both the DRF permission and the Django
#: middleware import this tuple so the two layers cannot drift apart. Matching
#: is by exact path prefix (``str.startswith``), never by substring, so a route
#: whose path merely contains one of these fragments cannot bypass the policy.
MUST_CHANGE_PASSWORD_API_ALLOWED_PREFIXES = (
    "/api/v1/auth/login/",
    "/api/v1/auth/token/refresh/",
    "/api/v1/auth/logout/",
    "/api/v1/auth/password/reset/",
    "/api/v1/auth/password/change/",
    "/api/v1/auth/email/verify/",
    "/api/v1/auth/register/",
    "/api/v1/health/",
    "/api/v1/schema/",
    "/api/v1/docs/",
    "/api/v1/redoc/",
)


class MustChangePasswordPermission(BasePermission):
    """Deny API access until a flagged user changes their password."""

    message = "You must change your password before using this endpoint."
    code = "PASSWORD_CHANGE_REQUIRED"

    ALLOWED_PREFIXES = MUST_CHANGE_PASSWORD_API_ALLOWED_PREFIXES

    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        if not (user and getattr(user, "is_authenticated", False)):
            return True
        if not getattr(user, "must_change_password", False):
            return True
        path = getattr(request, "path_info", "") or ""
        if any(path.startswith(prefix) for prefix in self.ALLOWED_PREFIXES):
            return True
        from apps.core.exceptions import AtlasError

        raise AtlasError(
            "PASSWORD_CHANGE_REQUIRED", self.message, status_code=403
        )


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
