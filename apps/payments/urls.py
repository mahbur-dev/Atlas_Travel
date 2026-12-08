from django.urls import path

from . import views

app_name = "payments"

urlpatterns = [
    path("sandbox/<str:reference>/", views.sandbox, name="sandbox"),
    path("webhook/<str:gateway_code>/", views.webhook, name="webhook"),
]
