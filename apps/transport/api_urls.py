from django.urls import path

from . import api_views

app_name = "transport_api"

urlpatterns = [
    path("", api_views.TransportServiceListAPIView.as_view(), name="list"),
    path("<uuid:public_id>/", api_views.TransportServiceDetailAPIView.as_view(), name="detail"),
    path("<uuid:public_id>/slots/", api_views.TransportSlotsAPIView.as_view(), name="slots"),
    path("<uuid:public_id>/book/", api_views.TransportBookingCreateAPIView.as_view(), name="book"),
]