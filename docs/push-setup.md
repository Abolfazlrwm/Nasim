# Real web push — your own Supabase Edge Function (v1.1.0)

Real push (notification while the app is **closed**) needs a sender.
NASIM ships no sender of its own — consistent with [ADR 0014] the
sender is a Supabase **Edge Function inside your own project**,
triggered hourly by that project's pg_cron. The NASIM API never sends,
stores or even sees a subscription.

What you deploy (all inside `supabase/functions/nasim-push/` in this
repository):

- `decision.mjs` — the pure Persian brief builder (same vocabulary as
  the app: AQI categories and WMO labels cross-checked against
  nasim-core by tests).
- `send.mjs` — RFC 8291/8292 Web Push sender, **pure WebCrypto + fetch
  (no npm dependency)**, cross-validated byte-for-byte against the
  reference `web-push` implementation in `scripts/test_push_sender.mjs`.
- `index.ts` — the glue (type-checked with `deno check`).

## Step-by-step

Prerequisite: [Accounts & cloud sync](supabase-setup.md) is set up
(the `nasim_prefs` table exists and you are signed in in the PWA).

1. **Generate a VAPID key pair** (identifies the sender; one pair per
   project):

   ```bash
   node scripts/generate_vapid_keys.mjs
   ```

2. **Deploy the function and set its secrets** (Supabase CLI, linked
   to your project):

   ```bash
   supabase functions deploy nasim-push
   supabase secrets set \
     VAPID_PUBLIC_KEY=<from step 1> \
     VAPID_PRIVATE_KEY=<from step 1> \
     VAPID_SUBJECT=mailto:you@example.com \
     NASIM_PUSH_CRON_SECRET=<any long random string>
   ```

   `VAPID_PRIVATE_KEY` lives only in your project's secrets — never in
   a browser, never in a repository. The PWA only ever sees the
   **public** key.

3. **Create the subscription table** — run `supabase/push-migration.sql`
   in the SQL Editor (table + four RLS policies + a commented cron
   template).

4. **Schedule the hourly sweep** — uncomment the `cron.schedule` block
   at the bottom of `push-migration.sql` (needs the `pg_cron` and
   `pg_net` extensions) and run it. At :05 past every hour the function
   wakes, filters subscriptions whose local hour matches
   `notify_hour`, fetches weather + `us_aqi` from Open-Meteo and sends
   the brief. (The dashboard's *Cron* UI can do the same.)

5. **Subscribe in the PWA** — تنظیمات → «اعلان فوری (push)» → paste the
   **VAPID_PUBLIC_KEY** → pick the morning hour → «فعال‌سازی push روی
   این دستگاه». The browser's subscription (endpoint + keys) is stored
   in **your** project with RLS; each device manages its own row.

6. **Verify** — after deploying, request the function while signed in:

   ```bash
   curl -X POST "https://<PROJECT_REF>.functions.supabase.co/nasim-push" \
     -H "Authorization: Bearer <your-supabase-access-token>" \
     -H "Content-Type: application/json" \
     -d '{"test": true}'
   ```

   or simply press the test button equivalent by signing in in the PWA
   and opening the function URL with `{"test": true}` from devtools.
   A test brief («نسیم (تست) — شهر») should appear within seconds.

## Multi-city digests (v1.2.0)

Each device stores up to **three** subscription rows — one per brief
city: the first three favorites, or the current city when there are no
favorites. The table's primary key is `(endpoint, city_id)` (a
v1.1.0 → v1.2.0 upgrade lives at the bottom of
`supabase/push-migration.sql`; then re-subscribe once in the PWA). The
function groups rows by endpoint and sends **one** notification:
worst-AQI city first, one line per city, advisories from the worst
city. Changing favorites rewrites the device's rows on the next
cloud-sync flush.

## What the brief says

Built by `decision.mjs`, one information line per city + at most two
advisories: sky condition (WMO label), temperature, US AQI value with
its category in Persian, then — as needed — an AQI advisory that
escalates with the category and your sensitive group, a heat line
(your `heat_c` threshold, default 40 °C) and a wind line (your
`wind_kmh`, default 50 km/h). Custom thresholds ride in your synced
prefs; the «خطر» tiers of the alert engine stay evidence-based and
are unaffected.

## Honesty notes

- The **decision and crypto layers are contract-tested offline** (20
  tests: 14 decision + 6 sender, including two cross-validations
  against the reference `web-push` package). The glue (`index.ts`) is
  `deno check`-clean but not executed against a live project from CI —
  step 6's test mode exists exactly so you can verify in one call
  after deploying.
- Open-Meteo is fetched directly by the function: the brief must not
  depend on any NASIM deployment being up.
- Scale: this is a personal-scale loop (a handful of rows in your own
  project), deliberately sequential — see [ADR 0015].
- Some browsers require an installed PWA (or at least HTTPS + granted
  notification permission) before `pushManager.subscribe` succeeds;
  iOS/iPadOS requires installing to the home screen first.

[ADR 0014]: decisions/0014-accounts.md
[ADR 0015]: decisions/0015-push-edge-function.md

## راه‌اندازی سریع (خلاصه‌ی فارسی)

۱) `node scripts/generate_vapid_keys.mjs`؛ ۲) `supabase functions
deploy nasim-push` و `supabase secrets set` با دو کلید VAPID و
`VAPID_SUBJECT` و `NASIM_PUSH_CRON_SECRET`؛ ۳) اجرای
`supabase/push-migration.sql` در SQL Editor؛ ۴) فعال‌سازی cron از
انتهای همان فایل؛ ۵) در نسیم → تنظیمات → «اعلان فوری» کلید عمومی را
بچسبانید و فعال کنید؛ ۶) تست: یک POST با `{"test": true}` و توکن خودتان.
کلید خصوصی VAPID فقط در secrets پروژه‌ی خودتان — هرگز در مرورگر.

## مرز اعتماد ارسال

تابع برای ارسال آزمایشی، نشست را با Supabase Auth بررسی می‌کند. گروه‌بندی و
پاک‌سازی اشتراک منقضی‌شده بر اساس **کاربر و endpoint** است. فقط endpointهای
HTTPS سرویس‌های مرورگر FCM، Mozilla، Apple و Windows پذیرفته می‌شوند؛ تغییر مسیر
دنبال نمی‌شود. `unsupported_push_service` یعنی اشتراک ارسال یا حذف نشده است.
