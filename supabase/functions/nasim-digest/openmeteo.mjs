// NASIM weekly digest — Open-Meteo daily fetcher (self-contained on
// purpose: `supabase functions deploy nasim-digest` bundles only this
// function's directory, so nasim-push's decision.mjs is NOT imported
// here even though a few labels mirror it — ADR 0019 documents the
// deliberate copy; push remains the source of truth for its own glue).
//
// Degrades honestly: the forecast is required (a failed city is
// skipped by the caller) but the AQI reading may be absent — the email
// then says «شاخص هوا در دسترس نیست» instead of inventing a number.

export const WMO_LABELS_FA = {
  0: "صاف",
  1: "عمدتاً صاف",
  2: "نیمه‌ابری",
  3: "ابری",
  45: "مه",
  48: "مه یخ‌زده",
  51: "نم‌نم سبک",
  53: "نم‌نم",
  55: "نم‌نم شدید",
  61: "باران سبک",
  63: "باران",
  65: "باران شدید",
  71: "برف سبک",
  73: "برف",
  75: "برف سنگین",
  80: "رگبار سبک",
  81: "رگبار",
  82: "رگبار شدید",
  95: "رعدوبرق",
  96: "رعدوبرق با تگرگ",
  99: "رعدوبرق شدید با تگرگ",
};

const FORECAST_URL = "https://api.open-meteo.com/v1/forecast";
const AIR_URL = "https://air-quality-api.open-meteo.com/v1/air-quality";

export function wmoLabelFa(code) {
  return WMO_LABELS_FA[code] ?? "نامشخص";
}

export function aqiCategory(aqi) {
  // Number(null) is 0 — guard BEFORE coercing, or a missing reading
  // would masquerade as "good" air. This is exactly why the tests run
  // the glue offline.
  if (aqi === null || aqi === undefined) return null;
  const value = Number(aqi);
  if (!Number.isFinite(value) || value < 0) return null;
  if (value <= 50) return "good";
  if (value <= 100) return "moderate";
  if (value <= 150) return "usg";
  if (value <= 200) return "unhealthy";
  if (value <= 300) return "very_unhealthy";
  return "hazardous";
}

export const AQI_LABELS_FA = {
  good: "سالم",
  moderate: "متوسط",
  usg: "ناسالم برای گروه‌های حساس",
  unhealthy: "ناسالم",
  very_unhealthy: "بسیار ناسالم",
  hazardous: "خطرناک",
};

/** One city's daily numbers, with an honest nullable AQI. */
export async function fetchCityDaily({ fetchImpl, lat, lon, cityLabel }) {
  const f = fetchImpl ?? fetch;
  const forecastUrl = `${FORECAST_URL}?latitude=${lat}&longitude=${lon}` +
    `&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code` +
    `&forecast_days=1&timezone=auto`;
  const forecastResp = await f(forecastUrl);
  if (!forecastResp.ok) {
    throw new Error(`forecast HTTP ${forecastResp.status} for ${cityLabel}`);
  }
  const forecast = await forecastResp.json();
  const daily = forecast?.daily ?? {};

  let usAqi = null;
  try {
    const airResp = await f(`${AIR_URL}?latitude=${lat}&longitude=${lon}&current=us_aqi&timezone=auto`);
    if (airResp.ok) {
      const air = await airResp.json();
      const value = air?.current?.us_aqi;
      usAqi = Number.isFinite(value) ? value : null;
    }
  } catch {
    usAqi = null; // honest absence, not a fake number
  }

  return {
    cityLabel,
    tempMax: daily.temperature_2m_max?.[0],
    tempMin: daily.temperature_2m_min?.[0],
    precipProb: daily.precipitation_probability_max?.[0] ?? null,
    wmoCode: daily.weather_code?.[0],
    usAqi,
  };
}
