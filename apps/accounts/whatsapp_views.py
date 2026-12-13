"""Customer-facing WhatsApp number verification, opt-in and account recovery.

The transport lives in ``apps.notifications``. These views only collect the
phone number, the explicit opt-in, the one-time code and the new password.
Nothing here sends a message directly; every send goes through
``apps.notifications.otp`` so the same limits and audit trail apply.

Security rules:

* A number is only saved on the account after the code sent to it is verified.
* Consent is recorded with the wording version that was shown.
* The start of a password reset never reveals whether a number has an account.
* OTP issue and verify failures return stable reasons, never whether a phone
  exists.
"""

from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import get_language
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_POST

from apps.core.services import record_audit
from apps.core.tokens import revoke_tokens
from apps.notifications.models import OtpChallenge, VerifiedPhone
from apps.notifications.otp import OtpError, issue_otp, verify_otp
from apps.notifications.whatsapp import (
    config,
    has_active_consent,
    is_enabled,
    normalize_phone,
    record_consent,
    revoke_consent,
    support_link,
    verified_phone_for,
)

from .forms import OtpForm, PhoneVerifyForm, WhatsAppResetForm, AtlasSetPasswordForm

User = get_user_model()

PENDING_PHONE_KEY = "whatsapp_pending_phone"
PENDING_CONSENT_KEY = "whatsapp_pending_consent"
RESET_PHONE_KEY = "pwreset_whatsapp_phone"
RESET_USER_KEY = "pwreset_whatsapp_user"
RESET_VERIFIED_KEY = "pwreset_whatsapp_verified_at"

#: How long a verified OTP lets a customer choose a new password.
RESET_VERIFIED_WINDOW_SECONDS = 15 * 60


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _client_ip(request) -> str | None:
    return request.META.get("REMOTE_ADDR") or None


def _rate_limited(key: str, limit: int, window_seconds: int) -> bool:
    """True when ``key`` already used its allowance inside the window."""
    try:
        if cache.add(key, 1, window_seconds):
            return False
        return int(cache.incr(key)) > limit
    except (ValueError, OSError):
        # A cache without incr support must not block the request.
        return False


def _otp_error_message(exc: OtpError) -> str:
    return {
        "invalid_phone": _("Enter a valid phone number with its country code."),
        "channel_disabled": _(
            "WhatsApp verification is not open yet. Please try again later."
        ),
        "resend_too_soon": _(
            "Please wait a moment before asking for another code."
        ),
        "too_many_requests": _(
            "Too many codes were sent to this number today. Try again tomorrow."
        ),
        "delivery_failed": _(
            "We could not send the code. Check the number and try again."
        ),
        "invalid_code": _("That code is not correct. Check it and try again."),
        "expired": _("That code has expired. Request a new one."),
        "too_many_attempts": _(
            "Too many wrong codes. Request a new code to continue."
        ),
    }.get(exc.code, _("We could not complete that. Please try again."))


def _consent_version() -> str:
    return str(config().get("CONSENT_VERSION") or "2026-12")


def _resend_wait_seconds(phone: str, purpose: str) -> int:
    """Seconds left before another code may be sent to this number."""
    if not phone:
        return 0
    row = (
        OtpChallenge.objects.filter(phone=phone, purpose=purpose)
        .order_by("-created_at")
        .first()
    )
    if row is None:
        return 0
    raw_window = config().get("OTP_RESEND_SECONDS")
    window = int(60 if raw_window in (None, "") else raw_window)
    elapsed = (timezone.now() - row.created_at).total_seconds()
    return max(0, int(window - elapsed))


def _whatsapp_state(user) -> dict:
    """Everything the account page needs to describe the channel status."""
    phone = verified_phone_for(user)
    consent = has_active_consent(user, phone) if phone else False
    return {
        "available": is_enabled(),
        "verified_phone": phone,
        "consent_active": consent,
        "consent_version": _consent_version(),
        "support_link": support_link(),
    }


# ---------------------------------------------------------------------------
# Phone verification and opt-in
# ---------------------------------------------------------------------------
@login_required
@require_http_methods(["GET", "POST"])
def whatsapp_phone(request):
    """Ask for a number and the explicit WhatsApp opt-in, then send a code."""
    state = _whatsapp_state(request.user)
    if request.method == "POST":
        if not state["available"]:
            messages.warning(
                request,
                _("WhatsApp verification is not open yet. Please try again later."),
            )
            return redirect("accounts:whatsapp_phone")
        if _rate_limited(f"wa-otp:{request.user.pk}", 5, 3600):
            messages.error(
                request,
                _("You asked for several codes in the last hour. Try again later."),
            )
            return redirect("accounts:whatsapp_phone")
        form = PhoneVerifyForm(request.POST)
        if form.is_valid():
            phone = form.cleaned_data["phone"]
            try:
                issue_otp(
                    phone,
                    OtpChallenge.Purpose.PHONE_CHANGE,
                    user=request.user,
                    request_ip=_client_ip(request),
                    locale=get_language() or "en",
                )
            except OtpError as exc:
                messages.error(request, _otp_error_message(exc))
            else:
                request.session[PENDING_PHONE_KEY] = phone
                request.session[PENDING_CONSENT_KEY] = form.cleaned_data["consent"]
                record_audit(
                    actor=request.user, action="whatsapp.otp_requested",
                    entity=request.user, summary="WhatsApp code requested",
                    request=request,
                )
                messages.success(
                    request,
                    _("We sent a 6-digit code to %(phone)s on WhatsApp.")
                    % {"phone": phone},
                )
                return redirect("accounts:whatsapp_verify")
    else:
        form = PhoneVerifyForm(
            initial={
                "phone": state["verified_phone"] or getattr(request.user, "phone", ""),
            }
        )
    return render(request, "auth/whatsapp_phone.html", {
        "form": form, "state": state,
    })


