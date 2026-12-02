"""All notices and answers are SYNTHETIC."""

import datetime as dt
from pathlib import Path
from typing import Any

import pytest

from tender_radar.assess.assessment import Assessment, Outcome, evaluate, load_rules
from tender_radar.core.notice import Link, LinkKind, Notice, SourceDate, SourceText
from tender_radar.decide.decision import Fit, Result, decide, decide_all, ordered

RULES = load_rules(Path(__file__).parents[1] / "config" / "assessment.toml")
TITLE = "합성 23kV 분전반 19면 구매 - 지역제한"


def notice(closes: str = "2999-01-02") -> Notice:
    day = dt.date.fromisoformat(closes)
    return Notice(
        source_id="synthetic",
        positions=(1,),
        title=(SourceText("title", "ko", TITLE),),
        buyer=(SourceText("buyer", "ko", "합성 시험기관"),),
        link=Link("https://example.invalid/list", LinkKind.LIST),
        closes=SourceDate("closes", closes, day, None),
    )


def assessed(
    category: str = "distribution_board",
    kind: str = "complete_equipment",
    purchase: str = "direct_supply_stated",
    voltage: tuple[str, str] = ("none_stated", ""),
    requirements: list[tuple[str, str, str]] | None = None,
    closes: str = "2999-01-02",
    quote: str = "분전반",
    bought: tuple[str, str] = ("unclear", ""),
) -> Assessment:
    answer: dict[str, Any] = {
        "equipment_bought": {"answer": bought[0], "quote": bought[1]},
        "equipment": [{"category": category, "quote": quote}],
        "item_kind": {"answer": kind, "quote": "분전반"},
        "purchase_type": {"answer": purchase, "quote": "구매"},
        "voltage": {"describes": voltage[0], "quote": voltage[1]},
        "title_requirements": [
            {"kind": k, "value": v, "quote": q} for k, v, q in (requirements or [])
        ],
    }
    return evaluate(notice(closes), answer, RULES)


def test_go_needs_complete_in_scope_equipment_bought_directly_with_no_doubt() -> None:
    decision = decide(assessed())
    assert decision.result is Result.GO
    assert decision.reasons == ()
    assert decision.fit is Fit.STRONG


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"kind": "part_or_kit"}, "spare part or kit"),
        ({"kind": "unclear"}, "not shown to be complete equipment"),
        ({"purchase": "works_supply_not_shown"}, "contractor"),
        ({"purchase": "unclear"}, "direct purchase not shown"),
        ({"category": "circuit_breaker"}, "not enough information"),
        ({"category": "electricity_meter"}, "not enough information"),
        ({"voltage": ("unclear", "23kV")}, "not clear what it describes"),
        ({"requirements": [("bidder_limit", "regional", "지역제한")]}, "who may bid"),
        ({"quote": "없는 말"}, "did not pass the check against the notice"),
    ],
)
def test_any_doubt_sends_it_to_review(changes: dict[str, Any], reason: str) -> None:
    decision = decide(assessed(**changes))
    assert decision.result is Result.REVIEW
    assert any(reason in item for item in decision.reasons), decision.reasons


def test_a_closing_date_hold_sends_it_to_review() -> None:
    decision = decide(assessed(), hold="no closing date given")
    assert decision.result is Result.REVIEW
    assert "no closing date given" in decision.reasons


@pytest.mark.parametrize(
    "changes",
    [{"category": "transformer"}, {"purchase": "service_only"}, {"voltage": ("equipment", "23kV")}],
)
def test_no_go_only_with_a_checked_exclusion(changes: dict[str, Any]) -> None:
    decision = decide(assessed(**changes))
    excluded = bool(decision.assessment.exclusions)
    assert (decision.result is Result.NO_GO) is excluded
    if excluded:
        assert decision.fit is Fit.NONE
        assert decision.reasons == decision.assessment.exclusions


def test_not_assessed_is_review_never_no_go() -> None:
    item = Assessment(notice(), Outcome.NOT_ASSESSED, "cut off: the reply was cut off")
    decision = decide(item)
    assert decision.result is Result.REVIEW
    assert "Not assessed" in decision.reasoning


def test_reasoning_names_each_checked_fact_and_says_what_is_missing() -> None:
    text = decide(
        assessed(
            purchase="direct_supply_inferred",
            requirements=[("quantity", "19 panels", "19면")],
        )
    ).reasoning
    assert "distribution board (`분전반`)" in text
    assert "purchase inferred" in text
    assert "Voltage: not in source" in text
    assert "Quantity: `19면` (English by Claude, not evidence: 19 panels)" in text


