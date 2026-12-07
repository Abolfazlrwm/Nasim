# HTTP API (nasim-api)

The FastAPI service behind the NASIM PWA and companion apps: a versioned
`/v1` API over everything NASIM knows — cities and the national
directory, weather, air quality, alerts, decisions, Hafez readings, the
daily brief and an optional AI chat. Persian-first: Persian descriptions
in the OpenAPI docs, Persian values, Persian error bodies with `hint_fa`.

## Run

From the workspace:

```bash
uv sync
uv run uvicorn nasim_api.app:app --reload   # http://localhost:8000/docs
```

From PyPI, with the optional messenger bot:

```bash
pip install "nasim-api[bot]"
nasim-api
```

The `nasim-api` console script reads `NASIM_HOST` and `NASIM_PORT`
(default `127.0.0.1:8000`). It binds to loopback unless you set
`NASIM_HOST=0.0.0.0`, as the container image does, so a local install
never publishes the service to the network by accident.

Interactive OpenAPI docs live at `/docs`; `/healthz` is the liveness
probe and `/about` returns the service card in Persian (at `/` the PWA
is served; `NASIM_FRONTEND_DIR=""` runs headless and restores the
JSON card at `/`).

## Production hardening (v0.7.0)

- **Rate limiting**: per-client sliding window on `/v1/*` and the Mini App sign-in only (default 120 req/min,
  `NASIM_RATE_LIMIT_MAX` / `NASIM_RATE_LIMIT_WINDOW_S`; `0` disables). 429 responses are Persian with
  `retry_after_s` and a `Retry-After` header. Behind reverse proxies, set
  `NASIM_TRUST_PROXY=true` and `NASIM_TRUSTED_PROXY_HOPS` to the number of
  proxies that append to `X-Forwarded-For` (default `1`). The client is read
  from that position counted from the **right**, because the left side is
  client-supplied. Short or malformed chains fall back to the socket address.
  Enable this only when the application is reachable exclusively through those
  proxies. Static files (a page load requests about ten), `/healthz`, docs and the secret-authenticated Telegram webhook are not counted, so users sharing a carrier-grade NAT address are not locked out of the app shell.
- **Request size**: bodies above `NASIM_MAX_REQUEST_BODY_BYTES` (default
  262,144 bytes; `0` disables) receive a Persian `413 payload_too_large` before
  JSON parsing.
- **Framing**: pages answer `X-Frame-Options: DENY`, except the companion chat
  frame (`frame-ancestors 'self'`) and the Telegram Mini App (`'self'` and
  `https://web.telegram.org`, where Telegram Web renders Mini Apps).
- **Request correlation**: every response carries `X-Request-ID`
  (a client-supplied value is reused only if it is 1–64 characters of
  `A–Z a–z 0–9 . _ : -` and starts with a letter or digit; otherwise a new id
  is generated); every error body includes
  `request_id`, and one structured log line is emitted per request
  (JSON when `NASIM_ENVIRONMENT=prod`).
- **Defensive headers + GZip**: `nosniff`, `DENY`, strict referrer
  policy; compression above 1 KiB.
- **Persian validation errors**: 422 bodies map each pydantic error to
  `{"field", "message_fa", "msg_en"}` with Persian digits; unknown
  routes/methods return Persian 404/405 with a `/docs` hint.
- **Config**: `NASIM_CORS_ORIGINS` (default `*`), `NASIM_HOST`,
  `NASIM_PORT`, `NASIM_LOG_LEVEL` — see
  [ADR 0011](decisions/0011-pwa-hardening.md).


## Endpoints

