"""Error types for NASIM.

Every error carries a safe Persian ``user_message_fa`` that user-facing layers
(MCP, API, web) can show directly. Technical details stay in the exception
message and must only go to logs, never to end users.
"""

from __future__ import annotations

_FALLBACK_FA = "متأسفانه مشکلی پیش آمد. لطفاً کمی بعد دوباره تلاش کنید."


class NasimError(Exception):
    """Base class for all NASIM errors."""

    def __init__(self, message: str = "", *, user_message_fa: str | None = None) -> None:
        self.user_message_fa = user_message_fa or self._default_user_message_fa()
        super().__init__(message or self.user_message_fa)

    @classmethod
    def _default_user_message_fa(cls) -> str:
        return _FALLBACK_FA


class CityNotFoundError(NasimError):
    """Raised when a requested city cannot be resolved."""

    @classmethod
    def _default_user_message_fa(cls) -> str:
        return "شهر مورد نظر پیدا نشد. لطفاً نام شهر را بررسی کنید یا از جست‌وجوی شهرها استفاده کنید."


class ProviderError(NasimError):
    """Raised when an external data source fails (network, timeout, HTTP error)."""

    @classmethod
    def _default_user_message_fa(cls) -> str:
        return "سرویس داده موقتاً در دسترس نیست. لطفاً کمی بعد دوباره تلاش کنید."


class ProviderDataError(ProviderError):
    """Raised when a provider answers with an unexpected or invalid payload."""

    @classmethod
    def _default_user_message_fa(cls) -> str:
        return "پاسخ سرویس داده قابل تفسیر نبود. لطفاً کمی بعد دوباره تلاش کنید."


class ChatDisabledError(NasimError):
    """Raised when the chat feature has no usable provider (no API key)."""

    @classmethod
    def _default_user_message_fa(cls) -> str:
        return (
            "چت هوشمند فعال نیست؛ برای فعال‌سازی، کلید سرویس هوش مصنوعی "
            "را در تنظیمات سرور (NASIM_CHAT_API_KEY) وارد کنید."
        )


class ChatQuotaError(NasimError):
    """Raised when the daily chat quota (identity or global) is spent."""

    def __init__(
        self, message: str = "", *, reason: str = "identity", user_message_fa: str | None = None
    ) -> None:
        self.reason = reason  # "identity" | "budget"
        self.reset_hint_fa = (
            "سهمیه‌ی جدید در نیمه‌شب به وقت تهران باز می‌شود؛ "
            "تا آن‌وقت می‌توانید از بقیه‌ی نسیم استفاده کنید."
        )
        super().__init__(message, user_message_fa=user_message_fa)

    @classmethod
    def _default_user_message_fa(cls) -> str:
        return (
            "سهمیه‌ی امروز شما تمام شد — ۱۰ پیام در روز است تا هزینه‌ی "
            "سرویس رایگانِ هوش مصنوعی در حد یک کاربر شخصی بماند."
        )
