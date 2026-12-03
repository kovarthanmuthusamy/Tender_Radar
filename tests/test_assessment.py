"""Claude is replaced by fake replies here. All notices are SYNTHETIC."""

import json
from pathlib import Path
from typing import Any

import pytest

from tender_radar.assess.assessment import (
    Flag,
    Outcome,
    Scope,
    assess,
    evaluate,
    kilovolts,
    load_rules,
)
from tender_radar.assess.llm import Claude, ClaudeError, ModelSettings
from tender_radar.core.errors import ProfileError
from tender_radar.core.notice import Link, LinkKind, Notice, SourceText
from tender_radar.selection.screening import Instructions, load_instructions

ROOT = Path(__file__).parents[1]
RULES = load_rules(ROOT / "config" / "assessment.toml")
PRICES = {"input": 2.0, "output": 10.0, "cache_write": 2.5, "cache_read": 0.1}
SETTINGS = ModelSettings("claude-test", "medium", 1000, PRICES, "2000-01-01")
INSTRUCTIONS = Instructions("synthetic instructions", "test")
TITLE = "[T0001]합성 23kV 분전반 등 19면 (시험SS) - 지역제한"


def notice(title: str = TITLE) -> Notice:
    return Notice(
        source_id="synthetic",
        positions=(1,),
        title=(SourceText("title", "ko", title),),
        buyer=(SourceText("buyer", "ko", "합성 시험기관"),),
        link=Link("https://example.invalid/list", LinkKind.LIST),
    )


def answer(
    equipment: list[tuple[str, str]] | None = None,
    kind: tuple[str, str] = ("complete_equipment", "분전반"),
    purchase: tuple[str, str] = ("direct_supply_inferred", "19면"),
    voltage: tuple[str, str] = ("none_stated", ""),
    requirements: list[tuple[str, str, str]] | None = None,
    bought: tuple[str, str] = ("unclear", ""),
) -> dict[str, Any]:
    return {
        "equipment_bought": {"answer": bought[0], "quote": bought[1]},
        "equipment": [
            {"category": c, "quote": q}
            for c, q in (equipment if equipment is not None else [("distribution_board", "분전반")])
        ],
        "item_kind": {"answer": kind[0], "quote": kind[1]},
        "purchase_type": {"answer": purchase[0], "quote": purchase[1]},
        "voltage": {"describes": voltage[0], "quote": voltage[1]},
        "title_requirements": [
            {"kind": k, "value": v, "quote": q} for k, v, q in (requirements or [])
        ],
        "title_english": "Synthetic distribution boards, 19 panels",
    }


def test_the_english_title_is_kept_but_earns_nothing() -> None:
    result = evaluate(notice(), answer(), RULES)
    assert result.title_english == "Synthetic distribution boards, 19 panels"
    plain = answer()
    del plain["title_english"]
    assert evaluate(notice(), plain, RULES).scope == result.scope


def scope(**changes: Any) -> Scope:
    return evaluate(notice(), answer(**changes), RULES).scope


def test_the_project_files_load() -> None:
    assert RULES.medium_max_kv == 52.0
    assert "Answer seven things" in load_instructions(ROOT / "config/prompts/assessment.txt").text


def test_scope_follows_the_category_groups() -> None:
    assert scope() is Scope.IN_SCOPE
    assert scope(purchase=("works_supply_not_shown", "19면")) is Scope.IN_SCOPE
    assert scope(equipment=[("circuit_breaker", "분전반")]) is Scope.POSSIBLY
    assert scope(equipment=[("electricity_meter", "분전반")]) is Scope.POSSIBLY
    assert scope(equipment=[("other_equipment", "분전반")]) is Scope.NONE
    assert scope(equipment=[]) is Scope.NONE


def test_a_part_of_in_scope_equipment_is_flagged_not_excluded() -> None:
    result = evaluate(notice(), answer(kind=("part_or_kit", "분전반")), RULES)
    assert result.scope is Scope.IN_SCOPE
    assert Flag.PART_OR_KIT in result.flags
    assert not result.exclusions


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"equipment": [("transformer", "분전반")]}, "outside the product scope"),
        ({"bought": ("no", "19면")}, "no equipment is bought"),
        # A service label alone no longer excludes: only a quoted "no equipment is bought".
        ({"purchase": ("service_only", "19면")}, None),
        ({"kind": ("service", "19면")}, None),
        ({"voltage": ("equipment", "23kV")}, None),
    ],
)
def test_exclusions_need_a_checked_answer(changes: dict[str, Any], reason: str | None) -> None:
    result = evaluate(notice(), answer(**changes), RULES)
    if reason is None:
        assert not result.exclusions
    else:
        assert any(reason in item for item in result.exclusions)


