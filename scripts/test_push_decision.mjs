/* Contract tests for the NASIM push decision module (plain node):
 *   node scripts/test_push_decision.mjs
 * The AQI category boundaries + Persian labels and the WMO code labels
 * asserted here were PRINTED from nasim-core (categories.py /
 * weather/models.py) in the same commit — the push and the app must
 * never disagree about a category or a sky condition. */

import assert from "node:assert/strict";

const decision = await import("../supabase/functions/nasim-push/decision.mjs");
const { aqiCategory, wmoLabelFa, localHour, isDue, buildBrief, buildMultiBrief, AQI_LABELS_FA } = decision;

async function test(name, fn) {
  try {
    await fn();
    console.log(`  ✓ ${name}`);
  } catch (error) {
    console.error(`  ✗ ${name}`);
    throw error;
  }
}

// ---- AQI categories: boundaries + labels printed from nasim-core ----
await test("aqi category boundaries match core", () => {
  const cases = [
    [0, "good"], [50, "good"], [51, "moderate"], [100, "moderate"],
    [101, "usg"], [150, "usg"], [151, "unhealthy"], [200, "unhealthy"],
    [201, "very_unhealthy"], [300, "very_unhealthy"], [301, "hazardous"],
    [450, "hazardous"],
  ];
  for (const [value, expected] of cases) assert.equal(aqiCategory(value), expected, String(value));
  assert.equal(aqiCategory(-1), null);
  assert.equal(aqiCategory("داده"), null);
});

await test("AQI labels match core (incl. ZWNJ)", () => {
  // printed from nasim_core AQICategory.label_fa
  assert.equal(AQI_LABELS_FA.good, "خوب");
  assert.equal(AQI_LABELS_FA.moderate, "متوسط");
  assert.equal(AQI_LABELS_FA.usg, "ناسالم برای گروه\u200cهای حساس");
  assert.equal(AQI_LABELS_FA.unhealthy, "ناسالم");
  assert.equal(AQI_LABELS_FA.very_unhealthy, "بسیار ناسالم");
  assert.equal(AQI_LABELS_FA.hazardous, "خطرناک");
});

// ---- WMO labels: printed from nasim_core WMO_CONDITIONS ----
await test("WMO labels match core (incl. ZWNJ)", () => {
  assert.equal(wmoLabelFa(0), "صاف");
  assert.equal(wmoLabelFa(1), "عمدتاً صاف");
  assert.equal(wmoLabelFa(2), "نیمه\u200cابری");
  assert.equal(wmoLabelFa(3), "ابری");
  assert.equal(wmoLabelFa(45), "مه");
  assert.equal(wmoLabelFa(51), "نم\u200cنم باران");
  assert.equal(wmoLabelFa(56), "نم\u200cنم باران یخ\u200cزده");
  assert.equal(wmoLabelFa(63), "بارانی");
  assert.equal(wmoLabelFa(66), "باران یخ\u200cزده");
  assert.equal(wmoLabelFa(71), "برفی");
  assert.equal(wmoLabelFa(80), "رگبار باران");
  assert.equal(wmoLabelFa(85), "رگبار برف");
  assert.equal(wmoLabelFa(95), "رعد و برق");
  assert.equal(wmoLabelFa(96), "رعد و برق همراه با تگرگ");
  assert.equal(wmoLabelFa(99), "رعد و برق همراه با تگرگ");
  assert.equal(wmoLabelFa(27), "نامشخص"); // core UNKNOWN degrades gracefully
});

// ---- scheduling ----
await test("localHour handles Tehran +03:30 and midnight", () => {
  assert.equal(localHour(new Date("2026-06-01T03:30:00Z"), "Asia/Tehran"), 7); // 07:00 local
  assert.equal(localHour(new Date("2026-06-01T20:30:00Z"), "Asia/Tehran"), 0); // 24:00 → 0
  assert.equal(localHour(new Date("2026-06-01T22:00:00Z"), "UTC"), 22);
  assert.equal(localHour(new Date(), "موجود نیست"), null);
});

await test("isDue fires exactly at notify_hour", () => {
  const sub = { notify_hour: 7, timezone: "Asia/Tehran" };
  assert.equal(isDue(sub, new Date("2026-06-01T03:30:00Z")), true); // 07:00 local
  assert.equal(isDue(sub, new Date("2026-06-01T03:29:00Z")), false);
  assert.equal(isDue(sub, new Date("2026-06-01T04:31:00Z")), false);
  assert.equal(isDue({ notify_hour: 7 }, new Date()), false); // no timezone → not due
  assert.equal(isDue(null, new Date()), false);
});

