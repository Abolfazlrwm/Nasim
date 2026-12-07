# نسیم (NASIM)

**امکانات فعلی:** فهرست ۱٬۴۸۱ شهر در ۳۱ استان (نسخهٔ ۱۴۰۴)، ۱٬۰۰۸ نقطهٔ مستند هواشناسی، فال نیت‌محور از ۴٬۱۹۲ بیت حافظ با برداشت کوتاه و چت اختیاری با مدل واقعی از طریق سرور پیکربندی‌شدهٔ نسیم.

[نسیم همراه: نصب، امکانات و ساخت برای اندروید، iOS، ویندوز، وب و افزونه](docs/companion.md)

**هواشناسی فارسی، کیفیت هوا و حافظ — برای انسان‌ها و هوش مصنوعی.**

نسیم یک همراه روزانه‌ی فارسی‌محور برای مردم ایران است: آب‌وهوا، کیفیت هوا
(AQI)، توصیه‌های کاربردی، به‌علاوه‌ی فال حافظ و شعر فارسی هماهنگ با آب‌وهوا و
حال‌وهوا. یک هسته‌ی مشترک با چند درِ ورود:

1. کتابخانه‌ی هسته‌ی پایتون،
2. **سرور MCP** که با هر کلاینت MCP کار می‌کند (Claude Desktop، Cursor، Cline،
   Continue، Gemini CLI، مدل‌های محلی) — از v0.4.0 منتشر شده،
3. وب‌سایت چندکاربره (PWA) — فاز ۲،
4. بعداً اپ ویندوز و موبایل به‌صورت پوسته‌ی همان PWA.

> وضعیت: **v1.10.0 — «همه‌جا» بخش ۲: اکستنشن مرورگر (Manifest V3؛
> پیش‌فرض wttr.in، یا استقرار خودتان — تنها مجوز host همین‌هاست)، و
> PWA شخصی‌تر شد: تم سیستم/تیره/روشن + واحد نمایش °C/°F (فقط نمایش؛
> API همیشه سلسیوس می‌گوید)** — روی چت جریانی
> v1.4.0 (SSE + پیک سهمیه + کلاینت JS)، چت رایگان v1.3.0، بریف چندشهری
> (v1.2.0)، push بدون فرستنده‌ی سمت نسیم (v1.1.0)، حساب و همگام‌سازی بدون
> سرورِ حساب (v1.0.0)، سرویس سخت‌سازی‌شده‌ی FastAPI (۱۷ اندپوینت GET + دو
> POST چت، MCP با ۱۸ ابزار)، سایت مستندات و اتوماسیون ریلیز.
> نقشه‌ی راه: [CHANGELOG.md](CHANGELOG.md). مجوز: **MIT (کاملاً اوپن‌سورس)**
> — [LICENSE](LICENSE) را ببینید.

## چه چیزهایی داخل است (v0.5.0)

- **`nasim.cities`** — ۲۱۱ شهر ایران (هر ۳۱ استان) با نام فارسی و انگلیسی،
  مختصات و جمعیت (GeoNames، CC BY 4.0) به‌همراه جست‌وجوی فازی فارسی که از
  نویسه‌های عربی/فارسی (ي/ی، ك/ک)، نیم‌فاصله، ارقام فارسی و غلط تایپی کوچک عبور
  می‌کند.
- **`nasim.weather`** — پروتکل `WeatherProvider` + `OpenMeteoWeatherProvider`
  (رایگان، بدون کلید): شرایط فعلی و تا ۱۶ روز پیش‌بینی، کدهای WMO با برچسب
  فارسی، کش TTL و تلاش مجدد با فاصله‌ی نمایی.
- **`nasim.aqi`** — دسته‌های شاخص AQI آمریکا با نام‌های فارسی، رنگ‌های رسمی EPA،
  تشخیص آلاینده‌ی غالب با زیرشاخص‌های هر آلاینده و تأمین‌کننده‌ی کیفیت هوای
  Open-Meteo. هر خروجی صادقانه برچسب **«برآورد مدل»** می‌خورد، نه ایستگاه زمینی.
  `get_advice()` توصیه‌ی مخصوص گروه‌های حساس (کودکان، سالمندان، بیماران تنفسی و
  قلبی) می‌دهد — همیشه با سلب مسئولیت «توصیه‌ی پزشکی نیست».