def test_equipment_voltage_above_the_limit_excludes_but_a_site_voltage_does_not() -> None:
    title = "합성 154kV 분전반 19면"
    above = evaluate(notice(title), answer(voltage=("equipment", "154kV")), RULES)
    site = evaluate(notice(title), answer(voltage=("site_or_system", "154kV")), RULES)
    assert above.voltage_band == "above the limit"
    assert above.exclusions
    assert not site.exclusions
    assert site.voltage_band == ""


def test_mixed_voltages_are_flagged_not_excluded() -> None:
    title = "합성 154/23kV 분전반 19면"
    result = evaluate(notice(title), answer(voltage=("equipment", "154/23kV")), RULES)
    assert result.voltage_band == "mixed"
    assert not result.exclusions
    assert Flag.VOLTAGE_UNCLEAR in result.flags


def test_a_failed_quote_can_never_exclude_a_notice() -> None:
    result = evaluate(notice(), answer(purchase=("service_only", "감리용역")), RULES)
    assert not result.exclusions
    assert result.purchase is not None and result.purchase.answer == "unclear"
    assert Flag.UNCHECKED_ANSWER in result.flags
    assert result.not_verified


def test_a_voltage_quote_without_a_voltage_is_unclear() -> None:
    result = evaluate(notice(), answer(voltage=("equipment", "분전반")), RULES)
    assert result.voltage is not None and result.voltage.answer == "unclear"
    assert result.voltage_band == ""


def test_requirements_are_kept_only_when_quote_and_numbers_check_out() -> None:
    result = evaluate(
        notice(),
        answer(
            requirements=[
                ("quantity", "19 panels", "19면"),
                ("quantity", "29 panels", "19면"),
                ("bidder_limit", "regional restriction", "지역제한"),
                ("delivery_place", "a site", "없는 곳"),
            ]
        ),
        RULES,
    )
    assert [(r.kind, r.value) for r in result.requirements] == [
        ("quantity", "19 panels"),
        ("bidder_limit", "regional restriction"),
    ]
    assert len(result.not_verified) == 2
    assert Flag.BIDDER_RESTRICTION in result.flags


def test_descriptive_english_with_an_added_number_is_withheld_and_its_quote_kept() -> None:
    from tender_radar.decide.decision import NO_ENGLISH, decide
    from tender_radar.output.cards import _requirement_lines

    # Seen on the UK example of 2 December: "(Lot 2)" added to a quote that has no lot number.
    title = "합성 분전반 19면 (시험SS)"
    result = evaluate(
        notice(title),
        answer(requirements=[("delivery_place", "test substation (Lot 2)", "시험SS")]),
        RULES,
    )
    assert [(r.kind, r.value, r.quote) for r in result.requirements] == [
        ("delivery_place", None, "시험SS")
    ]
    assert result.not_verified == ()
    decision = decide(result)
    assert f"`시험SS` ({NO_ENGLISH})" in decision.reasoning
    assert "Lot 2" not in decision.reasoning
    found = _requirement_lines(decision, has_text=False, status=None)[0]
    assert f"Delivery place `시험SS` ({NO_ENGLISH})" in found


@pytest.mark.parametrize(
    ("purchase", "flagged"),
    [("works_with_supply_stated", True), ("works_supply_not_shown", True), ("unclear", False)],
)
def test_works_contracts_are_flagged_as_contractor_supply(purchase: str, flagged: bool) -> None:
    result = evaluate(notice(), answer(purchase=(purchase, "19면")), RULES)
    assert (Flag.THROUGH_CONTRACTOR in result.flags) is flagged


def test_kilovolts_reads_the_forms_titles_use() -> None:
    assert kilovolts("345/154/23KV") == [345.0, 154.0, 23.0]
    assert kilovolts("154,000V 및 22,900V") == pytest.approx([154.0, 22.9])
    assert kilovolts("1,2KV") == [2.0]
    assert kilovolts("6.6㎸") == [6.6]
    assert kilovolts("380V") == [0.38]
    assert kilovolts("154kVA") == []


