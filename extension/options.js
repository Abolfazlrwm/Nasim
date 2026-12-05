/* Options page wiring (v1.10.0) — the optional custom origin requests
 * ONLY its own host permission, right when the user saves. */

"use strict";

const $ = (id) => document.getElementById(id);

async function save() {
  const city = $("city").value.trim() || "تهران";
  const unit = document.querySelector('input[name="unit"]:checked').value;
  const rawOrigin = $("origin").value.trim().replace(/\/+$/, "");

  if (rawOrigin) {
    if (!/^https:\/\/[^\s]+$/.test(rawOrigin)) {
      $("status").textContent = "نشانی باید با https شروع شود.";
      $("status").className = "err";
      return;
    }
    // request only this origin — never "all sites"
    const granted = await chrome.permissions.request({
      origins: [rawOrigin + "/*"],
    });
    if (!granted) {
      $("status").textContent = "بدون اجازه‌ی دسترسی، منبع شخصی ذخیره نشد — wttr.in می‌ماند.";
      $("status").className = "err";
      await chrome.storage.sync.remove("apiOrigin");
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
