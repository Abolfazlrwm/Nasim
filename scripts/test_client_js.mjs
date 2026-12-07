/* Functional contract tests for the dependency-free JS client
 * (packages/client-js/nasim-client.js) against a REAL uvicorn socket:
 *   node scripts/test_client_js.mjs
 * The chat surfaces run with the deterministic echo provider (no key,
 * no network); the offline endpoints use the bundled datasets. */

import assert from "node:assert/strict";
import { execFileSync, spawn } from "node:child_process";
import { NasimApiError, NasimClient } from "../packages/client-js/nasim-client.js";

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

/** uvicorn on port 0 with the echo chat provider; returns the client. */
async function startServer(extraEnv = {}) {
  const script = `
import sys
import uvicorn
from nasim_api import deps
from nasim_api.main import build_app
sys.path.insert(0, "packages/api/tests")
from api_fakes import FakeWeatherProvider, FakeAirQualityProvider
app = build_app()
app.dependency_overrides[deps.weather_provider] = lambda: FakeWeatherProvider()
app.dependency_overrides[deps.air_quality_provider] = lambda: FakeAirQualityProvider()
config = uvicorn.Config(app, host="127.0.0.1", port=0, log_level="info")  # the banner carries the port
server = uvicorn.Server(config)
server.run()
`;
  const python = execFileSync("uv", ["run", "--no-sync", "python", "-c", "import sys; print(sys.executable)"],
    { encoding: "utf8" }).trim();
  const child = spawn(python, ["-c", script], {
    env: { ...process.env, NASIM_CHAT_PROVIDER: "echo", NASIM_CHAT_API_KEY: "", ...extraEnv },
    stdio: ["ignore", "pipe", "pipe"],
  });
  let out = "";
  child.stdout.on("data", (chunk) => (out += chunk));
  child.stderr.on("data", (chunk) => (out += chunk));

  // uvicorn logs the bound address once listening: "Uvicorn running on http://127.0.0.1:PORT"
  const deadline = Date.now() + 45_000;
  while (Date.now() < deadline) {
    const match = out.match(/Uvicorn running on (http:\/\/127\.0\.0\.1:\d+)/);
    if (match) return { client: new NasimClient(match[1]), child };
    if (child.exitCode !== null) break;
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  stopServer(child);
  throw new Error(`uvicorn did not start:\n${out.slice(-600)}`);
}

function stopServer(child) {
  child.kill("SIGTERM");
}

const { client, child } = await startServer();
try {
  await test("base URL trailing slashes are stripped in linear time", async () => {
    assert.equal(new NasimClient("https://nasim.example.com///").base, "https://nasim.example.com");
    // /\/+$/ took quadratic time on long slash runs that do not end the string.
    const hostile = `https://h${"/".repeat(50_000)}x`;
    const started = performance.now();
    assert.equal(new NasimClient(hostile).base, hostile);
    assert.ok(performance.now() - started < 50, "trailing-slash trim must stay linear");
  });

  await test("about + healthz", async () => {
    const health = await client.healthz();
    assert.equal(health.status, "ok");
    const about = await client.about();
    assert.match(about["نام"], /NASIM/); // the service card speaks Persian
  });

  await test("city + weather + air quality + brief", async () => {
    const city = await client.getCity("تهران");
    assert.equal(city.name_fa, "تهران");
    const brief = await client.dailyBrief("تهران");
    assert.equal(brief.brief.city.name_fa, "تهران");
  });

  await test("poetry: fal + ghazal 1", async () => {
    const fal = await client.falHafez();
    assert.ok(fal.poem && Array.isArray(fal.poem.couplets) && fal.poem.couplets.length > 0);
    const ghazal = await client.getGhazal(1);
    assert.ok(Array.isArray(ghazal.couplets) && ghazal.couplets.length > 0);
  });

  await test("province is preserved alongside weather, advice and decision parameters", async () => {
    const weather = await client.getWeather("تهران", 2, "تهران");
    assert.ok(weather.current);
    const advice = await client.getAirAdvice("تهران", "none", "تهران");
    assert.ok(advice.advice);
    assert.ok((await client.shouldI("تهران", "picnic", "تهران")).verdict);
    assert.equal((await client.dailyBrief("تهران", 9, "تهران")).brief.city.name_fa, "تهران");
    const brief = await client.dailyBrief("تهران", { province: "تهران", includeText: true });
    assert.ok(brief.text_fa);
  });

  await test("directory pagination, id lookup and a non-repeating verse", async () => {
    const page = await client.searchDirectory("", { hasCoordinates:false, limit:1 });
    assert.equal(page.total, 473);
    assert.equal(page.next_offset, 1);
    assert.deepEqual(await client.getDirectoryCity(page.cities[0].admin_id), page.cities[0]);
    const first = await client.drawVerse();
    assert.notEqual((await client.drawVerse(first.card_id)).card_id, first.card_id);
  });

  await test("missing stream never submits a second billing request", async () => {
    const fetchImpl = globalThis.fetch;
    let calls = 0;
    try {
      globalThis.fetch = async () => { calls++; return new Response(null, {status:200}); };
      await assert.rejects(client.chatStream("سلام").next(), { code:"stream_unavailable" });
      assert.equal(calls, 1);
    } finally { globalThis.fetch = fetchImpl; }
  });

  await test("early stream exit cancels the body and releases its reader", async () => {
    const fetchImpl = globalThis.fetch;
    let cancelled = false;
    const stream = new ReadableStream({
      start(controller) { controller.enqueue(new TextEncoder().encode('event: meta\ndata: {}\n\n')); },
      cancel() { cancelled = true; },
    });
    try {
      globalThis.fetch = async () => new Response(stream);
      const events = client.chatStream("سلام");
      assert.equal((await events.next()).value.type, "meta");
      await events.return();
      assert.equal(cancelled, true);
      assert.equal(stream.locked, false);
    } finally { globalThis.fetch = fetchImpl; }
  });

  await test("chat over plain POST (echo)", async () => {
    const reply = await client.chat("امروز چقدر گرم است؟", { city: "تهران" });
    assert.match(reply.reply_fa, /\(حالت آزمایشی\)/);
    assert.equal(reply.provider, "echo");
    assert.equal(reply.remaining_today, 9);
  });

  await test("chatStream SSE contract (meta → delta… → done)", async () => {
    const events = [];
    for await (const event of client.chatStream("امروز هوا چطوره؟")) {
      events.push(event);
    }
    const types = events.map((event) => event.type);
    assert.equal(types[0], "meta");
    assert.equal(types.at(-1), "done");
    assert.ok(types.slice(1, -1).length >= 3);
    assert.ok(types.slice(1, -1).every((t) => t === "delta"));
    assert.equal(events[0].provider, "echo");
    const joined = events.filter((e) => e.type === "delta").map((e) => e.text).join("");
    assert.match(joined, /\(حالت آزمایشی\)/);
  });

  await test("chatQuota peeks without spending", async () => {
    const quota = await client.chatQuota();
    assert.deepEqual(quota, { remaining_today: 8, daily_quota: 10 }); // 1 chat + 1 stream spent
    const again = await client.chatQuota();
    assert.equal(again.remaining_today, 8);
  });

  await test("quota exhaustion → Persian 429", async () => {
    for (let i = 0; i < 8; i += 1) await client.chat("پیام"); // 8 left after chat+stream
    await assert.rejects(
      () => client.chat("یکی دیگر"),
      (error) => {
        assert.ok(error instanceof NasimApiError);
        assert.equal(error.status, 429);
        assert.equal(error.code, "chat_quota_exhausted");
        assert.match(error.messageFa, /۱۰ پیام در روز/);
        return true;
      },
    );
  });

  await test("stream after exhaustion → 429 before any event", async () => {
    await assert.rejects(
      async () => {
        let events = 0;
        for await (const _event of client.chatStream("باز")) events += 1;
        return events;
      },
      (error) => {
        assert.equal(error.status, 429);
        return true;
      },
    );
  });
} finally {
  stopServer(child);
}

console.log(`\n${passed} passed, ${failed} failed`);
process.exit(failed === 0 ? 0 : 1);
