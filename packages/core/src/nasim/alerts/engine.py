"""The alert engine: pure evaluation of weather/air data against thresholds.

``evaluate_alerts`` is a pure function — no network, no clock — so it is
trivially unit-testable offline. Each rule produces at most one alert;
the returned list is sorted from most to least urgent.
"""

from __future__ import annotations

from nasim.alerts.models import (
    ALERTS_DISCLAIMER_FA,
    Alert,
    AlertKind,
    AlertSeverity,
    AlertThresholds,
)
from nasim.aqi.advice import SensitiveGroup
from nasim.aqi.models import AirQuality
from nasim.text_fa import to_persian_digits
from nasim.weather.models import CurrentWeather, DailyForecast, WeatherCondition

__all__ = [
    "ALERTS_DISCLAIMER_FA",
    "Alert",
    "AlertKind",
    "AlertSeverity",
    "AlertThresholds",
    "evaluate_alerts",
]

_THUNDERSTORM = {WeatherCondition.THUNDERSTORM, WeatherCondition.THUNDERSTORM_HAIL}
_SNOW = {WeatherCondition.SNOW, WeatherCondition.SNOW_GRAINS, WeatherCondition.SNOW_SHOWERS}

_AQI_POLLUTANT_FA = "آلاینده‌ی غالب"


def _fa(value: float) -> str:
    """A number rendered as a Persian-digit string."""
    cleaned = f"{value:g}"
    return to_persian_digits(cleaned)


def _aqi_alerts(air: AirQuality, thresholds: AlertThresholds, group: SensitiveGroup) -> list[Alert]:
    aqi = air.aqi_us
    pollutant = (
        f" ({_AQI_POLLUTANT_FA}: {air.dominant_pollutant_fa})" if air.dominant_pollutant_fa else ""
    )
    if aqi is None:
        return []
    if aqi >= thresholds.aqi_hazardous:
        return [
            _aqi_alert(
                AlertSeverity.DANGER, aqi, pollutant, "به‌کلی در خانه بمانید و پنجره‌ها را ببندید."
            )
        ]
    if aqi >= thresholds.aqi_very_unhealthy:
        return [
            _aqi_alert(
                AlertSeverity.DANGER,
                aqi,
                pollutant,
                "از رفتن به بیرون خودداری کنید؛ پنجره‌ها بسته بماند.",
            )
        ]
    if aqi >= thresholds.aqi_unhealthy:
        return [
            _aqi_alert(
                AlertSeverity.WARNING,
                aqi,
                pollutant,
                "ورزش و فعالیت سنگین بیرون ممنوع؛ در صورت نیاز ماسک بزنید.",
            )
        ]
    if group is not SensitiveGroup.NONE and aqi >= thresholds.aqi_usg_for_sensitive:
        return [
            Alert(
                kind=AlertKind.AIR_QUALITY,
                severity=AlertSeverity.CAUTION,
                title_fa="هوای ناسالم برای گروه‌های حساس",
                message_fa=(
                    f"شاخص کیفیت هوا {to_persian_digits(str(aqi))} است و برای {group.label_fa} "
                    f"ناسالم محسوب می‌شود{pollutant}؛ فعالیت طولانی بیرون را کوتاه کنید."
                ),
            )
        ]
    return []


def _aqi_alert(severity: AlertSeverity, aqi: int, pollutant: str, action_fa: str) -> Alert:
    titles = {
        AlertSeverity.DANGER: "هوای خطرناک",
        AlertSeverity.WARNING: "هوای ناسالم برای همه‌ی افراد",
    }
    return Alert(
        kind=AlertKind.AIR_QUALITY,
        severity=severity,
        title_fa=titles[severity],
        message_fa=(f"شاخص کیفیت هوا {to_persian_digits(str(aqi))} است{pollutant}؛ {action_fa}"),
    )


