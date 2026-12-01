"""All tender data here is SYNTHETIC."""

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest

from synthetic import FAKE_EMAIL, FAKE_PHONE, FakeSite, bid_csv, feed, kr_row, record
from tender_radar.__main__ import main
from tender_radar.collect.fetch import Snapshot
from tender_radar.collect.sources.hk_gld import FEED_URL, HkGld
from tender_radar.collect.sources.kr_alio import CSV_URL, KrAlio
from tender_radar.collect.transport import Response, Transport
from tender_radar.core.notice import Parsed

PROFILE = str(Path(__file__).parents[1] / "config" / "product_profile.toml")
HK_ROBOTS = "https://pcms2.gld.gov.hk/robots.txt"
ERROR_PAGE = b"<html><body>Synthetic maintenance page</body></html>"
HK_SWITCHGEAR = record(SubjectEnglish="Synthetic switchgear")

Answers = Mapping[str, tuple[int, bytes] | Response]


def site(answers: Answers | None = None) -> FakeSite:
    """Both sources work unless `answers` says otherwise."""
    working = {
        CSV_URL: (200, bid_csv([kr_row()])),
        FEED_URL: (200, feed([HK_SWITCHGEAR])),
    }
    return FakeSite({**working, **(answers or {})})


def only_run(out: Path) -> Path:
    (run_dir,) = out.iterdir()
    return run_dir


def load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def arguments(out: Path, *extra: str) -> list[str]:
    """Shortlist only: the agent's steps are tested in test_pipeline.py."""
    return ["--out", str(out), "--profile", PROFILE, "--selection", "none", *extra]