| Domain | Endpoints |
| --- | --- |
| Cities | `GET /v1/cities?q=...&limit=` (fuzzy Persian search), `GET /v1/cities/{name}?province=` |
| National directory | `GET /v1/cities/directory?q=&province=&has_coordinates=&offset=&limit=` (1,481 administrative cities, paged), `GET /v1/cities/directory/{admin_id}` |
| Weather | `GET /v1/weather/{name}?days=1..16` — current + forecast |
| Air | `GET /v1/air-quality/{name}` (US-EPA), `GET /v1/air-advice/{name}?group=respiratory` |
| Alerts | `GET /v1/alerts/{name}?group=&province=` — active alerts with severity colors and the always-on disclaimer; custom warning tiers via `heat_c=30..55`, `wind_kmh=20..120`, `uv_min=5..14`, `rain_mm=5..100`, `aqi_min=50..300` (danger tiers stay fixed; response flags `thresholds_custom`) |
| Decisions | `GET /v1/decisions/should-i/{name}?activity=`, `GET /v1/decisions/what-to-wear/{name}`, `GET /v1/decisions/compare?a=...&b=...` |
| Brief | `GET /v1/daily-brief/{name}?group=&day=YYYY-MM-DD&include_text=true` |
| Poetry | `POST /v1/poetry/draw` (random intention draw; send `{"previous": card_id}` to avoid a repeat), `GET /v1/poetry/fal?seed=&day=`, `GET /v1/poetry/search?q=`, `GET /v1/poetry/poem-of-the-day?day=`, `GET /v1/poetry/ghazals/{number}`, `GET /v1/poetry/weather-poem/{name}` |
| Chat | `POST /v1/chat`, `POST /v1/chat/stream` (SSE), `GET /v1/chat/quota` — see the sections below |
| Messenger bot | `POST /bot/webhook/{secret}`, `GET /bot/miniapp`, `POST /bot/miniapp/auth` — with `nasim-api[bot]` and a configured token |
| Operator | `GET /internal/stats`, `GET /internal/dashboard` — only with `NASIM_ADMIN_TOKEN` |
| Meta | `GET /about`, `GET /healthz` (`/` serves the PWA) |

## Persian labels on the wire

Core enums carry `label_fa`, and the API serializes them as objects —
stable code plus Persian display label (ADR 0010):

```json
{
  "condition": {"value": "clear", "label_fa": "صاف"},
  "category": {"value": "good", "label_fa": "خوب", "color_hex": "#00e400"}
}
```

`Pollutant` stays a plain code (it is a dict key in `pollutants_ug_m3`)
and its Persian label ships as `dominant_pollutant_fa`.

## Errors

Persian, structured, actionable:

```json
{
  "detail": {
    "code": "city_not_found",
    "message_fa": "شهری با نام «ناشناخته‌آباد» پیدا نشد",
    "hint_fa": "با /v1/cities?q=... نام شهر را جست‌وجو کنید"
  }
}
```

Unknown city → 404, bad parameters → 400, upstream (Open-Meteo)
failure → 502.

## Tests and container

The API suite runs fully offline — providers are replaced with
`dependency_overrides` and mapping fakes, and the documented endpoint
table above is checked against the live OpenAPI schema.
`packages/api/Dockerfile` builds a two-stage uv image
(`uv sync --frozen --no-dev --no-editable`); CI builds that image on
every pull request and smoke-tests it over HTTP (`/healthz`,
`/v1/cities`, the packaged fonts) plus the `nasim-client` and
`nasim-tgbot` imports inside the container.

## بات پیام‌رسان و مینی‌اپ تلگرام (v1.9.0)

با `NASIM_TG_BOT_TOKEN` + `NASIM_TG_WEBHOOK_SECRET`، مسیرهای بات سوار
می‌شوند: `POST /bot/webhook/{secret}` (دو قفل: قطعه‌ی مسیر + هدر
`X-Telegram-Bot-Api-Secret-Token`، مقایسه‌ی زمان‌ثابت)، `GET
/bot/miniapp` و `POST /bot/miniapp/auth` (اعتبارسنجی رسمی initData با
HMAC-SHA256؛ سند کهنه‌تر از ۲۴ ساعت مردود است). بدون پیکربندی:
۴۰۴ ساختارمند. `NASIM_TG_BOT_API_BASE` پایه‌ی Bot API را عوض می‌کند
(تلگرام‌سازگارها). ثبت وب‌هوک: `python -m nasim_tgbot.cli
set-webhook …`. راهنمای کامل: `docs/everywhere.md`.

## نمایان‌سازی workerها (v1.7.0)

