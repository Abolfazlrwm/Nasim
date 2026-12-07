"use strict";
(() => {
  const $ = (id) => document.getElementById(id);
  const local = ["localhost", "127.0.0.1", "[::1]"].includes(location.hostname);
  const native = ["nasim.local", "appassets.androidplatform.net"].includes(location.hostname);
  const sameHost = !native && (location.protocol === "https:" || (local && location.protocol === "http:"));
  $("origin").value = sameHost ? location.origin : "";
  let endpoint = null;
  let history = [];
  let cityId = null;
  let pending = null;
  let epoch = 0;
  let remaining = 0;
  window.addEventListener("message", (event) => {
    if (event.source === parent && event.data?.type === "nasim-city" && Number.isSafeInteger(event.data.id)) {
      cityId = event.data.id;
    }
  });
  if (parent !== window) parent.postMessage({ type:"nasim-chat-ready" }, "*");
  const tell = (text) => { $("status").textContent = text; };
  async function request(origin, path, body) {
    const controller = new AbortController();
    pending = controller;
    const timer = setTimeout(() => controller.abort(), 45000);
    try {
      const response = await fetch(origin + path, {
        method:body ? "POST" : "GET", credentials:"omit", cache:"no-store", redirect:"error",
        referrerPolicy:"no-referrer", signal:controller.signal,
        headers:body ? { "Content-Type":"application/json" } : {}, body:body ? JSON.stringify(body) : undefined,
      });
      if (!response.ok) {
        const msg = {429:"سهمیه یا سقف درخواست تمام شده است؛ بعداً دوباره تلاش کن.",
          503:"هوش مصنوعی این سرور فعال نیست. مدیر سرور باید ارائه‌دهندهٔ مدل را تنظیم کند.",
          502:"ارائه‌دهندهٔ مدل پاسخ نداد؛ بعداً دوباره تلاش کن."};
        throw new Error(msg[response.status] || `سرور پاسخ معتبر نداد (${response.status}).`);
      }
      return await response.json();
    } finally { clearTimeout(timer); if (pending === controller) pending = null; }
  }
  function originOf(value) {
    const url = new URL(value);
    if ((url.protocol !== "https:" && !(sameHost && url.origin === location.origin)) ||
        url.username || url.password || url.search || url.hash || url.pathname !== "/" || url.hostname.includes("*")) {
      throw new Error("فقط مبدأ HTTPS سرور نسیم را وارد کن، بدون مسیر، کلید یا رمز.");
    }
    return url.origin;
  }
  function errorText(e) {
    if (e instanceof TypeError || e instanceof SyntaxError || e.name === "AbortError") {
      return "اتصال به API نسیم برقرار نشد. نشانی سرور، شبکه و تنظیمات CORS آن را بررسی کن.";
    }
    return e.message;
  }
  $("connect").onclick = async () => {
    if (pending) return;
    $("connect").disabled = true;
    try {
      const origin = originOf($("origin").value.trim());
      tell("در حال بررسی سرور…");
      const quota = await request(origin, "/v1/chat/quota");
      if (!Number.isInteger(quota.remaining_today) || !Number.isInteger(quota.daily_quota)) throw new Error("پاسخ سرور، قرارداد چت نسیم نیست.");
      endpoint = origin; remaining = quota.remaining_today;
      $("host").textContent = endpoint;
      $("pair").hidden = true; $("conversation").hidden = false;
      tell(`اتصال برقرار شد · سهمیهٔ باقی‌مانده: ${remaining.toLocaleString("fa-IR")}`);
      $("message").focus();
    } catch (e) { tell(errorText(e)); } finally { $("connect").disabled = false; }
  };
  function clearHistory() {
    epoch++; pending?.abort(); history = []; $("log").replaceChildren(); $("message").value = "";
  }
  $("clear").onclick = () => { clearHistory(); tell("گفت‌وگو از حافظهٔ این صفحه پاک شد."); };
  $("disconnect").onclick = () => {
    clearHistory(); endpoint = null; $("conversation").hidden = true; $("pair").hidden = false;
    tell("اتصال قطع شد.");
  };
  $("send").onclick = async () => {
    const message = $("message").value.trim();
    if (!endpoint || pending || !message) return;
    const generation = epoch;
    $("send").disabled = true; tell("در انتظار پاسخ مدل…");
    try {
      const payload = { message, history:history.map(({role, content}) => ({ role, content:content.slice(0,400) })).slice(-8) };
      if ($("includeCity").checked && cityId !== null) payload.directory_id = cityId;
      const data = await request(endpoint, "/v1/chat", payload);
      if (epoch !== generation) return;
      if (typeof data.reply_fa !== "string" || !data.reply_fa.trim() || !Number.isInteger(data.remaining_today)) throw new Error("پاسخ مدل قابل خواندن نبود.");
      history.push({role:"user", content:message}, {role:"assistant", content:data.reply_fa});
      history = history.slice(-16);
      $("log").replaceChildren(...history.map((t) => {
        const line = document.createElement("p");
        line.textContent = `${t.role === "user" ? "شما" : "نسیم"}: ${t.content}`;
        return line;
      }));
      $("message").value = ""; remaining = data.remaining_today;
      const model = data.provider === "echo" ? "آزمایشی، نه AI" : `${data.provider} / ${data.model}`;
      tell(`${model} · سهمیهٔ باقی‌مانده: ${remaining.toLocaleString("fa-IR")}`);
    } catch (e) { if (epoch === generation) tell(errorText(e)); } finally { $("send").disabled = false; }
  };
})();
