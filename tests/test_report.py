"""All tenders and answers are SYNTHETIC."""

import datetime as dt
import json
from pathlib import Path
from typing import Any

from tender_radar.assess.assessment import Assessment, Outcome, evaluate, load_rules
from tender_radar.collect.documents import Access, Document, DocumentStatus, Why
from tender_radar.core.notice import Link, LinkKind, Notice, SourceDate, SourceText
from tender_radar.decide.decision import decide
from tender_radar.output.format import code, link
from tender_radar.output.report import APPROVAL, RunFacts, build, write
from tender_radar.selection.screening import Instructions, Screened, ScreeningRun, Verdict

RULES = load_rules(Path(__file__).parents[1] / "config" / "assessment.toml")
SOURCE = {
    "id": "synthetic",
    "country": "Testland",
    "attribution": "Source: a synthetic test feed.",
    "saved_file": "synthetic/feed.csv",
    "sha256": "a" * 64,
}
FACTS = RunFacts(
    "2999-01-01T00:00:00+00:00",
    "keywords",
    [SOURCE],
    model="claude-test",
    requests=3,
    cost_usd=0.0123,
    instructions={"assessment.txt": "abc"},
)


def notice(title: str, position: int = 1) -> Notice:
    return Notice(
        source_id="synthetic",
        positions=(position,),
        title=(SourceText("제목", "ko", title),),
        buyer=(SourceText("기관명", "ko", "합성 시험기관"),),
        link=Link("https://example.invalid/list", LinkKind.LIST),
        closes=SourceDate("입찰종료일", "2999.01.02", dt.date(2999, 1, 2), None),
    )


def decision(
    title: str,
    category: str = "distribution_board",
    purchase: str = "direct_supply_stated",
    position: int = 1,
) -> Any:
    answer = {
        "equipment": [{"category": category, "quote": "분전반"}],
        "item_kind": {"answer": "complete_equipment", "quote": "분전반"},
        "purchase_type": {"answer": purchase, "quote": "구매"},
        "voltage": {"describes": "none_stated", "quote": ""},
        "equipment_bought": {"answer": "unclear", "quote": ""},
        "title_requirements": [{"kind": "quantity", "value": "19 panels", "quote": "19면"}],
        "title_english": "Synthetic distribution boards, 19 panels",
    }
    return decide(evaluate(notice(title, position), answer, RULES))


def titles_only(item: Notice) -> DocumentStatus:
    return DocumentStatus(
        item,
        Access.TITLES_ONLY,
        Why.PORTAL_NOT_CLEARED,
        "portal.example.invalid: not reached",
        "portal.example.invalid",
        "https://portal.example.invalid/n?id=1",
        "https://example.invalid/page?seq=1",
        (Document("규격서.pdf", "https://portal.example.invalid/f?id=2"),),
    )


def report(*decisions: Any, screening: ScreeningRun | None = None) -> tuple[str, dict[str, Any]]:
    docs = {d.assessment.notice: titles_only(d.assessment.notice) for d in decisions}
    return build(FACTS, list(decisions), docs, screening)


def test_sections_counts_and_approval_appear() -> None:
    md, data = report(
        decision("합성 분전반 19면 구매", position=1),
        decision("합성 분전반 19면 구매", purchase="works_supply_not_shown", position=2),
        decision("합성 분전반 19면 구매", category="transformer", position=3),
    )
    assert md.startswith("# Tender radar report")
    assert md.count(APPROVAL) == 2
    # Laid out for reading: overview and one-line tables first, details after.
    headings = (
        "## At a glance",
        "## GO (1)",
        "## REVIEW (1)",
        "### Supplied through a contractor (1)",
        "## GO details",
        "## REVIEW details",
        "## NO-GO (1)",
        "## Notes",
        "## About this run",
    )
    places = [md.index(heading) for heading in headings]
    assert places == sorted(places)
    assert "## Requirements not available" not in md
    assert "**0 had full documents** and **2 had titles only**" in md
    # The NO-GO table gives each tender's ID, so a person can overrule it.
    no_go = next(t for t in data["tenders"] if t["result"] == "NO-GO")
    assert "| ID for approval | Tender | Original title | Buyer | Closes | Reason |" in md
    assert f"| `{no_go['id']}` | " in md
    assert (
        "Without full documents, GO means a strong fit by what the source shows: a reason to "
        "open the documents, not to bid. Ratings, standards and who may bid are rarely in "
        'a title, and are marked "not in source".'
    ) in md
    assert data["counts"] == {
        "go": 1,
        "review": 1,
        "no_go": 1,
        "full_documents": 0,
        "notice_text_only": 0,
        "titles_only": 2,
        "titles_only_by_reason": {"buyer portal not cleared": 2},
        "not_screened": 0,
        "not_assessed": 0,
    }
    assert data["approval_required"] is True


