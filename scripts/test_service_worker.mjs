import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import vm from "node:vm";

const code = await readFile(new URL("../packages/api/src/nasim_api/frontend/sw.js", import.meta.url), "utf8");
const origin = "https://nasim.example";

function worker() {
  const events = new Map();
  const stores = new Map();
  const caches = {
    keys: async () => [...stores.keys()],
    delete: async (key) => stores.delete(key),
    open: async (name) => {
      if (!stores.has(name)) stores.set(name, new Map());
      const store = stores.get(name);
      return {
        match: async (request) => store.get(request.url)?.clone(),
        put: async (request, response) => store.set(request.url, response),
        delete: async (request) => store.delete(request.url),
      };
    },
  };
  const context = {
    URL, Response, Headers, caches,
    self: { location: { origin }, clients: { claim() {} }, addEventListener: (name, cb) => events.set(name, cb) },
    fetch: async () => Response.json({ temp: 17 }),
  };
  vm.runInNewContext(code, context);
  function request(path, opts) {
    let response;
    events.get("fetch")({ request: new Request(new URL(path, origin), opts), respondWith: (value) => { response = value; } });
    return response;
  }
  return { context, caches, events, request };
}

test("only public, unauthenticated GETs participate in offline storage", () => {
  const { request } = worker();
  for (const path of ["/internal/stats", "/internal/dashboard", "/v1/chat/quota", "/bot/miniapp", "/unknown?u=/about"]) {
    assert.equal(request(path), undefined);
  }
  assert.equal(request("/about", { headers: { Authorization: "Bearer fixture" } }), undefined);
  assert.equal(request("/about", { cache: "no-store" }), undefined);
});

test("public data remains available offline, explicitly marked stale", async () => {
  const { context, request } = worker();
  const path = "/v1/weather/tehran";
  assert.equal((await request(path)).headers.has("X-Nasim-Data-Source"), false);
  context.fetch = async () => { throw new Error("offline"); };
  const stale = await request(path);
  assert.equal(stale.headers.get("X-Nasim-Data-Source"), "offline-cache");
  assert.deepEqual(await stale.json(), { temp: 17 });
  await assert.rejects(request("/v1/weather/shiraz"), /offline/);
});

test("no-store removes a previous offline copy", async () => {
  const { context, request } = worker();
  await request("/about");
  context.fetch = async () => new Response("live", { headers: { "Cache-Control": "no-store" } });
  assert.equal(await (await request("/about")).text(), "live");
  context.fetch = async () => { throw new Error("offline"); };
  await assert.rejects(request("/about"), /offline/);
});

test("activation removes old NASIM caches without disturbing other apps", async () => {
  const { caches, events } = worker();
  for (const name of ["nasim-shell-v7", "nasim-data-v7", "another-app"]) await caches.open(name);
  let done;
  events.get("activate")({ waitUntil: (promise) => { done = promise; } });
  await done;
  assert.deepEqual(await caches.keys(), ["another-app"]);
});
