// NASIM weekly digest sender — Supabase Edge Function (Deno, v1.5.0).
//
// Runs INSIDE the user's own Supabase project (same trust boundary as
// nasim-push, ADR 0015/0019): it reads `nasim_digest_subscriptions` of that
// project, fetches each city's daily numbers straight from Open-Meteo,
// builds the Persian email with the pure digest module, and sends it
// with the user's own Resend key. The NASIM API is never involved.
//
// Triggered weekly by pg_cron/pg_net with the x-nasim-cron header
// (docs/digest-setup.md has the SQL). A signed-in user can also POST
// {"test": true} for an immediate test email to themselves — weekday
// ignored, subject marked «تست». Everything is dependency-injected so
// tests/deno/test_digest.ts executes the whole pipeline offline.
//
// Deploy:
//   supabase functions deploy nasim-digest
//   supabase secrets set RESEND_API_KEY=re_… \
//                    RESEND_FROM="NASIM <nasim@yourdomain>" \
//                    NASIM_DIGEST_CRON_SECRET=<random>
// SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY are injected by the platform.

import { createClient, type SupabaseClient } from "npm:@supabase/supabase-js@2";
import { buildDigestEmail, isDigestDue } from "./digest.mjs";
import { fetchCityDaily } from "./openmeteo.mjs";
import { sendDigestEmail } from "./send.mjs";

export interface DigestCity {
  label: string;
  latitude: number;
  longitude: number;
}

export interface DigestSubRow {
  user_id: string;
  digest_weekday: number;
  cities: DigestCity[];
}

export interface NasimDigestEnv {
  SUPABASE_URL: string;
  SUPABASE_SERVICE_ROLE_KEY: string;
  RESEND_API_KEY?: string;
  RESEND_FROM?: string;
  NASIM_DIGEST_CRON_SECRET?: string;
}

export interface HandlerDeps {
  env: NasimDigestEnv;
  fetchImpl?: typeof fetch; // tests inject Open-Meteo + Resend
  supabaseFactory?: (env: NasimDigestEnv) => SupabaseClient;
  now?: Date; // tests pin the sweep time
  sendEmail?: typeof sendDigestEmail;
}

export interface DigestOutcome {
  email: string;
  ok: boolean;
  error?: string;
}

/** One subscriber: fetch their cities, build, send. Failed cities are
 * skipped honestly — a partial digest still goes out. */
export async function sendForSubscription(
  sub: DigestSubRow & { email: string },
  deps: HandlerDeps,
  { test = false } = {},
): Promise<DigestOutcome> {
  const cities = Array.isArray(sub.cities) ? sub.cities.slice(0, 4) : [];
  if (cities.length === 0) {
    return { email: sub.email, ok: false, error: "no_cities" };
  }
  const datas = [];
  for (const city of cities) {
    try {
      datas.push(
        await fetchCityDaily({
          fetchImpl: deps.fetchImpl,
          lat: city.latitude,
          lon: city.longitude,
          cityLabel: city.label,
        }),
      );
    } catch (error) {
      console.error(`digest: skipping ${city.label}: ${error}`);
    }
  }
  if (datas.length === 0) {
    return { email: sub.email, ok: false, error: "all_cities_failed" };
  }
  const email = buildDigestEmail(datas, { test });
  const result = await (deps.sendEmail ?? sendDigestEmail)({
    fetchImpl: deps.fetchImpl,
    apiKey: deps.env.RESEND_API_KEY,
    from: deps.env.RESEND_FROM ?? "NASIM <onboarding@resend.dev>",
    to: sub.email,
    subject: email.subject,
    html: email.html,
    text: email.text,
  });
  return result.ok
    ? { email: sub.email, ok: true }
    : { email: sub.email, ok: false, error: result.error };
}

async function authorized(request: Request, env: NasimDigestEnv): Promise<boolean> {
  if (!env.NASIM_DIGEST_CRON_SECRET) return false;
  const header = request.headers.get("x-nasim-cron") ?? "";
  const expected = env.NASIM_DIGEST_CRON_SECRET;
  const a = new TextEncoder().encode(header);
  const b = new TextEncoder().encode(expected);
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i += 1) diff |= a[i] ^ b[i];
  return diff === 0;
}

export async function handleRequest(request: Request, deps: HandlerDeps): Promise<Response> {
  if (request.method !== "POST") {
    return Response.json({ error: "POST only" }, { status: 405, headers: { Allow: "POST" } });
  }
  let body: { test?: boolean } = {};
  try {
    body = await request.json();
  } catch {
    body = {};
  }
  const supabase = (deps.supabaseFactory ?? defaultFactory)(deps.env);

  // test mode: a signed-in user gets their own digest immediately
  if (body?.test === true) {
    const token = /^Bearer (\S+)$/i.exec(request.headers.get("Authorization") ?? "")?.[1];
    const user = token ? (await supabase.auth.getUser(token)).data.user : null;
    if (!user?.id || !user.email || !user.email_confirmed_at) {
      return Response.json(
        { error: "auth_required", message_fa: "برای ارسال تست، وارد حساب شوید." },
        { status: 401 },
      );
    }
    const { data, error } = await selectSubscriptions(supabase).eq("user_id", user.id);
    if (error) return Response.json({ error: "subscription_read_failed" }, { status: 503 });
    const email = user.email;
    const sent = await Promise.all((data ?? []).map((sub) =>
      sendForSubscription({ ...sub, email }, deps, { test: true })
    ));
    return Response.json({ mode: "test", results: sent });
  }

  // cron mode: constant-time header compare against the cron secret
  if (!(await authorized(request, deps.env))) {
    return Response.json(
      { error: "unauthorized", message_fa: "هدر x-nasim-cron نامعتبر است." },
      { status: 401 },
    );
  }

  const now = deps.now ?? new Date();
  const { data, error } = await selectSubscriptions(supabase);
  if (error) return Response.json({ error: "subscription_read_failed" }, { status: 503 });
  const rows = data ?? [];
  const due = rows.filter((row) => isDigestDue(row, now));
  const results: Array<DigestOutcome | { ok: false; error: string }> = [];
  for (const sub of due) {
    const { data: owner, error: lookupError } = await supabase.auth.admin.getUserById(sub.user_id);
    if (lookupError || !owner.user?.email_confirmed_at || !owner.user.email) {
      results.push({ ok: false, error: "recipient_not_verified" });
      continue;
    }
    results.push(await sendForSubscription({ ...sub, email: owner.user.email }, deps));
  }
  return Response.json({
    mode: "cron",
    checked: rows.length,
    due: due.length,
    sent: results.filter((r) => r.ok).length,
    failed: results.filter((r) => !r.ok).length,
    results,
  });
}

function selectSubscriptions(client: SupabaseClient) {
  return client
    .from("nasim_digest_subscriptions")
    .select("user_id,digest_weekday,cities");
}

function defaultFactory(env: NasimDigestEnv): SupabaseClient {
  return createClient(env.SUPABASE_URL, env.SUPABASE_SERVICE_ROLE_KEY, {
    auth: { persistSession: false },
  });
}

if (import.meta.main) Deno.serve((request) => {
  const env: NasimDigestEnv = {
    SUPABASE_URL: Deno.env.get("SUPABASE_URL") ?? "",
    SUPABASE_SERVICE_ROLE_KEY: Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "",
    RESEND_API_KEY: Deno.env.get("RESEND_API_KEY"),
    RESEND_FROM: Deno.env.get("RESEND_FROM"),
    NASIM_DIGEST_CRON_SECRET: Deno.env.get("NASIM_DIGEST_CRON_SECRET"),
  };
  return handleRequest(request, { env });
});