// ---- the brief itself ----
await test("brief: calm day is one informative line", () => {
  const note = buildBrief(
    { cityLabel: "شیراز", temp: 24.4, wind: 12, wmoCode: 1, usAqi: 48 },
    { group: "none" },
    {},
  );
  assert.equal(note.title, "نسیم — شیراز");
  assert.equal(note.body, "شیراز: عمدتاً صاف، دمای ۲۴°، شاخص هوا ۴۸ (خوب)");
  assert.equal(note.tag, "nasim-brief");
  assert.equal(note.dir, "rtl");
});

await test("brief: USG wording differs per sensitive group", () => {
  const data = { cityLabel: "تهران", temp: 20, wind: 8, wmoCode: 3, usAqi: 120 };
  const noneLine = buildBrief(data, { group: "none" }, {}).body.split("\n")[1];
  const respLine = buildBrief(data, { group: "respiratory" }, {}).body.split("\n")[1];
  assert.equal(noneLine, "هوا برای گروه\u200cهای حساس ناسالم است.");
  assert.equal(respLine, "هوا برای گروه حساس شما ناسالم است؛ فعالیت بیرونی را کم کنید.");
});

await test("brief: unhealthy escalates for sensitive group", () => {
  const data = { cityLabel: "اهواز", temp: 20, wind: 8, wmoCode: 2, usAqi: 175 };
  const line = buildBrief(data, { group: "elderly" }, {}).body.split("\n")[1];
  assert.equal(line, "هوا ناسالم است؛ گروه حساس شما امروز بیرون نرود.");
});

await test("brief: very unhealthy is a strong warning", () => {
  const data = { cityLabel: "اهواز", temp: 20, wind: 8, wmoCode: 2, usAqi: 230 };
  const line = buildBrief(data, { group: "none" }, {}).body.split("\n")[1];
  assert.equal(line, "هوا ناسالم است؛ تا حد امکان بیرون نروید.");
});

await test("brief: custom aqi_min threshold fires under USG", () => {
  const data = { cityLabel: "یزد", temp: 20, wind: 8, wmoCode: 0, usAqi: 90 };
  const note = buildBrief(data, { group: "none", alertThresholds: { aqi_min: 80 } }, {});
  assert.ok(note.body.includes("از آستانه\u200cی دلخواه شما (۸۰)"));
});

await test("brief: heat and wind advisories with custom limits", () => {
  const note = buildBrief(
    { cityLabel: "بندرعباس", temp: 44, wind: 55, wmoCode: 0, usAqi: 40 },
    { group: "none", alertThresholds: { heat_c: 42, wind_kmh: 50 } },
    {},
  );
  const lines = note.body.split("\n");
  assert.equal(lines.length, 3); // info + heat + wind
  assert.ok(lines[1].includes("گرمای شدید"));
  assert.ok(lines[2].includes("باد شدید"));
});

await test("brief: core defaults apply without custom thresholds", () => {
  const note = buildBrief(
    { cityLabel: "قم", temp: 41, wind: 10, wmoCode: 0, usAqi: 30 },
    { group: "none" },
    {},
  );
  assert.ok(note.body.split("\n")[1].includes("گرمای شدید")); // default heat 40
  const calm = buildBrief(
    { cityLabel: "قم", temp: 39, wind: 49, wmoCode: 0, usAqi: 30 },
    { group: "none" },
    {},
  );
  assert.equal(calm.body.split("\n").length, 1); // under both defaults
});

await test("brief: test mode prefixes the title", () => {
  const note = buildBrief(
    { cityLabel: "کرج", temp: 18, wind: 6, wmoCode: 2, usAqi: 55 },
    { group: "none" },
    { test: true },
  );
  assert.equal(note.title, "نسیم (تست) — کرج");
});

await test("brief: missing usAqi is an error, never a blank push", () => {
  assert.throws(
    () => buildBrief({ cityLabel: "تهران", temp: 20, wind: 5, wmoCode: 0 }, {}, {}),
    /usAqi/,
  );
});


