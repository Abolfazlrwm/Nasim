# وب‌اپ PWA — نسیم روی دستگاه شما

از v0.7.0، سرویس HTTP نسیم یک **وب‌اپ فارسی (PWA)** هم سرو می‌کند:
بدون گام build، با HTML/CSS/JS خالص، RTL کامل و پوسته‌ی روشن/تاریک —
و برای تصمیم‌های روزمره، آفلاین هم کار می‌کند.

## اجرا

```bash
uv run nasim-api          # یا: uv run uvicorn nasim_api.app:app --reload
```

سپس `http://localhost:8000` را باز کنید؛ مرورگر گزینه‌ی «نصب» را نشان
می‌دهد (دکمه‌ی نصب هم در صفحه‌ی تنظیمات است). کارت JSON سرویس به
`/about` منتقل شده و مستندات API در `/docs` است.

## نماها

| مسیر | چه می‌دهد |
| --- | --- |
| `#/` | جست‌وجوی شهر، وضعیت فعلی، کیفیت هوا + توصیه‌ی گروه، «آیا انجامش بدهم؟»، «چه بپوشیم؟» |
| `#/forecast` | نوار ۷ روزه با روزهای جلالی، دمای بیشینه/کمینه و احتمال بارش |
| `#/brief` | بریف صبحگاهی مرکب با متن آماده‌ی فارسی |
| `#/fal` | فال حافظ قطعی برای هر روز جلالی؛ با «بذر» شخصی تکرارپذیر |
| `#/search` | جست‌وجوی بیت‌محور در دیوان (۴٬۱۹۲ بیت) + نمایش کل غزل |
| `#/compare` | مقایسه‌ی دو شهر با شفافیت کامل |
| `#/settings` | گروه حساس، پوسته، علاقه‌مندی‌ها، نصب |

## رفتار آفلاین — صادقانه

Service worker دو سیاست دارد: **شل (کش-first)** — صفحه، استایل، اسکریپت
و فونت‌ها بدون شبکه باز می‌شوند؛ **داده‌های `/v1` (شبکه-first)** — در
نبود اتصال آخرین پاسخ موفق برگردانده می‌شود و بنر «آفلاین — این آخرین
داده‌ی ذخیره‌شده است و ممکن است قدیمی باشد» نمایش داده می‌شود. هیچ‌وقت
داده‌ی قدیمی به‌جای داده‌ی تازه بی‌سروصدا نشان داده نمی‌شود؛ همان
اصول صداقتِ API (مثل «برآورد مدل، نه ایستگاه زمینی») در رابط کاربری هم
اعمال است.

## ذخیره‌سازی و حریم خصوصی

تنظیمات (گروه حساس، پوسته، علاقه‌مندی‌ها، آخرین شهر) فقط در
**localStorage دستگاه** ذخیره می‌شود؛ هیچ حسابی نیست و هیچ داده‌ی
شخصی به سرور نمی‌رود. کلیدها: `nasim.prefs.v1`. برای پاک‌سازی کامل،
تنظیمات مرورگر را ببینید — جزئیات در [PRIVACY.md](https://github.com/Abolfazlrwm/Nasim/blob/main/PRIVACY.md).

## محدودیت‌های شناخته‌شده (honest scope)

- حساب کاربری و همگام‌سازی ابری هنوز نیست — به v0.8.0 موکول شده
  ([ADR 0011](decisions/0011-pwa-hardening.md)).
- Rate limiter داخلی per-instance است؛ در استقرار پشت Load Balancer،
  `NASIM_TRUST_PROXY=true` با `NASIM_TRUSTED_PROXY_HOPS` برابر تعداد پراکسی‌های مورد اعتماد، یا محدودسازی در لبه‌ی شبکه
  ([SECURITY.md](https://github.com/Abolfazlrwm/Nasim/blob/main/SECURITY.md)).
- فونت Vazirmatn داخل بسته‌ست (لایسنس OFL کنار فایل‌ها)، پس آفلاین هم
  با همان تایپ‌فارسی نمایش داده می‌شود.

## Custom alert thresholds (v0.9.0)

The settings card «آستانه‌های هشدار شما» holds four numbers (heat °C,
wind km/h, UV, AQI) in `prefs.alertThresholds`; the home view sends
them to `/v1/alerts` as query params, and the banner is labeled
«آستانه‌های شما اعمال شده» when they were applied. The danger tiers are
not customizable on purpose (see
[ADR 0013](decisions/0013-pwa-v2.md)). Everything stays in
localStorage — nothing is registered on the server.

## Accounts & cloud sync (v1.0.0)

The settings card «حساب و همگام‌سازی» connects the PWA to the user's
own Supabase project (URL + anon key — public-safe behind mandatory
RLS). Sign-up/sign-in is email+password through Supabase Auth, called
with plain `fetch` from `sync.js` — no SDK, no CDN. Synced keys:
sensitive group, favorites, custom thresholds, last city. Theme and
notifications stay device-only. First sign-in seeds the cloud from the
device; afterwards saves push (debounced 3 s) and «همگام‌سازی الان»
pulls. Offline failures set a quiet dirty flag shown inside the card —
the app never depends on the cloud. Setup guide + SQL + the security
model: [Accounts & cloud sync](supabase-setup.md) and
[ADR 0014](decisions/0014-accounts.md). Transport contract pinned by
`scripts/test_sync_client.mjs` (plain `node`, fake router).

## Real web push (v1.1.0)

The «اعلان فوری (push)» card registers the device's browser push
subscription (endpoint, p256dh/auth keys) into the user's own
Supabase project — as up to **three rows** since v1.2.0 (one per brief
city: the first favorites, coordinates from `/v1/cities`), plus the
morning hour and `Asia/Tehran`. The Edge Function groups rows by
endpoint and sends one digest, worst AQI first; changing favorites
rewrites the device's rows on the next sync flush. The **sender** is
that project's Edge Function (`supabase/functions/nasim-push/`):
hourly pg_cron sweep → Open-Meteo fetch → Persian brief from the
shared `decision.mjs` → RFC 8291/8292 send via the dependency-free
`send.mjs`. Expired subscriptions (404/410) delete their rows; a
signed-in `{"test": true}` request sends an immediate test brief.
Setup: [Real web push](push-setup.md) · rationale:
[ADR 0015](decisions/0015-push-edge-function.md). The sender crypto is
cross-validated against the reference `web-push` package (both
directions) in `scripts/test_push_sender.mjs`.

Offline fallback is limited to public data routes and the installed shell. Chat
quota, bot and operator routes go to the network. A cached public response is
marked `X-Nasim-Data-Source: offline-cache` so the PWA can warn about stale data.
