/* nasim digest subscription helpers (v1.6.0) — pure logic, no fetch.
 *
 * The weekly digest card in settings writes ONE row into the user's
 * own Supabase (`nasim_digest_subscriptions`): email + Persian weekday
 * (۰=شنبه … ۶=جمعه) + up to four cities. The network glue lives in
 * sync.js; this module only validates and maps errors, so
 * scripts/test_digest_ui.mjs pins it in plain node — same
 * IIFE/CJS duality idiom as sync.js/voice.js.
 */
(function (global) {
  "use strict";

  var MAX_CITIES = 4;
  var WEEKDAYS_FA = ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه"];

  function NasimDigestError(message_fa, code) {
    var error = new Error(message_fa);
    error.name = "NasimDigestError";
    error.message_fa = message_fa;
    error.code = code;
    return error;
  }

  /** Validate + trim the city list: ≤4, real coordinates, deduped by label. */
  function normalizeCities(raw) {
    if (!Array.isArray(raw)) throw NasimDigestError("لیست شهرها نامعتبر است.", "cities_type");
    var seen = {};
    var cities = [];
    for (var index = 0; index < raw.length; index += 1) {
      var city = raw[index];
      if (!city || typeof city.label !== "string" || !city.label.trim()) {
        throw NasimDigestError("هر شهر باید نام داشته باشد.", "city_label");
      }
      var latitude = Number(city.latitude);
      var longitude = Number(city.longitude);
      if (!isFinite(latitude) || latitude < -90 || latitude > 90 ||
          !isFinite(longitude) || longitude < -180 || longitude > 180) {
        throw NasimDigestError("مختصات «" + city.label.trim() + "» نامعتبر است.", "city_coords");
      }
      var label = city.label.trim();
      if (seen[label]) continue; // dedupe, keep first
      seen[label] = true;
      cities.push({ label: label, latitude: latitude, longitude: longitude });
    }
    if (cities.length === 0) {
      throw NasimDigestError("حداقل یک شهر لازم است.", "no_cities");
    }
    if (cities.length > MAX_CITIES) {
      var toFa = function (value) {
        return String(value).replace(/\d/g, function (digit) { return "۰۱۲۳۴۵۶۷۸۹"[Number(digit)]; });
      };
      throw NasimDigestError(
        "حداکثر " + toFa(MAX_CITIES) + " شهر پشتیبانی می‌شود؛ " + toFa(cities.length) + " شهر داده‌اید.",
        "too_many_cities",
      );
    }
    return cities;
  }

  /** The row as it lands in nasim_digest_subscriptions (user_id added by sync.js). */
  function buildRow(input) {
    if (!input || typeof input !== "object") {
      throw NasimDigestError("داده‌ی اشتراک نامعتبر است.", "row_type");
    }
    var email = String(input.email || "").trim();
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      throw NasimDigestError("ایمیل معتبر وارد کنید.", "email");
    }
    var weekday = Number(input.weekday);
    if (!Number.isInteger(weekday) || weekday < 0 || weekday > 6) {
      throw NasimDigestError("روز هفته باید بین شنبه و جمعه باشد.", "weekday");
    }
    return {
      email: email,
      digest_weekday: weekday,
      cities: normalizeCities(input.cities),
    };
  }

  /** Map any error to an honest Persian line for the status field. */
  function mapError(error) {
    if (error && error.name === "NasimDigestError") {
      return { message_fa: error.message_fa, code: error.code };
    }
    if (error && (error.code === "PGRST205" || /404|not found/i.test(String(error.message || "")))) {
      return {
        message_fa: "جدول nasim_digest_subscriptions در پروژه‌ی شما نیست — اس‌کیوال راهنمای «دیجست هفتگی» را اجرا کنید.",
        code: "table_missing",
      };
    }
    if (error && /RLS|permission|row-level/i.test(String(error.message || ""))) {
      return {
        message_fa: "دسترسی رد شد — سیاست RLS جدول را مطابق راهنما بسازید.",
        code: "rls",
      };
    }
    if (error instanceof TypeError) {
      return {
        message_fa: "اتصال به پروژه‌ی شما برقرار نشد — نشانی و کلید anon را بررسی کنید.",
        code: "network",
      };
    }
    return {
      message_fa: (error && error.message_fa) || "ذخیره‌ی اشتراک ناموفق بود: " + (error && error.message || "خطای ناشناخته"),
      code: (error && error.code) || "unknown",
    };
  }

  var NasimDigest = {
    MAX_CITIES: MAX_CITIES,
    WEEKDAYS_FA: WEEKDAYS_FA,
    NasimDigestError: NasimDigestError,
    normalizeCities: normalizeCities,
    buildRow: buildRow,
    mapError: mapError,
  };

  global.NasimDigest = NasimDigest;
  if (typeof module !== "undefined" && module.exports) module.exports = NasimDigest;
})(typeof window !== "undefined" ? window : globalThis);
