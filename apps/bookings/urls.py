from django.urls import path

from . import views

app_name = "bookings"

urlpatterns = [
    path("hotel/", views.create_hotel, name="create_hotel"),
    path("my/", views.my_bookings, name="my_bookings"),
    # Specific routes first: the dynamic detail pattern would otherwise claim
    # every /stay/<action>/ and /pay/ URL (Django matches in order).
    path("<str:reference>/stay/<str:action>/", views.stay_action, name="stay_action"),
    path("<str:reference>/pay/", views.pay, name="pay"),
    path("<str:reference>/cancel/", views.cancel, name="cancel"),
    path("<str:reference>/documents/<str:document_id>/", views.download_document,
         name="document"),
    path("<str:reference>/", views.booking_detail, name="detail"),
]
