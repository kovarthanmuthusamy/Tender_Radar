"""The general questions: "is any equipment bought?", quotes and numbers. All SYNTHETIC."""

from typing import Any

from tender_radar.assess.assessment import evaluate
from tender_radar.core.quotes import quoted_in, source_quote
from tender_radar.decide.decision import Result, decide
from test_assessment import RULES, answer, notice


def with_bought(given: str, quote: str, **changes: Any) -> dict[str, Any]:
    reply = answer(**changes)
    reply["equipment_bought"] = {"answer": given, "quote": quote}
    return reply


def test_a_quoted_no_is_a_firm_no_go_even_with_a_product_term() -> None:
    title = "합성 배전반 개량 공사 책임감리용역"
    result = evaluate(notice(title), with_bought("no", "책임감리용역"), RULES)
    assert result.firm
    assert decide(result, core_term="배전반").result is Result.NO_GO


def test_a_service_reading_alone_no_longer_excludes() -> None:
    title = "합성 배전반 구매 및 유지보수"
    result = evaluate(
        notice(title),
        with_bought("yes", "구매", purchase=("service_only", "유지보수")),
        RULES,
    )
    assert not result.exclusions


def test_a_no_without_a_quote_in_the_text_is_not_trusted() -> None:
    result = evaluate(notice(), with_bought("no", "없는 말"), RULES)
    assert not result.exclusions
    assert result.not_verified


def test_quotes_tolerate_layout_but_never_a_changed_digit() -> None:
    assert quoted_in("配電 設備", "岸電配電設備\uff08含安裝\uff09")  # full-width brackets
    assert quoted_in("분전반\n구매", "합성 분전반 구매")
    assert quoted_in("44\u2013D\u2013A", "부하개폐기(44-D-A-125)")  # en dashes
    assert not quoted_in("24kV", "22kV 배전반")
    assert not quoted_in("125P", "44-D-A-125")


def test_latin_case_is_ignored_but_the_source_wording_is_shown() -> None:
    # Decision 60. An exact match keeps Claude's quote, layout differences included.
    assert source_quote("25.8KV", "합성 25.8KV 부하개폐기") == "25.8KV"
    assert source_quote("분전반\n구매", "합성 분전반 구매") == "분전반\n구매"
    # A match only when case is ignored shows the source's own wording.
    assert source_quote("25.8kV", "합성 25.8KV 부하개폐기") == "25.8KV"
    assert source_quote("eco-부하개폐기", "합성 ECO-부하개폐기 54대") == "ECO-부하개폐기"
    assert source_quote("ä", "Ä") == "Ä"
    # Case can change a unit's meaning, so the card never shows Claude's "mW" for "MW".
    assert source_quote("5 mW", "rated 5 MW output") == "5 MW"
    # Digits still never change.
    assert source_quote("26kV", "합성 25.8KV") is None
    assert source_quote(" ", "합성") is None


def test_the_assessment_shows_the_source_wording_when_only_case_differs() -> None:
    reply = answer(
        voltage=("equipment", "23KV"),
        requirements=[("delivery_place", "test substation", "(시험ss)")],
    )
    result = evaluate(notice(), reply, RULES)
    assert result.voltage is not None and result.voltage.quote == "23kV"
    assert result.voltage_band == "medium"
    assert [(r.kind, r.quote) for r in result.requirements] == [("delivery_place", "(시험SS)")]
    assert result.not_verified == ()


def test_only_numeric_kinds_need_their_numbers_in_the_quote() -> None:
    reply = answer(requirements=[("contract_type", "annual unit price for 2026", "지역제한")])
    kept = evaluate(notice(), reply, RULES)
    assert [r.kind for r in kept.requirements] == ["contract_type"]
    wrong = answer(requirements=[("quantity", "20 panels", "19면")])
    assert evaluate(notice(), wrong, RULES).requirements == ()
