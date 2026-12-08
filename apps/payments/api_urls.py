from django.urls import path

from . import api_views

app_name = "payments_api"

urlpatterns = [
    path("<str:reference>/", api_views.PaymentDetailAPIView.as_view(), name="detail"),
]