def test_a_card_shows_facts_quotes_labels_and_missing_requirements() -> None:
    md, data = report(decision("합성 분전반 19면 구매"))
    # The English title leads, marked MT; the original title is under it.
    heading = "#### G1 · `Synthetic distribution boards, 19 panels` (MT)"
    assert f"{heading}\n\n`합성 분전반 19면 구매`" in md
    assert md.count("**MT** = machine translation by Claude. It is not evidence") == 1
    assert "- **Requirements found (title):** Quantity `19면` (MT: 19 panels)" in md
    missing = next(line for line in md.splitlines() if line.startswith("- **Not in source:**"))
    assert "model or type code" in missing
    assert (
        "technical requirements (ratings, standards, certificates, delivery terms): "
        "documents not reached" in missing
    )
    # The closing date as read, and the source's own field and text.
    assert "- **Closes:** 2999-01-02" in md and "(source: 입찰종료일 `2999.01.02`" in md
    assert "- **Documents listed:** `규격서.pdf`. **Not opened:** buyer portal not cleared" in md
    assert "<https://example.invalid/page?seq=1>" in md
    assert "synthetic record 1 in `synthetic/feed.csv`" in md
    tender = data["tenders"][0]
    assert tender["requirements"][0]["value_english_by_claude"] == "19 panels"
    assert tender["documents"]["listed"][0]["name"] == "규격서.pdf"


def test_tender_text_cannot_add_links_or_formatting() -> None:
    title = "합성 분전반 19면 구매 `x` [click](https://evil.invalid) <script>\n# heading"
    md, _ = report(decision(title))
    assert "[click](https://evil.invalid)" not in md.replace(code(title), "")
    assert "\n# heading" not in md
    assert code(title).count("`") == 2


def test_only_well_formed_web_addresses_become_links() -> None:
    assert link("https://example.invalid/a?b=1") == "<https://example.invalid/a?b=1>"
    assert link("ebid.example.invalid/x?y=1") == "<https://ebid.example.invalid/x?y=1>"
    assert link("javascript:alert(1)").startswith("`")
    assert link("https://example.invalid/a b").startswith("`")
    assert link(None) == "none"
    assert link("data:text/html,x").startswith("`")
    assert link("ftp://example.invalid/x").startswith("`")


def test_not_assessed_and_not_screened_are_listed() -> None:
    lost = decide(Assessment(notice("합성 공고"), Outcome.NOT_ASSESSED, "cut off: limit"))
    screening = ScreeningRun(
        (
            Screened(
                notice("합성 미선별 공고", 9),
                Verdict.NOT_SCREENED,
                "",
                "not screened: Claude gave no answer",
            ),
        ),
        1,
        (),
    )
    md, data = report(lost, screening=screening)
    assert "### Not assessed by Claude (1)" in md
    assert "Not screened by Claude: 1" in md
    assert data["counts"]["not_screened"] == 1
    assert data["counts"]["not_assessed"] == 1


def test_failed_sources_and_an_early_stop_are_stated() -> None:
    facts = RunFacts(
        "t",
        "keywords",
        [SOURCE],
        failed_sources=[{"id": "x", "country": "Elsewhere", "reason": "timeout"}],
        claude_stopped="Claude requests stopped: credit balance is too low",
    )
    md, _ = build(facts, [], {})
    assert "**Sources not read:** Elsewhere (x): timeout" in md
    assert "**Claude stopped early:** Claude requests stopped: credit balance is too low" in md


def test_write_saves_both_files(tmp_path: Path) -> None:
    item = decision("합성 분전반 19면 구매")
    md_path, json_path = write(
        tmp_path,
        "report",
        FACTS,
        [item],
        {item.assessment.notice: titles_only(item.assessment.notice)},
    )
    assert md_path.read_text(encoding="utf-8").startswith("# Tender radar report")
    assert json.loads(json_path.read_text(encoding="utf-8"))["counts"]["go"] == 1


def test_instructions_type_is_used() -> None:
    assert Instructions("x", "v").version == "v"


def assessed_title(
    title: str, position: int, equipment: list[dict[str, str]], purchase: str
) -> Any:
    answer = {
        "equipment": equipment,
        "item_kind": {"answer": "unclear", "quote": ""},
        "purchase_type": {"answer": purchase, "quote": "공사"},
        "voltage": {"describes": "none_stated", "quote": ""},
        "equipment_bought": {"answer": "unclear", "quote": ""},
        "title_requirements": [],
        "title_english": "Synthetic",
    }
    return decide(evaluate(notice(title, position), answer, RULES))


