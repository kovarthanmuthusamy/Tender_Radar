"""All titles are SYNTHETIC; the rules are the project's own file."""

from pathlib import Path

import pytest

from tender_radar.core.errors import ProfileError
from tender_radar.core.notice import Link, LinkKind, Notice, SourceText
from tender_radar.decide.bidder_rules import load_bidder_rules

RULES = load_bidder_rules(Path(__file__).parents[1] / "config" / "bidder_rules.toml")


def notice(title: str, language: str = "ko") -> Notice:
    return Notice(
        source_id="synthetic",
        positions=(1,),
        title=(SourceText("title", language, title),),
        buyer=(SourceText("buyer", language, "합성 기관"),),
        link=Link("https://example.invalid", LinkKind.LIST),
    )


@pytest.mark.parametrize(
    ("title", "quote"),
    [
        ("합성 차단기 구매(중기간제한/제조)", "중기간"),
        ("재공고(중소기업제한총액제조적격) 합성 개폐기", "중소기업제한"),
        ("[소기업/소상공인으로 참여 제한] 합성 개폐기", "소기업"),
        ("[중소기업간경쟁품목] 합성 개폐기", "중소기업간"),
        ("[중소기업 우선조달] 합성 개폐기", "중소기업 우선"),
    ],
)
def test_sme_markers_are_found_and_quoted(title: str, quote: str) -> None:
    (reason,) = RULES.reasons(notice(title))
    assert reason == f"restricted to small and medium companies (`{quote}`)"


def test_names_containing_sme_words_are_not_markers() -> None:
    assert RULES.reasons(notice("2027년 중소기업은행 합성 개폐기 보험")) == ()


def test_a_designated_product_without_a_marker_says_check_the_notice() -> None:
    (reason,) = RULES.reasons(notice("합성 전등분전반 48면"))
    assert "SME-only until 2027-12-31" in reason
    assert "(`분전반`)" in reason
    assert RULES.reasons(notice("합성 에폭시몰드절연부하개폐기 796대")) == ()


def test_other_languages_are_not_checked() -> None:
    assert RULES.reasons(notice("合成 分電盤", "zh-Hant")) == ()


def test_the_kepco_eligibility_note_is_shown_only_for_kepco() -> None:
    import dataclasses

    kepco = dataclasses.replace(
        notice("합성 부하개폐기 54대"), buyer=(SourceText("buyer", "ko", "한국전력공사"),)
    )
    (note,) = RULES.eligibility(kepco)
    assert "유자격 등록" in note
    assert RULES.eligibility(notice("합성 부하개폐기 54대")) == ()
    assert RULES.reasons(kepco) == ()


def test_broken_rules_stop_the_run(tmp_path: Path) -> None:
    path = tmp_path / "rules.toml"
    path.write_text('[korea_sme]\nlanguage = "ko"\nmarkers = ["("]\n', encoding="utf-8")
    with pytest.raises(ProfileError):
        load_bidder_rules(path)
    path.write_text(
        '[korea_sme]\nlanguage = "ko"\nmarkers = []\ndesignated = ["a"]\ndesignated_until = "x"\n',
        encoding="utf-8",
    )
    with pytest.raises(ProfileError):
        load_bidder_rules(path)
