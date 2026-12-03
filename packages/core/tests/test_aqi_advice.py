"""Tests for AQI advice (all 30 category/group combinations)."""

from __future__ import annotations

import pytest

from nasim.aqi import (
    AQICategory,
    SensitiveGroup,
    category_for_aqi,
    get_advice,
)

ALL_CATEGORIES = list(AQICategory)
ALL_GROUPS = list(SensitiveGroup)


class TestSensitiveGroups:
    def test_labels_fa(self) -> None:
        assert SensitiveGroup.NONE.label_fa == "عموم افراد"
        assert SensitiveGroup.RESPIRATORY.label_fa == "بیماران تنفسی (مثل آسم)"
        assert SensitiveGroup.HEART.label_fa == "بیماران قلبی"


class TestCategorySummary:
    def test_summary_exposed(self) -> None:
        assert "رضایت‌بخش" in AQICategory.GOOD.summary_fa
        assert "اضطراری" in AQICategory.HAZARDOUS.summary_fa

    def test_range_labels(self) -> None:
        assert AQICategory.GOOD.range_label_fa == "۰ تا ۵۰"
        assert AQICategory.USG.range_label_fa == "۱۰۱ تا ۱۵۰"


class TestAdvice:
    def test_all_combinations_complete(self) -> None:
        # Every category × group must produce a complete, non-empty advice.
        for category in ALL_CATEGORIES:
            for group in ALL_GROUPS:
                advice = get_advice(category, group)
                assert advice.title_fa
                assert advice.summary_fa
                assert len(advice.actions_fa) >= 1
                assert advice.disclaimer_fa
                for action in advice.actions_fa:
                    assert action.strip()

    def test_disclaimer_always_attached(self) -> None:
        advice = get_advice(AQICategory.UNHEALTHY, SensitiveGroup.HEART)
        assert advice.disclaimer_fa == get_advice(AQICategory.GOOD).disclaimer_fa
        assert "پزشکی" in advice.disclaimer_fa

    def test_sensitive_group_gets_extra_action(self) -> None:
        generic = get_advice(AQICategory.USG, SensitiveGroup.NONE)
        respiratory = get_advice(AQICategory.USG, SensitiveGroup.RESPIRATORY)
        assert len(respiratory.actions_fa) > len(generic.actions_fa)
        assert "اسپری" in respiratory.actions_fa[-1]

    def test_none_group_has_only_category_summary(self) -> None:
        advice = get_advice(AQICategory.MODERATE)
        assert advice.actions_fa == [AQICategory.MODERATE.summary_fa]

    def test_title_mentions_group_and_category(self) -> None:
        advice = get_advice(AQICategory.USG, SensitiveGroup.ELDERLY)
        assert "سالمندان" in advice.title_fa
        assert advice.category.label_fa in advice.title_fa

    def test_integration_with_category_for_aqi(self) -> None:
        # The realistic flow: AQI value -> category -> advice.
        advice = get_advice(category_for_aqi(154), SensitiveGroup.CHILD)
        assert advice.category is AQICategory.UNHEALTHY
        assert "کودکان" in advice.title_fa or advice.group.label_fa == "کودکان"

    def test_default_group_is_none(self) -> None:
        assert get_advice(AQICategory.GOOD).group is SensitiveGroup.NONE

    @pytest.mark.parametrize("category", ALL_CATEGORIES)
    def test_every_category_has_group_lines_for_all_groups(self, category: AQICategory) -> None:
        # All non-NONE groups must have a dedicated line for every category,
        # so composition never silently degrades to the generic text.
        from nasim.aqi.advice import _GROUP_ACTIONS_FA  # noqa: PLC0415

        for group in ALL_GROUPS:
            if group is SensitiveGroup.NONE:
                continue
            assert group in _GROUP_ACTIONS_FA, group
            assert category in _GROUP_ACTIONS_FA[group], (group, category)
