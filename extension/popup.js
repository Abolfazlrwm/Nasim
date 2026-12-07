/* NASIM extension popup (v1.10.0) — the same Persian labels and the
 * same honesty line as the PWA, in a browser action.
 *
 * Data source (chosen in options, stored in chrome.storage.sync):
 *   default — wttr.in (Open-Meteo backed, no key) via j1 JSON;
 *   custom  — the user's own NASIM deployment (/v1/weather/{city}).
 *
 * The WMO→Persian table below is a faithful copy of nasim-core's
 * `_CONDITION_LABELS_FA` + `WMO_CONDITIONS` (MIT) so the extension
 * reads exactly like the app. */

"use strict";

/** Faithful copy of nasim-core weather/models.py (MIT). */
const WMO_LABELS_FA = {
  0: "صاف",
  1: "عمدتاً صاف",
  2: "نیمه‌ابری",
  3: "ابری",
  45: "مه",
  48: "مه",
  51: "نم‌نم باران",
  53: "نم‌نم باران",
  55: "نم‌نم باران",
  56: "نم‌نم باران یخ‌زده",
  57: "نم‌نم باران یخ‌زده",
  61: "بارانی",
  63: "بارانی",
  65: "بارانی",
  66: "باران یخ‌زده",
  67: "باران یخ‌زده",
  71: "برفی",
  73: "برفی",
  75: "برفی",
  77: "دانه‌های برف",
  80: "رگبار باران",
  81: "رگبار باران",
  82: "رگبار باران",
  85: "رگبار برف",
  86: "رگبار برف",
  95: "رعد و برق",
  96: "رعد و برق همراه با تگرگ",
  99: "رعد و برق همراه با تگرگ",
};

// wttr.in j1 uses World Weather Online codes, not WMO codes.
// https://www.worldweatheronline.com/weather-api/docs/weather-icons/
const WWO_LABELS_FA = {
  113: "صاف", 116: "نیمه‌ابری", 119: "ابری", 122: "تمام‌ابری", 143: "مه رقیق",
  176: "احتمال باران", 179: "احتمال برف", 182: "احتمال باران و برف", 185: "احتمال بارش یخ‌زده",
  200: "احتمال رعدوبرق", 227: "کولاک", 230: "کولاک شدید", 248: "مه", 260: "مه یخ‌زده",
  263: "نم‌نم باران", 266: "نم‌نم باران", 281: "نم‌نم یخ‌زده", 284: "نم‌نم یخ‌زده",
  293: "باران سبک", 296: "باران سبک", 299: "بارانی", 302: "بارانی", 305: "باران شدید", 308: "باران شدید",
  311: "باران یخ‌زده", 314: "باران یخ‌زده", 317: "باران و برف", 320: "باران و برف",
  323: "برفی", 326: "برفی", 329: "برفی", 332: "برفی", 335: "برف سنگین", 338: "برف سنگین",
  350: "دانه‌های یخ", 353: "رگبار باران", 356: "رگبار باران", 359: "رگبار شدید",
  362: "رگبار باران و برف", 365: "رگبار باران و برف", 368: "رگبار برف", 371: "رگبار برف",
  374: "رگبار یخ", 377: "رگبار یخ", 386: "رعدوبرق و باران", 389: "رعدوبرق و باران",
  392: "رعدوبرق و برف", 395: "رعدوبرق و برف",
};
function measurement(value) {
  if (typeof value !== "number" && (typeof value !== "string" || !value.trim())) return null;
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}

// Linear scan: /\/+$/ backtracks quadratically on long runs of slashes.
function stripTrailingSlashes(value) {
  let end = value.length;
  while (end > 0 && value[end - 1] === "/") end -= 1;
  return value.slice(0, end);
}

const fa = (v) =>
  String(v).replace(/[0-9.]/g, (c) => (c === "." ? "٫" : "۰۱۲۳۴۵۶۷۸۹"[Number(c)]));

