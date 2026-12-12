"""Widoki PWA: manifest, service worker (serwowany z katalogu głównego) i strona offline."""

import hashlib
import json

from django.conf import settings
from django.contrib.staticfiles import finders

from django.http import JsonResponse
from django.shortcuts import render
from django.templatetags.static import static
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_GET

APP_NAME = "Deutsch Karten"
THEME_COLOR = "#1e3a8a"
BACKGROUND_COLOR = "#f4f6fb"

# Pliki statyczne zapisywane w cache przez service worker (bez stron z danymi użytkownika).
PRECACHE_STATIC = [
    "css/app.css",
    "js/session.js",
    "icons/icon-192.png",
    "icons/icon-512.png",
    "icons/apple-touch-icon.png",
    "icons/favicon-32.png",
]

# Ścieżki omijane przez service worker: strony konta (logowanie, reset hasła z linku w mailu)
# i panel admina zawsze obsługuje sama przeglądarka, bez pośrednictwa SW.
SW_BYPASS_PREFIXES = ["/konto/", "/admin/"]


@require_GET
@cache_control(max_age=3600, public=True)
def manifest(request):
    data = {
        "name": APP_NAME,
        "short_name": "Karten",
        "description": "Fiszki do nauki języka niemieckiego.",
        "lang": "pl",
        "dir": "ltr",
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "orientation": "any",
        "theme_color": THEME_COLOR,
        "background_color": BACKGROUND_COLOR,
        "icons": [
            {"src": static("icons/icon-192.png"), "sizes": "192x192", "type": "image/png", "purpose": "any"},
            {"src": static("icons/icon-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "any"},
            {
                "src": static("icons/icon-maskable-512.png"),
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "maskable",
            },
        ],
    }
    return JsonResponse(
        data,
        content_type="application/manifest+json",
        json_dumps_params={"ensure_ascii": False, "indent": 2},
    )


def _static_version(urls: list[str]) -> str:
    """Wersja cache = hash adresów i zawartości plików. Zmiana CSS/JS/ikon = nowy cache SW."""
    digest = hashlib.sha256(json.dumps(urls).encode())
    for path in PRECACHE_STATIC + ["pwa/sw.js"]:
        found = finders.find(path) or ""
        if not found:
            found = str(settings.BASE_DIR / "templates" / path)
        try:
            with open(found, "rb") as fh:
                digest.update(fh.read())
        except OSError:
            continue
    return digest.hexdigest()[:12]


@require_GET
@cache_control(no_cache=True, max_age=0)
def service_worker(request):
    urls = [static(path) for path in PRECACHE_STATIC]
    offline_url = "/offline/"
    version = _static_version(urls)
    response = render(
        request,
        "pwa/sw.js",
        {
            "cache_name": f"karten-static-{version}",
            "precache_json": json.dumps(urls + [offline_url]),
            "offline_url": offline_url,
            "static_prefix": settings.STATIC_URL,
            "bypass_json": json.dumps(SW_BYPASS_PREFIXES),
            # W DEBUG nazwy plików nie mają hashy – wtedy SW pobiera statyki najpierw z sieci.
            "network_first": settings.DEBUG,
        },
        content_type="application/javascript; charset=utf-8",
    )
    response["Service-Worker-Allowed"] = "/"
    return response


@require_GET
def offline(request):
    """Strona offline – statyczna, bez danych użytkownika (może trafić do cache SW)."""
    return render(request, "pwa/offline.html")
