/* NASIM (نسیم) PWA — vanilla JS, no build step.
 * Views: home, forecast, brief, fal, search, compare, settings.
 * Data comes from the same-origin /v1 API; when the network fails the
 * service-worker cache serves the last successful response and a
 * banner says so — stale data is never shown silently. */

"use strict";

/* ---------- tiny helpers ---------- */

const $ = (sel, root = document) => root.querySelector(sel);
const view = $("#view");
const banner = $("#banner");

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (key === "class") node.className = value;
    else if (key.startsWith("on") && typeof value === "function") {
      node.addEventListener(key.slice(2), value);
    } else if (key === "html") node.innerHTML = value;
    else node.setAttribute(key, value);
  }
  for (const child of children) {
    if (child == null) continue;
    node.append(child);
  }
  return node;
}

function faNumber(value) {
  return Number(value).toLocaleString("fa-IR", { maximumFractionDigits: 1 });
}

function debounce(fn, ms) {
  let timer;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), ms);
  };
}

/* ---------- settings (localStorage only — no accounts, no server
 * state; see PRIVACY.md) ---------- */

const STORE_KEY = "nasim.prefs.v1";

const defaults = {
  theme: "system", // system | dark | light (v1.10.0 — resolves per OS)
  unit: "c", // c | f (v1.10.0 — display only; the API always speaks °C)
  group: "none",
  favorites: [],
  lastCity: null,
  lastProvince: null,
  notify: false,
  notifyLast: null,
  alertThresholds: null, // null = server defaults; {heat_c, wind_kmh, uv_min, aqi_min}
};

let prefs;
try {
  prefs = { ...defaults, ...JSON.parse(localStorage.getItem(STORE_KEY) || "{}") };
} catch {
  prefs = { ...defaults };
}
// Older builds saved group values that the API rejects with HTTP 422.
NasimPrefs.normalizeGroup(prefs);

function savePrefs() {
  localStorage.setItem(STORE_KEY, JSON.stringify(prefs));
  scheduleCloudSync();
}

/* ---------- cloud sync (v1.0.0) — user-owned Supabase, plain fetch.
 * The NASIM API never sees an identity (ADR 0014): the browser talks
 * to the user's own project (URL + anon key entered in settings, RLS
 * guards every row). Device-only keys (theme, notifications) never
 * sync; everything else rides in the user's own database. ---------- */

const SYNCED_KEYS = ["group", "favorites", "alertThresholds", "lastCity", "lastProvince"];
let syncClient = null;
let syncTimer = null;
let syncState = { dirty: false, lastSync: null, error: null };

function loadSyncClient() {
  if (typeof NasimSync === "undefined") return null;
  const conn = NasimSync.loadConnection(localStorage);
  if (!conn) return null;
  try {
    return NasimSync.createSyncClient(conn);
  } catch {
    return null; // malformed stored connection — stay local-only
  }
}

function scheduleCloudSync() {
  if (!syncClient) return;
  clearTimeout(syncTimer);
  syncTimer = setTimeout(pushCloudPrefs, 3000); // debounced burst-save
}

async function pushCloudPrefs() {
  if (!syncClient) return;
  const payload = {};
  for (const key of SYNCED_KEYS) payload[key] = prefs[key];
  try {
    await syncClient.push(payload);
    syncState = { dirty: false, lastSync: new Date().toLocaleString("fa-IR"), error: null };
    await refreshSubscriptionCities().catch(() => {}); // keep the digest's cities fresh
  } catch (error) {
    if (error.code === "not_signed_in") return; // quiet — the card shows why
    syncState = { ...syncState, dirty: true, error: error.message_fa };
  }
}

async function pullCloudPrefs() {
  const remote = await syncClient.pull();
  if (!remote) {
    await pushCloudPrefs(); // fresh account: seed the cloud from this device
    return false;
  }
  let changed = false;
  for (const key of SYNCED_KEYS) {
    if (remote[key] !== undefined
      && JSON.stringify(remote[key]) !== JSON.stringify(prefs[key])) {
      prefs[key] = remote[key];
      changed = true;
    }
  }
  NasimPrefs.normalizeGroup(prefs);
  if (changed) {
    savePrefs(); // also schedules a push of the merged result
    applyTheme();
  }
  syncState = { dirty: false, lastSync: new Date().toLocaleString("fa-IR"), error: null };
  return changed;
}

function applyTheme() {
  const resolved = NasimPrefs.resolveTheme(prefs.theme, window.matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.dataset.theme = resolved;
  $("#theme-toggle").textContent = resolved === "dark" ? "☀️" : "🌙";
}

$("#theme-toggle").addEventListener("click", () => {
  prefs.theme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  savePrefs();
  applyTheme();
});

// system theme follows the OS while the user has not pinned one
window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => {
  if (prefs.theme === "system") applyTheme();
});

function fmtTemp(celsius) {
  return `${faNumber(NasimPrefs.formatTemp(celsius, prefs.unit))}°`;
}

/* ---------- API access ---------- */

class ApiError extends Error {
  constructor(body, status) {
    super(body?.message_fa || "خطای ناشناخته");
    this.body = body;
    this.status = status;
  }
}

function showBanner(text, isError = false) {
  banner.textContent = text;
  banner.classList.toggle("error", isError);
  banner.classList.remove("hidden");
}

function hideBanner() {
  banner.classList.add("hidden");
}

async function fetchJSON(path) {
  try {
    const resp = await fetch(path);
    if (!resp.ok) {
      const payload = await resp.json().catch(() => null);
      throw new ApiError(payload?.detail, resp.status);
    }
    if (resp.headers.get("X-Nasim-Data-Source") === "offline-cache") {
      showBanner("آفلاین — این آخرین داده‌ی ذخیره‌شده است و ممکن است قدیمی باشد");
    } else {
      hideBanner();
    }
    return await resp.json();
  } catch (error) {
    if (error instanceof ApiError) throw error;
    showBanner("اتصال به سرور برقرار نشد؛ بعداً دوباره تلاش کنید", true);
    throw error;
  }
}

async function postJSON(path, payload) {
  // like fetchJSON but for POST — chat is the only POST endpoint so far
  try {
    const resp = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const json = await resp.json().catch(() => null);
    if (!resp.ok) throw new ApiError(json?.detail, resp.status);
    return json;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    showBanner("اتصال به سرور برقرار نشد؛ بعداً دوباره تلاش کنید", true);
    throw error;
  }
}

async function streamChatSSE(payload, handlers) {
  // POST /v1/chat/stream — SSE: meta → delta… → error? → done (ADR 0018)
  const resp = await fetch("/v1/chat/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!resp.ok) {
    const json = await resp.json().catch(() => null);
    throw new ApiError(json?.detail, resp.status);
  }
  if (!resp.body) {
    // very old browsers: the caller falls back to the plain POST
    const noStream = new Error("stream-unsupported");
    noStream.streamUnsupported = true;
    throw noStream;
  }
  const reader = resp.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";
  let eventType = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let index;
    while ((index = buffer.indexOf("\n")) >= 0) {
      const line = buffer.slice(0, index).trim();
      buffer = buffer.slice(index + 1);
      if (line.startsWith("event:")) {
        eventType = line.slice(6).trim();
      } else if (line.startsWith("data:")) {
        let data = {};
        try {
          data = JSON.parse(line.slice(5).trim());
        } catch {
          data = {};
        }
        if (handlers[eventType]) handlers[eventType](data);
        eventType = "";
      }
    }
  }
}

function errorBox(error) {
  const lines = [error instanceof ApiError ? error.message : "خطای غیرمنتظره"];
  if (error instanceof ApiError && error.body?.errors) {
    for (const item of error.body.errors) {
      lines.push(`${item.field}: ${item.message_fa}`);
    }
  }
  return el("div", { class: "error-box" }, lines.join(" · "));
}

/* ---------- city picker (shared by several views) ---------- */

