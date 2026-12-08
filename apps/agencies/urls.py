from django.urls import path

from . import views

app_name = "agencies"

urlpatterns = [
    path("", views.agency_dashboard, name="dashboard"),
    path("bookings/", views.agency_bookings, name="bookings"),
    path("statement/", views.agency_statement, name="statement"),
    path("kyc/", views.agency_kyc, name="kyc"),
    path("kyc/documents/<str:token>/", views.agency_kyc_document,
         name="kyc_document"),
]