// ---- multi-city brief (v1.2.0) ----
await test("multi brief: two cities, worst AQI first", () => {
  const note = buildMultiBrief(
    [
      { cityLabel: "شیراز", temp: 24, wind: 10, wmoCode: 1, usAqi: 48 },
      { cityLabel: "تهران", temp: 20, wind: 8, wmoCode: 3, usAqi: 120 },
    ],
    { group: "none" },
    {},
  );
  assert.equal(note.title, "نسیم — بریف ۲ شهر");
  const lines = note.body.split("\n");
  assert.ok(lines[0].startsWith("تهران:"), "worst city first");
  assert.ok(lines[1].startsWith("شیراز:"));
  assert.equal(lines.length, 3); // two city lines + USG advisory of the worst
  assert.equal(lines[2], "هوا برای گروه\u200cهای حساس ناسالم است.");
});

await test("multi brief: ties keep input order", () => {
  const note = buildMultiBrief(
    [
      { cityLabel: "قم", temp: 20, wind: 5, wmoCode: 0, usAqi: 60 },
      { cityLabel: "کاشان", temp: 20, wind: 5, wmoCode: 0, usAqi: 60 },
    ],
    { group: "none" },
    {},
  );
  assert.ok(note.body.split("\n")[0].startsWith("قم:"));
  assert.ok(note.body.split("\n")[1].startsWith("کاشان:"));
});

await test("multi brief: four cities drop to three, worst kept", () => {
  const note = buildMultiBrief(
    [
      { cityLabel: "اهواز", temp: 20, wind: 5, wmoCode: 2, usAqi: 180 },
      { cityLabel: "شیراز", temp: 24, wind: 10, wmoCode: 1, usAqi: 48 },
      { cityLabel: "تبریز", temp: 15, wind: 12, wmoCode: 3, usAqi: 40 },
      { cityLabel: "مشهد", temp: 18, wind: 9, wmoCode: 2, usAqi: 35 },
    ],
    { group: "none" },
    {},
  );
  const lines = note.body.split("\n");
  assert.equal(note.title, "نسیم — بریف ۳ شهر");
  assert.ok(lines[0].startsWith("اهواز:"));
  assert.ok(!note.body.includes("مشهد"), "4th city dropped");
});

await test("multi brief: advisories come from the worst city only", () => {
  const note = buildMultiBrief(
    [
      { cityLabel: "بندرعباس", temp: 44, wind: 8, wmoCode: 0, usAqi: 90 },
      { cityLabel: "تبریز", temp: 15, wind: 55, wmoCode: 3, usAqi: 40 },
    ],
    { group: "none" },
    {},
  );
  const lines = note.body.split("\n");
  assert.equal(lines.length, 3); // 2 city lines + heat only (worst has wind 8 < 50)
  assert.ok(lines[2].includes("گرمای شدید"));
  assert.ok(!note.body.includes("باد شدید"), "wind advisory must NOT come from a non-worst city");
});

await test("multi brief: one city delegates exactly to buildBrief", () => {
  const data = { cityLabel: "شیراز", temp: 24, wind: 10, wmoCode: 1, usAqi: 48 };
  const single = buildBrief(data, { group: "none" }, { test: true });
  const multi = buildMultiBrief([data], { group: "none" }, { test: true });
  assert.deepEqual(multi, single);
});

await test("multi brief: test mode + empty input throws", () => {
  const note = buildMultiBrief(
    [{ cityLabel: "قم", temp: 20, wind: 5, wmoCode: 0, usAqi: 60 },
     { cityLabel: "کاشان", temp: 20, wind: 5, wmoCode: 0, usAqi: 60 }],
    { group: "none" },
    { test: true },
  );
  assert.equal(note.title, "نسیم (تست) — بریف ۲ شهر");
  assert.throws(() => buildMultiBrief([], {}, {}), /no cities/);
  assert.throws(() => buildMultiBrief("داده", {}, {}), /no cities/);
});

await test("sensitive groups: API values, legacy PWA spellings and unknown values", () => {
  const { sensitiveGroup } = decision;
  for (const group of ["none", "child", "elderly", "respiratory", "heart"]) {
    assert.equal(sensitiveGroup(group), group);
  }
  assert.equal(sensitiveGroup("cardiac"), "heart");
  assert.equal(sensitiveGroup("children"), "child");
  assert.equal(sensitiveGroup("pregnant"), "none");
  assert.equal(sensitiveGroup(undefined), "none");
  const usg = { cityLabel: "اهواز", temp: 25, wind: 5, wmoCode: 0, usAqi: 120 };
  const heart = buildBrief(usg, { group: "heart" }, {}).body;
  assert.equal(heart, buildBrief(usg, { group: "cardiac" }, {}).body);
  assert.notEqual(heart, buildBrief(usg, { group: "none" }, {}).body);
});

console.log("\nAll push-decision tests passed.");
