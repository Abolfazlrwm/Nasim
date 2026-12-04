"""AQI advice for sensitive groups — general public guidance, in Persian.

Composes per-category advice with group-specific guidance (children,
elderly, respiratory and heart patients). Every output carries the
disclaimer: this is general information from a model estimate, **not
medical advice** — for personal decisions people should consult a doctor.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from nasim.aqi.categories import AQICategory
from nasim.enums import FaLabeledEnum

DISCLAIMER_FA = (
    "این توصیه‌ها اطلاعات عمومی بر پایه‌ی برآورد مدل است و توصیه‌ی پزشکی "
    "نیست؛ برای تصمیم شخصی با پزشک مشورت کنید."
)


class SensitiveGroup(FaLabeledEnum):
    """Groups that react to air pollution earlier or stronger."""

    NONE = "none"
    CHILD = "child"
    ELDERLY = "elderly"
    RESPIRATORY = "respiratory"
    HEART = "heart"

    @property
    def label_fa(self) -> str:
        return _GROUP_LABELS_FA[self]


_GROUP_LABELS_FA: dict[SensitiveGroup, str] = {
    SensitiveGroup.NONE: "عموم افراد",
    SensitiveGroup.CHILD: "کودکان",
    SensitiveGroup.ELDERLY: "سالمندان",
    SensitiveGroup.RESPIRATORY: "بیماران تنفسی (مثل آسم)",
    SensitiveGroup.HEART: "بیماران قلبی",
}


class AQIAdvice(BaseModel):
    """Structured Persian advice for one category/group combination."""

    category: AQICategory
    group: SensitiveGroup
    title_fa: str
    summary_fa: str = Field(description="General one-sentence guidance")
    actions_fa: list[str] = Field(description="Concrete do/avoid actions")
    disclaimer_fa: str = Field(description="Always attached; never removed")


# Group-specific lines by category severity. ``NONE`` groups only get the
# category summary plus the universal actions, the others get one extra line.
_GROUP_ACTIONS_FA: dict[SensitiveGroup, dict[AQICategory, str]] = {
    SensitiveGroup.NONE: {},  # category summary suffices
    SensitiveGroup.CHILD: {
        AQICategory.GOOD: "شرایط بازی در فضای باز مناسب است.",
        AQICategory.MODERATE: "برای بازی‌های طولانی و شدید بیرون مشکلی نیست، ولی اگر سرفه یا تنگی نفس دیدید بازی را کوتاه کنید.",  # noqa: E501
        AQICategory.USG: "بازی‌های طولانی و پرتحرک بیرون را کوتاه‌تر و سبک‌تر کنید.",
        AQICategory.UNHEALTHY: "فعالیت پرتحرک بیرون (ورزش، دویدن) لازم نیست؛ بازی آرام داخل خانه یا سایه بهتر است.",  # noqa: E501
        AQICategory.VERY_UNHEALTHY: "بچه‌ها را بیرون نبرید؛ بازی در خانه.",
        AQICategory.HAZARDOUS: "بچه‌ها به‌هیچ‌وجه بیرون نروند؛ پنجره‌ها بسته بماند.",
    },
    SensitiveGroup.ELDERLY: {
        AQICategory.GOOD: "روز خوبی برای قدم‌زدن و کارهای بیرون است.",
        AQICategory.MODERATE: "اگر احساس ناخوشی دارید پیاده‌روی طولانی را کوتاه کنید.",
        AQICategory.USG: "قدم‌زدن طولانی و کار سنگین بیرون را کوتاه کنید و بین راه استراحت کنید.",
        AQICategory.UNHEALTHY: "از بیرون رفتن غیرضروری پرهیز کنید؛ اگر مجبورید آرام و کوتاه.",
        AQICategory.VERY_UNHEALTHY: "در خانه بمانید؛ خرید و کارها را به دیگران بسپارید.",
        AQICategory.HAZARDOUS: "به‌کلی در خانه بمانید و در صورت نیاز کمک بخواهید.",
    },
    SensitiveGroup.RESPIRATORY: {
        AQICategory.GOOD: "شرایط برای فعالیت روزمره و ورزش سبک مناسب است.",
        AQICategory.MODERATE: "اسپری/داروی خود را در دسترس داشته باشید؛ در صورت تنگی نفس فعالیت را قطع کنید.",  # noqa: E501
        AQICategory.USG: "از فعالیت طولانی و شدید بیرون پرهیز کنید؛ اسپری نجات را همراه داشته باشید.",  # noqa: E501
        AQICategory.UNHEALTHY: "بیرون نروید؛ پنجره‌ها را ببندید و در صورت بروز علائم طبق نقش درمان عمل کنید.",  # noqa: E501
        AQICategory.VERY_UNHEALTHY: "داخل ساختمان بمانید؛ اگر علائم تشدید شد فوراً با پزشک تماس بگیرید.",  # noqa: E501
        AQICategory.HAZARDOUS: "شرایط اورژانسی است؛ داخل بمانید و در صورت علائم فوراً اورژانس را خبر کنید.",  # noqa: E501
    },
    SensitiveGroup.HEART: {
        AQICategory.GOOD: "فعالیت معمول روزانه اشکالی ندارد.",
        AQICategory.MODERATE: "فعالیت معمول ادامه دارد؛ در صورت درد قفسه سینه توقف کنید.",
        AQICategory.USG: "از فعالیت سنگین بیرون پرهیز کنید؛ علائمی مثل تنگی نفس یا تپش قلب را جدی بگیرید.",  # noqa: E501
        AQICategory.UNHEALTHY: "فعالیت بیرون لازم نیست؛ در صورت بروز علائم فوراً با پزشک تماس بگیرید.",  # noqa: E501
        AQICategory.VERY_UNHEALTHY: "در خانه بمانید و برنامه درمان را دقیق ادامه دهید.",
        AQICategory.HAZARDOUS: "وضعیت خطرناک است؛ بیرون نروید و در صورت علائم اورژانس را خبر کنید.",
    },
}


def get_advice(category: AQICategory, group: SensitiveGroup = SensitiveGroup.NONE) -> AQIAdvice:
    """Compose advice for an AQI category and a sensitive group."""
    actions: list[str] = [category.summary_fa]
    group_line = _GROUP_ACTIONS_FA[group].get(category)
    if group_line:
        actions.append(group_line)
    return AQIAdvice(
        category=category,
        group=group,
        title_fa=f"{group.label_fa} — کیفیت هوا: {category.label_fa} ({category.range_label_fa})",
        summary_fa=category.summary_fa,
        actions_fa=actions,
        disclaimer_fa=DISCLAIMER_FA,
    )
