"""US AQI categories with Persian names and short public-health wording.

Category boundaries follow the US EPA AQI scale (the scale Open-Meteo uses):
0-50 Good, 51-100 Moderate, 101-150 Unhealthy for Sensitive Groups,
151-200 Unhealthy, 201-300 Very Unhealthy, 301+ Hazardous.

Short descriptions are written by the NASIM project as general public
guidance and are NOT medical advice; that disclaimer ships with every
user-facing output (v0.2.0 adds group-specific advice text).
"""

from __future__ import annotations

from nasim.enums import FaLabeledEnum


class AQICategory(FaLabeledEnum):
    """US EPA AQI categories with Persian labels."""

    GOOD = "good"
    MODERATE = "moderate"
    USG = "usg"
    UNHEALTHY = "unhealthy"
    VERY_UNHEALTHY = "very_unhealthy"
    HAZARDOUS = "hazardous"

    @property
    def label_fa(self) -> str:
        return _CATEGORY_INFO[self].label_fa

    @property
    def color_hex(self) -> str:
        """Colors follow the EPA AQI color palette."""
        return _CATEGORY_INFO[self].color_hex

    @property
    def range_label_fa(self) -> str:
        """AQI value range of the category in Persian digits."""
        return _CATEGORY_INFO[self].range_label_fa

    @property
    def summary_fa(self) -> str:
        """One-sentence general guidance (public info, not medical advice)."""
        return _CATEGORY_INFO[self].summary_fa


class _CategoryInfo:
    __slots__ = ("color_hex", "label_fa", "range_label_fa", "summary_fa")

    def __init__(self, label_fa: str, color_hex: str, range_label_fa: str, summary_fa: str) -> None:
        self.label_fa = label_fa
        self.color_hex = color_hex
        self.range_label_fa = range_label_fa
        self.summary_fa = summary_fa


_CATEGORY_INFO: dict[AQICategory, _CategoryInfo] = {
    AQICategory.GOOD: _CategoryInfo(
        "خوب",
        "#00e400",
        "۰ تا ۵۰",
        "کیفیت هوا رضایت‌بخش است؛ خطر آلودگی برای افراد بسیار کم است.",
    ),
    AQICategory.MODERATE: _CategoryInfo(
        "متوسط",
        "#ffff00",
        "۵۱ تا ۱۰۰",
        "کیفیت هوا قابل قبول است؛ افراد بسیار حساس ممکن است علائم خفیف داشته باشند.",
    ),
    AQICategory.USG: _CategoryInfo(
        "ناسالم برای گروه‌های حساس",
        "#ff7e00",
        "۱۰۱ تا ۱۵۰",
        "کودکان، سالمندان و بیماران تنفسی/قلبی بهتر است فعالیت طولانی در فضای باز را کوتاه کنند.",
    ),
    AQICategory.UNHEALTHY: _CategoryInfo(
        "ناسالم",
        "#ff0000",
        "۱۵۱ تا ۲۰۰",
        "همه افراد ممکن است اثرات سلامتی را تجربه کنند؛ فعالیت شدید بیرون توصیه نمی‌شود.",
    ),
    AQICategory.VERY_UNHEALTHY: _CategoryInfo(
        "بسیار ناسالم",
        "#8f3f97",
        "۲۰۱ تا ۳۰۰",
        "خطر جدی سلامتی برای همه؛ از فعالیت در فضای باز پرهیز کنید.",
    ),
    AQICategory.HAZARDOUS: _CategoryInfo(
        "خطرناک",
        "#7e0023",
        "۳۰۱ به بالا",
        "وضعیت اضطراری سلامت؛ بمانید داخل و پنجره‌ها را ببندید.",
    ),
}


def category_for_aqi(aqi: int) -> AQICategory:
    """Map an AQI value to its category (EPA boundaries, inclusive ranges)."""
    if aqi <= 50:
        return AQICategory.GOOD
    if aqi <= 100:
        return AQICategory.MODERATE
    if aqi <= 150:
        return AQICategory.USG
    if aqi <= 200:
        return AQICategory.UNHEALTHY
    if aqi <= 300:
        return AQICategory.VERY_UNHEALTHY
    return AQICategory.HAZARDOUS
