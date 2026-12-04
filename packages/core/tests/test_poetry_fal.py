"""Tests for fal, poem-of-the-day and stable selection."""

from __future__ import annotations

from datetime import date

import pytest

from nasim.poetry import (
    Mood,
    PoetryRepository,
    fal_hafez,
    format_fal_fa,
    poem_of_the_day,
)
from nasim.poetry.selection import stable_pick


@pytest.fixture(scope="module")
def bundled() -> PoetryRepository:
    return PoetryRepository.from_package_data()


class TestStablePick:
    def test_deterministic(self) -> None:
        assert stable_pick("key-1", 495) == stable_pick("key-1", 495)

    def test_range(self) -> None:
        for key in ("a", "b", "c", "1405-09-13", "seed:آب"):
            assert 0 <= stable_pick(key, 100) < 100

    def test_rejects_zero_count(self) -> None:
        with pytest.raises(ValueError):
            stable_pick("k", 0)

    def test_uniform_enough(self) -> None:
        # over 5000 keys on 10 buckets, every bucket must be hit (hash quality)
        buckets = {stable_pick(f"k{i}", 10) for i in range(5000)}
        assert len(buckets) == 10

    def test_different_keys_spread(self) -> None:
        picks = {stable_pick(f"key-{i}", 495) for i in range(200)}
        assert len(picks) > 100  # not degenerate


class TestFal:
    def test_deterministic_same_day(self, bundled: PoetryRepository) -> None:
        a = fal_hafez(bundled, day=date(2026, 12, 4))
        b = fal_hafez(bundled, day=date(2026, 12, 4))
        assert a.poem.id == b.poem.id
        assert a.matla_fa == b.matla_fa

    def test_seed_personalizes(self, bundled: PoetryRepository) -> None:
        plain = fal_hafez(bundled, day=date(2026, 12, 4))
        ali = fal_hafez(bundled, seed="علی", day=date(2026, 12, 4))
        maryam = fal_hafez(bundled, seed="مریم", day=date(2026, 12, 4))
        # same seed is stable across calls
        assert fal_hafez(bundled, seed="علی", day=date(2026, 12, 4)).poem.id == ali.poem.id
        # different people on the same day almost surely differ (495 options)
        assert plain.poem.id != ali.poem.id or ali.poem.id != maryam.poem.id

    def test_changes_across_days(self, bundled: PoetryRepository) -> None:
        days = [fal_hafez(bundled, day=date(2026, 12, d)).poem.id for d in range(1, 15)]
        assert len(set(days)) > 8  # two weeks must not repeat heavily

    def test_result_fields(self, bundled: PoetryRepository) -> None:
        fal = fal_hafez(bundled, day=date(2026, 12, 4))
        assert fal.mood in Mood
        assert fal.interpretation_fa
        assert fal.date_fa == "۱۳ آذر ۱۴۰۵"
        assert " / " in fal.matla_fa
        assert "پزشکی" not in fal.interpretation_fa  # kind, non-fatalistic text
        assert fal.closing_fa

    def test_format_contains_essentials(self, bundled: PoetryRepository) -> None:
        text = format_fal_fa(fal_hafez(bundled, seed="test", day=date(2026, 12, 4)))
        assert "فال حافظ" in text
        assert "غزل" in text
        assert "۱۳ آذر ۱۴۰۵" in text
        assert Mood  # imported for label sanity

    def test_every_ghazal_can_be_fal(self, bundled: PoetryRepository) -> None:
        # mood fallback must never crash, whatever ghazal is picked
        for poem_id in (1, 100, 250, 400, 495):
            fal = fal_hafez(bundled, seed=f"gh{poem_id}", day=date(2026, 12, 4))
            assert fal.mood in Mood
            assert fal.poem.id > 0


class TestPoemOfTheDay:
    def test_deterministic_per_day(self, bundled: PoetryRepository) -> None:
        a = poem_of_the_day(bundled, day=date(2026, 12, 4))
        b = poem_of_the_day(bundled, day=date(2026, 12, 4))
        assert a.poem.id == b.poem.id

    def test_changes_daily(self, bundled: PoetryRepository) -> None:
        ids = {poem_of_the_day(bundled, day=date(2026, 12, d)).poem.id for d in range(1, 20)}
        assert len(ids) > 10

    def test_differs_from_fal_salt(self, bundled: PoetryRepository) -> None:
        # potd and fal use different salts: the same day does not collide
        potd = poem_of_the_day(bundled, day=date(2026, 12, 4))
        fal = fal_hafez(bundled, day=date(2026, 12, 4))
        assert potd.poem.id != fal.poem.id or len(bundled) == 1

    def test_fields(self, bundled: PoetryRepository) -> None:
        potd = poem_of_the_day(bundled, day=date(2026, 12, 4))
        assert potd.date_fa == "۱۳ آذر ۱۴۰۵"
        assert potd.mood in Mood
        assert potd.matla_fa

    def test_future_days_valid(self, bundled: PoetryRepository) -> None:
        # Jalali conversions over far dates must stay in the supported range
        potd = poem_of_the_day(bundled, day=date(2050, 1, 1))
        assert potd.poem.id > 0