- **`nasim.decision`** — `should_i(forecast, activity)` برای کارهای روزمره
  (ورزش بیرون، پیک‌نیک، خشک کردن لباس، باز کردن پنجره، شستن ماشین) با سه‌سطح
  پاسخ (بله / با احتیاط / نه) و دلایل شفاف فارسی؛ و `what_to_wear()` برای
  پیشنهاد پوشش.
- **`nasim.poetry`** — حافظ، از همان ابتدا: دیتاست باندل‌شده‌ی **۴۹۵ غزل /
  ۴٬۱۹۲ بیت** (متن‌ها مالکیت عمومی؛ زنجیره‌ی رونویسی با اعتبار کامل در ADR 0007)،
  جست‌وجوی بیت‌به‌بیت فارسی که از تفاوت‌های رسم‌الخط عبور می‌کند، **فال قطعی**
  (یک غزل در روز جلالی، با seed شخصی اختیاری، تفسیرهای اورجینال نسیم و سلب
  مسئولیت صادقانه)، شعر روز، و غزلی هم‌حال‌وهوا با آب‌وهوای الان به‌همراه دلیل
  انتخاب. دیوان خودتان را با schema مستند وصل کنید
  ([docs/poetry-dataset.md](docs/poetry-dataset.md)).
- **`nasim.calendar_fa`** — تقویم دقیق جلالی **بدون هیچ وابستگی**: تبدیل
  میلادی ↔ جلالی (الگوریتم jalaali، راستی‌آزمایی‌شده با تاریخ‌های نوروز شناخته‌شده
  و بررسی روزبه‌روز)، نام ماه‌ها و روزهای هفته، قالب «۱۲ آذر ۱۴۰۵»، سال‌های کبیسه.
- **`nasim.text_fa`** — تبدیل ارقام فارسی/عربی/انگلیسی، `normalize_fa` (خانه‌ی
  یکتای نرمال‌سازی متن فارسی) و قالب‌کننده‌های کوچک دما و باد به فارسی.
- **`nasim.cache`** — پروتکل `Cache` با پیاده‌سازی امن درون‌حافظه‌ای TTL
  (بک‌اندهای Redis/با فاز ۲ می‌آیند).
- **`nasim.errors`** — سلسله‌مراتب خطاهای تایپ‌دار که هر خطا پیام فارسی امن
  (`user_message_fa`) برای کاربر نهایی دارد.
- **`nasim.brief` / `compare_cities`** — APIهای ترکیبی: کارت صبحگاهی فارسیِ
  قطعی (`build_daily_brief` + `format_daily_brief_fa`) و مقایسه‌ی دو شهر با
  نتیجه‌ی شفاف.
- **`nasim-api`** (`packages/api`) — سرویس HTTP با FastAPI: **۱۷ اندپوینت
  فقط-خواندنی** روی شهرها، آب‌وهوا، کیفیت هوا، **هشدارها**، تصمیم‌ها، شعر و بریف صبحگاهی؛
  برچسب‌های فارسی روی JSON (`{"value", "label_fa"}`)، پیام خطای فارسی (با
  ترجمه‌ی فیلد‌به‌فیلد خطاهای اعتبارسنجی)، rate limiting، لاگ با شناسه‌ی
  درخواست، هدرهای امنیتی، مستندات OpenAPI در `/docs` و Dockerfile — **و وب‌اپ
  فارسی روی `/`**: آفلاین-فرست، RTL، پوسته‌ی روشن/تاریک، هفت نما، فرانت‌اند
  ساده بدون build، و تنظیمات فقط در localStorage.
- **`nasim-mcp`** (`packages/mcp`) — سرور MCP روی SDK رسمی `mcp` (نسخه‌ی ۲.x،
  MIT): **۱۷ ابزار**، **۲ پرامپت** و **۴ منبع** روی stdio با توضیحات فارسی و
  خروجی‌های با کلیدهای فارسی (پایین‌تر).

## شروع سریع

