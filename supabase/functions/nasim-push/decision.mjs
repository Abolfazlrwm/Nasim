/* NASIM push brief decision logic — pure, dependency-free, and the
 * SINGLE SOURCE OF TRUTH for what a push notification says. Dual-runs
 * in Deno (Edge Function, ESM imports) and Node (contract tests).
 *
 * Vocabulary mirrors nasim-core on purpose: AQI category labels and
 * WMO weather-code labels are copied from
 * packages/core/src/nasim/aqi/categories.py and weather/models.py —
 * scripts/test_push_decision.mjs pins the match against printed core
 * output so the push and the app never disagree about "متوسط". */

/* ---------- US EPA AQI categories (mirrors aqi/categories.py) ---------- */

export const AQI_LABELS_FA = {
  good: "خوب",
  moderate: "متوسط",
  usg: "ناسالم برای گروه\u200cهای حساس",
  unhealthy: "ناسالم",
  very_unhealthy: "بسیار ناسالم",
  hazardous: "خطرناک",
};

export function aqiCategory(aqi) {
  const value = Number(aqi);
  if (!Number.isFinite(value) || value < 0) return null;
  if (value <= 50) return "good";
  if (value <= 100) return "moderate";
  if (value <= 150) return "usg";
  if (value <= 200) return "unhealthy";
  if (value <= 300) return "very_unhealthy";
  return "hazardous";
}

/* ---------- WMO weather codes (mirrors weather/models.py) ---------- */

const WMO_LABELS_FA = {
  0: "صاف",
  1: "عمدتاً صاف",
  2: "نیمه\u200cابری",
  3: "ابری",
  45: "مه",
  48: "مه",
  51: "نم\u200cنم باران",
  53: "نم\u200cنم باران",
  55: "نم\u200cنم باران",
  56: "نم\u200cنم باران یخ\u200cزده",
  57: "نم\u200cنم باران یخ\u200cزده",
  61: "بارانی",
  63: "بارانی",
  65: "بارانی",
  66: "باران یخ\u200cزده",
  67: "باران یخ\u200cزده",
  71: "برفی",
  73: "برفی",
  75: "برفی",
  77: "دانه\u200cهای برف",
  80: "رگبار باران",
  81: "رگبار باران",
  82: "رگبار باران",
  85: "رگبار برف",
  86: "رگبار برف",
  95: "رعد و برق",
  96: "رعد و برق همراه با تگرگ",
  99: "رعد و برق همراه با تگرگ",
};

export function wmoLabelFa(code) {
  return WMO_LABELS_FA[code] ?? "نامشخص";
}

/* ---------- scheduling ---------- */

/** Local hour (0-23) in a timezone; null on an unknown zone. */
export function localHour(date, timeZone) {
  try {
    const formatted = new Intl.DateTimeFormat("en-US", {
      timeZone,
      hour: "numeric",
      hourCycle: "h23", // force 0-23 — plain hour12:false can yield "24"
    }).format(date);
    const hour = Number(formatted);
    return Number.isFinite(hour) ? hour : null;
  } catch {
    return null;
  }
}

/** A subscription is due when the user's local hour equals notify_hour.
 * A row without an explicit timezone is NEVER due — the schema ships
 * 'Asia/Tehran' as NOT NULL default, and silently falling back to the
 * sender's own clock would make due-ness depend on the machine. */
export function isDue(subscription, date) {
  if (!subscription || !Number.isInteger(subscription.notify_hour)) return false;
  if (typeof subscription.timezone !== "string" || !subscription.timezone) return false;
  const hour = localHour(date, subscription.timezone);
  return hour !== null && hour === subscription.notify_hour;
}

/* ---------- the brief itself ---------- */

function toFa(value) {
  return String(value).replace(/\d/g, (digit) => "۰۱۲۳۴۵۶۷۸۹"[Number(digit)]);
}

const GROUPS = new Set(["none", "child", "elderly", "respiratory", "heart"]);
const LEGACY_GROUPS = { cardiac: "heart", children: "child" };

export function sensitiveGroup(value) {
  const group = LEGACY_GROUPS[value] || value;
  return GROUPS.has(group) ? group : "none";
}

