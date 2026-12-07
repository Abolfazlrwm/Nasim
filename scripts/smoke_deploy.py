#!/usr/bin/env python3
"""NASIM deploy smoke — the post-deploy checklist, executable (v1.8.0).

docs/deploy-workers.md ends with a curl checklist; this script IS that
checklist, so nobody has to remember it. Stdlib only — runs anywhere
python3 runs, against any reachable deployment:

    python3 scripts/smoke_deploy.py https://nasim.example.com \
        --admin-token "$NASIM_ADMIN_TOKEN"

Exit codes (honest, script-friendly):
    0  every promise held
    1  a promise was broken (health, headers, data, stats shape)
    2  usage error (bad URL, missing/invalid arguments)

The advisory check deliberately WARNS (exit stays 0): a multi-worker
deployment with in-process counters is not broken — it is multiplied,
and the dashboard already says so. This script repeats what the
operator should hear, then moves on.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import re
import sys
import time
import urllib.error
import urllib.request

OK = "✓"
FAIL = "✗"
WARN = "!"


def _get(base: str, path: str, token: str | None = None, timeout: float = 10.0):
    request = urllib.request.Request(
        base.rstrip("/") + path,
        headers={"X-Admin-Token": token} if token else {},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        # keep http.client's case-insensitive headers — uvicorn sends
        # lowercase names and a plain dict would hide every one of them
        return response.status, response.headers, response.read()


def check_healthz(base: str) -> bool:
    """The deployment answers and says what it is."""
    status, _, body = _get(base, "/healthz")
    data = json.loads(body)
    version = data.get("version", "?")
    print(f"  {OK} /healthz → HTTP {status} · نسخه {version}")
    return status == 200 and version != "?"


def check_security_headers(base: str) -> bool:
    """The hardening headers v0.7.0 promised are actually on."""
    _, headers, _ = _get(base, "/healthz")
    expected = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "strict-origin-when-cross-origin",
    }
    broken = [name for name, value in expected.items() if headers.get(name) != value]
    if broken:
        print(f"  {FAIL} هدرهای امنیتی جا افتاده‌اند: {', '.join(broken)}")
        return False
    print(f"  {OK} هدرهای امنیتی ({len(expected)} از {len(expected)})")
    return True


def check_cities(base: str) -> bool:
    """The core data path works end-to-end (no key needed)."""
    status, _, body = _get(base, "/v1/cities?q=" + urllib.request.quote("تهران"))
    data = json.loads(body)
    found = len(data) if isinstance(data, list) else 0
    print(f"  {OK} /v1/cities?q=تهران → HTTP {status} · {found} نتیجه")
    return status == 200 and found > 0


def check_stats(base: str, token: str, probes: int = 3) -> tuple[bool, list[str]]:
    """The operator dashboard speaks, with worker truth included.

    Returns (healthy, warnings). A pid that flips between probes IS
    the multi-worker signal; the advisory is a warning, not a failure.
    """
    pids, warnings, shared = [], [], None
    for _ in range(probes):
        status, _, body = _get(base, "/internal/stats", token=token)
        if status != 200:
            detail = "نامشخص"
            with contextlib.suppress(Exception):
                detail = json.loads(body).get("detail", {}).get("message_fa", "?")
            print(f"  {FAIL} /internal/stats → HTTP {status} ({detail})")
            return False, warnings
        data = json.loads(body)
        process = data.get("process")
        if not isinstance(process, dict):
            print(f"  {FAIL} /internal/stats بدون بلوک process — نسخه‌ی قدیمی؟")
            return False, warnings
        pids.append(process.get("pid"))
        shared = process.get("shared_state")
        live = process.get("workers_live")
        declared = process.get("workers_declared")
        advisory = data.get("advisory_fa")
        if shared is False and declared and declared > 1:
            warnings.append(advisory or "شمارنده‌ها درون‌فرآیندی‌اند و با چند worker ضرب می‌شوند.")
        elif shared is True:
            print(f"  {OK} شمارنده‌ها مشترک‌اند (SQLite) · worker زنده: {live}")
        else:
            print(f"  {OK} شمارنده‌ها درون‌فرآیندی · worker اعلامی: {declared}")
        time.sleep(0.15)
    if len({p for p in pids if p is not None}) > 1:
        print(f"  {OK} چند worker پشت سوکت‌اند — PIDها بین درخواست‌ها می‌چرخند: {pids}")
    else:
        print(f"  {OK} یک فرآیند پاسخ می‌دهد (PID {pids[0] if pids else '?'})")
    if warnings:
        for warning in warnings:
            print(f"  {WARN} {warning}")
    return True, warnings


def _utf8_stdio() -> None:
    """Write Persian output as UTF-8 whatever the console code page is.

    On Windows, a redirected or piped stdout defaults to the ANSI code
    page (cp1252 on most CI runners), which cannot encode Persian and
    crashes ``print`` with ``UnicodeEncodeError``.
    """
    for stream in (sys.stdout, sys.stderr):
        if (
            isinstance(stream, io.TextIOWrapper)
            and stream.encoding.replace("-", "").lower() != "utf8"
        ):
            stream.reconfigure(encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    _utf8_stdio()
    parser = argparse.ArgumentParser(
        description="دود تست استقرار نسیم — چک‌لیست مستندات، اجرایی",
    )
    parser.add_argument("base_url", help="مثال: https://nasim.example.com")
    parser.add_argument(
        "--admin-token",
        default="",
        help="مقدار NASIM_ADMIN_TOKEN (بدون آن، بخش داشبورد صادقانه رد می‌شود)",
    )
    args = parser.parse_args(argv)

    base = args.base_url.strip()
    if not re.match(r"^https?://[^\s]+$", base):
        print(f"  {FAIL} نشانی نامعتبر: {base!r}")
        return 2

    print(f"دود تست استقرار نسیم → {base}")
    healthy = True

    try:
        healthy &= check_healthz(base)
        healthy &= check_security_headers(base)
        healthy &= check_cities(base)
        if args.admin_token:
            stats_ok, _ = check_stats(base, args.admin_token)
            healthy &= stats_ok
        else:
            print(f"  {WARN} بدون --admin-token بخش داشبورد بررسی نشد")
    except urllib.error.HTTPError as error:
        print(f"  {FAIL} HTTP {error.code} روی {error.url}")
        return 1
    except (urllib.error.URLError, TimeoutError) as error:
        print(f"  {FAIL} سرویس در دسترس نیست: {error}")
        return 1

    if healthy:
        print("همه‌ی وعده‌ها سر جایشان است.")
        return 0
    print("یک یا چند وعده شکست — بالا را بخوانید.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
