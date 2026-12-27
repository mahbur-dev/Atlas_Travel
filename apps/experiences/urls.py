"""Public activity (experience) URL routes."""
from django.urls import path

from . import views

app_name = "experiences"

urlpatterns = [
    path("activities/<slug:slug>/", views.activity_detail, name="activity_detail"),
]
