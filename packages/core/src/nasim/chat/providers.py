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

from collections.abc import Callable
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
    """Something that completes a short Persian conversation."""

    name: str
    model: str

    def complete(
        self, system_fa: str, turns: list[ChatTurn], *, max_tokens: int = MAX_REPLY_TOKENS
    ) -> str: ...


class EchoChatProvider:
    """Deterministic test double: echoes the request back in Persian."""

    name = "echo"
    model = "echo-1"

    def complete(
        self, system_fa: str, turns: list[ChatTurn], *, max_tokens: int = MAX_REPLY_TOKENS
    ) -> str:
        last = turns[-1].content if turns else "(بدون پیام)"
        return f"(حالت آزمایشی) پیام شما رسید: «{last}»"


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


def build_chat_provider(
    provider: str,
    api_key: str | None,
    model: str | None = None,
    client: httpx.Client | None = None,
) -> ChatProvider:
    """Factory by provider name; ``echo`` works without a key."""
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
    raise ValueError(f"unknown chat provider: {provider} (gemini | openrouter | echo)")
