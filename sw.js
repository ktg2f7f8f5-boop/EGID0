// EGID Service Worker — versioned app shell cache.
// Bump CACHE_VERSION for every UI release so clients cannot keep stale shell assets.
const CACHE_VERSION = 'egid-v29-customer-guide-navigation-20261213';
const CACHE_PREFIX = 'egid-';
const SHELL = [
  './',
  './index.html',
  './manifest.webmanifest',
  './icon-192.png',
  './icon-512.png',
  './icon-512-maskable.png',
  './apple-touch-icon-180.png',
  './frontend/egid-mobile-polish.css',
  './frontend/egid-map-polish.css',
  './frontend/egid-frappe-client.js',
  './frontend/egid-map-polish.js',
  './frontend/egid-frappe-workflows.js',
  './frontend/egid-gpt-assistant.js',
  './frontend/egid-assistant-hub.js',
  './frontend/egid-customer-guide.js',
  './frontend/egid-navigation-polish.js',
  './fonts/cairo-arabic-400-normal.woff2',
  './fonts/cairo-latin-400-normal.woff2',
  './fonts/cairo-latin-ext-400-normal.woff2',
  './fonts/cairo-arabic-700-normal.woff2',
  './fonts/cairo-latin-700-normal.woff2',
  './fonts/cairo-latin-ext-700-normal.woff2'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_VERSION)
      // Bypass the browser HTTP cache when preparing a new release shell.
      .then((cache) => cache.addAll(
        SHELL.map((path) => new Request(path, { cache: 'reload' }))
      ))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      // Remove previous EGID caches only; do not touch unrelated apps on a shared origin.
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
  if (request.mode === 'navigate') {
    event.respondWith(
      // Always ask the network for the latest HTML; use the shell cache only offline.
      fetch(new Request(request, { cache: 'no-store' }))
        .then((response) => {
          if (response.ok) {
            const copy = response.clone();
            void caches.open(CACHE_VERSION).then((cache) => cache.put('./index.html', copy));
          }
          return response;
        })
        .catch(() => caches.match('./index.html'))
    );
    return;
  }

  if (url.origin === self.location.origin) {
    event.respondWith(
      caches.match(request).then((cached) => cached || fetch(request))
    );
  }
});