`/internal/stats` حالا `process` را می‌دهد: `pid` پاسخ‌دهنده،
`shared_state`، `workers_declared` (`NASIM_WORKERS`) و
`workers_live` (heartbeat ۶۰ ثانیه‌ای — فقط وقتی شمارنده‌ها مشترک‌اند؛
در حالت درون‌فرآیندی صادقانه `null`). با `NASIM_WORKERS > 1` و
شمارنده‌ی درون‌فرآیندی، پاسخ `advisory_fa` دارد: ضربِ سهمیه صریح
گفته می‌شود، نه حدس. راهنمای کامل: `docs/deploy-workers.md`.

## شمارنده‌های مشترک — `NASIM_SHARED_STATE_DB` (v1.6.0)

پیش‌فرض همان شمارنده‌های درون‌فرآیندی است؛ اما با `uvicorn --workers N`
هر worker سهمیه‌ی خودش را داشت (۱۰ پیام در روز، بی‌سروصدا N برابر).
با تنظیم `NASIM_SHARED_STATE_DB=/path/state.db` هم rate limiter و هم
سهمیه‌ی چت روی یک فایل SQLite مشترک می‌روند: هر تغییر یک تراکنش
`BEGIN IMMEDIATE` (بودجه هرگز overspend نمی‌شود)، ساعت دیوار برای
کلید مشترک، و داشبورد `/internal/stats` بی‌تغییر همان پنجره را
می‌خواند. حوزه: «یک میزبان» — چند‌میزبانی Redis می‌خواهد و پشتیبانی
نمی‌شود؛ همین‌طور صادقانه مستند است.

## داشبورد اپراتور — `/internal/*` (v1.5.0)

`GET /internal/stats` همان شمارنده‌های حافظه (rate limiter و سهمیه‌ی چت)
را فقط‌خواندنی نشان می‌دهد؛ `GET /internal/dashboard` یک صفحه‌ی RTL کوچک
برای دیدن همان‌هاست. گیت: هدر `X-Admin-Token` با مقدار `NASIM_ADMIN_TOKEN`
(تنظیم‌نشده ⇒ 404 صادقانه؛ اشتباه ⇒ 401). شناسه‌ها ماسک‌اند
(IPv4: دو اکتت اول) و هیچ چیز ذخیره نمی‌شود — سرور فقط چیزی را نشان
می‌دهد که از قبل در حافظه‌اش بوده.

## چت جریانی — `POST /v1/chat/stream` (v1.4.0)

همان درخواستِ `/v1/chat` با پاسخ **Server-Sent Events**: اول
`event: meta` (فراهم‌کننده، مدل، پیام‌های باقی‌مانده)، سپس برای هر قطعه
`event: delta`، در صورت قطعی میانه یک `event: error` صادقانه، و در پایان
`event: done`. خطاهای دروازه (سهمیه 429، غیرفعال 503، اعتبارسنجی 422)
قبل از شروع جریان همان JSON فارسی می‌مانند.

```bash
curl -N -X POST http://localhost:8000/v1/chat/stream \
  -H "Content-Type: application/json" \
  -d '{"message": "فردا کوه‌پیمایی خوبه؟", "city": "تهران"}'
```

وضعیت سهمیه بدون خرج کردن پیام: `GET /v1/chat/quota` →
`{"remaining_today": 10, "daily_quota": 10}`. شمارنده در فرآیند سرور است
(ریستارت صفرش می‌کند؛ در استقرار چندنمونه‌ای هر نمونه شمارش خودش را دارد)
— محافظ سخت، سقف کل روزانه است.

## چت با نسیم — `POST /v1/chat` (v1.3.0)

اولین اندپوینت POST سرویس: یک پیام فارسی (اختیاری: شهر + حداکثر ۴ پیام
تاریخچه) می‌گیرد و با زمینه‌ی هوای **واقعی** همان شهر پاسخ می‌دهد.
سهمیه‌ی **۱۰ پیام در روز** سمت سرور است (نیمه‌شب تهران)؛ پاسخ ۴29 فارسی با
هدر `Retry-After` می‌آید و `X-Chat-Remaining` پیام‌های باقی‌مانده را می‌گوید.
بدون کلید سرویس هوش مصنوعی، 503 فارسی؛ جزئیات کامل در
[docs/chat.md](chat.md).

