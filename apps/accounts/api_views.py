"""Authentication, token and profile endpoints for ``/api/v1/``."""
from __future__ import annotations

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.forms import PasswordResetForm
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.forms import AtlasSetPasswordForm
from apps.accounts.models import CustomerProfile, LoginAttempt
from apps.accounts.services import (
    issue_email_verification,
    verify_email_token,
    verify_mfa_code,
)
from apps.accounts.throttle import (
    account_lock_seconds,
    client_ip,
    ip_lock_seconds,
    register_failure,
    register_success,
)
from apps.core.exceptions import AtlasError
from apps.core.tokens import (
    TokenError,
    claims_match_user,
    issue_token_pair,
    load_refresh_token,
    revoke_tokens,
    rotate_refresh_token,
)

from .api_serializers import (
    LoginSerializer,
    ProfileUpdateSerializer,
    RegisterSerializer,
    UserSerializer,
)

User = get_user_model()


class AuthError(AtlasError):
    pass


def _record_attempt(request, email: str, *, user=None, successful: bool, reason: str = "") -> None:
    LoginAttempt.objects.create(
        email=(email or "")[:254],
        user=user,
        successful=successful,
        reason=reason[:40],
        ip_address=client_ip(request),
        user_agent=(request.headers.get("User-Agent") or "")[:255],
    )


class RegisterAPIView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "register"
    authentication_classes = []

    @extend_schema(request=RegisterSerializer,
                   responses={201: UserSerializer},
                   tags=["auth"], summary="Create a customer account")
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        try:
            issue_email_verification(user, request=request)
        except Exception:  # noqa: BLE001 - registration must not fail when email does
            pass
        return Response(
            {"data": {"user": UserSerializer(user).data,
                      "verification_email_sent": True},
             "meta": {}},
            status=status.HTTP_201_CREATED,
        )


class LoginAPIView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"
    authentication_classes = []

    @extend_schema(request=LoginSerializer,
                   responses={200: OpenApiResponse(description="Token pair")},
                   tags=["auth"], summary="Obtain an access and refresh token")
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].strip().lower()
        password = serializer.validated_data["password"]
        otp_code = (serializer.validated_data.get("otp_code") or "").strip()

        locked = max(account_lock_seconds(email), ip_lock_seconds(client_ip(request)))
        if locked:
            raise AtlasError(
                "ACCOUNT_LOCKED",
                "Too many failed attempts. Try again later.",
                status_code=429,
                details={"retry_after": locked},
            )

        user = authenticate(request, username=email, password=password)
        if user is None:
            register_failure(email, client_ip(request))
            _record_attempt(request, email, successful=False, reason="invalid_credentials")
            # One generic message: never reveal whether the address exists.
            raise AtlasError("AUTH_REQUIRED", "Email or password is incorrect.",
                             status_code=401)
        if not user.is_active:
            _record_attempt(request, email, user=user, successful=False, reason="inactive")
            raise AtlasError("AUTH_REQUIRED", "Email or password is incorrect.",
                             status_code=401)

        if getattr(user, "requires_mfa", False):
            device = getattr(user, "totp_device", None)
            if device is None or device.confirmed_at is None:
                _record_attempt(request, email, user=user, successful=False,
                                reason="mfa_not_enrolled")
                raise AtlasError(
                    "MFA_ENROLLMENT_REQUIRED",
                    "This account must enrol a second factor before using the API.",
                    status_code=403,
                )
            if not otp_code:
                raise AtlasError("MFA_REQUIRED", "A second factor is required.",
                                 status_code=401)
            if not verify_mfa_code(user, otp_code):
                _record_attempt(request, email, user=user, successful=False,
                                reason="mfa_invalid")
                raise AtlasError("MFA_INVALID", "That second factor is not valid.",
                                 status_code=401)

        register_success(email, client_ip(request))
        _record_attempt(request, email, user=user, successful=True)
        user.last_login_ip = client_ip(request)
        user.save(update_fields=["last_login_ip"])
        return Response({"data": issue_token_pair(user), "meta": {}})


class RefreshAPIView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"
    authentication_classes = []

    @extend_schema(request=None, responses={200: OpenApiResponse(description="Token pair")},
                   tags=["auth"], summary="Rotate a refresh token (single use)")
    def post(self, request):
        token = str(request.data.get("refresh_token") or "").strip()
        try:
            claims = load_refresh_token(token)
        except TokenError as exc:
            raise AtlasError("AUTH_REQUIRED", str(exc), status_code=401) from exc
        user = User.objects.filter(pk=claims.get("uid")).first()
        if not claims_match_user(claims, user):
            raise AtlasError("AUTH_REQUIRED", "The refresh token is no longer valid.",
                             status_code=401)
        try:
            pair = rotate_refresh_token(user, str(claims.get("jti") or ""))
        except TokenError as exc:
            raise AtlasError("AUTH_REQUIRED", str(exc), status_code=401) from exc
        return Response({"data": pair, "meta": {}})


class LogoutAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={204: None}, tags=["auth"],
                   summary="Revoke every token for this account")
    def post(self, request):
        revoke_tokens(request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: UserSerializer}, tags=["auth"], summary="Current profile")
    def get(self, request):
        return Response({"data": UserSerializer(request.user).data, "meta": {}})

    @extend_schema(request=ProfileUpdateSerializer, responses={200: UserSerializer},
                   tags=["auth"], summary="Update the current profile")
    def patch(self, request):
        serializer = ProfileUpdateSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({"data": UserSerializer(request.user).data, "meta": {}})


class PasswordChangeAPIView(APIView):
    """Change the signed-in user's password through the API.

    Mirrors ``AtlasPasswordChangeView``. Clears ``must_change_password`` and
    bumps ``token_version`` so tokens issued before the change stop working.
    """

    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={200: OpenApiResponse(description="Changed")},
                   tags=["auth"], summary="Change the current password")
    def post(self, request):
        user = request.user
        data = request.data or {}
        old_password = data.get("old_password") or data.get("current_password") or ""
        new_password = (
            data.get("new_password") or data.get("new_password1") or ""
        )
        confirm = (
            data.get("new_password2")
            or data.get("confirm_password")
            or data.get("new_password_confirm")
        )
        if confirm is None:
            confirm = new_password

        if not old_password or not new_password:
            raise AtlasError(
                "VALIDATION_ERROR", "Current and new passwords are required.",
                status_code=400,
                details={"old_password": ["This field is required."]
                        if not old_password else [],
                        "new_password": ["This field is required."]
                        if not new_password else []},
            )
        if not user.check_password(old_password):
            raise AtlasError(
                "VALIDATION_ERROR", "The current password is incorrect.",
                status_code=400,
                details={"old_password": ["The current password is incorrect."]},
            )
        if confirm != new_password:
            raise AtlasError(
                "VALIDATION_ERROR", "The two passwords do not match.",
                status_code=400,
                details={"new_password2": ["The two passwords do not match."]},
            )
        try:
            validate_password(new_password, user)
        except DjangoValidationError as exc:
            raise AtlasError(
                "VALIDATION_ERROR", "The new password is not acceptable.",
                status_code=400,
                details={"new_password": list(exc.messages)},
            )

        user.set_password(new_password)
        user.must_change_password = False
        user.token_version = (getattr(user, "token_version", 0) or 0) + 1
        user.save(update_fields=["password", "must_change_password", "token_version"])

        try:
            from apps.core.services import record_audit

            record_audit(
                actor=user,
                action="auth.password_changed",
                entity=user,
                summary=f"{user.email} changed their password",
                request=request,
            )
        except Exception:  # noqa: BLE001
            pass

        pair = issue_token_pair(user)
        return Response(
            {"data": {"changed": True, **pair}, "meta": {}},
            status=status.HTTP_200_OK,
        )


class VerifyEmailAPIView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"
    authentication_classes = []

    @extend_schema(request=None, responses={200: OpenApiResponse(description="Verified")},
                   tags=["auth"], summary="Consume an email verification token")
    def post(self, request):
        token = str(request.data.get("token") or "").strip()
        try:
            user = verify_email_token(token)
        except DjangoValidationError as exc:
            raise AtlasError("EMAIL_VERIFICATION_INVALID",
                             " ".join(exc.messages), status_code=400) from exc
        return Response({"data": {"email": user.email, "verified": True}, "meta": {}})


class PasswordResetAPIView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"
    authentication_classes = []

    @extend_schema(request=None, responses={202: OpenApiResponse(description="Accepted")},
                   tags=["auth"], summary="Request a password reset link")
    def post(self, request):
        email = str(request.data.get("email") or "").strip()
        if email:
            form = PasswordResetForm({"email": email})
            if form.is_valid():
                form.save(
                    request=request,
                    use_https=request.is_secure(),
                    email_template_name="auth/password_reset_email.txt",
                    subject_template_name="auth/password_reset_subject.txt",
                )
        # Always the same answer: never disclose whether the address exists.
        return Response({"data": {"sent": True}, "meta": {}},
                        status=status.HTTP_202_ACCEPTED)


class PasswordResetConfirmAPIView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"
    authentication_classes = []

    @extend_schema(request=None, responses={200: OpenApiResponse(description="Changed")},
                   tags=["auth"], summary="Set a new password with a reset token")
    def post(self, request):
        uidb64 = str(request.data.get("uid") or "")
        token = str(request.data.get("token") or "")
        new_password = str(request.data.get("new_password") or "")
        try:
            user_id = force_str(urlsafe_base64_decode(uidb64))
            user = User.objects.get(pk=user_id)
        except (TypeError, ValueError, OverflowError, User.DoesNotExist):
            raise AtlasError("PASSWORD_RESET_INVALID", "This reset link is not valid.",
                             status_code=400)
        if not default_token_generator.check_token(user, token):
            raise AtlasError("PASSWORD_RESET_INVALID", "This reset link is not valid.",
                             status_code=400)
        try:
            validate_password(new_password, user)
        except DjangoValidationError as exc:
            raise AtlasError("VALIDATION_ERROR", "The new password is not acceptable.",
                             status_code=400, details={"new_password": list(exc.messages)})
        user.set_password(new_password)
        user.must_change_password = False
        user.token_version = (getattr(user, "token_version", 0) or 0) + 1
        user.save(update_fields=["password", "must_change_password", "token_version"])
        return Response({"data": {"changed": True}, "meta": {}})
