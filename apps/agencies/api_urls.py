from django.urls import path

from . import api_views

app_name = "agencies_api"

urlpatterns = [
    path("agency/", api_views.AgencyProfileAPIView.as_view(), name="agency"),
    path("credit/", api_views.AgencyCreditAPIView.as_view(), name="credit"),
    path("ledger/", api_views.AgencyLedgerAPIView.as_view(), name="ledger"),
    path("statement/", api_views.AgencyStatementAPIView.as_view(), name="statement"),
    path("statement.csv", api_views.AgencyStatementCSVAPIView.as_view(),
         name="statement-csv"),
    # GET lists the agency's bookings, POST creates one (API_CONTRACTS §6.4).
    path("bookings/", api_views.AgencyBookingCreateAPIView.as_view(), name="bookings"),
    path("quotes/", api_views.AgencyQuotesAPIView.as_view(), name="quotes"),
]
