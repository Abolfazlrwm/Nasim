"""Alert models: severities, kinds and user-configurable thresholds.

The default thresholds follow public reference scales — US EPA AQI
categories, the WHO UV Index bands and Beaufort-like wind bands — and
every user-facing output carries the honest disclaimer that these are
**generic thresholds on a model estimate**, not an official met
service warning and not medical advice.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from nasim.enums import FaLabeledEnum

ALERTS_DISCLAIMER_FA = (
    "این هشدارها از آستانه‌های عمومی (شاخص AQI آمریکا، شاخص UV سازمان "
    "بهداشت جهانی و باد به مقیاس بوفورت) روی برآورد مدل Open-Meteo ساخته "
    "شده‌اند و هشدار رسمی سازمان هواشناسی یا توصیه‌ی پزشکی نیستند."
)


class AlertSeverity(FaLabeledEnum):
    """How urgent an alert is; PWA colors come from ``color_hex``."""

    INFO = "info"
    CAUTION = "caution"
    WARNING = "warning"
    DANGER = "danger"

    @property
    def label_fa(self) -> str:
        return _SEVERITY_LABELS_FA[self]

    @property
    def color_hex(self) -> str:
        return _SEVERITY_COLORS[self]

    @property
    def rank(self) -> int:
        """Higher = more urgent; used to sort alerts."""
        return _SEVERITY_RANK[self]


_SEVERITY_LABELS_FA: dict[AlertSeverity, str] = {
    AlertSeverity.INFO: "اطلاع",
    AlertSeverity.CAUTION: "احتیاط",
    AlertSeverity.WARNING: "هشدار",
    AlertSeverity.DANGER: "خطر",
}
_SEVERITY_COLORS: dict[AlertSeverity, str] = {
    AlertSeverity.INFO: "#0ea5e9",
    AlertSeverity.CAUTION: "#d97706",
    AlertSeverity.WARNING: "#ea580c",
    AlertSeverity.DANGER: "#dc2626",
}
_SEVERITY_RANK: dict[AlertSeverity, int] = {
    AlertSeverity.INFO: 0,
    AlertSeverity.CAUTION: 1,
    AlertSeverity.WARNING: 2,
    AlertSeverity.DANGER: 3,
}


class AlertKind(FaLabeledEnum):
    """What the alert is about; stable machine code for the wire."""

    AIR_QUALITY = "air_quality"
    HEAT = "heat"
    COLD = "cold"
    WIND = "wind"
    UV = "uv"
    HEAVY_RAIN = "heavy_rain"
    THUNDERSTORM = "thunderstorm"
    SNOW = "snow"
    FOG = "fog"

    @property
    def label_fa(self) -> str:
        return _KIND_LABELS_FA[self]


_KIND_LABELS_FA: dict[AlertKind, str] = {
    AlertKind.AIR_QUALITY: "کیفیت هوا",
    AlertKind.HEAT: "گرما",
    AlertKind.COLD: "سرما",
    AlertKind.WIND: "باد",
    AlertKind.UV: "اشعه‌ی فرابنفش",
    AlertKind.HEAVY_RAIN: "بارش سنگین",
    AlertKind.THUNDERSTORM: "رعدوبرق",
    AlertKind.SNOW: "برف",
    AlertKind.FOG: "مه",
}


class Alert(BaseModel):
    """One active alert with its Persian display text."""

    kind: AlertKind
    severity: AlertSeverity
    title_fa: str
    message_fa: str = Field(description="One concrete, actionable Persian sentence")


class AlertThresholds(BaseModel):
    """Configurable trigger points (defaults follow public scales).

    Evidence for the defaults: US EPA AQI category boundaries (151/201/301),
    WHO UV Index bands (8+ very high, 11+ extreme), Beaufort-scale wind
    bands (~50 km/h ≈ force 7 "near gale", ~70 km/h ≈ force 8+), apparent
    temperature 40/45 °C and −5/−15 °C as common heat/cold stress bands,
    and 20/50 mm daily rain as heavy/extreme precipitation bands.
    """

    model_config = ConfigDict(frozen=True)

    aqi_unhealthy: int = Field(default=151, ge=0)
    aqi_very_unhealthy: int = Field(default=201, ge=0)
    aqi_hazardous: int = Field(default=301, ge=0)
    aqi_usg_for_sensitive: int = Field(default=101, ge=0)
    heat_caution_c: float = Field(default=40.0)
    heat_danger_c: float = Field(default=45.0)
    cold_caution_c: float = Field(default=-5.0)
    cold_danger_c: float = Field(default=-15.0)
    wind_caution_kmh: float = Field(default=50.0)
    wind_danger_kmh: float = Field(default=70.0)
    uv_caution: float = Field(default=8.0)
    uv_danger: float = Field(default=11.0)
    rain_caution_mm: float = Field(default=20.0)
    rain_danger_mm: float = Field(default=50.0)