@login_required
@require_http_methods(["GET", "POST"])
def whatsapp_verify(request):
    """Enter the code that proves the customer owns the number."""
    state = _whatsapp_state(request.user)
    phone = request.session.get(PENDING_PHONE_KEY, "")
    if not phone:
        return redirect("accounts:whatsapp_phone")
    wait = _resend_wait_seconds(phone, OtpChallenge.Purpose.PHONE_CHANGE)
    if request.method == "POST":
        form = OtpForm(request.POST)
        if form.is_valid():
            try:
                verify_otp(
                    phone,
                    OtpChallenge.Purpose.PHONE_CHANGE,
                    form.cleaned_data["code"],
                    mark_verified_for=request.user,
                )
            except OtpError as exc:
                messages.error(request, _otp_error_message(exc))
                if exc.code in {"expired", "too_many_attempts"}:
                    for key in (PENDING_PHONE_KEY, PENDING_CONSENT_KEY):
                        request.session.pop(key, None)
                    return redirect("accounts:whatsapp_phone")
                wait = _resend_wait_seconds(phone, OtpChallenge.Purpose.PHONE_CHANGE)
            else:
                opted_in = bool(request.session.pop(PENDING_CONSENT_KEY, False))
                request.session.pop(PENDING_PHONE_KEY, None)
                if opted_in:
                    record_consent(
                        request.user, phone, version=_consent_version(),
                        source="account_settings",
                    )
                record_audit(
                    actor=request.user, action="whatsapp.phone_verified",
                    entity=request.user, summary="WhatsApp number verified",
                    request=request,
                )
                messages.success(
                    request,
                    _("Your WhatsApp number is verified.") if not opted_in
                    else _("Your WhatsApp number is verified and you are opted in."),
                )
                return redirect("accounts:settings")
    else:
        form = OtpForm()
    return render(request, "auth/whatsapp_verify.html", {
        "form": form, "state": state, "phone": phone, "resend_wait": wait,
    })


@login_required
@require_POST
def whatsapp_resend(request):
    """Send a fresh code for the pending number, honouring the cooldown."""
    phone = request.session.get(PENDING_PHONE_KEY, "")
    if not phone:
        return redirect("accounts:whatsapp_phone")
    if _rate_limited(f"wa-otp:{request.user.pk}", 5, 3600):
        messages.error(
            request,
            _("You asked for several codes in the last hour. Try again later."),
        )
        return redirect("accounts:whatsapp_verify")
    try:
        issue_otp(
            phone, OtpChallenge.Purpose.PHONE_CHANGE, user=request.user,
            request_ip=_client_ip(request), locale=get_language() or "en",
        )
    except OtpError as exc:
        messages.error(request, _otp_error_message(exc))
    else:
        messages.success(request, _("We sent a new code on WhatsApp."))
    return redirect("accounts:whatsapp_verify")


@login_required
@require_POST
def whatsapp_opt_in(request):
    """Opt in a number that is already verified, without sending a code."""
    phone = verified_phone_for(request.user)
    if not phone:
        messages.error(
            request, _("Verify your WhatsApp number before you opt in."),
        )
        return redirect("accounts:whatsapp_phone")
    record_consent(
        request.user, phone, version=_consent_version(), source="account_settings",
    )
    record_audit(
        actor=request.user, action="whatsapp.consent_granted", entity=request.user,
        summary="WhatsApp messages opted in", request=request,
    )
    messages.success(request, _("You will receive updates on WhatsApp."))
    return redirect("accounts:settings")


@login_required
@require_POST
def whatsapp_opt_out(request):
    """Withdraw consent. The verified number stays on the account."""
    extra = request.POST.get("phone", "")
    phone = verified_phone_for(request.user)
    if extra and normalize_phone(extra) not in {"", phone}:
        phone = normalize_phone(extra)
    if phone:
        revoke_consent(request.user, phone)
        record_audit(
            actor=request.user, action="whatsapp.consent_revoked",
            entity=request.user, summary="WhatsApp messages opted out",
            request=request,
        )
    messages.success(request, _("You will no longer receive WhatsApp messages."))
    return redirect("accounts:settings")


