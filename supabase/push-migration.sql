-- NASIM push subscriptions (v1.1.0; composite key since v1.2.0) — run in
-- YOUR OWN Supabase project (SQL Editor), right after the nasim_prefs
-- migration from docs/supabase-setup.md. Same trust model: RLS on every
-- path, so the anon key can only touch rows the signed-in user owns.
-- One row per (device endpoint, brief city) — the Edge Function groups
-- rows by endpoint and sends ONE digest covering up to three cities.

create table if not exists public.nasim_push_subscriptions (
  endpoint    text not null,
  city_id     text not null,
  user_id     uuid not null default auth.uid(),
  p256dh      text not null,
  auth        text not null,
  city_label  text not null,
  latitude    double precision not null,
  longitude   double precision not null,
  notify_hour int not null default 6 check (notify_hour between 0 and 23),
  timezone    text not null default 'Asia/Tehran',
  created_at  timestamptz not null default now(),
  primary key (endpoint, city_id)
);

alter table public.nasim_push_subscriptions enable row level security;

create policy "read own subscriptions"   on public.nasim_push_subscriptions
  for select using (auth.uid() = user_id);
create policy "insert own subscriptions" on public.nasim_push_subscriptions
  for insert with check (auth.uid() = user_id);
create policy "update own subscriptions" on public.nasim_push_subscriptions
  for update using (auth.uid() = user_id)
  with check (auth.uid() = user_id);
create policy "delete own subscriptions" on public.nasim_push_subscriptions
  for delete using (auth.uid() = user_id);

-- Already ran the v1.1.0 table (endpoint as sole primary key)? Upgrade
-- in place, then have each device re-subscribe once (the PWA upserts
-- the new city rows on the next «فعال‌سازی»):
--
-- alter table public.nasim_push_subscriptions drop constraint nasim_push_subscriptions_pkey;
-- alter table public.nasim_push_subscriptions add primary key (endpoint, city_id);

-- Hourly trigger for the Edge Function. Run AFTER `supabase functions
-- deploy nasim-push` and `supabase secrets set …`; replace
-- <PROJECT_REF> and <CRON_SECRET> with your values.
--
-- create extension if not exists pg_cron;
-- create extension if not exists pg_net;
-- select cron.schedule(
--   'nasim-push-hourly', '5 * * * *',
--   $$ select net.http_post(
--        url := 'https://<PROJECT_REF>.functions.supabase.co/nasim-push',
--        headers := jsonb_build_object(
--          'Content-Type', 'application/json',
--          'Authorization', 'Bearer <ANON_KEY>',
--          'x-nasim-cron', '<CRON_SECRET>'
--        ),
--        body := '{}'::jsonb
--      ) $$
-- );