def test_review_with_no_in_scope_equipment_named_goes_last_in_its_own_group() -> None:
    building = assessed_title("합성 신축공사", 1, [], "works_supply_not_shown")
    contractor = assessed_title(
        "합성 분전반 설치공사",
        2,
        [{"category": "distribution_board", "quote": "분전반"}],
        "works_supply_not_shown",
    )
    breaker = decision("합성 차단기 분전반 구매", category="circuit_breaker", position=3)
    md, data = report(building, contractor, breaker)

    contractor_at = md.index("### Supplied through a contractor (1)")
    doubts_at = md.index("### Other doubts (1)")
    nothing_at = md.index("### No in-scope equipment named (1)")
    assert contractor_at < doubts_at < nothing_at
    assert md.index("합성 신축공사") > nothing_at
    groups = {t["title"][0]["value"]: t["review_group"] for t in data["tenders"]}
    assert groups == {
        "합성 신축공사": "No in-scope equipment named",
        "합성 분전반 설치공사": "Supplied through a contractor",
        "합성 차단기 분전반 구매": "Other doubts",
    }


def test_a_tender_kept_by_a_product_search_term_stays_with_the_real_doubts() -> None:
    answer = {
        "equipment": [{"category": "protection_relay_or_panel", "quote": "보호배전반"}],
        "item_kind": {"answer": "complete_equipment", "quote": "보호배전반"},
        "purchase_type": {"answer": "direct_supply_inferred", "quote": ""},
        "voltage": {"describes": "none_stated", "quote": ""},
        "equipment_bought": {"answer": "unclear", "quote": ""},
        "title_requirements": [],
        "title_english": "Synthetic",
    }
    relay = decide(evaluate(notice("합성 보호배전반 3set", 1), answer, RULES), core_term="배전반")
    _, data = report(relay)
    assert data["tenders"][0]["review_group"] == "Other doubts"


def test_the_tender_id_survives_a_new_row_number_but_not_a_new_closing_date() -> None:
    import dataclasses

    from tender_radar.output.format import tender_id

    first = notice("합성 분전반 구매", position=12)
    moved = notice("합성 분전반 구매", position=4031)
    later = dataclasses.replace(
        first, closes=SourceDate("입찰종료일", "2999.01.09", dt.date(2999, 1, 9), None)
    )
    assert tender_id(first) == tender_id(moved)
    assert tender_id(first) != tender_id(later)
    assert tender_id(first) != tender_id(notice("합성 배전반 구매"))
    assert tender_id(first).startswith("synthetic-")


def test_lots_of_one_buy_share_a_card_but_keep_their_ids() -> None:
    lot_a = decision("[G0000000001](연간단가)합성 분전반 구매(44-D-A)-19면(일반)", position=1)
    lot_b = decision("[G0000000002](연간단가)합성 분전반 구매(33-D-M)-19면(일반)", position=2)
    other_site = decision("합성 분전반 19면 (북부SS) 구매", position=3)
    md, data = report(lot_a, lot_b, other_site)
    assert md.count("\n#### G") == 2
    assert "#### G1 · 2 lots · " in md
    assert "and 1 more lots" in md
    tenders = {t["title"][0]["value"]: t for t in data["tenders"]}
    first_id = tenders[lot_a.assessment.notice.title[0].value]["id"]
    second = tenders[lot_b.assessment.notice.title[0].value]
    assert second["lot_group"] == first_id
    assert f"`{second['id']}`" in md
    assert tenders[other_site.assessment.notice.title[0].value]["lot_group"] is None


def test_each_lot_shows_its_posting_date_and_the_labels_are_explained_once() -> None:
    import dataclasses

    def posted(d: Any, day: dt.date) -> Any:
        n = dataclasses.replace(
            d.assessment.notice,
            posted=SourceDate("등록일", day.strftime("%Y.%m.%d"), day, None),
        )
        return dataclasses.replace(d, assessment=dataclasses.replace(d.assessment, notice=n))

    lot_a = posted(
        decision("[G0000000001](연간단가)합성 분전반 구매(44-D-A)-19면(일반)", position=1),
        dt.date(2998, 11, 24),
    )
    lot_b = posted(
        decision("[G0000000002](연간단가)합성 분전반 구매(33-D-M)-19면(일반)", position=2),
        dt.date(2998, 12, 3),
    )
    labels = {lot_a.assessment.notice: "carried over", lot_b.assessment.notice: "new"}
    docs = {d.assessment.notice: titles_only(d.assessment.notice) for d in (lot_a, lot_b)}
    md, _ = build(FACTS, [lot_a, lot_b], docs, None, labels=labels)
    assert "| ID for approval | Title | Posted | Source |" in md
    assert " | 2998-11-24 | " in md
    assert " | 2998-12-03, new | " in md
    assert "| carried over |" not in md
    assert md.count("**New** means posted on the source since the previous weekday") == 1