def _heat_cold_alerts(current: CurrentWeather, thresholds: AlertThresholds) -> list[Alert]:
    apparent = current.apparent_temperature_c
    if apparent >= thresholds.heat_danger_c:
        return [
            Alert(
                kind=AlertKind.HEAT,
                severity=AlertSeverity.DANGER,
                title_fa="گرمای خطرناک",
                message_fa=(
                    f"دمای احساسی به {_fa(apparent)} درجه رسیده؛ در ساعات گرم بیرون نروید، "
                    "آب کافی بنوشید و نشانه‌های ضربه‌ی حرارتی را جدی بگیرید."
                ),
            )
        ]
    if apparent >= thresholds.heat_caution_c:
        return [
            Alert(
                kind=AlertKind.HEAT,
                severity=AlertSeverity.WARNING,
                title_fa="گرمای شدید",
                message_fa=(
                    f"دمای احساسی {_fa(apparent)} درجه است؛ خروج در میانه‌ی روز را کوتاه کنید، "
                    "سر را بپوشانید و آب زیاد بنوشید."
                ),
            )
        ]
    if apparent <= thresholds.cold_danger_c:
        return [
            Alert(
                kind=AlertKind.COLD,
                severity=AlertSeverity.DANGER,
                title_fa="سرمای خطرناک",
                message_fa=(
                    f"دمای احساسی تا {_fa(apparent)} درجه پایین آمده؛ خطر یخ‌زدگی جدی است، "
                    "لایه‌لایه بپوشید و بیرون‌ماندن طولانی ممنوع."
                ),
            )
        ]
    if apparent <= thresholds.cold_caution_c:
        return [
            Alert(
                kind=AlertKind.COLD,
                severity=AlertSeverity.WARNING,
                title_fa="سرمای شدید",
                message_fa=(
                    f"دمای احساسی {_fa(apparent)} درجه است؛ دستکش و کلاه فراموش نشود و "
                    "بیرون‌ماندن طولانی را کوتاه کنید."
                ),
            )
        ]
    return []


def _wind_alerts(current: CurrentWeather, thresholds: AlertThresholds) -> list[Alert]:
    wind = current.wind_kmh
    if wind >= thresholds.wind_danger_kmh:
        return [
            Alert(
                kind=AlertKind.WIND,
                severity=AlertSeverity.DANGER,
                title_fa="باد شدید و طوفانی",
                message_fa=(
                    f"سرعت باد به {_fa(wind)} کیلومتر بر ساعت رسیده؛ احتمال شکستن شاخه و "
                    "خسارت به داربست و تابلوهاست — از پارک و جای باز دوری کنید."
                ),
            )
        ]
    if wind >= thresholds.wind_caution_kmh:
        return [
            Alert(
                kind=AlertKind.WIND,
                severity=AlertSeverity.WARNING,
                title_fa="باد شدید",
                message_fa=(
                    f"باد به {_fa(wind)} کیلومتر بر ساعت رسیده؛ دوچرخه و موتور با احتیاط، "
                    "چتر کاربردی نیست و اجسام سبک بالارا محکم کنید."
                ),
            )
        ]
    return []


def _uv_alerts(daily: DailyForecast | None, thresholds: AlertThresholds) -> list[Alert]:
    if daily is None or daily.uv_index_max is None:
        return []
    uv = daily.uv_index_max
    if uv >= thresholds.uv_danger:
        return [
            Alert(
                kind=AlertKind.UV,
                severity=AlertSeverity.DANGER,
                title_fa="اشعه‌ی فرابنفش در شدیدترین سطح",
                message_fa=(
                    f"شاخص UV امروز به {_fa(uv)} می‌رسد؛ بین ۱۰ تا ۱۵ بیرون نروید و اگر "
                    "مجبورید، کرم ضدآفتاب، عینک و کلاه لبه‌پهن الزامی است."
                ),
            )
        ]
    if uv >= thresholds.uv_caution:
        return [
            Alert(
                kind=AlertKind.UV,
                severity=AlertSeverity.WARNING,
                title_fa="اشعه‌ی فرابنفش خیلی شدید",
                message_fa=(
                    f"شاخص UV امروز {_fa(uv)} است؛ ضدآفتاب بزنید و سایه‌روشن را ترجیح دهید."
                ),
            )
        ]
    return []


