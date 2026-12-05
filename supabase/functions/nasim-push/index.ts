// NASIM push sender — Supabase Edge Function (Deno).
//
// Runs INSIDE the user's own Supabase project: it reads the push
// subscriptions of that project, fetches weather/air data directly
// from Open-Meteo, builds the Persian morning brief with the shared
// decision module, and sends it with the dependency-free WebCrypto
// sender. The NASIM API is never involved (ADR 0015).
//
// Deploy (from docs/push-setup.md):
//   supabase functions deploy nasim-push
//   supabase secrets set VAPID_PUBLIC_KEY=… VAPID_PRIVATE_KEY=…
//                    VAPID_SUBJECT=mailto:you@example.com
//                    NASIM_PUSH_CRON_SECRET=<random>
// Trigger hourly by pg_cron/pg_net (SQL in docs/push-setup.md) with the
// x-nasim-cron header; a signed-in user can also POST {"test": true}
// for an immediate test notification to their own subscriptions.
//
// SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are injected by the
// platform automatically (service role bypasses RLS INSIDE the user's
// own project — the same trust boundary as the dashboard).

import { createClient } from "npm:@supabase/supabase-js@2";
import { buildBrief, isDue } from "./decision.mjs";
import { sendPush } from "./send.mjs";

const REQUIRED_SECRETS = ["VAPID_PUBLIC_KEY", "VAPID_PRIVATE_KEY", "VAPID_SUBJECT", "NASIM_PUSH_CRON_SECRET"];

function vapidFromEnv() {
  const publicKey = Deno.env.get("VAPID_PUBLIC_KEY");
  const privateKey = Deno.env.get("VAPID_PRIVATE_KEY");
  const subject = Deno.env.get("VAPID_SUBJECT");
  const missing = [publicKey, privateKey, subject].filter((v) => !v);
  if (missing.length > 0) {
    throw new Error(`missing secrets: set them with \`supabase secrets set\` (missing ${missing.length})`);
  }
  return { publicKey: publicKey!, privateKey: privateKey!, subject: subject! };
}

function supabaseAdmin() {
  const url = Deno.env.get("SUPABASE_URL");
  const key = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
  if (!url || !key) throw new Error("SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY not injected");
  return createClient(url, key, { auth: { persistSession: false } });
}

/** Decode the JWT payload of an Authorization header without
 * verification — the platform has already verified the token
 * (verify_jwt), we only need the user id claim for test mode. */
function userIdFromAuth(header: string | null): string | null {
  if (!header?.startsWith("Bearer ")) return null;
  const token = header.slice(7);
  const parts = token.split(".");
  if (parts.length !== 3) return null;
  try {
    const payload = JSON.parse(atob(parts[1].replace(/-/g, "+").replace(/_/g, "/")));
    return typeof payload.sub === "string" ? payload.sub : null;
  } catch {
    return null;
  }
}

interface PushSubscriptionRow {
  endpoint: string;
  p256dh: string;
  auth: string;
  user_id: string;
  city_id: string;
  city_label: string;
  latitude: number;
  longitude: number;
  notify_hour: number;
  timezone: string;
}

async function fetchBriefData(lat: number, lon: number, cityLabel: string) {
  const weatherUrl = "https://api.open-meteo.com/v1/forecast"
    + `?latitude=${lat}&longitude=${lon}`
    + "&current=temperature_2m,wind_speed_10m,weather_code";
  const airUrl = "https://air-quality-api.open-meteo.com/v1/air-quality"
    + `?latitude=${lat}&longitude=${lon}`
    + "&current=us_aqi";
  const [weatherRes, airRes] = await Promise.all([
    fetch(weatherUrl, { signal: AbortSignal.timeout(15000) }),
    fetch(airUrl, { signal: AbortSignal.timeout(15000) }),
  ]);
  if (!weatherRes.ok || !airRes.ok) {
    throw new Error(`upstream fetch failed (weather ${weatherRes.status}, air ${airRes.status})`);
  }
  const weather = await weatherRes.json();
  const air = await airRes.json();
  const usAqi = air?.current?.us_aqi;
  if (usAqi == null) throw new Error("upstream returned no us_aqi");
  return {
    cityLabel,
    temp: weather?.current?.temperature_2m,
    wind: weather?.current?.wind_speed_10m,
    wmoCode: weather?.current?.weather_code,
    usAqi,
  };
}