def test_titles_without_korean_or_chinese_words_are_never_grouped() -> None:
    from tender_radar.output.lots import lot_key

    assert lot_key(decision("Supply of 19 panels, lot A", position=1)) is None


def test_new_and_carried_over_tenders_are_marked() -> None:
    board = decision("합성 분전반 19면 구매")
    md, data = build(
        FACTS,
        [board],
        {board.assessment.notice: titles_only(board.assessment.notice)},
        labels={board.assessment.notice: "new"},
    )
    assert "| G1 new | " in md
    assert "· **Fit:** 3, strong · new" in md
    assert data["tenders"][0]["label"] == "new"


def test_lots_are_grouped_even_when_claudes_english_differs() -> None:
    import dataclasses

    from tender_radar.decide.decision import Result
    from tender_radar.output.lots import lot_key

    lot = decision("[G0000000001](연간단가)합성 분전반 구매-19면(지역)")
    worded = dataclasses.replace(
        lot,
        result=Result.REVIEW,
        reasons=("x: `(지역)` (MT: regional limit)",),
    )
    reworded = dataclasses.replace(
        lot,
        result=Result.REVIEW,
        reasons=("x: `(지역)` (MT: regional restriction)",),
    )
    assert lot_key(worded) == lot_key(reworded)


def test_a_tender_with_notice_text_is_not_counted_or_shown_as_titles_only() -> None:
    import dataclasses

    # A full-text source (such as Find a Tender): the notice text is read, documents are not.
    with_text = decision("합성 분전반 19면 구매", position=1)
    described = dataclasses.replace(
        with_text.assessment.notice,
        description=(SourceText("description", "ko", "합성 분전반 19면, 정격전류 630A"),),
    )
    with_text = dataclasses.replace(
        with_text, assessment=dataclasses.replace(with_text.assessment, notice=described)
    )
    title_only = decision("합성 배전반 4면 구매", position=2)  # another buy, not a lot
    md, data = report(with_text, title_only)
    assert (
        "**0 had full documents**, **1 had the notice text but no documents** and "
        "**1 had titles only**" in md
    )
    assert data["counts"]["notice_text_only"] == 1 and data["counts"]["titles_only"] == 1
    assert md.count("- **Requirements found (title and notice text):**") == 1
    assert md.count("- **Requirements found (title):**") == 1
    assert "technical requirements: documents not reached; see the notice text below" in md
    assert 'rarely in a title or notice text, and are marked "not in source".' in md


def test_go_is_explained_only_when_documents_were_not_reached() -> None:
    import dataclasses

    # Decision 59: the note says what GO means without documents, so it is left out
    # when every GO and REVIEW tender had its full documents.
    go = decision("합성 분전반 19면 구매", position=1)
    item = go.assessment.notice
    full = dataclasses.replace(titles_only(item), access=Access.FULL_DOCUMENTS, why=None)
    md, data = build(FACTS, [go], {item: full})
    assert "**1 had full documents** and **0 had titles only**" in md
    assert data["counts"]["full_documents"] == 1
    assert "Without full documents, GO means" not in md


def test_cards_are_numbered_and_shared_notes_are_printed_once() -> None:
    import dataclasses

    note = "Synthetic buyer accepts only registered suppliers."
    soon = dataclasses.replace(
        decision("합성 분전반 19면 구매", position=1), days_left=2, eligibility=(note,)
    )
    later = dataclasses.replace(
        decision("합성 분전반 19면 (북부SS) 구매", position=2), days_left=9, eligibility=(note,)
    )
    review = decision("합성 분전반 19면 구매", purchase="works_supply_not_shown", position=3)
    md, _ = report(soon, later, review)
    # The summary tables and the cards use the same numbers.
    assert "| G1 | 2999-01-02 | 2 ⚠ | " in md and "| G2 | 2999-01-02 | 9 | " in md
    assert "| R1 | " in md and "#### R1 · " in md
    assert "- **Closing within 3 days (⚠):** G1" in md
    # A note shared by many cards is printed once and referred to by number.
    assert md.count(note) == 1
    assert md.count("- **Eligibility:** see note 1 under Notes") == 2


def test_an_english_title_is_not_repeated_as_a_translation() -> None:
    import dataclasses

    board = decision("Supply of 분전반 19면 구매")
    same = dataclasses.replace(
        board,
        assessment=dataclasses.replace(
            board.assessment, title_english="Supply of  분전반 19면 구매"
        ),
    )
    md, _ = report(same)
    assert "#### G1 · `Supply of 분전반 19면 구매`\n\n- **Buyer:**" in md
    assert "(MT) |" not in md
