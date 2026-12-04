"""Decision models: verdicts, activities and recommendations."""

from __future__ import annotations

from pydantic import BaseModel, Field

from nasim.enums import FaLabeledEnum


class Verdict(FaLabeledEnum):
    """Three-level verdict, never a bare yes/no for borderline weather."""

    YES = "yes"
    CAUTION = "caution"
    NO = "no"

    @property
    def label_fa(self) -> str:
        return _VERDICT_LABELS_FA[self]


_VERDICT_LABELS_FA: dict[Verdict, str] = {
    Verdict.YES: "بله",
    Verdict.CAUTION: "با احتیاط",
    Verdict.NO: "نه",
}


class Activity(FaLabeledEnum):
    """Everyday activities NASIM can reason about."""

    OUTDOOR_EXERCISE = "outdoor_exercise"
    PICNIC = "picnic"
    LAUNDRY_DRYING = "laundry_drying"
    WINDOW_OPENING = "window_opening"
    CAR_WASH = "car_wash"

    @property
    def label_fa(self) -> str:
        return _ACTIVITY_LABELS_FA[self]


_ACTIVITY_LABELS_FA: dict[Activity, str] = {
    Activity.OUTDOOR_EXERCISE: "ورزش در فضای باز",
    Activity.PICNIC: "پیک‌نیک",
    Activity.LAUNDRY_DRYING: "خشک کردن لباس بیرون",
    Activity.WINDOW_OPENING: "باز کردن پنجره‌ها",
    Activity.CAR_WASH: "شست‌وشوی ماشین",
}


class Recommendation(BaseModel):
    """A rule-based recommendation with transparent Persian reasons."""

    activity: Activity
    verdict: Verdict
    reasons_fa: list[str] = Field(description="Human-readable Persian reasons; empty only for YES")
