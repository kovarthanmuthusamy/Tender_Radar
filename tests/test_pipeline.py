"""The whole program with a fake Claude and fake sites. All tenders are SYNTHETIC."""

import datetime as dt
import json
from pathlib import Path
from typing import Any

import pytest

from synthetic import FakeSite, bid_csv, feed, kr_row, record
from tender_radar.__main__ import main
from tender_radar.assess import llm
from tender_radar.collect.sources.hk_gld import FEED_URL
from tender_radar.collect.sources.kr_alio import CSV_URL

PROFILE = str(Path(__file__).parents[1] / "config" / "product_profile.toml")
BOARD = "합성 시험용 분전반 구매"
PANEL = "합성 시험용 동력판넬 구매"
CHAIR = "합성 시험용 의자 구매"


# The project's settings screen only new titles: the panel is posted today, the chair long ago.
TODAY = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).strftime("%Y.%m.%d")


def site() -> FakeSite:
    rows = [kr_row(title=BOARD), kr_row(title=PANEL, posted=TODAY), kr_row(title=CHAIR)]
    return FakeSite({CSV_URL: (200, bid_csv(rows)), FEED_URL: (200, feed([record()]))})


def fake_reply(request: dict[str, Any]) -> dict[str, Any]:
    """Screening flags panels; assessment finds boards and panels. Everything else: nothing."""
    content = request["messages"][0]["content"]
    if "results" in request["output_config"]["format"]["schema"]["properties"]:
        rows = []
        for line in content.splitlines():
            number, _, text = line.partition(". ")
            if number.isdigit():
                hit = "판넬" in text
                rows.append(
                    {
                        "number": int(number),
                        "answer": "yes" if hit else "no",
                        "quote": "판넬" if hit else "",
                    }
                )
        body: Any = {"results": rows}
    else:
        word = "분전반" if "분전반" in content else "판넬" if "판넬" in content else None
        body = {
            "equipment": [{"category": "distribution_board", "quote": word}] if word else [],
            "item_kind": {
                "answer": "complete_equipment" if word else "unclear",
                "quote": word or "",
            },
            "purchase_type": {"answer": "direct_supply_stated", "quote": "구매"},
            "voltage": {"describes": "none_stated", "quote": ""},
            "equipment_bought": {"answer": "unclear", "quote": ""},
            "title_requirements": [],
            "title_english": "Synthetic test purchase",
        }
    return {
        "model": "claude-test",
        "stop_reason": "end_turn",
        "content": [{"type": "text", "text": json.dumps(body, ensure_ascii=False)}],
        "usage": {"input_tokens": 100, "output_tokens": 20},
    }


def factory(limit: float = 5.0) -> Any:
    def make(settings: llm.ModelSettings, log: Path) -> llm.Claude:
        test_settings = llm.ModelSettings(
            "claude-test", "medium", 100, limit, settings.prices, "test"
        )
        return llm.Claude(test_settings, fake_reply, log)

    return make


def run(tmp_path: Path, *extra: str, **kwargs: Any) -> tuple[int, Path]:
    out = tmp_path / "out"
    code = main(
        ["--out", str(out), "--profile", PROFILE, *extra],
        sleep=lambda s: None,
        **{"transport": site(), "claude_factory": factory(), **kwargs},
    )
    (run_dir,) = out.iterdir()
    return code, run_dir


def load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def titles(report: Any) -> list[str]:
    return [t["title"][0]["value"] for t in report["tenders"]]


def test_compare_writes_two_reports_that_differ_only_in_selection(tmp_path: Path) -> None:
    code, run_dir = run(tmp_path, "--selection", "compare")
    assert code == 0
    keywords = load(run_dir / "report-keywords.json")
    screened = load(run_dir / "report-screened.json")
    assert titles(keywords) == [BOARD]
    assert sorted(titles(screened)) == sorted([BOARD, PANEL])
    board = [t for t in screened["tenders"] if t["title"][0]["value"] == BOARD]
    assert board[0] == keywords["tenders"][0]
    summary = load(run_dir / "agent.json")
    assert summary["keyword_selected"] == 1
    assert summary["screening_flagged"] == 1
    assert summary["incomplete"] == []
    # No earlier run in this folder: every title without a search term is screened.
    assert summary["screened"] == 3
    assert summary["screening_model"] == "claude-haiku-5-5"
    assert "no earlier complete screened run" in summary["screening_scope"]
    sent = [json.loads(line) for line in (run_dir / "claude.jsonl").open(encoding="utf-8")]
    screening = [e for e in sent if e["purpose"].startswith("screening")]
    assert [e["request"]["model"] for e in screening] == ["claude-haiku-5-5"]
    assert "betas" not in screening[0]["request"]
    assert all(e["request"]["model"] == "claude-test" for e in sent if e not in screening)
    assert (run_dir / "claude.jsonl").exists()
    assert (run_dir / "report-keywords.md").read_text(encoding="utf-8").startswith("# Tender")


