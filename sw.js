// EGID Service Worker — app shell cache. Bump CACHE_VERSION with each release.
const CACHE_VERSION = 'egid-v28-customer-guide-navigation-20261213';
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
      .then((cache) => cache.addAll(SHELL))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(
        keys.filter((key) => key !== CACHE_VERSION).map((key) => caches.delete(key))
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
      fetch(request)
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
    event.respondWith(caches.match(request).then((cached) => cached || fetch(request)));
  }
});
