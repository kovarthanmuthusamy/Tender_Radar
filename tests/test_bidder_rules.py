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


def test_sme_competition_tags_are_left_to_the_general_question() -> None:
    # The assessment's "who may bid?" question reads these, in any language.
    assert RULES.reasons(notice("합성 차단기 구매(중기간제한/제조)")) == ()


def test_names_containing_sme_words_are_not_markers() -> None:
    assert RULES.reasons(notice("2027년 중소기업은행 합성 개폐기 보험")) == ()


def test_a_designated_product_says_check_the_notice() -> None:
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
    path.write_text('[korea_sme]\nlanguage = "ko"\n', encoding="utf-8")
    with pytest.raises(ProfileError):
        load_bidder_rules(path)
    path.write_text(
        '[korea_sme]\nlanguage = "ko"\ndesignated = []\ndesignated_until = "x"\n',
        encoding="utf-8",
    )
    with pytest.raises(ProfileError):
        load_bidder_rules(path)
