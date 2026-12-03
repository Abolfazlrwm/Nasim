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

## What later phases will store (and the rules they follow)

When accounts arrive (Phase 2, Supabase Postgres + Auth):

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
