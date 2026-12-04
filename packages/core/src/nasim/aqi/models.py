"""Air quality models."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field, computed_field

from nasim.aqi.categories import AQICategory

MODEL_ESTIMATE_NOTE_FA = "برآورد مدل هواشناسی (نه ایستگاه زمینی)"


class Pollutant(StrEnum):
    """Pollutants tracked by the AQI provider (concentrations in µg/m³).

    Stays a plain StrEnum on the JSON wire: it is used both as a dict key
    (``pollutants_ug_m3``) and as a field value, and dict keys must stay
    plain strings. The Persian label is exposed through the computed
    ``dominant_pollutant_fa`` field on :class:`AirQuality`.
    """

    PM2_5 = "pm2_5"
    PM10 = "pm10"
    O3 = "ozone"
    NO2 = "nitrogen_dioxide"
    SO2 = "sulphur_dioxide"
    CO = "carbon_monoxide"

    @property
    def label_fa(self) -> str:
        return _POLLUTANT_LABELS_FA[self]


_POLLUTANT_LABELS_FA: dict[Pollutant, str] = {
    Pollutant.PM2_5: "ذرات معلق کمتر از ۲.۵ میکرون",
    Pollutant.PM10: "ذرات معلق کمتر از ۱۰ میکرون",
    Pollutant.O3: "ازن سطحی",
    Pollutant.NO2: "دی‌اکسید نیتروژن",
    Pollutant.SO2: "دی‌اکسید گوگرد",
    Pollutant.CO: "مونوکسید کربن",
}

# Maps an Open-Meteo per-pollutant sub-index key to the Pollutant it belongs
# to. Verified against a live Open-Meteo air-quality response (see
# docs/data-sources.md; the official spec does not list these keys yet, so
# all of them are treated as optional).
US_AQI_SUBINDEX_KEYS: dict[str, Pollutant] = {
    "us_aqi_pm2_5": Pollutant.PM2_5,
    "us_aqi_pm10": Pollutant.PM10,
    "us_aqi_ozone": Pollutant.O3,
    "us_aqi_nitrogen_dioxide": Pollutant.NO2,
    "us_aqi_sulphur_dioxide": Pollutant.SO2,
    "us_aqi_carbon_monoxide": Pollutant.CO,
}


class AirQuality(BaseModel):
    """Air-quality snapshot for a point, US EPA AQI scale."""

    lat: float
    lon: float
    time: datetime = Field(description="Local time of the estimate")
    aqi_us: int | None = Field(default=None, ge=0, description="US AQI index value")
    category: AQICategory | None = Field(
        default=None, description="Category derived from aqi_us; None when aqi missing"
    )
    dominant_pollutant: Pollutant | None = Field(
        default=None, description="Pollutant with the highest sub-index"
    )
    pollutants_ug_m3: dict[Pollutant, float] = Field(default_factory=dict)
    provider: str = Field(description="Provider name, e.g. open-meteo")
    model_estimate: bool = Field(
        default=True,
        description="True when the value is a model estimate (not a ground station)",
    )

    def note_fa(self) -> str:
        """Honest labeling required on every user-facing AQI output."""
        return MODEL_ESTIMATE_NOTE_FA

    @computed_field  # type: ignore[prop-decorator]
    @property
    def dominant_pollutant_fa(self) -> str | None:
        """Persian label of the dominant pollutant for HTTP consumers."""
        if self.dominant_pollutant is None:
            return None
        return self.dominant_pollutant.label_fa
