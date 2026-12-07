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

// Linear scan instead of /\/+$/, which backtracks quadratically on long
// runs of slashes that are not at the end of the string.
function stripTrailingSlashes(value) {
  let end = value.length;
  while (end > 0 && value[end - 1] === "/") end -= 1;
  return value.slice(0, end);
}

export class NasimClient {
  constructor(baseUrl = "") {
    this.base = stripTrailingSlashes(String(baseUrl));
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

  #query(fields) {
    const params = new URLSearchParams();
    for (const [key, value] of Object.entries(fields)) {
      if (value !== null && value !== undefined) params.set(key, String(value));
    }
    const encoded = params.toString();
    return encoded ? `?${encoded}` : "";
  }

  #city(name, province = null, fields = {}) {
    return encodeURIComponent(name) + this.#query({ province, ...fields });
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

  searchDirectory(query = "", { province = null, hasCoordinates = null, offset = 0, limit = 50 } = {}) {
    return this.#get("/v1/cities/directory" + this.#query({
      q: query, province, has_coordinates: hasCoordinates, offset, limit,
    }));
  }

  getDirectoryCity(adminId) {
    return this.#get(`/v1/cities/directory/${encodeURIComponent(adminId)}`);
  }

  getCity(name, province = null) {
    return this.#get(`/v1/cities/${this.#city(name, province)}`);
  }

  async getWeather(name, days = 3, province = null) {
    return this.#get(`/v1/weather/${this.#city(name, province, { days })}`);
  }

  async getAirQuality(name, province = null) {
    return this.#get(`/v1/air-quality/${this.#city(name, province)}`);
  }

  async getAirAdvice(name, group = "none", province = null) {
    return this.#get(`/v1/air-advice/${this.#city(name, province, { group })}`);
  }

  async alerts(name, province = null) {
    return this.#get(`/v1/alerts/${this.#city(name, province)}`);
  }

  async dailyBrief(name, options = {}, legacyProvince = null) {
    // Older clients accepted a numeric hour, which the API never used.
    // Preserve that call shape but send only parameters the route supports.
    const settings = options !== null && typeof options === "object" ? options : {};
    const { day = null, group = null, includeText = null, province = legacyProvince } = settings;
    return this.#get(`/v1/daily-brief/${this.#city(name, province, {
      day, group, include_text: includeText,
    })}`);
  }

  async shouldI(name, activity, province = null) {
    return this.#get(`/v1/decisions/should-i/${this.#city(name, province, { activity })}`);
  }

  async whatToWear(name, province = null) {
    return this.#get(`/v1/decisions/what-to-wear/${this.#city(name, province)}`);
  }

  async compareCities(a, b) {
    const params = new URLSearchParams({ a, b });
    return this.#get(`/v1/decisions/compare?${params}`);
  }

  // ---- poetry ----

  drawVerse(previous = null) {
    return this.#post("/v1/poetry/draw", { previous });
  }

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
  async chat(message, { city = null, directoryId = null, history = null } = {}) {
    const payload = { message };
    if (city) payload.city = city;
    if (directoryId !== null) payload.directory_id = directoryId;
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
  async *chatStream(message, { city = null, directoryId = null, history = null } = {}) {
    const payload = { message };
    if (city) payload.city = city;
    if (directoryId !== null) payload.directory_id = directoryId;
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
      // The server may have spent quota already. Retrying as a second POST
      // would bill the same user action twice.
      throw new NasimApiError(resp.status, "stream_unavailable", "جریان پاسخ در دسترس نیست؛ پیام دوباره ارسال نشد.");
    }
    const reader = resp.body.getReader();
    const decoder = new TextDecoder("utf-8");
    let buffer = "";
    let eventType = "";
    let finished = false;
    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) { finished = true; break; }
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
              throw new NasimApiError(resp.status, "invalid_stream", "قالب پاسخ جریانی نامعتبر است.");
            }
            yield { type: eventType || "message", ...data };
            eventType = "";
          }
        }
      }
    } finally {
      if (!finished) await reader.cancel().catch(() => {});
      reader.releaseLock();
    }
  }
}
