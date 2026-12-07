// Offline execution of the weekly digest pipeline (v1.5.0):
//   deno test tests/deno/test_digest.ts -A
// Every dependency is injected — fake Open-Meteo + Resend over a
// routing fetch, a fake Supabase client with fixed rows, a pinned
// clock. No network, no secrets.

import assert from "node:assert/strict";
import {
  buildDigestEmail,
  digestRow,
  isDigestDue,
  tehranWeekday,
  WEEKDAYS_FA,
} from "../../supabase/functions/nasim-digest/digest.mjs";
import { fetchCityDaily } from "../../supabase/functions/nasim-digest/openmeteo.mjs";
import { sendDigestEmail } from "../../supabase/functions/nasim-digest/send.mjs";
import { handleRequest } from "../../supabase/functions/nasim-digest/index.ts";
import type { SupabaseClient } from "npm:@supabase/supabase-js@2";

// ---------- fakes ----------

const TEHRAN_NOON_FRIDAY = new Date("2026-12-04T08:30:00Z"); // 12:00 تهران، جمعه
const TEHRAN_NOON_SATURDAY = new Date("2026-12-05T08:30:00Z"); // 12:00 تهران، شنبه

function fakeSupabase(rows: Record<string, unknown>[], userEmail: string | null = null) {
  const user = { id: "owner", email: userEmail, email_confirmed_at: "2026-01-01" };
  const client = {
    from(_table: string) {
      return {
        select(_columns: string) {
          return Object.assign(Promise.resolve({ data: rows, error: null }), {
            eq: (column: string, value: string) =>
              Promise.resolve({ data: rows.filter((row) => row[column] === value), error: null }),
          });
        },
      };
    },
    auth: {
      admin: { getUserById: async (id: string) => ({
        data: { user: id === user.id ? user : null }, error: null,
      }) },
      async getUser(token: string) {
        if (!token) return { data: { user: null }, error: { message: "no token" } };
        return { data: { user }, error: null };
      },
    },
  };
  return client as unknown as SupabaseClient;
}

interface Route {
  url: string;
  status: number;
  body: unknown;
  received?: RequestInit[];
}

function routingFetch(routes: Route[]) {
  const calls: Route[] = [];
  const impl = async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const match = routes.find((route) => url.startsWith(route.url));
    const route = match ?? { url, status: 500, body: { error: "unmatched" } };
    calls.push({ ...route, received: init ? [init] : [] });
    return new Response(JSON.stringify(route.body), {
      status: route.status,
      headers: { "Content-Type": "application/json" },
    });
  };
  return { impl: impl as typeof fetch, calls };
}

const OPEN_METEO_ROUTES = (tempMax = 14, tempMin = 6, aqi = 65): Route[] => [
  {
    url: "https://api.open-meteo.com/v1/forecast",
    status: 200,
    body: {
      daily: {
        temperature_2m_max: [tempMax],
        temperature_2m_min: [tempMin],
        precipitation_probability_max: [70],
        weather_code: [63],
      },
    },
  },
  {
    url: "https://air-quality-api.open-meteo.com/v1/air-quality",
    status: 200,
    body: { current: { us_aqi: aqi } },
  },
];

const RESEND_ROUTE: Route = {
  url: "https://api.resend.com/emails",
  status: 200,
  body: { id: "email-123" },
};

const TEHRAN = { label: "تهران", latitude: 35.69439, longitude: 51.42151 };
const ISFAHAN = { label: "اصفهان", latitude: 32.65, longitude: 51.67 };

function subWith(overrides: Record<string, unknown> = {}) {
  return {
    user_id: "owner",
    email: "unused@example.org",
    digest_weekday: 6, // جمعه
    cities: [TEHRAN, ISFAHAN],
    ...overrides,
  };
}

