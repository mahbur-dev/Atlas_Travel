"""Authentication, registration, MFA and email-verification views."""
from __future__ import annotations

from django.contrib import messages
from django.contrib.auth import login, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import (
    LoginView,
    LogoutView,
    PasswordChangeView,
    PasswordResetCompleteView,
    PasswordResetConfirmView,
    PasswordResetDoneView,
    PasswordResetView,
)
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import translation
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_http_methods, require_POST

from apps.core.services import record_audit
from apps.core.tokens import revoke_tokens

from .forms import (
    AccountSettingsForm,
    AtlasAuthenticationForm,
    AtlasPasswordChangeForm,
    AtlasPasswordResetForm,
    AtlasSetPasswordForm,
    MFAForm,
    ProfileForm,
    SignupForm,
)
from .models import CustomerProfile
from .session_policy import apply_session_policy
from .services import (
    MFA_SESSION_KEY,
    confirm_mfa_enrollment,
    disable_mfa,
    enrollment_payload,
    issue_email_verification,
    verify_email_token,
    verify_mfa_code,
)


def _safe_next(request, default: str = "core:dashboard") -> str:
    candidate = request.POST.get("next") or request.GET.get("next") or ""
    if candidate and url_has_allowed_host_and_scheme(
        candidate, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return candidate
    return reverse(default)


class AtlasLoginView(LoginView):
    template_name = "auth/login.html"
    form_class = AtlasAuthenticationForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        # A new password authentication always starts an unverified MFA session.
        self.request.session.pop(MFA_SESSION_KEY, None)
        response = super().form_valid(form)
        apply_session_policy(self.request, self.request.user)
        record_audit(
            actor=self.request.user,
            action="auth.login",
            entity=self.request.user,
            summary=f"{self.request.user.email} signed in",
            request=self.request,
        )
        return response

    def get_success_url(self):
        return _safe_next(self.request)


@require_http_methods(["GET", "POST"])
def signup(request):
    if request.user.is_authenticated:
        return redirect("core:dashboard")
    form = SignupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        CustomerProfile.objects.get_or_create(user=user)
        login(request, user, backend="apps.accounts.backends.EmailBackend")
        apply_session_policy(request, user)
        record_audit(actor=user, action="auth.signup", entity=user,
                     summary=f"{user.email} registered", request=request)
        try:
            issue_email_verification(user, request=request)
        except Exception:  # noqa: BLE001 - signup must not fail when email does
            messages.warning(
                request,
                _("Your account is ready, but we could not send the verification "
                  "email. Use “Resend verification” from your profile."),
            )
        else:
            messages.success(
                request,
                _("Welcome to Atlas. Check your inbox for the verification link — "
                  "you need it before your first booking."),
            )
        # Preserve the page the visitor intended to reach. The destination is
        # safe-checked here and again after e-mail verification.
        next_url = _safe_next(request, default="core:dashboard")
        request.session["post_signup_next"] = (
            next_url if next_url != reverse("core:dashboard") else ""
        )
        return redirect(next_url)
    return render(request, "auth/signup.html", {
        "form": form,
        # Keep the destination when a validation error re-renders the form.
        "next": request.POST.get("next") or request.GET.get("next", ""),
    })


@login_required
@require_http_methods(["GET", "POST"])
def account_settings(request):
    """Central account settings: preferences plus links to security pages."""
    form = AccountSettingsForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        previous_locale = request.user.locale
        form.save()
        messages.success(request, _("Your account settings have been saved."))
        new_locale = form.cleaned_data["locale"]
        if new_locale != previous_locale:
            # Presentation only: send the customer to the same page in the
            # chosen language. ``override`` restores the previous language.
            with translation.override(new_locale):
                return redirect("accounts:settings")
        return redirect("accounts:settings")
    from .whatsapp_views import _whatsapp_state

    return render(request, "auth/account_settings.html", {
        "form": form,
        "whatsapp": _whatsapp_state(request.user),
    })


@login_required
@require_http_methods(["GET", "POST"])
def profile(request):
    form = ProfileForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, _("Your profile has been updated."))
        return redirect("accounts:profile")
    return render(request, "auth/profile.html", {"form": form})


# ---------------------------------------------------------------------------
# Email verification
# ---------------------------------------------------------------------------
def verify_email(request, token: str):
    try:
        user = verify_email_token(token)
    except ValidationError as exc:
        messages.error(request, " ".join(exc.messages))
        return redirect("accounts:login")
    record_audit(actor=user, action="auth.email_verified", entity=user,
                 summary=f"{user.email} verified their email", request=request)
    messages.success(request, _("Your email address is verified. You can book now."))
    if request.user.is_authenticated and request.user.pk == user.pk:
        pending = request.session.pop("post_signup_next", "")
        if pending and url_has_allowed_host_and_scheme(
            pending, allowed_hosts={request.get_host()}, require_https=request.is_secure()
        ):
            return redirect(pending)
        return redirect("core:dashboard")
    return redirect("accounts:login")


@login_required
@require_POST
def resend_verification(request):
    if request.user.email_verified:
        messages.info(request, _("Your email address is already verified."))
    else:
        issue_email_verification(request.user, request=request)
        messages.success(request, _("A fresh verification link is on its way."))
    return redirect("accounts:profile")


