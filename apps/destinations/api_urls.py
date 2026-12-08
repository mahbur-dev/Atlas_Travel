from django.urls import path

from . import api_views

app_name = "destinations_api"

urlpatterns = [
    path("", api_views.DestinationListAPIView.as_view(), name="list"),
    path("<slug:slug>/", api_views.DestinationDetailAPIView.as_view(), name="detail"),
]
