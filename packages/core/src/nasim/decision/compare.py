"""City comparison: which of two cities is friendlier right now?

Compares current weather, US-EPA air quality and a decision-engine
verdict for one activity side by side, with honest model-estimate
labelling. Rendering lives in :func:`format_comparison_fa`.
"""

from __future__ import annotations

from pydantic import BaseModel

from nasim.aqi import AirQuality, AirQualityProvider
from nasim.cities.models import City
from nasim.cities.repository import CityRepository
from nasim.decision.engine import should_i
from nasim.decision.models import Activity, Recommendation, Verdict
from nasim.errors import CityNotFoundError, ProviderError
from nasim.weather.base import WeatherProvider
from nasim.weather.models import CurrentWeather

_VERDICT_RANK: dict[Verdict, int] = {Verdict.YES: 2, Verdict.CAUTION: 1, Verdict.NO: 0}


class CitySide(BaseModel):
    """One city's side of the comparison."""

    city: City
    current: CurrentWeather
    air_quality: AirQuality | None = None  # None: the AQI source did not answer
    recommendation: Recommendation


class CityComparison(BaseModel):
    """Side-by-side snapshot of two cities, right now."""

    city_a: CitySide
    city_b: CitySide
    activity: Activity
    temperature_delta_c: float  # a - b (positive: a is warmer)
    aqi_delta: int | None  # a - b (positive: a is more polluted); None if either is unknown
    better_city_fa: str  # winner name, or the tie/no-winner verdict in Persian


def _side(
    name: str,
    *,
    cities: CityRepository,
    weather: WeatherProvider,
    air: AirQualityProvider,
    activity: Activity,
) -> CitySide:
    try:
        city = cities.get_by_name(name)
    except CityNotFoundError as error:
        raise ValueError(
            f"شهری با نام «{name}» پیدا نشد؛ از جست‌وجوی فازی شهرها استفاده کنید."
        ) from error

    forecast = weather.get_forecast(city.lat, city.lon, 1)
    try:
        air_quality: AirQuality | None = air.get_air_quality(city.lat, city.lon)
    except ProviderError:
        air_quality = None
    return CitySide(
        city=city,
        current=forecast.current,
        air_quality=air_quality,
        recommendation=should_i(forecast, activity),
    )


def compare_cities(
    name_a: str,
    name_b: str,
    *,
    cities: CityRepository,
    weather: WeatherProvider,
    air: AirQualityProvider,
    activity: Activity = Activity.OUTDOOR_EXERCISE,
) -> CityComparison:
    """Compare two different cities for ``activity`` right now."""
    if name_a.strip() == name_b.strip():
        raise ValueError("دو شهر باید متفاوت باشند")

    side_a = _side(name_a, cities=cities, weather=weather, air=air, activity=activity)
    side_b = _side(name_b, cities=cities, weather=weather, air=air, activity=activity)

    rank_a = _VERDICT_RANK[side_a.recommendation.verdict]
    rank_b = _VERDICT_RANK[side_b.recommendation.verdict]
    if rank_a > rank_b:
        better = side_a.city.name_fa
    elif rank_b > rank_a:
        better = side_b.city.name_fa
    elif rank_a == 2:
        better = f"هر دو برای {activity.label_fa} مناسب‌اند"
    elif rank_a == 0:
        better = f"برای {activity.label_fa} هیچ‌کدام مناسب نیستند"
    else:
        better = f"هر دو با احتیاط برای {activity.label_fa}"

    return CityComparison(
        city_a=side_a,
        city_b=side_b,
        activity=activity,
        temperature_delta_c=round(side_a.current.temperature_c - side_b.current.temperature_c, 1),
        aqi_delta=_aqi_delta(side_a, side_b),
        better_city_fa=better,
    )


def _aqi_value(side: CitySide) -> int | None:
    return side.air_quality.aqi_us if side.air_quality is not None else None


def _aqi_delta(side_a: CitySide, side_b: CitySide) -> int | None:
    a, b = _aqi_value(side_a), _aqi_value(side_b)
    return a - b if a is not None and b is not None else None


def _num_fa(value: float) -> str:
    from nasim.text_fa import to_persian_digits

    return to_persian_digits(f"{value:g}")


def _side_line(side: CitySide) -> str:
    aqi = side.air_quality
    if aqi is not None and aqi.aqi_us is not None and aqi.category is not None:
        air_text = f"شاخص {_num_fa(aqi.aqi_us)} — {aqi.category.label_fa} (برآورد مدل)"
    else:
        air_text = "شاخص هوا در دسترس نیست"
    reasons = "؛ ".join(side.recommendation.reasons_fa)
    verdict = side.recommendation.verdict.label_fa
    if reasons:
        verdict += f" ({reasons})"
    return (
        f"{side.city.name_fa}: {side.current.condition.label_fa}، "
        f"{_num_fa(side.current.temperature_c)} درجه · {air_text} · "
        f"{side.recommendation.activity.label_fa}: {verdict}"
    )


def format_comparison_fa(comparison: CityComparison) -> str:
    """Render the comparison as compact Persian text (no emoji)."""
    lines: list[str] = [
        f"مقایسه‌ی {comparison.city_a.city.name_fa} ↔ {comparison.city_b.city.name_fa}"
    ]
    lines.append(_side_line(comparison.city_a))
    lines.append(_side_line(comparison.city_b))

    delta_t = comparison.temperature_delta_c
    if delta_t == 0:
        lines.append("دما: هر دو شهر هم‌دمایند")
    else:
        warmer, colder = (
            (comparison.city_a.city.name_fa, comparison.city_b.city.name_fa)
            if delta_t > 0
            else (comparison.city_b.city.name_fa, comparison.city_a.city.name_fa)
        )
        lines.append(f"دما: {warmer} {_num_fa(abs(delta_t))} درجه گرم‌تر از {colder}")

    delta_aqi = comparison.aqi_delta
    if delta_aqi is None:
        lines.append("کیفیت هوا: داده‌ی دست‌کم یکی از دو شهر در دسترس نیست؛ مقایسه نشد")
    elif delta_aqi == 0:
        lines.append("کیفیت هوا: شاخص هر دو برابر است (برآورد مدل)")
    else:
        cleaner, dirtier = (
            (comparison.city_a.city.name_fa, comparison.city_b.city.name_fa)
            if delta_aqi < 0
            else (comparison.city_b.city.name_fa, comparison.city_a.city.name_fa)
        )
        lines.append(
            f"کیفیت هوا: هوای {cleaner} {_num_fa(abs(delta_aqi))} واحد تمیزتر از "
            f"{dirtier} است (برآورد مدل)"
        )

    lines.append(f"نتیجه برای {comparison.activity.label_fa}: {comparison.better_city_fa}")
    return "\n".join(lines)


__all__ = ["CityComparison", "CitySide", "compare_cities", "format_comparison_fa"]