function digestDeps(rows: Record<string, unknown>[]) {
  const openmeteo = routingFetch(OPEN_METEO_ROUTES());
  const resend = routingFetch([RESEND_ROUTE]);
  const fetchImpl = (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (new URL(url).hostname === "api.resend.com") return resend.impl(input, init);
    return openmeteo.impl(input, init);
  };
  return {
    deps: {
      env: {
        SUPABASE_URL: "https://demo.supabase.co",
        SUPABASE_SERVICE_ROLE_KEY: "service-role",
        RESEND_API_KEY: "re_test_key",
        RESEND_FROM: "NASIM <nasim@test.dev>",
        NASIM_DIGEST_CRON_SECRET: "cron-secret",
      },
      fetchImpl,
      supabaseFactory: () => fakeSupabase(rows, "user@example.com"),
      now: TEHRAN_NOON_FRIDAY,
    },
    openmeteo: openmeteo.calls,
    resend: resend.calls,
  };
}

// ---------- scheduling ----------

Deno.test("tehranWeekday maps the Persian week (شنبه=0 … جمعه=6)", () => {
  assert.equal(tehranWeekday(TEHRAN_NOON_FRIDAY), 6);
  assert.equal(tehranWeekday(TEHRAN_NOON_SATURDAY), 0);
  // a UTC-Monday-morning instant is still Tuesday-ish in Tehran
  const utcMonday = new Date("2026-12-07T20:00:00Z"); // 23:30 تهران، دوشنبه
  assert.equal(tehranWeekday(utcMonday), 2);
  assert.equal(WEEKDAYS_FA[0], "شنبه");
  assert.equal(WEEKDAYS_FA[6], "جمعه");
});

Deno.test("isDigestDue only fires on the chosen weekday", () => {
  assert.equal(isDigestDue(subWith({ digest_weekday: 6 }), TEHRAN_NOON_FRIDAY), true);
  assert.equal(isDigestDue(subWith({ digest_weekday: 0 }), TEHRAN_NOON_FRIDAY), false);
  assert.equal(isDigestDue({ digest_weekday: null }, TEHRAN_NOON_FRIDAY), false);
  assert.equal(isDigestDue({ digest_weekday: 9 }, TEHRAN_NOON_FRIDAY), false);
});

// ---------- composition ----------

Deno.test("digestRow: Persian digits, honest missing AQI", () => {
  const line = digestRow({
    cityLabel: "تهران",
    tempMax: 14.4,
    tempMin: 6.2,
    precipProb: 70,
    wmoCode: 63,
    usAqi: 65,
  });
  assert.match(line, /تهران: باران،/);
  assert.match(line, /بیشینه ۱۴° \/ کمینه ۶°/);
  assert.match(line, /احتمال بارش ۷۰٪/);
  assert.match(line, /شاخص هوا ۶۵ \(متوسط\)/);
  const withoutAqi = digestRow({
    cityLabel: "تهران",
    tempMax: 14,
    tempMin: 6,
    precipProb: null,
    wmoCode: 0,
    usAqi: null,
  });
  assert.match(withoutAqi, /شاخص هوا در دسترس نیست/);
  assert.ok(!withoutAqi.includes("احتمال بارش"));
});

Deno.test("buildDigestEmail: RTL HTML + text fallback + test marker", () => {
  const email = buildDigestEmail([
    { cityLabel: "تهران", tempMax: 14, tempMin: 6, precipProb: 70, wmoCode: 63, usAqi: 65 },
    { cityLabel: "اصفهان", tempMax: 17, tempMin: 8, precipProb: 10, wmoCode: 1, usAqi: null },
  ]);
  assert.match(email.subject, /^نسیم — دیجست هفتگی \(۲ شهر\)$/);
  assert.match(email.html, /dir="rtl"/);
  assert.match(email.html, /تهران/);
  assert.match(email.html, /در دسترس نیست/);
  assert.match(email.text, /تهران: باران،/);
  const testEmail = buildDigestEmail(
    [{ cityLabel: "تهران", tempMax: 14, tempMin: 6, precipProb: null, wmoCode: 0, usAqi: null }],
    { test: true },
  );
  assert.match(testEmail.subject, /^نسیم \(تست\) — دیجست هفتگی/);
  assert.throws(() => buildDigestEmail([]), /no cities/);
});

Deno.test("buildDigestEmail caps at four cities", () => {
  const datas = ["الف", "ب", "پ", "ت", "ث"].map((label) => ({
    cityLabel: label,
    tempMax: 10,
    tempMin: 5,
    precipProb: null,
    wmoCode: 0,
    usAqi: null,
  }));
  const email = buildDigestEmail(datas);
  assert.match(email.subject, /۴ شهر/);
});

