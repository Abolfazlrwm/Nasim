/* nasim sync client (v1.0.0) — accounts & cloud sync against the
 * user's OWN Supabase project, entered in the PWA settings. The NASIM
 * API never sees an identity: the browser talks to Supabase directly
 * with plain fetch (no SDK, no CDN — see ADR 0014). The anon key is
 * public-safe because every row is guarded by RLS (auth.uid() only).
 *
 * Transport-only module: merge policy lives in app.js so this stays
 * testable in Node with a fake fetch (scripts/test_sync_client.mjs). */

(function (global) {
  "use strict";

  var SESSION_KEY = "nasim.session.v1";
  var CONNECTION_KEY = "nasim.sync.v1"; // {url, apikey} — anon values, not secrets

  function NasimSyncError(message_fa, code) {
    this.name = "NasimSyncError";
    this.message_fa = message_fa;
    this.code = code || "sync_error";
    this.message = message_fa;
  }
  NasimSyncError.prototype = Object.create(Error.prototype);

  function stripTrailingSlashes(value) {
    var end = value.length;
    while (end > 0 && value.charAt(end - 1) === "/") end -= 1;
    return value.slice(0, end);
  }

  function normalizeUrl(url) {
    var trimmed = stripTrailingSlashes(String(url || "").trim());
    if (!trimmed) throw new NasimSyncError("آدرس پروژه را وارد کنید", "no_url");
    if (!/^https:\/\/[a-z0-9-]+\.supabase\.co$/i.test(trimmed)) {
      throw new NasimSyncError(
        "آدرس باید مانند https://xxxx.supabase.co باشد", "bad_url",
      );
    }
    return trimmed;
  }

  function createSyncClient(options) {
    var url = normalizeUrl(options.url);
    var apikey = String(options.apikey || "").trim();
    if (!apikey) throw new NasimSyncError("کلید عمومی (anon key) را وارد کنید", "no_key");
    var doFetch = options.fetchImpl || (typeof fetch === "function" ? fetch : null);
    if (!doFetch) throw new NasimSyncError("fetch در دسترس نیست", "no_fetch");
    var storage = options.storage || (typeof localStorage !== "undefined" ? localStorage : null);
    if (!storage) throw new NasimSyncError("storage در دسترس نیست", "no_storage");
    var now = options.now || function () { return Date.now(); };

    function headers(extra) {
      var base = { apikey: apikey, "Content-Type": "application/json" };
      var session = loadSession();
      if (session && session.access_token) {
        base.Authorization = "Bearer " + session.access_token;
      }
      for (var k in extra || {}) base[k] = extra[k];
      return base;
    }

    function loadSession() {
      try {
        var raw = storage.getItem(SESSION_KEY);
        return raw ? JSON.parse(raw) : null;
      } catch (e) {
        return null;
      }
    }

    function saveSession(session) {
      if (session) storage.setItem(SESSION_KEY, JSON.stringify(session));
      else storage.removeItem(SESSION_KEY);
    }

    async function request(path, body, extraHeaders, method) {
      var resp;
      try {
        resp = await doFetch(url + path, {
          method: method || "POST",
          headers: headers(extraHeaders),
          body: body === undefined ? undefined : JSON.stringify(body),
        });
      } catch (e) {
        throw new NasimSyncError(
          "اتصال به سرویس حساب برقرار نشد؛ اینترنت یا آدرس پروژه را بررسی کنید",
          "network",
        );
      }
      var payload = null;
      try { payload = await resp.json(); } catch (e) { /* empty body is fine */ }
      if (!resp.ok) {
        var detail = (payload && (payload.msg || payload.message || payload.error_description)) || "";
        var code = (payload && (payload.error || payload.code)) || "http_" + resp.status;
        throw new NasimSyncError(authMessageFa(resp.status, detail, code), code);
      }
      return payload;
    }

    function authMessageFa(status, detail, code) {
      if (status === 400 && /invalid login credentials/i.test(detail)) {
        return "ایمیل یا گذرواژه درست نیست";
      }
      if (status === 400 && /confirm/i.test(detail)) {
        return "اول ایمیل خود را تأیید کنید؛ لینک در صندوق ورودی است";
      }
      if (status === 422 && /password/i.test(detail)) {
        return "گذرواژه کوتاه است؛ حداقل ۶ نویسه بگذارید";
      }
      if (status === 422 && /email/i.test(detail)) {
        return "این ایمیل معتبر نیست یا قبلاً ثبت شده است";
      }
      if (status === 401) return "نشست منقضی شده؛ دوباره وارد شوید";
      if (status === 404) return "جدول nasim_prefs پیدا نشد — SQL راه‌اندازی را اجرا کنید";
      return "خطای سرویس حساب (" + code + ")";
    }

    function sessionFromAuth(data, fallbackEmail) {
      if (!data || !data.access_token) return null;
      return {
        access_token: data.access_token,
        refresh_token: data.refresh_token,
        expires_at: now() + (data.expires_in || 3600) * 1000,
        user_id: data.user && data.user.id,
        email: (data.user && data.user.email) || fallbackEmail || null,
      };
    }

    async function ensureFresh() {
      var session = loadSession();
      if (!session) return null;
      if (session.expires_at - 60 * 1000 > now()) return session;
      try {
        var resp = await doFetch(url + "/auth/v1/token?grant_type=refresh_token", {
          method: "POST",
          headers: { apikey: apikey, "Content-Type": "application/json" },
          body: JSON.stringify({ refresh_token: session.refresh_token }),
        });
        var data = await resp.json();
        if (!resp.ok || !data.access_token) throw new Error("refresh failed");
        var fresh = sessionFromAuth(data, session.email);
        saveSession(fresh);
        return fresh;
      } catch (e) {
        saveSession(null); // stale refresh token — force a clean re-login
        return null;
      }
    }

    async function signUp(email, password) {
      var data = await request("/auth/v1/signup", { email: email, password: password });
      var session = sessionFromAuth(data, email);
      if (session) { saveSession(session); return { status: "signed_in" }; }
      // Email confirmation enabled — no session until the link is clicked.
      return { status: "confirm_email" };
    }

    async function signIn(email, password) {
      var data = await request(
        "/auth/v1/token?grant_type=password",
        { email: email, password: password },
      );
      var session = sessionFromAuth(data, email);
      if (!session) throw new NasimSyncError("ورود ناموفق بود", "no_session");
      saveSession(session);
      return session;
    }

    async function pull() {
      var session = await ensureFresh();
      if (!session) throw new NasimSyncError("برای همگام‌سازی وارد شوید", "not_signed_in");
      var rows = await request(
        "/rest/v1/nasim_prefs?select=prefs&user_id=eq." + encodeURIComponent(session.user_id),
        undefined,
        { Accept: "application/json" },
        "GET",
      );
      if (!Array.isArray(rows) || rows.length === 0) return null;
      return rows[0].prefs || null;
    }

    async function push(prefs) {
      var session = await ensureFresh();
      if (!session) throw new NasimSyncError("برای همگام‌سازی وارد شوید", "not_signed_in");
      await request(
        "/rest/v1/nasim_prefs",
        [{ user_id: session.user_id, prefs: prefs, updated_at: new Date(now()).toISOString() }],
        { Prefer: "resolution=merge-duplicates" },
      );
      return true;
    }

    async function signOut() { saveSession(null); }

    /* Push subscription rows (v1.1.0) — the sender runs in the user's
     * own project (ADR 0015); rows are RLS-guarded like nasim_prefs. */

    async function saveSubscription(sub) {
      const session = await ensureFresh();
      if (!session) throw new NasimSyncError("برای ثبت push وارد شوید", "not_signed_in");
      await request(
        "/rest/v1/nasim_push_subscriptions",
        [Object.assign({ user_id: session.user_id }, sub)],
        { Prefer: "resolution=merge-duplicates" },
      );
      return true;
    }

    // Commit all desired rows in a single PostgREST upsert. Prune only after
    // it succeeds: a failed refresh must never erase a working subscription.
    async function replaceSubscriptionCities(endpoint, rows) {
      const session = await ensureFresh();
      if (!session) throw new NasimSyncError("برای ثبت push وارد شوید", "not_signed_in");
      if (!rows.length || rows.some((row) => !row.city_id || row.endpoint !== endpoint)) {
        throw new NasimSyncError("شهر یا دستگاه مشخص نیست", "invalid_subscription");
      }
      const table = "/rest/v1/nasim_push_subscriptions";
      await request(table, rows.map((row) => ({ ...row, user_id: session.user_id })),
        { Prefer: "resolution=merge-duplicates" });
      // PostgREST uses double-quoted values inside in.(...). Escape its two
      // quoting characters before URLSearchParams handles URL encoding.
      const quoted = rows.map((row) => JSON.stringify(row.city_id));
      const params = new URLSearchParams({
        user_id: "eq." + session.user_id,
        endpoint: "eq." + endpoint,
        city_id: "not.in.(" + quoted.join(",") + ")",
      });
      await request(table + "?" + params, undefined, {}, "DELETE");
    }

    async function saveDigestSubscription(row) {
      const session = await ensureFresh();
      if (!session) throw new NasimSyncError("برای ثبت دیجست وارد شوید", "not_signed_in");
      await request(
        "/rest/v1/nasim_digest_subscriptions",
        [Object.assign({ user_id: session.user_id }, row)],
        { Prefer: "resolution=merge-duplicates" },
      );
      return true;
    }

    async function loadDigestSubscription() {
      const session = await ensureFresh();
      if (!session) return null;
      const rows = await request(
        "/rest/v1/nasim_digest_subscriptions?select=email,digest_weekday,cities&user_id=eq."
          + encodeURIComponent(session.user_id),
        undefined,
        { Accept: "application/json" },
        "GET",
      );
      return Array.isArray(rows) && rows.length > 0 ? rows[0] : null;
    }

    async function deleteDigestSubscription() {
      const session = await ensureFresh();
      if (!session) throw new NasimSyncError("برای حذف دیجست وارد شوید", "not_signed_in");
      await request(
        "/rest/v1/nasim_digest_subscriptions?user_id=eq."
          + encodeURIComponent(session.user_id),
        undefined,
        { Accept: "application/json" },
        "DELETE",
      );
      return true;
    }

    async function deleteSubscription(endpoint) {
      const session = await ensureFresh();
      if (!session) throw new NasimSyncError("برای حذف push وارد شوید", "not_signed_in");
      await request(
        "/rest/v1/nasim_push_subscriptions?endpoint=eq." + encodeURIComponent(endpoint),
        undefined,
        { Accept: "application/json" },
        "DELETE",
      );
      return true;
    }

    return {
      signUp: signUp,
      signIn: signIn,
      pull: pull,
      push: push,
      signOut: signOut,
      saveSubscription: saveSubscription,
      deleteSubscription: deleteSubscription,
      replaceSubscriptionCities: replaceSubscriptionCities,
      saveDigestSubscription: saveDigestSubscription,
      loadDigestSubscription: loadDigestSubscription,
      deleteDigestSubscription: deleteDigestSubscription,
      restore: ensureFresh,
      currentEmail: function () {
        var s = loadSession();
        return s ? s.email : null;
      },
      isSignedIn: async function () { return (await ensureFresh()) != null; },
    };
  }

  var NasimSync = {
    createSyncClient: createSyncClient,
    NasimSyncError: NasimSyncError,
    SESSION_KEY: SESSION_KEY,
    CONNECTION_KEY: CONNECTION_KEY,
    saveConnection: function (storage, url, apikey) {
      // URL + anon key only — both are public-safe; never store passwords here.
      storage.setItem(
        CONNECTION_KEY,
        JSON.stringify({ url: normalizeUrl(url), apikey: String(apikey || "").trim() }),
      );
    },
    loadConnection: function (storage) {
      try {
        var raw = storage.getItem(CONNECTION_KEY);
        return raw ? JSON.parse(raw) : null;
      } catch (e) {
        return null;
      }
    },
    clearConnection: function (storage) { storage.removeItem(CONNECTION_KEY); },
  };

  global.NasimSync = NasimSync;
  if (typeof module !== "undefined" && module.exports) module.exports = NasimSync;
})(typeof window !== "undefined" ? window : globalThis);
