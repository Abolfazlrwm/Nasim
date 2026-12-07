"""Chat providers — free-tier LLM APIs behind one small protocol.

Three implementations, all using the shared :mod:`nasim.http` retry
helper and raising :class:`~nasim.errors.ProviderError` on failure:

- :class:`GeminiChatProvider` — Google AI Studio's free tier
  (flash-lite family by default; the exact model and its current free
  limits are the operator's to configure and verify — they change).
- :class:`OpenRouterChatProvider` — OpenRouter's ``:free`` models,
  defaulting to the official ``openrouter/free`` router so a model
  falling out of the free list never breaks the endpoint.
- :class:`EchoChatProvider` — a deterministic test double (no network,
  no key), also handy as an honest "offline mode".

No SDKs, no dependencies beyond httpx — same rule as every NASIM
provider.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from typing import Any, Protocol

import httpx

from nasim.chat.models import MAX_REPLY_TOKENS, ChatTurn
from nasim.errors import ProviderError
from nasim.http import build_client, request_with_retry

GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
OPENROUTER_BASE = "https://openrouter.ai/api/v1/chat/completions"

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_OPENROUTER_MODEL = "openrouter/free"


class ChatProvider(Protocol):
    """Something that completes a short Persian conversation.

    ``complete`` returns the whole answer; ``complete_stream`` (v1.4.0)
    yields text deltas over the provider's SSE stream — one attempt, no
    retries, because a stream cannot be replayed mid-flight.
    """

    name: str
    model: str

    def complete(
        self, system_fa: str, turns: list[ChatTurn], *, max_tokens: int = MAX_REPLY_TOKENS
    ) -> str: ...

    def complete_stream(
        self, system_fa: str, turns: list[ChatTurn], *, max_tokens: int = MAX_REPLY_TOKENS
    ) -> Iterator[str]:
        """Yield text deltas; raise ProviderError before or mid-stream."""
        ...


def _sse_payloads(lines: Iterator[str]) -> Iterator[dict[str, Any]]:
    """Parse an SSE line stream into JSON payloads (skips non-data lines)."""
    for line in lines:
        line = line.strip()
        if not line.startswith("data:"):
            continue
        payload = line[5:].strip()
        if not payload or payload == "[DONE]":
            return
        try:
            event = json.loads(payload)
        except json.JSONDecodeError as error:
            raise ProviderError(f"unparseable SSE chunk: {error}") from error
        if isinstance(event, dict):
            yield event


class EchoChatProvider:
    """Deterministic test double: echoes the request back in Persian."""

    name = "echo"
    model = "echo-1"

    def complete(
        self, system_fa: str, turns: list[ChatTurn], *, max_tokens: int = MAX_REPLY_TOKENS
    ) -> str:
        last = turns[-1].content if turns else "(بدون پیام)"
        return f"(حالت آزمایشی) پیام شما رسید: «{last}»"

    def complete_stream(
        self, system_fa: str, turns: list[ChatTurn], *, max_tokens: int = MAX_REPLY_TOKENS
    ) -> Iterator[str]:
        """The echo reply in deterministic thirds — testable streaming."""
        text = self.complete(system_fa, turns, max_tokens=max_tokens)
        third = max(1, len(text) // 3)
        for start in range(0, len(text), third):
            yield text[start : start + third]


class GeminiChatProvider:
    """Google AI Studio generateContent REST API, key as a query param."""

    name = "gemini"

    def __init__(
        self,
        api_key: str,
        model: str = DEFAULT_GEMINI_MODEL,
        client: httpx.Client | None = None,
        timeout: float = 30.0,
        sleep: Callable[[float], None] | None = None,
    ) -> None:
        if not api_key:
            raise ValueError("Gemini provider needs NASIM_CHAT_API_KEY")
        self.api_key = api_key
        self.model = model
        self._client = client or build_client(timeout)
        self._sleep = sleep or (lambda _seconds: None)

    def complete(
        self, system_fa: str, turns: list[ChatTurn], *, max_tokens: int = MAX_REPLY_TOKENS
    ) -> str:
        url = f"{GEMINI_BASE}/{self.model}:generateContent"
        body = {
            "systemInstruction": {"parts": [{"text": system_fa}]},
            "contents": [
                {
                    "role": "user" if turn.role == "user" else "model",
                    "parts": [{"text": turn.content}],
                }
                for turn in turns
            ],
            "generationConfig": {
                "maxOutputTokens": max_tokens,
                "temperature": 0.7,
            },
        }
        response = request_with_retry(
            self._client,
            "POST",
            url,
            json=body,
            # the key rides in a header, never in the URL (no-log rule)
            headers={"x-goog-api-key": self.api_key},
            sleep=self._sleep,
        )
        payload = response.json()
        return _extract_gemini_text(payload, self.model)

    def complete_stream(
        self, system_fa: str, turns: list[ChatTurn], *, max_tokens: int = MAX_REPLY_TOKENS
    ) -> Iterator[str]:
        """SSE deltas from ``:streamGenerateContent?alt=sse`` (one attempt)."""
        url = f"{GEMINI_BASE}/{self.model}:streamGenerateContent"
        body = {
            "systemInstruction": {"parts": [{"text": system_fa}]},
            "contents": [
                {
                    "role": "user" if turn.role == "user" else "model",
                    "parts": [{"text": turn.content}],
                }
                for turn in turns
            ],
            "generationConfig": {"maxOutputTokens": max_tokens, "temperature": 0.7},
        }
        with self._client.stream(
            "POST",
            url,
            params={"alt": "sse"},
            json=body,
            headers={"x-goog-api-key": self.api_key},
        ) as response:
            if response.status_code >= 400:
                raise ProviderError(f"gemini {self.model}: stream HTTP {response.status_code}")
            for event in _sse_payloads(response.iter_lines()):
                error = event.get("error")
                if error:
                    raise ProviderError(f"gemini {self.model}: {error}")
                candidates = event.get("candidates") or []
                parts = (
                    (candidates[0].get("content") or {}).get("parts") or [] if candidates else []
                )
                text = "".join(str(part.get("text", "")) for part in parts)
                if text:
                    yield text


class OpenRouterChatProvider:
    """OpenAI-compatible chat completions over OpenRouter's free models."""

    name = "openrouter"

    def __init__(
        self,
        api_key: str,
        model: str = DEFAULT_OPENROUTER_MODEL,
        client: httpx.Client | None = None,
        timeout: float = 45.0,
        sleep: Callable[[float], None] | None = None,
    ) -> None:
        if not api_key:
            raise ValueError("OpenRouter provider needs NASIM_CHAT_API_KEY")
        self.api_key = api_key
        self.model = model
        self._client = client or build_client(timeout)
        self._sleep = sleep or (lambda _seconds: None)

    def complete(
        self, system_fa: str, turns: list[ChatTurn], *, max_tokens: int = MAX_REPLY_TOKENS
    ) -> str:
        messages = [{"role": "system", "content": system_fa}] + [
            {"role": turn.role, "content": turn.content} for turn in turns
        ]
        response = request_with_retry(
            self._client,
            "POST",
            OPENROUTER_BASE,
            json={"model": self.model, "messages": messages, "max_tokens": max_tokens},
            headers={"Authorization": f"Bearer {self.api_key}"},
            sleep=self._sleep,
        )
        payload = response.json()
        return _extract_openrouter_text(payload, self.model)

    def complete_stream(
        self, system_fa: str, turns: list[ChatTurn], *, max_tokens: int = MAX_REPLY_TOKENS
    ) -> Iterator[str]:
        """SSE deltas (``choices[0].delta.content``) until ``[DONE]``."""
        messages = [{"role": "system", "content": system_fa}] + [
            {"role": turn.role, "content": turn.content} for turn in turns
        ]
        with self._client.stream(
            "POST",
            OPENROUTER_BASE,
            json={
                "model": self.model,
                "messages": messages,
                "max_tokens": max_tokens,
                "stream": True,
            },
            headers={"Authorization": f"Bearer {self.api_key}"},
        ) as response:
            if response.status_code >= 400:
                raise ProviderError(f"openrouter {self.model}: stream HTTP {response.status_code}")
            for event in _sse_payloads(response.iter_lines()):
                error = event.get("error")
                if error:
                    raise ProviderError(f"openrouter {self.model}: {error}")
                choices = event.get("choices") or []
                delta = (choices[0].get("delta") or {}).get("content") if choices else None
                if delta:
                    yield str(delta)


