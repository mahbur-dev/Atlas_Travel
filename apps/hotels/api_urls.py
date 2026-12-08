from django.urls import path

from . import api_views

app_name = "hotels_api"

urlpatterns = [
    path("", api_views.HotelListAPIView.as_view(), name="list"),
    path("<slug:slug>/", api_views.HotelDetailAPIView.as_view(), name="detail"),
    path("<slug:slug>/availability/", api_views.HotelAvailabilityAPIView.as_view(),
         name="availability"),
    path("<slug:slug>/price/", api_views.HotelPriceAPIView.as_view(), name="price"),
    path("<slug:slug>/rooms/<str:room_public_id>/calendar/",
         api_views.HotelCalendarAPIView.as_view(), name="calendar"),
]
