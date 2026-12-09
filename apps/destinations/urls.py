from django.urls import path

from . import views

app_name = "destinations"

urlpatterns = [
    path("", views.destination_list, name="list"),
    path("preview/<uuid:public_id>/", views.destination_preview, name="preview"),
    path("<slug:slug>/", views.destination_detail, name="detail"),
]