def test_a_run_reads_both_sources_and_writes_traceable_output(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    korea = bid_csv(
        [
            kr_row(),
            kr_row(title="합성 시험용 의자 구매"),
            kr_row(title="합성 종료된 분전반 구매", closes="2000.01.31"),
            kr_row(buyer=""),
        ]
    )
    hong_kong = feed(
        [
            HK_SWITCHGEAR,
            record(TenderNo="TEST/002", Status="X"),
            record(TenderNo="TEST/003", SubjectEnglish="Synthetic supply of test chairs"),
        ]
    )

    code = main(
        arguments(tmp_path),
        transport=site({CSV_URL: (200, korea), FEED_URL: (200, hong_kong)}),
    )

    assert code == 0
    run_dir = only_run(tmp_path)
    assert (run_dir / "kr-alio" / "bid-list.csv").read_bytes() == korea
    assert (run_dir / "hk-gld" / "feed.xml").read_bytes() == hong_kong
    korea_fetch = load(run_dir / "kr-alio" / "fetch.json")
    assert (korea_fetch["method"], korea_fetch["url"]) == ("POST", CSV_URL)
    assert json.loads(korea_fetch["sent"]["body"])["type"] == "title"
    hong_kong_fetch = load(run_dir / "hk-gld" / "fetch.json")
    assert (hong_kong_fetch["method"], hong_kong_fetch["sent"]) == ("GET", None)

    text = (run_dir / "selection.json").read_text(encoding="utf-8")
    result = json.loads(text)
    assert (result["complete"], result["failed_sources"]) == (True, [])
    kr, hk = result["sources"]
    assert (kr["id"], kr["utc_offset"], kr["saved_file"]) == (
        "kr-alio",
        "+09:00",
        "kr-alio/bid-list.csv",
    )
    assert (hk["id"], hk["utc_offset"], hk["saved_file"]) == (
        "hk-gld",
        "+08:00",
        "hk-gld/feed.xml",
    )
    assert (kr["sha256"], hk["sha256"]) == (korea_fetch["sha256"], hong_kong_fetch["sha256"])
    assert hk["attribution"].startswith("Source: Government Logistics Department")
    assert kr["counts"] == {"records": 4, "invalid": 1, "open": 2, "selected": 1}
    assert hk["counts"] == {"records": 3, "invalid": 1, "open": 2, "selected": 1}
    assert [error["position"] for error in kr["record_errors"]] == [4]
    assert [error["reference"] for error in hk["record_errors"]] == ["TEST/002"]
    assert result["counts"] == {
        "records": 7,
        "invalid": 2,
        "merged": 0,
        "cancelled": 0,
        "suspended": 0,
        "closed": 1,
        "open": 4,
        "selected": 2,
        "selected_new": 0,
        "selected_carried_over": 2,
        "open_without_match": 2,
        "manual_check": 0,
        "unmatched_ends_today": 0,
        "unmatched_no_closing_date": 0,
    }

    chosen = {tender["source_id"]: tender for tender in result["tenders"]}
    assert chosen["kr-alio"]["feed_link"] == f"{CSV_URL}#record-1"
    assert chosen["kr-alio"]["link"]["kind"] == "list"
    assert chosen["kr-alio"]["reference"] is None
    assert chosen["kr-alio"]["closes"] == {
        "field": "입찰종료일",
        "value": "2999.01.01",
        "day": "2999-01-01",
        "time": None,
    }
    assert chosen["kr-alio"]["match"] == {
        "tier": "core",
        "hits": [{"term": "분전반", "field": "제목"}],
        "ignored": [],
    }
    assert chosen["hk-gld"]["feed_link"] == f"{FEED_URL}#record-1"
    assert chosen["hk-gld"]["link"]["kind"] == "notice"
    assert chosen["hk-gld"]["buyer"][1] == {
        "field": "ReqDepartmentNameChinese",
        "language": "zh-Hant",
        "value": "測試索購部門",
    }
    assert [item["source_id"] for item in result["open_without_match"]].count("kr-alio") == 1
    assert FAKE_EMAIL not in text
    assert FAKE_PHONE not in text
    printed = capsys.readouterr()
    assert "INVALID RECORD kr-alio 4 (no number)" in printed.err
    assert "INVALID RECORD hk-gld 2 (TEST/002)" in printed.err
    assert "South Korea (kr-alio): records=4, invalid=1, selected=1" in printed.out
    assert "INCOMPLETE" not in printed.err


def test_every_match_is_written_however_many(tmp_path: Path) -> None:
    korea = bid_csv([kr_row(title=f"합성 분전반 {index:02}") for index in range(25)])

    code = main(arguments(tmp_path), transport=site({CSV_URL: (200, korea)}))

    assert code == 0
    result = load(only_run(tmp_path) / "selection.json")
    assert len(result["tenders"]) == result["counts"]["selected"] == 26
    assert [source["counts"]["selected"] for source in result["sources"]] == [25, 1]
    assert result["open_without_match"] == []


def test_a_notice_without_an_end_date_is_listed_for_a_manual_check(tmp_path: Path) -> None:
    korea = bid_csv([kr_row(closes=" ")])

    main(arguments(tmp_path), transport=site({CSV_URL: (200, korea)}))

    result = load(only_run(tmp_path) / "selection.json")
    (held,) = result["manual_check"]
    assert held["reason"] == "no closing date given"
    assert held["closes"] is None
    assert held["feed_link"] == f"{CSV_URL}#record-1"
    assert [tender["source_id"] for tender in result["tenders"]] == ["hk-gld"]


@pytest.mark.parametrize(
    ("answers", "failed", "read", "saved", "reason"),
    [
        ({CSV_URL: (500, b"")}, "kr-alio", "hk-gld", None, "HTTP 500"),
        (
            {CSV_URL: (200, ERROR_PAGE)},
            "kr-alio",
            "hk-gld",
            "kr-alio/bid-list.csv",
            "expected columns",
        ),
        ({HK_ROBOTS: (403, b"")}, "hk-gld", "kr-alio", None, "robots.txt returned HTTP 403"),
        (
            {FEED_URL: (200, b"<oops/>")},
            "hk-gld",
            "kr-alio",
            "hk-gld/feed.xml",
            "unexpected root",
        ),
    ],
    ids=["first fails to download", "first sends bad data", "second refused", "second bad data"],
)
def test_a_failed_source_is_named_and_the_other_is_still_screened(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    answers: Answers,
    failed: str,
    read: str,
    saved: str | None,
    reason: str,
) -> None:
    code = main(arguments(tmp_path), transport=site(answers))

    assert code == 2
    run_dir = only_run(tmp_path)
    result = load(run_dir / "selection.json")
    assert result["complete"] is False
    (failure,) = result["failed_sources"]
    assert (failure["id"], failure["saved_file"]) == (failed, saved)
    assert reason in failure["reason"]
    if saved:
        assert (run_dir / saved).exists()
    assert [source["id"] for source in result["sources"]] == [read]
    assert [tender["source_id"] for tender in result["tenders"]] == [read]
    errors = capsys.readouterr().err
    assert f"({failed}): " in errors
    assert "INCOMPLETE RUN" in errors
    assert "This does not mean they have no tenders." in errors


class BrokenDownload(KrAlio):
    def download(self, transport: Transport) -> Snapshot:
        raise RuntimeError("synthetic bug")


class BrokenRead(KrAlio):
    def read(self, snapshot: Snapshot) -> Parsed:
        raise KeyError("synthetic bug")


@pytest.mark.parametrize(
    ("broken", "kind"), [(BrokenDownload(), "RuntimeError"), (BrokenRead(), "KeyError")]
)
def test_a_bug_in_one_source_is_shown_and_does_not_stop_the_others(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], broken: KrAlio, kind: str
) -> None:
    code = main(arguments(tmp_path), transport=site(), sources=(broken, HkGld()))

    assert code == 2
    result = load(only_run(tmp_path) / "selection.json")
    assert [tender["source_id"] for tender in result["tenders"]] == ["hk-gld"]
    assert result["failed_sources"][0]["reason"].startswith(f"unexpected error: {kind}")
    assert "Traceback" in capsys.readouterr().err


