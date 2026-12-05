# ADR 0015 — Real web push: the sender lives in the user's own project

- Status: accepted
- Date: 2026-12-05
- Scope: `supabase/functions/nasim-push/` (Deno), PWA push card, docs;
  no API change

## Context

v1.0.0 delivered accounts without an account server ([ADR 0014]).
The remaining v1.0.0 promise was **real web push** — notifications
while the app is closed. That needs a server-side sender holding the
VAPID private key and the subscription list. Every design had to keep
two constraints: the NASIM API stays stateless and identity-blind, and
anything untestable from CI must be either contract-tested offline or
small and verifiable at deploy time.

## Decision

**The sender is a Supabase Edge Function inside the user's own
project** (`supabase/functions/nasim-push/`), scheduled hourly by that
project's pg_cron. The VAPID private key sits in the user's project
secrets — the same trust boundary as their dashboard. The NASIM API
never sees a subscription or a push.

Supporting decisions:

- **Three small layers, two fully tested**: `decision.mjs` (pure
  Persian brief builder, dual-runs in Deno and Node) and `send.mjs`
  (RFC 8291/8292 Web Push sender in **pure WebCrypto + fetch — zero
  npm dependency**, dual-runs identically) are pinned by 20 offline
  tests. `index.ts` (glue: query subscriptions, fetch Open-Meteo,
  send, delete 404/410 rows) is `deno check`-clean and deliberately
  thin; its first live run is the documented `{"test": true}` mode.
- **Cross-validation against the reference implementation**:
  `scripts/test_push_sender.mjs` installs `web-push` as a dev-only
  dependency and proves — in both directions — that our keys are
  accepted by the reference and that reference-encrypted bodies open
  with our RFC decryptor. This caught two real subtleties during
  development: the two-stage key derivation of RFC 8291 §3.3
  (`WebPush: info\0` + both public keys, then the header salt), and
  that the record is GCM-encrypted with **no additional data**
  (despite our initial RFC reading). Offline honesty here is not a
  disclaimer — it found bugs a self-consistent test never would.
- **AQI/WMO vocabulary mirrored, not re-derived**: the brief uses the
  same Persian category/condition labels as nasim-core; the match is
  pinned in `scripts/test_push_decision.mjs` against values printed
  from core. The function consumes Open-Meteo's `us_aqi` directly —
  the brief must not depend on any NASIM deployment being up.
- **Device-owned rows**: the PWA registers each device's subscription
  (endpoint + keys + city coordinates + hour + `Asia/Tehran`) via
  PostgREST with the same RLS model as prefs; re-subscribing upserts
  on `endpoint`; unsubscribing deletes the row; expired subscriptions
  (404/410) are deleted by the function.
- **Personal-scale, deliberately sequential**: one user's project
  holds a handful of subscriptions; the function loops one by one
  instead of a queue. Honest about the boundary — this is a personal
  cloud, not a notification service for many tenants.

## Consequences

- No change to nasim-api (0.9.0); root 1.1.0 marks the milestone.
- The setup cost for push is real (CLI deploy, secrets, SQL, cron) —
  it buys notifications with **zero infrastructure owned by NASIM**.
- CI gains a `deno check` step and the three node suites (31 tests
  total across sync/push-decision/push-sender).
- If Supabase Edge Functions change shape, the glue needs a revisit;
  decision + send layers keep working anywhere Deno or Node run.