/* --- testable surface --- */
const NasimExt = {
  wmoToFa: (code) => WMO_LABELS_FA[measurement(code)] || "نامشخص",

  buildWttrUrl: (city) =>
    `https://wttr.in/${encodeURIComponent(city)}?format=j1`,

  buildApiUrl: (origin, city) =>
    `${stripTrailingSlashes(origin)}/v1/weather/${encodeURIComponent(city)}`,

  /** Normalize the two source shapes into one view model. */
  pickCurrent: (cityName, data) => {
    if (data && data.current) {
      // NASIM API shape: { current: {temperature_c, weather_code, wind_kmh, humidity_pct}, daily: [...] }
      const c = data.current;
      if (measurement(c.temperature_c) === null) return null;
      const today = (data.daily && data.daily[0]) || null;
      return {
        city: cityName,
        tempC: measurement(c.temperature_c),
        label: WMO_LABELS_FA[measurement(c.weather_code)] || "نامشخص",
        windKmh: measurement(c.wind_kmh),
        humidityPct: measurement(c.humidity_pct),
        minC: measurement(today?.temperature_min_c),
        maxC: measurement(today?.temperature_max_c),
        source: "nasim",
      };
    }
    if (data && data.current_condition && data.current_condition[0]) {
      // wttr.in j1 shape
      const c = data.current_condition[0];
      if (measurement(c.temp_C) === null) return null;
      const today = (data.weather && data.weather[0]) || null;
      const wind = Number(c.windspeedKmph);
      return {
        city: cityName,
        tempC: measurement(c.temp_C),
        label: WWO_LABELS_FA[measurement(c.weatherCode)] || "نامشخص",
        windKmh: wind,
        humidityPct: measurement(c.humidity),
        minC: measurement(today?.mintempC),
        maxC: measurement(today?.maxtempC),
        source: "wttr",
      };
    }
    return null;
  },

  cachedFor: (stored, url, now = Date.now()) => {
    return stored?.url === url && Number.isFinite(stored.at) && now >= stored.at
      && now - stored.at < 24 * 3600000 && Number.isFinite(stored.vm?.tempC) ? stored : null;
  },

  renderText: (vm, unit) => {
    const toDisplay = (c) =>
      unit === "f" ? (c * 9) / 5 + 32 : c;
    const lines = [
      `🌡 ${fa(Math.round(toDisplay(vm.tempC)))}° — ${vm.label}`,
    ];
    if (vm.maxC !== null && vm.minC !== null) {
      lines.push(
        `📊 امروز: ${fa(Math.round(toDisplay(vm.minC)))}° تا ${fa(Math.round(toDisplay(vm.maxC)))}°`,
      );
    }
    lines.push(`💨 باد ${fa(vm.windKmh ?? "—")} km/h · 💧 رطوبت ${fa(vm.humidityPct ?? "—")}٪`);
    return lines.join("\n");
  },
};

/* --- wiring --- */
const $ = (id) => document.getElementById(id);

function render(vm, unit) {
  $("out").replaceChildren(
    Object.assign(document.createElement("div"), {
      className: "temp",
      textContent: `${fa(Math.round(unit === "f" ? (vm.tempC * 9) / 5 + 32 : vm.tempC))}°`,
    }),
    Object.assign(document.createElement("div"), {
      className: "cond",
      textContent: vm.label,
    }),
    Object.assign(document.createElement("div"), {
      className: "meta",
      textContent: NasimExt.renderText(vm, unit).split("\n").slice(1).join("\n"),
    }),
  );
}

function renderError(message) {
  $("out").replaceChildren(
    Object.assign(document.createElement("div"), { className: "warn", textContent: message }),
  );
}

async function load() {
  $("refresh").disabled = true;
  try {
    const { city = "تهران", unit = "c", apiOrigin = "" } = await chrome.storage.sync.get(["city", "unit", "apiOrigin"]);
    $("selectedCity").textContent = city;
    $("source").textContent = apiOrigin ? "منبع: سرویس نسیم شما" : "منبع: wttr.in";
    const url = apiOrigin ? NasimExt.buildApiUrl(apiOrigin, city) : NasimExt.buildWttrUrl(city);
    const stored = (await chrome.storage.local.get("lastWeather")).lastWeather;
    const cached = NasimExt.cachedFor(stored, url);
    if (cached) render(cached.vm, unit);
    $("status").textContent = cached ? "نمایش دادهٔ قبلی؛ در حال تازه‌سازی…" : "در حال دریافت…";
    try {
      const response = await fetch(url, { signal: AbortSignal.timeout(10000), credentials: "omit", redirect: "error" });
      if (!response.ok) throw new Error("upstream");
      const vm = NasimExt.pickCurrent(city, await response.json());
      if (!vm) throw new Error("invalid observation");
      const at = Date.now();
      render(vm, unit);
      $("status").textContent = `به‌روز شد · ${new Date(at).toLocaleTimeString("fa-IR", {hour:"2-digit",minute:"2-digit"})}`;
      await chrome.storage.local.set({ lastWeather: { url, vm, at } }).catch(() => {});
    } catch {
      if (!cached) renderError("منبع در دسترس نیست و داده‌ای برای این شهر ذخیره نشده است.");
      $("status").textContent = cached
        ? `دریافت نشد؛ آخرین دادهٔ ذخیره‌شده: ${new Date(cached.at).toLocaleString("fa-IR")}` : "دریافت ناموفق";
    }
  } catch {
    renderError("خواندن تنظیمات افزونه ممکن نشد.");
  } finally {
    $("refresh").disabled = false;
  }
}

// explicit export for the node contract tests (harmless in the popup)
globalThis.NasimExt = NasimExt;

// the wiring runs only where the chrome APIs exist
if (typeof chrome !== "undefined" && chrome.storage) {
  $("refresh").addEventListener("click", load);
  load();
}
