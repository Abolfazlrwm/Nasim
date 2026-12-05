# ADR 0019 — Weekly digest email, an operator dashboard, and voice input

- Status: accepted
- Date: 2026-12-05
- Scope: `nasim/chat/quota` snapshot (core 0.8.0), `/internal/*`
  (api 0.12.0), PWA voice input, `supabase/functions/nasim-digest`

## Context

The roadmap's v1.5.0 promised three things: a weekly digest email, a
rate-limit dashboard, and voice input. Each one sits on an existing
honesty decision and must not break it: the server still stores
nothing about clients, the push model stays "runs inside the user's
own Supabase project", and the PWA stays dependency-free.

## Decision

1. **Weekly digest = a Supabase Edge Function + the user's own Resend
   key** (`nasim-digest`). Same trust boundary as nasim-push (ADR
   0015): the function reads `digest_subscriptions` in the user's
   project, fetches daily numbers straight from Open-Meteo, builds a
   Persian email, and sends it through Resend. "Weekly" is a
   `digest_weekday` column (۰=شنبه … ۶=جمعه, Tehran time, fixed
   UTC+3:30 — Iran has no DST) checked by a daily cron, so there is no
   "last sent" bookkeeping and a missed day is honestly a missed day.
   The AQI reading degrades to «در دسترس نیست», never a guessed number.
   Open-Meteo glue is deliberately a small self-contained copy inside
   the function's directory (`deploy` bundles only that directory);
   push's decision.mjs stays the source of truth for push.

2. **The dashboard shows what the server already knows — masked.**
   `GET /internal/stats` (JSON) and `GET /internal/dashboard` (a small
   self-contained RTL page) expose read-only snapshots of the
   in-process sliding-window limiter and the chat quota. `NASIM_ADMIN_TOKEN`
   unset ⇒ honest 404; wrong `X-Admin-Token` ⇒ 401 (compared with
   `secrets.compare_digest`). Identities are masked before they leave
   the process (IPv4 keeps two octets, IPv6 two groups, strings six
   chars) — an operator can correlate log lines but full client
   addresses never appear in a browser tab. `/internal/*` is exempt
   from the limiter (an operator must not rate-limit themselves out of
   diagnostics) but still logged. `DailyQuota.snapshot()` (core 0.8.0)
   and `SlidingWindowRateLimiter.snapshot()` are the raw material —
   read-only, nothing persisted.

3. **Voice input = the browser's own Web Speech API.** `voice.js`
   wraps SpeechRecognition (lang `fa-IR`) behind `{supported, start,
   stop}`; no SpeechRecognition ⇒ the mic button is removed, not
   faked. Transcript lands in the chat input for the user to edit and
   send themselves — nothing auto-sends, nothing audio touches NASIM
   (the browser may proxy to its speech service; documented). The
   pure event→text mapping is pinned by `scripts/test_voice.mjs` with
   a fake recognizer, in the same IIFE/CJS duality idiom as sync.js.

## Consequences

- The offline tests caught a real bug before it shipped:
  `Number(null) === 0` made a missing AQI masquerade as "good" air —
  `aqiCategory` now guards null/undefined before coercion.
- Test totals: 470 pytest (core 303 · api 421 · MCP · client 16) +
  13 Deno digest tests + 7 push tests + 9 voice + 8 client-js + 33
  JS contract tests.
- The API surface grows by two unauthenticated-but-gated `/internal`
  endpoints (not in OpenAPI's public pages for `/dashboard`), and the
  release adds no new Python package — nasim-api 0.12.0 ships the
  dashboard, core 0.8.0 the snapshot.
- Next candidates stay as they were: per-replica shared counters (only
  if a real deployment needs them), digest subscriptions UI in the PWA.
