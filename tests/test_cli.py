import json
from pathlib import Path

import pytest

from synthetic import FAKE_EMAIL, FAKE_PHONE, FakeSite, feed, record
from tender_radar.__main__ import main
from tender_radar.hk_gld import FEED_URL


def only_run(out: Path) -> Path:
    (run_dir,) = out.iterdir()
    return run_dir


def test_a_run_writes_traceable_output(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    body = feed(
        [
            record(TenderNo="TEST/001"),
            record(TenderNo="TEST/002", Link="https://example.invalid/tender/TEST-002"),
            record(TenderNo="TEST/003", Status="X"),
        ]
    )
    site = FakeSite({FEED_URL: (200, body)})

    code = main(["--limit", "1", "--out", str(tmp_path)], transport=site)

    assert code == 0
    run_dir = only_run(tmp_path)
    assert (run_dir / "feed.xml").read_bytes() == body
    fetched = json.loads((run_dir / "fetch.json").read_text(encoding="utf-8"))
    text = (run_dir / "selection.json").read_text(encoding="utf-8")
    result = json.loads(text)
    assert result["source"]["sha256"] == fetched["sha256"]
    assert result["source"]["attribution"].startswith("Source: Government Logistics Department")
    assert result["counts"] == {
        "records": 3,
        "invalid": 1,
        "cancelled": 0,
        "suspended": 0,
        "closed": 0,
        "open": 2,
        "selected": 1,
        "selected_new": 0,
        "selected_carried_over": 1,
        "open_not_screened": 1,
    }
    assert result["tenders"][0]["tender_no"] == "TEST/001"
    assert result["tenders"][0]["buyer_zh"] == "測試索購部門"
    assert result["tenders"][0]["issued_at"] == "2000-01-07T09:00:00+08:00"
    assert result["open_not_screened"][0]["tender_no"] == "TEST/002"
    assert result["tenders"][0]["position"] == 1
    assert result["open_not_screened"][0]["position"] == 2
    assert result["tenders"][0]["feed_link"] == f"{FEED_URL}#record-1"
    assert result["open_not_screened"][0]["feed_link"] == f"{FEED_URL}#record-2"
    assert result["tenders"][0]["publisher_link"] == "https://example.invalid/tender/TEST-001"
    assert (
        result["open_not_screened"][0]["publisher_link"]
        == "https://example.invalid/tender/TEST-002"
    )
    assert result["record_errors"][0]["tender_no"] == "TEST/003"
    assert FAKE_EMAIL not in text
    assert FAKE_PHONE not in text
    assert "INVALID RECORD 3 (TEST/003)" in capsys.readouterr().err


def test_a_refused_source_fails_the_run(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    robots = "https://pcms2.gld.gov.hk/robots.txt"
    site = FakeSite({robots: (403, b""), FEED_URL: (200, feed([record()]))})

    code = main(["--out", str(tmp_path)], transport=site)

    assert code == 1
    assert list(tmp_path.iterdir()) == []
    assert "does not mean there are no tenders" in capsys.readouterr().err


def test_a_bad_feed_fails_the_run_and_keeps_the_evidence(tmp_path: Path) -> None:
    code = main(["--out", str(tmp_path)], transport=FakeSite({FEED_URL: (200, b"<oops/>")}))

    assert code == 1
    run_dir = only_run(tmp_path)
    assert (run_dir / "feed.xml").read_bytes() == b"<oops/>"
    assert not (run_dir / "selection.json").exists()


@pytest.mark.parametrize("limit", ["0", "-1", "many"])
def test_limit_must_be_a_positive_number(limit: str) -> None:
    with pytest.raises(SystemExit) as stopped:
        main(["--limit", limit], transport=FakeSite({}))

    assert stopped.value.code == 2
