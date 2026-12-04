"""Tests for the poetry repository, dataset integrity, mood and search."""

from __future__ import annotations

import pytest

from nasim.poetry import Mood, PoetryRepository, search_poems
from nasim.poetry.models import HafezDataset, Poem
from nasim.poetry.mood import dominant_mood, mood_scores


@pytest.fixture(scope="module")
def bundled() -> PoetryRepository:
    return PoetryRepository.from_package_data()


def tiny_dataset() -> str:
    """A minimal synthetic dataset for behavior-only tests."""
    import json

    payload = {
        "schema_version": 1,
        "description": "تست",
        "source": {"work": "test", "transcription_chain": [], "fetched": "2026-12-04", "note": "n"},
        "poems": [
            {
                "id": 1,
                "couplets": [
                    [
                        "الا یا ایها الساقی ادر کاسا و ناولها",
                        "که عشق آسان نمود اول ولی افتاد مشکلها",
                    ]
                ],
            },
            {
                "id": 2,
                "couplets": [
                    ["بر سر آنم که گر ز دست برآید", "دست به کاری زنم که غصه سر آید"],
                    ["دوش دیدم که ملایک در میخانه زدند", "گل آدم بسرشتند و به پیمانه زدند"],
                ],
            },
        ],
    }
    return json.dumps(payload, ensure_ascii=False)


class TestBundledDataset:
    def test_counts(self, bundled: PoetryRepository) -> None:
        assert len(bundled) == 495
        assert bundled.total_couplets() == 4192

    def test_all_poems_have_valid_pairs(self, bundled: PoetryRepository) -> None:
        for poem in bundled.all():
            assert poem.id >= 1
            for couplet in poem.couplets:
                assert len(couplet) == 2
                assert couplet[0].strip() and couplet[1].strip()

    def test_provenance_available(self, bundled: PoetryRepository) -> None:
        info = bundled.source_info
        assert "public domain" in info["work"].lower()
        assert info["note"]  # attribution note is mandatory

    def test_matla_and_verse_formatting(self, bundled: PoetryRepository) -> None:
        poem = bundled.get(1)
        assert "الساقی" in poem.matla_fa
        assert " / " in poem.matla_fa
        assert poem.verse_fa(1) == poem.matla_fa
        with pytest.raises(ValueError, match="range"):
            poem.verse_fa(99)

    def test_get_unknown_id(self, bundled: PoetryRepository) -> None:
        with pytest.raises(KeyError):
            bundled.get(999)


class TestSchemaValidation:
    def test_odd_hemistichs_rejected(self) -> None:
        with pytest.raises(Exception, match="two non-empty"):
            Poem.model_validate({"id": 1, "couplets": [["یک مصرع"]]})

    def test_duplicate_ids_rejected(self) -> None:
        payload = {
            "schema_version": 1,
            "description": "d",
            "source": {"work": "w", "transcription_chain": [], "fetched": "x", "note": "n"},
            "poems": [
                {"id": 1, "couplets": [["ا", "ب"]]},
                {"id": 1, "couplets": [["ج", "د"]]},
            ],
        }
        with pytest.raises(Exception, match="duplicate"):
            HafezDataset.model_validate(payload)

    def test_empty_hemistich_rejected(self) -> None:
        with pytest.raises(Exception, match="non-empty"):
            Poem.model_validate({"id": 1, "couplets": [["ا", "   "]]})


