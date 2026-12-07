"""Operator dashboard — the server shows what it already knows.

Two endpoints behind ``X-Admin-Token`` (``NASIM_ADMIN_TOKEN``; unset ⇒
404, honest): ``GET /internal/stats`` returns the rate-limiter and chat
quota state as JSON, ``GET /internal/dashboard`` renders it as a small
self-contained RTL page. Nothing is stored, nothing new is collected —
this is the limiter/quota snapshot, read-only, with every client
identity masked before it leaves the process (ADR 0019); v1.7.0 adds
process/worker visibility (pid, declared, live heartbeat) and an
honest advisory when declared workers multiply in-process counters
(ADR 0021).
"""

from __future__ import annotations

import os
import secrets
import time
from typing import Annotated, cast

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse

from nasim_api._version import __version__
from nasim_api.deps import chat_engine as resolve_chat_engine
from nasim_api.hardening import mask_identity

router = APIRouter(prefix="/internal", tags=["internal"])

_TOP = 10


def _fa_number(value: int) -> str:
    """Latin digits look wrong inside a Persian sentence — translate."""
    return str(value).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))


def admin_guard(request: Request) -> None:
    """404 when disabled, 401 on a wrong token — both honest Persian."""
    settings = request.app.state.settings
    if not settings.admin_token:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "internal_disabled",
                "message_fa": "داشبورد اپراتور غیرفعال است؛ برای فعال‌سازی، "
                "NASIM_ADMIN_TOKEN را در تنظیمات سرور تنظیم کنید.",
            },
        )
    token = request.headers.get("X-Admin-Token", "")
    if not secrets.compare_digest(token, settings.admin_token):
        raise HTTPException(
            status_code=401,
            detail={"code": "internal_forbidden", "message_fa": "توکن ادمین نامعتبر است."},
        )


def _top_masked(counts: dict[str, int]) -> list[dict[str, object]]:
    ranked = sorted(counts.items(), key=lambda item: item[1], reverse=True)[:_TOP]
    return [{"identity": mask_identity(key), "count": count} for key, count in ranked]


def _stats_payload(request: Request) -> dict[str, object]:
    limiter = request.app.state.limiter
    settings = request.app.state.settings
    snapshot = limiter.snapshot()
    shared_state = bool(getattr(settings, "shared_state_db", None))
    payload: dict[str, object] = {
        "version": __version__,
        "environment": request.app.state.environment,
        "uptime_s": round(time.monotonic() - request.app.state.started_at),
        "process": {
            # one /internal/stats response comes from ONE worker — the pid
            # makes the round-robin (and the multiplication) visible
            "pid": os.getpid(),
            "shared_state": shared_state,
            "workers_declared": settings.workers,
            # None on the in-memory limiter: other processes are invisible
            "workers_live": limiter.live_workers(),
        },
        "limiter": {
            "window_s": limiter.window_seconds,
            "max_requests": limiter.max_requests,
            "active_keys": len(snapshot),
            "total_hits_in_window": sum(snapshot.values()),
            "top": _top_masked(snapshot),
        },
    }
    if settings.workers > 1 and not shared_state:
        payload["advisory_fa"] = (
            f"شمارنده‌ها درون‌فرآیندی‌اند و با {_fa_number(settings.workers)} worker "
            "سهمیه‌ی «۱۰ پیام در روز» و سقف درخواست به همان تعداد ضرب می‌شوند — "
            "برای شمارنده‌ی مشترک، NASIM_SHARED_STATE_DB را تنظیم کنید."
        )
    chat: dict[str, object] = {"enabled": False}
    engine = resolve_chat_engine()  # cached singleton; provider None ⇒ disabled
    if engine.provider is not None:
        quota_view = engine.quota.snapshot()
        spent = cast("dict[str, int]", quota_view["spent_by_identity"])
        chat = {
            "enabled": True,
            "provider": engine.provider.name,
            "model": engine.provider.model,
            "day_fa": quota_view["day_fa"],
            "global_spent": quota_view["global_spent"],
            "global_budget": quota_view["global_budget"],
            "active_identities": len(spent),
            "top_identities": _top_masked(spent),
        }
    payload["chat"] = chat
    return payload


@router.get(
    "/stats",
    operation_id="internal_stats",
    summary="وضعیت rate-limit و سهمیه چت (ادمین)",
    description=(
        "همان شمارنده‌های درون‌فرآیندی که سرویس از قبل دارد — فقط‌خواندنی، "
        "بدون ذخیره‌ی جدید. شناسه‌ها ماسک می‌شوند (IPv4: دو اکتت اول). "
        "نیاز به هدر `X-Admin-Token` با مقدار `NASIM_ADMIN_TOKEN`."
    ),
)
def internal_stats(
    request: Request,
    _admin: Annotated[None, Depends(admin_guard)],
) -> JSONResponse:
    request.app.state.limiter.touch_worker()
    return JSONResponse(_stats_payload(request), headers={"Cache-Control": "no-store"})