def _extract_gemini_text(payload: Any, model: str) -> str:
    candidates = (payload or {}).get("candidates") or []
    if not candidates:
        reason = (payload or {}).get("promptFeedback", {}).get("blockReason")
        raise ProviderError(
            f"gemini {model}: no candidates" + (f" (blocked: {reason})" if reason else "")
        )
    parts = (candidates[0].get("content") or {}).get("parts") or []
    text = "".join(str(part.get("text", "")) for part in parts).strip()
    if not text:
        raise ProviderError(f"gemini {model}: empty completion")
    return text


def _extract_openrouter_text(payload: Any, model: str) -> str:
    choices = (payload or {}).get("choices") or []
    if not choices:
        error = (payload or {}).get("error")
        raise ProviderError(f"openrouter {model}: no choices" + (f" ({error})" if error else ""))
    text = str((choices[0].get("message") or {}).get("content") or "").strip()
    if not text:
        raise ProviderError(f"openrouter {model}: empty completion")
    return text


class OllamaChatProvider:
    """Opt-in, server-local inference; the browser never chooses the model host."""

    name = "ollama"
    _url = "http://127.0.0.1:11434/api/chat"

    def __init__(self, model: str, client: httpx.Client | None = None) -> None:
        self.model = model
        self._client = client or httpx.Client(timeout=httpx.Timeout(40, connect=3), trust_env=False)

    def _body(
        self, system_fa: str, turns: list[ChatTurn], stream: bool, max_tokens: int
    ) -> dict[str, Any]:
        messages = [{"role": "system", "content": system_fa}]
        messages.extend({"role": t.role, "content": t.content} for t in turns)
        return {
            "model": self.model,
            "messages": messages,
            "stream": stream,
            "options": {"num_predict": max_tokens},
        }

    def complete(
        self, system_fa: str, turns: list[ChatTurn], *, max_tokens: int = MAX_REPLY_TOKENS
    ) -> str:
        try:
            response = self._client.post(
                self._url, json=self._body(system_fa, turns, False, max_tokens)
            )
            response.raise_for_status()
            data = response.json()
            result = data["message"]["content"]
            if not isinstance(result, str) or not result.strip():
                raise ValueError("empty model reply")
            return result.strip()
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
            raise ProviderError("Ollama unavailable or returned an invalid reply") from error

    def complete_stream(
        self, system_fa: str, turns: list[ChatTurn], *, max_tokens: int = MAX_REPLY_TOKENS
    ) -> Iterator[str]:
        try:
            with self._client.stream(
                "POST", self._url, json=self._body(system_fa, turns, True, max_tokens)
            ) as response:
                response.raise_for_status()
                for line in response.iter_lines():
                    if not line.strip():
                        continue
                    event = json.loads(line)
                    if not isinstance(event, dict) or event.get("error"):
                        raise ValueError("invalid model event")
                    part = event["message"]["content"]
                    if not isinstance(part, str):
                        raise ValueError("invalid content")
                    if part:
                        yield part
                    if event.get("done") is True:
                        return
            raise ValueError("incomplete model stream")
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
            raise ProviderError("Ollama stream unavailable or incomplete") from error


def build_chat_provider(
    provider: str,
    api_key: str | None,
    model: str | None = None,
    client: httpx.Client | None = None,
) -> ChatProvider:
    """Factory by provider name; ``echo`` works without a key."""
    if provider == "ollama":
        if not model or not model.strip():
            raise ValueError("An installed NASIM_CHAT_MODEL is required for Ollama")
        return OllamaChatProvider(model.strip(), client)
    if provider == "echo":
        return EchoChatProvider()
    if provider == "gemini":
        if not api_key:
            raise ValueError("NASIM_CHAT_API_KEY is required for the gemini provider")
        return GeminiChatProvider(api_key, model or DEFAULT_GEMINI_MODEL, client)
    if provider == "openrouter":
        if not api_key:
            raise ValueError("NASIM_CHAT_API_KEY is required for the openrouter provider")
        return OpenRouterChatProvider(api_key, model or DEFAULT_OPENROUTER_MODEL, client)
    raise ValueError(f"unknown chat provider: {provider} (gemini | openrouter | ollama | echo)")
