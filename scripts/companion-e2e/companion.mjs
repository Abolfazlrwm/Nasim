import assert from "node:assert/strict";
import http from "node:http";
import { readdir, readFile } from "node:fs/promises";
import { extname, resolve, relative, sep } from "node:path";
import { chromium } from "playwright-core";

// Serve only enumerated assets of the staged app, never arbitrary paths.
const root = resolve(process.argv[2]);
const files = new Map();
async function index(dir) {
  for (const entry of await readdir(dir, { withFileTypes: true })) {
    const file = resolve(dir, entry.name);
    if (entry.isDirectory()) await index(file);
    else if (entry.isFile()) files.set("/" + relative(root, file).split(sep).join("/"), file);
  }
}
await index(root);
const types = { ".js":"text/javascript", ".html":"text/html", ".css":"text/css", ".woff2":"font/woff2", ".svg":"image/svg+xml", ".png":"image/png", ".webmanifest":"application/manifest+json" };
const server = http.createServer(async (req, res) => {
  const file = files.get(req.url);
  if (!file) { res.writeHead(404).end(); return; }
  res.writeHead(200, { "Content-Type": types[extname(file)] || "text/plain" });
  res.end(await readFile(file));
});
await new Promise((done) => server.listen(0, "127.0.0.1", done));
let browser;
try {
  browser = await chromium.launch({ channel: process.env.NASIM_TEST_BROWSER || "chrome", headless:true });
  const context = await browser.newContext({ viewport:{ width:390, height:844 } });
  let airAvailable = true;
  let weatherTemperature = 12;
  let upstreamRequests = 0;
  const fulfill = (route, data) => route.fulfill({ contentType:"application/json", headers:{"Access-Control-Allow-Origin":"*"}, body: JSON.stringify(data) });
  await context.route("https://api.open-meteo.com/**", (route) => fulfill(route, {
    current:{time:"2026-12-07T07:15", temperature_2m:weatherTemperature, wind_speed_10m:7, relative_humidity_2m:45},
    hourly:{time:["2026-12-07T09:00"], temperature_2m:[18], wind_speed_10m:[8], precipitation_probability:[5], is_day:[1]},
    daily:{time:["2026-12-07"], temperature_2m_min:[10], temperature_2m_max:[19], precipitation_probability_max:[5]},
  }));
  await context.route("https://air-quality-api.open-meteo.com/**", (route) => airAvailable
    ? fulfill(route, { current:{time:"2026-12-07T07:00", us_aqi:55} }) : route.abort());
  const page = await context.newPage();
  page.on("request", (request) => {
    if (new URL(request.url()).hostname.endsWith(".open-meteo.com")) upstreamRequests++;
  });
  const errors = [];
  page.on("pageerror", (err) => errors.push(err.message));
  const url = `http://127.0.0.1:${server.address().port}/companion/index.html`;
  await page.goto(url);
  await page.waitForFunction(() => document.querySelector("#weatherStatus").textContent.includes("به‌روز"));
  assert.equal(await page.locator("#temp").innerText(), "۱۲°");
  assert.match(await page.locator("#walk").innerText(), /۰۹:۰۰/);
  await page.waitForFunction(() => !document.querySelector("#refresh").disabled);
  const requestsBeforeBoard = upstreamRequests;
  await page.locator("#savedBoard summary").click();
  // <details> dispatches toggle asynchronously; inspect the rendered empty state, not a blank frame.
  await page.getByText("برای مقایسه، ابتدا یک شهر را نشان کنید.", { exact: true }).waitFor();
  assert.match(await page.locator("#savedRows").innerText(), /ابتدا یک شهر/);
  await page.locator("#star").click();
  const firstCity = await page.locator("#cities").inputValue();
  assert.match(await page.locator("#savedRows article").innerText(), /دما: ۱۲°/);
  assert.equal(upstreamRequests, requestsBeforeBoard);
  weatherTemperature = 17;
  await page.locator("#search").fill("shiraz");
  assert.equal(await page.locator("#cities option").count(), 2);
  await page.locator("#cities").selectOption({index:1});
  await page.waitForFunction(() => document.querySelector("#airStatus").textContent.includes("به‌روز"));
  await page.locator("#star").click();
  await page.waitForFunction(() => !document.querySelector("#refresh").disabled);
  assert.equal(await page.locator("#favorites button").last().innerText(), "شیراز");
  const rows = page.locator("#savedRows article");
  assert.equal(await rows.count(), 2);
  assert.match(await rows.last().innerText(), /دما: ۱۷°/);
  assert.equal(await rows.last().locator("time").count(), 2);
  airAvailable = false;
  await page.locator("#refresh").click();
  await page.waitForFunction(() => document.querySelector("#airStatus").textContent.includes("ذخیره‌شده"));
  assert.equal(await page.locator("#aqi").innerText(), "۵۵");
  assert.equal(await page.locator("#temp").innerText(), "۱۷°");
  // Pair the real chat UI to an explicit transport fixture; never present it as a live LLM.
  let posted = [];
  await context.route("**/v1/chat/quota", (route) => fulfill(route, {remaining_today:4, daily_quota:10}));
  await context.route("**/v1/chat", (route) => {
    posted.push(route.request().postDataJSON());
    return fulfill(route, {reply_fa:"پاسخ آزمون", provider:"echo", model:"fixture", remaining_today:3});
  });
  const chat = page.frameLocator("#chatFrame");
  await chat.locator("#connect").click();
  await chat.locator("#includeCity").check();
  await chat.locator("#message").fill("هوا چطور است؟");
  await chat.locator("#send").click();
  await chat.locator("#log p").last().waitFor();
  assert.match(await chat.locator("#log").innerText(), /پاسخ آزمون/);
  assert.match(await chat.locator("#status").innerText(), /آزمایشی/);
  assert.equal(posted.length, 1);
  assert.equal(posted[0].directory_id, await page.evaluate(() => window.NasimCatalog.cities.find((c) => c.name_fa === "شیراز").admin_id));
  await chat.locator("#clear").click();
  assert.equal(await chat.locator("#log p").count(), 0);
  await chat.locator("#disconnect").click();
  await page.waitForFunction(() => Boolean(navigator.serviceWorker.controller));
  // Offline: one expired source in the first city and one damaged forecast in the active city.
  await page.evaluate((firstId) => {
    const prefix = "nasim.companion.1.";
    const firstAir = prefix + "air." + firstId;
    const air = JSON.parse(localStorage.getItem(firstAir));
    air.at -= 7 * 86400000;
    localStorage.setItem(firstAir, JSON.stringify(air));
    const weatherKey = prefix + "weather." + document.querySelector("#cities").value;
    const weather = JSON.parse(localStorage.getItem(weatherKey));
    weather.value.days = {};
    localStorage.setItem(weatherKey, JSON.stringify(weather));
  }, firstCity);
  await context.unrouteAll({behavior:"wait"});
  await context.setOffline(true);
  await page.reload();
  await page.waitForFunction(() => document.querySelector("#weatherStatus").textContent.includes("داده‌ای دریافت نشد"));
  await page.locator("#savedBoard summary").click();
  assert.match(await rows.first().innerText(), /دما: ۱۲°/);
  assert.match(await rows.first().innerText(), /شاخص هوای آمریکا: دادهٔ ذخیره‌شده ندارد/);
  assert.match(await rows.last().innerText(), /دما: دادهٔ ذخیره‌شده ندارد/);
  assert.match(await rows.last().innerText(), /شاخص هوای آمریکا: ۵۵/);
  await page.locator("#poemNumber").fill("1");
  await page.locator("#readPoem").click();
  assert.match(await page.locator("#verses").innerText(), /الا یا ایها الساقی/);
  assert.match(await page.locator("#cityName").innerText(), /شیراز/);
  assert.equal(await page.locator("#star").getAttribute("aria-pressed"), "true");
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), true);
  // Search the installed corpus, not the API. Exercise keyboard submission while offline.
  const networkRequests = [];
  const recordRequest = (request) => {
    if (["fetch", "xhr"].includes(request.resourceType())) networkRequests.push(request.url());
  };
  page.on("request", recordRequest);
  const query = page.locator("#verseQuery");
  const hit = page.locator("#verseHits button");
  await query.fill("دل");
  await query.press("Enter");
  assert.equal(await hit.count(), 6);
  const firstPage = await hit.allTextContents();
  await page.locator("#nextVerses").click();
  assert.notDeepEqual(await hit.allTextContents(), firstPage);
  await page.locator("#prevVerses").click();
  assert.deepEqual(await hit.allTextContents(), firstPage);
  await query.fill("الا يا ايها الساقي");
  assert.equal(await hit.count(), 0);
  await query.press("Enter");
  await hit.first().click();
  assert.equal(await page.locator("#poemNumber").inputValue(), "1");
  assert.match(await page.locator("#verses .selected-verse:focus").innerText(), /الا یا ایها الساقی/);
  await query.fill("بدون‌نتیجه‌غیرواقعی");
  await query.press("Enter");
  assert.equal(await hit.count(), 0);
  assert.match(await page.locator("#verseStatus").innerText(), /پیدا نشد/);
  await page.locator("#poemNumber").fill("0");
  await page.locator("#readPoem").click();
  assert.equal(await page.locator("#verses").innerText(), "");
  assert.equal(await page.locator("#openFalPoem").isHidden(), true);
  assert.equal(await page.locator("#falResult").innerText(), "");
  await page.locator("#drawFal").click();
  assert.match(await page.locator("#falResult").innerText(), /برداشت نسیم/);
  const falLines = await page.locator("#falResult blockquote p").allTextContents();
  await page.locator("#openFalPoem").click();
  assert.deepEqual(await page.locator("#verses .selected-verse:focus span").allTextContents(), falLines);
  const sharedFal = await page.locator("#passageUrl").inputValue();
  const expectedFal = await page.evaluate(() => {
    const id = Number(document.querySelector("#falResult").dataset.card);
    const [ghazal, verse] = window.NasimCatalog.fal.cards[id];
    return `#ghazal=${ghazal}&verse=${verse}`;
  });
  assert.equal(new URL(sharedFal).hash, expectedFal);
  await page.locator("#passageShare summary").click();
  await page.locator("#shareVerse").selectOption("");
  assert.equal(new URL(await page.locator("#passageUrl").inputValue()).hash, expectedFal.split("&")[0]);
  // Deterministic denial: the test must never touch the operator's system clipboard.
  await page.evaluate(() => Object.defineProperty(navigator, "clipboard", { value: {
    writeText: async () => { throw new DOMException("Denied", "NotAllowedError"); },
  } }));
  await page.locator("#copyPassage").click();
  assert.match(await page.locator("#passageFeedback").innerText(), /دستی کپی/);
  assert.equal(await page.locator("#passageUrl").evaluate((el) =>
    document.activeElement === el && el.selectionStart === 0 && el.selectionEnd === el.value.length), true);
  assert.deepEqual(networkRequests, []);
  page.off("request", recordRequest);
  const first = await page.locator("#falResult").getAttribute("data-card");
  await page.locator("#drawFal").click();
  assert.equal(await page.locator("#falResult").innerText(), "");
  await page.locator("#drawFal").click();
  assert.notEqual(await page.locator("#falResult").getAttribute("data-card"), first);
  const withoutCoords = await page.evaluate(() => window.NasimCatalog.cities.filter((c) => c.lat === null).slice(0, 3).map((c) => c.id));
  const requestsBeforePaging = upstreamRequests;
  for (const id of withoutCoords) {
    await page.locator("#cities").selectOption(String(id));
    await page.locator("#star").click();
  }
  assert.equal(await rows.count(), 4);
  await page.locator("#savedNext").click();
  assert.equal(await rows.count(), 1);
  assert.match(await rows.innerText(), /مختصات مستند ندارد/);
  await page.locator("#savedPrev").click();
  assert.equal(await rows.count(), 4);
  await page.locator("#savedNext").click();
  await page.locator("#star").click();
  assert.equal(await rows.count(), 4);
  assert.equal(await page.locator("#savedPages").isHidden(), true);
  assert.equal(upstreamRequests, requestsBeforePaging);
  assert.match(await page.locator("#weatherStatus").innerText(), /مختصات مستند/);
  assert.equal(await page.locator("#temp").innerText(), "—");
  assert.deepEqual(errors, []);
  console.log("Companion browser E2E passed: search, paged saved-city snapshots, invalid and expired offline data, hourly plan, partial upstream failure, installed offline reload, offline verse finder, fal-to-ghazal navigation and RTL mobile layout.");
} finally {
  if (browser) await browser.close();
  await new Promise((done) => server.close(done));
}
