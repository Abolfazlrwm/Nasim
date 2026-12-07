"use strict";
(() => {
  const numeric = (x) => typeof x === "number" && Number.isFinite(x);
  const norm = (x) => String(x).normalize("NFKC").toLowerCase()
    .replace(/[يى]/g, "ی").replace(/ك/g, "ک").replace(/[\s\u200c-]+/g, "");
  function search(cities, query) {
    const term = norm(query);
    return cities.filter((c) => [c.name_fa, c.name_en, c.province_fa, c.province_en]
      .some((field) => norm(field).includes(term)));
  }
  function endpoint(kind, city) {
    const air = kind === "air";
    const u = new URL(air ? "https://air-quality-api.open-meteo.com/v1/air-quality"
      : "https://api.open-meteo.com/v1/forecast");
    u.searchParams.set("latitude", city.lat);
    u.searchParams.set("longitude", city.lon);
    u.searchParams.set("timezone", "Asia/Tehran");
    u.searchParams.set("current", air ? "us_aqi" : "temperature_2m,relative_humidity_2m,wind_speed_10m");
    if (!air) {
      u.searchParams.set("daily", "temperature_2m_max,temperature_2m_min,precipitation_probability_max");
      u.searchParams.set("forecast_days", "3");
    }
    return u;
  }
  function parse(kind, raw) {
    const c = raw?.current;
    if (!c || typeof c.time !== "string") throw new Error("missing observation");
    if (kind === "air") {
      if (!numeric(c.us_aqi) || c.us_aqi < 0) throw new Error("missing AQI");
      return { time: c.time, aqi: Math.round(c.us_aqi) };
    }
    if (!numeric(c.temperature_2m)) throw new Error("missing temperature");
    const daily = raw.daily ?? {};
    const days = (Array.isArray(daily.time) ? daily.time : []).slice(0, 3).map((date, i) => ({
      date, min: daily.temperature_2m_min?.[i], max: daily.temperature_2m_max?.[i],
      rain: daily.precipitation_probability_max?.[i],
    })).filter((day) => /^\d{4}-\d{2}-\d{2}$/.test(day.date) && numeric(day.min) && numeric(day.max));
    return { time: c.time, temp: c.temperature_2m, wind: c.wind_speed_10m, humidity: c.relative_humidity_2m, days };
  }
  function category(aqi) {
    if (!numeric(aqi)) return "نامشخص";
    const upper = [50, 100, 150, 200, 300, Infinity];
    return ["پاک", "متوسط", "ناسالم برای گروه‌های حساس", "ناسالم", "بسیار ناسالم", "خطرناک"]
      [upper.findIndex((n) => aqi <= n)];
  }
  function todayPoem(count, now = new Date()) {
    const parts = new Intl.DateTimeFormat("en-US", {timeZone:"Asia/Tehran", year:"numeric", month:"numeric", day:"numeric"}).formatToParts(now);
    const get = (type) => Number(parts.find((p) => p.type === type).value);
    return Math.floor(Date.UTC(get("year"), get("month") - 1, get("day")) / 86400000) % count;
  }
  function cacheEntry(record, now = Date.now()) {
    return record && numeric(record.at) && now >= record.at && now - record.at < 7 * 86400000
      && record.value && typeof record.value.time === "string" ? record : null;
  }
  globalThis.NasimCompanion = { search, endpoint, parse, category, todayPoem, cacheEntry, numeric };
})();
