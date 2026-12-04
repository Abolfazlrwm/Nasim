"""Tests for FaLabeledEnum JSON serialization (Persian labels on the wire)."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from pydantic import BaseModel

from nasim.aqi import AQICategory
from nasim.aqi.models import AirQuality, Pollutant
from nasim.decision import Verdict
from nasim.weather.models import CurrentWeather, condition_from_wmo


class Holder(BaseModel):
    verdict: Verdict
    category: AQICategory


class TestFaLabeledEnum:
    def test_json_dump_is_value_plus_label(self) -> None:
        holder = Holder(verdict=Verdict.YES, category=AQICategory.GOOD)
        data = json.loads(holder.model_dump_json())
        assert data["verdict"] == {"value": "yes", "label_fa": "بله"}
        assert data["category"] == {
            "value": "good",
            "label_fa": "خوب",
            "color_hex": "#00e400",
            "range_label_fa": "۰ تا ۵۰",
        }

    def test_python_mode_keeps_the_member(self) -> None:
        holder = Holder(verdict=Verdict.CAUTION, category=AQICategory.MODERATE)
        assert holder.model_dump()["verdict"] is Verdict.CAUTION

    def test_validation_accepts_plain_strings(self) -> None:
        holder = Holder(verdict="no", category="unhealthy")
        assert holder.verdict is Verdict.NO
        assert holder.category is AQICategory.UNHEALTHY

    def test_nested_in_weather_models(self) -> None:
        current = CurrentWeather(
            time="2026-12-04T14:00",
            temperature_c=12.0,
            apparent_temperature_c=10.0,
            humidity_pct=40.0,
            wind_kmh=8.0,
            wind_direction_deg=270,
            cloud_cover_pct=10.0,
            precipitation_mm=0.0,
            weather_code=0,
            condition=condition_from_wmo(0),
            is_day=True,
        )
        data = json.loads(current.model_dump_json())
        assert data["condition"] == {"value": "clear", "label_fa": "صاف"}

    def test_pollutant_dict_keys_stay_plain(self) -> None:
        air = AirQuality(
            lat=35.69,
            lon=51.42,
            time=datetime(2026, 12, 4, 10, 30, tzinfo=UTC),
            aqi_us=42,
            category=AQICategory.GOOD,
            dominant_pollutant=Pollutant.PM2_5,
            pollutants_ug_m3={Pollutant.PM2_5: 12.0},
            provider="fake",
            model_estimate=True,
        )
        data = json.loads(air.model_dump_json())
        assert list(data["pollutants_ug_m3"]) == ["pm2_5"]
        assert data["dominant_pollutant"] == "pm2_5"
        assert data["dominant_pollutant_fa"] == "ذرات معلق کمتر از ۲.۵ میکرون"
