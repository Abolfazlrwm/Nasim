# دیجست هفتگی ایمیلی (v1.5.0) — راه‌اندازی در پروژه‌ی خودتان

هر هفته یک ایمیل فارسی: وضعیت امروزِ شهرهای انتخابی کاربر، مستقیم از
Open-Meteo — بدون پیش‌بینی از خودمان. تابع لبه (`nasim-digest`) درون
پروژه‌ی Supabase خود کاربر اجرا می‌شود (همان مرز اعتماد push، ADR 0015)؛
نسیم هیچ سرور ارسال ایمیلی ندارد و هیچ داده‌ای نمی‌بیند.

## چطور کار می‌کند

- جدول `nasim_digest_subscriptions` در پروژه‌ی شما: هر سطر یک ایمیل + روز هفته
  (شماره‌ی ۰ تا ۶، **شنبه=۰ … جمعه=۶**) + شهرها.
- کرون روزانه تابع را صدا می‌زند؛ تابع سطرهای «امروزِ‌شان» را می‌فرستد —
  پس «هفتگی» یعنی هر کاربر روز هفته‌ی دلخواهش را انتخاب می‌کند.
- هر شهر: پیش‌بینی روز Open-Meteo (بیشینه/کمینه، احتمال بارش، وضعیت) +
  شاخص AQI آمریکا؛ **اگر AQI در دسترس نباشد، ایمیل صادقانه می‌گوید
  «در دسترس نیست»** — عدد جعلی نداریم.
- ارسال با [Resend](https://resend.com) (کلید و فرستنده‌ی خودِ شما؛ رده‌ی
  رایگانشان برای سرویس شخصی کافی است). نسیم در این مسیر هیچ نقشی ندارد.
- خطا هرگز پنهان نمی‌شود: شهرِ خراب حذف می‌شود و بقیه می‌روند؛ بدون کلید
  Resend خلاصه‌ی پاسخ `no_api_key` می‌گوید.

## ۱. جدول و امنیت (SQL Editor)

```sql
create table if not exists nasim_digest_subscriptions (
  user_id uuid primary key references auth.users on delete cascade,
  email text not null,
  digest_weekday int not null check (digest_weekday between 0 and 6),
  cities jsonb not null default '[]', -- [{"label":"تهران","latitude":35.69,"longitude":51.42}]
  created_at timestamptz not null default now()
);

alter table nasim_digest_subscriptions enable row level security;

create policy "own rows only" on nasim_digest_subscriptions
  for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
```

کلاینت‌ها با anon key فقط سطر خودشان را می‌بینند؛ تابع با service role
درون پروژه‌ی خودتان می‌خواند (همان مرز اعتماد داشبورد Supabase).

## از نسخه‌ی ۱.۵.۰ می‌آیید؟

جدول در v1.6.0 به `nasim_digest_subscriptions` تغییر نام کرد (هم‌سویی با
قرارداد `nasim_*`):

```sql
ALTER TABLE digest_subscriptions RENAME TO nasim_digest_subscriptions;
```

و از همین نسخه، کارت **«دیجست هفتگی ایمیلی»** در تنظیمات PWA همین
جدول را پر می‌کند — ساخت جدول و سیاست امنیتی بالا همچنان لازم است. پس از آن
اتصال Supabase + ورود کافی است و ردیف در پروژه‌ی خودتان ذخیره می‌شود.

## ۲. کلیدها

```bash
supabase functions deploy nasim-digest
supabase secrets set RESEND_API_KEY=re_… \
                 RESEND_FROM="NASIM <nasim@yourdomain>" \
                 NASIM_DIGEST_CRON_SECRET=$(openssl rand -hex 24)
```

- دامنه‌ی فرستنده باید در Resend تأیید شده باشد.
- `RESEND_FROM` پیش‌فرض `onboarding@resend.dev` است — فقط برای تست.

## ۳. کرون هفتگی (pg_cron + pg_net)

تابع هر روز صدا زده می‌شود و خودش فیلتر روزِ هفته را اعمال می‌کند —
ساده و قطعی، بدون ذخیره‌ی «آخرین ارسال»:

```sql
create extension if not exists pg_cron;
create extension if not exists pg_net;

select cron.schedule(
  'nasim-digest-daily',
  '30 5 * * *',  -- ۰۹:۰۰ تهران (۵:۳۰ UTC)؛ زمان را خودتان انتخاب کنید
  $$
  select net.http_post(
    url     := 'https://<project-ref>.functions.supabase.co/nasim-digest',
    headers := jsonb_build_object(
      'Content-Type', 'application/json',
      'Authorization', 'Bearer <ANON_KEY>',
      'x-nasim-cron', '<NASIM_DIGEST_CRON_SECRET>'
    ),
    body    := '{}'::jsonb
  );
  $$
);
```

## ۴. تست فوری (بدون کرون)

```bash
curl -X POST "https://<project-ref>.functions.supabase.co/nasim-digest" \
  -H "Authorization: Bearer <JWT کاربرِ وارد‌شده>" \
  -H "Content-Type: application/json" \
  -d '{"test": true}'
```

ایمیل به همان کاربر می‌رسد (روز هفته نادیده گرفته می‌شود) و موضوعش
«نسیم (تست) — …» است تا با ارسال واقعی اشتباه نشود.

## صداقت و حریم خصوصی

- تنها داده‌ی ذخیره‌شده: ایمیل + شهرها + روز هفته، در دیتابیس خودتان.
- نسیم چیزی نمی‌بیند، چیزی ذخیره نمی‌کند؛ همه‌ی ترافیک از پروژه‌ی خودتان
  می‌گذرد (Open-Meteo + Resend).
- تحویلِ «حداقل یک‌بار» تضمین نمی‌شود: اگر کرون در آن روز نخزد یا Resend
  رد کند، آن هفته ایمیل نمی‌رسد — صادقانه مستند است، نه وعده‌ی دروغین.
- کل اجرا زیر `deno test tests/deno/test_digest.ts` با فیکِ کامل
  (Open-Meteo، Resend، Supabase، ساعت) اجرا می‌شود — ۱۳ تست.

مقصد ارسال، ایمیل **تأییدشده‌ی حساب** در Supabase Auth است، نه مقدار قابل ویرایش
ستون `email`. آزمون فوری فقط سطر `user_id` نشست را می‌خواند. کرون پیش از ارسال
مالک هر سطر را بررسی می‌کند؛ `recipient_not_verified` یعنی هیچ ایمیلی برای آن
سطر ارسال نشد. خطای خواندن اشتراک‌ها پاسخ 503 می‌دهد، نه گزارش موفق با صفر ارسال.
