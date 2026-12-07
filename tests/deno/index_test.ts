// Glue EXECUTION tests for the NASIM push Edge Function (deno test).
//   deno test tests/deno/ -A
// Every dependency is injected (env, supabase stub, fetch stub, now);
// `-A` exists only so Deno can load the npm supabase-js module that
// index.ts imports for its default factory. The pipeline is real:
// routing → subscription rows → Open-Meteo stubs → decision module →
// RFC 8291 encryption → fake push service → payload decrypted back
// with the receiver's keys, asserting the actual Persian text.

import assert from "node:assert/strict";
import { groupByEndpoint, handleRequest, trustedPushEndpoint, type NasimEnv, type SubRow } from "../../supabase/functions/nasim-push/index.ts";

/* ---------- WebCrypto receiver-side decryptor (RFC 8291) ---------- */

const enc = new TextEncoder();
const dec = new TextDecoder();

function b64u(bytes: Uint8Array): string {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

function unB64u(value: string): Uint8Array {
  const pad = "=".repeat((4 - (value.length % 4)) % 4);
  return Uint8Array.from(atob(value.replace(/-/g, "+").replace(/_/g, "/") + pad), (c) => c.charCodeAt(0));
}

function concatBytes(...parts: Uint8Array[]): Uint8Array {
  const total = parts.reduce((sum, part) => sum + part.length, 0);
  const out = new Uint8Array(total);
  let offset = 0;
  for (const part of parts) {
    out.set(part, offset);
    offset += part.length;
  }
  return out;
}

/** WebCrypto wants an ArrayBuffer-backed view; slices are ArrayBufferLike. */
function ab(bytes: Uint8Array): ArrayBuffer {
  return bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) as ArrayBuffer;
}

async function hkdf(ikm: ArrayBuffer, salt: ArrayBuffer, info: ArrayBuffer, bits: number): Promise<Uint8Array> {
  const base = await crypto.subtle.importKey("raw", ikm, "HKDF", false, ["deriveBits"]);
  return new Uint8Array(await crypto.subtle.deriveBits({ name: "HKDF", hash: "SHA-256", salt, info }, base, bits));
}

async function decryptAes128gcm(body: Uint8Array, receiverPriv: CryptoKey, receiverPub: Uint8Array, authSecret: Uint8Array): Promise<string> {
  const salt = body.slice(0, 16);
  const idlen = body[20];
  const senderPub = body.slice(21, 21 + idlen);
  const ciphertext = body.slice(21 + idlen);
  const senderKey = await crypto.subtle.importKey("raw", ab(senderPub), { name: "ECDH", namedCurve: "P-256" }, false, []);
  const secret = new Uint8Array(await crypto.subtle.deriveBits({ name: "ECDH", public: senderKey }, receiverPriv, 256));
  const webpushInfo = concatBytes(enc.encode("WebPush: info\0"), receiverPub, senderPub);
  const ikm = await hkdf(ab(secret), ab(authSecret), ab(webpushInfo), 256);
  const cek = await hkdf(ab(ikm), ab(salt), ab(enc.encode("Content-Encoding: aes128gcm\0")), 128);
  const nonce = await hkdf(ab(ikm), ab(salt), ab(enc.encode("Content-Encoding: nonce\0")), 96);
  const cekKey = await crypto.subtle.importKey("raw", ab(cek), "AES-GCM", false, ["decrypt"]);
  // WebCrypto splits the appended tag itself; delimiter stays at the end
  const plaintext = new Uint8Array(await crypto.subtle.decrypt({ name: "AES-GCM", iv: ab(nonce) }, cekKey, ab(ciphertext)));
  assert.equal(plaintext[plaintext.length - 1], 2, "final-record delimiter");
  return dec.decode(plaintext.slice(0, plaintext.length - 1));
}

