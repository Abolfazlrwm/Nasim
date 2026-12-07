/* Functional contract tests for the dependency-free prefs helpers
 * (frontend/assets/js/prefs.js) — the pure math behind the user's
 * display preferences (v1.10.0):
 *   node scripts/test_prefs_js.mjs
 * No DOM, no network: the file assigns window.NasimPrefs, so a tiny
 * window stub is all the harness needs. */

import assert from "node:assert/strict";
import { createRequire } from "node:module";

globalThis.window = {};
const require = createRequire(import.meta.url);
require("../packages/api/src/nasim_api/frontend/assets/js/prefs.js");
const Prefs = globalThis.window.NasimPrefs;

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

test("celsius is the identity unit", () => {
  assert.equal(Prefs.formatTemp(21.4, "c"), 21);
  assert.equal(Prefs.formatTemp(-3.6, "c"), -4);
});

test("fahrenheit converts then rounds — never rounds then converts", () => {
  assert.equal(Prefs.formatTemp(0, "f"), 32);
  assert.equal(Prefs.formatTemp(100, "f"), 212);
  assert.equal(Prefs.formatTemp(21.4, "f"), 71); // 70.52 → 71
  assert.equal(Prefs.formatTemp(-40, "f"), -40); // the meeting point
});

test("deltas scale without offset", () => {
  assert.equal(Prefs.formatDelta(10, "c"), 10);
  assert.equal(Prefs.formatDelta(10, "f"), 18);
  assert.equal(Prefs.formatDelta(-5, "f"), -9);
});

test("unit label never invents itself", () => {
  assert.equal(Prefs.unitLabel("c"), "°C");
  assert.equal(Prefs.unitLabel("f"), "°F");
  assert.equal(Prefs.unitLabel("anything-else"), "°C");
});

test("explicit theme beats the OS preference", () => {
  assert.equal(Prefs.resolveTheme("dark", false), "dark");
  assert.equal(Prefs.resolveTheme("light", true), "light");
});

test("system theme resolves through the OS", () => {
  assert.equal(Prefs.resolveTheme("system", true), "dark");
  assert.equal(Prefs.resolveTheme("system", false), "light");
});

test("unknown theme pref falls back to the OS, not to a guess", () => {
  assert.equal(Prefs.resolveTheme("banana", true), "dark");
});

test("stored sensitive groups are repaired to values the API accepts", () => {
  for (const [stored, expected, notice] of [
    ["cardiac", "heart", undefined], ["children", "child", undefined],
    ["pregnant", "none", true], ["heart", "heart", undefined], [undefined, "none", true],
  ]) {
    const prefs = { group: stored };
    assert.equal(Prefs.normalizeGroup(prefs), notice === true);
    assert.equal(prefs.group, expected);
    assert.equal(prefs.groupNotice, notice);
  }
});

console.log(`\n${passed} passed, ${failed} failed`);
if (failed > 0) process.exit(1);