function cityPicker({ onPick, initial = prefs.lastCity }) {
  const input = el("input", {
    type: "search",
    placeholder: "نام شهر… (مثلاً تهران، مشهد، ارومیه)",
    value: initial || "",
    "aria-label": "جست‌وجوی شهر",
  });
  const box = el("div", { class: "results", role: "listbox" });

  const runSearch = debounce(async () => {
    const query = input.value.trim();
    if (query.length < 1) { box.replaceChildren(); return; }
    try {
      const cities = await fetchJSON(`/v1/cities?q=${encodeURIComponent(query)}&limit=6`);
      box.replaceChildren(
        ...cities.map((city) =>
          el(
            "button",
            { type: "button", onclick: () => { onPick(city); box.replaceChildren(); } },
            el("span", {}, city.name_fa),
            el("span", { class: "muted" }, `${city.province_fa} · ${faNumber(city.lat)}`),
          ),
        ),
      );
    } catch (error) {
      box.replaceChildren(errorBox(error));
    }
  }, 300);

  input.addEventListener("input", runSearch);
  const national = el("a", { href: "/companion/index.html", class:"hint" }, "جست‌وجو در فهرست سراسری ۱٬۴۸۱ شهر ←");
  input.addEventListener("input", () => {
    national.href = "/companion/index.html#q=" + encodeURIComponent(input.value.trim().slice(0, 80));
  });
  return el("div", { class: "card" }, el("label", {}, "شهر"), input, box, national);
}

function rememberCity(city) {
  prefs.lastCity = city.name_fa;
  prefs.lastProvince = city.province_fa;
  savePrefs();
}

/* ---------- condition icons ---------- */

function condIcon(value) {
  const map = {
    clear: "☀️", mainly_clear: "🌤", partly_cloudy: "⛅️",
    overcast: "☁️", fog: "🌫", drizzle: "🌦", rain: "🌧",
    freezing_rain: "🌧", snow: "❄️", rain_showers: "🌦",
    snow_showers: "🌨", thunderstorm: "⛈", thunderstorm_hail: "⛈",
  };
  return map[value?.value || value] || "🌡";
}

/* ---------- AQI helpers (honest labeling everywhere) ---------- */

function aqiBadge(air) {
  const category = air.category || {};
  const label = category.label_fa || "نامشخص";
  const color = category.color_hex || "#64748b";
  return el("span", { class: "badge", style: `background:${color}` },
    `AQI ${air.aqi_us == null ? "—" : faNumber(air.aqi_us)} — ${label}`);
}

/* ---------- views ---------- */

async function viewHome() {
  view.replaceChildren(el("div", { class: "card skeleton" }));
  const city = prefs.lastCity;
  if (!city) {
    view.replaceChildren(
      el("div", { class: "card" },
        el("h2", {}, "شهر خود را انتخاب کنید"),
        el("p", { class: "muted" }, "برای دیدن آب‌وهوا، کیفیت هوا و توصیه‌ها، ابتدا یک شهر را جست‌وجو و انتخاب کنید."),
        cityPicker({ onPick: (picked) => { rememberCity(picked); viewHome(); } }),
      ),
    );
    return;
  }
  await renderCityCards(city, prefs.lastProvince);
}

async function renderCityCards(name, province) {
  const params = new URLSearchParams({ province: province || "" });
  const [weather, advice, alerts] = await Promise.all([
    fetchJSON(`/v1/weather/${encodeURIComponent(name)}?days=7&${params}`),
    // Air quality is a separate source: its outage must not hide the weather.
    fetchJSON(`/v1/air-advice/${encodeURIComponent(name)}?group=${prefs.group}&${params}`)
      .catch(() => null),
    fetchJSON(`/v1/alerts/${encodeURIComponent(name)}?group=${prefs.group}&${params}&${alertQuery()}`)
      .catch(() => null), // older server without /v1/alerts — degrade quietly
  ]);
  const current = weather.current;
  const air = advice?.air_quality ?? null;
  const adviceText = advice?.advice ?? null;
  maybeNotify(name, alerts && alerts.alerts);

  const picker = cityPicker({
    initial: name,
    onPick: (picked) => { rememberCity(picked); renderCityCards(picked.name_fa, picked.province_fa); },
  });

  const weatherCard = el("div", { class: "card hero" },
    el("h2", {}, name),
    el("div", { class: "temp" }, fmtTemp(current.temperature_c)),
    el("div", { class: "cond" }, `${condIcon(current.condition)} ${current.condition.label_fa}`),
    el("div", { class: "meta" },
      `احساس‌شده ${fmtTemp(current.apparent_temperature_c)} · باد ${faNumber(current.wind_kmh)} km/h ·
       رطوبت ${faNumber(Math.round(current.humidity_pct))}٪ · ابر ${
         current.cloud_cover_pct == null ? "نامشخص" : `${faNumber(Math.round(current.cloud_cover_pct))}٪`}`),
  );

  const airCard = air && adviceText
    ? el("div", { class: "card" },
      el("h2", {}, "کیفیت هوا"),
      el("div", { class: "verdict-row" }, aqiBadge(air)),
      air.dominant_pollutant_fa ? el("p", { class: "muted" }, `آلاینده‌ی غالب: ${air.dominant_pollutant_fa}`) : null,
      el("p", { class: "hint" }, `${adviceText.title_fa} — ${adviceText.actions_fa.join(" · ")}`),
      el("p", { class: "hint" }, adviceText.disclaimer_fa))
    : el("div", { class: "card" },
      el("h2", {}, "کیفیت هوا"),
      el("p", { class: "muted" }, advice?.note_fa
        || "شاخص کیفیت هوا اکنون در دسترس نیست؛ عدد جایگزین نمایش داده نمی‌شود."));

  const wear = await fetchJSON(`/v1/decisions/what-to-wear/${encodeURIComponent(name)}?${params}`);
  const wearCard = el("div", { class: "card" },
    el("h2", {}, "چه بپوشیم؟"),
    el("ul", { class: "wear" }, ...wear.map((item) => el("li", {}, item))),
  );

  const decisionCard = el("div", { class: "card" },
    el("h2", {}, "آیا انجامش بدهم؟"),
    activitySelect(async (activity) => {
      const rec = await fetchJSON(
        `/v1/decisions/should-i/${encodeURIComponent(name)}?activity=${activity}&${params}`);
      decisionCard.querySelector("#decision-out")?.replaceWith(
        decisionOutput(decisionCard, rec),
      );
    }),
    el("div", { id: "decision-out" }),
    el("p", { class: "hint" }, "توصیه‌ها بر اساس هوای فعلی‌اند و توصیه‌ی پزشکی نیستند."),
  );

  const favBtn = el(
    "button",
    {
      type: "button",
      class: "secondary",
      onclick: () => {
        toggleFavorite(name);
        renderCityCards(name, province);
      },
    },
    prefs.favorites.includes(name) ? "حذف از علاقه‌مندی‌ها" : "افزودن به علاقه‌مندی‌ها",
  );

  view.replaceChildren(
    alertBanners(alerts),
    picker,
    el("div", { class: "grid" }, weatherCard, airCard),
    forecastCard(weather.daily),
    favBtn,
    el("div", { class: "grid" }, decisionCard, wearCard),
  );
}

/* ---------- forecast strip + SVG chart (v0.9.0) ---------- */

function faWeekday(isoDate) {
  // Persian weekday from the browser's own calendar data — no library.
  try {
    return new Intl.DateTimeFormat("fa-IR", { weekday: "short" }).format(new Date(`${isoDate}T12:00`));
  } catch {
    return "";
  }
}

function forecastCard(daily) {
  if (!daily || daily.length === 0) return null;
  const days = daily.slice(0, 7);
  return el("div", { class: "card" },
    el("h2", {}, "پیش‌بینی ۷ روز آینده"),
    temperatureChart(days),
    el("div", { class: "forecast-strip" },
      ...days.map((day) =>
        el("div", { class: "forecast-day" },
          el("div", { class: "fw" }, faWeekday(day.date)),
          el("div", { class: "fi" }, condIcon(day.condition)),
          el("div", { class: "ft" }, `${fmtTemp(day.temperature_max_c)} / ${fmtTemp(day.temperature_min_c)}`),
          day.precipitation_sum_mm > 0.4
            ? el("div", { class: "fp" }, `💧 ${faNumber(day.precipitation_sum_mm)}mm`)
            : el("div", { class: "fp muted" }, "—"),
        ),
      ),
    ),
    el("p", { class: "hint" }, "خط نارنجی بیشینه و خط خاکستری کمینه‌ی دمای هر روز است."),
  );
}

