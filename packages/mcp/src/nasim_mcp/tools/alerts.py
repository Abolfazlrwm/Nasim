"""Alerts tool: active Persian alerts from the threshold engine (v0.6.0)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Any

from pydantic import Field

from nasim.alerts import ALERTS_DISCLAIMER_FA, evaluate_alerts
from nasim.aqi import SensitiveGroup
from nasim_mcp.context import air_quality_provider, weather_provider
from nasim_mcp.tools._shared import city_summary, resolve_city

if TYPE_CHECKING:
    from mcp.server.mcpserver import MCPServer

_SEVERITY_FA = {
    "info": "اطلاع",
    "caution": "احتیاط",
    "warning": "هشدار",
    "danger": "خطر",
}


def _get_alerts(
    city: str, group: str = "none", *, providers: tuple[Any, Any] | None = None
) -> dict[str, Any]:
    """Evaluate the alert engine for one city (injectable for tests)."""
    try:
        sensitive = SensitiveGroup(group)
    except ValueError as error:
        allowed = ", ".join(member.value for member in SensitiveGroup)
        raise ValueError(f"گروه نامعتبر است؛ مقادیر مجاز: {allowed}") from error

    target = resolve_city(city)
    weather, air = providers or (weather_provider(), air_quality_provider())
    forecast = weather.get_forecast(target.lat, target.lon, 1)
    quality = air.get_air_quality(target.lat, target.lon)
    alerts = evaluate_alerts(forecast.current, forecast.daily[0], quality, group=sensitive)
    return {
        **city_summary(target),
        "تعداد_هشدارها": len(alerts),
        "هشدارها": [
            {
                "نوع": alert.kind.label_fa,
                "کد": alert.kind.value,
                "شدت": _SEVERITY_FA[alert.severity.value],
                "عنوان": alert.title_fa,
                "پیام": alert.message_fa,
            }
            for alert in alerts
        ],
        "یادداشت_بدون_هشدار": "هم‌اکنون هشدار فعالی نداریم." if not alerts else None,
        "سلب_مسئولیت": ALERTS_DISCLAIMER_FA,
    }


def register(server: MCPServer) -> None:
    @server.tool(
        name="get_alerts",
        description=(
            "هشدارهای فعال برای یک شهر ایران: گرمای شدید، سرما، باد، اشعه‌ی UV، "
            "بارش سنگین، رعدوبرق، برف، مه و کیفیت هوای ناسالم — با آستانه‌های "
            "عمومی (EPA/WHO/بوفورت). هشدار رسمی هواشناسی نیست."
        ),
    )
    def get_alerts(
        city: Annotated[str, Field(description="نام شهر، مثلا «اهواز»")],
        group: Annotated[
            str,
            Field(description="گروه حساس: none (عموم)، child، elderly، respiratory، heart"),
        ] = "none",
    ) -> dict[str, Any]:
        return _get_alerts(city, group)
