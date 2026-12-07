/* Functional tests for the PWA sync client (no framework, plain node):
 *   node scripts/test_sync_client.mjs
 * Covers signup/login/refresh/pull/push against a fake Supabase router
 * — the real service can't be reached from CI, so the contract is
 * pinned here (see docs/supabase-setup.md for the real thing). */

import assert from "node:assert/strict";
import NasimSync from "../packages/api/src/nasim_api/frontend/assets/js/sync.js";

const NOW = 1_700_000_000_000;
let calls = [];

function fakeStorage() {
  const map = new Map();
  return {
    getItem: (k) => (map.has(k) ? map.get(k) : null),
    setItem: (k, v) => map.set(k, String(v)),
    removeItem: (k) => map.delete(k),
  };
}

/** Minimal Supabase-compatible router. Configure handlers per test. */
function fakeFetch(routes) {
  return async (input, init) => {
    const url = new URL(input);
    const key = `${init.method} ${url.pathname}${url.search}`;
    calls.push(key);
    const handler = routes[key];
    if (!handler) throw new Error(`unexpected request: ${key}`);
    return handler(JSON.parse(init.body ?? "null"), url);
  };
}

function json(status, body) {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  };
}

const TOKEN = { access_token: "at-1", refresh_token: "rt-1", expires_in: 3600,
  user: { id: "u-111", email: "a@b.ir" } };

function client(routes, storage = fakeStorage()) {
  return NasimSync.createSyncClient({
    url: "https://demo.supabase.co",
    apikey: "anon-key",
    fetchImpl: fakeFetch(routes),
    storage,
    now: () => NOW,
  });
}

async function test(name, fn) {
  calls = [];
  try {
    await fn();
    console.log(`  ✓ ${name}`);
  } catch (error) {
    console.error(`  ✗ ${name}`);
    throw error;
  }
}

// ---- 1. sign up (immediate session, confirmation disabled) ----
await test("signup stores a session", async () => {
  const c = client({
    "POST /auth/v1/signup": (body) => {
      assert.equal(body.email, "a@b.ir");
      assert.equal(body.password, "secret1");
      return json(200, TOKEN);
    },
  });
  const result = await c.signUp("a@b.ir", "secret1");
  assert.equal(result.status, "signed_in");
  assert.equal(await c.isSignedIn(), true);
  assert.equal(c.currentEmail(), "a@b.ir");
});

// ---- 2. sign up with email confirmation enabled ----
await test("signup without session → confirm_email", async () => {
  const c = client({
    "POST /auth/v1/signup": () => json(200, { user: { id: "u-1", email: "a@b.ir" } }),
  });
  const result = await c.signUp("a@b.ir", "secret1");
  assert.equal(result.status, "confirm_email");
  assert.equal(await c.isSignedIn(), false);
});

// ---- 3. wrong credentials → honest Persian error ----
await test("bad password → Persian error", async () => {
  const c = client({
    "POST /auth/v1/token?grant_type=password": () =>
      json(400, { msg: "Invalid login credentials", error: "invalid_grant" }),
  });
  await assert.rejects(
    () => c.signIn("a@b.ir", "wrong"),
    (e) => e.message_fa === "ایمیل یا گذرواژه درست نیست",
  );
});

// ---- 4. sign in persists a session with user_id ----
await test("signin saves session incl. user_id", async () => {
  const storage = fakeStorage();
  const c = client({
    "POST /auth/v1/token?grant_type=password": (body) => {
      assert.equal(body.email, "a@b.ir");
      return json(200, TOKEN);
    },
  }, storage);
  await c.signIn("a@b.ir", "secret1");
  const saved = JSON.parse(storage.getItem(NasimSync.SESSION_KEY));
  assert.equal(saved.user_id, "u-111");
  assert.equal(saved.refresh_token, "rt-1");
});

// ---- 5. pull returns prefs, or null for a fresh account ----
await test("pull returns row prefs / null when empty", async () => {
  const c = client({
    "POST /auth/v1/token?grant_type=password": () => json(200, TOKEN),
    "GET /rest/v1/nasim_prefs?select=prefs&user_id=eq.u-111": (body, url) => {
      assert.equal(url.searchParams.get("user_id"), "eq.u-111");
      return json(200, [{ prefs: { favorites: ["تهران"] } }]);
    },
  });
  await c.signIn("a@b.ir", "secret1");
  assert.deepEqual(await c.pull(), { favorites: ["تهران"] });

  const fresh = client({
    "POST /auth/v1/token?grant_type=password": () => json(200, TOKEN),
    "GET /rest/v1/nasim_prefs?select=prefs&user_id=eq.u-111": () => json(200, []),
  });
  await fresh.signIn("a@b.ir", "secret1");
  assert.equal(await fresh.pull(), null);
});

