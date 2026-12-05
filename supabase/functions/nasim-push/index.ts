// NASIM push sender — Supabase Edge Function (Deno).
//
// Runs INSIDE the user's own Supabase project: it reads the push
// subscriptions of that project, fetches weather/air data directly
// from Open-Meteo, builds the Persian morning brief with the shared
// decision module, and sends it with the dependency-free WebCrypto
// sender. The NASIM API is never involved (ADR 0015).
//
// Since v1.2.0 the glue is EXECUTED offline: handleRequest takes every
// dependency as a parameter (env, fetch, supabase client factory, now)
// and tests/deno/index_test.ts runs the whole pipeline under `deno
// test` — mocked Open-Meteo, a fake push service, and real payload
// decryption. Deno.serve below is only the platform wrapper.
//
// Deploy (docs/push-setup.md):
//   supabase functions deploy nasim-push
//   supabase secrets set VAPID_PUBLIC_KEY=… VAPID_PRIVATE_KEY=…
//                    VAPID_SUBJECT=mailto:you@example.com
//                    NASIM_PUSH_CRON_SECRET=<random>
// Trigger hourly by pg_cron/pg_net with the x-nasim-cron header; a
// signed-in user can also POST {"test": true} for an immediate test
// notification. SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are
// injected by the platform automatically (service role bypasses RLS
// INSIDE the user's own project — the same trust boundary as the
// dashboard).

import { createClient, type SupabaseClient } from "npm:@supabase/supabase-js@2";
import { buildBrief, buildMultiBrief, isDue } from "./decision.mjs";
import { sendPush } from "./send.mjs";

export interface NasimEnv {
  SUPABASE_URL: string;
  SUPABASE_SERVICE_ROLE_KEY: string;
  VAPID_PUBLIC_KEY: string;
  VAPID_PRIVATE_KEY: string;
  VAPID_SUBJECT: string;
  NASIM_PUSH_CRON_SECRET?: string;
}

export interface HandlerDeps {
  env: NasimEnv;
  fetchImpl?: typeof fetch; // tests inject Open-Meteo + push service
  supabaseFactory?: (env: NasimEnv) => SupabaseClient;
  now?: Date; // tests pin the sweep time
}

