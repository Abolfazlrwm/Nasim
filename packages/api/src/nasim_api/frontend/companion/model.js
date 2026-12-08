"use strict";
(() => {
  const numeric = (x) => typeof x === "number" && Number.isFinite(x);
  const norm = (x) => String(x ?? "").normalize("NFKC").toLowerCase()
    .replace(/[يى]/g, "ی").replace(/ك/g, "ک").replace(/[\s\u200c-]+/g, "");
  const CACHE_LIFETIME = 7 * 86400000;
  function validDate(value) {
    if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
    const date = new Date(value + "T00:00:00Z");
    return Number.isFinite(date.getTime()) && date.toISOString().startsWith(value + "T");
  }
  function validMinute(value) {
    return typeof value === "string" && /^\d{4}-\d{2}-\d{2}T(?:[01]\d|2[0-3]):[0-5]\d$/.test(value)
      && validDate(value.slice(0, 10));
  }
  function validDay(row) {
    return validDate(row?.date) && numeric(row.min) && numeric(row.max);
  }
  function search(cities, query) {
    const term = norm(query);
    return cities.filter((c) => [c.name_fa, c.name_en, c.province_fa, c.province_en, c.alias, c.county_fa]
      .some((field) => norm(field).includes(term)));
  }
  function passageLink(poem, verse = null) {
    if (!Number.isSafeInteger(poem?.id) || poem.id < 1 || (verse !== null
        && !(Number.isSafeInteger(verse) && verse >= 1 && verse <= poem.couplets.length))) {
      throw new RangeError("invalid Hafez passage");
    }
    // Portable from a native WebView or private deployment; never reuse location.href.
    const base = "https://abolfazlrwm.github.io/Nasim/demo/companion/index.html";
    return `${base}#ghazal=${poem.id}${verse === null ? "" : `&verse=${verse}`}`;
  }
  function readPassage(hash, poems) {
    const params = new URLSearchParams(hash.replace(/^#/, ""));
    if (!params.has("ghazal") && !params.has("verse")) return { kind: "absent" };
    function numberAt(key) {
      const values = params.getAll(key);
      if (values.length !== 1 || !/^[1-9]\d{0,8}$/.test(values[0])) return null;
      return Number(values[0]);
    }
    const id = numberAt("ghazal");
    const poem = poems.find((entry) => entry.id === id);
    const verse = numberAt("verse");
    if (!poem || (params.has("verse") && (verse === null || verse > poem.couplets.length))) {
      return { kind: "invalid" };
    }
    return { kind: "passage", poem, verse };
  }
  function createVerseFinder(poems) {
    const fold = (value) => norm(value).replace(/[\u0640\u064b-\u065f\u0670]/g, "");
    const rows = poems.flatMap((poem) => poem.couplets.map((lines, i) => ({
      poemId: poem.id, verse: i + 1, lines, keys: lines.map(fold),
    })));
    return (query) => {
      const term = fold(query);
      if (!term) return [];
      const hits = [];
      for (const row of rows) {
        let score = 0;
        let best = 0;
        for (const [index, key] of row.keys.entries()) {
          const rank = key === term ? 3 : key.startsWith(term) ? 2 : key.includes(term) ? 1 : 0;
          if (rank > score) {
            score = rank;
            best = index;
          }
        }
        if (score) hits.push({ poemId: row.poemId, verse: row.verse, line: row.lines[best], score });
      }
      return hits.sort((a, b) => b.score - a.score || a.poemId - b.poemId || a.verse - b.verse);
    };
  }
  function endpoint(kind, city) {
    if (!numeric(city.lat) || !numeric(city.lon)) throw new Error("unlocated city");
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
      u.searchParams.set("hourly", "temperature_2m,precipitation_probability,wind_speed_10m,is_day");
    }
    return u;
  }
  // Compare the provider's Tehran wall-clock hours on a neutral timeline.
  // No device timezone or external AQI estimate enters this weather-only rule.
  function walkWindow(hourly, observedAt) {
    const wallTime = (iso) => validMinute(iso) ? Date.parse(iso + "Z") : NaN;
    if (!Array.isArray(hourly?.time)) return null;
    const start = wallTime(observedAt);
    for (let i = 0; i < hourly.time.length; i++) {
      const at = wallTime(hourly.time[i]);
      if (!(at >= start && at < start + 24 * 3600000)) continue;
      const temperature = hourly.temperature_2m?.[i];
      const wind = hourly.wind_speed_10m?.[i];
      const rain = hourly.precipitation_probability?.[i];
      if (hourly.is_day?.[i] === 1 && numeric(temperature) && temperature >= 10 && temperature <= 28
          && numeric(wind) && wind >= 0 && wind <= 20 && numeric(rain) && rain >= 0 && rain <= 20) {
        return { time: hourly.time[i], temperature, wind, rain };
      }
    }
    return null;
  }
  function parse(kind, raw) {
    const c = raw?.current;
    if (!validMinute(c?.time)) throw new Error("missing observation");
    if (kind === "air") {
      if (!numeric(c.us_aqi) || c.us_aqi < 0) throw new Error("missing AQI");
      return { time: c.time, aqi: Math.round(c.us_aqi) };
    }
    if (!numeric(c.temperature_2m)) throw new Error("missing temperature");
    const daily = raw.daily ?? {};
    const days = (Array.isArray(daily.time) ? daily.time : []).slice(0, 3).map((date, i) => ({
      date, min: daily.temperature_2m_min?.[i], max: daily.temperature_2m_max?.[i],
      rain: daily.precipitation_probability_max?.[i],
    })).filter(validDay);
    return { time: c.time, temp: c.temperature_2m, wind: c.wind_speed_10m, humidity: c.relative_humidity_2m, days, walk: walkWindow(raw.hourly, c.time) };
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
  function cacheEntry(kind, record, now = Date.now()) {
    if (!numeric(record?.at) || now < record.at || now - record.at >= CACHE_LIFETIME) return null;
    const value = record.value;
    if (!validMinute(value?.time)) return null;
    if (kind === "air") return numeric(value.aqi) && value.aqi >= 0 ? record : null;
    if (kind !== "weather" || !numeric(value.temp) || !Array.isArray(value.days)
        || value.days.length > 3 || !value.days.every(validDay)) return null;
    const walk = value.walk;
    if (walk != null && !(validMinute(walk.time) && numeric(walk.temperature)
        && numeric(walk.wind) && numeric(walk.rain))) return null;
    return record;
  }
  globalThis.NasimCompanion = { CACHE_LIFETIME, search, createVerseFinder, passageLink, readPassage, endpoint, parse, category, todayPoem, cacheEntry, numeric, walkWindow };
})();
