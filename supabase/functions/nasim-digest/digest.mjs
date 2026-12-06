// NASIM weekly digest — pure scheduling + email composition (no I/O).
//
// The week is Persian-first: شنبه is day 0 … جمعه is day 6, computed in
// Tehran local time (UTC+3:30, no DST in Iran — the fixed offset IS the
// honest answer, a timezone library would add a dependency for nothing).
// The email is one Persian summary per subscriber: their cities, today's
// numbers, no fabrication — a missing AQI is stated, never guessed.

import { AQI_LABELS_FA, aqiCategory, wmoLabelFa } from "./openmeteo.mjs";

export const MAX_CITIES = 4;

function toFa(value) {
  return String(value).replace(/\d/g, (digit) => "۰۱۲۳۴۵۶۷۸۹"[Number(digit)]);
}

export const WEEKDAYS_FA = ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه"];

/** Tehran's weekday for an instant: 0 = شنبه … 6 = جمعه. */
export function tehranWeekday(date) {
  // fixed UTC+3:30 — Iran has had no DST since 2022
  const tehran = new Date(date.getTime() + 210 * 60 * 1000);
  // JS getDay(): Sunday=0 … Saturday=6 → Persian ordering
  return (tehran.getUTCDay() + 1) % 7;
}

/** Is this subscription's weekly digest due right now? */
export function isDigestDue(subscription, date) {
  if (!subscription || !Number.isInteger(subscription.digest_weekday)) return false;
  if (subscription.digest_weekday < 0 || subscription.digest_weekday > 6) return false;
  return tehranWeekday(date) === subscription.digest_weekday;
}

/** One Persian line per city: conditions, range, rain chance, AQI. */
export function digestRow(city) {
  const aqi = aqiCategory(city.usAqi);
  const aqiPart = aqi
    ? `شاخص هوا ${toFa(Math.round(city.usAqi))} (${AQI_LABELS_FA[aqi]})`
    : "شاخص هوا در دسترس نیست";
  const range = `بیشینه ${toFa(Math.round(city.tempMax))}° / کمینه ${toFa(Math.round(city.tempMin))}°`;
  const rain = city.precipProb === null ? "" : `، احتمال بارش ${toFa(city.precipProb)}٪`;
  return `${city.cityLabel}: ${wmoLabelFa(city.wmoCode)}، ${range}${rain}، ${aqiPart}`;
}

function escapeText(value) {
  return String(value).replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
}

function rowsHtml(datas) {
  return datas
    .map((city) => {
      const aqi = aqiCategory(city.usAqi);
      const aqiFa = aqi
        ? `${toFa(Math.round(city.usAqi))} — ${AQI_LABELS_FA[aqi]}`
        : "در دسترس نیست";
      return `<tr>` +
        `<td style="padding:6px 12px;border-bottom:1px solid #e2e8f0;">${escapeText(city.cityLabel)}</td>` +
        `<td style="padding:6px 12px;border-bottom:1px solid #e2e8f0;">${wmoLabelFa(city.wmoCode)}</td>` +
        `<td style="padding:6px 12px;border-bottom:1px solid #e2e8f0;direction:ltr;">` +
        `${toFa(Math.round(city.tempMin))}° … ${toFa(Math.round(city.tempMax))}°</td>` +
        `<td style="padding:6px 12px;border-bottom:1px solid #e2e8f0;">${aqiFa}</td>` +
        `</tr>`;
    })
    .join("");
}

/**
 * The weekly email for one subscriber. `test` flips the subject so a
 * test send is never mistaken for the real weekly mail.
 */
export function buildDigestEmail(datas, { test = false } = {}) {
  if (!Array.isArray(datas) || datas.length === 0) {
    throw new Error("no cities for the digest");
  }
  const cities = datas.slice(0, MAX_CITIES);
  const subject =
    (test ? "نسیم (تست) — " : "نسیم — ") +
    `دیجست هفتگی (${toFa(cities.length)} شهر)`;
  const text = cities.map(digestRow).join("\n");
  const html =
    `<!doctype html><html lang="fa" dir="rtl"><body style="font-family:Vazirmatn,Tahoma,sans-serif;background:#f4f6f8;padding:24px;">` +
    `<div style="max-width:36rem;margin:auto;background:#fff;border-radius:12px;padding:24px;">` +
    `<h2 style="margin:0 0 4px;">نسیم — دیجست هفتگی</h2>` +
    `<p style="color:#64748b;font-size:14px;margin:0 0 16px;">امروزِ شهرهای شما، از داده‌ی Open-Meteo — بدون پیش‌بینی از خودمان.</p>` +
    `<table style="width:100%;border-collapse:collapse;font-size:14px;">` +
    `<tr style="color:#64748b;text-align:right;">` +
    `<th style="padding:6px 12px;">شهر</th><th style="padding:6px 12px;">وضعیت</th>` +
    `<th style="padding:6px 12px;">دما</th><th style="padding:6px 12px;">شاخص هوا</th>` +
    `</tr>${rowsHtml(cities)}</table>` +
    `<p style="color:#94a3b8;font-size:12px;margin-top:16px;">این ایمیل از پروژه‌ی خودتان (Supabase) فرستاده شده؛ ` +
    `برای لغو، سطر خود را از جدول nasim_digest_subscriptions حذف کنید.</p>` +
    `</div></body></html>`;
  return { subject, html, text };
}
