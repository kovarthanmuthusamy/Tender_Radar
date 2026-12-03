"""All data is SYNTHETIC."""

import datetime as dt
import json
from pathlib import Path

import pytest

from tender_radar.__main__ import main
from tender_radar.output.approvals import LOG, ApprovalError, record, status

REPORT = {
    "tenders": [
        {"id": "synthetic-1", "result": "GO", "fit": 3, "title": [{"value": "합성 분전반"}]},
        {"id": "synthetic-2", "result": "REVIEW", "fit": 2, "title": [{"value": "합성 공사"}]},
        {"id": "synthetic-3", "result": "NO-GO", "fit": 0, "title": [{"value": "합성 용역"}]},
    ]
}


def run_dir(tmp_path: Path) -> Path:
    (tmp_path / "report.json").write_text(json.dumps(REPORT), encoding="utf-8")
    (tmp_path / "report.md").write_text("# Synthetic report\n", encoding="utf-8")
    return tmp_path


def clock() -> dt.datetime:
    return dt.datetime(2999, 1, 1, tzinfo=dt.UTC)


def test_a_decision_is_recorded_with_the_report_hash(tmp_path: Path) -> None:
    entry = record(run_dir(tmp_path), "synthetic-1", "Test Person", "approve", "fits", clock=clock)
    assert entry["agent_result"] == "GO"
    assert len(entry["report_sha256"]) == 64
    assert len(entry["report_md_sha256"]) == 64
    saved = json.loads((tmp_path / LOG).read_text(encoding="utf-8"))
    assert saved == entry


def test_status_lists_go_and_review_with_the_latest_decision(tmp_path: Path) -> None:
    folder = run_dir(tmp_path)
    record(folder, "synthetic-1", "A", "approve", clock=clock)
    record(folder, "synthetic-1", "B", "reject", clock=clock)
    rows = {r["id"]: r for r in status(folder)}
    assert set(rows) == {"synthetic-1", "synthetic-2"}
    assert rows["synthetic-1"]["decision"] == "reject"
    assert rows["synthetic-2"]["decision"] == "pending"
    assert len((folder / LOG).read_text(encoding="utf-8").splitlines()) == 2


def test_a_changed_report_is_flagged(tmp_path: Path) -> None:
    folder = run_dir(tmp_path)
    record(folder, "synthetic-1", "A", "approve", clock=clock)
    assert not {r["id"]: r for r in status(folder)}["synthetic-1"]["report_changed_since"]
    (folder / "report.json").write_text(json.dumps({**REPORT, "edited": True}), encoding="utf-8")
    rows = {r["id"]: r for r in status(folder)}
    assert rows["synthetic-1"]["report_changed_since"]


def test_a_changed_markdown_report_is_flagged(tmp_path: Path) -> None:
    # The person reads report.md, so an edit to it alone must also be flagged.
    folder = run_dir(tmp_path)
    record(folder, "synthetic-1", "A", "approve", clock=clock)
    (folder / "report.md").write_text("# Synthetic report, edited\n", encoding="utf-8")
    rows = {r["id"]: r for r in status(folder)}
    assert rows["synthetic-1"]["report_changed_since"]


def test_an_entry_without_a_markdown_hash_is_compared_on_the_json(tmp_path: Path) -> None:
    folder = run_dir(tmp_path)
    entry = record(folder, "synthetic-1", "A", "approve", clock=clock)
    del entry["report_md_sha256"]
    (folder / LOG).write_text(json.dumps(entry) + "\n", encoding="utf-8")
    (folder / "report.md").write_text("# Synthetic report, edited\n", encoding="utf-8")
    assert not {r["id"]: r for r in status(folder)}["synthetic-1"]["report_changed_since"]


def test_a_missing_markdown_report_is_refused(tmp_path: Path) -> None:
    folder = run_dir(tmp_path)
    (folder / "report.md").unlink()
    with pytest.raises(ApprovalError):
        record(folder, "synthetic-1", "A", "approve", clock=clock)


def test_an_overruled_no_go_is_listed_by_status(tmp_path: Path) -> None:
    folder = run_dir(tmp_path)
    assert "synthetic-3" not in {r["id"] for r in status(folder)}
    record(folder, "synthetic-3", "A", "approve", "it is a board after all", clock=clock)
    rows = {r["id"]: r for r in status(folder)}
    assert rows["synthetic-3"]["agent_result"] == "NO-GO"
    assert rows["synthetic-3"]["decision"] == "approve"


@pytest.mark.parametrize(
    ("tender", "by", "decision"),
    [("missing-9", "A", "approve"), ("synthetic-1", " ", "approve"), ("synthetic-1", "A", "send")],
)
def test_bad_requests_are_refused(tmp_path: Path, tender: str, by: str, decision: str) -> None:
    with pytest.raises(ApprovalError):
        record(run_dir(tmp_path), tender, by, decision)
    assert not (tmp_path / LOG).exists()


def test_the_command_line_records_and_lists(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = run_dir(tmp_path)
    code = main(["approve", str(folder), "synthetic-2", "--by", "A", "--decision", "approve"])
    assert code == 0
    assert "Nothing was sent to the buyer" in capsys.readouterr().out
    assert main(["status", str(folder)]) == 0
    assert "approve  REVIEW" in capsys.readouterr().out
    assert main(["approve", str(folder), "synthetic-2"]) == 1
