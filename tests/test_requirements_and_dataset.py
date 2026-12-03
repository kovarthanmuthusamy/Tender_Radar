"""Requirement extraction and test datasets. Claude is faked; all tenders are SYNTHETIC."""

import json
from pathlib import Path
from typing import Any

import pytest

from tender_radar.assess.llm import Claude, ModelSettings
from tender_radar.assess.requirements import check, extract, full_text
from tender_radar.collect.sources.dataset import TEST_NOTE, DatasetSource
from tender_radar.core.errors import SourceError
from tender_radar.core.notice import Link, LinkKind, Notice, SourceText
from tender_radar.selection.screening import Instructions, load_instructions

ROOT = Path(__file__).parents[1]
PRICES = {"input": 2.0, "output": 10.0, "cache_write": 2.5, "cache_read": 0.1}
SETTINGS = ModelSettings("claude-test", "medium", 1000, PRICES, "2000-01-01")
TEXT = "합성 배전반 4면. 정격전압 22.9kV, 정격전류 630A. KS C IEC 62271-200 적합. 납품: 시험변전소."


def notice(description: str = TEXT) -> Notice:
    return Notice(
        source_id="synthetic",
        positions=(1,),
        title=(SourceText("title", "ko", "합성 배전반 구매"),),
        buyer=(SourceText("buyer", "ko", "합성 시험기관"),),
        link=Link("https://example.invalid/n/1", LinkKind.NOTICE),
        description=(SourceText("description", "ko", description),) if description else (),
    )


def answer(*rows: tuple[str, str, str]) -> dict[str, Any]:
    return {"requirements": [{"field": f, "value": v, "quote": q} for f, v, q in rows]}


def test_the_project_instructions_load() -> None:
    assert "rated_voltage" in load_instructions(ROOT / "config/prompts/requirements.txt").text


def test_checked_requirements_are_kept_and_the_rest_listed() -> None:
    result = check(
        notice(),
        TEXT,
        answer(
            ("rated_voltage", "22.9 kV", "정격전압 22.9kV"),
            ("rated_current", "630 A", "정격전류 630A"),
            ("standard", "KS C IEC 62271-200", "KS C IEC 62271-200"),
            ("rated_current", "1250 A", "정격전류 630A"),
            ("breaking_capacity", "25 kA", "차단용량 25kA"),
            ("quantity", "4 panels", "배전반 4면"),
            ("quantity", "4 panels", "배전반 4면"),
            ("colour", "grey", "배전반"),
        ),
    )
    assert [(i.field, i.value) for i in result.items] == [
        ("rated_voltage", "22.9 kV"),
        ("rated_current", "630 A"),
        ("standard", "KS C IEC 62271-200"),
        ("quantity", "4 panels"),
    ]
    # The wrong 1250 A shares its quote with the checked 630 A, which is the one kept.
    assert len(result.not_verified) == 2


def fake(body: Any) -> Any:
    def send(request: dict[str, Any]) -> dict[str, Any]:
        return {
            "model": "claude-test",
            "stop_reason": "end_turn",
            "content": [{"type": "text", "text": json.dumps(body, ensure_ascii=False)}],
            "usage": {"input_tokens": 10, "output_tokens": 10},
        }

    return send


def test_extract_skips_title_only_notices_and_reads_the_rest() -> None:
    claude = Claude(SETTINGS, fake(answer(("quantity", "4 panels", "배전반 4면"))))
    results = extract([notice(""), notice()], claude, Instructions("x", "v"))
    assert results[0].status == "no text beyond the title"
    assert results[1].status == "extracted"
    assert claude.requests == 1


def test_without_a_key_nothing_is_extracted() -> None:
    (result,) = extract([notice()], None, Instructions("x", "v"))
    assert result.status.startswith("not extracted")


def test_full_text_skips_code_fields() -> None:
    item = Notice(
        source_id="s",
        positions=(1,),
        title=(SourceText("t", "en", "T"),),
        buyer=(SourceText("b", "en", "B"),),
        link=Link("https://example.invalid", LinkKind.NOTICE),
        description=(SourceText("d", "en", "Ten boards"),),
        details=(SourceText("Flag", None, "Y"), SourceText("Delivery", "en", "By March")),
    )
    assert full_text(item) == "Ten boards\nBy March"


