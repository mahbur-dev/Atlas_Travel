"""Root URL configuration."""
from django.conf import settings
from django.conf.urls.i18n import i18n_patterns
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

from apps.core import sitemaps as core_sitemaps
from apps.core import views as core_views
from apps.notifications.webhooks import whatsapp_webhook
from apps.payments import views as payment_views

urlpatterns = [
    path("favicon.ico", RedirectView.as_view(url="/static/img/favicon.svg", permanent=False), name="favicon"),
    path("healthz/", core_views.healthz, name="healthz"),
    path("readyz/", core_views.readyz, name="readyz"),
    path("sitemap.xml", core_sitemaps.sitemap_xml, name="sitemap"),
    path("robots.txt", core_sitemaps.robots_txt, name="robots"),
    path("i18n/", include("django.conf.urls.i18n")),
    path("admin/", admin.site.urls),
    path("api/v1/", include("apps.core.api_urls")),
    path("webhooks/whatsapp/", whatsapp_webhook, name="whatsapp_webhook"),
    path("payments/sslcommerz/callback/<str:result>/",
         payment_views.sslcommerz_callback, name="sslcommerz_callback"),
    path("payments/sslcommerz/ipn/",
         payment_views.sslcommerz_ipn, name="sslcommerz_ipn"),
]

urlpatterns += i18n_patterns(
    path("", include("apps.core.urls")),
    path("accounts/", include("apps.accounts.urls")),
    path("destinations/", include("apps.destinations.urls")),
    path("hotels/", include("apps.hotels.urls")),
    path("packages/", include("apps.packages.urls")),
    path("guides/", include("apps.cms.urls")),
    path("community/", include("apps.community.urls")),
    path("experiences/", include("apps.experiences.urls")),
    path("transfers/", include("apps.transport.urls")),
    path("booking/", include("apps.bookings.urls")),
    path("payments/", include("apps.payments.urls")),
    path("portal/", include("apps.bookings.portal_urls")),
    path("agency/", include("apps.agencies.urls")),
    path("quotes/", include("apps.quotes.urls")),
    path("notifications/", include("apps.notifications.urls")),
    prefix_default_language=True,
)

handler403 = "apps.core.views.error_403"
handler404 = "apps.core.views.error_404"
handler500 = "apps.core.views.error_500"

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
