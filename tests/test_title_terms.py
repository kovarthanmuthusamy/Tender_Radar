"""All titles and terms here are SYNTHETIC unless a test loads the project's own profile."""

import unicodedata
from pathlib import Path

import pytest

from tender_radar.errors import ProfileError
from tender_radar.title_terms import Tier, TitleMatch, TitleTerms, load_title_terms

PROJECT_PROFILE = Path(__file__).parents[1] / "config" / "product_profile.toml"
TERMS = TitleTerms(core=("분전반", "배전반"), broader=("차단기", "MCC"))


def write(folder: Path, text: str) -> Path:
    path = folder / "profile.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_a_core_term_makes_a_core_match_and_every_term_is_reported() -> None:
    match = TERMS.match("시험용 MCC 및 분전반 (합성)")

    assert match == TitleMatch(Tier.CORE, ("분전반", "MCC"))


def test_only_broader_terms_make_a_broader_match() -> None:
    assert TERMS.match("시험용 차단기") == TitleMatch(Tier.BROADER, ("차단기",))


def test_letter_case_is_ignored() -> None:
    assert TERMS.match("test mcc panel") == TitleMatch(Tier.BROADER, ("MCC",))


def test_decomposed_korean_still_matches() -> None:
    decomposed = unicodedata.normalize("NFD", "시험용 분전반")
    assert decomposed != "시험용 분전반"

    assert TERMS.match(decomposed) == TitleMatch(Tier.CORE, ("분전반",))


def test_a_title_without_terms_does_not_match() -> None:
    assert TERMS.match("시험용 차량 임차") is None


def test_the_project_profile_loads() -> None:
    terms = load_title_terms(PROJECT_PROFILE)

    assert "분전반" in terms.core
    assert "차단기" in terms.broader


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("not toml [", "cannot read"),
        ("[other]\n", "table is missing"),
        ('[title_terms]\ncore = ["a"]\n', "broader must be a list"),
        ('[title_terms]\ncore = "a"\nbroader = []\n', "core must be a list"),
        ("[title_terms]\ncore = []\nbroader = []\n", "must not be empty"),
        ('[title_terms]\ncore = [" "]\nbroader = []\n', "blank or non-text"),
        ("[title_terms]\ncore = [1]\nbroader = []\n", "blank or non-text"),
        ('[title_terms]\ncore = ["a"]\nbroader = ["A"]\n', "listed twice"),
        ('[title_terms]\ncore = ["a"]\nbroader = []\nbroder = []\n', "unknown keys"),
    ],
)
def test_a_faulty_profile_stops_the_run(tmp_path: Path, text: str, message: str) -> None:
    with pytest.raises(ProfileError, match=message):
        load_title_terms(write(tmp_path, text))


def test_a_missing_profile_stops_the_run(tmp_path: Path) -> None:
    with pytest.raises(ProfileError, match="cannot read"):
        load_title_terms(tmp_path / "absent.toml")
