"""Claude is replaced by fake replies here. All notices are SYNTHETIC."""

import json
from pathlib import Path
from typing import Any

import pytest

from tender_radar.assessment import (
    Flag,
    Outcome,
    assess,
    evaluate,
    kilovolts,
    load_rules,
)
from tender_radar.errors import ProfileError
from tender_radar.llm import Claude, ClaudeError, ModelSettings
from tender_radar.notice import Link, LinkKind, Notice, SourceText
from tender_radar.screening import Instructions, load_instructions

ROOT = Path(__file__).parents[1]
RULES = load_rules(ROOT / "config" / "assessment.toml")
PRICES = {"input": 2.0, "output": 10.0, "cache_write": 2.5, "cache_read": 0.1}
SETTINGS = ModelSettings("claude-test", "medium", 1000, 5.0, PRICES, "2000-01-01")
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
) -> dict[str, Any]:
    return {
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
    assert evaluate(notice(), plain, RULES).score == result.score


def score(**changes: Any) -> int:
    return evaluate(notice(), answer(**changes), RULES).score


def test_the_project_files_load() -> None:
    assert RULES.medium_max_kv == 52.0
    assert "Answer six things" in load_instructions(ROOT / "config/prompts/assessment.txt").text


def test_points_follow_the_tested_values() -> None:
    assert score() == 55 + 30
    assert score(purchase=("direct_supply_stated", "19면")) == 55 + 35
    assert score(purchase=("works_with_supply_stated", "19면")) == 55 + 30
    assert score(purchase=("works_supply_not_shown", "19면")) == 55 + 10
    assert score(voltage=("equipment", "23kV")) == 55 + 30 + 10
    assert score(equipment=[("circuit_breaker", "분전반")]) == 20 + 30
    assert score(equipment=[("other_equipment", "분전반")]) == 0
    assert score(equipment=[]) == 0


def test_a_part_of_in_scope_equipment_gets_possibly_in_scope_points_and_a_flag() -> None:
    result = evaluate(notice(), answer(kind=("part_or_kit", "분전반")), RULES)
    assert dict(result.points)["part_or_kit"] == 20
    assert result.score == 20 + 30
    assert Flag.PART_OR_KIT in result.flags
    assert not result.exclusions


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"equipment": [("transformer", "분전반")]}, "outside the product scope"),
        ({"purchase": ("service_only", "19면")}, "a service only"),
        ({"kind": ("service", "19면")}, "a service only"),
        ({"voltage": ("equipment", "23kV")}, None),
    ],
)
def test_exclusions_need_a_checked_answer(changes: dict[str, Any], reason: str | None) -> None:
    result = evaluate(notice(), answer(**changes), RULES)
    if reason is None:
        assert not result.exclusions
    else:
        assert any(reason in item for item in result.exclusions)
        assert result.score == 0


def test_equipment_voltage_above_the_limit_excludes_but_a_site_voltage_does_not() -> None:
    title = "합성 154kV 분전반 19면"
    above = evaluate(notice(title), answer(voltage=("equipment", "154kV")), RULES)
    site = evaluate(notice(title), answer(voltage=("site_or_system", "154kV")), RULES)
    assert above.voltage_band == "above the limit"
    assert above.exclusions
    assert not site.exclusions
    assert site.kilovolts == ()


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
    assert result.kilovolts == ()


def test_requirements_are_kept_only_when_quote_and_numbers_check_out() -> None:
    result = evaluate(
        notice(),
        answer(
            requirements=[
                ("quantity", "19 panels", "19면"),
                ("quantity", "29 panels", "19면"),
                ("bidder_restriction", "regional restriction", "지역제한"),
                ("delivery_place", "a site", "없는 곳"),
            ]
        ),
        RULES,
    )
    assert [(r.kind, r.value) for r in result.requirements] == [
        ("quantity", "19 panels"),
        ("bidder_restriction", "regional restriction"),
    ]
    assert len(result.not_verified) == 2
    assert Flag.BIDDER_RESTRICTION in result.flags


@pytest.mark.parametrize(
    ("purchase", "flagged"),
    [("works_with_supply_stated", True), ("works_supply_not_shown", True), ("unclear", False)],
)
def test_works_contracts_are_flagged_as_contractor_supply(purchase: str, flagged: bool) -> None:
    result = evaluate(notice(), answer(purchase=(purchase, "19면")), RULES)
    assert (Flag.THROUGH_CONTRACTOR in result.flags) is flagged


def test_kilovolts_reads_the_forms_titles_use() -> None:
    assert kilovolts("345/154/23KV") == [345.0, 154.0, 23.0]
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
    assert [r.score for r in results] == [85, 0]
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
    path.write_text(text.replace('no_points = ["other_equipment"]', "no_points = []"), "utf-8")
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
