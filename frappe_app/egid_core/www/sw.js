// EGID Service Worker — Frappe v16 safe shell cache (served at /sw.js).
const CACHE_VERSION = 'egid-dd330c38ef1f';
const CACHE_PREFIX = 'egid-';
const SHELL = [
  '/',
  '/manifest.webmanifest',
  '/assets/egid_core/portal/img/logo.jpg',
  '/assets/egid_core/portal/icon-192.png',
  '/assets/egid_core/portal/apple-touch-icon-180.png',
  '/assets/egid_core/portal/frontend/egid-mobile-polish.css',
  '/assets/egid_core/portal/frontend/egid-map-polish.css',
  '/assets/egid_core/portal/frontend/egid-frappe-client.js',
  '/assets/egid_core/portal/frontend/egid-site-content.js',
  '/assets/egid_core/portal/frontend/egid-plot.js',
  '/assets/egid_core/portal/frontend/egid-map-polish.js',
  '/assets/egid_core/portal/frontend/egid-frappe-workflows.js',
  '/assets/egid_core/portal/frontend/egid-experience.js',
  '/assets/egid_core/portal/frontend/egid-languages.js',
  '/assets/egid_core/portal/frontend/egid-experience.css',
  '/assets/egid_core/portal/frontend/egid-device.css',
  '/assets/egid_core/portal/frontend/egid-live-journey.js',
  '/assets/egid_core/portal/frontend/egid-gpt-assistant.js',
  '/assets/egid_core/portal/frontend/egid-assistant-hub.js',
  '/assets/egid_core/portal/frontend/egid-customer-guide.js',
  '/assets/egid_core/portal/frontend/egid-navigation-polish.js',
  '/assets/egid_core/fonts/ibm-plex-sans-arabic-arabic-400-normal.woff2',
  '/assets/egid_core/fonts/ibm-plex-sans-arabic-arabic-700-normal.woff2',
  '/assets/egid_core/fonts/ibm-plex-sans-arabic-latin-400-normal.woff2',
  '/assets/egid_core/fonts/ibm-plex-sans-arabic-latin-700-normal.woff2',
  '/assets/egid_core/fonts/amiri-arabic-700-normal.woff2',
  '/assets/egid_core/fonts/cairo-arabic-400-normal.woff2',
  '/assets/egid_core/fonts/cairo-latin-400-normal.woff2',
  '/assets/egid_core/fonts/cairo-latin-ext-400-normal.woff2',
  '/assets/egid_core/fonts/cairo-arabic-700-normal.woff2',
  '/assets/egid_core/fonts/cairo-latin-700-normal.woff2',
  '/assets/egid_core/fonts/cairo-latin-ext-700-normal.woff2',
  '/assets/egid_core/vendor/leaflet/leaflet.js',
  '/assets/egid_core/vendor/leaflet/leaflet.css'
];

// Never intercept authenticated Frappe Desk, API, portal, or private routes.
const BYPASS_PREFIXES = [
  '/api/',
  '/desk',
  '/app',
  '/login',
  '/logout',
  '/printview',
  '/socket.io',
  '/private/',
  '/egid-portal',
  '/egid-register',
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_VERSION)
      .then((cache) =>
        Promise.allSettled(
          SHELL.map((path) => cache.add(new Request(path, { cache: 'reload' })))
        )
      )
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(
        keys
          .filter((key) => key.startsWith(CACHE_PREFIX) && key !== CACHE_VERSION)
          .map((key) => caches.delete(key))
      ))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET') return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;
  if (BYPASS_PREFIXES.some((prefix) => url.pathname.startsWith(prefix))) return;

  if (request.mode === 'navigate') {
    const isRootShell = url.pathname === '/' || url.pathname === '/index.html';
    if (!isRootShell) return;
    event.respondWith(
      fetch(new Request(request, { cache: 'no-store' }))
        .then((response) => {
          if (response.ok) {
            const copy = response.clone();
            void caches.open(CACHE_VERSION).then((cache) => cache.put('/', copy));
          }
          return response;
        })
        .catch(() => caches.match('/'))
    );
    return;
  }

  // Banner images are kept after their first use instead of being downloaded with the shell.
  const keep = url.pathname.startsWith('/assets/egid_core/portal/img/');
  event.respondWith(
    caches.match(request).then((cached) => cached || fetch(request).then((response) => {
      if (keep && response.ok) {
        const copy = response.clone();
        void caches.open(CACHE_VERSION).then((cache) => cache.put(request, copy));
      }
      return response;
    }))
  );
});