function infoLine(data) {
  const category = aqiCategory(data.usAqi);
  if (!category) throw new Error("usAqi missing");
  return `${data.cityLabel}: ${wmoLabelFa(data.wmoCode)}، دمای ${toFa(Math.round(data.temp))}°، `
    + `شاخص هوا ${toFa(Math.round(data.usAqi))} (${AQI_LABELS_FA[category]})`;
}

function advisoryLines(data, prefs) {
  const lines = [];
  const category = aqiCategory(data.usAqi);
  const group = sensitiveGroup(prefs?.group);
  if (category === "hazardous" || category === "very_unhealthy") {
    lines.push("هوا ناسالم است؛ تا حد امکان بیرون نروید.");
  } else if (category === "unhealthy") {
    lines.push(group === "none"
      ? "هوا ناسالم است؛ زمان بیرون‌ماندن را کوتاه کنید."
      : "هوا ناسالم است؛ گروه حساس شما امروز بیرون نرود.");
  } else if (category === "usg") {
    lines.push(group === "none"
      ? "هوا برای گروه\u200cهای حساس ناسالم است."
      : "هوا برای گروه حساس شما ناسالم است؛ فعالیت بیرونی را کم کنید.");
  } else if (prefs?.alertThresholds?.aqi_min != null
    && data.usAqi >= prefs.alertThresholds.aqi_min) {
    lines.push(`هوا از آستانه\u200cی دلخواه شما (${toFa(prefs.alertThresholds.aqi_min)}) عبور کرده است.`);
  }

  const heatLimit = prefs?.alertThresholds?.heat_c;
  if ((heatLimit ?? 40) <= data.temp) {
    lines.push("گرمای شدید؛ آب کافی بنوشید و از تابش ساعات ۱۲ تا ۱۶ بپرهیزید.");
  }
  const windLimit = prefs?.alertThresholds?.wind_kmh;
  if ((windLimit ?? 50) <= data.wind) {
    lines.push("باد شدید؛ اشیای سبک را جمع کنید و احتیاط رانندگی کنید.");
  }
  return lines;
}

/**
 * Build the notification payload for ONE city.
 *
 * data  — normalized by the Edge Function from Open-Meteo:
 *         {cityLabel, temp, wind, wmoCode, usAqi}
 * prefs — the synced prefs: {group, alertThresholds:{heat_c, wind_kmh,
 *         aqi_min}|null} (uv_min is app-side, not push-relevant)
 * opts  — {test: boolean}
 *
 * Advisory rules mirror the alert engine's caution/danger tiers:
 * core defaults (heat 40 °C, wind 50 km/h, USG 101 for sensitive) apply
 * when the user has no custom threshold; a custom threshold replaces
 * the default for its tier. AQI wording escalates by category, capped
 * at two advisory lines so the notification stays readable.
 */
export function buildBrief(data, prefs, opts) {
  return {
    title: (opts?.test ? "نسیم (تست) — " : "نسیم — ") + data.cityLabel,
    body: [infoLine(data), ...advisoryLines(data, prefs)].slice(0, 3).join("\n"),
    tag: "nasim-brief",
    lang: "fa",
    dir: "rtl",
  };
}

/**
 * Build ONE notification for several cities (v1.2.0): one information
 * line per city, worst AQI first (ties keep input order), then the
 * advisories of the WORST city — the device gets a single digest, not
 * a notification storm. Cities beyond three are dropped; an empty list
 * throws. One city delegates exactly to buildBrief.
 */
export function buildMultiBrief(datas, prefs, opts) {
  if (!Array.isArray(datas) || datas.length === 0) {
    throw new Error("no cities to brief");
  }
  const sorted = [...datas].sort((a, b) => b.usAqi - a.usAqi);
  if (sorted.length === 1) return buildBrief(sorted[0], prefs, opts);

  const worst = sorted[0];
  const count = toFa(Math.min(sorted.length, 3));
  const body = [
    ...sorted.slice(0, 3).map(infoLine),
    ...advisoryLines(worst, prefs).slice(0, 2),
  ];
  return {
    title: (opts?.test ? "نسیم (تست) — بریف " : "نسیم — بریف ") + count + " شهر",
    body: body.join("\n"),
    tag: "nasim-brief",
    lang: "fa",
    dir: "rtl",
  };
}
