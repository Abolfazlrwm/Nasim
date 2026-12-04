"""The NASIM MCP server: build, register and run over stdio.

Entry point for MCP clients (Claude Desktop, Cursor, Cline, Continue,
Gemini CLI, local models):

    nasim-mcp

or, without installing the script:

    uv run python -m nasim_mcp.server
"""

from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from nasim_mcp import __version__, prompts, resources
from nasim_mcp.tools import register_all

_INSTRUCTIONS = """نسیم — ابزارهای فارسی برای انسان و هوش مصنوعی.

راهنمای استفاده:
- برای هر ابزارِ شهر-محور (آب‌وهوا، کیفیت هوا، تصمیم‌ها، شعر و هوا) اول
  با search_cities نام دقیق شهر را پیدا کن؛ بعد نام را عیناً پاس بده.
- تاریخ‌ها همیشه شمسی (جلالی) برگردانده می‌شوند؛ برای تبدیل‌های دیگر از
  to_jalali / to_gregorian استفاده کن.
- داده‌های آب‌وهوا و کیفیت هوا برآورد مدل Open-Meteo هستند و با TTL کش
  می‌شوند؛ این را در پاسخ‌هایت صادقانه ذکر کن.
- تفسیرهای فال حافظ اورجینال نسیم‌اند؛ متن فال را از خودت نساز و سلب
  مسئولیتِ همراه خروجی را حفظ کن.
- همه‌ی خروجی‌ها فارسی‌اند؛ پاسخ کاربر را هم فارسی بنویس مگر اینکه به
  زبان دیگری خواسته شود.
"""


def build_server() -> MCPServer:
    """Construct the MCPServer with all tools, prompts and resources."""
    server = MCPServer(
        name="nasim",
        title="NASIM (نسیم)",
        description=(
            "شهرهای ایران، آب‌وهوا و کیفیت هوای زنده، موتور تصمیم فارسی، "
            "تقویم جلالی و دیوان حافظ — همه از یک سرور MCP."
        ),
        instructions=_INSTRUCTIONS,
        version=__version__,
        website_url="https://github.com/Abolfazlrwm/Nasim",
    )
    register_all(server)
    prompts.register(server)
    resources.register(server)
    return server


def main() -> None:
    """Run the server over stdio (the standard MCP client transport)."""
    build_server().run(transport="stdio")


if __name__ == "__main__":
    main()
