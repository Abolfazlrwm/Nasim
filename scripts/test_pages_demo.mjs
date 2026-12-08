// Smoke-test the actual docs link and packaged service worker under the Pages project path.
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(new URL("./companion-e2e/package.json", import.meta.url));
const { chromium } = require("playwright-core");
const home = new URL(process.argv[2]);
const app = new URL("demo/companion/index.html", home);
const browser = await chromium.launch({ channel: process.env.NASIM_TEST_BROWSER || "chrome" });
try {
  const context = await browser.newContext();
  // Public weather and model providers are not prerequisites for testing this static demo.
  await context.route("https://*.open-meteo.com/**", (route) => route.abort());
  const page = await context.newPage();
  const response = await page.goto(home.href, { waitUntil: "domcontentloaded" });
  assert.equal(response.status(), 200);
  const launch = page.getByRole("link", { name: "نسیم را در مرورگر امتحان کن", exact: true });
  assert.equal(await launch.evaluate((link) => link.href), app.href);
  await launch.click();
  await page.waitForURL(app.href);
  await page.waitForFunction(() => Boolean(navigator.serviceWorker.controller));
  const scope = await page.evaluate(async () => (await navigator.serviceWorker.ready).scope);
  assert.equal(scope, new URL("./", app).href);
  await context.setOffline(true);
  await page.reload();
  await page.locator("#verseQuery").fill("دل می‌رود ز دستم");
  await page.locator("#verseQuery").press("Enter");
  await page.locator("#verseHits button").first().click();
  assert.equal(await page.locator("#poemNumber").inputValue(), "5");
  assert.match(await page.locator(".selected-verse").innerText(), /صاحب دلان خدا را/);
  console.log("Pages demo passed: docs link, project path, isolated worker, offline verse lookup.");
} finally {
  await browser.close();
}
