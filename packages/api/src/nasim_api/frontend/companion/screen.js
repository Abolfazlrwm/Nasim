"use strict";
(() => {
  const { cities, poems } = window.NasimCatalog;
  const M = window.NasimCompanion;
  const $ = (id) => document.getElementById(id);
  const number = new Intl.NumberFormat("fa-IR", { maximumFractionDigits: 1 });
  const n = (value) => M.numeric(value) ? number.format(value) : "—";
  const day = new Intl.DateTimeFormat("fa-IR", { timeZone:"Asia/Tehran", weekday:"long", month:"short", day:"numeric" });
  const stamp = new Intl.DateTimeFormat("fa-IR", { timeZone:"Asia/Tehran", month:"short", day:"numeric", hour:"2-digit", minute:"2-digit" });
  const prefix = "nasim.companion.1.";
  function read(key, fallback) {
    try { return JSON.parse(localStorage.getItem(prefix + key)) ?? fallback; } catch { return fallback; }
  }
  function save(key, value) {
    try { localStorage.setItem(prefix + key, JSON.stringify(value)); } catch { /* still usable in memory */ }
  }
  const catalogById = new Map(cities.map((c) => [c.id, c]));
  let city = catalogById.get(read("city", null)) || cities[0];
  const storedStars = read("favorites", []);
  let favorites = Array.isArray(storedStars) ? [...new Set(storedStars.filter((id) => catalogById.has(id)))] : [];
  let controller;
  let generation = 0;
  function node(tag, label) {
    const el = document.createElement(tag);
    if (label != null) el.textContent = label;
    return el;
  }
  function listCities() {
    const matches = M.search(cities, $("search").value);
    const options = matches.map((c) => new Option(`${c.name_fa} · ${c.province_fa} · ${c.county_fa}`, String(c.id)));
    options.unshift(new Option(matches.length ? "یک شهر انتخاب کنید" : "شهری پیدا نشد", ""));
    $("cities").replaceChildren(...options);
    $("cities").value = matches.some((c) => c.id === city.id) ? String(city.id) : "";
  }
  const pageSize = 4;
  let savedPage = 0;
  let expiryTimer;
  function renderSavedBoard() {
    clearTimeout(expiryTimer);
    if (!$("savedBoard").open || document.hidden) return;
    const now = Date.now();
    let nextExpiry = Infinity;
    const pages = Math.ceil(favorites.length / pageSize);
    savedPage = Math.min(Math.max(0, savedPage), Math.max(0, pages - 1));
    const start = savedPage * pageSize;
    const cards = favorites.slice(start, start + pageSize).map((id) => {
      const c = catalogById.get(id);
      const card = node("article");
      card.append(node("h3", c.name_fa), node("small", `${c.province_fa} · ${c.county_fa}`));
      if (!M.numeric(c.lat) || !M.numeric(c.lon)) {
        card.append(node("p", "مختصات مستند ندارد؛ پیش‌بینی در دسترس نیست."));
        return card;
      }
      for (const kind of ["weather", "air"]) {
        const record = M.cacheEntry(kind, read(`${kind}.${id}`, null), now);
        const label = kind === "weather" ? "دما" : "شاخص هوای آمریکا";
        if (!record) {
          card.append(node("p", `${label}: دادهٔ ذخیره‌شده ندارد`));
          continue;
        }
        const value = kind === "weather" ? `${n(record.value.temp)}°` : n(record.value.aqi);
        const received = node("time", `دریافت ${stamp.format(record.at)}`);
        received.dateTime = new Date(record.at).toISOString();
        card.append(node("p", `${label}: ${value}`), received);
        nextExpiry = Math.min(nextExpiry, record.at + M.CACHE_LIFETIME);
      }
      return card;
    });
    $("savedRows").replaceChildren(...(cards.length ? cards : [node("p", "برای مقایسه، ابتدا یک شهر را نشان کنید.")]));
    $("savedPages").hidden = pages < 2;
    $("savedPrev").disabled = savedPage === 0;
    $("savedNext").disabled = savedPage + 1 >= pages;
    $("savedPage").textContent = pages > 1 ? `صفحهٔ ${n(savedPage + 1)} از ${n(pages)}` : "";
    if (Number.isFinite(nextExpiry)) expiryTimer = setTimeout(renderSavedBoard, Math.max(1, nextExpiry - Date.now()));
  }
  function stars() {
    const active = favorites.includes(city.id);
    $("star").setAttribute("aria-pressed", String(active));
    $("star").textContent = active ? "★ حذف نشان شهر" : "☆ نشان کردن شهر";
    $("favorites").replaceChildren(...favorites.map((id) => {
      const c = catalogById.get(id);
      const button = node("button", c.name_fa);
      button.title = c.province_fa;
      button.addEventListener("click", () => select(id));
      return button;
    }));
    renderSavedBoard();
  }
  function select(id) {
    if (!catalogById.has(id)) return;
    city = catalogById.get(id);
    save("city", id);
    $("search").value = "";
    listCities();
    refresh(false);
  }
  function paint(kind, value, recent = false) {
    if (kind === "air") {
      $("aqi").textContent = n(value?.aqi);
      $("category").textContent = value ? M.category(value.aqi) : "";
      return;
    }
    const walk = recent && value?.walk;
    $("walk").textContent = walk
      ? `${day.format(new Date(walk.time.slice(0, 10) + "T12:00:00Z"))}، ساعت ${new Intl.NumberFormat("fa-IR", { minimumIntegerDigits: 2 }).format(Number(walk.time.slice(11, 13)))}:۰۰ به وقت ایران · ${n(walk.temperature)}° · بارش ${n(walk.rain)}٪`
      : recent ? "در داده‌های موجود، ساعتی مطابق معیارها پیدا نشد." : "برای پیشنهاد ساعت، پیش‌بینی تازه لازم است.";
    $("temp").textContent = value ? `${n(value.temp)}°` : "—";
    $("conditions").textContent = value ? `رطوبت ${n(value.humidity)}٪ · باد ${n(value.wind)} کیلومتر/ساعت` : "";
    const cards = (value?.days ?? []).map((row) => {
      const card = node("article");
      card.append(node("strong", day.format(new Date(row.date + "T12:00:00Z"))),
        node("p", `کمینه ${n(row.min)}° · بیشینه ${n(row.max)}°`), node("p", `احتمال بارش ${n(row.rain)}٪`));
      return card;
    });
    $("forecast").replaceChildren(...(cards.length ? cards : [node("p", "پیش‌بینی در دسترس نیست.")]));
  }
  async function load(kind, current, token, force, signal) {
    const key = `${kind}.${current.id}`;
    const cached = M.cacheEntry(kind, read(key, null));
    const status = $(kind === "air" ? "airStatus" : "weatherStatus");
    paint(kind, cached?.value);
    if (!force && cached && Date.now() - cached.at < 10 * 60000) {
      paint(kind, cached.value, true);
      status.textContent = `از حافظهٔ دستگاه · دریافت ${stamp.format(cached.at)}`;
      return;
    }
    status.textContent = cached ? "نمایش آخرین داده؛ در حال تازه‌سازی…" : "در حال دریافت…";
    try {
      const response = await fetch(M.endpoint(kind, current), { signal, credentials:"omit", redirect:"error" });
      if (!response.ok) throw new Error("upstream unavailable");
      const value = M.parse(kind, await response.json());
      if (token !== generation) return;
      const at = Date.now();
      save(key, { at, value });
      if (favorites.includes(current.id)) renderSavedBoard();
      paint(kind, value, true);
      status.textContent = `به‌روز شد · دریافت ${stamp.format(at)}`;
    } catch {
      if (token !== generation) return;
      status.textContent = cached ? `دریافت نشد؛ دادهٔ ذخیره‌شده از ${stamp.format(cached.at)}` : "داده‌ای دریافت نشد. اتصال را بررسی و دوباره تلاش کنید.";
    }
  }
  function shareCity() {
    $("chatFrame").contentWindow?.postMessage({ type:"nasim-city", id:city.admin_id }, "*");
  }
  window.addEventListener("message", (event) => {
    if (event.source === $("chatFrame").contentWindow && event.data?.type === "nasim-chat-ready") shareCity();
  });
  async function refresh(force) {
    shareCity();
    controller?.abort();
    const request = new AbortController();
    controller = request;
    const token = ++generation;
    const current = city;
    $("cityName").textContent = `${current.name_fa} · ${current.province_fa}`;
    $("refresh").disabled = true;
    stars();
    if (!M.numeric(current.lat) || !M.numeric(current.lon)) {
      paint("weather", null);
      paint("air", null);
      $("weatherStatus").textContent = "شهر در فهرست است؛ مختصات مستند برای پیش‌بینی موجود نیست.";
      $("airStatus").textContent = "بدون مختصات شهر، شاخص هوا نمایش داده نمی‌شود.";
      return;
    }
    const timeout = setTimeout(() => request.abort(), 12000);
    try { await Promise.all(["weather", "air"].map((k) => load(k, current, token, force, request.signal))); }
    finally { clearTimeout(timeout); if (generation === token) $("refresh").disabled = false; }
  }
  let displayedPoem = null;
  function updatePassageLink() {
    const verse = Number($("shareVerse").value) || null;
    $("passageUrl").value = displayedPoem ? M.passageLink(displayedPoem, verse) : "";
    $("passageFeedback").textContent = "";
  }
  function selectLink() {
    $("passageUrl").focus();
    $("passageUrl").select();
    $("passageFeedback").textContent = "پیوند انتخاب شد؛ آن را دستی کپی کنید.";
  }
  $("shareVerse").addEventListener("change", updatePassageLink);
  $("copyPassage").addEventListener("click", async () => {
    const link = $("passageUrl").value;
    try {
      await navigator.clipboard.writeText(link);
      if ($("passageUrl").value === link) $("passageFeedback").textContent = "پیوند کپی شد.";
    } catch {
      if ($("passageUrl").value === link) selectLink();
    }
  });
  $("sendPassage").hidden = typeof navigator.share !== "function";
  $("sendPassage").addEventListener("click", async () => {
    const url = $("passageUrl").value;
    try {
      await navigator.share({ title: "دیوان حافظ · نسیم", url });
    } catch (error) {
      if (error.name !== "AbortError" && $("passageUrl").value === url) selectLink();
    }
  });
  function showPoem(poem, selectedVerse = null) {
    displayedPoem = poem;
    $("passageShare").open = false;
    $("passageShare").hidden = !poem;
    if (!poem) {
      $("shareVerse").replaceChildren();
      updatePassageLink();
      $("verses").replaceChildren();
      $("poemTitle").textContent = `شمارهٔ غزل باید از ۱ تا ${n(poems.length)} باشد.`;
      return;
    }
    $("shareVerse").replaceChildren(new Option("غزل کامل", ""), ...poem.couplets.map((pair, i) =>
      new Option(`بیت ${n(i + 1)} · ${pair[0]}`, String(i + 1))));
    $("shareVerse").value = selectedVerse === null ? "" : String(selectedVerse);
    updatePassageLink();
    $("poemNumber").value = poem.id;
    $("poemTitle").textContent = `غزل ${n(poem.id)} حافظ`;
    $("verses").replaceChildren(...poem.couplets.map((pair, index) => {
      const line = node("p");
      if (index + 1 === selectedVerse) {
        line.className = "selected-verse";
        line.tabIndex = -1;
        line.append(node("small", `بیت ${n(selectedVerse)}`));
      }
      line.append(...pair.map((part) => node("span", part)));
      return line;
    }));
  }
  function openVerse(poemId, verse) {
    const poem = poems.find((entry) => entry.id === poemId);
    if (!poem || !Number.isInteger(verse) || verse < 1 || verse > poem.couplets.length) return;
    showPoem(poem, verse);
    $("verses").querySelector(".selected-verse").focus();
  }
  document.addEventListener("nasim:read-verse", ({ detail }) => {
    if (detail) openVerse(detail.poemId, detail.verse);
  });

  const hitsPerPage = 6;
  let findVerses;
  let hits = [];
  let firstHit = 0;
  function paintHits() {
    const page = hits.slice(firstHit, firstHit + hitsPerPage);
    $("verseHits").replaceChildren(...page.map(({ poemId, verse, line }) => {
      const button = node("button");
      button.type = "button";
      button.append(node("small", `غزل ${n(poemId)} · بیت ${n(verse)}`), node("span", line));
      button.addEventListener("click", () => openVerse(poemId, verse));
      const item = node("li");
      item.append(button);
      return item;
    }));
    $("verseStatus").textContent = hits.length
      ? `نتیجهٔ ${n(firstHit + 1)} تا ${n(firstHit + page.length)} از ${n(hits.length)} بیت`
      : "بیتی پیدا نشد. بخش کوتاه‌تری از همان مصرع را امتحان کنید.";
    $("versePages").hidden = hits.length <= hitsPerPage;
    $("prevVerses").disabled = firstHit === 0;
    $("nextVerses").disabled = firstHit + page.length >= hits.length;
  }
  function resetVerseSearch() {
    hits = [];
    firstHit = 0;
    $("verseHits").replaceChildren();
    $("versePages").hidden = true;
    $("verseStatus").textContent = "";
  }
  $("verseQuery").addEventListener("input", resetVerseSearch);
  $("verseSearch").addEventListener("submit", (event) => {
    event.preventDefault();
    const query = $("verseQuery").value.trim();
    if (!query) {
      resetVerseSearch();
      $("verseStatus").textContent = "واژه یا بخشی از یک مصرع را بنویسید.";
      $("verseQuery").focus();
      return;
    }
    findVerses ??= M.createVerseFinder(poems);
    hits = findVerses(query);
    firstHit = 0;
    paintHits();
  });
  for (const [id, direction] of [["prevVerses", -1], ["nextVerses", 1]]) {
    $(id).addEventListener("click", () => {
      firstHit += direction * hitsPerPage;
      paintHits();
      $("verseHits").querySelector("button")?.focus();
    });
  }
  $("savedBoard").addEventListener("toggle", renderSavedBoard);
  document.addEventListener("visibilitychange", renderSavedBoard);
  $("savedPrev").addEventListener("click", () => {
    savedPage--;
    renderSavedBoard();
  });
  $("savedNext").addEventListener("click", () => {
    savedPage++;
    renderSavedBoard();
  });
  $("search").addEventListener("input", listCities);
  $("cities").addEventListener("change", () => select(Number($("cities").value)));
  $("star").addEventListener("click", () => {
    favorites = favorites.includes(city.id) ? favorites.filter((id) => id !== city.id) : [...favorites, city.id];
    save("favorites", favorites); stars();
  });
  $("refresh").addEventListener("click", () => refresh(true));
  $("readPoem").addEventListener("click", () => showPoem(poems.find((p) => p.id === Number($("poemNumber").value))));
  $("today").addEventListener("click", () => showPoem(poems[M.todayPoem(poems.length)]));
  if ("serviceWorker" in navigator && (location.protocol === "https:" || location.hostname === "localhost" || location.hostname === "127.0.0.1")
      && !["nasim.local", "appassets.androidplatform.net"].includes(location.hostname)) {
    navigator.serviceWorker.register("./worker.js").catch(() => {});
  }
  $("search").value = (new URLSearchParams(location.hash.slice(1)).get("q") || "").slice(0,80);
  function followPassage() {
    const target = M.readPassage(location.hash, poems);
    if (target.kind === "absent") {
      showPoem(poems[M.todayPoem(poems.length)]);
    } else if (target.kind === "invalid") {
      showPoem(null);
      $("poemNumber").value = "";
      $("poemTitle").textContent = "این پیوند به غزل یا بیت موجودی نمی‌رسد. یک شمارهٔ غزل انتخاب کنید.";
      $("poemTitle").focus();
    } else {
      showPoem(target.poem, target.verse);
      ($("verses").querySelector(".selected-verse") || $("poemTitle")).focus();
    }
  }
  window.addEventListener("hashchange", followPassage);
  listCities(); followPassage(); refresh(false);
})();
