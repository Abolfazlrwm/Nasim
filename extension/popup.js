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

const fa = (v) =>
  String(v).replace(/[0-9.]/g, (c) => (c === "." ? "٫" : "۰۱۲۳۴۵۶۷۸۹"[Number(c)]));

/* --- testable surface --- */
const NasimExt = {
  wmoToFa: (code) => WMO_LABELS_FA[Number(code)] || "نامشخص",

  buildWttrUrl: (city) =>
    `https://wttr.in/${encodeURIComponent(city)}?format=j1`,

  buildApiUrl: (origin, city) =>
    `${origin.replace(/\/+$/, "")}/v1/weather/${encodeURIComponent(city)}`,

  /** Normalize the two source shapes into one view model. */
  pickCurrent: (cityName, data) => {
    if (data && data.current) {
      // NASIM API shape: { current: {temperature_c, weather_code, wind_kmh, humidity_pct}, daily: [...] }
      const c = data.current;
      const today = (data.daily && data.daily[0]) || null;
      return {
        city: cityName,
        tempC: c.temperature_c,
        label: WMO_LABELS_FA[Number(c.weather_code)] || "نامشخص",
        windKmh: c.wind_kmh,
        humidityPct: c.humidity_pct,
        minC: today ? today.temperature_min_c : null,
        maxC: today ? today.temperature_max_c : null,
        source: "nasim",
      };
    }
    if (data && data.current_condition && data.current_condition[0]) {
      // wttr.in j1 shape
      const c = data.current_condition[0];
      const today = (data.weather && data.weather[0]) || null;
      const wind = Number(c.windspeedKmph);
      return {
        city: cityName,
        tempC: Number(c.temp_C),
        label: WMO_LABELS_FA[Number(c.weatherCode)] || "نامشخص",
        windKmh: wind,
        humidityPct: Number(c.humidity),
        minC: today ? Number(today.mintempC) : null,
        maxC: today ? Number(today.maxtempC) : null,
        source: "wttr",
      };
    }
    return null;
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
    lines.push(`💨 باد ${fa(vm.windKmh)} km/h · 💧 رطوبت ${fa(vm.humidityPct)}٪`);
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
  const { city = "تهران", unit = "c", apiOrigin = "" } =
    (await chrome.storage.sync.get(["city", "unit", "apiOrigin"])) || {};
  let url;
  if (apiOrigin) {
    url = NasimExt.buildApiUrl(apiOrigin, city);
  } else {
    url = NasimExt.buildWttrUrl(city);
  }
  try {
    const response = await fetch(url);
    if (!response.ok) {
      renderError(`HTTP ${fa(response.status)} — منبع در دسترس نیست.`);
      return;
    }
    const vm = NasimExt.pickCurrent(city, await response.json());
    if (!vm) {
      renderError("پاسخ منبع قابل خواندن نبود.");
      return;
    }
    render(vm, unit);
  } catch (error) {
    renderError("دریافت نشد: " + error.message);
  }
}

// explicit export for the node contract tests (harmless in the popup)
globalThis.NasimExt = NasimExt;

// the wiring runs only where the chrome APIs exist
if (typeof chrome !== "undefined" && chrome.storage) {
  load();
}