function temperatureChart(days) {
  const W = 330, H = 140, PAD = 24;
  const temps = days.flatMap((d) => [d.temperature_max_c, d.temperature_min_c]);
  const lo = Math.min(...temps) - 2;
  const hi = Math.max(...temps) + 2;
  const x = (i) => PAD + (i * (W - 2 * PAD)) / Math.max(days.length - 1, 1);
  const y = (t) => H - PAD - ((t - lo) / Math.max(hi - lo, 1)) * (H - 2 * PAD);
  const maxPts = days.map((d, i) => `${x(i)},${y(d.temperature_max_c)}`).join(" ");
  const minPts = days.map((d, i) => `${x(i)},${y(d.temperature_min_c)}`).join(" ");
  const areaPts = `${maxPts} ${[...days]
    .map((d, j) => `${x(days.length - 1 - j)},${y(d.temperature_min_c)}`)
    .join(" ")}`;
  const svgNS = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(svgNS, "svg");
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", "نمودار دمای بیشینه و کمینه‌ی هفت روز آینده");
  const mk = (tag, attrs) => {
    const node = document.createElementNS(svgNS, tag);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
    svg.append(node);
    return node;
  };
  mk("polygon", { points: areaPts, fill: "var(--warn)", opacity: 0.14 });
  mk("polyline", { points: minPts, fill: "none", stroke: "var(--muted)", "stroke-width": 2 });
  mk("polyline", { points: maxPts, fill: "none", stroke: "var(--warn)", "stroke-width": 2.5 });
  days.forEach((d, i) => {
    mk("circle", { cx: x(i), cy: y(d.temperature_max_c), r: 3, fill: "var(--warn)" });
    const maxLabel = mk("text", {
      x: x(i), y: y(d.temperature_max_c) - 8, "text-anchor": "middle", class: "chart-num",
    });
    maxLabel.textContent = faNumber(Math.round(d.temperature_max_c));
    const minLabel = mk("text", {
      x: x(i), y: y(d.temperature_min_c) + 15, "text-anchor": "middle", class: "chart-num chart-min",
    });
    minLabel.textContent = faNumber(Math.round(d.temperature_min_c));
  });
  return el("div", { class: "chart-wrap" }, svg);
}

/* ---------- alerts (v0.8.0; custom thresholds v0.9.0) ---------- */

function alertQuery() {
  // The user's saved thresholds as query params; empty string = defaults.
  const limits = prefs.alertThresholds;
  if (!limits) return "";
  const parts = [];
  for (const [key, value] of Object.entries(limits)) {
    if (value !== null && value !== undefined && value !== "") {
      parts.push(`${key}=${encodeURIComponent(value)}`);
    }
  }
  return parts.join("&");
}

function alertBanners(alertsResponse) {
  if (!alertsResponse || !alertsResponse.alerts || alertsResponse.alerts.length === 0) {
    return null; // no banner at all when calm — silence is honest
  }
  const note = alertsResponse.thresholds_custom
    ? "آستانه‌های شما اعمال شده؛ روی برآورد مدل. هشدار رسمی هواشناسی نیست."
    : "آستانه‌های عمومی روی برآورد مدل؛ هشدار رسمی هواشناسی نیست.";
  return el("section", { class: "alerts", "aria-label": "هشدارهای فعال" },
    ...alertsResponse.alerts.map((alert) =>
      el("div", { class: "alert-item", style: `border-inline-start:5px solid ${alert.severity.color_hex}` },
        el("div", { class: "alert-title", style: `color:${alert.severity.color_hex}` },
          `${alert.severity.label_fa} · ${alert.title_fa}`),
        el("div", {}, alert.message_fa),
      ),
    ),
    el("p", { class: "hint" }, note),
  );
}

function maybeNotify(city, alerts) {
  if (!prefs.notify || typeof Notification === "undefined"
    || Notification.permission !== "granted" || !alerts) {
    return;
  }
  const urgent = alerts.filter(
    (a) => a.severity.value === "warning" || a.severity.value === "danger",
  );
  if (urgent.length === 0) return;
  const today = new Date().toISOString().slice(0, 10);
  const stamp = `${city}|${today}`;
  if (prefs.notifyLast === stamp) return; // once per city per day
  prefs.notifyLast = stamp;
  savePrefs();
  const worst = urgent[0];
  try {
    new Notification(`نسیم — ${worst.title_fa} (${city})`, {
      body: worst.message_fa,
      tag: `nasim-${city}`,
    });
  } catch {
    /* some browsers block constructor outside service worker */
  }
}

function decisionOutput(card, rec) {
  const color = { yes: "var(--ok)", caution: "var(--warn)", no: "var(--danger)" }[rec.verdict.value] || "var(--muted)";
  return el("div", { id: "decision-out" },
    el("div", { class: "verdict-row" },
      el("span", { class: "big", style: `color:${color}` }, rec.verdict.label_fa),
      el("span", { class: "muted" }, rec.activity.label_fa),
    ),
    el("ul", { class: "reasons" }, ...rec.reasons_fa.map((r) => el("li", {}, r))),
  );
}

const ACTIVITIES = [
  ["outdoor_exercise", "ورزش در فضای باز"],
  ["picnic", "پیک‌نیک"],
  ["laundry_drying", "خشک کردن لباس"],
  ["window_opening", "باز کردن پنجره‌ها"],
  ["car_wash", "شست‌وشوی ماشین"],
];

function activitySelect(onRun) {
  const select = el("select", { "aria-label": "فعالیت" },
    ...ACTIVITIES.map(([value, label]) => el("option", { value }, label)));
  select.addEventListener("change", () => onRun(select.value).catch((e) => showBanner(e.message, true)));
  const btn = el("button", { type: "button", onclick: () => onRun(select.value).catch((e) => showBanner(e.message, true)) }, "بررسی");
  return el("div", { class: "row" }, select, btn);
}

function toggleFavorite(name) {
  const index = prefs.favorites.indexOf(name);
  if (index >= 0) prefs.favorites.splice(index, 1);
  else prefs.favorites.push(name);
  savePrefs();
}

async function viewForecast() {
  if (!prefs.lastCity) { viewHome(); return; }
  view.replaceChildren(el("div", { class: "card skeleton" }));
  const params = new URLSearchParams({ province: prefs.lastProvince || "" });
  const weather = await fetchJSON(
    `/v1/weather/${encodeURIComponent(prefs.lastCity)}?days=7&${params}`);
  view.replaceChildren(
    el("h2", { class: "page-title" }, `پیش‌بینی — ${weather.province_fa}`),
    forecastCard(weather.daily),
  );
}

async function viewBrief() {
  if (!prefs.lastCity) { viewHome(); return; }
  view.replaceChildren(el("div", { class: "card skeleton" }));
  const params = new URLSearchParams({ group: prefs.group, include_text: "true", province: prefs.lastProvince || "" });
  const body = await fetchJSON(`/v1/daily-brief/${encodeURIComponent(prefs.lastCity)}?${params}`);
  const brief = body.brief;
  view.replaceChildren(
    el("div", { class: "card" },
      el("h2", {}, `بریف صبحگاهی — ${brief.city.name_fa}`),
      el("p", { class: "muted" }, `${brief.weekday_fa} ${brief.date_fa}`),
      el("pre", { style: "white-space:pre-wrap;font:inherit;margin:0" }, body.text_fa || ""),
      el("p", { class: "hint" }, "این کارت هر روز با همان تاریخ، دقیقاً همان است — تصادفی نیست."),
    ),
  );
}

