/* Service worker Deutsch Karten.
 * Cache'uje WYŁĄCZNIE pliki statyczne (CSS, JS, ikony) oraz stronę offline.
 * Strony HTML z danymi użytkownika i odpowiedzi API zawsze idą do sieci. */
const CACHE_NAME = "{{ cache_name }}";
const PRECACHE = {{ precache_json|safe }};
const OFFLINE_URL = "{{ offline_url }}";
const STATIC_PREFIX = "{{ static_prefix }}";
const NETWORK_FIRST = {{ network_first|yesno:"true,false" }};
// Ścieżki, których service worker w ogóle nie dotyka (konto, reset hasła, panel admina).
// Te strony otwierane są często z linku w mailu – przeglądarka obsługuje je sama, bez SW.
const BYPASS_PREFIXES = {{ bypass_json|safe }};

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => cache.addAll(PRECACHE))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(
        keys.filter((key) => key.startsWith("karten-") && key !== CACHE_NAME).map((key) => caches.delete(key))
      ))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;
  if (BYPASS_PREFIXES.some((prefix) => url.pathname.startsWith(prefix))) return;

  // Nawigacja (strony HTML): zawsze sieć, bez zapisu w cache; przy braku sieci – strona offline.
  if (request.mode === "navigate") {
    event.respondWith(
      fetch(request).catch(() =>
        caches.match(OFFLINE_URL).then((cached) => cached || Response.error())
      )
    );
    return;
  }

  // Pliki statyczne: najpierw cache, potem sieć (z dopisaniem do cache).
  // W trybie deweloperskim odwrotnie: najpierw sieć, cache tylko jako zapas offline.
  if (url.pathname.startsWith(STATIC_PREFIX) && NETWORK_FIRST) {
    event.respondWith(
      fetch(request).then((response) => {
        if (response.ok) {
          const copy = response.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
        }
        return response;
      }).catch(() => caches.match(request))
    );
    return;
  }
  if (url.pathname.startsWith(STATIC_PREFIX)) {
    event.respondWith(
      caches.match(request).then((cached) => {
        if (cached) return cached;
        return fetch(request).then((response) => {
          if (response.ok) {
            const copy = response.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
          }
          return response;
        });
      })
    );
  }
  // Wszystko inne (API itp.) – bez ingerencji service workera.
});