// ---- 6. push upserts with the merge-duplicates header ----
await test("push sends Prefer: resolution=merge-duplicates", async () => {
  const inits = [];
  const storage = fakeStorage();
  storage.setItem(NasimSync.SESSION_KEY, JSON.stringify({
    access_token: "at-1", refresh_token: "rt-1", expires_at: NOW + 3600_000,
    user_id: "u-111", email: "a@b.ir",
  }));
  const c = NasimSync.createSyncClient({
    url: "https://demo.supabase.co",
    apikey: "anon-key",
    storage,
    now: () => NOW,
    fetchImpl: async (input, init) => {
      inits.push(init);
      return json(201, []);
    },
  });
  await c.push({ favorites: ["شیراز"] });
  assert.equal(inits.length, 1);
  assert.equal(inits[0].headers.Prefer, "resolution=merge-duplicates");
  const sent = JSON.parse(inits[0].body);
  assert.equal(sent[0].user_id, "u-111");
  assert.deepEqual(sent[0].prefs.favorites, ["شیراز"]);
});

// ---- 7. expired token → silent refresh, then the call succeeds ----
await test("expired session refreshes transparently", async () => {
  const storage = fakeStorage();
  storage.setItem(NasimSync.SESSION_KEY, JSON.stringify({
    access_token: "stale", refresh_token: "rt-1", expires_at: NOW - 1000,
    user_id: "u-111", email: "a@b.ir",
  }));
  const c = client({
    "POST /auth/v1/token?grant_type=refresh_token": (body) => {
      assert.equal(body.refresh_token, "rt-1");
      return json(200, TOKEN);
    },
    "GET /rest/v1/nasim_prefs?select=prefs&user_id=eq.u-111": () =>
      json(200, [{ prefs: { theme: "dark" } }]),
  }, storage);
  assert.deepEqual(await c.pull(), { theme: "dark" });
  const saved = JSON.parse(storage.getItem(NasimSync.SESSION_KEY));
  assert.equal(saved.access_token, "at-1"); // rotated
  assert.ok(calls[0].includes("grant_type=refresh_token"));
});

// ---- 8. dead refresh token → session cleared, honest not_signed_in ----
await test("stale refresh clears session", async () => {
  const storage = fakeStorage();
  storage.setItem(NasimSync.SESSION_KEY, JSON.stringify({
    access_token: "stale", refresh_token: "dead", expires_at: NOW - 1000,
    user_id: "u-111", email: "a@b.ir",
  }));
  const c = client({
    "POST /auth/v1/token?grant_type=refresh_token": () =>
      json(400, { msg: "Invalid Refresh Token", error: "invalid_grant" }),
  }, storage);
  assert.equal(await c.isSignedIn(), false);
  assert.equal(storage.getItem(NasimSync.SESSION_KEY), null);
});

// ---- 9. network failure → Persian network error ----
await test("network failure is Persian", async () => {
  const c = NasimSync.createSyncClient({
    url: "https://demo.supabase.co",
    apikey: "anon-key",
    storage: fakeStorage(),
    now: () => NOW,
    fetchImpl: async () => { throw new TypeError("fetch failed"); },
  });
  await assert.rejects(
    () => c.signIn("a@b.ir", "x"),
    (e) => e.code === "network" && e.message_fa.includes("اتصال"),
  );
});

// ---- 10. URL/key validation at construction ----
await test("bad url / missing key rejected early", async () => {
  const args = { storage: fakeStorage(), now: () => NOW, fetchImpl: async () => json(200, {}) };
  assert.throws(
    () => NasimSync.createSyncClient({ ...args, url: "http://insecure.co", apikey: "k" }),
    (e) => e.code === "bad_url",
  );
  assert.throws(
    () => NasimSync.createSyncClient({ ...args, url: "https://demo.supabase.co", apikey: " " }),
    (e) => e.code === "no_key",
  );
});

