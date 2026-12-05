"""NASIM chat (v1.3.0) — the «چت با نسیم» feature.

A small, honest chat engine over free-tier LLM providers: a Persian
honesty-first system prompt, server-side daily quota (10 messages per
identity on a Tehran Jalali day), a global daily budget, and providers
(Gemini / OpenRouter free models / a deterministic echo test double)
behind one protocol.
"""

from nasim.chat.engine import SYSTEM_PROMPT, ChatEngine, context_block
from nasim.chat.models import (
    MAX_HISTORY_TURNS,
    MAX_MESSAGE_CHARS,
    MAX_REPLY_CHARS,
    MAX_REPLY_TOKENS,
    ChatContext,
    ChatReply,
    ChatTurn,
    StreamedReply,
)
from nasim.chat.providers import (
    ChatProvider,
    EchoChatProvider,
    GeminiChatProvider,
    OpenRouterChatProvider,
    build_chat_provider,
)
from nasim.chat.quota import (
    DEFAULT_GLOBAL_BUDGET,
    DEFAULT_PER_IDENTITY,
    DailyQuota,
    SqliteDailyQuota,
)
from nasim.errors import ChatDisabledError, ChatQuotaError

__all__ = [
    "DEFAULT_GLOBAL_BUDGET",
    "DEFAULT_PER_IDENTITY",
    "MAX_HISTORY_TURNS",
    "MAX_MESSAGE_CHARS",
    "MAX_REPLY_CHARS",
    "MAX_REPLY_TOKENS",
    "SYSTEM_PROMPT",
    "ChatContext",
    "ChatDisabledError",
    "ChatEngine",
    "ChatProvider",
    "ChatQuotaError",
    "ChatReply",
    "ChatTurn",
    "DailyQuota",
    "EchoChatProvider",
    "GeminiChatProvider",
    "OpenRouterChatProvider",
    "SqliteDailyQuota",
    "StreamedReply",
    "build_chat_provider",
    "context_block",
]
