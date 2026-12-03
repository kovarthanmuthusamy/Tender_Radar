"""Long texts sent in parts, and the merge of their items (decision 53).

Claude is faked; all tenders are SYNTHETIC.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from tender_radar.assess.llm import Claude, ModelSettings
from tender_radar.assess.requirements import Item, Split, extract, load_split, merge, parts
from tender_radar.core.errors import ProfileError
from tender_radar.core.notice import Link, LinkKind, Notice, SourceText
from tender_radar.selection.screening import Instructions

ROOT = Path(__file__).parents[1]
PRICES = {"input": 2.0, "output": 10.0, "cache_write": 2.5, "cache_read": 0.1}
SETTINGS = ModelSettings("claude-test", "medium", 1000, PRICES, "2000-01-01")
FIRST = "Lot 1: switchboards rated 400 A.\n"
SECOND = "Lot 2: distribution boards to IP54.\n"
SMALL = Split(above=40, size=40)


def notice(text: str) -> Notice:
    return Notice(
        source_id="synthetic",
        positions=(1,),
        title=(SourceText("title", "en", "Synthetic switchboard framework"),),
        buyer=(SourceText("buyer", "en", "Synthetic Council"),),
        link=Link("https://example.invalid/n/1", LinkKind.NOTICE),
        description=(SourceText("description", "en", text),),
    )


class Fake:
    """Answers each request with the next reply and keeps what was sent."""

    def __init__(self, *replies: Any) -> None:
        self.replies = list(replies)
        self.sent: list[str] = []

    def __call__(self, request: dict[str, Any]) -> dict[str, Any]:
        self.sent.append(request["messages"][0]["content"])
        body = self.replies.pop(0)
        return {
            "model": "claude-test",
            "stop_reason": "end_turn" if body is not None else "refusal",
            "content": [{"type": "text", "text": json.dumps(body or {})}],
            "usage": {"input_tokens": 10, "output_tokens": 10},
        }


def rows(*items: tuple[str, str, str]) -> dict[str, Any]:
    return {"requirements": [{"field": f, "value": v, "quote": q} for f, v, q in items]}


def test_parts_join_back_to_the_text_and_cut_at_line_ends() -> None:
    text = FIRST + SECOND + "Lot 3: meters.\n"
    pieces = parts(text, 40)
    assert "".join(pieces) == text
    assert pieces[:2] == [FIRST, SECOND]
    assert all(len(piece) <= 40 for piece in pieces)


@pytest.mark.parametrize(
    ("text", "first"),
    [
        (
            "Switchboards rated 400 A. Boards to IP54. Meters to IEC 62053.",
            "Switchboards rated 400 A. ",
        ),
        (
            "배전반 4면을 납품한다。정격전류는 630A로 하고 차단용량은 25kA로 한다。",
            "배전반 4면을 납품한다。",
        ),
        ("no sentence ends at all in this long line", "no sentence ends at all in "),
    ],
)
def test_a_long_line_is_cut_after_a_sentence_end_or_else_after_a_space(
    text: str, first: str
) -> None:
    pieces = parts(text, 30)
    assert "".join(pieces) == text
    assert pieces[0] == first


def test_a_text_without_breaks_is_still_cut_to_size() -> None:
    assert parts("x" * 25, 10) == ["x" * 10, "x" * 10, "x" * 5]


def test_a_long_text_is_sent_in_parts_with_its_title_and_place() -> None:
    fake = Fake(
        rows(("rated_current", "switchboards rated 400 A", "switchboards rated 400 A")),
        rows(("enclosure", "distribution boards to IP54", "distribution boards to IP54")),
    )
    claude = Claude(SETTINGS, fake)
    (result,) = extract([notice(FIRST + SECOND)], claude, Instructions("x", "v"), SMALL)
    assert claude.requests == 2
    assert "Tender title: Synthetic switchboard framework" in fake.sent[0]
    assert "This is part 2 of 2 of the tender text." in fake.sent[1]
    assert FIRST in fake.sent[0] and SECOND not in fake.sent[0]
    assert [item.field for item in result.items] == ["rated_current", "enclosure"]


def test_a_short_text_is_sent_whole_exactly_as_before() -> None:
    fake = Fake(rows())
    extract([notice(FIRST)], Claude(SETTINGS, fake), Instructions("x", "v"), SMALL)
    assert fake.sent == ["Tender text:\n" + FIRST]


def test_a_quote_is_checked_against_its_own_part() -> None:
    # Part 1's reply quotes part 2: true of the notice, but not of what Claude was given.
    fake = Fake(rows(("enclosure", "boards to IP54", "distribution boards to IP54")), rows())
    (result,) = extract(
        [notice(FIRST + SECOND)], Claude(SETTINGS, fake), Instructions("x", "v"), SMALL
    )
    assert result.items == ()
    assert result.not_verified[0].startswith("part 1: ")


def test_if_any_part_fails_the_notice_is_not_extracted() -> None:
    fake = Fake(rows(("rated_current", "400 A", "rated 400 A")), None)
    (result,) = extract(
        [notice(FIRST + SECOND)], Claude(SETTINGS, fake), Instructions("x", "v"), SMALL
    )
    assert result.status.startswith("not extracted")
    assert "(part 2 of 2)" in result.status
    assert result.items == ()


def test_the_merge_keeps_one_item_per_fact_with_the_longer_quote() -> None:
    merged = merge(
        [
            Item("quantity", None, "split into 4 lots"),
            Item("quantity", "4 lots", "This section has been split into 4 lots"),
            Item("other_information", "No reserve list", "no reserve list will operate"),
            Item("other_information", "No reserve list", "No reserve list will operate."),
            Item("standard", "BS 5839", "BS 5839"),
            Item("certification", "BS 5839", "BS 5839"),
        ]
    )
    assert merged == (
        Item("quantity", "4 lots", "This section has been split into 4 lots"),
        Item("other_information", "No reserve list", "No reserve list will operate."),
        Item("standard", "BS 5839", "BS 5839"),
        Item("certification", "BS 5839", "BS 5839"),
    )


def test_english_from_the_shorter_quote_stays_checked_under_the_longer_one() -> None:
    (item,) = merge(
        [
            Item("rated_current", None, "switchboards rated 400 A in Lot 2"),
            Item("rated_current", "rated 400 A", "rated 400 A"),
        ]
    )
    assert item == Item("rated_current", "rated 400 A", "switchboards rated 400 A in Lot 2")


def test_different_facts_with_different_quotes_are_kept_apart() -> None:
    items = [Item("quantity", "4 lots", "4 lots"), Item("quantity", "3 lots", "3 lots")]
    assert merge(items) == tuple(items)


def test_the_project_split_settings_load() -> None:
    assert load_split(ROOT / "config" / "model.toml") == Split(4000, 3000, "xhigh")


def test_the_effort_is_optional(tmp_path: Path) -> None:
    path = tmp_path / "model.toml"
    path.write_text("[requirements]\nsplit_above = 100\npart_size = 50\n", "utf-8")
    assert load_split(path) == Split(100, 50, None)


@pytest.mark.parametrize(("effort", "sent"), [(None, "medium"), ("xhigh", "xhigh")])
def test_extraction_uses_its_own_effort_when_set(effort: str | None, sent: str) -> None:
    requests: list[dict[str, Any]] = []
    fake = Fake({"requirements": []})

    def send(request: dict[str, Any]) -> dict[str, Any]:
        requests.append(request)
        return fake(request)

    extract(
        [notice(FIRST)], Claude(SETTINGS, send), Instructions("x", "v"), Split(4000, 3000, effort)
    )
    assert requests[0]["output_config"]["effort"] == sent
    assert requests[0]["model"] == SETTINGS.model


@pytest.mark.parametrize(
    "table",
    [
        "",
        "[requirements]\nsplit_above = 4000\n",
        "[requirements]\nsplit_above = 100\npart_size = 200\n",
        '[requirements]\nsplit_above = 100\npart_size = 50\neffort = "extreme"\n',
    ],
)
def test_bad_split_settings_stop_the_run(tmp_path: Path, table: str) -> None:
    path = tmp_path / "model.toml"
    path.write_text(table, "utf-8")
    with pytest.raises(ProfileError):
        load_split(path)
