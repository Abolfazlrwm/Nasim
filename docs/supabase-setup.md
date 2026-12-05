# Accounts & cloud sync — user-owned Supabase (v1.0.0)

NASIM never runs an account service. Your settings (sensitive group,
favorites, custom alert thresholds, last city) sync through **your own
Supabase project**: you create it, you own the data, you can delete it
anytime. The NASIM API stays stateless and never sees an identity —
the PWA talks to Supabase directly with plain `fetch` (no SDK, no CDN;
see [ADR 0014](decisions/0014-accounts.md)).

You only need two values from Supabase, and both are public-safe:

- **Project URL** — like `https://abcd1234.supabase.co`
- **anon key** — the public API key. It is safe to keep in a browser
  because Row-Level Security (below) makes every row visible only to
  its owner. **Never** paste the `service_role` key anywhere in the PWA.

## Step-by-step

1. **Create the project** — register at [supabase.com](https://supabase.com)
   (free tier is enough), press *New project*, choose a name and region,
   set a database password.
2. **Enable email sign-up** — *Authentication → Providers → Email* is
   on by default. For private use you may switch *Confirm email* off
   (*Authentication → Sign In / Providers*), otherwise users get a
   confirmation link first — the PWA handles both cases with an honest
   Persian message.
3. **Create the table with RLS** — *SQL Editor → New query*, paste and
   run:

   ```sql
   -- One row per user: the whole prefs JSON in one column.
   create table if not exists public.nasim_prefs (
     user_id    uuid primary key default auth.uid() not null,
     prefs      jsonb not null default '{}'::jsonb,
     updated_at timestamptz not null default now()
   );

   alter table public.nasim_prefs enable row level security;

   create policy "read own prefs"   on public.nasim_prefs
     for select using (auth.uid() = user_id);
   create policy "insert own prefs" on public.nasim_prefs
     for insert with check (auth.uid() = user_id);
   create policy "update own prefs" on public.nasim_prefs
     for update using (auth.uid() = user_id)
     with check (auth.uid() = user_id);
   create policy "delete own prefs" on public.nasim_prefs
     for delete using (auth.uid() = user_id);
   ```

   The four policies are the whole security model: even with the anon
   key, a signed-out visitor or another user reads nothing. Without
   RLS enabled, **do not** put the URL/key into the PWA.
4. **Copy the values** — *Project Settings → API*: *Project URL* and
   *anon public* key.
5. **Connect in NASIM** — PWA → تنظیمات → «حساب و همگام‌سازی» → paste
   URL and anon key → «اتصال به پروژه» → make an account («ساخت حساب»)
   or sign in («ورود»). The first sign-in seeds the cloud from this
   device; afterwards every change is pushed (debounced) and the
   «همگام‌سازی الان» button pulls.

## What syncs, what stays on the device

| Synced (in `prefs` JSON) | Device-only (never leaves) |
| --- | --- |
| sensitive group, favorites, custom alert thresholds, last city/province | theme, notification settings, last-notified stamps, the Supabase connection values |

Theme and notifications are personal to a device; syncing them would
surprise people. The full local dataset can be exported any time from
the same card («دانلود داده‌های من» → `nasim-data.json`).

## Offline & failure behavior

- No connection configured → the card is not even shown; the app is
  exactly the v0.9.0 local-first experience.
- Offline → pushes fail silently and mark «تغییرات ارسال‌نشده دارید»;
  the next successful sync flushes the merged state.
- Dead/expired session → the client refreshes the token once; on
  failure it signs out cleanly and the app keeps working locally.

## Troubleshooting

- **404 from sync** → the SQL above has not been run in that project.
- **«ایمیل تأیید فرستاده شد»** → confirmation is on; click the link,
  then sign in.
- **«ایمیل یا گذرواژه درست نیست»** → exactly what it says.
- **No sync after changing the project** → the anon key must come from
  the same project as the URL; re-check both.
- **Want everything deleted?** Supabase *Authentication → Users* shows
  the account; deleting the user cascades nothing by default — delete
  the `nasim_prefs` row too (or run `delete from nasim_prefs;` as the
  owner). NASIM stores no copy anywhere else.

## راه‌اندازی سریع (خلاصه‌ی فارسی)

۱) در supabase.com پروژه بسازید؛ ۲) SQL بالا را در SQL Editor اجرا
کنید (جدول `nasim_prefs` با RLS)؛ ۳) از *Settings → API* دو مقدار
**Project URL** و **anon key** را بردارید؛ ۴) در نسیم → تنظیمات →
«حساب و همگام‌سازی» بچسبانید و حساب بسازید. کلید `service_role` را
**هرگز** در مرورگر وارد نکنید.

---

*Contract note for maintainers: the transport contract (auth paths,
PostgREST upsert semantics, refresh flow, Persian error mapping) is
pinned by `scripts/test_sync_client.mjs` — run it with plain `node`,
no service needed.*