class TestMood:
    def test_all_ghazals_have_some_mood_or_none_gracefully(self, bundled: PoetryRepository) -> None:
        # not every ghazal must hit keywords, but detection must never crash
        for poem in bundled.all()[:100]:
            mood = dominant_mood(poem)
            assert mood is None or mood in Mood

    def test_scores_sorted_descending(self, bundled: PoetryRepository) -> None:
        poem = bundled.get(1)
        scores = mood_scores(poem)
        counts = [count for _, count in scores]
        assert counts == sorted(counts, reverse=True)

    def test_deterministic(self, bundled: PoetryRepository) -> None:
        poem = bundled.get(42)
        assert dominant_mood(poem) == dominant_mood(poem)

    def test_love_keywords_detected(self) -> None:
        poem = Poem.model_validate(
            {"id": 1, "couplets": [["دلم از عشق تو دیوانه شده", "زبانم قاصد خوش‌خوانه شده"]]}
        )
        assert dominant_mood(poem) is not None
        assert Mood.LOVE in [mood for mood, _ in mood_scores(poem)]

    def test_labels_fa(self) -> None:
        assert Mood.LOVE.label_fa == "عشق"
        assert Mood.FREEDOM.label_fa == "آزادگی و رندی"


class TestSearch:
    def test_exact_hemistich_beats_prefix(self, bundled: PoetryRepository) -> None:
        full = bundled.get(1).matla[0]
        hits = search_poems(bundled, full, limit=3)
        assert hits[0].score == 100
        assert hits[0].couplet_index == 1

    def test_prefix_match(self, bundled: PoetryRepository) -> None:
        hits = search_poems(bundled, "الا یا ایها الساقی", limit=3)
        assert hits
        assert hits[0].score == 90
        assert hits[0].poem.id == 1

    def test_arabic_letters_normalized(self, bundled: PoetryRepository) -> None:
        # Arabic Yeh (ي) must fold onto Persian Yeh (ی) and still match exactly
        hits = search_poems(bundled, "كه عشق آسان نمود اول ول\u064a افتاد مشكل ها")
        assert hits
        assert hits[0].score == 100

    def test_zwnj_normalized(self, bundled: PoetryRepository) -> None:
        # dataset writes «می رود» with a plain space; a ZWNJ query
        # («می‌رود») must match it with the same score
        with_zwnj = search_poems(bundled, "دل می\u200cرود ز دستم")
        with_space = search_poems(bundled, "دل می رود ز دستم")
        assert with_zwnj
        assert [(h.poem.id, h.couplet_index, h.score) for h in with_zwnj[:2]] == [
            (h.poem.id, h.couplet_index, h.score) for h in with_space[:2]
        ]
        assert with_zwnj[0].poem.id == 5
        assert with_zwnj[0].couplet_index == 1

    def test_substring_mid_verse(self, bundled: PoetryRepository) -> None:
        hits = search_poems(bundled, "ملایک در میخانه")
        assert hits
        assert any("میخانه" in hit.hemistich or "می\u200cخانه" in hit.hemistich for hit in hits)

    def test_limit_respected(self, bundled: PoetryRepository) -> None:
        hits = search_poems(bundled, "دل", limit=5)
        assert len(hits) <= 5

    def test_empty_query(self, bundled: PoetryRepository) -> None:
        assert search_poems(bundled, "   ") == []

    def test_no_result(self, bundled: PoetryRepository) -> None:
        assert search_poems(bundled, "xyzzy abracadabra qwerty") == []

    def test_hit_has_poem_and_index(self, bundled: PoetryRepository) -> None:
        hit = search_poems(bundled, "بر سر آنم که گر ز دست")[0]
        assert hit.poem.id == 232  # dataset numbering (kavehbc ghazal #232)
        assert hit.couplet_index == 1
        assert "غصه" in hit.poem.verse_fa(hit.couplet_index)


class TestCustomDataset:
    def test_from_json_synthetic(self) -> None:
        repo = PoetryRepository.from_json(tiny_dataset())
        assert len(repo) == 2
        poem = repo.get(2)
        assert len(poem.couplets) == 2

    def test_custom_dataset_is_searchable(self) -> None:
        repo = PoetryRepository.from_json(tiny_dataset())
        hits = search_poems(repo, "غصه")
        assert hits[0].poem.id == 2
        assert hits[0].couplet_index == 1
