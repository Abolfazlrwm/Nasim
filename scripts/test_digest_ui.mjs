/* Functional tests for the digest-subscription helpers (plain node):
 *   node scripts/test_digest_ui.mjs
 * Pure logic only — network glue is sync.js's, exercised in the PWA
 * against the user's own Supabase. */

import assert from "node:assert/strict";
import NasimDigest from "../packages/api/src/nasim_api/frontend/assets/js/digest.js";

let passed = 0;
let failed = 0;

async function test(name, fn) {
  try {
    await fn();
    passed += 1;
    console.log(`  ✓ ${name}`);
  } catch (error) {
    failed += 1;
    console.log(`  ✗ ${name}\n    ${error.message}`);
  }
}

const TEHRAN = { label: "تهران", latitude: 35.69439, longitude: 51.42151 };
const ISFAHAN = { label: "اصفهان", latitude: 32.65396, longitude: 51.666 };

await test("buildRow: the exact shape stored in nasim_digest_subscriptions", () => {
  const row = NasimDigest.buildRow({
    email: " user@example.com ",
    weekday: "6",
    cities: [TEHRAN, ISFAHAN],
  });
  assert.deepEqual(row, {
    email: "user@example.com",
    digest_weekday: 6,
    cities: [
      { label: "تهران", latitude: 35.69439, longitude: 51.42151 },
      { label: "اصفهان", latitude: 32.65396, longitude: 51.666 },
    ],
  });
  // user_id is sync.js's job, never this module's
  assert.equal("user_id" in row, false);
});

await test("buildRow: Persian weekday numbering (شنبه=0 … جمعه=6)", () => {
  assert.equal(NasimDigest.WEEKDAYS_FA[0], "شنبه");
  assert.equal(NasimDigest.WEEKDAYS_FA[6], "جمعه");
  assert.throws(
    () => NasimDigest.buildRow({ email: "a@b.co", weekday: 7, cities: [TEHRAN] }),
    /بین شنبه و جمعه/,
  );
  assert.throws(
    () => NasimDigest.buildRow({ email: "a@b.co", weekday: 1.5, cities: [TEHRAN] }),
    /بین شنبه و جمعه/,
  );
});

await test("buildRow: email validation is honest", () => {
  assert.throws(
    () => NasimDigest.buildRow({ email: "بدون ایمیل", weekday: 0, cities: [TEHRAN] }),
    /ایمیل معتبر/,
  );
  assert.throws(
    () => NasimDigest.buildRow({ email: "a b@c.co", weekday: 0, cities: [TEHRAN] }),
    /ایمیل معتبر/,
  );
});

await test("normalizeCities: caps at four, dedupes, trims labels", () => {
  const five = ["الف", "ب", "پ", "ت", "ث"].map((label, index) => ({
    label,
    latitude: 30 + index,
    longitude: 50 + index,
  }));
  assert.throws(() => NasimDigest.normalizeCities(five), /حداکثر ۴ شهر/);
  const deduped = NasimDigest.normalizeCities([
    TEHRAN,
    { label: " تهران ", latitude: 35.7, longitude: 51.4 },
    ISFAHAN,
  ]);
  assert.equal(deduped.length, 2); // the dup is dropped, first wins
  assert.equal(deduped[0].label, "تهران");
});

await test("normalizeCities: rejects impossible coordinates with the city's name", () => {
  assert.throws(
    () => NasimDigest.normalizeCities([{ label: "کجا؟", latitude: 200, longitude: 0 }]),
    /کجا؟/,
  );
  assert.throws(() => NasimDigest.normalizeCities([]), /حداقل یک شهر/);
  assert.throws(
    () => NasimDigest.normalizeCities([{ label: "  ", latitude: 1, longitude: 2 }]),
    /نام داشته باشد/,
  );
});

await test("mapError: NasimDigestError passes through with its Persian message", () => {
  const error = NasimDigest.NasimDigestError("ایمیل معتبر وارد کنید.", "email");
  const mapped = NasimDigest.mapError(error);
  assert.equal(mapped.code, "email");
  assert.match(mapped.message_fa, /ایمیل معتبر/);
});

await test("mapError: a missing table points at the setup guide", () => {
  const missing = { message: "Could not find the table 'public.nasim_digest_subscriptions' in the schema cache (404)" };
  const mapped = NasimDigest.mapError(missing);
  assert.equal(mapped.code, "table_missing");
  assert.match(mapped.message_fa, /اس‌کیوال راهنما/);
  const pgrst = { message: "PGRST205 table not found", code: "PGRST205" };
  assert.equal(NasimDigest.mapError(pgrst).code, "table_missing");
});

await test("mapError: RLS refusal and network failure speak honestly", () => {
  assert.equal(
    NasimDigest.mapError({ message: "new row violates row-level security policy" }).code,
    "rls",
  );
  assert.equal(NasimDigest.mapError(new TypeError("Failed to fetch")).code, "network");
});

console.log(`\n${passed} passed, ${failed} failed`);
process.exit(failed === 0 ? 0 : 1);
