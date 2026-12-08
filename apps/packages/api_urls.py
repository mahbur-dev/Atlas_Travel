from django.urls import path

from . import api_views

app_name = "packages_api"

urlpatterns = [
    path("", api_views.PackageListAPIView.as_view(), name="list"),
    path("<slug:slug>/", api_views.PackageDetailAPIView.as_view(), name="detail"),
    path("<slug:slug>/availability/", api_views.PackageAvailabilityAPIView.as_view(),
         name="availability"),
    path("<slug:slug>/price/", api_views.PackagePriceAPIView.as_view(), name="price"),
    path("<slug:slug>/reviews/", api_views.PackageReviewsAPIView.as_view(),
         name="reviews"),
]
