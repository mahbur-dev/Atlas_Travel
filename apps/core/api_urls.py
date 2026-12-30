"""API v1 root. Domain routers are mounted here as each module lands."""
from django.conf import settings
from django.urls import include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

from apps.accounts import api_views as accounts_api
from apps.bookings import api_views as bookings_api
from apps.payments import api_views as payments_api
from apps.quotes import api_views as quotes_api

from . import views
from . import api_search as search_api

app_name = "api"

urlpatterns = [
    path("health/", views.api_health, name="health"),
    path("search/autocomplete/", search_api.AutocompleteAPIView.as_view(),
         name="search-autocomplete"),
    path("search/discover/", search_api.DiscoveryAPIView.as_view(),
         name="search-discover"),

    # Authentication and account
    path("", include("apps.accounts.api_urls")),

    # Catalogue
    path("destinations/", include("apps.destinations.api_urls")),
    path("packages/", include("apps.packages.api_urls")),
    path("hotels/", include("apps.hotels.api_urls")),
    path("experiences/", include("apps.experiences.api_urls")),
    path("transfers/", include("apps.transport.api_urls")),

    # Commerce
    path("bookings/", include("apps.bookings.api_urls")),
    path("bookings/<str:reference>/payments/",
         payments_api.PaymentInitiateAPIView.as_view(), name="booking-payments"),
    path("bookings/<str:reference>/refunds/",
         payments_api.RefundRequestAPIView.as_view(), name="booking-refunds"),
    path("hotel-bookings/", bookings_api.HotelBookingCreateAPIView.as_view(),
         name="hotel-booking-create"),
    path("me/bookings/", bookings_api.BookingCollectionAPIView.as_view(),
         name="my-bookings"),
    path("payments/", include("apps.payments.api_urls")),
    path("refunds/<uuid:public_id>/", payments_api.RefundDetailAPIView.as_view(),
         name="refund-detail"),
    path("webhooks/payments/<str:provider_code>/",
         payments_api.PaymentWebhookAPIView.as_view(), name="payment-webhook"),
    path("quote-requests/", quotes_api.QuoteRequestCreateAPIView.as_view(),
         name="quote-request-create"),
    path("quote-requests/<uuid:public_id>/",
         quotes_api.QuoteRequestDetailAPIView.as_view(), name="quote-request-detail"),
    path("quote-requests/<uuid:public_id>/messages/",
         quotes_api.QuoteMessageAPIView.as_view(), name="quote-request-messages"),
    path("quotes/<uuid:public_id>/", quotes_api.QuoteDetailAPIView.as_view(),
         name="quote-detail"),
    path("quotes/<uuid:public_id>/accept/", quotes_api.QuoteAcceptAPIView.as_view(),
         name="quote-accept"),
    path("quotes/<uuid:public_id>/decline/", quotes_api.QuoteDeclineAPIView.as_view(),
         name="quote-decline"),
    path("partner/", include("apps.agencies.api_urls")),
    path("", include("apps.notifications.api_urls")),
    path("inventory/", include("apps.inventory.api_urls")),

    # OpenAPI and local documentation
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
]

# Interactive docs are local/staging only; never production.
if not getattr(settings, "IS_PROD", False):
    urlpatterns += [
        path("docs/", SpectacularSwaggerView.as_view(url_name="api:schema"),
             name="swagger-ui"),
        path("redoc/", SpectacularRedocView.as_view(url_name="api:schema"),
             name="redoc"),
    ]