async function makeReceiverKeys() {
  const pair = await crypto.subtle.generateKey({ name: "ECDH", namedCurve: "P-256" }, true, ["deriveBits"]);
  const pub = new Uint8Array(await crypto.subtle.exportKey("raw", pair.publicKey));
  const auth = crypto.getRandomValues(new Uint8Array(16));
  return { priv: pair.privateKey, pub, p256dh: b64u(pub), auth: b64u(auth) };
}

/* ---------- fake supabase client (minimal chain used by the glue) ---------- */

interface Recorded { table: string; ops: string[]; result: { data: unknown; error: unknown } }

function fakeSupabase(rows: SubRow[], prefsByUser: Record<string, unknown>) {
  const calls: Recorded[] = [];
  const build = (table: string) => {
    const rec: Recorded = { table, ops: [], result: { data: [], error: null } };
    calls.push(rec);
    const query: Record<string, unknown> = {
      select(cols?: string) {
        rec.ops.push(`select(${cols ?? "*"})`);
        if (table === "nasim_push_subscriptions") rec.result.data = rows;
        return query;
      },
      eq(col: string, val: unknown) {
        rec.ops.push(`eq(${col}=${String(val)})`);
        if (table === "nasim_prefs" && col === "user_id") {
          rec.result.data = prefsByUser[String(val)] !== undefined
            ? { prefs: prefsByUser[String(val)] }
            : null;
        }
        return query;
      },
      delete() {
        rec.ops.push("delete()");
        return query;
      },
      maybeSingle: () => {
        rec.ops.push("maybeSingle()");
        return Promise.resolve(rec.result);
      },
      then: (onFulfilled: (r: { data: unknown; error: unknown }) => unknown) =>
        Promise.resolve({ ...rec.result, count: rows.length }).then(onFulfilled),
    };
    return query;
  };
  return {
    calls,
    auth: { getUser: async (token: string) => ({
      data: { user: token === "fixture-session" ? { id: "u-9" } : null }, error: null,
    }) },
    deletedEndpoints: () => calls.filter((c) => c.ops.includes("delete()")).map((c) => c.ops.find((op) => op.startsWith("eq(endpoint="))!),
    from: build,
  };
}

/* ---------- fake fetch: Open-Meteo + push service ---------- */

interface PushCapture { url: string; authorization: string | null; body: Uint8Array; status: number }

function fakeFetch(cityData: Record<string, { temp: number; wind: number; code: number; usAqi: number } | null>) {
  const pushes: PushCapture[] = [];
  const statusByUrl = new Map<string, number>();
  const impl: typeof fetch = async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    for (const [city, data] of Object.entries(cityData)) {
      if (url.includes(`latitude=${city}`)) {
        if (!data) return new Response("upstream down", { status: 500 });
        const weather = { current: { temperature_2m: data.temp, wind_speed_10m: data.wind, weather_code: data.code } };
        if (new URL(url).hostname === "air-quality-api.open-meteo.com") {
          return new Response(JSON.stringify({ current: { us_aqi: data.usAqi } }), { headers: { "Content-Type": "application/json" } });
        }
        return new Response(JSON.stringify(weather), { headers: { "Content-Type": "application/json" } });
      }
    }
    if (url.startsWith("https://fcm.googleapis.com/")) {
      const status = statusByUrl.get(url) ?? 200;
      const raw = init?.body;
      pushes.push({
        url,
        authorization: init?.headers && typeof init.headers === "object"
          ? ((init.headers as Record<string, string>)["Authorization"] ?? null)
          : null,
        body: raw instanceof Uint8Array ? raw : new Uint8Array(0),
        status,
      });
      return new Response("", { status });
    }
    return new Response("unrouted", { status: 599 });
  };
  return { impl, pushes, statusByUrl };
}

/* ---------- fixtures ---------- */

