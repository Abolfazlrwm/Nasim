# نسیم · NASIM

[![CI](https://github.com/Abolfazlrwm/Nasim/actions/workflows/ci.yml/badge.svg)](https://github.com/Abolfazlrwm/Nasim/actions/workflows/ci.yml)
[![CodeQL](https://github.com/Abolfazlrwm/Nasim/actions/workflows/codeql.yml/badge.svg)](https://github.com/Abolfazlrwm/Nasim/actions/workflows/codeql.yml)
[![Docs](https://github.com/Abolfazlrwm/Nasim/actions/workflows/docs.yml/badge.svg)](https://abolfazlrwm.github.io/Nasim/)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/Abolfazlrwm/Nasim/badge)](https://scorecard.dev/viewer/?uri=github.com/Abolfazlrwm/Nasim)
[![OpenSSF Best Practices](https://www.bestpractices.dev/projects/17733/badge)](https://www.bestpractices.dev/projects/17733)
[![Release](https://img.shields.io/github/v/release/Abolfazlrwm/Nasim)](https://github.com/Abolfazlrwm/Nasim/releases/latest)
[![PyPI](https://img.shields.io/pypi/v/nasim-core?label=PyPI%20nasim-core)](https://pypi.org/project/nasim-core/)
[![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13%20%7C%203.14-3776ab)](CONTRIBUTING.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-0f766e)](LICENSE)

[اجرای نسیم در مرورگر](https://abolfazlrwm.github.io/Nasim/demo/companion/index.html) · [English](README.md) · [مستندات](https://abolfazlrwm.github.io/Nasim/) · [بستهٔ ارائه](docs/showcase.md) · [تاریخچهٔ تغییرات](CHANGELOG.md)

**همراه فارسی برای شناخت شهر، تصمیم روزانه و خواندن حافظ.** شهرت را پیدا کن، هوا و کیفیت هوا را کنار هم ببین یا نیت کن و یک بیت حافظ با برداشت کوتاه بخوان. فهرست شهرها و شعرها در نسخهٔ همراه آفلاین هستند. هوای تازه و پاسخ هوش مصنوعی به سرویس فعال نیاز دارند؛ نسیم عدد شهر همسایه را به جای دادهٔ گمشده نشان نمی‌دهد.

## از کجا شروع کنم؟

**فهرست شهرها با پوشش پیش‌بینی فرق دارد.** هر ۱٬۴۸۱ شهر قابل جست‌وجوست؛
۱٬۰۰۸ شهر مختصات مستند دارند. ۴۷۳ شهر دیگر را می‌توان یافت و نشان کرد، اما از نام شهر
نمی‌شود پیش‌بینی ساخت. عددهای هوا و کیفیت هوا [برآورد مدل](docs/data-sources.md) هستند،
نه گزارش مستقیم ایستگاه محلی.

| هدف | مسیر |
| --- | --- |
| امتحان کردن یا ارائه در جلسه | [مجموعهٔ پیش‌نمایش ۰۲](docs/showcase.md): دموی آفلاین، PDF فارسی چهاراسلایدی و شش فایل توزیع. [ساخت‌های مجموعه در GitHub](https://github.com/Abolfazlrwm/Nasim/actions/workflows/showcase.yml). |
| استفاده روی دستگاه | [راهنمای وب، اندروید، آیفون، ویندوز و افزونه](docs/companion.md). بسته‌ها برای ارزیابی‌اند، نه انتشار فروشگاهی؛ نسخهٔ دستگاه iOS به امضای تیم اپل نیاز دارد. |
| چت واقعی بدون کلید ابری | [اجرای مدل محلی با Ollama](docs/local-ai.md). بار اول وزن‌های مدل دانلود می‌شوند. اتصال به Gemini و OpenRouter هم از سمت سرور ممکن است. |
| اتصال یک نرم‌افزار دیگر | [API](docs/api.md)، [کلاینت پایتون](packages/client/README.md)، [کلاینت جاوااسکریپت](packages/client-js/README.md) یا [سرور MCP](docs/mcp.md). |

## چه چیزی داخل محصول است؟

- **شهرها:** ۱٬۴۸۱ شهرِ ثبت‌شده در دادهٔ تقسیمات **۱۴۰۴**، در ۳۱ استان. برای ۱٬۰۰۸ شهر مختصات مستند داریم؛ ۴۷۳ شهر دیگر را هم می‌توان جست‌وجو و نشان کرد. برای تشخیص شهرهای هم‌نام از `admin_id` استفاده کنید. مسیر قدیمی ۲۱۱ شهر برای سازگاری با برنامه‌های قبلی باقی مانده است.
- **هوا و کیفیت هوا:** پیش‌بینی و شاخص US AQI از Open-Meteo برآورد مدل‌اند، نه اندازه‌گیری ایستگاه محلی. برای استفادهٔ تجاری [منابع داده](docs/data-sources.md) و شرایط ارائه‌دهنده را بررسی کنید.
- **حافظ:** ۴۹۵ غزل آفلاین و ۴٬۱۹۲ بیت برای قرعهٔ فال. هر کارت شمارهٔ غزل و بیت و یک برداشت ادبی موضوعی دارد. فالِ ثابتِ روز با بذر اختیاری نیز جداگانه در دسترس است.
- **چت:** در صورت اتصال به مدل، پاسخ فارسی همراه با نام ارائه‌دهنده و سهمیه برمی‌گردد. فرستادن شهر اختیاری است. برای شهر بدون مختصات، نام شهر زمینهٔ گفت‌وگو است، نه عدد ساختگی هوا. `echo` پاسخ آزمایشی است، نه مدل هوش مصنوعی.

## اجرای محلی

برای کل مخزن به Python **3.11 یا جدیدتر** و [uv](https://docs.astral.sh/uv/) نیاز دارید:

```sh
git clone https://github.com/Abolfazlrwm/Nasim.git
cd Nasim
uv sync --locked
uv run --locked uvicorn nasim_api.app:app --host 127.0.0.1 --port 8000
```

[نسیم همراه](http://127.0.0.1:8000/companion/index.html) یا [مستندات تعاملی API](http://127.0.0.1:8000/docs) را باز کنید. سایت کامل روی ریشهٔ همین نشانی اجرا می‌شود. برای شهرها و حافظ نیازی به تنظیم کلید مدل نیست.

```python
from nasim_client import NasimClient

nasim = NasimClient("http://127.0.0.1:8000")
page = nasim.search_directory("شیراز", province="فارس", has_coordinates=True)
city = nasim.directory_city(page["cities"][0]["admin_id"])
card = nasim.draw_verse()
print(city["name_fa"], card["lines"], card["interpretation_fa"])
```

## بسته‌های پایتون

| بسته | کاربرد | نصب | PyPI |
| --- | --- | --- | --- |
| [`nasim-core`](packages/core/README.md) | کتابخانهٔ اصلی: شهرها و فهرست سراسری، هوا و کیفیت هوا، تقویم جلالی، حافظ | `pip install nasim-core` | [![PyPI](https://img.shields.io/pypi/v/nasim-core?label=)](https://pypi.org/project/nasim-core/) |
| [`nasim-api`](packages/api/README.md) | سرویس FastAPI همراه وب‌اپ، چت و داشبورد اپراتور | `pip install "nasim-api[bot]"` | [![PyPI](https://img.shields.io/pypi/v/nasim-api?label=)](https://pypi.org/project/nasim-api/) |
| [`nasim-mcp`](packages/mcp/README.md) | سرور MCP با ۱۸ ابزار برای دستیارهای هوش مصنوعی | `uvx nasim-mcp` | [![PyPI](https://img.shields.io/pypi/v/nasim-mcp?label=)](https://pypi.org/project/nasim-mcp/) |
| [`nasim-client`](packages/client/README.md) | کلاینت پایتونی تایپ‌شده و بدون وابستگی برای API | `pip install nasim-client` | [![PyPI](https://img.shields.io/pypi/v/nasim-client?label=)](https://pypi.org/project/nasim-client/) |
| [`nasim-tgbot`](packages/tgbot/README.md) | بات و مینی‌اپ سازگار با تلگرام که روی API سوار می‌شود | `pip install "nasim-api[bot]"` | [![PyPI](https://img.shields.io/pypi/v/nasim-tgbot?label=)](https://pypi.org/project/nasim-tgbot/) |

هر پنج بسته روی PyPI منتشر شده‌اند. هر انتشار یک بار در CI ساخته می‌شود، پیش از انتشار روی لینوکس و ویندوز در محیطی تمیز نصب و آزموده می‌شود و گواهی منشأ ساخت (SLSA) و فهرست اجزا (SBOM) دارد؛ جزئیات در [راهنمای انتشار](docs/releasing.md).

## توسعه و استقرار

[معماری](docs/architecture.md) · [راهنمای مشارکت](CONTRIBUTING.md) · [آیین‌نامه‌ی رفتاری](CODE_OF_CONDUCT.md) · [حاکمیت پروژه](GOVERNANCE.md) · [نقشه‌ی راه](ROADMAP.md) · [استقرار چندپردازه](docs/deploy-workers.md) · [حریم خصوصی](PRIVACY.md) · [گزارش امنیتی](SECURITY.md) · [پرونده‌ی تضمین امنیت](docs/security-assurance.md)

```sh
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest
```

آزمون‌های زندهٔ Open-Meteo از اجرای عادی pytest جدا هستند. CI همهٔ آزمون‌ها را روی Python 3.11 تا 3.14 و ویندوز اجرا می‌کند، قراردادهای جاوااسکریپت و Deno را بررسی می‌کند، تصویر نهایی کانتینر را اجرا می‌کند و بسته‌های ساخته‌شده را در محیطی تمیز نصب و آزمایش می‌کند. برای ساخت برنامه‌ها و آزمون مرورگر به [راهنمای همراه](docs/companion.md) مراجعه کنید.

**مجوز:** کد [MIT](LICENSE) است. داده‌ها و قلم‌ها مجوزهای خودشان را دارند، از جمله GPL-3.0 برای فهرست تقسیمات و CC BY 4.0 برای نقاط GeoNames. جزئیات در [اطلاعیه‌های انتساب](NOTICE.md) آمده است. تاریخچهٔ انتشارها در [تغییرات](CHANGELOG.md) است؛ شاخهٔ `main` می‌تواند از آخرین نسخهٔ منتشرشده جلوتر باشد.

نگهدارنده: ابوالفضل رنجبران — abolfazlranjbaran.dev@gmail.com · [تلگرام](https://t.me/Abolfazl_rwm)
