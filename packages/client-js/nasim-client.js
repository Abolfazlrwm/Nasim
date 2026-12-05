/* NASIM (نسیم) JS client — v1.4.0, dependency-free, stdlib `fetch` only.
 *
 * The JavaScript twin of the Python `nasim-client`: typed methods over
 * the public /v1 surface, honest Persian error bodies, and SSE chat
 * streaming (meta → delta… → error? → done). Works in Node ≥ 18 and
 * modern browsers. Contract-tested against the real uvicorn socket by
 * scripts/test_client_js.mjs.
 *
 * Example:
 *   import { NasimClient, NasimApiError } from "./nasim-client.js";
 *   const nasim = new NasimClient("http://localhost:8000");
 *   const brief = await nasim.dailyBrief("تهران");
 *   for await (const event of nasim.chatStream("فردا باران می‌آید؟", { city: "تهران" })) {
 *     if (event.type === "delta") process.stdout.write(event.text);
 *   }
 */

/** An API-level error carrying the server's honest Persian body. */
export class NasimApiError extends Error {
  constructor(status, code, messageFa, hintFa = null, requestId = null) {
    super(`[${status}] ${code}: ${messageFa}`);
    this.name = "NasimApiError";
    this.status = status;
    this.code = code;
    this.messageFa = messageFa;
    this.hintFa = hintFa;
    this.requestId = requestId;
  }
}

export class NasimClient {
  constructor(baseUrl = "") {
    this.base = String(baseUrl).replace(/\/+$/, "");
  }

  async #request(method, path, body = null) {
    const init = { method, headers: { Accept: "application/json" } };
    if (body !== null) {
      init.headers["Content-Type"] = "application/json";
      init.body = JSON.stringify(body);
    }
    const resp = await fetch(this.base + path, init);
    const json = await resp.json().catch(() => null);
    if (!resp.ok) {
      const detail = json?.detail ?? {};
      throw new NasimApiError(
        resp.status,
        detail.code ?? "http_error",
        detail.message_fa ?? `خطای HTTP ${resp.status}`,
        detail.hint_fa ?? null,
        detail.request_id ?? null,
      );
    }
    return json;
  }

  #get(path) {
    return this.#request("GET", path);
  }

  #post(path, body) {
    return this.#request("POST", path, body);
  }

  #city(name, province = null) {
    const suffix = province ? `?province=${encodeURIComponent(province)}` : "";
    return encodeURIComponent(name) + suffix;
  }

  // ---- meta ----

  about() {
    return this.#get("/about");
  }

  healthz() {
    return this.#get("/healthz");
  }

  openapi() {
    return this.#get("/openapi.json");
  }

  // ---- cities / weather / air ----

  searchCities(query, limit = null) {
    const params = new URLSearchParams({ q: query });
    if (limit !== null) params.set("limit", String(limit));
    return this.#get(`/v1/cities?${params}`);
  }

  getCity(name, province = null) {
    return this.#get(`/v1/cities/${this.#city(name, province)}`);
  }

  async getWeather(name, days = 3, province = null) {
    return this.#get(`/v1/weather/${this.#city(name, province)}?days=${days}`);
  }

  async getAirQuality(name, province = null) {
    return this.#get(`/v1/air-quality/${this.#city(name, province)}`);
  }

  async getAirAdvice(name, group = "none", province = null) {
    return this.#get(`/v1/air-advice/${this.#city(name, province)}?group=${group}`);
  }

  async alerts(name, province = null) {
    return this.#get(`/v1/alerts/${this.#city(name, province)}`);
  }

  async dailyBrief(name, hour = null, province = null) {
    const suffix = hour !== null ? `?hour=${hour}` : "";
    return this.#get(`/v1/daily-brief/${this.#city(name, province)}${suffix}`);
  }

  async shouldI(name, activity, province = null) {
    const params = new URLSearchParams({ activity });
    return this.#get(`/v1/decisions/should-i/${this.#city(name, province)}?${params}`);
  }

  async whatToWear(name, province = null) {
    return this.#get(`/v1/decisions/what-to-wear/${this.#city(name, province)}`);
  }

  async compareCities(a, b) {
    const params = new URLSearchParams({ a, b });
    return this.#get(`/v1/decisions/compare?${params}`);
  }

  // ---- poetry ----

  async falHafez() {
    return this.#get("/v1/poetry/fal");
  }

  async searchPoems(query, limit = null) {
    const params = new URLSearchParams({ q: query });
    if (limit !== null) params.set("limit", String(limit));
    return this.#get(`/v1/poetry/search?${params}`);
  }

  async poemOfTheDay() {
    return this.#get("/v1/poetry/poem-of-the-day");
  }

  async getGhazal(number) {
    return this.#get(`/v1/poetry/ghazals/${number}`);
  }

  async weatherPoem(name, province = null) {
    return this.#get(`/v1/poetry/weather-poem/${this.#city(name, province)}`);
  }

  // ---- chat (v1.3.0/v1.4.0) ----

  /** One chat exchange; the server spends the daily quota. */
  async chat(message, { city = null, history = null } = {}) {
    const payload = { message };
    if (city) payload.city = city;
    if (history) payload.history = history;
    return this.#post("/v1/chat", payload);
  }

  /** Quota snapshot for this client (peek — spends nothing). */
  async chatQuota() {
    return this.#get("/v1/chat/quota");
  }

  /**
   * Stream «چت با نسیم» over SSE. Yields event dicts:
   *   {type:"meta", provider, model, remaining_today}
   *   {type:"delta", text}
   *   {type:"error", message_fa}   (only on a mid-stream failure)
   *   {type:"done"}
   * HTTP-level failures (429 quota, 503 disabled, 422 validation)
   * throw NasimApiError before any event.
   */
  async *chatStream(message, { city = null, history = null } = {}) {
    const payload = { message };
    if (city) payload.city = city;
    if (history) payload.history = history;
    const resp = await fetch(this.base + "/v1/chat/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
      body: JSON.stringify(payload),
    });
    if (!resp.ok) {
      const json = await resp.json().catch(() => null);
      const detail = json?.detail ?? {};
      throw new NasimApiError(
        resp.status,
        detail.code ?? "http_error",
        detail.message_fa ?? `خطای HTTP ${resp.status}`,
        detail.hint_fa ?? null,
        detail.request_id ?? null,
      );
    }
    if (!resp.body) {
      // no streaming support → plain POST fallback, one delta
      const reply = await this.chat(message, { city, history });
      yield { type: "meta", provider: reply.provider, model: reply.model, remaining_today: reply.remaining_today };
      yield { type: "delta", text: reply.reply_fa };
      yield { type: "done" };
      return;
    }
    const reader = resp.body.getReader();
    const decoder = new TextDecoder("utf-8");
    let buffer = "";
    let eventType = "";
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let index;
      while ((index = buffer.indexOf("\n")) >= 0) {
        const line = buffer.slice(0, index).trim();
        buffer = buffer.slice(index + 1);
        if (line.startsWith("event:")) {
          eventType = line.slice(6).trim();
        } else if (line.startsWith("data:")) {
          let data = {};
          try {
            data = JSON.parse(line.slice(5).trim());
          } catch {
            data = {};
          }
          yield { type: eventType || "message", ...data };
          eventType = "";
        }
      }
    }
  }
}