const ENV: NasimEnv = {
  SUPABASE_URL: "https://project.supabase.co",
  SUPABASE_SERVICE_ROLE_KEY: "service-role",
  VAPID_PUBLIC_KEY: "BPk1vHhV7d9GVTDKjP9pDXGS1XAXhZppMU-i4u/vTIUbCnHU2gpnKwSmu/LShDP8U1/Hm2yjR8nH0nWQcR9nEKI",
  VAPID_PRIVATE_KEY: "OpIJb-pb9rWK5jhvGdA4DTpLWAFDkRj1g0SC3ssnYe8",
  VAPID_SUBJECT: "mailto:nasim@example.com",
  NASIM_PUSH_CRON_SECRET: "cron-secret-123",
};

const NOW = new Date("2026-06-01T03:30:00Z"); // 07:00 in Asia/Tehran

function row(overrides: Partial<SubRow>): SubRow {
  return {
    endpoint: "https://fcm.googleapis.com/device-a",
    p256dh: "pub",
    auth: "auth",
    user_id: "u-1",
    city_id: "تهران",
    city_label: "تهران",
    latitude: 35.7,
    longitude: 51.4,
    notify_hour: 7,
    timezone: "Asia/Tehran",
    ...overrides,
  };
}

function post(body: unknown, headers: Record<string, string> = {}) {
  return new Request("https://project.supabase.co/functions/v1/nasim-push", {
    method: "POST",
    headers: { "Content-Type": "application/json", ...headers },
    body: typeof body === "string" ? body : JSON.stringify(body),
  });
}

/* ---------- tests ---------- */

Deno.test("GET is rejected", async () => {
  const supabase = fakeSupabase([], {});
  const res = await handleRequest(new Request("https://x/y"), {
    env: ENV,
    fetchImpl: (async () => new Response("", { status: 599 })) as typeof fetch,
    supabaseFactory: () => supabase as unknown as never,
  });
  assert.equal(res.status, 405);
});

Deno.test("unauthorized without cron secret or signed-in test", async () => {
  const supabase = fakeSupabase([], {});
  const res = await handleRequest(post({}), {
    env: ENV,
    supabaseFactory: () => supabase as unknown as never,
  });
  assert.equal(res.status, 401);
  const resWrong = await handleRequest(post({}, { "x-nasim-cron": "wrong" }), {
    env: ENV,
    supabaseFactory: () => supabase as unknown as never,
  });
  assert.equal(resWrong.status, 401);
});

Deno.test("cron sweep: one digest per due device, cities worst-first, payload decrypts to the real Persian brief", async () => {
  const receiver = await makeReceiverKeys();
  const rows: SubRow[] = [
    // device A — two cities, both due at 07:00
    row({ endpoint: "https://fcm.googleapis.com/a", p256dh: receiver.p256dh, auth: receiver.auth, city_id: "تهران", city_label: "تهران", latitude: 35.7, longitude: 51.4 }),
    row({ endpoint: "https://fcm.googleapis.com/a", p256dh: receiver.p256dh, auth: receiver.auth, city_id: "شیراز", city_label: "شیراز", latitude: 29.6, longitude: 52.5 }),
    // device A again — duplicate city row must dedupe
    row({ endpoint: "https://fcm.googleapis.com/a", p256dh: receiver.p256dh, auth: receiver.auth, city_id: "تهران", city_label: "تهران", latitude: 35.7, longitude: 51.4 }),
    // device B — different hour, not due
    row({ endpoint: "https://fcm.googleapis.com/b", p256dh: "x", auth: "y", city_id: "قم", city_label: "قم", latitude: 34.6, longitude: 50.8, notify_hour: 8, user_id: "u-2" }),
  ];
  const supabase = fakeSupabase(rows, { "u-1": { group: "none" } });
  const fetchStub = fakeFetch({
    "35.7": { temp: 20, wind: 8, code: 3, usAqi: 120 },
    "29.6": { temp: 24, wind: 10, code: 1, usAqi: 48 },
    "34.6": { temp: 20, wind: 5, code: 0, usAqi: 30 },
  });

  const res = await handleRequest(post({}, { "x-nasim-cron": ENV.NASIM_PUSH_CRON_SECRET! }), {
    env: ENV,
    fetchImpl: fetchStub.impl,
    supabaseFactory: () => supabase as unknown as never,
    now: NOW,
  });
  assert.equal(res.status, 200);
  const summary = await res.json();
  assert.equal(summary.mode, "cron");
  assert.equal(summary.devices, 2); // grouped: A + B
  assert.equal(summary.considered, 1); // only A is due
  assert.equal(summary.sent, 1);
  assert.equal(fetchStub.pushes.length, 1);

  const push = fetchStub.pushes[0];
  assert.equal(push.url, "https://fcm.googleapis.com/a");
  assert.match(push.authorization ?? "", /^vapid t=/);
  const payload = JSON.parse(await decryptAes128gcm(push.body, receiver.priv, receiver.pub, unB64u(receiver.auth)));
  assert.equal(payload.title, "نسیم — بریف ۲ شهر");
  const lines = payload.body.split("\n");
  assert.ok(lines[0].startsWith("تهران:"), "worst AQI first");
  assert.ok(lines[1].startsWith("شیراز:"));
  assert.equal(lines[2], "هوا برای گروه\u200cهای حساس ناسالم است.");
  assert.equal(push.status, 200);
});