def _rain_alerts(daily: DailyForecast | None, thresholds: AlertThresholds) -> list[Alert]:
    if daily is None:
        return []
    rain = daily.precipitation_sum_mm
    if rain is not None and rain >= thresholds.rain_danger_mm:
        return [
            Alert(
                kind=AlertKind.HEAVY_RAIN,
                severity=AlertSeverity.WARNING,
                title_fa="بارش شدید امروز",
                message_fa=(
                    f"مجموع بارش امروز تا {_fa(rain)} میلی‌متر برآورد می‌شود؛ احتمال آبگرفتگی "
                    "معابر و اختلال ترافیک است — رانندگی در آب‌گیرها را انجام ندهید."
                ),
            )
        ]
    if rain is not None and rain >= thresholds.rain_caution_mm:
        return [
            Alert(
                kind=AlertKind.HEAVY_RAIN,
                severity=AlertSeverity.CAUTION,
                title_fa="بارش سنگین امروز",
                message_fa=(
                    f"بارش امروز {_fa(rain)} میلی‌متر برآورد می‌شود؛ چتر بردارید و برای "
                    "ازدحام ترافیک وقت کافی بگذارید."
                ),
            )
        ]
    return []


def _condition_alerts(current: CurrentWeather, daily: DailyForecast | None) -> list[Alert]:
    conditions = {current.condition}
    if daily is not None:
        conditions.add(daily.condition)
    alerts: list[Alert] = []
    if conditions & _THUNDERSTORM:
        alerts.append(
            Alert(
                kind=AlertKind.THUNDERSTORM,
                severity=AlertSeverity.WARNING,
                title_fa="رعدوبرق",
                message_fa=(
                    "رعدوبرق در جریان است؛ از فضای باز و درخت‌های تنها دوری کنید "
                    "و به خودرو پناه ببرید."
                ),
            )
        )
    if conditions & _SNOW:
        alerts.append(
            Alert(
                kind=AlertKind.SNOW,
                severity=AlertSeverity.CAUTION,
                title_fa="برف و لغزندگی",
                message_fa=(
                    "برف در پیش‌بینی/وضعیت فعلی هست؛ احتمال لغزندگی معابر و اختلال حمل‌ونقل است."
                ),
            )
        )
    if WeatherCondition.FOG in conditions:
        alerts.append(
            Alert(
                kind=AlertKind.FOG,
                severity=AlertSeverity.CAUTION,
                title_fa="مه غلیظ",
                message_fa="مه دید افقی را کم کرده؛ در جاده با سرعت کم و چراغ مه‌شکن رانندگی کنید.",
            )
        )
    return alerts


def evaluate_alerts(
    current: CurrentWeather,
    daily: DailyForecast | None = None,
    air: AirQuality | None = None,
    thresholds: AlertThresholds | None = None,
    group: SensitiveGroup = SensitiveGroup.NONE,
) -> list[Alert]:
    """Evaluate every rule and return the active alerts, most urgent first.

    ``daily`` (the first forecast day) unlocks UV and rain rules; ``air``
    unlocks the air-quality rules. Everything missing is simply skipped —
    the engine never invents data.
    """
    limits = thresholds or AlertThresholds()
    alerts: list[Alert] = []
    if air is not None:
        alerts.extend(_aqi_alerts(air, limits, group))
    alerts.extend(_heat_cold_alerts(current, limits))
    alerts.extend(_wind_alerts(current, limits))
    alerts.extend(_uv_alerts(daily, limits))
    alerts.extend(_rain_alerts(daily, limits))
    alerts.extend(_condition_alerts(current, daily))
    return sorted(alerts, key=lambda alert: -alert.severity.rank)
