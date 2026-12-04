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

## What later phases will store (and the rules they follow)

When accounts arrive (v0.8.0, Supabase Postgres + Auth):

1. **Minimum personal data**: account identity from the chosen login method
   (email or Google), a `user_settings` row (default city, sensitive-group
   flag, notification channel), favorite cities, saved poems, fal history
   (poem id + intention text you typed + timestamp) — nothing else.
2. **No sensitive-group medical data** is required; the "sensitive group"
   setting is a coarse enum (`none|child|elderly|respiratory`) you can leave
   as `none`.
3. **Row-Level Security** on every user table; users can read/write only
   their own rows.
4. **Account deletion** is a first-class flow: it deletes user rows (and
   cascades), fulfilling account-removal expectations.
5. **No personal data in logs**: structured logs carry request ids, city
   ids and error classes — never emails, intentions, or user ids.
6. **API keys**, if offered, are stored as hashes only (`api_keys.key_hash`),
   never in plaintext.
7. **No heavy third-party trackers** in the web app; fonts and assets are
   self-hosted.

## Third parties (v0.1.0)

- **Open-Meteo** receives the coordinates of the requested city per API
  call. It is a public weather API; no user identity is sent (no cookies, no
  headers with personal data). See docs/data-sources.md for terms.

## Contact

Questions or deletion requests (once accounts exist): email
**abolfazlranjbaran.dev@gmail.com** or Telegram
**[@Abolfazl_rwm](https://t.me/Abolfazl_rwm)** — these channels also serve
privacy requests; see SECURITY.md for vulnerability reports.
