"""All text and terms here are SYNTHETIC unless a test loads the project's own profile."""

import unicodedata
from pathlib import Path

import pytest

from tender_radar.collect.sources.registry import SOURCES
from tender_radar.core.errors import ProfileError
from tender_radar.core.notice import SourceText
from tender_radar.selection.search_terms import (
    Hit,
    IgnoreRule,
    LanguageTerms,
    SearchTerms,
    TermMatch,
    Tier,
    load_search_terms,
)

PROJECT_PROFILE = Path(__file__).parents[1] / "config" / "product_profile.toml"
TERMS = SearchTerms(
    {
        "ko": LanguageTerms(core=("분전반", "배전반"), broader=("차단기", "MCC")),
        "en": LanguageTerms(core=("switchboard",), broader=()),
    }
)


def korean(value: str, field: str = "title") -> SourceText:
    return SourceText(field, "ko", value)


def write(folder: Path, text: str) -> Path:
    path = folder / "profile.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_a_core_term_makes_a_core_match_and_every_hit_is_reported_core_first() -> None:
    match = TERMS.match([korean("시험용 MCC (합성)"), korean("분전반 2면", "description")])

    assert match == TermMatch(Tier.CORE, (Hit("분전반", "description"), Hit("MCC", "title")))


def test_only_broader_terms_make_a_broader_match() -> None:
    assert TERMS.match([korean("시험용 차단기")]) == TermMatch(
        Tier.BROADER, (Hit("차단기", "title"),)
    )


def test_letter_case_is_ignored() -> None:
    match = TERMS.match([SourceText("subject", "en", "Test SwitchBoard")])

    assert match == TermMatch(Tier.CORE, (Hit("switchboard", "subject"),))


def test_decomposed_korean_still_matches() -> None:
    decomposed = unicodedata.normalize("NFD", "시험용 분전반")
    assert decomposed != "시험용 분전반"

    assert TERMS.match([korean(decomposed)]) is not None


def test_each_text_is_checked_only_with_its_own_languages_terms() -> None:
    assert TERMS.match([SourceText("subject", "en", "분전반")]) is None


def test_codes_are_not_searched() -> None:
    assert TERMS.match([SourceText("code", None, "분전반")]) is None


def test_text_without_a_term_does_not_match() -> None:
    assert TERMS.match([korean("시험용 차량 임차")]) is None


def test_a_language_without_terms_stops_instead_of_matching_nothing() -> None:
    with pytest.raises(ProfileError, match="no search terms for: ja"):
        TERMS.match([SourceText("title", "ja", "試験")])
    with pytest.raises(ProfileError, match="no search terms for: ja"):
        TERMS.require(["ko", "ja"])


def test_the_project_profile_covers_every_chosen_source_language() -> None:
    terms = load_search_terms(PROJECT_PROFILE)

    terms.require([language for source in SOURCES for language in source.info.languages])
    assert "분전반" in terms.by_language["ko"].core
    assert "차단기" in terms.by_language["ko"].broader
    assert "switchgear" in terms.by_language["en"].core
    assert "配電板" in terms.by_language["zh-Hant"].core


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("not toml [", "cannot read"),
        ("[other]\n", "tables are missing"),
        ("search_terms = 1\n", "tables are missing"),
        ("[search_terms]\nko = 1\n", "must be a table"),
        ('[search_terms.ko]\ncore = ["a"]\n', "broader must be a list"),
        ('[search_terms.ko]\ncore = "a"\nbroader = []\n', "core must be a list"),
        ("[search_terms.ko]\ncore = []\nbroader = []\n", "must not be empty"),
        ('[search_terms.ko]\ncore = [" "]\nbroader = []\n', "blank or non-text"),
        ("[search_terms.ko]\ncore = [1]\nbroader = []\n", "blank or non-text"),
        ('[search_terms.ko]\ncore = ["a"]\nbroader = ["A"]\n', "lists a term twice"),
        ('[search_terms.ko]\ncore = ["a"]\nbroader = []\nbroder = []\n', "unknown keys"),
        ('[search_terms.ko]\ncore = ["a"]\nbroader = []\nignore = 1\n', "must be a table"),
        (
            '[search_terms.ko]\ncore = ["a"]\nbroader = []\n[search_terms.ko.ignore.b]\n'
            "above_kv = 52\n",
            "not one of the language's terms",
        ),
        (
            '[search_terms.ko]\ncore = ["a"]\nbroader = []\n[search_terms.ko.ignore.a]\n'
            "above_kv = 0\n",
            "positive number",
        ),
        (
            '[search_terms.ko]\ncore = ["a"]\nbroader = []\n[search_terms.ko.ignore.a]\n'
            "above_kv = true\n",
            "positive number",
        ),
        (
            '[search_terms.ko]\ncore = ["a"]\nbroader = []\n[search_terms.ko.ignore.a]\n'
            "words = []\n",
            "needs words or above_kv",
        ),
        (
            '[search_terms.ko]\ncore = ["a"]\nbroader = []\n[search_terms.ko.ignore.a]\n'
            "word = []\n",
            "may only have",
        ),
    ],
)
def test_a_faulty_profile_stops_the_run(tmp_path: Path, text: str, message: str) -> None:
    with pytest.raises(ProfileError, match=message):
        load_search_terms(write(tmp_path, text))