// ---------- I/O ----------

Deno.test("fetchCityDaily: forecast + AQI; AQI failure degrades honestly", async () => {
  const { impl } = routingFetch(OPEN_METEO_ROUTES());
  const city = await fetchCityDaily({
    fetchImpl: impl,
    lat: TEHRAN.latitude,
    lon: TEHRAN.longitude,
    cityLabel: "تهران",
  });
  assert.equal(city.usAqi, 65);
  assert.equal(city.tempMax, 14);
  const airDown = routingFetch([
    OPEN_METEO_ROUTES()[0],
    { url: "https://air-quality-api.open-meteo.com", status: 500, body: {} },
  ]);
  const degraded = await fetchCityDaily({
    fetchImpl: airDown.impl,
    lat: 35.7,
    lon: 51.4,
    cityLabel: "تهران",
  });
  assert.equal(degraded.usAqi, null);
  const forecastDown = routingFetch([
    { url: "https://api.open-meteo.com/v1/forecast", status: 500, body: {} },
  ]);
  await assert.rejects(
    () =>
      fetchCityDaily({ fetchImpl: forecastDown.impl, lat: 35.7, lon: 51.4, cityLabel: "تهران" }),
    /forecast HTTP 500/,
  );
});

Deno.test("sendDigestEmail: request shape, ok id, no-key honesty, resend failure", async () => {
  const { impl, calls } = routingFetch([RESEND_ROUTE]);
  const result = await sendDigestEmail({
    fetchImpl: impl,
    apiKey: "re_key",
    from: "NASIM <nasim@test.dev>",
    to: "user@example.com",
    subject: "موضوع",
    html: "<p>سلام</p>",
    text: "سلام",
  });
  assert.equal(result.ok, true);
  assert.equal(result.id, "email-123");
  const init = calls[0].received![0]!;
  assert.equal((init.headers as Record<string, string>).Authorization, "Bearer re_key");
  const payload = JSON.parse(String(init.body));
  assert.equal(payload.to, "user@example.com");
  assert.equal(payload.subject, "موضوع");
  assert.ok(payload.html.includes("سلام") && payload.text.includes("سلام"));

  const noKey = await sendDigestEmail({
    fetchImpl: impl,
    apiKey: undefined,
    from: "x",
    to: "y",
    subject: "s",
    html: "h",
    text: "t",
  });
  assert.deepEqual(noKey, { ok: false, error: "no_api_key" });
  assert.equal(calls.length, 1); // no fetch was made without a key

  const { impl: failing } = routingFetch([
    { url: "https://api.resend.com/emails", status: 422, body: { message: "bad" } },
  ]);
  const refused = await sendDigestEmail({
    fetchImpl: failing,
    apiKey: "re_key",
    from: "x",
    to: "y",
    subject: "s",
    html: "h",
    text: "t",
  });
  assert.equal(refused.ok, false);
  assert.match(refused.error!, /422/);
});

// ---------- the handler ----------

Deno.test("cron flow: only due subscriptions fetch and send", async () => {
  const { deps, openmeteo, resend } = digestDeps([
    subWith(), // جمعه → due
    subWith({ email: "other@example.com", digest_weekday: 0 }), // شنبه → not due
  ]);
  const request = new Request("https://fn/digest", {
    method: "POST",
    body: JSON.stringify({}),
    headers: { "x-nasim-cron": "cron-secret", "Content-Type": "application/json" },
  });
  const response = await handleRequest(request, deps);
  const summary = await response.json();
  assert.equal(summary.mode, "cron");
  assert.equal(summary.checked, 2);
  assert.equal(summary.due, 1);
  assert.equal(summary.sent, 1);
  assert.equal(summary.failed, 0);
  // two cities → two forecast fetches + two AQI fetches, one email
  assert.equal(openmeteo.length, 4);
  assert.equal(resend.length, 1);
  const payload = JSON.parse(String(resend[0].received![0]!.body));
  assert.equal(payload.to, "user@example.com");
  assert.match(payload.subject, /دیجست هفتگی/);
});

