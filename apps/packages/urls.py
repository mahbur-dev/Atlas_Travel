from django.urls import path

from . import views

app_name = "packages"

urlpatterns = [
    path("", views.package_list, name="list"),
    path("<slug:slug>/", views.package_detail, name="detail"),
    path("<slug:slug>/book/", views.book_package, name="book"),
]