export interface SubRow {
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

/** All subscription rows of one device, grouped for a single digest. */
export interface DeviceGroup {
  endpoint: string;
  keys: { p256dh: string; auth: string };
  userId: string;
  dueRow: SubRow;
  cities: SubRow[]; // deduped by city_id, input order
}

export function groupByEndpoint(subs: SubRow[]): DeviceGroup[] {
  const groups = new Map<string, DeviceGroup>();
  for (const row of subs) {
    let group = groups.get(row.endpoint);
    if (!group) {
      group = {
        endpoint: row.endpoint,
        keys: { p256dh: row.p256dh, auth: row.auth },
        userId: row.user_id,
        dueRow: row,
        cities: [],
      };
      groups.set(row.endpoint, group);
    }
    if (!group.cities.some((city) => city.city_id === row.city_id)) {
      group.cities.push(row);
    }
  }
  return [...groups.values()];
}

export function platformEnv(): NasimEnv {
  const get = (name: string) => Deno.env.get(name);
  const env: NasimEnv = {
    SUPABASE_URL: get("SUPABASE_URL")!,
    SUPABASE_SERVICE_ROLE_KEY: get("SUPABASE_SERVICE_ROLE_KEY")!,
    VAPID_PUBLIC_KEY: get("VAPID_PUBLIC_KEY")!,
    VAPID_PRIVATE_KEY: get("VAPID_PRIVATE_KEY")!,
    VAPID_SUBJECT: get("VAPID_SUBJECT")!,
    NASIM_PUSH_CRON_SECRET: get("NASIM_PUSH_CRON_SECRET"),
  };
  const missing = Object.entries(env)
    .filter(([name, value]) => name !== "NASIM_PUSH_CRON_SECRET" && !value)
    .map(([name]) => name);
  if (missing.length > 0) {
    throw new Error(`missing platform env: ${missing.join(", ")}`);
  }
  return env;
}

function vapidFromEnv(env: NasimEnv) {
  return {
    publicKey: env.VAPID_PUBLIC_KEY,
    privateKey: env.VAPID_PRIVATE_KEY,
    subject: env.VAPID_SUBJECT,
  };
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

async function fetchBriefData(
  lat: number,
  lon: number,
  cityLabel: string,
  fetchImpl: typeof fetch,
) {
  const weatherUrl = "https://api.open-meteo.com/v1/forecast"
    + `?latitude=${lat}&longitude=${lon}`
    + "&current=temperature_2m,wind_speed_10m,weather_code";
  const airUrl = "https://air-quality-api.open-meteo.com/v1/air-quality"
    + `?latitude=${lat}&longitude=${lon}`
    + "&current=us_aqi";
  const [weatherRes, airRes] = await Promise.all([
    fetchImpl(weatherUrl, { signal: AbortSignal.timeout(15000) }),
    fetchImpl(airUrl, { signal: AbortSignal.timeout(15000) }),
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

async function prefsFor(supabase: SupabaseClient, userId: string) {
  const { data } = await supabase
    .from("nasim_prefs")
    .select("prefs")
    .eq("user_id", userId)
    .maybeSingle();
  const prefs = (data as { prefs?: Record<string, unknown> } | null)?.prefs ?? {};
  return { group: prefs.group, alertThresholds: prefs.alertThresholds ?? null };
}

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });

export async function handleRequest(req: Request, deps: HandlerDeps): Promise<Response> {
  if (req.method !== "POST") {
    return json({ error: "POST only" }, 405);
  }
  const env = deps.env;
  const supabase = deps.supabaseFactory?.(env)
    ?? createClient(env.SUPABASE_URL, env.SUPABASE_SERVICE_ROLE_KEY, {
      auth: { persistSession: false },
    });
  const fetchImpl = deps.fetchImpl ?? fetch;
  const now = deps.now ?? new Date();

  let body: { test?: boolean } = {};
  try {
    body = await req.json();
  } catch {
    // empty body from the cron trigger is fine
  }

  const isCron = env.NASIM_PUSH_CRON_SECRET !== undefined
    && req.headers.get("x-nasim-cron") === env.NASIM_PUSH_CRON_SECRET;
  const userId = userIdFromAuth(req.headers.get("Authorization"));

  if (!isCron && !(userId && body.test === true)) {
    return json({
      error: "unauthorized: either the x-nasim-cron secret or a signed-in test request is required",
    }, 401);
  }

  try {
    let rows: SubRow[];
    if (isCron) {
      const { data, error } = await supabase.from("nasim_push_subscriptions").select("*");
      if (error) return json({ error: (error as Error).message }, 500);
      rows = (data ?? []) as unknown as SubRow[];
    } else {
      const { data, error } = await supabase
        .from("nasim_push_subscriptions")
        .select("*")
        .eq("user_id", userId!);
      if (error) return json({ error: (error as Error).message }, 500);
      rows = (data ?? []) as unknown as SubRow[];
    }

    const vapid = vapidFromEnv(env);
    const groups = groupByEndpoint(rows);
    const due = isCron
      ? groups.filter((group) => isDue(group.dueRow, now))
      : groups;

    let sent = 0;
    let failed = 0;
    let deleted = 0;
    const results: Array<Record<string, unknown>> = [];

    for (const group of due) {
      const tail = group.endpoint.slice(-12);
      try {
        // one digest per device: fetch every city, brief the worst
        const datas: Array<{ cityLabel: string; temp: number; wind: number; wmoCode: number; usAqi: number }> = [];
        const cityErrors: string[] = [];
        for (const city of group.cities) {
          try {
            datas.push(await fetchBriefData(city.latitude, city.longitude, city.city_label, fetchImpl));
          } catch (error) {
            cityErrors.push(`${city.city_id}: ${String(error)}`);
          }
        }
        if (datas.length === 0) {
          failed += 1;
          results.push({ endpoint: tail, error: "all city fetches failed", cityErrors });
          continue;
        }
        const prefs = await prefsFor(supabase, group.userId);
        const note = datas.length === 1
          ? buildBrief(datas[0], prefs, { test: !isCron })
          : buildMultiBrief(datas, prefs, { test: !isCron });
        // the payload is the full note JSON — the service worker renders
        // title/body/tag from it (fixed in v1.2.0; v1.1.0 sent bare text,
        // which event.data.json() could not parse)
        const outcome = await sendPush(
          { endpoint: group.endpoint, keys: group.keys },
          JSON.stringify(note),
          vapid,
          fetchImpl,
        );
        if (outcome.status === 404 || outcome.status === 410) {
          // subscription expired — delete every row of this endpoint
          await supabase
            .from("nasim_push_subscriptions")
            .delete()
            .eq("endpoint", group.endpoint);
          deleted += group.cities.length;
          results.push({ endpoint: tail, status: outcome.status, deleted: true, cities: group.cities.length });
        } else if (outcome.ok) {
          sent += 1;
          results.push({ endpoint: tail, status: outcome.status, cities: datas.length, cityErrors });
        } else {
          failed += 1;
          results.push({ endpoint: tail, status: outcome.status, error: "push rejected" });
        }
      } catch (error) {
        failed += 1;
        results.push({ endpoint: tail, error: String(error) });
      }
    }

    return json({
      mode: isCron ? "cron" : "test",
      devices: groups.length,
      considered: due.length,
      sent,
      failed,
      deleted,
      results,
    });
  } catch (error) {
    return json({ error: String(error) }, 500);
  }
}

if (import.meta.main) {
  Deno.serve((req: Request) => handleRequest(req, { env: platformEnv() }));
}