def test_documents_are_looked_up_for_go_and_review_only_and_failures_are_titles_only(
    tmp_path: Path,
) -> None:
    sites = site()
    code, run_dir = run(tmp_path, "--selection", "screened", transport=sites)
    assert code == 0
    searches = [u for u in sites.requested if "findBidList" in u]
    assert len(searches) == 2
    report = load(run_dir / "report.json")
    assert report["counts"]["titles_only_by_reason"] == {"document lookup failed": 2}


def test_without_a_key_the_run_is_incomplete_and_says_so(tmp_path: Path) -> None:
    sites = site()
    code, run_dir = run(
        tmp_path,
        "--selection",
        "keywords",
        transport=sites,
        claude_factory=lambda settings, log: None,
    )
    assert code == 2
    report = load(run_dir / "report.json")
    assert report["counts"]["not_assessed"] == 1
    assert report["counts"]["go"] == 0
    assert not any("findBidList" in u for u in sites.requested)
    assert "no API key" in " ".join(load(run_dir / "agent.json")["incomplete"])


def test_the_spending_limit_makes_the_run_incomplete(tmp_path: Path) -> None:
    code, run_dir = run(tmp_path, "--selection", "screened", claude_factory=factory(0.0001))
    assert code == 2
    assert any("spending limit" in r for r in load(run_dir / "agent.json")["incomplete"])


def test_a_saved_run_is_reused_without_downloading(tmp_path: Path) -> None:
    first, first_dir = run(tmp_path / "a", "--selection", "none")
    assert first == 0
    sites = site()
    code, run_dir = run(
        tmp_path / "b", "--selection", "keywords", "--from-run", str(first_dir), transport=sites
    )
    assert code == 0
    assert CSV_URL not in sites.requested
    assert FEED_URL not in sites.requested
    fetch = load(run_dir / "kr-alio" / "fetch.json")
    assert fetch["reused_from"] == str(first_dir)
    assert (run_dir / "kr-alio" / "bid-list.csv").read_bytes() == (
        first_dir / "kr-alio" / "bid-list.csv"
    ).read_bytes()


def test_a_changed_saved_file_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _, first_dir = run(tmp_path / "a", "--selection", "none")
    with (first_dir / "kr-alio" / "bid-list.csv").open("ab") as handle:
        handle.write(b"tampered\n")
    code, _ = run(tmp_path / "b", "--selection", "none", "--from-run", str(first_dir))
    assert code == 2
    assert "does not match its recorded SHA-256" in capsys.readouterr().err


def test_tenders_not_assessed_get_no_document_lookups(tmp_path: Path) -> None:
    """Like running out of API credit: every request fails, and nothing is looked up."""

    def broke(request: dict[str, Any]) -> dict[str, Any]:
        raise llm.ClaudeError("credit balance is too low", fatal=True)

    def make(settings: llm.ModelSettings, log: Path) -> llm.Claude:
        return llm.Claude(settings, broke, log)

    sites = site()
    code, run_dir = run(tmp_path, "--selection", "keywords", transport=sites, claude_factory=make)
    assert code == 2
    assert not any("findBidList" in u for u in sites.requested)
    assert "credit balance" in " ".join(load(run_dir / "agent.json")["incomplete"])


def test_screened_is_the_default_selection(tmp_path: Path) -> None:
    code, run_dir = run(tmp_path)
    assert code == 0
    assert load(run_dir / "agent.json")["selection"] == "screened"


