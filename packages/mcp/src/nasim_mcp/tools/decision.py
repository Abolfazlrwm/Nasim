"""Decision tools: should_i verdicts and clothing suggestions (live weather)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Any

from pydantic import Field

if TYPE_CHECKING:
    from mcp.server.mcpserver import MCPServer

from nasim.decision.engine import should_i, what_to_wear
from nasim.decision.models import Activity
from nasim.weather.base import WeatherProvider
from nasim_mcp.context import weather_provider
from nasim_mcp.tools._shared import city_summary, resolve_city

_ACTIVITY_EXAMPLES = "outdoor_exercise, picnic, laundry_drying, window_opening, car_wash"


def _should_i(
    city: str, activity: str, *, provider: WeatherProvider | None = None
) -> dict[str, Any]:
    try:
        activity_enum = Activity(activity)
    except ValueError as error:
        raise ValueError(f"فعالیت نامعتبر است؛ مقادیر مجاز: {_ACTIVITY_EXAMPLES}") from error

    target = resolve_city(city)
    forecast = (provider or weather_provider()).get_forecast(target.lat, target.lon, 1)
    recommendation = should_i(forecast, activity_enum)
    return {
        **city_summary(target),
        "فعالیت": recommendation.activity.label_fa,
        "پاسخ": recommendation.verdict.label_fa,
        "دلایل": recommendation.reasons_fa,
    }


def _what_to_wear(city: str, *, provider: WeatherProvider | None = None) -> dict[str, Any]:
    target = resolve_city(city)
    forecast = (provider or weather_provider()).get_forecast(target.lat, target.lon, 1)
    current = forecast.current
    return {
        **city_summary(target),
        "وضعیت_فعلی": current.condition.label_fa,
        "دما_سلسیوس": current.temperature_c,
        "پیشنهاد_پوشش": what_to_wear(forecast),
    }


def register(server: MCPServer) -> None:
    @server.tool(
        name="should_i",
        description=(
            "آیا الان برای یک فعالیت مشخص در یک شهر مناسب است؟ پاسخ سه‌سطحی "
            "(بله / با احتیاط / نه) با دلایل شفاف فارسی بر پایه‌ی آب‌وهوای زنده. "
            f"فعالیت‌های مجاز: {_ACTIVITY_EXAMPLES}."
        ),
    )
    def should_i_now(
        city: Annotated[str, Field(description="نام شهر، مثلا «رشت»")],
        activity: Annotated[
            str, Field(description=f"نام فعالیت؛ مقادیر مجاز: {_ACTIVITY_EXAMPLES}")
        ],
    ) -> dict[str, Any]:
        return _should_i(city, activity)

    @server.tool(
        name="what_to_wear",
        description="پیشنهاد پوشش متناسب با آب‌وهوای فعلی یک شهر (دلایل شفاف).",
    )
    def what_to_wear_now(
        city: Annotated[str, Field(description="نام شهر")],
    ) -> dict[str, Any]:
        return _what_to_wear(city)
