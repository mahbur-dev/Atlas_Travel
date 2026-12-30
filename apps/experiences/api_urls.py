from django.urls import path

from . import api_views

app_name = "experiences_api"

urlpatterns = [
    path("", api_views.ActivityListAPIView.as_view(), name="list"),
    path("<slug:slug>/", api_views.ActivityDetailAPIView.as_view(), name="detail"),
    path("<slug:slug>/slots/", api_views.ActivitySlotsAPIView.as_view(), name="slots"),
    path("<slug:slug>/book/", api_views.ActivityBookingCreateAPIView.as_view(), name="book"),
    path("experiences/", api_views.ExperienceListAPIView.as_view(), name="experience-list"),
    path("experiences/<slug:slug>/", api_views.ExperienceDetailAPIView.as_view(), name="experience-detail"),
    path("experiences/<slug:slug>/sessions/", api_views.ExperienceSessionsAPIView.as_view(), name="experience-sessions"),
    path("experiences/<slug:slug>/book/", api_views.ExperienceBookingCreateAPIView.as_view(), name="experience-book"),
    path("guides/", api_views.GuideListAPIView.as_view(), name="guide-list"),
    path("guides/<slug:slug>/", api_views.GuideDetailAPIView.as_view(), name="guide-detail"),
    path("guides/<slug:slug>/availability/", api_views.GuideAvailabilityAPIView.as_view(), name="guide-availability"),
    path("guides/<slug:slug>/book/", api_views.GuideBookingCreateAPIView.as_view(), name="guide-book"),
]