async function viewFal() {
  const out = el("div", { "aria-live": "polite" });
  const prompt = el("p", {}, "نیتت را در دل نگه دار؛ نیازی به نوشتن نام یا نیت نیست.");
  const button = el("button", { type: "button" }, "نیت کردم؛ فال بگیر");
  let previous = null;
  let shown = false;
  button.addEventListener("click", async () => {
    if (shown) {
      out.replaceChildren(); prompt.hidden = false; shown = false;
      button.textContent = "نیت کردم؛ فال بگیر";
      return;
    }
    button.disabled = true;
    try {
      const fal = await postJSON("/v1/poetry/draw", { previous });
      previous = fal.card_id; shown = true; prompt.hidden = true;
      out.replaceChildren(el("h3", {}, `غزل ${faNumber(fal.poem_id)} · بیت ${faNumber(fal.verse_number)}`),
        ...fal.lines.map((line) => el("p", { class:"verse" }, line)),
        el("strong", {}, `برداشت نسیم · ${fal.theme_fa}`), el("p", {}, fal.interpretation_fa));
      button.textContent = "نیت تازه";
    } catch (error) { out.replaceChildren(errorBox(error)); }
    finally { button.disabled = false; }
  });
  const daily = el("details", {});
  const seed = el("input", { type:"text", maxlength:"60", "aria-label":"بذر اختیاری فال روز", placeholder:"بذر اختیاری" });
  const dayOut = el("div", { "aria-live":"polite" });
  const today = el("button", { type:"button" }, "خواندن فال روز");
  today.onclick = async () => {
    today.disabled = true;
    try {
      const fal = await fetchJSON(`/v1/poetry/fal?seed=${encodeURIComponent(seed.value.trim())}`);
      dayOut.replaceChildren(el("p", { class:"verse" }, fal.matla_fa), el("p", {}, fal.interpretation_fa));
    } catch (error) { dayOut.replaceChildren(errorBox(error)); }
    finally { today.disabled = false; }
  };
  daily.append(el("summary", {}, "فال ثابت روز، با بذر اختیاری"), seed, today, dayOut);
  view.replaceChildren(el("section", { class:"card" }, el("h2", {}, "فال حافظ · نیت کن"), prompt, button, out,
    el("p", {class:"hint"}, "برداشت ادبی برای تأمل است، نه پیش‌بینی آینده."), daily));
}

async function viewSearch() {
  const input = el("input", { type: "search", placeholder: "مثلاً: الا یا ایها الساقی", "aria-label": "جست‌وجوی متن شعر" });
  const box = el("div");
  const run = debounce(async () => {
    const query = input.value.trim();
    if (query.length < 2) { box.replaceChildren(); return; }
    box.replaceChildren(el("div", { class: "card skeleton" }));
    try {
      const hits = await fetchJSON(`/v1/poetry/search?q=${encodeURIComponent(query)}&limit=5`);
      box.replaceChildren(
        ...hits.map((hit) => {
          const card = el("div", { class: "card" },
            el("div", { class: "verse" }, hit.hemistich),
            el("p", { class: "verse-note" },
              `غزل ${faNumber(hit.poem.id)} · بیت ${faNumber(hit.couplet_index + 1)}`),
            el("button", { type: "button", class: "secondary" }, "نمایش کل غزل"),
          );
          card.querySelector("button").addEventListener("click", () => showGhazal(hit.poem.id, card));
          return card;
        }),
      );
    } catch (error) {
      box.replaceChildren(errorBox(error));
    }
  }, 350);
  input.addEventListener("input", run);
  view.replaceChildren(
    el("div", { class: "card" },
      el("h2", {}, "جست‌وجو در دیوان حافظ"),
      el("p", { class: "muted" }, "۴٬۱۹۲ بیت، با تحمل املایی و رسم‌الخط‌های مختلف."),
      input,
    ),
    box,
  );
}

async function showGhazal(number, anchor) {
  anchor.replaceChildren(el("div", { class: "card skeleton" }));
  try {
    const poem = await fetchJSON(`/v1/poetry/ghazals/${number}`);
    anchor.replaceChildren(
      el("div", { class: "card" },
        el("h2", {}, `غزل ${faNumber(poem.id)}`),
        ...poem.couplets.map((couplet, index) =>
          index === 0
            ? el("div", { class: "verse" }, couplet)
            : el("div", { class: "verse", style: "opacity:.85" }, couplet),
        ),
        el("button", { type: "button", class: "secondary" }, "بستن"),
      ),
    );
    anchor.querySelector("button").addEventListener("click", () => viewSearch());
  } catch (error) {
    anchor.replaceChildren(errorBox(error));
  }
}

async function viewCompare() {
  const cityA = el("input", { type: "text", placeholder: "شهر اول", value: prefs.favorites[0] || "تهران" });
  const cityB = el("input", { type: "text", placeholder: "شهر دوم", value: "شیراز" });
  const out = el("div");
  const run = async () => {
    out.replaceChildren(el("div", { class: "card skeleton" }));
    try {
      const result = await fetchJSON(
        `/v1/decisions/compare?a=${encodeURIComponent(cityA.value.trim())}&b=${encodeURIComponent(cityB.value.trim())}&activity=outdoor_exercise`);
      const row = (title, value) => el("tr", {},
        el("td", {}, title), el("td", {}, String(value)));
      out.replaceChildren(
        el("div", { class: "card" },
          el("h2", {}, `مقایسه‌ی ${result.city_a.city.name_fa} و ${result.city_b.city.name_fa}`),
          el("div", { class: "verdict-row" },
            el("span", { class: "big", style: "color:var(--ok)" }, result.better_city_fa),
            el("span", { class: "muted" }, `برای ${result.activity.label_fa}`),
          ),
          el("div", { class: "table-wrap" },
            el("table", {},
              el("tbody", {},
                row(
                  `اختلاف دما (${NasimPrefs.unitLabel(prefs.unit)})`,
                  faNumber(NasimPrefs.formatDelta(result.temperature_delta_c, prefs.unit)),
                ),
                row("اختلاف شاخص AQI", result.aqi_delta == null ? "در دسترس نیست" : faNumber(result.aqi_delta)),
              ),
            ),
          ),
          el("p", { class: "hint" }, "اختلاف‌ها از شهر اول تا شهر دوم‌اند؛ برآورد مدل Open-Meteo."),
        ),
      );
    } catch (error) {
      out.replaceChildren(errorBox(error));
    }
  };
  view.replaceChildren(
    el("div", { class: "card" },
      el("h2", {}, "مقایسه‌ی دو شهر"),
      el("div", { class: "row" }, cityA, cityB,
        el("button", { type: "button", onclick: run }, "مقایسه")),
    ),
    out,
  );
}

const GROUPS = [
  ["none", "عموم مردم"],
  ["respiratory", "بیماران تنفسی (مثل آسم)"],
  ["heart", "بیماران قلبی"],
  ["elderly", "سالمندان"],
  ["child", "کودکان"],
];

