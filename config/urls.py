"""URL configuration for public pages and the custom NIVOX panel."""
from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path

urlpatterns = [
    path("panel/realisations/", include("apps.portfolio.panel_urls")),
    path("panel/actualites/", include("apps.actualites.panel_urls")),
    path("panel/newsletter/", include("apps.newsletter.panel_urls")),
    path("panel/reseau/", include("apps.network.panel_urls")),
    path("panel/", include("apps.core.urls")),
    path("realisations/", include("apps.portfolio.urls")),
    path("actualites/", include("apps.actualites.urls")),
    path("newsletter/", include("apps.newsletter.urls")),
    path("reseau/", include("apps.network.urls")),
    path("", include("apps.contacts.urls")),
    path("", include("apps.pages.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