پایتون ۳.۱۱ به بالا و [uv](https://docs.astral.sh/uv/) لازم است.

```bash
git clone https://github.com/Abolfazlrwm/Nasim.git
cd nasim
uv sync                # راه‌اندازی با یک دستور (فضای کاری + ابزارها)
uv run pytest          # اجرای تست‌ها با یک دستور
```

## استفاده از هر کلاینت MCP

نسیم را به Claude Desktop / Cursor / Cline اضافه کنید
(`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "nasim": {
      "command": "uv",
      "args": ["--directory", "/مسیر/مطلق/به/Nasim", "run", "nasim-mcp"]
    }
  }
}
```

بعد فارسی بپرسید: «فال امروز من چیه؟» / «الان تو رشت ورزش بکنم؟» /
«تهران و شیراز کدوم برای پیک‌نیک بهتره؟» — سرور ۱۷ ابزار می‌دهد:
`search_cities`، `get_city`، `get_weather`، `get_air_quality`،
`get_air_advice`، `should_i`، `what_to_wear`، `compare_cities`،
`fal_hafez`، `search_poems`، `poem_of_the_day`، `weather_poem`،
`get_poem`، `to_jalali`، `to_gregorian`، `get_daily_brief` — به‌همراه
پرامپت‌های `daily_brief` و `fal_reading` و منبع
`nasim://poetry/ghazal/{number}`.
جزئیات و پیکربندی uvx از راه دور: [packages/mcp/README.md](packages/mcp/README.md).

نمونه‌ی کوتاه از کتابخانه:

```python
from nasim.cities import get_default_repository
from nasim.weather.open_meteo import OpenMeteoWeatherProvider
from nasim.aqi.open_meteo import OpenMeteoAirQualityProvider

repo = get_default_repository()
city = repo.search("مشهد")[0]

weather = OpenMeteoWeatherProvider().get_forecast(city.lat, city.lon, days=3)
print(weather.current.temperature_c, weather.current.condition.label_fa)

air = OpenMeteoAirQualityProvider().get_air_quality(city.lat, city.lon)
print(air.aqi_us, air.category.label_fa, air.dominant_pollutant)
```

## دروازه‌های کیفیت

| بررسی | دستور | وضعیت |
| --- | --- | --- |
| لینت و قالب | `uv run ruff check .` / `uv run ruff format --check .` | بدون خطا |
| تایپ‌ها | `uv run mypy` (strict) | بدون خطا |
| تست‌ها | `uv run pytest --cov=nasim --cov=nasim_mcp --cov=nasim_api --cov=nasim_client --cov=nasim_tgbot --cov-fail-under=85` · `deno test tests/deno/ -A` · `node scripts/test_sync_client.mjs` · `node scripts/test_voice.mjs` · `node scripts/test_digest_ui.mjs` · `node scripts/test_client_js.mjs` · `node scripts/test_prefs_js.mjs` · `node scripts/test_extension.mjs` · `python3 scripts/smoke_deploy.py <نشانی> --admin-token …` (روی استقرار واقعی) · `node scripts/test_push_decision.mjs` · `node scripts/test_push_sender.mjs` | ۵۲۹ pytest (هسته ۳۱۰ · API ۱۳۴ · MCP ۴۶ · کلاینت ۱۶ · بات ۲۳) + ۲۰ دنو (۱۳ دیجست + ۷ push) + ۸۲ تست نود (۱۳ sync · ۲۰ push-decision · ۶ push-sender · ۹ صدا · ۸ digest-UI · ۸ client-js · ۷ prefs · ۱۱ اکستنشن) |
| ممیزی وابستگی‌ها | `uv run pip-audit --skip-editable` | مسدودکننده در CI |

تست‌ها هرگز به سرویس زنده وصل نمی‌شوند؛ همه با فیکسچرهای ضبط‌شده و
`httpx.MockTransport` اجرا می‌شوند. بررسی‌های زنده‌ی Open-Meteo به‌صورت اختیاری
هستند:

```bash
uv run pytest -m integration   # به API واقعی می‌زند؛ در CI اجرا نمی‌شود
```

CI روی هر push/PR اجرا می‌شود (ruff، mypy، pytest با پوشش، pip-audit).

## مستندات

- [README.md](README.md) — English guide
- [docs/data-sources.md](docs/data-sources.md) — endpointها و متغیرهای تأییدشده،
  شرایط سرویس رایگان و مجوزهای Open-Meteo و GeoNames
- [docs/architecture.md](docs/architecture.md) — ساختار مونوریپو و لایه‌بندی
- [docs/decisions/](docs/decisions/) — ADRهای کوتاه (uv workspace، انتخاب
  Open-Meteo به‌عنوان منبع اصلی، مقیاس AQI آمریکا، منبع داده‌ی شهرها، طرح لایسنس)
- [NOTICE.md](NOTICE.md) — attribution داده‌ها و کتابخانه‌ها
- [PRIVACY.md](PRIVACY.md) — نسیم چه چیزی ذخیره می‌کند (تقریباً هیچ) و چرا
- [SECURITY.md](SECURITY.md) — گزارش آسیب‌پذیری

## نقشه‌ی راه

| مایلستون | دامنه |
| --- | --- |
| v0.1.0 ✅ | اسکلت + CI + شهرها + آب‌وهوا و AQI (Open-Meteo) |
| v0.2.0 ✅ | کامل اوپن‌سورس (MIT) · `text_fa`، `calendar_fa` (تقویم جلالی)، توصیه‌ی AQI، موتور تصمیم (`should_i`، `what_to_wear`) |
| v0.3.0 ✅ | شعر: دیتاست حافظ (۴۹۵ غزل)، فال، جست‌وجو، شعر روز، شعر هماهنگ با هوا |
| v0.4.0 ✅ | سرور MCP: ۱۴ ابزار + ۲ پرامپت + منابع روی stdio برای هر کلاینت MCP |
| v0.5.0 ✅ | `daily_brief`، `compare_cities`، سایت مستندات (MkDocs Material)، اتوماسیون ریلیز (پایان فاز ۱) |
| v0.6.0 ✅ | سرویس FastAPI: ۱۶ اندپوینت فقط-خواندنی، برچسب‌های فارسی روی JSON، Dockerfile (شروع فاز ۲) |
| v0.7.0 ✅ | وب‌اپ فارسی PWA (آفلاین-فرست، تنظیمات فقط در localStorage) + سخت‌سازی production (پایان فاز ۲) |
| v0.8.0 ✅ | هشدارها: موتور آستانه + `/v1/alerts` + `get_alerts` + بنر و اعلان در PWA (شروع فاز ۳) |
| v0.9.0 ✅ | وب‌اپ نسخه ۲: نمودار SVG پیش‌بینی، آستانه‌های هشدار سفارشی، ۵۰۲ فارسی برای خطای آپ‌استریم |
| v1.0.0 ✅ | حساب و همگام‌سازی ابری (Supabase مال خودِ کاربر، RLS، بدون SDK)؛ خروجی گرفتن داده |
| v1.1.0 ✅ | push واقعی وب با Edge Function مال خودِ کاربر (pg_cron، VAPID، بدون وابستگی) |
| v1.2.0 ✅ | اشتراک بریف چندشهری (یک ردیف به‌ازای هر دستگاه+شهر)؛ اجرای چسب push زیر `deno test`؛ `nasim-client` 0.1.0 (بدون وابستگی، تست قرارداد) |
| v1.3.0 ✅ | چت با نسیم: فراهم‌کننده‌های رایگان LLM، سهمیه‌ی ۱۰ پیام/روز سمت سرور، زمینه‌ی هوای واقعی، بدون ذخیره؛ `chat_with_nasim` (MCP) + `client.chat()` + نمای PWA |
| v1.4.0 ✅ | چت جریانی روی SSE با رویداد صادقانه‌ی `error`؛ پیکِ سهمیه با `GET /v1/chat/quota`؛ `packages/client-js` (بدون وابستگی، تست در CI)؛ رندر دلتا در PWA با fallback |
| v1.5.0 ✅ | دیجست هفتگی ایمیلی از پروژه‌ی خود کاربر (`nasim-digest` + Resend، روزهای هفته‌ی فارسی)؛ `/internal/stats` + `/internal/dashboard` با `NASIM_ADMIN_TOKEN` و شناسه‌های ماسک‌شده؛ ورودی صوتی PWA با Web Speech API (fa-IR) |
| v1.6.0 ✅ | `NASIM_SHARED_STATE_DB`: یک فایل SQLite تا workerهای uvicorn سقف rate و سهمیه‌ی روز را مشترک ببینند (خرج اتمیک با BEGIN IMMEDIATE، ساعت دیوار، صداقت تک‌میزبان)؛ کارت اشتراک دیجست در تنظیمات (`digest.js` + چسب REST در sync.js، تا ۴ شهر، نگاشت صادقانه‌ی خطاهای PGRST205/RLS) |
| v1.7.0 ✅ | نمایان‌سازی workerها (ADR 0021): `process.pid` در `/internal/stats`، تعداد اعلامی `NASIM_WORKERS` با اعتبارسنجی fail-fast، heartbeat در فایل مشترک (پنجره‌ی ۶۰ ثانیه، سواری در تراکنش ضربه)، advisory فارسی صادقانه وقتی اعلامی‌>۱ و شمارنده درون‌فرآیندی است؛ `docs/deploy-workers.md` با مثال systemd و Docker |
| v1.8.0 ✅ | نسخه‌ی بازرسی: اصلاح `nasim_api._version` پشت‌مانده که داشبورد اشتباه می‌گفت (تست‌های یکپارگی pyproject ⇄ ماژول ⇄ /about)، تکمیل precache سرویس‌ورکر (`OFL.txt`، کش v6، تست کامل‌بودن)، مستندسازی `NASIM_RATE_LIMIT_WINDOW_S`، اصلاح تعداد تست‌های نود؛ `scripts/smoke_deploy.py` — چک‌لیست استقرار در یک دستور (خروج ۰/۱/۲، advisory هشدار است)، تست‌شده با سرور uvicorn واقعی |
| v1.9.0 ✅ | «همه‌جا» بخش ۱: `nasim-tgbot` — بات پیام‌رسان (`/weather`، `/brief`، `/cities`، `/about`) روی هر Bot API تلگرام‌سازگار (`NASIM_TG_BOT_API_BASE`؛ endpoint ساختگی نداریم)، وب‌هوک دوقفلی (رمز مسیر + هدر، مقایسه‌ی زمان‌ثابت)، مینی‌اپ تلگرام در `/bot/miniapp` با تأیید رسمی HMAC initData (تازگی ۲۴ ساعت)، CLI اپراتور `set-webhook`؛ بدون پیکربندی = ۴۰۴ ساختارمند. هویتِ بدون تأیید هرگز اعتماد نمی‌شود |
| v1.10.0 ✅ | «همه‌جا» بخش ۲: `extension/` پاپ‌آپ MV3 (پیش‌فرض wttr.in، یا نشانی استقرار خودتان با `optional_host_permissions` — تنها مجوز host؛ شهر/واحد در chrome.storage.sync؛ برچسب‌های WMO کپی صادقانه از جدول هسته) + کارت «نمایش و واحدها» در PWA (تم سیستم/تیره/روشن با پیروی از دستگاه، واحد نمایش °C/°F شامل اختلاف مقایسه؛ آستانه‌ها عمداً با °C) + `prefs.js` خالص و تست‌شده با نود؛ انتخاب «ساعت ۱۲/۲۴» عمداً ساخته نشد — سطح واقعی ندارد |
| v1.11.0 به بعد | فقط بر اساس بازخورد واقعی — چیز نظری روی نقشه نیست |

## مجوز

MIT — استفاده، تغییر و انتشار آزاد است، از جمله استفاده‌ی تجاری.
[LICENSE](LICENSE) را ببینید؛ تاریخچه و تصمیم:
[docs/decisions/0006-full-open-source-mit.md](docs/decisions/0006-full-open-source-mit.md).
داده‌های شخص ثالث مجوز و attribution خودشان را دارند ([NOTICE.md](NOTICE.md)).

نگهدارنده: ابوالفضل رنجبران — abolfazlranjbaran.dev@gmail.com · تلگرام
[@Abolfazl_rwm](https://t.me/Abolfazl_rwm)
