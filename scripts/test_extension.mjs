/* Contract tests for the browser extension (v1.10.0):
 *   node scripts/test_extension.mjs
 * Manifest validity, icon presence on disk, and the popup logic that
 * would otherwise only be discoverable by loading unpacked. */

import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { readFileSync, existsSync } from "node:fs";

globalThis.window = {};
const require = createRequire(import.meta.url);
require("../extension/popup.js");
const Ext = globalThis.NasimExt;

let passed = 0;
let failed = 0;

function test(name, fn) {
  try {
    fn();
    passed += 1;
    console.log(`  ✓ ${name}`);
  } catch (error) {
    failed += 1;
    console.log(`  ✗ ${name}\n    ${error.message}`);
  }
}

test("manifest is valid MV3 with the required fields", () => {
  const manifest = JSON.parse(readFileSync("extension/manifest.json", "utf8"));
  assert.equal(manifest.manifest_version, 3);
  assert.ok(manifest.name.includes("نسیم"));
  assert.equal(manifest.action.default_popup, "popup.html");
  assert.equal(manifest.options_page, "options.html");
  assert.ok(manifest.permissions.includes("storage"));
  assert.deepEqual(manifest.host_permissions, ["https://wttr.in/*"]);
  assert.ok(manifest.optional_host_permissions.includes("https://*/*"));
  assert.ok(!("default_locale" in manifest)); // null is invalid MV3
});

test("every icon and page the manifest names exists on disk", () => {
  const manifest = JSON.parse(readFileSync("extension/manifest.json", "utf8"));
  const referenced = [
    ...Object.values(manifest.icons),
    manifest.action.default_popup,
    manifest.options_page,
    "popup.js",
    "options.js",
  ];
  for (const file of referenced) {
    assert.ok(existsSync(`extension/${file}`), `missing: ${file}`);
  }
});

test("extension version tracks the root release version", () => {
  const manifest = JSON.parse(readFileSync("extension/manifest.json", "utf8"));
  const pyproject = readFileSync("pyproject.toml", "utf8");
  const rootVersion = pyproject.match(/^version = "([^"]+)"/m)[1];
  assert.equal(manifest.version, rootVersion);
});

test("wttr URL encodes the city and asks for j1", () => {
  assert.equal(Ext.buildWttrUrl("تهران"), "https://wttr.in/%D8%AA%D9%87%D8%B1%D8%A7%D9%86?format=j1");
});

test("custom API URL strips trailing slashes and encodes the city", () => {
  assert.equal(
    Ext.buildApiUrl("https://nasim.example.com/", "مشهد"),
    "https://nasim.example.com/v1/weather/%D9%85%D8%B4%D9%87%D8%AF",
  );
});

test("custom API URL trimming stays linear on hostile input", () => {
  assert.equal(
    Ext.buildApiUrl("https://nasim.example.com///", "x"),
    "https://nasim.example.com/v1/weather/x",
  );
  const hostile = `https://h${"/".repeat(50_000)}x`;
  const started = performance.now();
  Ext.buildApiUrl(hostile, "x");
  assert.ok(performance.now() - started < 50, "trailing-slash trim must stay linear");
});

test("pickCurrent reads the NASIM API shape", () => {
  const vm = Ext.pickCurrent("قزوین", {
    current: { temperature_c: 18.4, weather_code: 3, wind_kmh: 11, humidity_pct: 40 },
    daily: [{ temperature_min_c: 8, temperature_max_c: 21 }],
  });
  assert.equal(vm.tempC, 18.4);
  assert.equal(vm.label, "ابری");
  assert.equal(vm.source, "nasim");
  assert.equal(vm.maxC, 21);
});

test("pickCurrent reads the wttr.in j1 shape", () => {
  const vm = Ext.pickCurrent("قزوین", {
    current_condition: [{ temp_C: "18", weatherCode: "302", windspeedKmph: "9", humidity: "55" }],
    weather: [{ mintempC: "7", maxtempC: "20" }],
  });
  assert.equal(vm.tempC, 18);
  assert.equal(vm.label, "بارانی");
  assert.equal(vm.source, "wttr");
});

test("unknown WMO codes say نامشخص — never a guess", () => {
  assert.equal(Ext.wmoToFa(999), "نامشخص");
  assert.equal(Ext.wmoToFa("95"), "رعد و برق");
});

test("renderText °F: the main temp converts", () => {
  const vm = { tempC: 20, label: "صاف", windKmh: 7.5, humidityPct: 40, minC: 12, maxC: 24 };
  assert.ok(Ext.renderText(vm, "f").includes("۶۸")); // 20°C → 68°F
});

test("renderText °F: min/max converted with round-after", () => {
  const vm = { tempC: 20, label: "صاف", windKmh: 7.5, humidityPct: 40, minC: 12, maxC: 24 };
  const text = Ext.renderText(vm, "f");
  assert.ok(text.includes("۵۴")); // 12°C → 53.6 → 54
  assert.ok(text.includes("۷۵")); // 24°C → 75.2 → 75
});

test("renderText °C: Persian decimal digits for wind", () => {
  const vm = { tempC: 20, label: "صاف", windKmh: 7.5, humidityPct: 40, minC: 12, maxC: 24 };
  const text = Ext.renderText(vm, "c");
  assert.ok(text.includes("۷٫۵"));
});

test("WWO clear is 113; missing values never become zero or a WMO guess", () => {
  assert.equal(Ext.pickCurrent("یزد", { current_condition: [{ temp_C: "0", weatherCode: "113" }] }).label, "صاف");
  assert.equal(Ext.pickCurrent("یزد", { current_condition: [{ temp_C: "" }] }), null);
  assert.equal(Ext.wmoToFa(null), "نامشخص");
});
test("offline view cache belongs only to the requested city and source and expires", () => {
  const stored = { url: "https://wttr.in/Yazd", at: 100, vm: { tempC: -1 } };
  assert.equal(Ext.cachedFor(stored, stored.url, 200), stored);
  assert.equal(Ext.cachedFor(stored, "https://example.org/Yazd", 200), null);
  assert.equal(Ext.cachedFor(stored, stored.url, 24 * 3600000 + 100), null);
});

console.log(`\n${passed} passed, ${failed} failed`);
if (failed > 0) process.exit(1);
