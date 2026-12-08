/* NASIM service worker — offline-first shell, network-first data.
 * Static shell: cache-first, versioned as one install.
 * /v1 responses: network-first; on failure the last successful
 * response is served and the page shows a stale-data banner. */

"use strict";

const SHELL = "nasim-shell-v13";
const DATA = "nasim-data-v12";

const SHELL_ASSETS = [
  "/",
  "/companion/app.webmanifest",
  "/companion/worker.js",
  "/companion/attribution.txt",
  "/companion/catalog.js",
  "/companion/chat.html",
  "/companion/chat.js",
  "/companion/fal.js",
  "/companion/city-directory-license.txt",
  "/companion/index.html",
  "/companion/model.js",
  "/companion/screen.js",
  "/companion/style.css",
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
            .filter((name) => /^nasim-(shell|data)-v\d+$/.test(name) && name !== SHELL && name !== DATA)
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

// Cache only documented public APIs. New routes are network-only by default.
const PUBLIC_DATA = new Set([
  "cities", "weather", "air-quality", "air-advice", "alerts", "daily-brief", "decisions", "poetry",
]);

async function networkFirst(request) {
  let response;
  try {
    response = await fetch(request);
  } catch (error) {
    const cached = await (await caches.open(DATA)).match(request);
    if (!cached) throw error;
    const headers = new Headers(cached.headers);
    headers.set("X-Nasim-Data-Source", "offline-cache");
    return new Response(cached.body, { status: cached.status, headers });
  }
  try {
    const cache = await caches.open(DATA);
    if (/no-store|private|no-cache/i.test(response.headers.get("Cache-Control") || "")) {
      await cache.delete(request);
    } else if (response.ok && !response.redirected) {
      await cache.put(request, response.clone());
    }
  } catch {
    // Storage can be disabled or full; a valid network response still wins.
  }
  return response;
}

self.addEventListener("fetch", (event) => {
  const { request } = event;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin
      || request.cache === "no-store" || request.headers.has("Authorization")
      || request.headers.has("X-Admin-Token")) return;

  const publicRoute = url.pathname.startsWith("/v1/") && PUBLIC_DATA.has(url.pathname.split("/")[2]);
  if (url.pathname === "/about" || publicRoute) {
    event.respondWith(networkFirst(request));
  } else if (!url.search && SHELL_ASSETS.includes(url.pathname)) {
    // Shell revisions are installed atomically by the install event.
    event.respondWith(caches.open(SHELL).then(async (cache) =>
      (await cache.match(request)) || fetch(request)
    ));
  }
});
