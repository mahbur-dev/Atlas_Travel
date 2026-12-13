from django.urls import path

from . import views, whatsapp_views

app_name = "accounts"

urlpatterns = [
    path("login/", views.AtlasLoginView.as_view(), name="login"),
    path("logout/", views.AtlasLogoutView.as_view(), name="logout"),
    path("signup/", views.signup, name="signup"),
    path("profile/", views.profile, name="profile"),
    path("settings/", views.account_settings, name="settings"),
    path("password/change/", views.AtlasPasswordChangeView.as_view(),
         name="password_change"),
    path("verify-email/<str:token>/", views.verify_email, name="verify_email"),
    path("verify-email/resend/", views.resend_verification, name="resend_verification"),
    path("mfa/setup/", views.mfa_setup, name="mfa_setup"),
    path("mfa/verify/", views.mfa_verify, name="mfa_verify"),
    path("mfa/disable/", views.mfa_disable, name="mfa_disable"),
    # WhatsApp number verification, opt-in and account recovery.
    path("whatsapp/", whatsapp_views.whatsapp_phone, name="whatsapp_phone"),
    path("whatsapp/verify/", whatsapp_views.whatsapp_verify, name="whatsapp_verify"),
    path("whatsapp/resend/", whatsapp_views.whatsapp_resend, name="whatsapp_resend"),
    path("whatsapp/opt-in/", whatsapp_views.whatsapp_opt_in, name="whatsapp_opt_in"),
    path("whatsapp/opt-out/", whatsapp_views.whatsapp_opt_out, name="whatsapp_opt_out"),
    path("password/reset/whatsapp/", whatsapp_views.password_reset_whatsapp,
         name="password_reset_whatsapp"),
    path("password/reset/whatsapp/verify/", whatsapp_views.password_reset_whatsapp_verify,
         name="password_reset_whatsapp_verify"),
    path("password/reset/whatsapp/set/", whatsapp_views.password_reset_whatsapp_set,
         name="password_reset_whatsapp_set"),
    path("password/reset/whatsapp/cancel/", whatsapp_views.whatsapp_reset_cancel,
         name="password_reset_whatsapp_cancel"),
    path("password/reset/", views.AtlasPasswordResetView.as_view(), name="password_reset"),
    path("password/reset/sent/", views.AtlasPasswordResetDoneView.as_view(),
         name="password_reset_done"),
    path("password/reset/complete/", views.AtlasPasswordResetCompleteView.as_view(),
         name="password_reset_complete"),
    path("password/reset/<uidb64>/<token>/", views.AtlasPasswordResetConfirmView.as_view(),
         name="password_reset_confirm"),
]
