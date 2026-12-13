from django.urls import path

from . import api_views

app_name = "accounts_api"

urlpatterns = [
    path("auth/register/", api_views.RegisterAPIView.as_view(), name="register"),
    path("auth/login/", api_views.LoginAPIView.as_view(), name="login"),
    path("auth/logout/", api_views.LogoutAPIView.as_view(), name="logout"),
    path("auth/token/refresh/", api_views.RefreshAPIView.as_view(), name="token_refresh"),
    path("auth/email/verify/", api_views.VerifyEmailAPIView.as_view(), name="verify_email"),
    path("auth/password/change/", api_views.PasswordChangeAPIView.as_view(),
         name="password_change"),
    path("auth/password/reset/", api_views.PasswordResetAPIView.as_view(),
         name="password_reset"),
    path("auth/password/reset/confirm/", api_views.PasswordResetConfirmAPIView.as_view(),
         name="password_reset_confirm"),
    path("me/", api_views.MeAPIView.as_view(), name="me"),
]
