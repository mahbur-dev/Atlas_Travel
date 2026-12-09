"""Public and staff preview URL routes for travel guides."""
from django.urls import path

from . import views

app_name = "guides"

urlpatterns = [
    path("", views.guide_list, name="list"),
    path("category/<slug:slug>/", views.guide_category, name="category"),
    path("tag/<slug:slug>/", views.guide_tag, name="tag"),
    path("preview/<uuid:public_id>/", views.guide_preview, name="preview"),
    path("<slug:slug>/", views.guide_detail, name="detail"),
]