Deno.test("test mode: signed-in user gets a (تست) brief even off-hour", async () => {
  const receiver = await makeReceiverKeys();
  const rows: SubRow[] = [
    row({ endpoint: "https://fcm.googleapis.com/c", p256dh: receiver.p256dh, auth: receiver.auth, user_id: "u-9", notify_hour: 9 }),
  ];
  const supabase = fakeSupabase(rows, { "u-9": { group: "respiratory" } });
  const fetchStub = fakeFetch({ "35.7": { temp: 20, wind: 8, code: 3, usAqi: 120 } });

  const res = await handleRequest(post({ test: true }, { Authorization: "Bearer fixture-session" }), {
    env: ENV,
    fetchImpl: fetchStub.impl,
    supabaseFactory: () => supabase as unknown as never,
    now: NOW,
  });
  assert.equal(res.status, 200);
  const summary = await res.json();
  assert.equal(summary.mode, "test");
  assert.equal(summary.considered, 1);
  assert.equal(summary.sent, 1);
  const payload = JSON.parse(await decryptAes128gcm(fetchStub.pushes[0].body, receiver.priv, receiver.pub, unB64u(receiver.auth)));
  assert.equal(payload.title, "نسیم (تست) — تهران");
  assert.equal(payload.body.split("\n")[1], "هوا برای گروه حساس شما ناسالم است؛ فعالیت بیرونی را کم کنید."); // usAqi 120 = USG
});

Deno.test("expired subscription (410) deletes every row of that endpoint", async () => {
  const receiver = await makeReceiverKeys();
  const rows: SubRow[] = [
    row({ endpoint: "https://fcm.googleapis.com/dead", p256dh: receiver.p256dh, auth: receiver.auth }),
    row({ endpoint: "https://fcm.googleapis.com/dead", p256dh: receiver.p256dh, auth: receiver.auth, city_id: "شیراز", city_label: "شیراز", latitude: 29.6, longitude: 52.5 }),
  ];
  const supabase = fakeSupabase(rows, {});
  const fetchStub = fakeFetch({ "35.7": { temp: 20, wind: 8, code: 3, usAqi: 60 }, "29.6": { temp: 24, wind: 10, code: 1, usAqi: 40 } });
  fetchStub.statusByUrl.set("https://fcm.googleapis.com/dead", 410);

  const res = await handleRequest(post({}, { "x-nasim-cron": ENV.NASIM_PUSH_CRON_SECRET! }), {
    env: ENV,
    fetchImpl: fetchStub.impl,
    supabaseFactory: () => supabase as unknown as never,
    now: NOW,
  });
  const summary = await res.json();
  assert.equal(summary.sent, 0);
  assert.equal(summary.deleted, 2); // both city rows of the dead device
  assert.ok(supabase.calls.some((c) => c.ops.includes("delete()") && c.ops.includes("eq(user_id=u-1)")));
  assert.deepEqual(supabase.deletedEndpoints(), ["eq(endpoint=https://fcm.googleapis.com/dead)"]);
});

