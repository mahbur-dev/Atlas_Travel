"""Public activity and experience URL routes."""
from django.urls import path

from . import views

app_name = "experiences"

urlpatterns = [
    path("", views.activity_list, name="list"),
    path("activities/", views.activity_list, name="activity_list"),
    path("activities/<slug:slug>/", views.activity_detail, name="activity_detail"),
    path("activities/<slug:slug>/book/", views.book_activity, name="book_activity"),
    path("experiences/", views.experience_list, name="experience_list"),
    path("experiences/<slug:slug>/", views.experience_detail, name="experience_detail"),
    path("experiences/<slug:slug>/book/", views.book_experience, name="book_experience"),
]