function viewSettings() {
  const radios = el("div");
  for (const [value, label] of GROUPS) {
    const id = `group-${value}`;
    const radio = el("input", { type: "radio", name: "group", id });
    radio.checked = prefs.group === value;
    radio.addEventListener("change", () => {
      prefs.group = value;
      delete prefs.groupNotice;
      savePrefs();
    });
    radios.append(el("div", { class: "row" }, radio, el("label", { for: id }, label)));
  }
  const installBtn = el("button", { type: "button", class: "secondary hidden" }, "نصب نسیم روی دستگاه");
  let deferredPrompt = null;
  window.addEventListener("beforeinstallprompt", (event) => {
    event.preventDefault();
    deferredPrompt = event;
    installBtn.classList.remove("hidden");
  });
  installBtn.addEventListener("click", async () => {
    if (!deferredPrompt) return;
    deferredPrompt.prompt();
    await deferredPrompt.userChoice;
    deferredPrompt = null;
    installBtn.classList.add("hidden");
  });
  const favs = el("div");
  if (prefs.favorites.length === 0) favs.append(el("p", { class: "muted" }, "هنوز شهری به علاقه‌مندی‌ها اضافه نشده است."));
  for (const name of prefs.favorites) {
    favs.append(el("div", { class: "row" },
      el("span", {}, name),
      el("button", { type: "button", class: "secondary", onclick: () => { toggleFavorite(name); viewSettings(); } }, "حذف"),
    ));
  }
  view.replaceChildren(
    displayCard(),
    el("div", { class: "card" },
      el("h2", {}, "گروه حساس (برای توصیه‌ی کیفیت هوا)"),
      prefs.groupNotice
        ? el("p", { class: "error-box" },
          "گروهی که قبلاً انتخاب شده بود در توصیه‌های نسیم تعریف نشده است و به «عموم مردم» برگشت. "
          + "اگر شرایط ویژه‌ای دارید، با پزشک مشورت کنید یا یکی از گروه‌های زیر را انتخاب کنید.")
        : null,
      radios,
      el("p", { class: "hint" }, "ذخیره‌ی تنظیمات فقط روی همین دستگاه است (localStorage) — هیچ حسابی لازم نیست و چیزی به سرور فرستاده نمی‌شود."),
    ),
    el("div", { class: "card" }, el("h2", {}, "علاقه‌مندی‌ها"), favs),
    thresholdsCard(),
    accountCard(),
    pushCard(),
    digestCard(),
    notificationCard(),
    el("div", { class: "card" }, el("h2", {}, "نصب"), installBtn),
    el("div", { class: "card" }, el("h2", {}, "درباره"), el("div", { id: "about" }, "…")),
  );
  fetchJSON("/about").then((card) => {
    const about = $("#about");
    about.replaceChildren(
      el("p", {}, `${card["نام"]} — نسخه ${card["نسخه"]}`),
      el("p", { class: "muted" }, card["توضیح"]),
    );
  }).catch(() => {});
}

const THEME_CHOICES = [
  ["system", "سیستم"],
  ["dark", "تیره"],
  ["light", "روشن"],
];

function displayCard() {
  const card = el("div", { class: "card" }, el("h2", {}, "نمایش و واحدها"));

  const themeButtons = el("div", { class: "row", role: "radiogroup", "aria-label": "تم" });
  for (const [value, label] of THEME_CHOICES) {
    const button = el("button", {
      type: "button",
      class: prefs.theme === value ? "secondary active" : "secondary",
      onclick: () => { prefs.theme = value; savePrefs(); applyTheme(); viewSettings(); },
    }, label);
    themeButtons.append(button);
  }

  const unitButtons = el("div", { class: "row", role: "radiogroup", "aria-label": "واحد دما" });
  for (const [value, label] of [["c", "سلسیوس (°C)"], ["f", "فارنهایت (°F)"]]) {
    const button = el("button", {
      type: "button",
      class: prefs.unit === value ? "secondary active" : "secondary",
      onclick: () => { prefs.unit = value; savePrefs(); viewSettings(); },
    }, label);
    unitButtons.append(button);
  }

  card.append(
    el("p", { class: "hint" }, "تم: سیستم یعنی همان حالت دستگاه؛ دکمه‌ی 🌙 بالای صفحه هم می‌چرخاند."),
    themeButtons,
    el("p", { class: "hint" }, "واحد فقط نمایش است — API همیشه سلسیوس می‌گوید و آستانه‌های هشدار با °C می‌مانند."),
    unitButtons,
  );
  return card;
}

const THRESHOLD_FIELDS = [
  ["heat_c", "گرما (دمای احساسی، °C)", 30, 55, 40],
  ["wind_kmh", "باد (km/h)", 20, 120, 50],
  ["uv_min", "اشعه‌ی UV", 5, 14, 8],
  ["aqi_min", "هوای ناسالم (AQI)", 50, 300, 151],
];

function thresholdsCard() {
  const card = el("div", { class: "card" }, el("h2", {}, "آستانه‌های هشدار شما"));
  const inputs = {};
  const current = prefs.alertThresholds || {};
  const rows = el("div", { class: "thresholds" });
  for (const [key, label, min, max, fallback] of THRESHOLD_FIELDS) {
    const input = el("input", {
      type: "number",
      min,
      max,
      inputmode: "numeric",
      "aria-label": label,
    });
    input.value = current[key] ?? fallback;
    input.addEventListener("change", () => {
      const value = input.value === "" ? null : Number(input.value);
      if (value !== null && (value < min || value > max)) {
        input.classList.add("invalid");
        return;
      }
      input.classList.remove("invalid");
      inputs[key] = value;
      applyThresholds();
    });
    inputs[key] = current[key] ?? fallback;
    rows.append(
      el("label", { class: "threshold-row" },
        el("span", {}, label), input,
      ),
    );
  }
  const status = el("p", { class: "hint" }, "");
  const applyThresholds = () => {
    prefs.alertThresholds = Object.fromEntries(
      THRESHOLD_FIELDS.map(([key]) => [key, inputs[key]]),
    );
    savePrefs();
    status.textContent = "ذخیره شد — از دفعه‌ی بعد که خانه را باز می‌کنید اعمال می‌شود.";
  };
  const reset = el("button", { type: "button", class: "secondary" }, "بازگشت به پیش‌فرض‌ها");
  reset.addEventListener("click", () => {
    prefs.alertThresholds = null;
    savePrefs();
    viewSettings();
  });
  card.append(rows, reset, status);
  card.append(
    el("p", { class: "hint" },
      "این مقادیر فقط آستانه‌ی «هشدار» را جابه‌جا می‌کنند؛ سطح «خطر» شواهدمحور ثابت می‌ماند و دست‌کاری نمی‌شود."),
  );
  return card;
}

