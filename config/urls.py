from django.contrib import admin
from django.urls import include, path

from . import pwa

admin.site.site_header = "Deutsch Karten — administracja"
admin.site.site_title = "Deutsch Karten"
admin.site.index_title = "Panel administracyjny"

urlpatterns = [
    path("manifest.webmanifest", pwa.manifest, name="manifest"),
    path("sw.js", pwa.service_worker, name="service_worker"),
    path("offline/", pwa.offline, name="offline"),
    path("admin/", admin.site.urls),
    path("konto/", include("accounts.urls")),
    path("", include("study.urls")),
    path("", include("cards.urls")),
]
