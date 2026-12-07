# nasim-client-js (نسیم — کلاینت JS)

نسخه‌ی جاوااسکریپتیِ [`nasim-client`](../client) پایتونی — بدون هیچ
وابستگی، فقط `fetch` استاندارد؛ برای Node ≥ 18 و مرورگرهای مدرن.
قراردادها با [`scripts/test_client_js.mjs`](../../scripts/test_client_js.mjs)
روی سوکت واقعی uvicorn پین شده‌اند.

```js
import { NasimClient, NasimApiError } from "./nasim-client.js";

const nasim = new NasimClient("http://localhost:8000");
const brief = await nasim.dailyBrief("تهران");
console.log(brief.brief.headline_fa);

// چت با نسیم — جریانی
try {
  for await (const event of nasim.chatStream("فردا باران می‌آید؟", { city: "تهران" })) {
    if (event.type === "delta") process.stdout.write(event.text);
  }
} catch (error) {
  if (error instanceof NasimApiError) console.log(error.status, error.messageFa);
}

// یا یک‌جا
const reply = await nasim.chat("هوای شیراز چطوره؟", { city: "شیراز" });
console.log(reply.reply_fa, reply.remaining_today);
```

سهمیه‌ی چت (۱۰ پیام در روز) سمت سرور اعمال می‌شود؛ جزئیات در
[docs/chat.md](../../docs/chat.md).

## فهرست ملی و قرعهٔ بیت

```js
const page = await nasim.searchDirectory("شیراز", { province: "فارس", hasCoordinates: true });
const city = await nasim.getDirectoryCity(page.cities[0].admin_id);
const first = await nasim.drawVerse();
const next = await nasim.drawVerse(first.card_id);
// فقط در صورت فعال بودن مدل روی سرور:
const answer = await nasim.chat("هوا چطور است؟", { directoryId: city.admin_id });
```

در آخرین صفحه `next_offset` برابر `null` است. اگر پس از پذیرش درخواست، جریان
پاسخ در دسترس نباشد، کلاینت به جای ارسال دوبارهٔ پیام خطا می‌دهد؛ یک اقدام
کاربر نباید به دو درخواست هزینه‌دار تبدیل شود.
