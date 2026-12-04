"""Hafez poetry tools: fal, search, poem of the day, weather→poem, lookup."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Any

from pydantic import Field

if TYPE_CHECKING:
    from mcp.server.mcpserver import MCPServer

from nasim.poetry import (
    PoetryRepository,
    fal_hafez,
    format_fal_fa,
    poem_of_the_day,
    search_poems,
    weather_poem,
)
from nasim.weather.base import WeatherProvider
from nasim_mcp.context import poetry_repository, weather_provider
from nasim_mcp.tools._shared import city_summary, resolve_city


def _fal_hafez(seed: str | None = None, *, repo: PoetryRepository | None = None) -> dict[str, Any]:
    result = fal_hafez(repo or poetry_repository(), seed=seed)
    return {
        "تاریخ": result.date_fa,
        "شماره_غزل": result.poem.id,
        "مطلع": result.matla_fa,
        "حال_وهوا": result.mood.label_fa,
        "تفسیر": result.interpretation_fa,
        "سلب_مسئولیت": result.closing_fa,
        "متن_آماده_ارسال": format_fal_fa(result),
    }


def _search_poems(
    query: str, limit: int = 5, *, repo: PoetryRepository | None = None
) -> list[dict[str, Any]]:
    hits = search_poems(repo or poetry_repository(), query, limit)
    return [
        {
            "شماره_غزل": hit.poem.id,
            "شماره_بیت": hit.couplet_index,
            "بیت": hit.poem.verse_fa(hit.couplet_index),
            "امتیاز": hit.score,
        }
        for hit in hits
    ]


def _poem_of_the_day(*, repo: PoetryRepository | None = None) -> dict[str, Any]:
    result = poem_of_the_day(repo or poetry_repository())
    return {
        "تاریخ": result.date_fa,
        "شماره_غزل": result.poem.id,
        "مطلع": result.matla_fa,
        "حال_وهوا": result.mood.label_fa,
        "متن_کامل": "\n".join(f"{first} / {second}" for first, second in result.poem.couplets),
    }


def _weather_poem(
    city: str, *, provider: WeatherProvider | None = None, repo: PoetryRepository | None = None
) -> dict[str, Any]:
    target = resolve_city(city)
    forecast = (provider or weather_provider()).get_forecast(target.lat, target.lon, 1)
    result = weather_poem(repo or poetry_repository(), forecast)
    return {
        **city_summary(target),
        "تاریخ": result.date_fa,
        "وضعیت_هوا": result.weather_signal,
        "دلیل_انتخاب": result.reason_fa,
        "شماره_غزل": result.poem.id,
        "مطلع": result.matla_fa,
        "حال_وهوا": result.mood.label_fa,
    }


def _get_poem(ghazal_number: int, *, repo: PoetryRepository | None = None) -> dict[str, Any]:
    repository = repo or poetry_repository()
    try:
        poem = repository.get(ghazal_number)
    except KeyError as error:
        raise ValueError(
            f"غزل شماره‌ی {ghazal_number} در دیتاست باندل‌شده نیست؛ "
            f"دیوان باندل‌شده {len(repository)} غزل دارد (شماره‌ها ۱ تا {len(repository)})."
        ) from error
    return {
        "شماره_غزل": poem.id,
        "تعداد_بیت": len(poem.couplets),
        "مطلع": poem.matla_fa,
        "متن_کامل": "\n".join(f"{first} / {second}" for first, second in poem.couplets),
    }


def register(server: MCPServer) -> None:
    @server.tool(
        name="fal_hafez",
        description=(
            "فال حافظ: یک غزل قطعی بر اساس روز جلالی امروز (به وقت تهران). "
            "با seed شخصی هر نفر فال مخصوص خودش را می‌گیرد. تفسیرها اورجینال "
            "نسیم‌اند و همراه سلب مسئولیت صادقانه می‌آیند."
        ),
    )
    def fal_hafez_tool(
        seed: Annotated[
            str | None, Field(description="عبارت شخصی (مثلا نام کاربر) برای فال اختصاصی")
        ] = None,
    ) -> dict[str, Any]:
        return _fal_hafez(seed)

    @server.tool(
        name="search_poems",
        description=(
            "جست‌وجوی متن ابیات حافظ در دیوانِ باندل‌شده (۴۹۵ غزل). به تفاوت‌های "
            "رسم‌الخط بی‌اعتنا است: «می‌روی» و «می روی» و «ولي» عربی همه یک نتیجه می‌دهند."
        ),
    )
    def search_poems_tool(
        query: Annotated[str, Field(description="بخشی از بیت یا مصرع موردنظر")],
        limit: Annotated[int, Field(description="حداکثر تعداد نتایج", ge=1, le=20)] = 5,
    ) -> list[dict[str, Any]]:
        return _search_poems(query, limit)

    @server.tool(
        name="poem_of_the_day",
        description="غزل روز: هر روز جلالی یک غزل، برای همه‌ی کاربران یکسان و قطعی.",
    )
    def poem_of_the_day_tool() -> dict[str, Any]:
        return _poem_of_the_day()

    @server.tool(
        name="weather_poem",
        description=(
            "غزلی هم‌حال‌وهوا با آب‌وهوای فعلی شهر (باران، برف، آفتابی، طوفان و...) "
            "به‌همراه دلیل انتخاب؛ حافظ‌وار، با آب‌وهوای زنده."
        ),
    )
    def weather_poem_tool(
        city: Annotated[str, Field(description="نام شهر")],
    ) -> dict[str, Any]:
        return _weather_poem(city)

    @server.tool(
        name="get_poem",
        description="متن کامل یک غزل از دیوانِ باندل‌شده با شماره‌ی غزل (۱ تا ۴۹۵).",
    )
    def get_poem_tool(
        ghazal_number: Annotated[int, Field(description="شماره‌ی غزل، ۱ تا ۴۹۵", ge=1, le=495)],
    ) -> dict[str, Any]:
        return _get_poem(ghazal_number)
