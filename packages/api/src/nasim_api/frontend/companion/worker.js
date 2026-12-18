"use strict";
// Relative to the registration scope: works at /companion/ or under a subpath.
const CACHE = "nasim-companion-v6:" + self.registration.scope;
const assets = ["index.html", "style.css", "model.js", "screen.js", "catalog.js", "app.webmanifest", "attribution.txt", "fal.js", "chat.html", "chat.js", "city-directory-license.txt",
  "../assets/fonts/Vazirmatn-Regular.woff2", "../assets/fonts/Vazirmatn-Bold.woff2", "../assets/icons/favicon.svg",
  "../assets/icons/icon-192.png", "../assets/icons/icon-512.png"].map((p) => new URL(p, self.registration.scope).href);
self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((store) => store.addAll(assets)));
});
self.addEventListener("activate", (event) => {
  event.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((key) =>
    /^nasim-companion-v\d+:/.test(key) && key.slice(key.indexOf(":") + 1) === self.registration.scope && key !== CACHE
  ).map((key) => caches.delete(key)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", (event) => {
  if (event.request.method !== "GET") return;
  // A fragment selects a verse in the UI, never a distinct network resource.
  const resource = new URL(event.request.url);
  resource.hash = "";
  const url = resource.href === self.registration.scope ? assets[0] : resource.href;
  if (!assets.includes(url)) return;
  event.respondWith(caches.open(CACHE).then(async (store) => (await store.match(url)) || fetch(event.request)));
});
