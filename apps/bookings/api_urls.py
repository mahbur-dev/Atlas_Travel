from django.urls import path

from . import api_views

app_name = "bookings_api"

urlpatterns = [
    path("", api_views.BookingCollectionAPIView.as_view(), name="list"),
    path("<str:reference>/", api_views.BookingDetailAPIView.as_view(), name="detail"),
    path("<str:reference>/status/", api_views.BookingStatusAPIView.as_view(),
         name="status"),
    path("<str:reference>/cancel/", api_views.BookingCancellationAPIView.as_view(),
         name="cancel"),
    path("<str:reference>/transitions/", api_views.BookingTransitionAPIView.as_view(),
         name="transitions"),
]