// ---- 11. connection round-trip (URL + anon key only — never secrets) ----
await test("connection save/load round-trip", () => {
  const storage = fakeStorage();
  NasimSync.saveConnection(storage, "https://demo.supabase.co/", "anon-key");
  const conn = NasimSync.loadConnection(storage);
  assert.equal(conn.url, "https://demo.supabase.co");
  assert.equal(conn.apikey, "anon-key");
  const saved = JSON.parse(storage.getItem(NasimSync.CONNECTION_KEY));
  assert.ok(!("password" in saved) && !("access_token" in saved));
  NasimSync.clearConnection(storage);
  assert.equal(NasimSync.loadConnection(storage), null);
});

// ---- 12. push subscription upsert (v1.1.0) ----
await test("saveSubscription upserts with user_id + merge header", async () => {
  const inits = [];
  const storage = fakeStorage();
  storage.setItem(NasimSync.SESSION_KEY, JSON.stringify({
    access_token: "at-1", refresh_token: "rt-1", expires_at: NOW + 3600_000,
    user_id: "u-111", email: "a@b.ir",
  }));
  const c = NasimSync.createSyncClient({
    url: "https://demo.supabase.co",
    apikey: "anon-key",
    storage,
    now: () => NOW,
    fetchImpl: async (input, init) => {
      inits.push({ url: String(input), init });
      return json(201, []);
    },
  });
  await c.saveSubscription({
    endpoint: "https://fcm.googleapis.com/fcm/send/xyz",
    p256dh: "pub", auth: "secret",
    city_id: "تهران", city_label: "تهران",
    latitude: 35.7, longitude: 51.4,
    notify_hour: 6, timezone: "Asia/Tehran",
  });
  assert.equal(inits.length, 1);
  assert.ok(inits[0].url.includes("/rest/v1/nasim_push_subscriptions"));
  assert.equal(inits[0].init.headers.Prefer, "resolution=merge-duplicates");
  const row = JSON.parse(inits[0].init.body)[0];
  assert.equal(row.user_id, "u-111");
  assert.equal(row.notify_hour, 6);
  assert.equal(row.timezone, "Asia/Tehran");
});

// ---- 13. push subscription delete ----
await test("deleteSubscription sends DELETE with encoded endpoint", async () => {
  const inits = [];
  const storage = fakeStorage();
  storage.setItem(NasimSync.SESSION_KEY, JSON.stringify({
    access_token: "at-1", refresh_token: "rt-1", expires_at: NOW + 3600_000,
    user_id: "u-111", email: "a@b.ir",
  }));
  const c = NasimSync.createSyncClient({
    url: "https://demo.supabase.co",
    apikey: "anon-key",
    storage,
    now: () => NOW,
    fetchImpl: async (input, init) => {
      inits.push({ url: String(input), init });
      return json(204, undefined);
    },
  });
  await c.deleteSubscription("https://fcm.googleapis.com/fcm/send/xyz?tok=a b");
  assert.equal(inits[0].init.method, "DELETE");
  assert.ok(inits[0].url.includes(encodeURIComponent("https://fcm.googleapis.com/fcm/send/xyz?tok=a b")));
});

await test("refresh upserts all desired rows before pruning, scoped to the device and user", async () => {
  const storage = fakeStorage();
  storage.setItem(NasimSync.SESSION_KEY, JSON.stringify({
    access_token: "session", user_id: "owner", expires_at: NOW + 3600_000,
  }));
  const endpoint = "https://fcm.googleapis.com/device";
  const rows = ["تهران", "قم"].map((city_id) => ({ endpoint, city_id }));
  const calls = [];
  let fail = true;
  const client = NasimSync.createSyncClient({
    url: "https://demo.supabase.co", apikey: "public", storage, now: () => NOW,
    fetchImpl: async (url, init) => {
      calls.push({ url, init });
      return fail ? json(503, {}) : json(204, undefined);
    },
  });
  await assert.rejects(client.replaceSubscriptionCities(endpoint, rows));
  assert.deepEqual(calls.map((call) => call.init.method), ["POST"]);
  fail = false;
  await client.replaceSubscriptionCities(endpoint, rows);
  assert.deepEqual(calls.map((call) => call.init.method), ["POST", "POST", "DELETE"]);
  assert.deepEqual(JSON.parse(calls[1].init.body), rows.map((row) => ({ ...row, user_id: "owner" })));
  const filter = new URL(calls[2].url).searchParams;
  assert.equal(filter.get("endpoint"), "eq." + endpoint);
  assert.equal(filter.get("user_id"), "eq.owner");
  assert.equal(filter.get("city_id"), 'not.in.("تهران","قم")');
});

console.log("\nAll sync-client tests passed.");
