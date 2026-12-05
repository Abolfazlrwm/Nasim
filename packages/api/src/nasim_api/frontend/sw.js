/* NASIM service worker — offline-first shell, network-first data.
 * Static shell: cache-first with background revalidation.
 * /v1 responses: network-first; on failure the last successful
 * response is served and the page shows a stale-data banner. */

"use strict";

const SHELL = "nasim-shell-v7";
const DATA = "nasim-data-v7";

const SHELL_ASSETS = [
  "/",
  "/manifest.webmanifest",
  "/assets/css/app.css",
  "/assets/js/prefs.js",
  "/assets/js/sync.js",
  "/assets/js/voice.js",
  "/assets/js/digest.js",
  "/assets/js/app.js",
  "/assets/fonts/Vazirmatn-Regular.woff2",
  "/assets/fonts/Vazirmatn-Bold.woff2",
  "/assets/fonts/OFL.txt",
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

/* Push (v1.1.0): payloads are built by the user's own Edge Function
 * (decision.mjs) and arrive RFC 8291-encrypted for this device only. */
self.addEventListener("push", (event) => {
  let payload = { title: "نسیم", body: "بریف صبحگاهی آماده است" };
  try {
    if (event.data) payload = event.data.json();
  } catch (error) {
    // unparseable payload → fall back to the honest default text
  }
  event.waitUntil(
    self.registration.showNotification(payload.title, {
      body: payload.body,
      tag: payload.tag || "nasim-brief",
      lang: "fa",
      dir: "rtl",
      icon: "/assets/icons/icon-192.png",
      badge: "/assets/icons/favicon.svg",
    }),
  );
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  event.waitUntil(
    self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((clients) => {
      for (const client of clients) {
        if ("focus" in client) return client.focus();
      }
      return self.clients.openWindow("/");
    }),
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
