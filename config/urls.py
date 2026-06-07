"""Root URL configuration for the Local Sports & Activity Finder."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls", namespace="accounts")),
    path("events/", include("events.urls", namespace="events")),
    # Send the bare root to the event listing.
    path("", RedirectView.as_view(pattern_name="events:list", permanent=False)),
]

# Serve user-uploaded media (profile pictures) during development.
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
