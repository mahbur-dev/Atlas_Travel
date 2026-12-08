from django.urls import path

from . import views

app_name = "portal"

urlpatterns = [
    path("bookings/", views.my_bookings, name="my_bookings"),
]
