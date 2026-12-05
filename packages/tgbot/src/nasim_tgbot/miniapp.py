"""Telegram Mini App — the weather card inside Telegram's own webview.

``validate_init_data`` implements Telegram's official WebApp
``initData`` scheme exactly: ``secret_key = HMAC_SHA256("WebAppData",
bot_token)`` and the data hash = ``HMAC_SHA256(secret_key,
"\n".join(sorted "key=value" lines))``. Anything that fails the HMAC,
or whose ``auth_date`` is older than the freshness window, is
rejected — a Mini App must never trust user identity it did not
verify, and we say so in the UI too.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
import urllib.parse

MAX_AUTH_AGE_S = 86400  # one day — replayed initData older than this dies

MINIAPP_HTML = """<!doctype html>
<html lang="fa" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, user-scalable=no">
<title>نسیم — مینی‌اپ تلگرام</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<style>
  :root { --bg:#0e1116; --fg:#dbe2ea; --muted:#8b98a8;
          --card:#151b23; --line:#2a3442; --ok:#2f6f4f; }
  body[data-theme="light"] { --bg:#f2f4f7; --fg:#1a212b;
          --muted:#5a6472; --card:#ffffff; --line:#d7dde5; }
  body { background:var(--bg); color:var(--fg); font-family:Vazirmatn,Tahoma,sans-serif;
         margin:0; padding:clamp(.8rem,3vw,1.5rem); }
  h1 { font-size:clamp(1.1rem,4vw,1.5rem); margin:.2rem 0 1rem; }
  .card { background:var(--card); border:1px solid var(--line); border-radius:.75rem;
          padding:1rem; margin-top:.8rem; }
  .hint { color:var(--muted); font-size:.85rem; }
  input { width:100%; box-sizing:border-box; background:var(--bg); color:var(--fg);
          border:1px solid var(--line); border-radius:.5rem; padding:.55rem .75rem; }
  button { background:var(--ok); color:#fff; border:0; border-radius:.5rem;
           padding:.55rem 1.2rem; cursor:pointer; margin-top:.5rem; }
  .warn { background:#2a1e1e; border:1px solid #5a3232; color:#e8b4b4;
          padding:.6rem .8rem; border-radius:.5rem; margin-top:.8rem; font-size:.9rem; }
  .temp { font-size:clamp(2rem,10vw,3rem); font-weight:700; }
  table { width:100%; border-collapse:collapse; margin-top:.5rem; }
  td { text-align:right; padding:.3rem .2rem; border-bottom:1px solid var(--line); }
</style>
</head>
<body data-theme="dark">
<h1>🌤 نسیم — مینی‌اپ</h1>
<div id="user" class="hint">در حال بررسی هویت تلگرام…</div>
<div class="card">
  <label class="hint" for="city">شهر</label>
  <input id="city" placeholder="مثلاً تهران، شیراز، مشهد">
  <button id="go">نمایش وضعیت</button>
</div>
<div id="out"></div>
<script>
const tg = window.Telegram?.WebApp;
const $ = (id) => document.getElementById(id);
const fa = (v) => String(v).replace(/[0-9.]/g, (c) => c === "." ? "٫" : "۰۱۲۳۴۵۶۷۸۹"[c]);

if (tg) {
  tg.ready(); tg.expand();
  const tp = tg.themeParams || {};
  if (tp.bg_color) document.body.style.background = tp.bg_color;
  if (tp.text_color) document.body.style.color = tp.text_color;
  if (tp.bg_color && tp.text_color) {
    // trust the theme only for looks — identity comes from the HMAC check
    document.body.dataset.theme = "telegram";
  }
}

async function checkIdentity() {
  if (!tg || !tg.initData) {
    $("user").textContent =
      "خارج از تلگرام باز شده — هویتی برای بررسی نیست؛ جست‌وجوی شهر کار می‌کند.";
    return;
  }
  const resp = await fetch("/bot/miniapp/auth", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ init_data: tg.initData }),
  });
  const data = await resp.json();
  $("user").textContent = data.valid
    ? "کاربر تلگرام تأیید شد: " + (data.user?.first_name || "ناشناس")
    : (data.message_fa || "هویت تلگرام تأیید نشد.");
}

async function load() {
  const name = $("city").value.trim();
  const out = $("out");
  if (!name) { out.innerHTML = '<div class="warn">نام شهر را بنویسید.</div>'; return; }
  out.innerHTML = "<p class='hint'>در حال دریافت…</p>";
  try {
    const resp = await fetch("/v1/weather/" + encodeURIComponent(name));
    const body = await resp.json().catch(() => null);
    if (!resp.ok || !body) {
      const msg = (body?.detail?.message_fa) || ("HTTP " + resp.status);
      out.innerHTML = '<div class="warn">' + msg + "</div>";
      return;
    }
    const c = body.current, t = body.daily?.[0];
    out.innerHTML = `
      <div class="card">
        <div class="temp">${fa(c.temperature_c)}°</div>
        <p>${c.condition?.label_fa || ""} · احساس واقعی ${fa(c.apparent_temperature_c)}°</p>
        <table>
          <tr><td>رطوبت</td><td>${fa(c.humidity_pct)}٪</td></tr>
          <tr><td>باد</td><td>${fa(c.wind_kmh)} km/h</td></tr>
          ${t ? `<tr><td>امروز</td><td>${fa(t.temperature_min_c)}° تا
              ${fa(t.temperature_max_c)}°</td></tr>` : ""}
        </table>
        <p class="hint">برآورد مدل Open-Meteo است، نه ایستگاه زمینی.</p>
      </div>`;
  } catch (error) {
    out.innerHTML = '<div class="warn">دریافت نشد: ' + error.message + "</div>";
  }
}

$("go").addEventListener("click", load);
$("city").addEventListener("keydown", (e) => { if (e.key === "Enter") load(); });
checkIdentity();
</script>
</body>
</html>"""


def validate_init_data(
    init_data: str,
    bot_token: str,
    *,
    max_age_s: int = MAX_AUTH_AGE_S,
    now: float | None = None,
) -> dict[str, object] | None:
    """Return the verified user dict, or ``None`` for ANY failure.

    Implements the official scheme: hash = HMAC_SHA256(HMAC_SHA256(
    b"WebAppData", bot_token), "\\n".join(sorted k=v lines)). The
    ``hash`` field itself is excluded from the signed payload, then
    compared with ``hmac.compare_digest``. Stale ``auth_date`` (older
    than ``max_age_s``) is rejected — replayed identities are not
    identities.
    """
    try:
        pairs = urllib.parse.parse_qsl(init_data, keep_blank_values=True)
        received_hash = dict(pairs).get("hash", "")
        if not received_hash:
            return None
        signed = "\n".join(f"{key}={value}" for key, value in sorted(pairs) if key != "hash")
        secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
        expected = hmac.new(secret, signed.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, received_hash):
            return None
        fields = dict(pairs)
        auth_date = int(fields.get("auth_date", "0"))
        moment = time.time() if now is None else now
        if auth_date <= 0 or moment - auth_date > max_age_s:
            return None
        user = json.loads(fields.get("user", "{}"))
        if not isinstance(user, dict) or "id" not in user:
            return None
        return user
    except (ValueError, json.JSONDecodeError):
        return None