Deno.test("all city fetches failing sends nothing and reports honestly", async () => {
  const rows: SubRow[] = [row({ endpoint: "https://fcm.googleapis.com/broken", p256dh: "x", auth: "y" })];
  const supabase = fakeSupabase(rows, {});
  const fetchStub = fakeFetch({ "35.7": null }); // upstream down for this city

  const res = await handleRequest(post({}, { "x-nasim-cron": ENV.NASIM_PUSH_CRON_SECRET! }), {
    env: ENV,
    fetchImpl: fetchStub.impl,
    supabaseFactory: () => supabase as unknown as never,
    now: NOW,
  });
  const summary = await res.json();
  assert.equal(summary.sent, 0);
  assert.equal(summary.failed, 1);
  assert.equal(fetchStub.pushes.length, 0);
  assert.equal(summary.results[0].error, "all city fetches failed");
  // Upstream error text and stack traces stay in the function logs.
  assert.ok(summary.results[0].cityErrors.every((entry: string) => entry.endsWith(": upstream_unavailable")));
  const body = JSON.stringify(summary);
  assert.ok(!body.includes("upstream fetch failed") && !body.includes("fetchBriefData"));
});

Deno.test("custom heat threshold from synced prefs rides into the digest", async () => {
  const receiver = await makeReceiverKeys();
  const rows: SubRow[] = [row({ endpoint: "https://fcm.googleapis.com/hot", p256dh: receiver.p256dh, auth: receiver.auth, city_id: "بندرعباس", city_label: "بندرعباس", latitude: 27.2, longitude: 56.3 })];
  const supabase = fakeSupabase(rows, { "u-1": { group: "none", alertThresholds: { heat_c: 42 } } });
  const fetchStub = fakeFetch({ "27.2": { temp: 43, wind: 10, code: 0, usAqi: 40 } });

  const res = await handleRequest(post({}, { "x-nasim-cron": ENV.NASIM_PUSH_CRON_SECRET! }), {
    env: ENV,
    fetchImpl: fetchStub.impl,
    supabaseFactory: () => supabase as unknown as never,
    now: NOW,
  });
  const summary = await res.json();
  assert.equal(summary.sent, 1);
  const payload = JSON.parse(await decryptAes128gcm(fetchStub.pushes[0].body, receiver.priv, receiver.pub, unB64u(receiver.auth)));
  const lines = payload.body.split("\n");
  assert.equal(lines.length, 2); // info + heat at custom 42 (43 ≥ 42)
  assert.ok(lines[1].includes("گرمای شدید"));
});

Deno.test("push policy isolates owners and admits only supported service origins", () => {
  assert.equal(groupByEndpoint([row({}), row({ user_id: "another-owner" })]).length, 2);
  assert.equal(trustedPushEndpoint("https://web.push.apple.com/device"), true);
  assert.equal(trustedPushEndpoint("https://updates.push.services.mozilla.com/device"), true);
  assert.equal(trustedPushEndpoint("https://example.org/device"), false);
  assert.equal(trustedPushEndpoint("http://fcm.googleapis.com/device"), false);
});

Deno.test("an unverified session never reads subscriptions", async () => {
  const supabase = fakeSupabase([], {});
  const response = await handleRequest(post({ test: true }, { Authorization: "Bearer expired" }), {
    env: ENV, supabaseFactory: () => supabase as unknown as never,
  });
  assert.equal(response.status, 401);
  assert.equal(supabase.calls.length, 0);
});
