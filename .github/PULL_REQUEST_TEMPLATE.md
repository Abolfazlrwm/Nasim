# چک‌لیست PR — NASIM

## چه چیزی تغییر کرده و چرا؟

<!-- یک پاراگراف: هدف، انگیزه و رفتار تازه -->

## نوع تغییر

- [ ] قابلیت تازه (feat)
- [ ] رفع اشکال (fix)
- [ ] مستندات (docs)
- [ ] بازآرایی بدون تغییر رفتار (refactor)
- [ ] زیرساخت/CI
- [ ] تغییر شکستن‌دهنده (breaking) — توضیح دهید

## پذیرش طراحی NASIM

- [ ] فارسی‌محور: توضیح‌ها/پیام‌ها/برچسب‌های تازه فارسی‌اند
- [ ] برچسب صداقت برای هر خروجی داده (مثلاً «برآورد مدل، نه ایستگاه زمینی»)
- [ ] حریم خصوصی: هیچ داده‌ی کاربری جدید جمع نمی‌شود (PRIVACY.md)
- [ ] تغییرهای API در ADR مستند شده‌اند (docs/decisions/)

## دروازه‌های کیفیت (همه باید سبز باشند — CI همین‌ها را اجرا می‌کند)

- [ ] `uv run pytest --cov=nasim --cov=nasim_mcp --cov=nasim_api --cov=nasim_client --cov=nasim_tgbot --cov-branch --cov-fail-under=85`
- [ ] `uv run mypy` (strict)
- [ ] `uv run ruff check . && uv run ruff format --check .`
- [ ] `python -m unittest discover -s scripts/packaging_tests`
- [ ] `uv run --group docs mkdocs build --strict`
- [ ] تست تازه برای هر رفتار تازه و تست بازگشت (regression) برای هر رفع اشکال؛ تست‌ها آفلاین‌اند
- [ ] اگر محتوای یک بسته‌ی پایتون تغییر کرده، نسخه‌اش پیش از انتشار بالا می‌رود (`scripts/check_published.py`)

## ارتباط

- شماره‌ی Issue یا گفت‌وگوی مرتبط:
- اسکرین‌شات برای تغییرهای رابط کاربری (PWA):
