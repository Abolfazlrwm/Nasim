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
            f"بریف صبحگاهی فارسی برای شهر «{city}» آماده کن.\n"
            f"۱. با get_daily_brief داده‌های کامل امروز «{city}» را بگیر "
            "(متن_بریف آماده است).\n"
            "۲. آن را به نثر گرم و طبیعی فارسی بازگو کن — فهرست خام تکرار نکن؛ "
            "از متن_بریف به‌عنوان منبع داده استفاده کن و لحن را انسانی نگه دار.\n"
            "۳. غزل روز را با یک جمله به هوای امروز وصل کن و برچسب «برآورد مدل» "
            "را برای کیفیت هوا صادقانه حفظ کن.\n"
            "فارسی روان، بدون اغراق، حداکثر ۱۸۰ واژه."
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
