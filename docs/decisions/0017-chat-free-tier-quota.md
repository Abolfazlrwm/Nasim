# ADR 0017 — Chat with NASIM: free-tier LLM, server-side quota, no storage

- Status: accepted
- Date: 2026-12-05
- Scope: `nasim/chat` (core), `POST /v1/chat` (api), `chat_with_nasim`
  (mcp), `client.chat()` (client), PWA chat view

## Context

Users asked to talk to NASIM instead of only reading endpoints. Chat
needs an LLM, and the project's constraints are hard: no paid
services, no dependency sprawl, nothing that stores conversations, and
a free LLM tier that a single user could burn through in minutes.

## Decision

1. **Engine in the core, thin surfaces everywhere.** `nasim/chat`
   owns the system prompt (Persian, honesty-first: numbers only from
   the provided context, "I don't know" allowed, off-topic refusal),
   validation (400-char messages, 4-turn history), the daily quota,
   and the provider protocol. The API's `POST /v1/chat` (the service's
   first POST), the MCP tool `chat_with_nasim` and `nasim-client`'s
   `chat()` are all thin adapters over the same engine.

2. **Free providers only, behind one protocol.** Gemini free tier
   (AI Studio key) is the default; OpenRouter's free models — via the
   official `openrouter/free` router, so a model leaving the free list
   never breaks the endpoint — are the alternative; `echo` is a
   deterministic test double. Model IDs are env-configurable because
   free-tier lineups change; docs deliberately do not hardcode quotas
   as promises, they point at the provider's current limits.

3. **Quota is server-side and boring.** 10 messages per client IP per
   Tehran Jalali day, plus a global daily budget guarding the free
   tier. Counters are in-process — the same honesty scope as the
   sliding-window rate limiter — documented, never pretended to be
   distributed. The 429 carries `Retry-After` seconds to Tehran
   midnight and a Persian hint. Quota is spent BEFORE any upstream
   call, so a burned-out key costs nothing.

4. **The context block is real data or absent.** Weather/AQI for the
   requested city come from the same providers the API serves; if
   upstream fails, the chat degrades to a general answer with no fake
   numbers instead of hallucinating a forecast. The model is
   instructed to never invent weather values.

5. **Privacy boundary made explicit in three places.** The message
   leaves the server to the configured LLM provider; the PWA card, the
   OpenAPI description and PRIVACY.md all say so. No conversation is
   stored anywhere; the client keeps at most 6 turns in localStorage
   and sends at most the last 4.

## Consequences

- `POST /v1/chat` is the first state-changing-shaped endpoint; the
  read-only claim in the README is updated to "read-only + one chat
  POST".
- The in-process quota means a restart resets counters; for a personal
  scale service this is honest and sufficient, and the global budget
  still caps the worst case.
- `nasim-client`'s transport signature gained a json_body argument
  (0.2.0); contract tests pin the new endpoint's 200/429/503 Persian
  envelopes.
- A real bug was caught by the API tests during development: the
  exception handler dropped `HTTPException` headers, which would have
  stripped `Retry-After` from quota responses in production.
