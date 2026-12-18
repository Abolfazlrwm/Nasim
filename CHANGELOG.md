# Changelog

All notable changes to NASIM are documented here. Format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versioning is
[SemVer](https://semver.org/). Releases are tagged in the repository; the
project is fully open source (MIT) since v0.2.0.

## Unreleased

- Companion: share the whole Hafez ghazal or an individual couplet using a public link that contains only passage numbers. Supported browsers offer the system share sheet; a selectable URL remains available if clipboard access is denied.

- Companion: find a remembered Hafez line offline, browse ranked couplets, and open the exact verse in the full ghazal from either a result or a fal card. Invalid poem numbers no longer leave unrelated verses on screen.

- Companion: compare bookmarked cities using saved temperature and US AQI, with independent receipt times and no background fetch. Expired or malformed records are not rendered. Existing favorites are preserved.

- Core: mixed Persian, Arabic-Indic and Latin digits now share the same conversion rules. Pasted text with direction marks and Arabic `٩` matches the intended city or verse; display helpers preserve punctuation.
- Core: Persian temperature labels round decimal ties away from zero, carry into the next degree and omit a negative sign at zero. Non-finite values raise `ValueError`. The [text guide](docs/guide/calendar-text.md) includes runnable examples.

## [1.12.2] - 2026-12-08

Release-integrity and hardening patch. Package versions: `nasim-core` 0.10.2, `nasim-api` 0.18.2, `nasim-mcp` 0.8.2, `nasim-client` 0.4.2, `nasim-tgbot` 0.3.1. Every package moves so that PyPI and the GitHub release carry the same files again (see *Fixed*). No API or configuration changes; upgrading needs no action.

### Fixed

- `nasim-client` closed neither HTTP error responses nor streams that the caller stopped reading, leaking a connection per failed or abandoned request (Python 3.14 reports it as a `ResourceWarning`). Error bodies are now read and closed, and the chat stream closes its connection when it is exhausted, closed or dropped. Found by running the suite with warnings as errors.
- Release integrity: v1.12.1 re-used the versions of four unchanged-looking packages whose READMEs had changed, so PyPI kept the files built from v1.12.0 while the GitHub release carried different files under the same names. The release workflow now runs `scripts/check_published.py`, which refuses to release any file whose version PyPI already has with different contents (`skip-existing` can no longer hide a forgotten version bump); CI shows the same check as a warning on every pull request.

### Security

- The web app's element helper no longer has an unused `innerHTML` path, and a contract test rejects HTML and code sinks (`innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval`, `new Function`) in all shipped browser code.
- Dependabot security updates are enabled in addition to alerts.
- Every GitHub Action is pinned to a full commit SHA (with its version as a comment), so a moved or hijacked tag cannot change what CI or the release pipeline runs.
- OpenSSF Scorecard runs weekly and on `main`, uploads its findings to code scanning and publishes the score behind the new README badge.
- Dependabot now also proposes grouped monthly updates for the locked Python workspace (`uv.lock`, lockfile-only so published lower bounds stay put), the npm test tooling and the container base images.
- The API container's base images are pinned by digest. Dependabot only refreshes their digests and patch releases; Python minor upgrades are made by hand in both stages together, and a packaging test fails if the build and runtime stages ever run different Python versions (the copied virtualenv would not import).
- Releases carry their signed SLSA provenance bundle (`nasim-vX.Y.Z.intoto.jsonl`) next to the distributions.
- The project is registered with the OpenSSF Best Practices programme (project 17733); `.bestpractices.json` records the evidence for each passing-level criterion and both READMEs carry the badge.
- `SECURITY.md` now lists the supported release lines (1.12.x current, 1.11.x critical fixes until 2027-06-30) and how releases are verified.

### Developer experience

- Project governance is documented: `GOVERNANCE.md` (roles, decisions, access continuity), `CODE_OF_CONDUCT.md` (Contributor Covenant 2.1), `ROADMAP.md`, and a security assurance case (`docs/security-assurance.md`: requirements, trust boundaries, design principles, CWE mapping, residual risks). `CONTRIBUTING.md` gains coding standards and a test policy; the PR checklist lists the current CI gates.
- Issue templates are GitHub issue forms with required fields and a platform picker; blank issues are off and security reports are routed to private vulnerability reporting.
- Optional pre-commit hooks (`.pre-commit-config.yaml`): Ruff lint and format, YAML/TOML/JSON syntax, merge-conflict markers, private keys and large files.

### Tests

- CI's coverage gate now measures branch coverage (`--cov-branch`) as well as lines.
- The rate-limiter and Telegram-bot stall tests use a wider timing margin so they no longer flake under coverage tracing.
- CI builds every distribution twice and requires byte-identical results, so releases stay reproducible; `docs/releasing.md` explains how to rebuild a tag and match it against PyPI.
- Pytest treats every warning as an error (`filterwarnings = error`), so deprecations in Python or dependencies fail CI as soon as they appear.

## [1.12.1] - 2026-12-07

Security fixes from the first CodeQL review of the whole code base. Package versions: `nasim-api` 0.18.1, `nasim-client-js` 0.2.1; the other Python packages are unchanged. **The `nasim-push` Supabase function must be redeployed** to receive its fix.

### Security

- `nasim-push` no longer returns raw error text, database messages or stack details to callers; responses carry stable codes (`subscription_query_failed`, `upstream_unavailable`, `delivery_failed`, `internal_error`) and the details go to the function logs.
- The web app resolves hash routes through a `Map`: `#constructor` or `#__proto__` used to resolve to an Object prototype member and break the page instead of falling back to home. Service-worker caches move to v12 so installed apps update.
- Trailing slashes are trimmed in linear time in the JavaScript client, the sync settings and the browser extension. The previous `/\/+$/` took over a second on 50,000 slashes.

### Documentation

- All five packages are published on PyPI ([nasim-core](https://pypi.org/project/nasim-core/), [nasim-api](https://pypi.org/project/nasim-api/), [nasim-mcp](https://pypi.org/project/nasim-mcp/), [nasim-client](https://pypi.org/project/nasim-client/), [nasim-tgbot](https://pypi.org/project/nasim-tgbot/)); READMEs show their PyPI versions and supported Python versions, and the release runbook records the completed setup.

## [1.12.0] - 2026-12-07

**پایداری و انتشار حرفه‌ای:** رفع گیرهای هم‌زمانی سرویس، نصب تمیز روی ویندوز و آماده‌سازی هر پنج بستهٔ پایتون برای PyPI با گواهی منشأ ساخت. **Reliability and release engineering:** concurrency and robustness fixes found in a production-readiness review, and all five Python packages made ready for PyPI with verified artifacts, provenance attestations and trusted publishing.

Package versions: `nasim-core` 0.10.1, `nasim-api` 0.18.0, `nasim-mcp` 0.8.1, `nasim-client` 0.4.1, `nasim-tgbot` 0.3.0. Companion builds are unchanged (0.2.0).

### Fixed

- **The API no longer freezes behind the bot.** `/weather`, `/brief` and the city buttons called the blocking weather providers inside the async webhook, so every Open-Meteo round trip stalled the whole server. They now run in a worker thread; a regression test measured a 0.4 s freeze before the fix.
- **Shared-state rate limiting stays off the event loop.** With `NASIM_SHARED_STATE_DB`, each request ran a SQLite `BEGIN IMMEDIATE` transaction (busy timeout 5 s) on the loop; it now runs in a worker thread, while the default in-memory limiter stays inline.
- **Clean installs work on Windows.** `nasim-core` built `ZoneInfo("Asia/Tehran")` at import without depending on `tzdata`, so a fresh `pip install` failed with `ZoneInfoNotFoundError` on Windows and slim images.
- **Malformed upstream answers are 502s, not 500s.** Non-JSON or non-object Open-Meteo bodies raise `ProviderDataError`, and one incomplete forecast day is dropped instead of discarding the whole forecast.
- **Rate limiting counts API calls only.** Static files, the app shell and the authenticated bot webhook no longer spend the per-client budget, so users behind a shared carrier-grade NAT address are not locked out of the app; `/v1/*` and the Mini App sign-in stay limited.
- The multi-worker deployment guide ran `uvicorn nasim_api.main:app`, which does not exist; it now uses `nasim_api.app:app`.
- GitHub reported the repository license as "Other"; `LICENSE` is the plain MIT text again and third-party terms live in `NOTICE.md`.
- The `nasim-tgbot` sdist shipped a stray `pyproject.toml.orig`, and a bot test passed on the generic error reply instead of the real brief.

### Security

- The `nasim-api` console script binds to `127.0.0.1` unless `NASIM_HOST` says otherwise, so a local install never publishes the API, or a configured chat key's quota, to the network. The container image sets `NASIM_HOST=0.0.0.0` explicitly and is unaffected.

### Added

- `pip install "nasim-api[bot]"` installs the optional messenger bot, and `nasim-tgbot set-webhook <url>` registers its webhook.
- Python 3.11 support for every package (the client and bot claimed 3.12+ without a reason); CI now tests 3.11 to 3.14 and Windows.

### Packaging and release

- PEP 639 SPDX license expressions that cover the bundled data (`nasim-core`: `MIT AND CC-BY-4.0 AND GPL-3.0-only`, `nasim-api` adds `OFL-1.1`), license files inside every wheel, complete project URLs and validated classifiers. Every package builds with hatchling.
- Package READMEs rewritten as PyPI pages; their examples run in the test suite.
- CI builds every distribution, runs `twine check --strict` and installs the wheels into a clean environment on Linux and Windows (`scripts/verify_distributions.py`).
- The release workflow records SLSA build provenance, attaches a CycloneDX SBOM, and publishes through PyPI trusted publishing with one approval-gated environment per package. See [Releasing](https://abolfazlrwm.github.io/Nasim/releasing/) and [ADR 0022](https://abolfazlrwm.github.io/Nasim/decisions/0022-distribution-and-trusted-publishing/).

### Removed

- The unused `NASIM_TG_BOT_USERNAME` setting; unknown environment variables are ignored, so deployments that set it keep working.

## [1.11.0] - 2026-12-07

**نسیم همراه:** فهرست ۱٬۴۸۱ شهر ایران، فال نیت‌محور از ۴٬۱۹۲ بیت حافظ با برداشت کوتاه، چت با هوش مصنوعی و بسته‌های وب، اندروید، iOS، ویندوز و افزونه. **NASIM Companion:** a nationwide city directory, intention-first Hafez readings, AI chat (hosted or local Ollama) and cross-platform evaluation builds, plus the security and reliability fixes below.

Package versions: `nasim-core` 0.10.0, `nasim-api` 0.17.0, `nasim-mcp` 0.8.0, `nasim-client` 0.4.0, `nasim-tgbot` 0.2.0, `nasim-client-js` 0.2.0, companion builds 0.2.0. Native companion builds are evaluation previews: the Android APK is debug-signed, the Windows build is not Authenticode-signed and the iOS device build requires an Apple team signature.

### Added

- **National city directory:** all 1,481 administrative cities of the 1404 snapshot (31 provinces), with 1,008 documented weather points. Unlocated cities stay searchable and can be bookmarked; their weather is never borrowed from a neighbor. `GET /v1/cities/directory` ranks exact names and historical aliases first and supports coordinate filters, pagination and `GET /v1/cities/directory/{admin_id}`. The 211 legacy bookmark ids are preserved.
- **Intention-first Hafez draws:** `POST /v1/poetry/draw` picks one of 4,192 authentic couplets with a short original thematic reading and avoids repeating the previous card. The seeded daily fal is unchanged.
- **AI chat everywhere:** consent-based chat in the companion with optional nationwide city context; server-local Ollama alongside Gemini and OpenRouter, in both HTTP and MCP; a loopback-only Docker Compose stack that demonstrates real model replies without a cloud key.
- **Cross-platform companion and presentation kit:** offline web, Android, iOS and Windows packaging of one shared interface; a refreshed browser extension; a Persian presentation kit with a four-slide PDF.
- Python and JavaScript clients expose the directory, verse draws and directory-based chat context.

### Security

- Identify proxied clients from the **right** of `X-Forwarded-For`, using `NASIM_TRUSTED_PROXY_HOPS` (default 1). Rotating a forged left entry previously bypassed per-client rate limits and the chat quota when `NASIM_TRUST_PROXY` was enabled.
- Reject request bodies above `NASIM_MAX_REQUEST_BODY_BYTES` (default 256 KiB) with a Persian 413 before JSON parsing. Reuse only short opaque `X-Request-ID` values.
- Keep `X-Frame-Options: DENY` by default, but allow the companion chat frame on the same origin and the Telegram Mini App on Telegram Web. Both were blocked, so hosted AI chat and the local-AI demonstration never rendered their chat frame.
- Push test sends verify the session with Supabase Auth; notification grouping and expired-subscription cleanup are owner-scoped; push egress is limited to browser push services. Weekly digests go only to the owner's confirmed email and escape city labels in HTML.
- Public offline caches exclude private routes; operator responses are non-cacheable and dashboard values render as text. Bot credentials are redacted from application and access logs.

### Fixed

- A missing AQI reading no longer fails `/v1/air-advice` with 500 or the brief and comparison with 400. Weather and decisions remain available; AQI fields are null and the text says the reading is unavailable instead of showing 0. The PWA home screen keeps weather when air quality fails and no longer displays unknown cloud cover as 0%.
- PWA sensitive groups now use the API's values. Saved legacy values (`cardiac`, `children`) migrate; unsupported values reset to the general group with a visible notice. Push briefs recognize the heart-disease group.
- PWA comparison headings read the nested city object instead of showing `undefined`.
- Telegram: malformed Mini App authentication returns 422 instead of 500 and malformed webhooks return 400. Failures after authentication are logged and acknowledged, so Telegram does not redeliver them indefinitely. Repeating a city button no longer fails on an unchanged message, and every callback is answered.
- Chat validates input and spends quota before fetching weather context; a paid turn is never replayed when a stream is unavailable. JavaScript province queries with extra parameters are encoded correctly.
- Subscription refreshes no longer delete a working device subscription before its replacement is saved. Offline responses are labeled as stale. Bundled fonts use the correct MIME type on Windows.
- The production image includes every workspace package and is smoke-tested. The tag release workflow is idempotent, verifies the tag against the project version and publishes the matching CHANGELOG section.

### Quality

- Strict mypy now covers `nasim-api`; typed packages ship `py.typed`. CI checks relative Markdown links, release notes and the hosted companion chat in a real browser. Dependabot proposes GitHub Actions updates; CodeQL scans Python, JavaScript and workflows.
- Module versions of every Python package now match their package metadata (`nasim_client` reported 0.1.0).

## [1.10.0] - 2026-12-05

**«همه‌جا» — بخش ۲:** نسیم حالا داخل مرورگر هم هست، و اپ شخصی‌تر شد.

### Added

- **اکستنشن مرورگر (`extension/`، Manifest V3)** — کارت آب‌وهوای فارسی
  در پاپ‌آپ:
  - پیش‌فرض wttr.in (پشتوانه‌ی Open-Meteo، بدون کلید) — تنها مجوز host
    از قبل همین دامنه است؛ استقرار خودتان در تنظیمات نشانی داده می‌شود
    و مرورگر فقط اجازه‌ی همان دامنه را می‌پرسد
    (`optional_host_permissions`) — نه «همه‌ی سایت‌ها».
  - شهر + واحد در `chrome.storage.sync`؛ هیچ داده‌ای به سرور ارسال
    نمی‌شود.
  - برچسب‌های وضعیت کپی صادقانه‌ی جدول WMO فارسی از `nasim-core`
    (MIT)؛ کد ناشناخته «نامشخص» می‌گوید، حدس نمی‌زند.
- **شخصی‌سازی نمایش در PWA**: کارت «نمایش و واحدها» در تنظیمات —
  تم سیستم/تیره/روشن (سیستم از دستگاه پیروی می‌کند و به تغییر آن
  گوش می‌دهد) و واحد °C/°F. واحد فقط نمایش است — API همیشه سلسیوس
  می‌گوید؛ اختلاف دمای مقایسه‌ی شهرها هم تبدیل می‌شود؛ آستانه‌های
  هشدار با °C می‌مانند و همین صریح گفته می‌شود.
- **`assets/js/prefs.js`**: ریاضیات خالص ترجیحات، جدا از DOM — با نود
  تست می‌شود (`scripts/test_prefs_js.mjs`).
- تنظیمات انتخابی «ساعت ۱۲/۲۴» را **نساختیم**: هیچ سطح واقعی برای
  نمایش ساعت در اپ وجود ندارد — ویژگی بی‌سطح، ویژگی نظری است.

### Honesty notes

- ۵۲۹ pytest (بدون تغییر؛ PWA/اکستنشن در pytest گیت نمی‌شوند) · ۸۲
  تست نود (+۱۸: ۷ prefs + ۱۱ اکستنشن) · ۲۰ دنو — همه‌ی دروازه‌ها سبز.
- تست‌های اکستنشن manifest (فیلدهای MV3 + وجود فایل‌ها + هم‌نسخه بودن
  با ریلیز ریشه) و منطق popup را بدون مرورگر قفل می‌کنند؛ sitemap
  precache با `prefs.js` به نسخه‌ی کش v7 رفت (تست قفلی هم با آن).

## [1.9.1] - 2026-12-05

**فقط قالب‌بندی:** گیت «ruff format --check» در CI قرمز شد — پیش از
کامیت v1.9.0 آن گیت را اجرا نکرده بودم (فقط `ruff check` را). کد و
رفتار تغییری نکرد؛ درس فرآیندی تکرار می‌شود: هر گیت، هر بار.

## [1.9.0] - 2026-12-05

**همه‌جا — بخش ۱:** نسیم حالا داخل چت هم هست. یک موتور داده، چند سطح:
PWA، API، MCP و حالا بات پیام‌رسان + مینی‌اپ تلگرام.

### Added

- **بسته‌ی `nasim-tgbot` 0.1.0** — بات پیام‌رسان با هسته‌ی مستقل از
  حمل‌ونقل:
  - فرمان‌ها: `/weather شهر`، `/brief شهر` (همان بریفینگ صبحگاهی اپ با
    شعر حافظ)، `/cities جست‌وجو` با دکمه‌های شیشه‌ای، `/about`، `/help`.
    بات مغزِ دوم ندارد — شهرها از همان مخزن ۲۱۱شهری، قالب‌بندی از همان
    `format_daily_brief_fa`؛ چیزی که در تلگرام می‌خوانید همان است که
    اپ می‌دهد.
  - وب‌هوک: `POST /bot/webhook/{secret}` با دو قفلِ مقایسه‌ی
    زمان‌ثابت (قطعه‌ی مسیر + هدر `X-Telegram-Bot-Api-Secret-Token`).
  - **مینی‌اپ تلگرام**: `GET /bot/miniapp` + اعتبارسنجی رسمی
    `initData` (HMAC-SHA256 با کلید `WebAppData`؛ سند کهنه‌تر از ۲۴
    ساعت مردود) در `POST /bot/miniapp/auth` — هویت بدون تأیید HMAC
    هرگز اعتماد نمی‌شود.
  - **پیام‌رسان‌های تلگرام‌سازگار**: `NASIM_TG_BOT_API_BASE` پایه را
    عوض می‌کند؛ نشانی API هیچ پیام‌رسانی که مستنداتش را نخوانده‌ایم
    هاردکد نشده — خودش خط صداقت است.
  - CLI اپراتور: `python -m nasim_tgbot.cli set-webhook <url>`.
- **پیام‌رسان بدون پیکربندی = ۴۰۴ ساختارمند** — دروازه‌ی بسته هم صادق است.
- مستندات «نسیم همه‌جا» (`docs/everywhere.md`) + بخش config در api.md.

### Honesty notes

- ۵۲۹ pytest (پوشش ~۹۲٪: هسته ۳۱۰ · API ۱۳۴ · MCP ۴۶ · کلاینت ۱۶ ·
  بات ۲۳) — تست‌های بات بدون شبکه (آداپتر ضبط‌کننده + سندِ امضاشده‌ی
  initData با همان طرح رسمی).
- mypy حالا ۷۳ فایل (tgbot هم strict) · CI پوشش tgbot را هم گیت می‌کند.
- push خودکار پیام‌رسان روی نقشه نیست — بات فعلاً «بپرس تا بگوییم» است.

## [1.8.1] - 2026-12-05

**دو خطای lint که گیت محلی من ندید — و چرا ندید.**

CI روی main قرمز شد: دو خطای ruff در `scripts/smoke_deploy.py`
(`SIM105`، `C401`) که در بازبینی آخر جا مانده بود. علت نشدن گیت محلی:
خروجی `ruff check` را از میان pipe خوانده بودم و `tail`، exit code
شکست را ماسک کرد — گزارشِ «۲ unsafe fixes» فوترِ خطای واقعی بود، نه
پیشنهاد بی‌خطا. اصلاح شد (`contextlib.suppress` + set comprehension)
و از این به بعد گیت‌ها بدون pipe یا با `pipefail` اجرا می‌شوند.

### Fixed

- `scripts/smoke_deploy.py`: دو خطای lint. کد و رفتار تغییری نکرد.

### Honesty notes

- بسته‌ها تغییری نکردند (`nasim-api` همان 0.15.0) — فقط bump ریشه.
- دروازه‌ها بدون ماسک: ruff/format/mypy سبز، ۵۰۶ pytest سبز.

## [1.8.0] - 2026-12-05

**نسخه‌ی بازرسی:** نقشه می‌گفت «فقط بازخورد-محور» — پس به‌جای ویژگی
نظری، کل مخزن یک بار کامل بازرسی شد و هر رانشِ پیداشده قفل شد. بازرسی
چهار یافته‌ی واقعی داشت؛ یکی از آن‌ها یک دروغِ دیرینه بود.

### Fixed (یافته‌های بازرسی)

- **باگ صداقت دیرینه**: `nasim_api._version.__version__` از همان اوایل
  رشد نکرده بود — داشبورد `/internal/stats` و کارت `/about` همیشه
  «نسخه ۰.۹.۰» می‌گفتند در حالی که بسته‌ها تا ۰.۱۴.۰ رفته بودند. اصلاح
  شد و تست یکپارگی (pyproject ⇄ ماژول ⇄ کارت `/about`) دیگر اجازه‌ی
  رانش نمی‌دهد. گزارش واقعی سرور در دود تست: «نسخه ۰.۱۵.۰».
- **precache ناقص**: `assets/fonts/OFL.txt` (لایسنس فونت) روی دیسک
  بود ولی در SHELL_ASSETS نبود — نسخه‌ی آفلاین لایسنس را نداشت.
  اضافه شد، نسخه‌ی کش به v6 رفت، و تستِ «هر فایل شِپ‌شده باید
  precache شود» این را قفل کرد.
- **مستند ناقص**: `NASIM_RATE_LIMIT_WINDOW_S` پارس می‌شد ولی در هیچ
  مستندی نبود — کنار همتایش در api.md ثبت شد.
- **عدد تست نادرست در README/CHANGELOG**: «۳۳ قرارداد JS» فقط بخشی
  بود؛ واقعیت ۳۹ (۱۳ sync + ۲۰ push-decision + ۶ push-sender) و
  مجموعاً ۶۴ تست نود. اصلاح شد — مجموع‌ها از اول درست بودند.

### Added

- **`scripts/smoke_deploy.py` — چک‌لیست استقرار، اجرایی**: همان چک‌لیست
  curl انتهای deploy-workers، یک دستور. `/healthz` با نسخه، هدرهای
  امنیتی، `/v1/cities`، و داشبورد (PID، shared_state، worker اعلامی/
  زنده، advisory). کد خروج صادقانه: ۰ سبز، ۱ وعده‌ی شکسته، ۲ خطای
  استفاده؛ advisory ضرب‌سهمیه هشدار است نه شکست. **تست‌هایش با سرور
  uvicorn واقعی (نه TestClient) دو باگِ خودِ اسکریپت را شکار کردند:**
  حروف‌کوچکِ نام هدرها در uvicorn (dict مرسوم حساس به حرف است) و
  مقدار موردانتظار نادرست Referrer-Policy. نکته: هدرهای امنیتی فقط در
  production ست می‌شوند — دود را روی همان تنظیم استقرار بزنید.
- **۶ تست یکپارگی مخزن** (`test_repo_consistency.py`): نسخه‌های
  pyproject ⇄ ماژول ⇄ `/about` برای api و core، و کامل‌بودن precache.

### Honesty notes

- 506 pytest (پوشش ~۹۲٪: هسته ۳۱۰ · API ۱۳۴ · MCP ۴۶ · کلاینت ۱۶)
  · ۲۰ دنو · ۶۴ تست نود — همه‌ی دروازه‌ها سبز.
- بسته‌ها: `nasim-api` 0.15.0 (اصلاح نسخه + precache در فرانت)؛ بقیه
  بسته‌ها تغییری نکردند.

## [1.7.0] - 2026-12-05

**دیده‌شدن ضربِ بی‌سروصدا:** ADR 0020 شمارنده‌ی مشترک را ساخت؛ این
نسخه مطمئن می‌شود هیچ‌کس دیگر ناچار نیست حدس بزند چند worker دارد و
سهمیه‌اش چند برابر شده.

### Added

- **`NASIM_WORKERS` + advisory صادقانه**: با workerهای اعلام‌شده‌ی
  بیشتر از ۱ و شمارنده‌های درون‌فرآیندی، `/internal/stats` و داشبورد
  هشدار می‌دهند: «سهمیه‌ی ۱۰ پیام در روز به همان تعداد ضرب می‌شوند —
  NASIM_SHARED_STATE_DB را تنظیم کنید.» تنظیم هم‌رسانی هشدار را خاموش
  می‌کند. مقدار نامعتبر (۰، حروف، >۲۵۶) در startup شکست سریع می‌خورد.
- **PID پاسخ‌دهنده** در stats — هر پاسخ از یک worker می‌آید؛ عوض شدن
  PID بین رفرش‌ها یعنی چند worker پشت سوکت. کارت «فرآیند و workerها»
  در داشبورد.
- **worker زنده با heartbeat**: limiterِ SQLite حضور نمونه را در همان
  تراکنش `BEGIN IMMEDIATE` ضربه‌ها ثبت می‌کند (`state_meta`)؛
  `live_workers` کلیدهای ۶۰ ثانیه‌ی اخیر را می‌شمارد و کهنه‌ها خودکار
  می‌میرند. limiter درون‌فرآیندی صادقانه `None` می‌دهد
  («نامشخص — درون‌فرآیندی») — عددی که نمی‌داند ادعا نمی‌کند.
- **راهنمای استقرار چند-worker** (`docs/deploy-workers.md`): چه چیزی
  ضرب می‌شود، چطور دیده می‌شود، مثال systemd و Docker (با تله‌ی
  `--scale` = چند‌میزبان)، چک‌لیست بعد از استقرار.

### Honesty notes

- 495 pytest (پوشش ~۹۲٪) · ۲۰ دنو · ۹ صدا · ۸ digest-UI · ۸ client-js
  · ۳۹ قرارداد JS (۱۳ sync + ۲۰ push-decision + ۶ push-sender) — همه‌ی دروازه‌ها سبز.
- heartbeat روی مسیر مشترک یک upsert داخل تراکنش موجود است؛ مسیر
  پیش‌فرض درون‌فرآیندی صفر I/O جدید.

## [1.6.0] - 2026-12-05

**دو وعده‌ی نقشه، یک نسخه:** شمارنده‌های مشترک برای سناریوی واقعی
`uvicorn --workers`، و رابط اشتراک دیجست در PWA — هر دو با پیش‌فرض
نحوی که رفتار قبلی را تغییر نمی‌دهد.

### Added

- **شمارنده‌های مشترک (`NASIM_SHARED_STATE_DB`)**: با `uvicorn --workers 4`
  سهمیه‌ی «۱۰ پیام در روز» بی‌سروصدا ۴۰ پیام می‌شد و سقف ۱۲۰/دقیقه
  ۴۸۰ — هر worker شمارنده‌ی خودش را داشت. حالا با یک مسیر SQLite،
  `SqliteDailyQuota` (core 0.9.0) و `SqliteSlidingWindowRateLimiter`
  (api 0.13.0) یک شمارنده‌ی واقعی بین workerها می‌سازند: هر تغییر در
  یک تراکنش `BEGIN IMMEDIATE` — رقابت نخ‌ها/فرآیندها توسط SQLite سری
  می‌شود و بودجه هرگز overspend نمی‌شود (تست: ۳۲ خرج رقابتی روی بودجه‌ی
  ۲۰ ⇒ دقیقاً ۲۰). ساعت دیوار به‌جای monotonic (هر فرآیند epoch خودش را
  دارد). **تست‌ها یک باگ واقعی را گرفتند:** connection مشترک thread-safe
  نیست — هر عملیات حالا connection خودش را باز/بسته می‌کند. حوزه‌ی صداقت
  «یک میزبان» است؛ چند‌میزبانی Redis می‌خواهد و صادقانه پشتیبانی
  نمی‌شود. بدون متغیر محیطی، همه‌چیز مثل قبل (in-process، صفر I/O).
- **رابط اشتراک دیجست در PWA**: کارت «دیجست هفتگی ایمیلی» در تنظیمات —
  ایمیل + انتخابگر روز هفته‌ی فارسی + شهرها (همان علاقه‌مندی‌ها، تا ۴).
  یک ردیف در `nasim_digest_subscriptions` پروژه‌ی خود کاربر (REST از
  sync.js)، بدون دخالت API نسیم. اعتبارسنجی و نگاشت خطا در `digest.js`
  (`buildRow`/`mapError`) — جدولِ ساخته‌نشده (PGRST205) صادقانه به
  راهنمای اس‌کیوال اشاره می‌کند. ۸ تست نود (`scripts/test_digest_ui.mjs`).

### Changed

- **تغییر نام جدول دیجست**: `digest_subscriptions` →
  `nasim_digest_subscriptions` برای هم‌سویی با قرارداد `nasim_*`
  (prefs/push). مهاجرت ۱.۵.۰: `ALTER TABLE digest_subscriptions RENAME
  TO nasim_digest_subscriptions;` — تابع لبه و مستندات به‌روز شدند.
- CI: تست قرارداد `test_digest_ui.mjs` به گیت‌ها اضافه شد.

### Honesty notes

- 486 pytest (پوشش ~۹۲٪) · ۲۰ تست دنو · ۹ صدا · ۸ digest-UI · ۸
  client-js · ۳۹ قرارداد JS (۱۳ sync + ۲۰ push-decision + ۶ push-sender) — همه‌ی دروازه‌ها سبز.
- اگر می‌خواهید درون‌فرآیندی بمانید، هیچ کاری نکنید — پیش‌فرض عوض نشده.

## [1.5.0] - 2026-12-05

**سه وعده‌ی نقشه، یک نسخه:** دیجست هفتگی ایمیلی در پروژه‌ی خود کاربر،
داشبورد اپراتور با شناسه‌های ماسک‌شده، و ورودی صوتی بومی مرورگر.

### Added

- **دیجست هفتگی ایمیلی (`supabase/functions/nasim-digest`)**: تابع لبه
  دنو داخل پروژه‌ی Supabase خود کاربر — جدول `digest_subscriptions`
  (ایمیل + روز هفته‌ی فارسی ۰=شنبه…۶=جمعه + شهرها)، داده‌ی روز از
  Open-Meteo، ارسال با کلید Resend خود کاربر؛ نسیم هیچ نقشی ندارد.
  AQI خالی صادقانه «در دسترس نیست» است — تست‌های آفلاین یک باگ واقعی را
  شکار کردند (`Number(null)=0`، AQI خالی «سالم» می‌شد). ۱۳ تست دنو +
  [docs/digest-setup.md](docs/digest-setup.md).
- **داشبورد اپراتور (`/internal/stats` + `/internal/dashboard`)**:
  نمای فقط‌خواندنیِ همان شمارنده‌های حافظه (rate limiter و سهمیه‌ی چت)،
  پشت `NASIM_ADMIN_TOKEN` (نامعین ⇒ 404 صادقانه، اشتباه ⇒ 401 با
  `secrets.compare_digest`)؛ شناسه‌ها قبل از ترک فرآیند ماسک می‌شوند
  (IPv4: دو اکتت). `/internal/*` از limiter معاف ولی لاگ می‌شود.
  پشت‌صحنه: `SlidingWindowRateLimiter.snapshot()` (api) و
  `DailyQuota.snapshot()` (core 0.8.0).
- **ورودی صوتی PWA (`voice.js`)**: Web Speech API بومی با `fa-IR`؛
  مرورگر بدون SpeechRecognition ⇒ دکمه‌ی میک حذف می‌شود، نه فیک. متن در
  فیلد چت می‌نشیند تا کاربر ویرایش و ارسال کند؛ صدا از نسیم عبور
  نمی‌کند. ۹ تست قرارداد (`scripts/test_voice.mjs`) با فیک شناساگر.

### Honesty notes

- 470 pytest (+15، پوشش ۹۲٪) · ۲۰ تست دنو (۱۳ دیجست + ۷ push) · ۹ صدا ·
  ۸ client-js · ۳۳ قرارداد JS؛ همه‌ی دروازه‌ها سبز.
- «هفتگی» یعنی روز هفته‌ی دلخواه هر کاربر؛ روزِ از‌دست‌رفته (کرون نخورد /
  Resend رد کرد) همان روزِ از‌دست‌رفته است — وعده‌ی دروغین نداریم.

## [1.4.0] - 2026-12-05

**«چت با نسیم» حالا جریانی است.** پاسخ‌ها قطعه‌قطعه (SSE) در حباب رندر
می‌شوند، یک اندپوینت سهمیه قبل از خرج کردن پیام وضعیت را می‌گوید، و
کلاینت JS بدون وابستگی همان سطح تایپ‌دار پایتونی را می‌دهد.

### Added

- **`nasim/chat` (core 0.7.0)**: `complete_stream` روی هر سه فراهم‌کننده
  (echo سه‌تکه؛ Gemini و OpenRouter روی SSE واقعی خودشان)،
  `engine.reply_stream()` → `StreamedReply` با سقف نویسه و سهمیه‌ی
  یک‌بارمصرف — همان دروازه‌ی قبل از هر تماس. ۸ تست جدید.
- **`POST /v1/chat/stream` (api 0.11.0)**: قرارداد SSE صریح
  (`meta → delta… → error? → done`)؛ خطاهای دروازه (422/429/503) قبل از
  باز شدن جریان همان JSON فارسی می‌مانند؛ خرابی میانه‌ی جریان یک رویداد
  `error` صادقانه است، نه پایان جعلی. **`GET /v1/chat/quota`**: پیک
  بدون خرج + مستندسازی دامنه‌ی صداقت شمارنده (multi-replica note).
- **`client.chat_stream()` (nasim-client 0.3.0)**: ترنسپورت استریم
  استاندارد-کتابخانه‌ای؛ تست قرارداد روی سوکت واقعی uvicorn (۳ تست؛
  آداپتر ASGI دستی با BaseHTTPMiddleware جور نمی‌شد — سوکت هارنس
  صادقانه‌تر است).
- **`packages/client-js` 0.1.0**: کلاینت ESM بدون وابستگی برای Node ≥ 18
  و مرورگر — کل سطح `/v1` + `chat` / `chatStream` (async generator) /
  `chatQuota`؛ ۸ تست قرارداد (`scripts/test_client_js.mjs`) روی سوکت
  واقعی، در CI. اعضای workspace صریح شدند تا پوشه‌ی JS پایتونی پندارده
  نشود.
- **PWA**: دلتاها همان لحظه در حباب رندر می‌شوند؛ fallback صادقانه به
  POST ساده وقتی مرورگر `response.body` ندارد.

### Honesty notes

- 455 pytest (+16)، پوشش ۹۱٪؛ استریم یک‌بار تلاش می‌شود (جریان قابل
  replay نیست) و سهمیه‌ی خرج‌شده در خرابی میانه پس گرفته نمی‌شود —
  محافظ بودجه‌ی روزانه است.
- سرویس هنوز فقط دو اندپوینت POST دارد؛ بقیه GET فقط‌خواندنی.

## [1.3.0] - 2026-12-05

**«چت با نسیم» — a Persian chat assistant over free-tier LLM APIs, with
a hard server-side 10-messages-per-day quota.** The core gained a chat
package, the API its first POST endpoint, and MCP/Python-client/PWA all
grew chat surfaces over the same engine.

### Added

- **`nasim/chat` (core 0.6.0)**: Persian honesty-first system prompt,
  message/history caps, `DailyQuota` on a Tehran Jalali day (per-IP 10
  + global budget), providers `gemini` / `openrouter` (`:free` models
  incl. the official `openrouter/free` router) / `echo` test double —
  all via the shared httpx retry helper, keys in headers only. 24 tests
  (MockTransport, no network).
- **`POST /v1/chat` (api 0.10.0)** — the service's first POST: live
  weather/AQI context from the real providers (upstream failure
  degrades to a general answer, never fake numbers), 429 Persian with
  `Retry-After` to Tehran midnight, 503 when no key, `X-Chat-Remaining`
  header, honest privacy disclosure in the OpenAPI description. 9 tests.
- **`chat_with_nasim` (mcp 0.7.0)** over the same engine, 4 protocol
  tests on real stdio.
- **`client.chat()` (nasim-client 0.2.0)**: transport gained a
  json_body argument; contract tests pin 200/429/503 Persian. 13 tests.
- **PWA chat view** («چت با نسیم»): RTL bubbles, remaining-count header,
  local-only history (≤6 turns in localStorage, disclosed), Enter-to-send,
  honest error notes with hints.

### Fixed

- API exception handler dropped `HTTPException` headers — `Retry-After`
  would have vanished from quota responses (caught by the new tests).

### Honesty notes

- 439 pytest (+40), coverage gate 91%; free-tier model IDs/quotas are
  env-configurable and NOT hardcoded as promises — docs point at the
  providers' current limits (checked 2026-12-05).
- Chat messages leave the server to the configured LLM provider; no
  conversation is stored anywhere. Disclosed in the UI, OpenAPI and
  PRIVACY.md.

## [1.2.0] - 2026-12-05

**Multi-city push digests + the push glue EXECUTED offline** — which
caught and fixed a real v1.1.0 notification bug — and the first
`nasim-client` release. The NASIM API is unchanged (0.9.0): rate
limiting from the roadmap turned out to have shipped in v0.4.0
(ADR 0016 records the scope correction).

### Added

- **Multi-city digests**: subscription table key is now
  `(endpoint, city_id)` — a device registers up to three cities (first
  three favorites, current city as fallback); `buildMultiBrief` sends
  ONE notification, worst-AQI city first, advisories from the worst
  city; expired devices delete every row of their endpoint. Upgrade
  SQL in `supabase/push-migration.sql`.
- **Glue execution tests** (`tests/deno/index_test.ts`, 7 tests): the
  Edge Function's `handleRequest` takes env/supabase/fetch/now as
  parameters; the pipeline runs under real Deno with mocked Open-Meteo,
  a fake push service, and full RFC 8291 payload decryption asserting
  the actual Persian titles and grouping.
- **`nasim-client` 0.1.0** (`packages/client`): dependency-free Python
  client for the public API (stdlib urllib, pluggable transport);
  contract tests drive the real app in-process via a stdlib ASGI
  adapter + one real-socket test; every method is pinned to a live
  OpenAPI operation.
- `packages/client` wired into the workspace, mypy files and the
  pytest testpaths; coverage gate now includes `--cov=nasim_client`.

### Fixed

- **Push payload bug (v1.1.0)**: the sender transmitted the brief's
  body as bare text while the service worker parses
  `event.data.json()` — notifications rendered the generic fallback
  text instead of the real brief. The payload is now the full note
  JSON (title + body + tag); a decrypting Deno test pins it.

### Honesty notes

- 7 new Deno tests, 10 client tests; 20 decision tests (6 multi-city);
  API 389 tests unchanged; mypy strict now covers `nasim_client`.
- The rate-limit roadmap line is corrected, not implemented:
  `SlidingWindowRateLimiter` with Persian 429 + `Retry-After` +
  `trust_proxy` has been in the API since v0.4.0 and stays per-process
  by design (documented in `docs/api.md`).

## [1.1.0] - 2026-12-05

**Real web push, still without any NASIM-side sender**: the sender is
a Supabase Edge Function inside the user's own project, scheduled by
that project's pg_cron — the natural continuation of ADR 0014. The
NASIM API is unchanged (0.9.0).

### Added

- **`supabase/functions/nasim-push/`**: `decision.mjs` (pure Persian
  brief builder — AQI categories and WMO labels cross-checked against
  nasim-core), `send.mjs` (RFC 8291/8292 Web Push sender in pure
  WebCrypto + fetch — **no npm dependency**, dual-runs Deno/Node) and
  `index.ts` (glue: hourly sweep over the user's subscription rows,
  direct Open-Meteo fetch, test mode, delete-on-404/410).
- **PWA push card «اعلان فوری (push)»**: VAPID public key + morning
  hour + subscribe/unsubscribe; per-device subscription rows
  (city coordinates, hour, timezone) stored RLS-guarded in the
  user's project; subscription city follows the last city on save.
- **Service worker v5**: `push` → Persian notification (rtl, tag,
  icon/badge), `notificationclick` → focus or open the app.
- **`scripts/generate_vapid_keys.mjs`**: dependency-free VAPID keypair
  generator, format validated against the reference implementation.
- **docs/push-setup.md**: full setup (deploy, secrets, SQL migration
  + cron, PWA subscribe, test mode) in English + Persian quick start.

### Quality

- **20 new offline tests**: 14 decision tests (labels and thresholds
  pinned against printed nasim-core output) + 6 sender tests with an
  independent RFC 8291 decryptor and **two-way cross-validation
  against the reference `web-push` package** (local HTTPS endpoint).
  The cross-validation caught two real subtleties: RFC 8291 §3.3's
  two-stage key derivation (`WebPush: info\0` + both public keys,
  then the header salt) and the empty GCM AAD of the reference
  implementation.
- 13 sync-client tests (up: subscriptions upsert/delete); `deno check`
  green for the function; SW shell v5; 389 API tests unchanged;
  PRIVACY.md + ADR 0015.

## [1.0.0] - 2026-12-05

First stable release — **accounts & cloud sync, without an account
server**: the PWA connects to the user's own Supabase project and the
NASIM API stays stateless. This is the milestone that was originally
planned as "accounts (Supabase) + real web push"; server-side push
moved to v1.1 (it needs a scheduler holding VAPID keys — half-shipping
it here would be dishonest).

### Added

- **`sync.js` transport** (plain `fetch`, no SDK, no CDN): Supabase
  Auth sign-up/sign-in, transparent token refresh, PostgREST pull and
  `merge-duplicates` upsert, Persian error mapping for every failure
  mode (bad credentials, unconfirmed email, dead refresh token,
  network, 404 = SQL not run).
- **Settings card «حساب و همگام‌سازی»**: connect by pasting the
  project URL + anon key (public-safe behind mandatory RLS), account
  creation, sync-now, data export («دانلود داده‌های من» →
  `nasim-data.json`), sign out. Connection values never sync.
- **Merge policy**: cloud wins for group/favorites/thresholds/last
  city; theme and notification state stay device-only; fresh accounts
  are seeded from the device; saves push debounced; offline failures
  surface as a quiet dirty flag inside the card.
- **Boot restore**: on start the session is restored and remote prefs
  pulled silently; any failure keeps the local-first experience.
- **docs/supabase-setup.md**: step-by-step provisioning with the exact
  RLS SQL, what-syncs table, troubleshooting, Persian quick start.

### Quality

- 11 new transport tests (`scripts/test_sync_client.mjs`, plain node,
  fake router) pinning the auth/PostgREST contract; 389 API tests
  unchanged (no API change — nasim-api stays 0.9.0); SW cache v4 adds
  `sync.js` to the offline shell; PRIVACY.md rewritten for the
  user-owned backend; ADR 0014 records the architecture.

## [0.9.0] - 2026-12-04

Ninth milestone — **PWA v2**: a hand-drawn forecast chart, custom
alert thresholds, and an honest upstream-error surface. Accounts moved
to v1.0.0 (no provisionable Supabase project in this environment yet).

### Added

- **Custom alert thresholds (api 0.9.0)**: `/v1/alerts/{name}` accepts
  `heat_c` (30–55), `wind_kmh` (20–120), `uv_min` (5–14), `rain_mm`
  (5–100) and `aqi_min` (50–300); they move only the caution/warning
  tiers — danger tiers stay evidence-based and are not user-dilutable;
  the response carries `thresholds_custom` for honest banner labeling.
- **PWA forecast chart**: 7-day max/min temperature chart drawn as
  plain SVG (no chart library, no CDN) with Persian-digit labels and
  `Intl.DateTimeFormat("fa-IR")` weekday names; a 7-day strip under it;
  the `/forecast` view reuses the same component.
- **Threshold settings card**: «آستانه‌های هشدار شما» with range-validated
  inputs and reset, persisted in localStorage only.
- **Upstream honesty (hardening)**: `ProviderError` now maps to a
  Persian **502 upstream_error** with the request id instead of a raw
  500 — found by a live smoke test hitting Open-Meteo's 429.

### Changed

- 389 offline tests (78 api); SW cache bumped to shell-v3/data-v3;
  roadmap: accounts + cloud sync (Supabase) + real web push → v1.0.0.

## [0.8.0] - 2026-12-04

Eighth milestone — **alerts (Phase 3 begins)**: a pure threshold
engine wired through core → API → MCP → PWA.

### Added

- **`nasim.alerts` (core 0.5.0)**: `evaluate_alerts(current, daily,
  air, thresholds, group)` — pure, offline-testable rules for heat,
  cold, wind, UV, heavy rain, thunderstorm, snow, fog and air quality;
  frozen, documented `AlertThresholds` (US EPA AQI 151/201/301, WHO UV
  8/11, Beaufort-like wind bands, 40/45 °C heat, −5/−15 °C cold,
  20/50 mm rain); severity with Persian labels + palette colors;
  group-aware USG alert for sensitive groups; missing data skips
  rules — never invented.
- **API (nasim-api 0.8.0)**: `GET /v1/alerts/{name}?group=&province=`
  with the always-on Persian disclaimer in the payload.
- **MCP (nasim-mcp 0.6.0)**: `get_alerts` — the 17th tool.
- **PWA**: severity-colored alert banners on the home view (silent
  when calm), browser Notification toggle in settings firing at most
  one notification per city per day for warning/danger — client-side
  only, honest scope («فقط وقتی نسیم باز است»); SW cache bumped to
  shell-v2/data-v2.
- ADR 0012 and the `Alerts` docs page.

### Changed

- 381 offline tests (26 core / 10 API / 6 MCP for alerts), coverage
  ≥ 90 %; roadmap: accounts + cloud sync (Supabase) and real web push
  now target v0.9.0.

## [0.7.0] - 2026-12-04

Seventh milestone — **production hardening + the PWA** (rest of
Phase 2).

### Added

- **PWA** served at `/` by the API (`packages/api/.../frontend`):
  Persian RTL shell, light/dark themes, seven views (home, 7-day
  forecast, daily brief, fal, poem search, compare, settings),
  offline-first service worker (shell cache-first, `/v1` network-first
  with an explicit stale-data banner), vendored Vazirmatn fonts (OFL
  license included) and Pillow-generated icons. Preferences live in
  **localStorage only** — no accounts, no server-side user data
  (PRIVACY.md updated). Headless API-only mode via
  `NASIM_FRONTEND_DIR=""`; the JSON service card moved to `/about`.
- **Hardening**: per-client sliding-window rate limiter (env-tunable,
  Persian 429 + `Retry-After`, trust-proxy support, bounded memory),
  request-ID middleware with structured logs (JSON in prod, echoed in
  every error body), defensive security headers, GZip, and typed
  configuration via pydantic-settings (`NASIM_` prefix).
- **Persian error upgrade**: 422 bodies translated per field
  (`{"field", "message_fa", "msg_en"}`, Persian digits), Persian 404/405
  for unknown routes, stable OpenAPI `operation_id`s.
- **Repository hygiene**: CONTRIBUTING.md, bug/feature issue templates,
  PR checklist, CODEOWNERS, refreshed SECURITY.md (72-hour
  acknowledgement, proxy deployment notes), `.dockerignore`.
- ADR 0011 (hardening + local-first PWA, why accounts move to v0.8.0)
  and the `PWA` docs page.

### Changed

- 339 offline tests (60 for the API), coverage 90 %; frontend ships
  inside the wheel (`nasim_api/frontend`); roadmap updated: accounts +
  cloud sync (Supabase) now target v0.8.0.

## [0.6.0] - 2026-12-04

Sixth milestone — **Phase 2 begins**: the FastAPI HTTP service.

### Added

- **`nasim-api`** (`packages/api`) — read-only v1 HTTP API over all of
  NASIM: 16 GET endpoints (cities search/lookup, weather, air quality +
  group-aware advice, should-i / what-to-wear / compare, the daily
  brief, fal / search / poem-of-the-day / ghazal / weather-poem, meta +
  healthz) with interactive OpenAPI docs at `/docs`.
- **Persian enums on the JSON wire** — core `StrEnum`s serialize as
  ``{"value", "label_fa", ...}`` via the new `FaLabeledEnum` mixin
  (validation and OpenAPI schemas unchanged); `Pollutant` stays a plain
  code (dict key) and its label ships as the computed
  `AirQuality.dominant_pollutant_fa`.
- **Persian error bodies** — `{"detail": {code, message_fa, hint_fa}}`:
  unknown city → 404 with a search hint, bad parameters → 400,
  upstream failure → 502.
- **CORS** via `NASIM_CORS_ORIGINS` (default `*`), console script
  `nasim-api` (env-driven host/port) and a two-stage uv Dockerfile
  (`--no-editable` install verified in an isolated venv).
- ADR 0010 (FastAPI service design, why no auth/rate limiting before
  the Supabase-backed v0.7.0) and the `HTTP API` docs page.

### Changed

- Workspace root depends on `nasim-api`; CI coverage gate covers all
  three packages (`--cov=nasim_api`); test module basenames made unique
  across packages (`api_fakes.py`, `test_poetry_routes.py`).
- 311 offline tests (32 for the API), coverage 90.6 %.

## [0.5.0] - 2026-12-04

Fifth milestone — **Phase 1 complete**: composition APIs, the docs
site, and release/packaging automation.

### Added

- **`nasim.brief`** — `build_daily_brief()` composes weather, air
  quality + group-aware advice, decision verdicts, poem of the day and
  the Jalali date into one deterministic `DailyBrief` model;
  `format_daily_brief_fa()` renders it as a warm Persian morning card
  with the honesty labels kept.
- **`compare_cities()` + `format_comparison_fa()`** (`nasim.decision`) —
  two cities side by side (conditions, AQI, verdict), temperature/AQI
  deltas with documented sign conventions, and a Persian winner/tie
  text; same-city comparisons are rejected.
- **`AirQualityProvider` protocol** (`nasim.aqi`) — AQI sources are now
  swappable/fakeable exactly like `WeatherProvider`.
- **MCP: 16 tools** — new `get_daily_brief` (the whole morning card as
  one tool) and `compare_cities`; the `daily_brief` prompt now builds on
  the tool instead of a four-step recipe.
- **Docs site** — MkDocs Material, strict-built: guide pages (cities,
  weather/AQI, decisions, calendar/text, poetry, brief), MCP page,
  architecture, all nine ADRs, and privacy/security single-sourced from
  the root files via snippets; deployed to GitHub Pages on push
  (`docs.yml`).
- **Release automation** (`release.yml`) — on `v*` tags: build sdists +
  wheels, attach them to the GitHub release, and opt-in PyPI trusted
  publishing (gated on `ENABLE_PYPI_PUBLISH`, one-time setup documented
  in ADR 0009).
- Package metadata: per-package READMEs, project URLs and PyPI
  classifiers for `nasim-core` and `nasim-mcp`.

### Changed

- `nasim-core` 0.4.0 (new brief/compare/protocol APIs), `nasim-mcp`
  0.5.0 (two new tools).
- 274 offline tests (243 core + 31 mcp), coverage 90 %.

## [0.4.0] - 2026-12-04

Fourth milestone of Phase 1: the **MCP server** — every Phase-1
capability, usable from Claude Desktop, Cursor, Cline, Continue, Gemini
CLI and any other MCP client.

### Added

- **`nasim-mcp`** workspace package (`packages/mcp`) on the official
  `mcp` SDK 2.x (MIT): stdio transport, entry point `nasim-mcp`
  (`python -m nasim_mcp.server` also works).
- **14 tools** (Persian descriptions and Persian-keyed outputs):
  - cities: `search_cities` (typo/orthography-tolerant), `get_city`
  - weather & air: `get_weather` (current + up to 16 days, Jalali dates),
    `get_air_quality` (US-EPA, EPA palette, dominant pollutant, honest
    model-estimate warning), `get_air_advice` (group-specific, with the
    medical disclaimer)
  - decisions: `should_i` (three-level verdict + reasons), `what_to_wear`
  - poetry: `fal_hafez` (deterministic + personal seed), `search_poems`
    (orthography-insensitive), `poem_of_the_day`, `weather_poem`,
    `get_poem` (full ghazal text)
  - calendar: `to_jalali`, `to_gregorian` (with round-trip validation of
    over-length Jalali dates)
- **2 prompts**: `daily_brief(city)`, `fal_reading(seed?)` — Persian
  workflows for the client LLM.
- **Resources**: `nasim://about`, `nasim://cities/attribution`,
  `nasim://poetry/dataset-info` and the `nasim://poetry/ghazal/{number}`
  template (any of the 495 ghazals).
- Server `instructions` teach clients the intended flow (resolve city →
  call tools → keep disclaimers).
- ADR 0008: SDK 2.x choice, stdio-only, decorator registration with
  `*_impl` testability, documented strict-mypy override for the
  SDK's missing py.typed.

### Changed

- CI: coverage gate now measures `nasim` **and** `nasim_mcp`; dependency
  audit flipped to blocking (the repository is public since v0.2.0).
- 247 offline tests (219 core + 28 mcp), coverage 89%.

## [0.3.0] - 2026-12-04

Third milestone of Phase 1: Hafez poetry — dataset, search, fal, poem of
the day and weather→poem.

### Added

- **`nasim.poetry`** with a bundled Hafez dataset: **495 ghazals /
  4,192 couplets** (`data/hafez.json`). The poem texts are public domain;
  the transcription chain (mahmoud-eskandari/HafezFaalDatabase GPL-3.0 →
  kavehbc/hafez MIT → NASIM restructure) is credited in the dataset
  metadata, NOTICE.md, ATTRIBUTION.md and ADR 0007. Third-party
  interpretation texts are deliberately **not** bundled. The loader
  accepts any schema-compatible dataset
  (`PoetryRepository.from_json`; docs/poetry-dataset.md).
- `search_poems()`: couplet-level Persian search with transparent
  ranking (exact hemistich > prefix > substring). Folding is
  orthography-insensitive: Arabic/Persian letters, ZWNJ **and spaces**
  all match, so «می‌روی» finds a dataset written «می روی».
- `fal_hafez()`: deterministic fal — one ghazal per Jalali day (Tehran
  time), optionally personalized by a `seed`; SHA-256 + rejection
  sampling (no `random` state, no modulo bias). Mood detection is a
  transparent keyword classifier (8 moods); interpretation texts are
  **NASIM-original**, kind and non-fatalistic, and every fal carries the
  closing disclaimer. `format_fal_fa()` renders ready-to-print Persian.
- `poem_of_the_day()`: one ghazal per Jalali day, stable for everyone
  (independent salt from fal).
- `weather_poem()`: maps current weather (rain, storm, snow, heat, wind,
  clouds, clear day/night — shared rule constants with the decision
  engine) to moods and picks a matching ghazal deterministically, with
  the honest reason attached.
- Dataset integrity validated by tests: counts, schema validation
  (odd hemistichs / duplicate ids / empty lines rejected), provenance
  fields, mood determinism, selection uniformity.

### Changed

- `nasim.decision.rules` — public `WET_CONDITIONS`/`STORM_CONDITIONS`
  shared between the decision engine and poetry (was private in engine).
- 219 offline tests against 37 source files; coverage gate 96.3%.

## [0.2.0] - 2026-12-03

Second milestone of Phase 1: Persian text & Jalali calendar utilities, AQI
advice and a decision engine — plus the move to full open source.

### Added

- **Fully open source**: the whole project is now under the MIT License
  (ADR 0006 supersedes the proprietary ADR 0005); the repository is public.
  Real maintainer contacts in SECURITY.md/PRIVACY.md.
- `nasim.text_fa`: Persian ↔ ASCII digit conversion (`to_persian_digits`,
  `to_english_digits` accepting Persian and Arabic-Indic digits), the
  single home for `normalize_fa` (moved from `nasim.cities`, which now
  re-exports it), and Persian formatters (`format_temperature_fa` with the
  Persian decimal mark and «منفی», `format_wind_fa`).
- `nasim.calendar_fa`: exact Jalali calendar with **zero dependencies** —
  a careful Python port of the jalaali algorithm (jalaali-js, MIT) including
  its truncating `div`/`mod` semantics; `JalaliDate` with Persian
  long/numeric formatting, `JalaliMonth` names, Saturday-first
  `weekday_fa`, month lengths and leap detection. Verified against known
  Nowruz anchors, a 21-year daily roundtrip, and out-of-band against
  `jdatetime` (9,496 consecutive days + 300 leap years, zero disagreement).
- `nasim.aqi.advice`: `SensitiveGroup` (none/child/elderly/respiratory/
  heart) and `get_advice()` composing category guidance with group-specific
  actions for all 30 combinations — every output carries the
  not-medical-advice disclaimer. `AQICategory` now exposes `summary_fa`
  and `range_label_fa`.
- `nasim.decision`: `should_i()` for five everyday activities (outdoor
  exercise, picnic, laundry drying, window opening, car wash) with a
  three-level verdict (بله / با احتیاط / نه) and transparent Persian
  reasons; `what_to_wear()` clothing suggestions from apparent
  temperature, rain, wind and UV. Rain *now* is a hard no for outdoor
  activities; forecast rain, moderate heat/cold give caution; storms and
  extremes are hard blockers.

### Changed

- `nasim-core` version metadata 0.2.0, license metadata MIT.

## [0.1.0] - 2026-12-03

First milestone of Phase 1: the core foundation — cities, weather and air
quality over Open-Meteo.

### Added

- uv workspace monorepo (`packages/core` → `nasim-core`) with one-command
  setup (`uv sync`) and tests (`uv run pytest`).
- `nasim.cities`: `City` model, `CityRepository` with exact/prefix/substring/
  fuzzy search; Persian normalization (Arabic→Persian letters, ZWNJ, tatweel,
  diacritics, Persian digits). Dataset: 211 Iranian cities, all 31 provinces,
  coordinates/population from GeoNames (CC BY 4.0) via `tools/build_cities.py`.
- `nasim.weather`: `WeatherProvider` protocol, WMO-code `WeatherCondition`
  enum with Persian labels, `OpenMeteoWeatherProvider` (TTL cache, retries
  with backoff, days clamped 1–16, Pydantic-validated parsing).
- `nasim.aqi`: US-EPA `AQICategory` with Persian labels and EPA colors,
  `Pollutant` model with Persian labels, dominant-pollutant detection from
  per-pollutant sub-indices, `OpenMeteoAirQualityProvider` — always labeled
  as a model estimate.
- `nasim.cache`: `Cache` protocol + thread-safe `InMemoryCache` with TTL.
- `nasim.errors`: `NasimError` hierarchy carrying safe Persian
  `user_message_fa` for end users.
- `nasim.http`: shared httpx helper — timeouts, retries with exponential
  backoff on transient failures, no retry on 4xx.
- Test suite: 82 offline tests (recorded fixtures + `httpx.MockTransport`),
  97% coverage; live Open-Meteo checks opt-in behind the `integration` marker.
- CI (GitHub Actions): ruff check + format, mypy strict, pytest with
  coverage gate (≥85%), pip-audit (advisory).
- Docs: bilingual README (EN/FA), `docs/data-sources.md`, `docs/architecture.md`,
  five ADRs, `NOTICE.md`, `PRIVACY.md`, `SECURITY.md`, `LICENSE` (proprietary).

### Known limitations

- AQI values are model estimates, not ground-station readings (labeled as
  such in every output).
- The forecast fixture was built from the official OpenAPI spec because the
  development IP had exhausted Open-Meteo's daily quota; live verification
  is wired behind `pytest -m integration` (see docs/data-sources.md).
- Persian advice engine (`should_i`, `what_to_wear`), Jalali calendar,
  poetry/MCP and web layers are future milestones (see README roadmap).
- No hosting yet; repository stays private and proprietary.

[0.3.0]: https://github.com/Abolfazlrwm/Nasim/releases/tag/v0.3.0
[0.2.0]: https://github.com/Abolfazlrwm/Nasim/releases/tag/v0.2.0
[0.1.0]: https://github.com/Abolfazlrwm/Nasim/releases/tag/v0.1.0
