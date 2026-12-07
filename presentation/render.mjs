// Exercise the extracted kit via file://, the path a reviewer actually takes.
import assert from "node:assert/strict";
import { access, stat } from "node:fs/promises";
import { resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { createRequire } from "node:module";
const require = createRequire(new URL("../scripts/companion-e2e/package.json", import.meta.url));
const { chromium } = require("playwright-core");

const directory = resolve(process.argv[2]);
const pdf = resolve(directory, "Nasim-Brief.pdf");
try {
  await access(pdf);
  throw new Error("Choose a fresh staging directory; the PDF already exists");
} catch (error) {
  if (error.code !== "ENOENT") throw error;
}
const browser = await chromium.launch({
  channel: process.env.NASIM_TEST_BROWSER || "chrome",
  headless: true,
});
try {
  const context = await browser.newContext({ viewport: { width: 1280, height: 840 } });
  await context.setOffline(true);
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (err) => errors.push(err.message));
  const local = (name) => pathToFileURL(resolve(directory, name)).href;
  await page.goto(local("START.html"));
  await page.evaluate(() => document.fonts.ready);
  const packages = await page.locator("a[download]").evaluateAll((links) => links.map((a) => a.href));
  assert.equal(packages.length, 6);
  for (const href of packages) assert.ok((await stat(fileURLToPath(href))).size > 0);
  for (const width of [1280, 390, 320]) {
    await page.setViewportSize({ width, height: 844 });
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  }
  await page.locator(".intro a.primary").click();
  await page.locator("#search").fill("shiraz");
  assert.equal(await page.locator("#cities option").count(), 2);
  await page.locator("#cities").selectOption({ index: 1 });
  await page.locator("#star").click();
  assert.equal(await page.locator("#favorites button").innerText(), "شیراز");
  await page.locator("#poemNumber").fill("1");
  await page.locator("#readPoem").click();
  assert.match(await page.locator("#verses").innerText(), /الا یا ایها الساقی/);
  assert.equal(await page.locator("#falResult").innerText(), "");
  await page.locator("#drawFal").click();
  assert.match(await page.locator("#falResult").innerText(), /برداشت نسیم/);
  await page.goto(local("ai-guide.html"));
  assert.match(await page.locator("main").innerText(), /docker compose/);
  await page.goto(local("present.html"));
  await page.locator("#next").click();
  await page.waitForFunction(() => location.hash === "#2");
  await page.keyboard.press("ArrowLeft");
  await page.waitForFunction(() => location.hash === "#3");
  await page.keyboard.press("End");
  await page.waitForFunction(() => document.querySelector("#next").disabled);
  await page.keyboard.press("Home");
  await page.waitForFunction(() => document.querySelector("#prev").disabled);
  assert.equal(await page.locator(".slide:visible").count(), 1);
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  await page.setViewportSize({ width: 1280, height: 840 });
  await page.emulateMedia({ media: "print" });
  await page.evaluate(() => document.fonts.ready);
  assert.equal(await page.locator(".slide:visible").count(), 4);
  assert.ok(await page.evaluate(() => [...document.querySelectorAll(".slide")].every((s) => s.scrollHeight <= s.clientHeight + 1)));
  assert.ok(await page.evaluate(() => [...document.images].every((i) => i.complete && i.naturalWidth > 0)));
  await page.pdf({ path: pdf, preferCSSPageSize: true, printBackground: true, displayHeaderFooter: false, tagged: true });
  if (process.argv[3]) {
    await page.emulateMedia({ media: "screen" });
    await page.goto(local("START.html"));
    await page.evaluate(() => document.fonts.ready);
    await page.screenshot({ path: resolve(process.argv[3]) });
  }
  assert.deepEqual(errors, []);
  console.log("Verified six downloads, actual offline file demo, RTL slide controls, mobile layout and printable slides.");
} finally {
  await browser.close();
}
