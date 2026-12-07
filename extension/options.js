/* Options page wiring (v1.10.0) — the optional custom origin requests
 * ONLY its own host permission, right when the user saves. */

"use strict";

const $ = (id) => document.getElementById(id);

function validatedOrigin(value) {
  const url = new URL(value);
  if (url.protocol !== "https:" || url.username || url.password || url.pathname !== "/"
      || url.search || url.hash || url.hostname.includes("*")) throw new Error("invalid origin");
  return url.origin;
}

// Linear scan: /\/+$/ backtracks quadratically on long runs of slashes.
function stripTrailingSlashes(value) {
  let end = value.length;
  while (end > 0 && value[end - 1] === "/") end -= 1;
  return value.slice(0, end);
}

async function save() {
  const city = $("city").value.trim() || "تهران";
  const unit = document.querySelector('input[name="unit"]:checked').value;
  let rawOrigin = stripTrailingSlashes($("origin").value.trim());

  if (rawOrigin) {
    try {
      rawOrigin = validatedOrigin(rawOrigin);
    } catch {
      $("status").textContent = "فقط مبدأ HTTPS را وارد کنید؛ بدون مسیر، رمز یا الگوی دامنه.";
      $("status").className = "err";
      return;
    }
    // request only this origin — never "all sites"
    const granted = await chrome.permissions.request({
      origins: [rawOrigin + "/*"],
    });
    if (!granted) {
      $("status").textContent = "بدون اجازه‌ی دسترسی، تنظیمات قبلی حفظ شد.";
      $("status").className = "err";
      return;
    }
  } else {
    await chrome.storage.sync.remove("apiOrigin");
  }

  await chrome.storage.sync.set({ city, unit, apiOrigin: rawOrigin || "" });
  $("status").textContent = "ذخیره شد ✓";
  $("status").className = "ok";
}

async function restore() {
  const { city = "تهران", unit = "c", apiOrigin = "" } =
    (await chrome.storage.sync.get(["city", "unit", "apiOrigin"])) || {};
  $("city").value = city;
  $("origin").value = apiOrigin;
  const radio = document.querySelector(`input[name="unit"][value="${unit}"]`);
  if (radio) radio.checked = true;
}

if (typeof chrome !== "undefined" && chrome.storage) {
  $("save").addEventListener("click", save);
  restore();
}