# ---------------------------------------------------------------------------
# MFA
# ---------------------------------------------------------------------------
@login_required
@require_http_methods(["GET", "POST"])
def mfa_setup(request):
    """Enrol a TOTP authenticator. Accessible without a verified MFA session."""
    device = getattr(request.user, "totp_device", None)
    if device is not None and device.confirmed_at is not None:
        return redirect(f"{reverse('accounts:mfa_verify')}?next={_safe_next(request)}")

    try:
        payload = enrollment_payload(request.user)
    except ValidationError as exc:
        # The stored secret cannot be read with the configured key(s). Fail
        # safely with an actionable message; never show or log the ciphertext.
        messages.error(request, " ".join(exc.messages))
        return redirect("accounts:profile")
    if request.method == "POST":
        try:
            codes = confirm_mfa_enrollment(request.user, request.POST.get("code", ""))
        except ValidationError as exc:
            messages.error(request, " ".join(exc.messages))
        else:
            request.session[MFA_SESSION_KEY] = request.user.pk
            apply_session_policy(request, request.user)
            record_audit(actor=request.user, action="auth.mfa_enrolled",
                         entity=request.user, summary="MFA enabled", request=request)
            messages.success(
                request,
                _("Two-factor authentication is now protecting this account."),
            )
            return render(request, "auth/mfa_recovery_codes.html", {
                "codes": codes, "next": _safe_next(request),
            })
    return render(request, "auth/mfa_setup.html", {
        "payload": payload, "next": _safe_next(request), "form": MFAForm(),
    })


@login_required
@require_http_methods(["GET", "POST"])
def mfa_verify(request):
    # SW-09: the second factor is already satisfied for this session. Rendering
    # the form again after a refresh/back would ask for a code that is not
    # needed and leaves the browser on a page whose submit implies a new login.
    # Send the session to where it was going instead.
    if request.session.get(MFA_SESSION_KEY) == request.user.pk:
        return redirect(_safe_next(request))

    device = getattr(request.user, "totp_device", None)
    if device is None or device.confirmed_at is None:
        return redirect(f"{reverse('accounts:mfa_setup')}?next={_safe_next(request)}")

    if request.method == "POST":
        if verify_mfa_code(request.user, request.POST.get("code", "")):
            request.session[MFA_SESSION_KEY] = request.user.pk
            apply_session_policy(request, request.user)
            record_audit(actor=request.user, action="auth.mfa_verified",
                         entity=request.user, summary="Second factor accepted",
                         request=request)
            return redirect(_safe_next(request))
        messages.error(request, _("That code is not valid. Try the next one."))
    return render(request, "auth/mfa_verify.html", {
        "next": _safe_next(request), "form": MFAForm(),
    })


@login_required
@require_POST
def mfa_disable(request):
    # Resetting a factor requires proving the current one, otherwise an attacker
    # with only a stolen password could wipe the enrolment.
    if request.session.get(MFA_SESSION_KEY) != request.user.pk:
        return redirect(f"{reverse('accounts:mfa_verify')}?next={_safe_next(request)}")
    disable_mfa(request.user)
    request.session.pop(MFA_SESSION_KEY, None)
    record_audit(actor=request.user, action="auth.mfa_disabled", entity=request.user,
                 summary="MFA reset", request=request)
    messages.warning(request, _("Two-factor authentication was reset. Set it up again."))
    return redirect("accounts:mfa_setup")


# ---------------------------------------------------------------------------
# Password change (signed-in) and logout
# ---------------------------------------------------------------------------
class AtlasPasswordChangeView(PasswordChangeView):
    """Change the password while signed in; requires the current password."""

    template_name = "auth/password_change.html"
    form_class = AtlasPasswordChangeForm
    success_url = reverse_lazy("accounts:settings")

    def form_valid(self, form):
        response = super().form_valid(form)
        user = self.request.user
        if user.must_change_password:
            user.must_change_password = False
            user.save(update_fields=["must_change_password"])
        # A password change revokes every API token issued before it.
        revoke_tokens(user)
        record_audit(
            actor=user,
            action="auth.password_changed",
            entity=user,
            summary=f"{user.email} changed their password",
            request=self.request,
        )
        messages.success(self.request, _("Your password has been changed."))
        return response


class AtlasLogoutView(LogoutView):
    """Sign out of the web session and revoke issued API tokens.

    Revoking bumps ``token_version``, so every refresh token issued before this
    sign-out stops working. API clients must sign in again; that is the intended
    effect of an explicit customer sign-out.
    """

    next_page = "core:home"

    def post(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            revoke_tokens(request.user)
        return super().post(request, *args, **kwargs)


# ---------------------------------------------------------------------------
# Password reset (built-in views; secure token + expiry configured in settings)
# ---------------------------------------------------------------------------
class AtlasPasswordResetView(PasswordResetView):
    template_name = "auth/password_reset.html"
    form_class = AtlasPasswordResetForm
    email_template_name = "auth/password_reset_email.txt"
    subject_template_name = "auth/password_reset_subject.txt"
    success_url = reverse_lazy("accounts:password_reset_done")


class AtlasPasswordResetDoneView(PasswordResetDoneView):
    template_name = "auth/password_reset_done.html"


class AtlasPasswordResetConfirmView(PasswordResetConfirmView):
    template_name = "auth/password_reset_confirm.html"
    form_class = AtlasSetPasswordForm
    success_url = reverse_lazy("accounts:password_reset_complete")

    def form_valid(self, form):
        # A password reset is a full credential change: clear any forced-change
        # flag and revoke every API token issued before it.
        response = super().form_valid(form)
        user = getattr(self, "user", None)
        if user is not None:
            if getattr(user, "must_change_password", False):
                user.must_change_password = False
                user.save(update_fields=["must_change_password"])
            revoke_tokens(user)
        return response


class AtlasPasswordResetCompleteView(PasswordResetCompleteView):
    template_name = "auth/password_reset_complete.html"
