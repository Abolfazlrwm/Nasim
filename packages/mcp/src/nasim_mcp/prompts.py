"""MCP prompts: ready-made Persian workflows for the client's LLM."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from mcp.server.mcpserver import MCPServer


def register(server: MCPServer) -> None:
    @server.prompt(
        name="daily_brief",
        description="بریف صبحگاهی یک شهر: آب‌وهوا، کیفیت هوا، تصمیم‌ها و حافظ.",
    )
    def daily_brief(city: str) -> str:
        return (
            f"یک بریف صبحگاهی فارسی برای شهر «{city}» بنویس. "
            "این کارها را با ابزارهای NASIM انجام بده:\n"
            f"۱. با get_weather آب‌وهوای امروز «{city}» را بگیر.\n"
            f"۲. با get_air_quality کیفیت هوای امروز «{city}» را بگیر.\n"
            "۳. با should_i ببین امروز ورزش در فضای باز مناسب است یا نه.\n"
            "۴. با poem_of_the_day غزل روز را بردار.\n"
            "ساختار خروجی: سلام کوتاه؛ آب‌وهوا با دمای احساسی؛ کیفیت هوا با "
            "توصیه‌ی عملی (اگر برآورد مدل است، صادقانه بگو)؛ پاسخ روشن به "
            "«ورزش بروم یا نه» با دلایل؛ و در پایان غزل روز را با یک جمله "
            "مربوط به هوای امروز وصل کن. فارسی روان، بدون اغراق، حداکثر ۱۸۰ واژه."
        )

    @server.prompt(
        name="fal_reading",
        description="ارائه‌ی فال حافظ با ادب و صداقت (تفسیر اورجینال + سلب مسئولیت).",
    )
    def fal_reading(seed: str | None = None) -> str:
        seed_line = (
            f"ابتدا با fal_hafez و seed «{seed}» فال اختصاصی او را بگیر."
            if seed
            else "ابتدا با fal_hafez فال امروز را بگیر."
        )
        return (
            "کاربر می‌خواهد فال حافظ بگیرد. " + seed_line + " "
            "بعد متن غزل (مطلع) را با رسم‌الخط درست فارسی بنویس و حال‌وهوای "
            "غزل را در دو-سه جمله به زندگی روزمره‌ی کاربر وصل کن — از تفسیر "
            "اورجینال ابزار استفاده کن، متن فال از خودت نساز. در پایان حتماً "
            "سلب مسئولیتِ ابزار را با کلام خودت بگو: فال آینه‌ی امروز است و "
            "تصمیم‌ها با خود کاربر است. لحن: گرم، کوتاه، بدون ادعای پیشگویی."
        )