Deno.test("cron flow: wrong secret is an honest 401", async () => {
  const { deps } = digestDeps([subWith()]);
  const request = new Request("https://fn/digest", {
    method: "POST",
    body: JSON.stringify({}),
    headers: { "x-nasim-cron": "WRONG", "Content-Type": "application/json" },
  });
  const response = await handleRequest(request, deps);
  assert.equal(response.status, 401);
  const body = await response.json();
  assert.equal(body.error, "unauthorized");
});

Deno.test("test mode: signed-in user gets only their own digest, weekday ignored", async () => {
  const { deps, resend } = digestDeps([
    subWith(),
    subWith({ user_id: "someone-else", email: "user@example.com", digest_weekday: 0 }),
  ], );
  const request = new Request("https://fn/digest", {
    method: "POST",
    body: JSON.stringify({ test: true }),
    headers: { Authorization: "Bearer jwt-token", "Content-Type": "application/json" },
  });
  const response = await handleRequest(request, deps);
  const body = await response.json();
  assert.equal(body.mode, "test");
  assert.equal(body.results.length, 1);
  assert.equal(body.results[0].email, "user@example.com");
  assert.equal(body.results[0].ok, true);
  const payload = JSON.parse(String(resend[0].received![0]!.body));
  assert.match(payload.subject, /تست/);
});

Deno.test("test mode without a session is a Persian 401", async () => {
  const { deps } = digestDeps([subWith()]);
  const request = new Request("https://fn/digest", {
    method: "POST",
    body: JSON.stringify({ test: true }),
    headers: { "Content-Type": "application/json" },
  });
  const response = await handleRequest(request, deps);
  assert.equal(response.status, 401);
  const body = await response.json();
  assert.match(body.message_fa, /حساب/);
});

Deno.test("a failed city is skipped honestly; the rest still send", async () => {
  const { deps, resend } = digestDeps([subWith()]);
  // break the second city's forecast: the routing fetch matches by URL
  // prefix, so distinguish by latitude in the URL
  const original = deps.fetchImpl!;
  deps.fetchImpl = (input: RequestInfo | URL, init?: RequestInit) => {
    if (String(input).includes("longitude=51.67")) {
      return Promise.resolve(new Response("{}", { status: 500 }));
    }
    return original(input, init);
  };
  const request = new Request("https://fn/digest", {
    method: "POST",
    body: JSON.stringify({}),
    headers: { "x-nasim-cron": "cron-secret", "Content-Type": "application/json" },
  });
  const response = await handleRequest(request, deps);
  const summary = await response.json();
  assert.equal(summary.sent, 1);
  const payload = JSON.parse(String(resend[0].received![0]!.body));
  assert.ok(payload.html.includes("تهران"));
  assert.ok(!payload.html.includes("اصفهان"));
});

Deno.test("no Resend key: the summary reports the failure without crashing", async () => {
  const { deps } = digestDeps([subWith()]);
  (deps.env as { RESEND_API_KEY?: string }).RESEND_API_KEY = undefined;
  const request = new Request("https://fn/digest", {
    method: "POST",
    body: JSON.stringify({}),
    headers: { "x-nasim-cron": "cron-secret", "Content-Type": "application/json" },
  });
  const response = await handleRequest(request, deps);
  const summary = await response.json();
  assert.equal(summary.due, 1);
  assert.equal(summary.failed, 1);
  assert.equal(summary.results[0].error, "no_api_key");
});

Deno.test("digest HTML treats a city label as text; plain text preserves it", () => {
  const email = buildDigestEmail([{
    cityLabel: "A & B <C>", tempMax: 12, tempMin: 1, precipProb: 0, wmoCode: 0, usAqi: 40,
  }]);
  assert.ok(email.html.includes("A &amp; B &lt;C&gt;"));
  assert.ok(email.text.includes("A & B <C>"));
});

Deno.test("an unavailable subscription store is not an empty successful job", async () => {
  const { deps, resend } = digestDeps([]);
  deps.supabaseFactory = () => ({ from: () => ({ select: () => ({ error: {} }) }) }) as unknown as SupabaseClient;
  const result = await handleRequest(new Request("https://fn/digest", {
    method: "POST", headers: { "x-nasim-cron": "cron-secret" },
  }), deps);
  assert.equal(result.status, 503);
  assert.equal(resend.length, 0);
});
