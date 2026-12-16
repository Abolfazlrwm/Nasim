"""Tests for the cities dataset and fuzzy Persian search."""

from __future__ import annotations

import pytest

from nasim.cities import CityRepository, get_default_repository
from nasim.cities.models import City
from nasim.cities.normalize import normalize_fa
from nasim.errors import CityNotFoundError


@pytest.fixture(scope="module")
def repo() -> CityRepository:
    return CityRepository.from_package_data()


class TestDatasetIntegrity:
    def test_dataset_is_large_enough(self, repo: CityRepository) -> None:
        # Spec: at least all provincial capitals + major cities (~150+).
        assert len(repo.all()) >= 150

    def test_all_provinces_covered(self, repo: CityRepository) -> None:
        assert len(repo.provinces()) == 31

    def test_ids_unique(self, repo: CityRepository) -> None:
        ids = [city.id for city in repo.all()]
        assert len(ids) == len(set(ids))

    def test_coordinates_inside_iran(self, repo: CityRepository) -> None:
        for city in repo.all():
            assert 24.5 <= city.lat <= 40.5, city.name_en
            assert 43.5 <= city.lon <= 64.5, city.name_en

    def test_persian_names_non_empty(self, repo: CityRepository) -> None:
        for city in repo.all():
            assert city.name_fa.strip()
            assert city.province_fa.strip()

    def test_provincial_capitals_present(self, repo: CityRepository) -> None:
        capitals = [
            "تهران",
            "مشهد",
            "اصفهان",
            "کرج",
            "شیراز",
            "تبریز",
            "قم",
            "اهواز",
            "کرمانشاه",
            "ارومیه",
            "رشت",
            "زاهدان",
            "همدان",
            "کرمان",
            "یزد",
            "اردبیل",
            "بندرعباس",
            "اراک",
            "زنجان",
            "سنندج",
            "قزوین",
            "خرم‌آباد",
            "گرگان",
            "ساری",
            "شهرکرد",
            "بوشهر",
            "بیرجند",
            "ایلام",
            "یاسوج",
            "سمنان",
            "بجنورد",
        ]
        for name in capitals:
            assert repo.get_by_name(name).name_fa == name

    def test_sorted_by_population(self, repo: CityRepository) -> None:
        populations = [city.population for city in repo.all()]
        assert populations == sorted(populations, reverse=True)


class TestNormalization:
    def test_arabic_to_persian_letters(self) -> None:
        assert normalize_fa("تهـــراني") == normalize_fa("تهرانی")

    def test_zwnj_removed(self) -> None:
        assert normalize_fa("خرم\u200cآباد") == normalize_fa("خرمآباد")

    def test_persian_digits(self) -> None:
        assert normalize_fa("کرج۱۲۳") == "کرج123"

    def test_whitespace_collapsed(self) -> None:
        assert normalize_fa("  bandar   abbas ") == "bandar abbas"


class TestSearch:
    def test_exact_persian(self, repo: CityRepository) -> None:
        results = repo.search("تهران")
        assert results[0].name_en == "Tehran"

    def test_exact_english_casefold(self, repo: CityRepository) -> None:
        results = repo.search("MASHHAD")
        assert results[0].name_fa == "مشهد"

    def test_arabic_yeh_kaf_variants(self, repo: CityRepository) -> None:
        # Input typed with Arabic ي / ك must still find Persian names.
        results = repo.search("شيراز")  # Arabic Yeh
        assert results[0].name_en == "Shiraz"
        results = repo.search("كرج")  # Arabic Kaf
        assert results[0].name_en == "Karaj"

    def test_zwnj_input(self, repo: CityRepository) -> None:
        results = repo.search("خرم\u200cآباد")
        assert results[0].name_en == "Khorramabad"

    def test_prefix_and_substring(self, repo: CityRepository) -> None:
        results = repo.search("بندر")
        names = [c.name_fa for c in results]
        assert "بندرعباس" in names and "بندر انزلی" in names

    def test_fuzzy_typo(self, repo: CityRepository) -> None:
        results = repo.search("tehrn")  # one letter missing
        assert results and results[0].name_en == "Tehran"

    def test_limit(self, repo: CityRepository) -> None:
        assert len(repo.search("ب", limit=5)) <= 5

    def test_popularity_tiebreak(self, repo: CityRepository) -> None:
        # Many cities contain "آباد"; the biggest one must come first.
        results = repo.search("آباد")
        assert results[0].population >= results[-1].population

    def test_empty_query(self, repo: CityRepository) -> None:
        assert repo.search("   ") == []

    def test_no_match(self, repo: CityRepository) -> None:
        assert repo.search("qqqqzzzz") == []


class TestLookup:
    def test_get_by_name(self, repo: CityRepository) -> None:
        city = repo.get_by_name("یزد")
        assert city.province_fa == "یزد"

    def test_pasted_rtl_label_uses_the_exact_city_key(self, repo: CityRepository) -> None:
        assert repo.get_by_name("\u200fيزد\u200e") == repo.get_by_name("یزد")

    def test_get_by_name_unknown_raises(self, repo: CityRepository) -> None:
        with pytest.raises(CityNotFoundError):
            repo.get_by_name("نا‌موجود")

    def test_persian_user_message(self, repo: CityRepository) -> None:
        with pytest.raises(CityNotFoundError) as exc_info:
            repo.get_by_name("نا‌موجود")
        assert "شهر" in exc_info.value.user_message_fa

    def test_default_repository_is_cached(self) -> None:
        assert get_default_repository() is get_default_repository()


class TestCityModel:
    def test_label_fa(self) -> None:
        city = City(
            id=1,
            name_fa="تهران",
            name_en="Tehran",
            province_fa="تهران",
            province_en="Tehran",
            lat=35.6892,
            lon=51.389,
            population=7153309,
        )
        assert city.label_fa() == "تهران، تهران"
