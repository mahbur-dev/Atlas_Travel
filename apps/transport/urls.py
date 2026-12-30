from django.urls import path

from . import views

app_name = "transport"

urlpatterns = [
    path("", views.transfer_list, name="transfer_list"),
    path("<uuid:public_id>/", views.transfer_detail, name="transfer_detail"),
    path("<uuid:public_id>/book/", views.book_transfer, name="book_transfer"),
]