def reply(body: Any, stop: str = "end_turn") -> dict[str, Any]:
    return {
        "model": "claude-test",
        "stop_reason": stop,
        "content": [{"type": "text", "text": json.dumps(body)}],
        "usage": {"input_tokens": 100, "output_tokens": 10},
    }


class Fake:
    def __init__(self, *replies: dict[str, Any] | ClaudeError) -> None:
        self.replies = list(replies)
        self.sent: list[dict[str, Any]] = []

    def __call__(self, request: dict[str, Any]) -> dict[str, Any]:
        self.sent.append(request)
        item = self.replies.pop(0)
        if isinstance(item, ClaudeError):
            raise item
        return item


def test_assess_sends_buyer_and_text_only_and_keeps_order() -> None:
    fake = Fake(reply(answer()), reply(answer(equipment=[])))
    results = assess([notice(), notice()], Claude(SETTINGS, fake), INSTRUCTIONS, RULES)
    assert [r.scope for r in results] == [Scope.IN_SCOPE, Scope.NONE]
    sent = json.loads(fake.sent[0]["messages"][0]["content"].split("\n", 1)[1])
    assert sent == {"buyer": "합성 시험기관", "text": TITLE}


@pytest.mark.parametrize(
    "bad",
    [reply({}, stop="refusal"), reply({"equipment": []}), ClaudeError("down", fatal=False)],
)
def test_an_unusable_reply_is_not_assessed(bad: dict[str, Any] | ClaudeError) -> None:
    (result,) = assess([notice()], Claude(SETTINGS, Fake(bad)), INSTRUCTIONS, RULES)
    assert result.outcome is Outcome.NOT_ASSESSED
    assert result.detail


def test_without_a_key_nothing_is_assessed() -> None:
    (result,) = assess([notice()], None, INSTRUCTIONS, RULES)
    assert result.outcome is Outcome.NOT_ASSESSED
    assert "no API key" in result.detail


def test_rules_must_place_every_category_once(tmp_path: Path) -> None:
    text = (ROOT / "config" / "assessment.toml").read_text(encoding="utf-8")
    path = tmp_path / "assessment.toml"
    path.write_text(text.replace('other = ["other_equipment"]', "other = []"), "utf-8")
    with pytest.raises(ProfileError):
        load_rules(path)


def test_a_works_contract_called_a_service_is_not_excluded_but_flagged() -> None:
    result = evaluate(
        notice(),
        answer(equipment=[], kind=("service", "19면"), purchase=("works_supply_not_shown", "19면")),
        RULES,
    )

    assert result.exclusions == ()
    assert Flag.THROUGH_CONTRACTOR in result.flags


def test_a_supervision_contract_is_a_firm_no_go_from_the_general_question() -> None:
    from tender_radar.decide.decision import Result, decide

    title = "합성 배전반 개량 공사 책임감리용역"
    supervision = evaluate(notice(title), answer(bought=("no", "책임감리용역")), RULES)
    assert supervision.firm
    assert decide(supervision, core_term="배전반").result is Result.NO_GO


def test_gis_without_a_voltage_is_decided_like_any_other_equipment() -> None:
    gis = evaluate(notice("합성 GIS 1식 구매"), answer(equipment=[("switchgear", "GIS")]), RULES)
    assert not gis.exclusions
    above = evaluate(
        notice("합성 170KV GIS 1식 구매"),
        answer(equipment=[("switchgear", "GIS")], voltage=("equipment", "170KV")),
        RULES,
    )
    assert any("above 52 kV" in item for item in above.exclusions)


@pytest.mark.parametrize(
    ("bought", "excluded"), [(("yes", "19면"), True), (("unclear", ""), False)]
)
def test_other_equipment_is_outside_the_scope_only_when_claude_quoted_that_it_is_bought(
    bought: tuple[str, str], excluded: bool
) -> None:
    # The dataset check of 1 December: air conditioning or line tools alone stayed REVIEW.
    result = evaluate(
        notice(), answer(equipment=[("other_equipment", "분전반")], bought=bought), RULES
    )
    assert ("all named equipment is outside the product scope" in result.exclusions) is excluded


def test_a_failed_number_check_is_not_called_a_missing_quote() -> None:
    requirements = [("quantity", "Lot 4: 19 panels", "19면")]
    result = evaluate(notice(), answer(requirements=requirements), RULES)
    assert Flag.UNCHECKED_ANSWER in result.flags
    assert "quote" not in Flag.UNCHECKED_ANSWER.value