def test_no_source_downloaded_means_no_result(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(arguments(tmp_path), transport=FakeSite({}))

    assert code == 1
    assert list(tmp_path.iterdir()) == []
    errors = capsys.readouterr().err
    assert "no source could be read" in errors
    assert "does not mean there are no tenders" in errors


def test_no_source_readable_keeps_the_evidence_but_writes_no_result(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = {CSV_URL: (200, ERROR_PAGE), FEED_URL: (200, b"<oops/>")}

    code = main(arguments(tmp_path), transport=site(answers))

    assert code == 1
    run_dir = only_run(tmp_path)
    assert (run_dir / "kr-alio" / "bid-list.csv").read_bytes() == ERROR_PAGE
    assert (run_dir / "hk-gld" / "feed.xml").read_bytes() == b"<oops/>"
    assert not (run_dir / "selection.json").exists()
    assert f"Downloaded data kept in: {run_dir}" in capsys.readouterr().err


def test_a_failure_to_save_stops_the_run_and_is_not_blamed_on_a_source(tmp_path: Path) -> None:
    not_a_folder = tmp_path / "file"
    not_a_folder.write_text("", encoding="utf-8")

    with pytest.raises(OSError):
        main(arguments(not_a_folder), transport=site())


@pytest.mark.parametrize(
    "profile",
    ["not toml [", '[search_terms.en]\ncore = ["switchgear"]\nbroader = []\n'],
    ids=["unreadable", "a source language is missing"],
)
def test_a_faulty_profile_stops_the_run_before_any_request(
    tmp_path: Path, profile: str, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "profile.toml"
    path.write_text(profile, encoding="utf-8")
    sites = site()

    code = main(["--out", str(tmp_path / "out"), "--profile", str(path)], transport=sites)

    assert code == 1
    assert sites.requested == []
    assert "does not mean there are no tenders" in capsys.readouterr().err


@pytest.mark.parametrize("wrong", [["--unknown"], ["--out"], ["--limit", "20"]])
def test_a_wrong_option_does_not_use_the_partial_run_code(wrong: list[str]) -> None:
    sites = FakeSite({})

    with pytest.raises(SystemExit) as stopped:
        main(wrong, transport=sites)

    assert stopped.value.code == 1
    assert sites.requested == []