_DASHBOARD_HTML = """<!doctype html>
<html lang="fa" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>نسیم — داشبورد اپراتور</title>
<style>
  :root { color-scheme: dark; }
  body { background:#0e1116; color:#dbe2ea; font-family:Vazirmatn,Tahoma,sans-serif;
         margin:0; padding:clamp(1rem,3vw,2.5rem); }
  h1 { font-size:clamp(1.2rem,4vw,1.7rem); }
  .hint { color:#8b98a8; font-size:.9rem; }
  .token-row { margin:1rem 0; display:flex; gap:.5rem; flex-wrap:wrap; }
  input { background:#1a212b; color:#dbe2ea; border:1px solid #2a3442;
          border-radius:.5rem; padding:.5rem .75rem; min-width:14rem; }
  button { background:#2f6f4f; color:#fff; border:0; border-radius:.5rem;
           padding:.5rem 1.1rem; cursor:pointer; }
  .grid { display:grid; gap:1rem; grid-template-columns:repeat(auto-fit,minmax(18rem,1fr)); }
  .card { background:#151b23; border:1px solid #2a3442; border-radius:.75rem;
          padding:1rem; margin-top:1rem; }
  table { width:100%; border-collapse:collapse; margin-top:.5rem; }
  th, td { text-align:right; padding:.35rem .5rem; border-bottom:1px solid #222b36; }
  th { color:#8b98a8; font-weight:600; }
  .warn { background:#2a1e1e; border:1px solid #5a3232; color:#e8b4b4;
          padding:.6rem .9rem; border-radius:.5rem; margin-top:1rem; }
</style>
</head>
<body>
<h1>داشبورد اپراتور نسیم</h1>
<p class="hint">همان شمارنده‌های حافظه‌ی همین فرآیند — فقط‌خواندنی؛ هیچ داده‌ای
اینجا ذخیره نمی‌شود و شناسه‌ها ماسک‌اند. بعد از رفرش صفحه، توکن را دوباره نمی‌خواهیم
(در sessionStorage می‌ماند، هرگز به سرور جز در همین هدر نمی‌رود).</p>
<div class="token-row">
  <input id="tok" type="password" placeholder="X-Admin-Token" autocomplete="off">
  <button id="load">نمایش وضعیت</button>
</div>
<div id="out" aria-live="polite"></div>
<script>
const $ = (id) => document.getElementById(id);
function node(tag, text, className) {
  const item = document.createElement(tag);
  if (text != null) item.textContent = String(text);
  if (className) item.className = className;
  return item;
}
function table(rows) {
  if (!rows.length) return node("p", "— خالی —", "hint");
  const element = node("table");
  const head = element.insertRow();
  head.append(node("th", "شناسه (ماسک)"), node("th", "تعداد"));
  for (const row of rows) {
    element.insertRow().append(node("td", row.identity), node("td", row.count));
  }
  return element;
}
function card(title, ...contents) {
  const section = node("section", null, "card");
  section.append(node("h3", title), ...contents);
  return section;
}
async function load() {
  const token = $("tok").value.trim();
  const out = $("out");
  try {
    const resp = await fetch("/internal/stats", {
      headers: { "X-Admin-Token": token }, cache: "no-store",
    });
    if (!resp.ok) {
      const body = await resp.json().catch(() => null);
      out.replaceChildren(node("div", body?.detail?.message_fa || `HTTP ${resp.status}`, "warn"));
      return;
    }
    sessionStorage.setItem("nasim_admin_token", token);
    const s = await resp.json();
    const grid = node("div", null, "grid");
    const p = (text) => node("p", text);
    grid.append(card("Rate limiter",
      p(`پنجره‌ی ${s.limiter.window_s} ثانیه، سقف ${s.limiter.max_requests} درخواست`),
      p(`کلیدهای فعال: ${s.limiter.active_keys}`),
      p(`ضربه‌ها در پنجره: ${s.limiter.total_hits_in_window}`),
      table(s.limiter.top)));
    grid.append(card("فرآیند و workerها", p(`PID پاسخ‌دهنده: ${s.process.pid}`),
      p(`شمارنده‌ها: ${s.process.shared_state ? "مشترک (SQLite)" : "درون‌فرآیندی"}`),
      p(`worker اعلام‌شده: ${s.process.workers_declared}`),
      p(`worker زنده (۶۰ ثانیه‌ی اخیر): ${s.process.workers_live ?? "نامشخص — درون‌فرآیندی"}`)));
    grid.append(s.chat.enabled ? card("چت با نسیم",
      p(`فراهم‌کننده: ${s.chat.provider} (${s.chat.model})`), p(`روز جلالی: ${s.chat.day_fa}`),
      p(`مصرف کل: ${s.chat.global_spent} از ${s.chat.global_budget}`),
      p(`شناسه‌های فعال: ${s.chat.active_identities}`), table(s.chat.top_identities)) :
      card("چت با نسیم", node("p", "چت غیرفعال است.", "hint")));
    out.replaceChildren(grid);
    if (s.advisory_fa) out.append(node("div", s.advisory_fa, "warn"));
    const minutes = Math.floor(s.uptime_s / 60);
    const up = minutes >= 60
      ? `${Math.floor(minutes / 60)} ساعت ${minutes % 60} دقیقه` : `${minutes} دقیقه`;
    out.append(node("p", `نسخه ${s.version} · محیط ${s.environment} · آپتایم ${up}`, "hint"));
  } catch (error) {
    out.replaceChildren(node("div", `دریافت نشد: ${error.message}`, "warn"));
  }
}
$("load").addEventListener("click", load);
const saved = sessionStorage.getItem("nasim_admin_token");
if (saved) { $("tok").value = saved; load(); }
</script>
</body>
</html>"""


@router.get(
    "/dashboard",
    operation_id="internal_dashboard",
    response_class=HTMLResponse,
    include_in_schema=False,
)
def internal_dashboard(
    request: Request,
    _admin: Annotated[None, Depends(admin_guard)],
) -> HTMLResponse:
    return HTMLResponse(_DASHBOARD_HTML, headers={"Cache-Control": "no-store"})