def test_order_is_go_review_no_go_then_fit_then_closing_date() -> None:
    decisions = decide_all(
        [
            assessed(category="transformer"),
            assessed(category="other_equipment", purchase="works_supply_not_shown"),
            assessed(purchase="works_supply_not_shown", closes="2999-01-05"),
            assessed(purchase="works_supply_not_shown", closes="2999-01-03"),
            assessed(),
        ]
    )
    result = [(d.result, d.fit, d.closes_sort_key) for d in ordered(decisions)]
    assert result == [
        (Result.GO, Fit.STRONG, "2999-01-02"),
        (Result.REVIEW, Fit.POSSIBLE, "2999-01-03"),
        (Result.REVIEW, Fit.POSSIBLE, "2999-01-05"),
        (Result.REVIEW, Fit.WEAK, "2999-01-02"),
        (Result.NO_GO, Fit.NONE, "2999-01-02"),
    ]


def test_not_assessed_is_not_rated() -> None:
    item = Assessment(notice(), Outcome.NOT_ASSESSED, "cut off: the reply was cut off")
    assert decide(item).fit is Fit.NOT_RATED


def test_holds_are_matched_by_position() -> None:
    decisions = decide_all([assessed(), assessed()], {1: "closes on the run date"})
    assert [d.result for d in decisions] == [Result.GO, Result.REVIEW]


def test_a_bidder_restriction_reason_says_what_it_is_with_its_quote() -> None:
    decision = decide(assessed(requirements=[("bidder_limit", "regional", "지역제한")]))

    assert decision.result is Result.REVIEW
    assert (
        "the text states a restriction on who may bid: `지역제한` "
        "(English by Claude, not evidence: regional)"
    ) in decision.reasons


def test_review_and_no_go_cannot_exist_without_a_reason() -> None:
    from tender_radar.decide.decision import Decision

    go = decide(assessed())
    with pytest.raises(ValueError):
        Decision(go.assessment, Result.REVIEW, Fit.POSSIBLE, (), "x")
    with pytest.raises(ValueError):
        Decision(go.assessment, Result.NO_GO, Fit.NONE, (), "x")
    with pytest.raises(ValueError):
        Decision(go.assessment, Result.GO, Fit.STRONG, ("a doubt",), "x")


def test_bidder_rule_reasons_make_review_but_never_no_go() -> None:
    go = decide(assessed(), bidders=("restricted to small and medium companies (`중기간`)",))
    assert go.result is Result.REVIEW
    assert go.reasons == ("restricted to small and medium companies (`중기간`)",)
    excluded = decide(assessed(category="transformer"), bidders=("x",))
    assert excluded.result is Result.NO_GO


def test_a_core_term_turns_a_no_go_into_review_unless_nothing_is_bought() -> None:
    relay = decide(assessed(category="protection_relay_or_panel"), core_term="배전반")
    assert relay.result is Result.REVIEW
    assert relay.fit is Fit.POSSIBLE
    assert "`배전반`" in relay.reasons[0]
    assert decide(assessed(category="protection_relay_or_panel")).result is Result.NO_GO
    # A quoted "no equipment is bought" is firm: the core term does not override it.
    nothing = decide(assessed(bought=("no", "구매")), core_term="배전반")
    assert nothing.result is Result.NO_GO
    assert "no equipment is bought" in nothing.reasons[0]


def test_a_core_term_review_keeps_the_other_reasons() -> None:
    relay = decide(
        assessed(
            category="protection_relay_or_panel",
            requirements=[("bidder_limit", "regional", "지역제한")],
        ),
        core_term="배전반",
    )
    assert relay.result is Result.REVIEW
    assert any("who may bid" in reason for reason in relay.reasons), relay.reasons


@pytest.mark.parametrize(
    ("days", "result"), [(0, Result.REVIEW), (2, Result.REVIEW), (3, Result.GO)]
)
def test_too_little_time_to_bid_is_review(days: int, result: Result) -> None:
    decision = decide(assessed(), days_left=days, short_notice_days=3)
    assert decision.result is result
    assert decision.days_left == days
    if result is Result.REVIEW:
        assert decision.reasons == (
            f"closes in {days} day{'' if days == 1 else 's'}; check that a bid can be "
            "prepared in time",
        )


def test_little_time_never_makes_a_no_go_into_review() -> None:
    no_go = decide(assessed(category="transformer"), days_left=1, short_notice_days=3)
    assert no_go.result is Result.NO_GO


def test_eligibility_notes_are_shown_but_do_not_change_the_result() -> None:
    (decision,) = decide_all([assessed()], eligibility=lambda notice: ("registration note",))
    assert decision.result is Result.GO
    assert decision.eligibility == ("registration note",)


def test_a_closing_date_hold_is_not_repeated_as_too_little_time() -> None:
    decision = decide(assessed(), hold="closes on the run date", days_left=0, short_notice_days=3)
    assert decision.reasons == ("closes on the run date",)