def dataset(tmp_path: Path, tenders: list[dict[str, Any]], **meta: Any) -> Path:
    document = {
        "dataset": {
            "id": "synthetic-test",
            "country": "Testland",
            "language": "en",
            "utc_offset_hours": 0,
            "as_of": "2999-01-01T00:00:00+00:00",
            "attribution": "Synthetic.",
            "evidence": "tests",
            **meta,
        },
        "tenders": tenders,
    }
    path = tmp_path / "dataset.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def test_a_dataset_is_read_without_requests_and_labelled_as_a_test(tmp_path: Path) -> None:
    path = dataset(
        tmp_path,
        [
            {
                "title": "Switchboard supply",
                "buyer": "Test Council",
                "closes": "2999-02-01",
                "closes_time": "12:00",
                "description": "Ten boards",
                "link": "https://example.invalid/1",
                "labels": {"expected": "in scope"},
            },
            {"buyer": "No title", "link": "https://example.invalid/2"},
        ],
    )
    source = DatasetSource(path)
    calls: list[str] = []
    snapshot = source.download(lambda url, post=None: calls.append(url))  # type: ignore[arg-type]
    parsed = source.read(snapshot)
    assert calls == []
    assert TEST_NOTE in source.info.country
    assert len(parsed.notices) == 1
    assert len(parsed.errors) == 1
    first = parsed.notices[0]
    assert first.closes is not None and first.closes.time is not None
    assert "labels" not in json.dumps([t.value for t in first.description])


def test_a_broken_dataset_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "broken.json"
    path.write_text("{}", encoding="utf-8")
    with pytest.raises(SourceError):
        DatasetSource(path)


def test_quotes_may_differ_only_in_spacing_and_character_width() -> None:
    from tender_radar.core.quotes import quoted_in

    source = "[預算金額]\xa06,953,180元\n[履約地點]　高雄市"
    assert quoted_in("[預算金額] 6,953,180元", source)
    assert quoted_in("[履約地點] 高雄市", source)
    full_width_ks_c_iec = "\uff2b\uff33 \uff23 \uff29\uff25\uff23"
    assert quoted_in(full_width_ks_c_iec, "KS C IEC 62271")
    assert not quoted_in("[預算金額] 6,953,181元", source)
    assert not quoted_in("  ", source)


def test_english_with_a_number_not_in_the_quote_is_not_shown_but_the_quote_is_kept() -> None:
    from tender_radar.decide.decision import NO_ENGLISH
    from tender_radar.output.cards import _text_requirements

    # Seen on Claude Sonnet, 1 December: a converted unit and an added lot number.
    text = "總價350萬元. Lot 4: typically at 132kV"
    result = check(
        notice(),
        text,
        answer(
            ("contract_value", "3.5 million", "350萬元"),
            ("rated_voltage", "Lot 4 works at 132kV", "typically at 132kV"),
        ),
    )
    assert [(i.field, i.value, i.quote) for i in result.items] == [
        ("contract_value", None, "350萬元"),
        ("rated_voltage", None, "typically at 132kV"),
    ]
    assert result.not_verified == ()
    lines = _text_requirements(result)
    assert any("350萬元" in line and NO_ENGLISH in line for line in lines)
    assert not any("3.5 million" in line or "Lot 4" in line for line in lines)


def test_a_requirement_quote_that_differs_only_in_case_shows_the_source_wording() -> None:
    result = check(notice(), "Rated 5 MW at 11 kV.", answer(("rated_voltage", "11 kV", "AT 11 KV")))
    assert [(i.field, i.value, i.quote) for i in result.items] == [
        ("rated_voltage", "11 kV", "at 11 kV")
    ]


def test_checked_english_wins_over_none_for_the_same_quote() -> None:
    result = check(
        notice(),
        TEXT,
        answer(
            ("rated_current", "1250 A", "정격전류 630A"),
            ("rated_current", "630 A", "정격전류 630A"),
        ),
    )
    assert [(i.value, i.quote) for i in result.items] == [("630 A", "정격전류 630A")]


def test_other_information_is_checked_and_shown_only_when_found() -> None:
    from tender_radar.output.cards import _text_requirements

    result = check(
        notice(),
        TEXT,
        answer(
            ("other_information", "Delivery to the test substation", "납품: 시험변전소"),
            ("other_information", "5 samples required", "견본 5개"),
        ),
    )
    assert [(i.field, i.quote) for i in result.items] == [("other_information", "납품: 시험변전소")]
    assert len(result.not_verified) == 1
    lines = _text_requirements(result)
    found = lines.index("  - Other information found:")
    assert "납품: 시험변전소" in lines[found + 1]
    plain = check(notice(), TEXT, answer(("rated_current", "630 A", "정격전류 630A")))
    assert not any("Other information" in line for line in _text_requirements(plain))


def test_the_instructions_ask_for_no_added_numbers_and_for_stated_non_requirements() -> None:
    text = load_instructions(ROOT / "config/prompts/requirements.txt").text
    assert "Every number in the value must also be in its quote" in text
    assert "not required" in text
    assert "other_information" in text
    assert "일반" not in text


def test_a_performance_guarantee_and_bidder_documents_have_their_own_fields() -> None:
    # The verifier test of 2 December: both were filed in the wrong field.
    text = load_instructions(ROOT / "config/prompts/requirements.txt").text
    assert "A performance guarantee, given after the award, is other_information." in text
    assert "membership certificate, is bidder_qualification." in text