async function prefsFor(supabase: ReturnType<typeof supabaseAdmin>, userId: string) {
  const { data } = await supabase
    .from("nasim_prefs")
    .select("prefs")
    .eq("user_id", userId)
    .maybeSingle();
  const prefs = data?.prefs ?? {};
  return { group: prefs.group, alertThresholds: prefs.alertThresholds ?? null };
}

async function pushForSubscriptions(
  supabase: ReturnType<typeof supabaseAdmin>,
  subs: PushSubscriptionRow[],
  now: Date,
  test: boolean,
): Promise<{ sent: number; failed: number; deleted: number; results: Array<Record<string, unknown>> }> {
  const vapid = vapidFromEnv();
  const results: Array<Record<string, unknown>> = [];
  let sent = 0;
  let failed = 0;
  let deleted = 0;

  for (const sub of subs) {
    try {
      const data = await fetchBriefData(sub.latitude, sub.longitude, sub.city_label);
      const prefs = await prefsFor(supabase, sub.user_id);
      const note = buildBrief(data, prefs, { test });
      const outcome = await sendPush(
        { endpoint: sub.endpoint, keys: { p256dh: sub.p256dh, auth: sub.auth } },
        note.body,
        vapid,
      );
      if (outcome.status === 404 || outcome.status === 410) {
        // subscription expired — delete the row (RFC 8030 guidance)
        await supabase.from("nasim_push_subscriptions").delete().eq("endpoint", sub.endpoint);
        deleted += 1;
        results.push({ endpoint: sub.endpoint.slice(-12), status: outcome.status, deleted: true });
      } else if (outcome.ok) {
        sent += 1;
        results.push({ endpoint: sub.endpoint.slice(-12), status: outcome.status });
      } else {
        failed += 1;
        results.push({ endpoint: sub.endpoint.slice(-12), status: outcome.status, error: "push rejected" });
      }
    } catch (error) {
      failed += 1;
      results.push({ endpoint: sub.endpoint.slice(-12), error: String(error) });
    }
  }
  return { sent, failed, deleted, results };
}

Deno.serve(async (req: Request) => {
  if (req.method !== "POST") {
    return new Response(JSON.stringify({ error: "POST only" }), {
      status: 405,
      headers: { "Content-Type": "application/json" },
    });
  }
  const supabase = supabaseAdmin();
  const cronSecret = Deno.env.get("NASIM_PUSH_CRON_SECRET");
  const isCron = cronSecret !== undefined && req.headers.get("x-nasim-cron") === cronSecret;
  const userId = userIdFromAuth(req.headers.get("Authorization"));

  let body: { test?: boolean } = {};
  try {
    body = await req.json();
  } catch {
    // empty body from the cron trigger is fine
  }

  if (!isCron && !(userId && body.test === true)) {
    return new Response(JSON.stringify({
      error: "unauthorized: either the x-nasim-cron secret or a signed-in test request is required",
    }), { status: 401, headers: { "Content-Type": "application/json" } });
  }

  let query = supabase.from("nasim_push_subscriptions").select("*");
  if (isCron) {
    // the hourly sweep: the decision module filters by each user's
    // local hour (personal scale — a handful of rows in one project)
  } else {
    query = query.eq("user_id", userId!);
  }
  const { data: subs, error } = await query;
  if (error) {
    return new Response(JSON.stringify({ error: error.message }), {
      status: 500,
      headers: { "Content-Type": "application/json" },
    });
  }

  const now = new Date();
  const due = isCron
    ? (subs as PushSubscriptionRow[]).filter((sub) => isDue(sub, now))
    : (subs as PushSubscriptionRow[]);
  const summary = await pushForSubscriptions(supabase, due, now, !isCron);
  return new Response(JSON.stringify({
    mode: isCron ? "cron" : "test",
    considered: due.length,
    ...summary,
  }), { headers: { "Content-Type": "application/json" } });
});