def test_a_missing_profile_stops_the_run(tmp_path: Path) -> None:
    with pytest.raises(ProfileError, match="cannot read"):
        load_search_terms(tmp_path / "absent.toml")


GIS_TERMS = SearchTerms(
    {
        "ko": LanguageTerms(
            core=("분전반",),
            broader=("GIS", "MCC"),
            ignore={"GIS": IgnoreRule(words=("DB",), above_kv=52)},
        ),
        "en": LanguageTerms(core=("switchboard",), broader=()),
    }
)


@pytest.mark.parametrize(
    ("value", "matches"),
    [
        ("합성 DGIST 시험", False),
        ("합성 TGIS 카드", False),
        ("합성 GIS교체", True),
        ("합성 (GIS) 1식", True),
        ("합성 MCCB 교체", False),
        ("합성 mcc반", True),
    ],
)
def test_capital_terms_match_only_as_whole_words(value: str, matches: bool) -> None:
    assert (GIS_TERMS.match([korean(value)]) is not None) is matches


def test_other_latin_terms_must_start_a_word() -> None:
    assert GIS_TERMS.match([SourceText("t", "en", "Main switchboards")]) is not None
    assert GIS_TERMS.match([SourceText("t", "en", "Mainswitchboard")]) is None


def test_an_ignore_word_drops_the_hit_and_says_why() -> None:
    match, ignored = GIS_TERMS.check([korean("합성 GIS DB 구축")])

    assert match is None
    assert ignored == ("GIS: ignored because the text has 'DB' (title)",)


def test_a_hit_is_dropped_only_when_every_stated_voltage_is_above_the_limit() -> None:
    assert GIS_TERMS.match([korean("합성 GIS(170KV_2000A) 1식")]) is None
    assert GIS_TERMS.match([korean("합성 154kV 변전소 23kV GIS")]) is not None
    assert GIS_TERMS.match([korean("합성 GIS 교체")]) is not None


def test_other_hits_still_match_and_the_dropped_one_is_kept_with_the_match() -> None:
    match, ignored = GIS_TERMS.check([korean("합성 분전반 및 GIS(170kV)")])

    assert match is not None
    assert match.hits == (Hit("분전반", "title"),)
    assert match.ignored == ignored
    assert len(ignored) == 1


def test_the_project_profile_ignores_gis_outside_the_scope() -> None:
    terms = load_search_terms(PROJECT_PROFILE)

    assert terms.match([korean("합성 DGIST 용역")]) is None
    assert terms.match([korean("합성 GIS DB 구축 용역")]) is None
    assert terms.match([korean("합성 GIS(170KV_1250A) 1식")]) is None
    assert terms.match([korean("합성 23kV 장기사용 GIS 교체")]) is not None
    assert terms.match([korean("합성 MCCB 교체")]) is not None
