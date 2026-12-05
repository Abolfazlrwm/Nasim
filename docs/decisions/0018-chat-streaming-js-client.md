# ADR 0018 — Streaming chat over SSE, a quota peek endpoint, and the JS client

- Status: accepted
- Date: 2026-12-05
- Scope: `nasim/chat` (core 0.7.0), `POST /v1/chat/stream` +
  `GET /v1/chat/quota` (api 0.11.0), `client.chat_stream()`
  (nasim-client 0.3.0), PWA chat view, `packages/client-js` 0.1.0

## Context

v1.3.0's chat answers arrived whole — for a short Persian reply that is
fine, but the bubble felt dead for two or three seconds, and there was
no way for a client to show the remaining quota *before* spending one
of the ten daily messages. The roadmap also promised a dependency-free
JavaScript client so browser and Node users get the same typed surface
the Python client has.

## Decision

1. **SSE, not WebSockets.** The chat is one request → one answer; SSE
   keeps the HTTP semantics (proxy friendly, no upgrade dance, works
   through the existing auth-less CORS setup). The contract (four
   events, in order) is: `meta` (provider, model, remaining_today —
   final, because the quota is spent before streaming starts), `delta`
   per text chunk, optionally `error` (Persian, after partial output —
   never a fake clean finish), and `done`.

2. **One attempt, no mid-stream retries.** `complete_stream` on each
   provider yields deltas from the provider's own SSE stream; a stream
   cannot be replayed, so the retry-with-backoff helper stays for the
   non-streaming path only. Provider failures become the honest
   `error` event; the quota was already spent and is not refunded —
   the operator's free-tier budget is the thing being protected.

3. **The engine gate runs eagerly.** `POST /v1/chat/stream` calls
   `engine.reply_stream()` *before* creating the `StreamingResponse`,
   so validation (422), quota (429 + `Retry-After`) and disabled-chat
   (503) stay plain JSON errors — the same envelopes as `/v1/chat` —
   and only the provider stream stays lazy. Both endpoints share one
   error-mapping helper.

4. **A peek endpoint for the honest counter.** `GET /v1/chat/quota`
   returns `{remaining_today, daily_quota}` without spending. It also
   documents the counter's honesty scope in its own OpenAPI
   description: in-process, reset by restart, per-replica in a
   multi-instance deployment — the global daily budget is the hard
   guard. This closes the "multi-replica quota notes" roadmap item as
   documentation + a visible API surface instead of a fake distributed
   counter.

5. **Client transports stay boring.** `nasim-client` 0.3.0 gains an
   optional `stream_transport` (default: stdlib urllib, lines
   unbuffered) and `chat_stream()` yielding event dicts; contract
   tests drive a REAL uvicorn socket — an in-process ASGI adapter
   fights `BaseHTTPMiddleware`'s buffered-body protocol and hides
   exactly the failures it exists to catch, so the socket is the
   honest harness.

6. **The JS client mirrors the Python one.** `packages/client-js`
   0.1.0: one ESM file, zero dependencies, every `/v1` surface plus
   `chat` / `chatStream` (async generator over SSE) / `chatQuota`,
   Persian `NasimApiError`. Tested by `scripts/test_client_js.mjs`
   against the same real socket (8 contract tests, wired into CI).
   The workspace membership list in the root `pyproject.toml` became
   explicit so the JS folder is not mistaken for a Python package.

## Consequences

- The PWA renders deltas into the bubble as they arrive and falls back
  to the plain POST when `response.body` is unavailable; refused
  messages are still not persisted.
- Total test count: 465 pytest (core 301, api 408, mcp, client 16)
  + 8 JS socket tests + the existing Deno/JS suites.
- SSE bodies pass through GZip/CDN layers fine; `Cache-Control:
  no-cache` is set and `X-Chat-Remaining` rides the response headers.
- The service still has exactly two POST endpoints; everything else
  stays read-only GET.