function accountCard() {
  const card = el("div", { class: "card" }, el("h2", {}, "حساب و همگام‌سازی"));
  const conn = typeof NasimSync !== "undefined"
    ? NasimSync.loadConnection(localStorage)
    : null;

  card.append(
    el("p", { class: "hint" },
      "داده‌های شما فقط در پروژه‌ی Supabase خودتان ذخیره می‌شوند و سرور نسیم هویت را نمی‌بیند؛ "
      + "راه‌اندازی: بخش «حساب و همگام‌سازی» در مستندات."),
  );

  if (!conn) {
    const urlInput = el("input", {
      type: "url",
      placeholder: "https://xxxx.supabase.co",
      dir: "ltr",
      "aria-label": "آدرس پروژه‌ی Supabase",
    });
    const keyInput = el("input", {
      type: "text",
      placeholder: "anon key (کلید عمومی — امن است)",
      dir: "ltr",
      "aria-label": "کلید عمومی anon",
    });
    const connect = el("button", { type: "button" }, "اتصال به پروژه");
    connect.addEventListener("click", () => {
      try {
        NasimSync.saveConnection(localStorage, urlInput.value, keyInput.value);
        syncClient = loadSyncClient();
        viewSettings();
      } catch (error) {
        card.append(errorBox(error));
      }
    });
    card.append(urlInput, keyInput, connect);
    return card;
  }

  if (!syncClient || !syncClient.currentEmail()) {
    const email = el("input", {
      type: "email",
      inputmode: "email",
      placeholder: "ایمیل",
      dir: "ltr",
      "aria-label": "ایمیل",
    });
    const password = el("input", {
      type: "password",
      placeholder: "گذرواژه (حداقل ۶ نویسه)",
      dir: "ltr",
      "aria-label": "گذرواژه",
    });
    const feedback = el("p", { class: "hint" }, "");
    const submit = async (action, label) => {
      feedback.textContent = "…";
      try {
        const result = await action(email.value.trim(), password.value);
        if (result && result.status === "confirm_email") {
          feedback.textContent = "ایمیل تأیید فرستاده شد — لینک را باز کنید و دوباره وارد شوید.";
          return;
        }
        await pullCloudPrefs().catch(() => {});
        viewSettings();
      } catch (error) {
        feedback.textContent = error.message_fa || "ورود ناموفق بود";
      }
    };
    const signin = el("button", { type: "button" }, "ورود");
    signin.addEventListener("click", () => submit(signInForSync, "ورود"));
    const signup = el("button", { type: "button", class: "secondary" }, "ساخت حساب");
    signup.addEventListener("click", () => submit(signUpForSync, "ساخت حساب"));
    const disconnect = el("button", { type: "button", class: "secondary" }, "قطع اتصال");
    disconnect.addEventListener("click", () => {
      NasimSync.clearConnection(localStorage);
      syncClient = null;
      viewSettings();
    });
    card.append(el("p", { class: "muted" }, `متصل به: ${conn.url}`), email, password, signin, signup, feedback, disconnect);
    return card;
  }

  const status = el("p", { class: "hint" }, "");
  const renderStatus = (note) => {
    status.textContent = (note ? note + " · " : "")
      + (syncState.lastSync ? `آخرین همگام‌سازی: ${syncState.lastSync}` : "")
      + (syncState.dirty ? " · تغییرات ارسال‌نشده دارید" : "")
      + (syncState.error ? ` · ${syncState.error}` : "");
  };
  const syncNow = el("button", { type: "button" }, "همگام‌سازی الان");
  syncNow.addEventListener("click", async () => {
    syncNow.disabled = true;
    try {
      const changed = await pullCloudPrefs();
      renderStatus(changed ? "از ابر به‌روز شد" : "همه‌چیز به‌روز بود");
    } catch (error) {
      renderStatus(error.message_fa || "همگام‌سازی نشد");
    }
    syncNow.disabled = false;
  });
  const exportBtn = el("button", { type: "button", class: "secondary" }, "دانلود داده‌های من");
  exportBtn.addEventListener("click", () => {
    const blob = new Blob([JSON.stringify(prefs, null, 2)], { type: "application/json" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = "nasim-data.json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  });
  const signout = el("button", { type: "button", class: "secondary" }, "خروج");
  signout.addEventListener("click", async () => {
    clearTimeout(syncTimer);
    await pushCloudPrefs().catch(() => {}); // flush before leaving
    await syncClient.signOut();
    viewSettings();
  });
  card.append(
    el("p", {}, `وارد شده: ${syncClient.currentEmail()}`),
    syncNow,
    exportBtn,
    signout,
    status,
  );
  renderStatus();
  return card;
}

async function signInForSync(email, password) {
  await syncClient.signIn(email, password);
}

async function signUpForSync(email, password) {
  return syncClient.signUp(email, password);
}

/* ---------- push subscriptions (v1.1.0) — the sender is the user's own
 * Edge Function (ADR 0015): the device only registers its browser push
 * subscription into the user's own Supabase project, with the city and
 * hour the brief should come for. ---------- */

const PUSH_VAPID_KEY = "nasim.push.vapid.pub";
const PUSH_SUB_KEY = "nasim.push.sub"; // {endpoint, p256dh, auth, cities, notify_hour}

function urlB64ToUint8Array(value) {
  const padding = "=".repeat((4 - (value.length % 4)) % 4);
  const base64 = (value + padding).replace(/-/g, "+").replace(/_/g, "/");
  const raw = atob(base64);
  return Uint8Array.from(raw, (char) => char.charCodeAt(0));
}

function storedPushSub() {
  try {
    return JSON.parse(localStorage.getItem(PUSH_SUB_KEY) || "null");
  } catch {
    return null;
  }
}

/* Multi-city brief (v1.2.0): the digest covers up to three cities —
 * the first three favorites (or the current city as fallback). One row
 * per (endpoint, city) in the user's project; the Edge Function groups
 * rows by endpoint and sends ONE notification, worst AQI first. */

async function subscriptionCityNames() {
  const names = [...new Set((prefs.favorites || []).slice(0, 3))];
  if (names.length === 0 && prefs.lastCity) names.push(prefs.lastCity);
  return names;
}

function lookupSubscriptionCity(name) {
  return fetchJSON("/v1/cities/" + encodeURIComponent(name));
}

async function rebuildSubscriptionRows(stored, notifyHour) {
  const names = await subscriptionCityNames();
  const cities = await Promise.all(names.map(lookupSubscriptionCity));
  const rows = cities.map((city) => ({
    endpoint: stored.endpoint, p256dh: stored.p256dh, auth: stored.auth,
    city_id: city.name_fa, city_label: city.name_fa,
    latitude: city.lat, longitude: city.lon, notify_hour: notifyHour, timezone: "Asia/Tehran",
  }));
  await syncClient.replaceSubscriptionCities(stored.endpoint, rows);
  const kept = rows.map((row) => row.city_id);
  localStorage.setItem(PUSH_SUB_KEY, JSON.stringify({
    ...stored,
    notify_hour: notifyHour,
    cities: kept,
  }));
  return kept;
}

async function refreshSubscriptionCities() {
  // Favorites changed since subscribing — rebuild the city rows so the
  // digest follows the user. Non-fatal by design (caller catches).
  const stored = storedPushSub();
  if (!stored) return;
  const names = await subscriptionCityNames();
  if (names.join("|") === (stored.cities || []).join("|")) return;
  await rebuildSubscriptionRows(stored, stored.notify_hour);
}

function pushCard() {
  const card = el("div", { class: "card" }, el("h2", {}, "اعلان فوری (push)"));
  if (!("serviceWorker" in navigator) || !("PushManager" in window)) {
    card.append(el("p", { class: "hint" }, "مرورگر شما push را پشتیبانی نمی‌کند؛ اعلان‌های درون‌برنامه‌ای فعال می‌مانند."));
    return card;
  }
  if (!syncClient || !syncClient.currentEmail()) {
    card.append(el("p", { class: "hint" },
      "برای push واقعی اول در «حساب و همگام‌سازی» وارد شوید: اشتراک در پروژه‌ی خودِ شما ذخیره می‌شود تا فرستنده‌ی مالِ خودتان آن را بفرستد."));
    return card;
  }

  const status = el("p", { class: "hint" }, "");
  const setNote = (text) => { status.textContent = text; };
  const stored = storedPushSub();

  const pubInput = el("input", {
    type: "text",
    placeholder: "کلید عمومی VAPID (خروجی generate_vapid_keys.mjs)",
    dir: "ltr",
    "aria-label": "کلید عمومی VAPID",
    value: localStorage.getItem(PUSH_VAPID_KEY) || "",
  });
  const hourSelect = el("select", { "aria-label": "ساعت بریف صبحگاهی" });
  for (const hour of [4, 5, 6, 7, 8, 9]) {
    const option = el("option", { value: String(hour) }, faNumber(hour) + " صبح");
    if (hour === (stored?.notify_hour ?? 6)) option.selected = true;
    hourSelect.append(option);
  }

  const subscribe = el("button", { type: "button" }, "فعال‌سازی push روی این دستگاه");
  subscribe.addEventListener("click", async () => {
    subscribe.disabled = true;
    try {
      const publicKey = pubInput.value.trim();
      if (!publicKey) { setNote("کلید عمومی VAPID را از راه‌اندازی کپی کنید."); return; }
      if (typeof Notification === "undefined") { setNote("مرورگر شما Notification ندارد."); return; }
      const permission = await Notification.requestPermission();
      if (permission !== "granted") { setNote("مجوز اعلان داده نشد."); return; }
      const registration = await navigator.serviceWorker.ready;
      const subscription = await registration.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: urlB64ToUint8Array(publicKey),
      });
      const json = subscription.toJSON();
      if (!json?.endpoint || !json?.keys?.p256dh) { setNote("اشتراک مرورگر ناقص بود."); return; }
      const hour = Number(hourSelect.value);
      localStorage.setItem(PUSH_VAPID_KEY, publicKey);
      const kept = await rebuildSubscriptionRows({
        endpoint: json.endpoint,
        p256dh: json.keys.p256dh,
        auth: json.keys.auth,
      }, hour);
      setNote(`اشتراک ثبت شد — بریف هر روز حدود ${faNumber(hour)}:۰۰ به وقت تهران برای: ${kept.join("، ")}.`);
      viewSettings();
    } catch (error) {
      setNote(error.message_fa || "ثبت اشتراک ناموفق بود: " + (error.message || ""));
    } finally {
      subscribe.disabled = false;
    }
  });

  const unsubscribe = el("button", { type: "button", class: "secondary" }, "لغو اشتراک push");
  unsubscribe.addEventListener("click", async () => {
    unsubscribe.disabled = true;
    try {
      const registration = await navigator.serviceWorker.ready;
      const existing = await registration.pushManager.getSubscription();
      if (existing) await existing.unsubscribe();
      const storedRow = storedPushSub();
      if (storedRow) await syncClient.deleteSubscription(storedRow.endpoint);
      localStorage.removeItem(PUSH_SUB_KEY);
      setNote("اشتراک لغو شد و ردیف آن از پروژه‌ی شما حذف شد.");
      viewSettings();
    } catch (error) {
      setNote(error.message_fa || "لغو اشتراک ناموفق بود");
    } finally {
      unsubscribe.disabled = false;
    }
  });

  card.append(
    el("p", { class: "hint" },
      "فرستنده، تابع Edge Function داخل پروژه‌ی خودِ شماست؛ پیام‌ها رمزنگاری‌شده‌اند و هیچ سروری جز پروژه‌ی شما محتوایشان را نمی‌بیند."),
    el("p", { class: "hint" },
      "بریف روزانه حداکثر ۳ شهر از علاقه‌مندی‌ها را در یک اعلان می‌آورد (بدون علاقه‌مندی: شهر فعلی)."),
    pubInput,
    hourSelect,
    subscribe,
    unsubscribe,
    status,
  );

  // surface the device's actual subscription state, honestly and async
  navigator.serviceWorker.ready
    .then((registration) => registration.pushManager.getSubscription())
    .then((subscription) => {
      if (subscription) {
        const cities = (stored?.cities || ["شهر فعلی"]).join("، ");
        setNote(`اشتراک این دستگاه فعال است (${cities} — ساعت ${faNumber(stored?.notify_hour ?? 6)}).`);
      } else {
        setNote("این دستگاه هنوز مشترک نشده است.");
      }
    })
    .catch(() => {});

  return card;
}

function digestCard() {
  // Weekly digest (v1.6.0): ONE row in the user's own Supabase —
  // email + Persian weekday + up to 4 cities (the favorites, resolved
  // via /cities like push does). Nothing touches the NASIM API.
  const card = el("div", { class: "card" }, el("h2", {}, "دیجست هفتگی ایمیلی"));
  if (!syncClient || !syncClient.currentEmail()) {
    card.append(el("p", { class: "hint" },
      "برای دیجست هفتگی اول در «حساب و همگام‌سازی» وارد شوید: اشتراک در پروژه‌ی خودِ شما ذخیره می‌شود و فرستنده‌ی ایمیلِ خودتان (Resend) آن را می‌فرستد — نسیم هیچ نقشی ندارد."));
    return card;
  }

  const status = el("p", { class: "hint" }, "");
  const setNote = (text) => { status.textContent = text; };

  const emailInput = el("input", {
    type: "email",
    readonly: "",
    placeholder: "ایمیل تأییدشده‌ی حساب",
    dir: "ltr",
    "aria-label": "ایمیل مقصد دیجست",
    value: syncClient.currentEmail() || "",
  });
  const weekdaySelect = el("select", { "aria-label": "روز هفته‌ی دیجست" });
  NasimDigest.WEEKDAYS_FA.forEach((label, value) => {
    const option = el("option", { value: String(value) }, label);
    weekdaySelect.append(option);
  });

  const save = el("button", { type: "button" }, "ذخیره‌ی اشتراک دیجست");
  save.addEventListener("click", async () => {
    save.disabled = true;
    try {
      const names = await subscriptionCityNames();
      if (names.length === 0) {
        setNote("اول حداقل یک شهر را به علاقه‌مندی‌ها اضافه کنید.");
        return;
      }
      const resolved = await Promise.all(names.slice(0, NasimDigest.MAX_CITIES).map(lookupSubscriptionCity));
      const cities = resolved.map((city) => ({ label: city.name_fa, latitude: city.lat, longitude: city.lon }));
      const row = NasimDigest.buildRow({
        email: emailInput.value,
        weekday: Number(weekdaySelect.value),
        cities,
      });
      await syncClient.saveDigestSubscription(row);
      const dayLabel = NasimDigest.WEEKDAYS_FA[row.digest_weekday];
      setNote(`اشتراک ذخیره شد — دیجست هر ${dayLabel} برای ${row.cities.length} شهر به این ایمیل می‌رود.`);
    } catch (error) {
      const mapped = NasimDigest.mapError(error);
      setNote(mapped.message_fa);
    } finally {
      save.disabled = false;
    }
  });

  const cancel = el("button", { type: "button", class: "secondary" }, "لغو اشتراک دیجست");
  cancel.addEventListener("click", async () => {
    cancel.disabled = true;
    try {
      await syncClient.deleteDigestSubscription();
      setNote("اشتراک دیجست لغو شد و ردیف آن از پروژه‌ی شما حذف شد.");
      emailInput.value = syncClient.currentEmail() || "";
      weekdaySelect.value = "0";
    } catch (error) {
      const mapped = NasimDigest.mapError(error);
      setNote(mapped.message_fa);
    } finally {
      cancel.disabled = false;
    }
  });

  const rowBox = el("div", { class: "chat-input" }, emailInput, weekdaySelect);
  const buttons = el("div", { class: "chat-input" }, save, cancel);
  card.append(rowBox, buttons, status);
  card.append(el("p", { class: "hint" },
    `شهرها همان علاقه‌مندی‌های شماست (تا ${NasimDigest.MAX_CITIES} شهر). «هفتگی» یعنی روزِ دلخواه شما؛ اگر آن روز کرون نخزد یا ایمیل رد شود، همان هفته نمی‌رسد — وعده‌ی دروغین نداریم.`));

  // prefill the existing subscription, honestly silent when absent
  syncClient.loadDigestSubscription().then((row) => {
    if (!row) return;
    if (Number.isInteger(row.digest_weekday)) weekdaySelect.value = String(row.digest_weekday);
    setNote(`اشتراک فعلی: روز ${NasimDigest.WEEKDAYS_FA[row.digest_weekday] ?? "؟"}، ${Array.isArray(row.cities) ? row.cities.length : 0} شهر.`);
  }).catch((error) => {
    setNote(NasimDigest.mapError(error).message_fa);
  });
  return card;
}

function notificationCard() {
  const card = el("div", { class: "card" }, el("h2", {}, "اعلان هشدارها"));
  if (typeof Notification === "undefined") {
    card.append(
      el("p", { class: "muted" }, "مرورگر شما اعلان را پشتیبانی نمی‌کند؛ هشدارها در صفحه‌ی خانه نمایش داده می‌شوند."),
    );
    return card;
  }
  const button = el("button", { type: "button" });
  const render = () => {
    if (Notification.permission === "granted" && prefs.notify) {
      button.textContent = "غیرفعال‌سازی اعلان‌ها";
      button.className = "secondary";
    } else {
      button.textContent = "فعال‌سازی اعلان‌ها";
      button.className = "";
    }
  };
  button.addEventListener("click", async () => {
    if (Notification.permission === "granted" && prefs.notify) {
      prefs.notify = false;
      savePrefs();
      render();
      return;
    }
    const permission = await Notification.requestPermission();
    if (permission === "granted") {
      prefs.notify = true;
      savePrefs();
      new Notification("نسیم", { body: "اعلان هشدارها فعال شد؛ فقط وقتی نسیم باز است می‌آید." });
    }
    render();
  });
  render();
  card.append(
    button,
    el("p", { class: "hint" },
      "برای هشدارهای «هشدار» و «خطر» یک اعلان در روز می‌آید. صادقانه: اعلان فقط وقتی نسیم باز است می‌آید — "
      + "push سمت سرور به حساب کاربری نیاز دارد که هنوز نداریم (v0.9)."),
  );
  return card;
}


/* ---------- «چت با نسیم» (v1.3.0) ---------- */

const CHAT_LOG_KEY = "nasim.chat.log"; // last turns, THIS DEVICE ONLY
const CHAT_MAX_TURNS = 6;

function storedChatLog() {
  try {
    const log = JSON.parse(localStorage.getItem(CHAT_LOG_KEY) || "[]");
    return Array.isArray(log) ? log.slice(-CHAT_MAX_TURNS) : [];
  } catch {
    return [];
  }
}

function viewChat() {
  view.replaceChildren(el("div", { class: "card" }, el("h2", {}, "چت با نسیم"), el("p", { class: "hint" }, "در حال آماده‌سازی…")));

  const log = storedChatLog();
  const list = el("div", { class: "chat-log", "aria-live": "polite" });
  const quota = el("span", { class: "hint" }, "۱۰ پیام در روز");
  const input = el("input", {
    type: "text",
    maxlength: "400",
    placeholder: "سؤال‌تان را بنویسید… (مثلاً فردا برای دوچرخه‌سواری مناسبه؟)",
    "aria-label": "پیام به نسیم",
  });
  const send = el("button", { type: "button", class: "secondary" }, "بفرست");
  const mic = el("button", {
    type: "button",
    class: "secondary",
    "aria-label": "ورودی صوتی",
    title: "ورودی صوتی (فارسی)",
  }, "🎙");
  const voice = NasimVoice.createVoiceInput();
  if (!voice.supported) {
    // honest fallback: this browser has no SpeechRecognition — no fake mic
    mic.remove();
  }
  const form = el("div", { class: "chat-input" }, input, mic, send);

  mic.addEventListener("click", () => {
    if (mic.dataset.listening) {
      voice.stop();
      return;
    }
    mic.dataset.listening = "1";
    mic.textContent = "■";
    mic.title = "پایان ضبط";
    input.placeholder = "گوش می‌دهم… صحبت کنید";
    voice.start({
      onPartial: (text) => {
        input.value = text;
      },
      onFinal: (text) => {
        input.value = text;
        input.placeholder = "متن آماده است؛ ویرایش کنید و بفرستید";
      },
      onEnd: () => {
        delete mic.dataset.listening;
        mic.textContent = "🎙";
        mic.title = "ورودی صوتی (فارسی)";
      },
      onError: () => {
        delete mic.dataset.listening;
        mic.textContent = "🎙";
        input.placeholder = "گفتار شنیده نشد — بنویسید یا دوباره امتحان کنید";
      },
    });
  });

  const bubble = (role, text) =>
    el("div", { class: role === "user" ? "chat-bubble user" : "chat-bubble nasim" }, text);

  const renderLog = () => {
    list.replaceChildren(
      ...(log.length === 0
        ? [el("p", { class: "hint" }, "سلام! درباره‌ی هوا، کیفیت هوا، تصمیم‌های روز یا حافظ بپرسید.")]
        : log.map((turn) => bubble(turn.role, turn.content))),
    );
  };

  const finish = (status) => { input.disabled = false; send.disabled = false; status.textContent = ""; };

  const submit = async () => {
    const message = input.value.trim();
    if (!message) return;
    input.disabled = true;
    send.disabled = true;
    log.push({ role: "user", content: message });
    list.append(bubble("user", message));
    input.value = "";
    const status = el("span", { class: "hint" }, "…");
    quota.replaceChildren(status);
    const payload = {
      message,
      city: prefs.lastCity || undefined,
      history: log.slice(0, -1).slice(-4),
    };
    // the nasim bubble is created up front so deltas have somewhere to land
    const bubbleEl = bubble("nasim", "");
    let streamedText = "";
    let metaInfo = null;
    try {
      await streamChatSSE(payload, {
        meta: (data) => {
          metaInfo = data;
          quota.textContent = `در حال پاسخ… (${data.provider}) — باقی‌مانده: ${faNumber(data.remaining_today)} از ۱۰`;
        },
        delta: (data) => {
          streamedText += data.text || "";
          bubbleEl.textContent = streamedText;
          list.append(bubbleEl);
          list.scrollTop = list.scrollHeight;
        },
        error: (data) => {
          bubbleEl.textContent = `${streamedText}\n⚠️ ${data.message_fa || "پاسخ نیمه‌کاره ماند."}`;
        },
        done: () => {},
      });
      log.push({ role: "assistant", content: streamedText });
      localStorage.setItem(CHAT_LOG_KEY, JSON.stringify(log.slice(-CHAT_MAX_TURNS)));
      if (metaInfo) {
        quota.textContent = `پیام‌های باقی‌مانده‌ی امروز: ${faNumber(metaInfo.remaining_today)} از ۱۰ (${metaInfo.provider})`;
      }
    } catch (error) {
      if (error && error.streamUnsupported) {
        // honest fallback: plain POST, whole answer at once
        try {
          const reply = await postJSON("/v1/chat", payload);
          log.push({ role: "assistant", content: reply.reply_fa });
          localStorage.setItem(CHAT_LOG_KEY, JSON.stringify(log.slice(-CHAT_MAX_TURNS)));
          list.append(bubble("nasim", reply.reply_fa));
          quota.textContent = `پیام‌های باقی‌مانده‌ی امروز: ${faNumber(reply.remaining_today)} از ۱۰ (${reply.provider})`;
        } catch (fallbackError) {
          showChatError(fallbackError, quota);
          log.pop();
        }
      } else {
        showChatError(error, quota);
        log.pop();
      }
    } finally {
      finish(status);
      if (!streamedText && bubbleEl.parentNode === list) list.removeChild(bubbleEl);
      list.scrollTop = list.scrollHeight;
    }
  };

  const showChatError = (error, quotaEl) => {
    const note = error instanceof ApiError ? error.message : "ارسال نشد؛ دوباره تلاش کنید.";
    if (error instanceof ApiError && error.body?.hint_fa) {
      quotaEl.textContent = `${error.message} — ${error.body.hint_fa}`;
    } else {
      quotaEl.textContent = note;
    }
  };

  send.addEventListener("click", submit);
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter") submit();
  });

  renderLog();
  view.replaceChildren(
    el("div", { class: "card" },
      el("h2", {}, "چت با نسیم"),
      el("p", { class: "hint" },
        "دستیار فارسی‌زبان آب‌وهوا، کیفیت هوا، تصمیم‌های روز و حافظ — با زمینه‌ی هوای واقعی همین سرویس و سهمیه‌ی ۱۰ پیام در روز."),
      el("p", { class: "hint" },
        "حریم خصوصی: پیام شما به سرویس هوش مصنوعی خارجیِ پیکربندی‌شده ارسال می‌شود؛ گفت‌وگو فقط روی همین دستگاه نگه داشته می‌شود و در سرور ذخیره نمی‌شود."),
      quota,
      list,
      form,
    ),
  );
  list.scrollTop = list.scrollHeight;
}

