# استقرار چند-worker: چه چیزی ضرب می‌شود و چطور دیده می‌شود

این صفحه درباره‌ی **یک میزبان با چند فرآیند** است — رایج‌ترین استقرار
واقعی برای یک سرویس شخصی: `uvicorn nasim_api.app:app --workers 4`.
(چند‌میزبانی پشت لود‌بالانسر شمارنده‌ی مشترک Redis می‌خواهد و نسیم
صادقانه پشتیبانی نمی‌کند — «یک میزبان» مرز صداقت ماست، ADR 0020.)

## حالت پیش‌فرض: شمارنده‌های درون‌فرآیندی ضرب می‌شوند

پیش‌فرض نسیم هر شمارنده را در حافظه‌ی همان فرآیند نگه می‌دارد — بدون
`NASIM_SHARED_STATE_DB`، با هر worker:

- سهمیه‌ی «۱۰ پیام در روز» به ازای **هر فرآیند جدا** حساب می‌شود:
  با ۴ worker عملاً ۴۰ پیام در روز.
- سقف ۱۲۰ درخواست در دقیقه هم همان‌طور ضرب می‌شود: عملاً ۴۸۰.

این ضرب، بی‌سروصدا نیست چون مخفی است — چون «دیده‌شدنی» نیست. برای همین
داشبورد اپراتور (v1.7.0) سه چیز را نشان می‌دهد:

1. **PID پاسخ‌دهنده** — هر پاسخ `/internal/stats` از یک worker می‌آید؛
   PID بین رفرش‌ها عوض شود یعنی چند worker پشت سوکت‌اند.
2. **`workers` اعلام‌شده** (`NASIM_WORKERS=4` در یونیت/کانتینر خودتان)
   — داشبورد نمی‌تواند فرآیندی را که نمی‌بیند بشمارد؛ اپراتور اعلام
   می‌کند و داشبورد بر همان مبنای اعلام، هشدار می‌دهد.
3. **هشدار صادقانه** — وقتی `NASIM_WORKERS > 1` و شمارنده‌ها همچنان
   درون‌فرآیندی‌اند، داشبورد می‌گوید: «سهمیه‌ی ۱۰ پیام در روز به همان
   تعداد ضرب می‌شوند — برای شمارنده‌ی مشترک NASIM_SHARED_STATE_DB را
   تنظیم کنید.»

## حالت مشترک: یک فایل SQLite برای همه‌ی workerها

```bash
NASIM_SHARED_STATE_DB=/var/lib/nasim/state.db
```

با این متغیر، هم rate limiter و هم سهمیه‌ی چت روی یک فایل مشترک
می‌روند (`SqliteDailyQuota`، `SqliteSlidingWindowRateLimiter`):

- هر تغییر در یک تراکنش `BEGIN IMMEDIATE` — بودجه هرگز overspend
  نمی‌شود حتی با رقابت workerها (تست: ۳۲ خرج رقابتی روی بودجه‌ی ۲۰ ⇒
  دقیقاً ۲۰).
- فایل با WAL ساخته می‌شود؛ فقط همین متغیر را تنظیم کنید، بقیه
  خودکار است.
- داشبورد حالت `shared_state: true` و **تعداد workerهای زنده** را از
  heartbeat نشان می‌دهد: هر worker با هر ضربه‌ی limiter و هر
  فراخوانی stats، حضورش را ثبت می‌کند؛ پنجره‌ی زنده‌بودی ۶۰ ثانیه است
  و شناسه‌های کهنه خودکار می‌میرند.
- **پشتیبان‌گیری:** فایل زنده است؛ با `sqlite3 state.db ".backup
  'backup.db'"` کپی کنید، نه با `cp` خام. روز‌گردانی خودکار است —
  ردیف‌های روزهای گذشته در اولین تراکنش روز حذف می‌شوند و فایل کوچک
  می‌ماند.

## مثال systemd

```ini
[Service]
ExecStart=/opt/nasim/.venv/bin/uvicorn nasim_api.app:app \
  --host 127.0.0.1 --port 8000 --workers 4
Environment=NASIM_WORKERS=4
Environment=NASIM_SHARED_STATE_DB=/var/lib/nasim/state.db
Environment=NASIM_ADMIN_TOKEN=…          # داشبورد /internal/*
Environment=NASIM_CHAT_PROVIDER=…        # بقیه‌ی تنظیمات چت
User=nasim
StateDirectory=nasim                      # /var/lib/nasim را می‌سازد
```

## مثال Docker Compose

```yaml
services:
  nasim:
    image: nasim-api   # docker build -f packages/api/Dockerfile -t nasim-api .
    command: uvicorn nasim_api.app:app --host 0.0.0.0 --port 8000 --workers 4
    environment:
      NASIM_WORKERS: "4"
      NASIM_SHARED_STATE_DB: /state/state.db
      NASIM_ADMIN_TOKEN: …
    volumes:
      - nasim-state:/state
volumes:
  nasim-state:
```

نکته‌ی Docker: شمارنده‌ی مشترک فقط داخل **یک کانتینر** معنی دارد؛
چند رپلیکا (`--scale nasim=4`) یعنی چند میزبانِ منطقی — همان مرز
Redis که پشتیبانی نمی‌شود.

## چک‌لیست بعد از استقرار — اجرایی (v1.8.0)

چک‌لیست زیر حالا یک اسکریپت است — همان وعده‌ها، یک دستور:

```bash
python3 scripts/smoke_deploy.py https://nasim.example.com \
    --admin-token "$NASIM_ADMIN_TOKEN"
```

چه چیزهایی را بررسی می‌کند: `/healthz` (با نسخه‌ی واقعی)، هدرهای
امنیتی، مسیر داده (`/v1/cities`)، و بخش داشبورد: PID پاسخ‌دهنده،
`shared_state`، تعداد worker اعلامی/زنده و advisory ضربِ سهمیه.

کد خروج، صادقانه:

- `0` — همه‌ی وعده‌ها سر جایشان است.
- `1` — یک وعده شکسته (سرویس، هدر، داده یا شکل پاسخ داشبورد).
- `2` — خطای استفاده (نشانی نامعتبر).

دو نکته‌ی ظریف: advisory ضربِ سهمیه **هشدار** است نه شکست — استقرار
چند-workerِ درون‌فرآیندی «خراب» نیست، «ضرب‌شده» است و داشبورد همین را
می‌گوید؛ و هدرهای امنیتی در هر محیطی روی همه‌ی پاسخ‌ها ست می‌شوند،
با این حال دود را روی همان تنظیمی بزنید که استقرار واقعی دارد.

معادل دستی (برای عیب‌یابی): `curl -sI …/healthz` برای هدرها و
`curl -H "X-Admin-Token: …" …/internal/stats` برای PID/شمارنده‌ها.