def test_file_test_mode_needs_no_key_and_says_so(tmp_path: Path) -> None:
    files = tmp_path / "files"
    code, run_dir = run(tmp_path, "--claude-files", str(files), claude_factory=llm.from_environment)
    assert code == 2
    assert any((files / "requests").iterdir())
    report = (run_dir / "report.md").read_text(encoding="utf-8")
    assert llm.FILE_MODEL in report
    assert "claude-sonnet" not in report


def test_after_a_complete_screened_run_only_new_titles_are_screened(tmp_path: Path) -> None:
    out = tmp_path / "out"
    for _ in range(2):
        code = main(
            ["--out", str(out), "--profile", PROFILE],
            transport=site(),
            claude_factory=factory(),
            sleep=lambda s: None,
        )
        assert code == 0
    first, second = sorted(out.iterdir())
    assert load(first / "agent.json")["screened"] == 3
    later = load(second / "agent.json")
    assert later["screened"] == 1
    assert later["screening_scope"].startswith("1 new of 3 ")


def test_a_document_lookup_with_a_server_error_is_retried_once(tmp_path: Path) -> None:
    sites = site()

    def busy(url: str, post: Any = None) -> Any:
        response = sites(url, post)
        if "findBidList" in url:
            return type(response)(url=url, status=503, headers={}, body=b"")
        return response

    code, run_dir = run(tmp_path, "--selection", "screened", transport=busy)
    assert code == 0
    searches = [u for u in sites.requested if "findBidList" in u]
    assert len(searches) == 2 * 2
    report = load(run_dir / "report.json")
    assert report["counts"]["titles_only_by_reason"] == {"document lookup failed": 2}


@pytest.mark.parametrize(("last_day", "extra"), [("2000-01-07", 2), ("2000-01-08", 0)])
def test_titles_posted_since_the_last_complete_screened_run_are_screened(
    tmp_path: Path, last_day: str, extra: int
) -> None:
    out = tmp_path / "out"
    earlier = out / "20000108T000000000000Z"
    earlier.mkdir(parents=True)
    (earlier / "agent.json").write_text(json.dumps({"selection": "screened", "incomplete": []}))
    (earlier / "selection.json").write_text(json.dumps({"sources": [{"run_day": last_day}]}))
    code = main(
        ["--out", str(out), "--profile", PROFILE],
        transport=site(),
        claude_factory=factory(),
        sleep=lambda s: None,
    )
    assert code == 0
    (later,) = [d for d in out.iterdir() if d != earlier]
    summary = load(later / "agent.json")
    assert summary["screened"] == 1 + extra
    assert (f"including {extra} posted since" in summary["screening_scope"]) is bool(extra)


def test_an_incomplete_earlier_run_does_not_count_as_screened(tmp_path: Path) -> None:
    out = tmp_path / "out"
    earlier = out / "20000108T000000000000Z"
    earlier.mkdir(parents=True)
    (earlier / "agent.json").write_text(
        json.dumps({"selection": "screened", "incomplete": ["a source failed"]})
    )
    (earlier / "selection.json").write_text(json.dumps({"sources": [{"run_day": "2999-01-01"}]}))
    main(["--out", str(out), "--profile", PROFILE], transport=site(), claude_factory=factory())
    (later,) = [d for d in out.iterdir() if d != earlier]
    assert load(later / "agent.json")["screened"] == 3


def test_each_card_shows_the_days_left(tmp_path: Path) -> None:
    code, run_dir = run(tmp_path, "--selection", "keywords")
    assert code == 0
    (tender,) = load(run_dir / "report.json")["tenders"]
    assert isinstance(tender["days_left"], int) and tender["days_left"] > 3
    assert tender["eligibility"] == []
    assert "- Days left: " in (run_dir / "report.md").read_text(encoding="utf-8")


def test_the_cost_says_when_its_prices_were_checked(tmp_path: Path) -> None:
    code, run_dir = run(tmp_path, "--selection", "keywords")
    assert code == 0
    checked = load(run_dir / "report.json")["run"]["prices_checked"]
    assert checked.startswith("claude-sonnet-5-5 ")
    assert "; claude-haiku-5-5 " in checked
    assert f"(prices as checked: {checked})" in (run_dir / "report.md").read_text(encoding="utf-8")