/* ---------- router ---------- */

// A Map, not an object literal: the hash is user input, and "#constructor"
// or "#__proto__" must not resolve to an Object prototype member.
const ROUTES = new Map([
  ["/", viewHome],
  ["/forecast", viewForecast],
  ["/brief", viewBrief],
  ["/fal", viewFal],
  ["/search", viewSearch],
  ["/compare", viewCompare],
  ["/chat", viewChat],
  ["/settings", viewSettings],
]);

function render() {
  const path = location.hash.slice(1) || "/";
  const handler = ROUTES.get(path) ?? viewHome;
  for (const link of $("#nav").querySelectorAll("a")) {
    link.classList.toggle("active", link.getAttribute("href") === `#${path}`);
  }
  handler().catch((error) => {
    view.replaceChildren(
      el("div", { class: "card" }, el("h2", {}, "خطا"), errorBox(error)),
    );
  });
}

window.addEventListener("hashchange", render);

/* ---------- service worker ---------- */

if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/sw.js").catch(() => {});
}

fetchJSON("/about").then((card) => { $("#ver").textContent = `نسخه ${card["نسخه"]}`; }).catch(() => {});

applyTheme();

/* Cloud sync boots silently: restore the session, pull remote prefs;
 * any failure keeps the app fully usable offline. */
syncClient = loadSyncClient();
if (syncClient) {
  syncClient
    .restore()
    .then((session) => {
      if (!session) return null;
      return pullCloudPrefs().then((changed) => {
        if (changed) render(); // remote overrode local — repaint the view
      });
    })
    .catch(() => {});
}

render();
