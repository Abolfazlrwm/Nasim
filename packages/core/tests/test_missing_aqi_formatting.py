from datetime import date

from nasim.aqi import SensitiveGroup
from nasim.brief import build_daily_brief, format_daily_brief_fa
from nasim.cities import get_default_repository
from nasim.decision import format_comparison_fa
from nasim.decision.compare import compare_cities
from nasim.errors import ProviderError
from nasim.poetry import PoetryRepository


class _Down:
    def get_air_quality(self, lat: float, lon: float):
        raise ProviderError("fixture outage")


def _weather():
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "api/tests"))
    from api_fakes import FakeWeatherProvider

    return FakeWeatherProvider()


def test_brief_and_comparison_text_say_unknown_instead_of_zero() -> None:
    cities = get_default_repository()
    brief = build_daily_brief(
        "تهران",
        cities=cities,
        weather=_weather(),
        air=_Down(),
        poetry=PoetryRepository.from_package_data(),
        group=SensitiveGroup.HEART,
        day=date(2026, 12, 7),
    )
    assert brief.air_quality is None and brief.advice is None
    text = format_daily_brief_fa(brief)
    assert "در دسترس نیست" in text and "شاخص ۰" not in text
    comparison = compare_cities("تهران", "شیراز", cities=cities, weather=_weather(), air=_Down())
    rendered = format_comparison_fa(comparison)
    assert comparison.aqi_delta is None
    assert "مقایسه نشد" in rendered and "شاخص ۰" not in rendered