# ---------------------------------------------------------------------------
# Password recovery with a WhatsApp code
# ---------------------------------------------------------------------------
@require_http_methods(["GET", "POST"])
def password_reset_whatsapp(request):
    """Start a reset. The answer is the same whether the number exists or not."""
    if not is_enabled():
        messages.warning(
            request,
            _("WhatsApp recovery is not open yet. Reset your password by email."),
        )
        return redirect("accounts:password_reset")
    form = WhatsAppResetForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        if _rate_limited(f"wa-reset-ip:{_client_ip(request) or 'unknown'}", 10, 3600):
            messages.error(
                request,
                _("Too many reset requests from this connection. Try again later."),
            )
            return render(request, "auth/password_reset_whatsapp.html", {"form": form})
        phone = form.cleaned_data["phone"]
        user = (
            VerifiedPhone.objects.filter(phone=phone, user__is_active=True)
            .select_related("user")
            .order_by("-verified_at")
            .first()
        )
        request.session[RESET_PHONE_KEY] = phone
        request.session.pop(RESET_USER_KEY, None)
        if user is not None:
            request.session[RESET_USER_KEY] = user.user_id
            try:
                issue_otp(
                    phone, OtpChallenge.Purpose.RESET, user=user.user,
                    request_ip=_client_ip(request), locale=get_language() or "en",
                )
            except OtpError:
                # Deliberately silent: the next page looks identical either way.
                pass
        # Clear the verified marker from any earlier attempt.
        request.session.pop(RESET_VERIFIED_KEY, None)
        return redirect("accounts:password_reset_whatsapp_verify")
    return render(request, "auth/password_reset_whatsapp.html", {"form": form})


@require_http_methods(["GET", "POST"])
def password_reset_whatsapp_verify(request):
    """Check the code and open the new-password form for this session."""
    phone = request.session.get(RESET_PHONE_KEY, "")
    if not phone:
        return redirect("accounts:password_reset_whatsapp")
    if request.method == "POST":
        form = OtpForm(request.POST)
        if form.is_valid():
            user_id = request.session.get(RESET_USER_KEY)
            if not user_id:
                messages.error(request, _otp_error_message(OtpError("invalid_code")))
            else:
                try:
                    verify_otp(
                        phone, OtpChallenge.Purpose.RESET, form.cleaned_data["code"],
                    )
                except OtpError as exc:
                    messages.error(request, _otp_error_message(exc))
                else:
                    request.session[RESET_USER_KEY] = user_id
                    request.session[RESET_VERIFIED_KEY] = timezone.now().isoformat()
                    request.session.pop(RESET_PHONE_KEY, None)
                    record_audit(
                        actor=User.objects.filter(pk=user_id).first(),
                        action="auth.password_reset_whatsapp_verified",
                        summary="WhatsApp code accepted for password reset",
                        request=request,
                    )
                    return redirect("accounts:password_reset_whatsapp_set")
    else:
        form = OtpForm()
    wait = _resend_wait_seconds(phone, OtpChallenge.Purpose.RESET)
    return render(request, "auth/password_reset_whatsapp_verify.html", {
        "form": form, "phone": phone, "resend_wait": wait,
    })


def _reset_session_valid(request) -> bool:
    stamp = request.session.get(RESET_VERIFIED_KEY)
    if not stamp:
        return False
    try:
        verified_at = timezone.datetime.fromisoformat(stamp)
    except (TypeError, ValueError):
        return False
    if timezone.is_naive(verified_at):
        verified_at = timezone.make_aware(verified_at)
    return timezone.now() - verified_at <= timedelta(
        seconds=RESET_VERIFIED_WINDOW_SECONDS
    )


@require_http_methods(["GET", "POST"])
def password_reset_whatsapp_set(request):
    """Set a new password after a verified code, then close the session."""
    user_id = request.session.get(RESET_USER_KEY)
    if not user_id or not _reset_session_valid(request):
        messages.warning(
            request, _("That reset session ended. Start again to continue."),
        )
        return redirect("accounts:password_reset_whatsapp")
    user = User.objects.filter(pk=user_id, is_active=True).first()
    if user is None:
        return redirect("accounts:password_reset_whatsapp")
    form = AtlasSetPasswordForm(user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        revoke_tokens(user)
        record_audit(
            actor=user, action="auth.password_reset", entity=user,
            summary="Password reset with a WhatsApp code", request=request,
        )
        for key in (RESET_USER_KEY, RESET_VERIFIED_KEY, RESET_PHONE_KEY):
            request.session.pop(key, None)
        messages.success(request, _("Your password has been changed. Sign in."))
        return redirect("accounts:password_reset_complete")
    return render(request, "auth/password_reset_whatsapp_set.html", {"form": form})


def whatsapp_reset_cancel(request):
    """Forget a pending recovery attempt."""
    for key in (RESET_USER_KEY, RESET_VERIFIED_KEY, RESET_PHONE_KEY):
        request.session.pop(key, None)
    return redirect("accounts:password_reset")
