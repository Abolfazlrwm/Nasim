// The companion as users get it from a NASIM server: real FastAPI headers,
// the real chat iframe and real quota/chat routes (deterministic echo model).
//   node scripts/companion-e2e/hosted-chat.mjs
import assert from "node:assert/strict";
import { execFileSync, spawn } from "node:child_process";
import { chromium } from "playwright-core";

const python = execFileSync("uv", ["run", "--no-sync", "python", "-c", "import sys; print(sys.executable)"],
  { encoding: "utf8" }).trim();
const server = spawn(python, ["-c", [
  "import uvicorn",
  "from nasim_api.main import build_app",
  "uvicorn.run(build_app(), host='127.0.0.1', port=0, log_level='info', use_colors=False)",
].join("\n")], {
  env: { ...process.env, NASIM_CHAT_PROVIDER: "echo", NASIM_CHAT_API_KEY: "" },
  stdio: ["ignore", "ignore", "pipe"],
});
let output = "";
let browser;
try {
  const origin = await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error(`API did not start:\n${output.slice(-800)}`)), 45000);
    server.once("exit", (code) => reject(new Error(`API exited (${code}):\n${output.slice(-800)}`)));
    server.stderr.on("data", (chunk) => {
      output += chunk;
      const match = output.match(/Uvicorn running on (http:\/\/127\.0\.0\.1:\d+)/);
      if (match) {
        clearTimeout(timer);
        resolve(match[1]);
      }
    });
  });
  browser = await chromium.launch({ channel: process.env.NASIM_TEST_BROWSER || "chrome", headless: true });
  const context = await browser.newContext({ viewport: { width: 390, height: 844 } });
  // Weather is out of scope here; keep the test offline and deterministic.
  await context.route(/^https:\/\/(air-quality-)?api\.open-meteo\.com\//, (route) => route.abort());
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto(`${origin}/companion/index.html`);
  const chat = page.frameLocator("#chatFrame");
  // A frame blocked by X-Frame-Options never renders this button.
  await chat.locator("#connect").click({ timeout: 15000 });
  await chat.locator("#conversation").waitFor({ state: "visible" });
  assert.match(await chat.locator("#status").innerText(), /سهمیه/);
  await chat.locator("#message").fill("سلام نسیم");
  await chat.locator("#send").click();
  await chat.locator("#log p").nth(1).waitFor();
  assert.match(await chat.locator("#log").innerText(), /حالت آزمایشی/);
  assert.match(await chat.locator("#status").innerText(), /آزمایشی، نه AI/);
  assert.deepEqual(errors, []);
  console.log("Hosted companion chat passed: framed by the real API, quota checked, echo reply rendered.");
} finally {
  if (browser) await browser.close();
  server.kill();
}
