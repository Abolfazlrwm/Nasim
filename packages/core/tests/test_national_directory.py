from __future__ import annotations

from nasim.cities import CityRepository
from nasim.cities.directory import by_admin_id, directory, search_directory


def test_snapshot_is_complete_and_preserves_historical_bookmarks() -> None:
    cities = directory()
    assert len(cities) == len(by_admin_id()) == len({c.id for c in cities}) == 1481
    assert len({c.province_fa for c in cities}) == 31
    assert {c.id for c in CityRepository.from_package_data().all()} <= {c.id for c in cities}
    assert all(c.county_fa and c.name_fa for c in cities)


def test_no_synthetic_location_and_provenance_for_every_point() -> None:
    for city in directory():
        if city.lat is None:
            assert city.lon is None and city.coordinate_source is None
        else:
            assert 24.5 <= city.lat <= 40.5 and city.lon is not None and 43.5 <= city.lon <= 64.5
            assert city.geonames_id and city.coordinate_source
    assert sum(c.lat is not None for c in directory()) == 1008


def test_search_retains_old_spellings_and_disambiguates_by_province() -> None:
    assert any(c.name_fa == "قایم شهر" for c in search_directory("قائم‌شهر", "مازندران"))
    assert all(c.province_fa == "فارس" for c in search_directory("", "فارس"))


def test_city_and_alias_rank_above_other_cities_in_the_same_region() -> None:
    for term in ["اردبیل", "تبریز", "Shiraz"]:
        first = search_directory(term)[0]
        assert term in (first.name_fa, first.name_en)
    assert search_directory("قائم‌شهر")[0].alias == "قائم‌شهر"
    assert search_directory("Shiraz", "Fars")[0].name_fa == "شیراز"
    unlocated = search_directory("", has_coordinates=False)
    assert unlocated and all(c.lat is None for c in unlocated)
    assert search_directory("") == list(directory())
