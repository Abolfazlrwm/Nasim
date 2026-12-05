/* NASIM service worker — offline-first shell, network-first data.
 * Static shell: cache-first with background revalidation.
 * /v1 responses: network-first; on failure the last successful
 * response is served and the page shows a stale-data banner. */

"use strict";

const SHELL = "nasim-shell-v4";
const DATA = "nasim-data-v4";

const SHELL_ASSETS = [
  "/",
  "/manifest.webmanifest",
  "/assets/css/app.css",
  "/assets/js/sync.js",
  "/assets/js/app.js",
  "/assets/fonts/Vazirmatn-Regular.woff2",
  "/assets/fonts/Vazirmatn-Bold.woff2",
  "/assets/icons/favicon.svg",
  "/assets/icons/icon-192.png",
  "/assets/icons/icon-512.png",
  "/assets/icons/icon-maskable-512.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(SHELL).then((cache) => cache.addAll(SHELL_ASSETS)));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((names) =>
        Promise.all(
          names
            .filter((name) => name !== SHELL && name !== DATA)
            .map((name) => caches.delete(name)),
        ),
      )
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET" || new URL(request.url).origin !== self.location.origin) {
    return;
  }

  if (new URL(request.url).pathname.startsWith("/v1/") || request.url.includes("/about")) {
    // Data: network-first, cache fallback.
    event.respondWith(
      fetch(request)
        .then((response) => {
          if (response.ok) {
            const copy = response.clone();
            caches.open(DATA).then((cache) => cache.put(request, copy));
          }
          return response;
        })
        .catch(() => caches.match(request)),
    );
    return;
  }

  // Shell: cache-first, refresh in the background.
  event.respondWith(
    caches.match(request).then((cached) => {
      const refresh = fetch(request)
        .then((response) => {
          if (response.ok) {
            const copy = response.clone();
            caches.open(SHELL).then((cache) => cache.put(request, copy));
          }
          return response;
        })
        .catch(() => cached);
      return cached || refresh;
    }),
  );
});