```bash
curl -X POST http://localhost:8000/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "فردا کوه‌پیمایی خوبه؟", "city": "تهران"}'
```

## کلاینت پایتونی رسمی (v1.2.0)

`nasim-client` (بسته‌ی `packages/client`) کلاینتی بدون وابستگی برای همین
API است: با `urllib` کتابخانه‌ی استاندارد، مکتوب روی قرارداد OpenAPI و
تست‌شده روی خودِ اپ واقعی. هر خطا به شکل `NasimApiError` با `message_fa`
و `request_id` سرور بالا می‌آید:

```python
from nasim_client import NasimClient, NasimApiError

nasim = NasimClient("https://your-nasim-host")
nasim.weather("تهران")
nasim.compare("تهران", "اصفهان")

try:
    nasim.weather("شهری-که-نیست")
except NasimApiError as error:
    print(error.status, error.code, error.message_fa, error.request_id)
```

تست‌های قرارداد (`packages/client/tests`) با یک مبدل ASGI بدون سوکت خودِ
API را صدا می‌زنند و با یک تست سوکت واقعی (uvicorn روی localhost) مسیر
حمل‌ونقل urllib را هم می‌پوشانند؛ اگر مسیری در API جابه‌جا شود، این تست‌ها
قبل از هر فراخواننده‌ای قرمز می‌شوند.


### چت جریانی از داخل کلاینت (v1.4.0)

```python
for event in nasim.chat_stream("فردا کوه‌پیمایی خوبه؟", city="تهران"):
    if event["type"] == "delta":
        print(event["text"], end="")
    elif event["type"] == "error":
        print("\n⚠️", event["message_fa"])
```

### کلاینت جاوااسکریپت (`packages/client-js`، v1.4.0)

```js
import { NasimClient, NasimApiError } from "./nasim-client.js";
const nasim = new NasimClient("http://localhost:8000");
for await (const event of nasim.chatStream("فردا باران می‌آید؟", { city: "تهران" })) {
  if (event.type === "delta") process.stdout.write(event.text);
}
```

### چت از داخل کلاینت (v1.3.0)

```python
reply = nasim.chat("فردا کوه‌پیمایی خوبه؟", city="تهران")
print(reply["reply_fa"], reply["remaining_today"])

try:
    nasim.chat("پیام یازدهمِ امروز")
except NasimApiError as error:
    print(error.status, error.code, error.message_fa, error.hint_fa)
    # 429 chat_quota_exhausted سهمیه‌ی امروز شما تمام شد… — نیمه‌شب باز می‌شود
```

## National city directory and intention draw

`GET /v1/cities/directory?q=...&province=...&offset=0&limit=50` returns `year`, total matching rows and a page of cities (`limit` 1–100). `admin_id` identifies an administrative city. `lat`/`lon` may be null. The existing forecast-ready `/v1/cities` route remains backward-compatible.

`POST /v1/poetry/draw` takes `{}` or `{"previous": 12}`; the last card is excluded when valid. It returns the two genuine hemistichs, ghazal and verse numbers, theme and a short editorial reading. No intention text is accepted or needed by the UI. The daily seeded `GET /v1/poetry/fal` contract is unchanged.

`POST /v1/chat` and `/v1/chat/stream` accept an optional `directory_id`. Unknown IDs return 404; an unlocated city supplies only its label, never invented conditions. See [companion configuration](companion.md).

### Finding a particular administrative city

`GET /v1/cities/directory` ranks exact city names and historical aliases before
prefix, substring and regional matches. Pagination is applied **after** ranking
and filtering. Persian and English province names can be used for `province`.
Set `has_coordinates=true` for documented points, `false` for the complementary
set, or omit it for the entire snapshot. Follow `next_offset` until it is null.
`GET /v1/cities/directory/{admin_id}` returns a single record even if its
coordinates are missing; an unknown positive ID returns a Persian 404.
