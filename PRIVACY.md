# Privacy

NASIM is privacy by design: it stores the minimum personal data possible
and explains everything it does store. This document is written to be
readable by end users; the strict engineering rules are below.

## What v0.1.0 (this library) does

- The `nasim-core` library runs locally and talks to Open-Meteo with a
  latitude/longitude pair for the city you ask about. No account, no
  identifier, no telemetry, no analytics, no cookies, no logging by NASIM
  itself.
- City coordinates are numeric and city-scale (not your GPS location).
  NASIM never accesses device location.

## What the HTTP service + PWA (v0.7.0+, alerts in v0.8.0) do

- The API is **read-only and accountless**: it has no user table, no
  login, no usage history. Nothing you do in the web app is stored on
  the server beyond short-lived in-memory caches.
- Your preferences (sensitive group, theme, favorite cities, last
  city) are saved **only in your browser's localStorage** under the
  key `nasim.prefs.v1`. They never leave your device; clearing site
  data removes them completely.
- No analytics, no trackers, no cookies; fonts and icons are
  self-hosted (Vazirmatn, OFL license included).
- Server logs contain request ids, paths, status codes and durations —
  never user identifiers (there are none to log).
- **Alert notifications (v0.8.0)** are browser-native and client-side
  only: the permission lives with your browser, the "already notified
  today" stamp lives in localStorage, and nothing is registered or
  stored on any server. Notifications fire only while the app is open;
  there is no push subscription and no alert history.

## What the MCP server (v0.4.0) does

- `nasim-mcp` runs **locally on your machine** as a subprocess of your MCP
  client (Claude Desktop, Cursor, ...). It keeps no session history, no
  fal log, no identifiers — only short-lived in-memory TTL caches of
  weather/AQI responses.
- The only outbound network calls are the Open-Meteo weather/air-quality
  requests a tool triggers (city-scale coordinates, no identity), exactly
  like the library. The bundled Hafez texts, city list and all offline
  tools never touch the network.
- What your MCP client records of the conversations is governed by that
  client's own privacy policy, not by NASIM.

## What accounts & cloud sync store (v1.0.0 — user-owned Supabase)

Accounts shipped, and the promise above got a stricter shape: **NASIM
never runs an account service**. If you connect cloud sync, the
backend is a Supabase project **you create and own** (see
docs/supabase-setup.md) — the PWA talks to it directly from your
browser; the NASIM API and its logs never see your identity, email or
account existence:

1. **Synced data** (in one `nasim_prefs` row of *your* project):
   sensitive group, favorite cities, custom alert thresholds, last
   city — nothing else. No fal intentions, no poems, no search history.
2. **Device-only, never synced**: theme, notification settings, the
   Supabase connection values themselves (URL + anon key).
3. **Row-Level Security** on all four access paths — with the public
   anon key, only you can read or write your row.
4. **Deletion is yours, not a request**: delete the row (and the user)
   in your own Supabase dashboard; no copy exists on NASIM side to
   request removal of.
5. **Email/password live only in your Supabase project** (Supabase
   Auth manages them); the PWA keeps only the session tokens and your
   email display value in localStorage.
6. **Export anytime**: «دانلود داده‌های من» produces `nasim-data.json`
   with everything the PWA holds.
7. **Real push (v1.1.0) adds one more row in your project**:
   `nasim_push_subscriptions` holds the browser's opaque push endpoint
   and encryption keys, plus the brief's cities (since v1.2.0: one row
   per device+city, max 3), and the hour. It is guarded
   by the same four RLS policies; unsubscribing deletes it, and the
   sender is an Edge Function in YOUR project — NASIM servers never
   see subscriptions or notification content.

## Third parties (v0.1.0)

- **Open-Meteo** receives the coordinates of the requested city per API
  call. It is a public weather API; no user identity is sent (no cookies, no
  headers with personal data). See docs/data-sources.md for terms.

## Contact

Questions: email **abolfazlranjbaran.dev@gmail.com** or Telegram
**[@Abolfazl_rwm](https://t.me/Abolfazl_rwm)** — these channels also serve
privacy requests; see SECURITY.md for vulnerability reports. Account
data deletion is self-service in your own Supabase project (see the
accounts section above); there is nothing on NASIM side to remove.

## چت با نسیم (v1.3.0)

وقتی از چت استفاده می‌کنید، **پیام شما به سرویس هوش مصنوعی خارجیِ
پیکربندی‌شده روی سرور** (به‌طور پیش‌فرض سطح رایگان Google Gemini؛ جایگزین:
OpenRouter) ارسال می‌شود، همراه یک بلوک کوچک زمینه (شهر، دما، وضعیت هوا،
شاخص AQI). هیچ گفت‌وگویی در سرور یا پایگاه‌داده‌ای ذخیره نمی‌شود؛
تاریخچه‌ی کوتاه فقط روی دستگاه شماست و حداکثر ۴ پیام آخرش همراه درخواست
می‌رود. سهمیه‌ی استفاده (۱۰ پیام در روز) بر اساس IP شمارش می‌شود. کلید
سرویس هوش مصنوعی فقط سمت سرور می‌ماند و در هدر (نه URL) ارسال می‌شود.
