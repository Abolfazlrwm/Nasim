import json
from importlib.resources import files

from nasim.poetry.repository import PoetryRepository
from nasim.poetry.verse_draw import draw_verse


def test_every_card_is_a_real_couplet_with_a_short_reading() -> None:
    repo = PoetryRepository.from_package_data()
    raw = files("nasim").joinpath("data/verse_readings.json").read_text(encoding="utf-8")
    deck = json.loads(raw)
    ids = set()
    for poem, verse, theme in deck["cards"]:
        assert 1 <= verse <= len(repo.get(poem).couplets)
        assert 10 <= len(deck["themes"][theme]["reading"]) <= 160
        ids.add((poem, verse))
    assert len(ids) == len(deck["cards"]) == 4192


def test_exclusion_handles_first_middle_and_last_card(monkeypatch) -> None:
    repo = PoetryRepository.from_package_data()
    monkeypatch.setattr("nasim.poetry.verse_draw.secrets.randbelow", lambda n: n - 1)
    for previous in (0, 139, 4191):
        result = draw_verse(repo, previous)
        assert result.card_id != previous
        assert result.lines == repo.get(result.poem_id).couplets[result.verse_number - 1]
