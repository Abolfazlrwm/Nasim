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
  const copied = new URL(await page.locator("#passageUrl").inputValue());
  assert.equal(copied.hash, "#ghazal=5&verse=1");
  // Exercise a recipient's new tab; substitute the deployment under test, not an external service.
  const recipient = await context.newPage();
  await recipient.goto(app.href + copied.hash);
  assert.match(await recipient.locator(".selected-verse:focus").innerText(), /صاحب دلان خدا را/);
  await recipient.goto(app.href + "#ghazal=5&verse=2");
  assert.equal(await recipient.locator(".selected-verse small").innerText(), "بیت ۲");
  await recipient.goto(app.href + "#ghazal=5&verse=999");
  assert.match(await recipient.locator("#poemTitle").innerText(), /این پیوند/);
  assert.equal(await recipient.locator("#verses").innerText(), "");
  assert.equal(await recipient.locator("#passageShare").isHidden(), true);
  await recipient.goto(app.href + "#ghazal=5");
  assert.equal(await recipient.locator("#poemNumber").inputValue(), "5");
  assert.equal(await recipient.locator(".selected-verse").count(), 0);
  console.log("Pages demo passed: docs link, worker scope, offline search and recipient passage links.");
} finally {
  await browser.close();
}
