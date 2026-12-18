import assert from "node:assert/strict";
import test from "node:test";
import "../packages/api/src/nasim_api/frontend/companion/model.js";
const M = globalThis.NasimCompanion;
const cities = [{ id: 1, name_fa: "کیش", name_en: "Kish", province_fa: "هرمزگان", province_en: "Hormozgan", lat: 26.5, lon: 53.9 }];

test("offline search handles Arabic keyboard variants, English province and misses", () => {
  assert.deepEqual(M.search(cities, "كيش"), cities);
  assert.deepEqual(M.search(cities, "hormoz"), cities);
  assert.deepEqual(M.search(cities, "unknown"), []);
});
test("fixed upstream hosts receive city coordinates, never a device position", () => {
  assert.equal(M.endpoint("air", cities[0]).hostname, "air-quality-api.open-meteo.com");
  const u = M.endpoint("weather", cities[0]);
  assert.equal(u.searchParams.get("latitude"), "26.5");
  assert.equal(u.searchParams.get("forecast_days"), "3");
});
test("missing values never masquerade as a valid zero", () => {
  const time = "2026-01-01T07:00";
  assert.throws(() => M.parse("air", { current: { time, us_aqi: null } }));
  assert.equal(M.parse("air", { current: { time, us_aqi: 0 } }).aqi, 0);
  assert.throws(() => M.parse("weather", { current: { time, temperature_2m: null } }));
  const w = M.parse("weather", { current: { time, temperature_2m: -3 }, daily: {
    time: ["2026-01-02", "2026-01-03"], temperature_2m_min: [-5, null], temperature_2m_max: [1, 3],
  } });
  assert.equal(w.days.length, 1);
  assert.equal(w.days[0].min, -5);
});
test("AQI boundaries and cached data validity", () => {
  assert.equal(M.category(50), "پاک");
  assert.equal(M.category(151), "ناسالم");
  const entry = { at: 1000, value: { time: "2026-01-01T07:00", aqi: 0 } };
  assert.equal(M.cacheEntry("air", entry, 2000), entry);
  assert.equal(M.cacheEntry("air", entry, 0), null);
  assert.equal(M.cacheEntry("air", entry, entry.at + 7 * 86400000), null);
  assert.equal(M.cacheEntry("weather", entry, 2000), null);
});

test("malformed saved forecasts are ignored, not passed to the renderer", () => {
  const forecast = { time: "2026-01-01T07:00", temp: 0, days: [], walk: null };
  const cached = (value) => M.cacheEntry("weather", { at: 1000, value }, 1000);
  assert.equal(cached(forecast).value.temp, 0);
  for (const bad of [
    { temp: null }, { days: {} }, { days: [null] },
    { days: [{ date: "2026-02-30", min: 0, max: 5 }] }, { walk: { time: 17 } },
  ]) assert.equal(cached({ ...forecast, ...bad }), null);
  const parsed = M.parse("weather", {
    current: { time: forecast.time, temperature_2m: 0 },
    daily: { time: ["2026-99-01"], temperature_2m_min: [0], temperature_2m_max: [4] },
  });
  assert.deepEqual(parsed.days, []);
});
test("daily poem changes at Tehran midnight, not at UTC midnight", () => {
  const id = (iso) => M.todayPoem(495, new Date(iso));
  assert.equal(id("2026-01-05T20:29:00Z"), id("2026-01-05T12:00:00Z"));
  assert.equal(id("2026-01-05T20:30:00Z"), (id("2026-01-05T20:29:00Z") + 1) % 495);
});

test("walk planner skips past, dark, missing and rainy hours; accepts the first matching forecast", () => {
  const hourly = {
    time: ["2026-12-01T06:00", "2026-12-01T07:00", "2026-12-01T08:00", "2026-12-01T09:00", "2026-12-01T10:00"],
    temperature_2m: [16, 15, 17, 19, 21], is_day: [1, 0, 1, 1, 1],
    wind_speed_10m: [2, 2, null, 2, 20], precipitation_probability: [0, 0, 0, 80, 20],
  };
  assert.equal(M.walkWindow(hourly, "2026-12-01T06:15").time, "2026-12-01T10:00");
  assert.equal(M.walkWindow(hourly, "2026-12-01T10:15"), null);
  assert.equal(M.walkWindow(hourly, "2026-11-28T10:15"), null);
  assert.equal(M.walkWindow({}, "invalid"), null);
});

test("verse finder ranks complete lines first, retains source spelling and deduplicates a couplet", () => {
  const poems = [
    { id: 1, couplets: [["بر دلِ من", "دلم"], ["دل می‌رود", "یاد تو"]] },
    { id: 2, couplets: [["دِل", "دل"], ["بر دلم", "از دل"]] },
  ];
  const find = M.createVerseFinder(poems);
  assert.deepEqual(find(" دل ").map(({ poemId, verse, line }) => [poemId, verse, line]), [
    [2, 1, "دِل"], [1, 1, "دلم"], [1, 2, "دل می‌رود"], [2, 2, "بر دلم"],
  ]);
  assert.equal(find("مـي رود")[0].verse, 2);
  assert.deepEqual(find(" ِ ـ  "), []);
  assert.deepEqual(find("دل یاد"), []); // Do not join unrelated hemistichs.
});

test("public passage links round-trip without including local state", () => {
  const poems = [{ id: 5, couplets: [["دل", "یاد"], ["سحر", "دریا"]] }];
  for (const verse of [null, 1, 2]) {
    const link = new URL(M.passageLink(poems[0], verse));
    assert.equal(link.origin + link.pathname, "https://abolfazlrwm.github.io/Nasim/demo/companion/index.html");
    assert.equal(link.search, "");
    assert.deepEqual(M.readPassage(link.hash, poems), { kind: "passage", poem: poems[0], verse });
  }
  assert.deepEqual(M.readPassage("#q=shiraz", poems), { kind: "absent" });
  for (const hash of ["#verse=1", "#ghazal=1", "#ghazal=", "#ghazal=5&verse=0",
    "#ghazal=5&verse=3", "#ghazal=5&verse=01", "#ghazal=5&verse=1.5",
    "#ghazal=5&ghazal=5", "#ghazal=5&verse=2&verse=1"]) {
    assert.deepEqual(M.readPassage(hash, poems), { kind: "invalid" }, hash);
  }
  assert.throws(() => M.passageLink(poems[0], 3), RangeError);
});
