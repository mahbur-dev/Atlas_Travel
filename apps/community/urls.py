from django.urls import path

from . import views

app_name = "community"

urlpatterns = [
    path("profiles/", views.profile_list, name="profile_list"),
    path("profiles/<slug:slug>/", views.profile_detail, name="profile_detail"),
    path("experiences/", views.experience_list, name="experience_list"),
    path("experiences/<uuid:public_id>/", views.experience_detail, name="experience_detail"),
]
