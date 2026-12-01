"""A person's approval or rejection of a tender in a run's report.

Each decision is appended to the run's `approvals.jsonl`; the program never rewrites an entry,
and a later decision on the same tender is added after it. The file is plain text, so anyone
with access to the folder can still edit it. Approvals belong to one run folder.

Nothing here, or anywhere in this program, contacts a buyer. An approval only records that a
named person agreed the tender may be pursued, and which exact report they saw: the report's
SHA-256 is saved with the decision, and `status` says if the report file was changed after
the decision. The name is typed, not verified. A NO-GO may be approved: that is how a person
overrules the agent.
"""

import argparse
import datetime as dt
import hashlib
import json
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

DECISIONS = ("approve", "reject")
LOG = "approvals.jsonl"


class ApprovalError(Exception):
    pass


def _report(run_dir: Path, name: str) -> tuple[dict[str, Any], str]:
    """A run's report JSON and the SHA-256 of its Markdown file."""
    path = run_dir / f"{name}.json"
    try:
        raw = path.read_bytes()
        return json.loads(raw), hashlib.sha256(raw).hexdigest()
    except (OSError, ValueError) as error:
        raise ApprovalError(f"cannot read the report {path}: {error}") from error


def record(
    run_dir: Path,
    tender: str,
    by: str,
    decision: str,
    note: str = "",
    report_name: str = "report",
    clock: Callable[[], dt.datetime] = lambda: dt.datetime.now(dt.UTC),
) -> dict[str, Any]:
    """Append one person's decision on one tender to approvals.jsonl."""
    if decision not in DECISIONS:
        raise ApprovalError(f"decision must be one of {', '.join(DECISIONS)}")
    if not by.strip():
        raise ApprovalError("the approver's name is required")
    report, digest = _report(run_dir, report_name)
    found = [t for t in report.get("tenders", []) if t.get("id") == tender]
    if len(found) != 1:
        raise ApprovalError(f"no tender with ID {tender!r} in {report_name}.json")
    item = found[0]
    entry = {
        "at": clock().isoformat(),
        "tender_id": tender,
        "title": item["title"][0]["value"],
        "agent_result": item["result"],
        "agent_fit": item["fit"],
        "decision": decision,
        "by": by.strip(),
        "note": note.strip(),
        "report": f"{report_name}.json",
        "report_sha256": digest,
    }
    with (run_dir / LOG).open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def status(run_dir: Path, report_name: str = "report") -> list[dict[str, Any]]:
    """Every GO and REVIEW tender with its latest recorded decision, or pending."""
    report, digest = _report(run_dir, report_name)
    latest: dict[str, dict[str, Any]] = {}
    log = run_dir / LOG
    if log.exists():
        for line in log.read_text(encoding="utf-8").splitlines():
            entry = json.loads(line)
            if entry["report"] == f"{report_name}.json":
                latest[entry["tender_id"]] = entry
    rows = []
    for item in report.get("tenders", []):
        if item["result"] == "NO-GO":
            continue
        entry = latest.get(item["id"])
        rows.append(
            {
                "id": item["id"],
                "agent_result": item["result"],
                "title": item["title"][0]["value"],
                "decision": entry["decision"] if entry else "pending",
                "by": entry["by"] if entry else "",
                "report_changed_since": bool(entry and entry["report_sha256"] != digest),
            }
        )
    return rows


def main(argv: Sequence[str]) -> int:
    """The approve and status commands."""
    parser = argparse.ArgumentParser(prog="tender_radar approve|status")
    parser.add_argument("command", choices=("approve", "status"))
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("tender", nargs="?", help="tender ID from the report (approve only)")
    parser.add_argument("--by", default="", help="the approver's name")
    parser.add_argument("--decision", choices=DECISIONS, default=None)
    parser.add_argument("--note", default="")
    parser.add_argument("--report", default="report", help="report name, without .json")
    args = parser.parse_args(argv)
    try:
        if args.command == "approve":
            if not args.tender or args.decision is None:
                raise ApprovalError("approve needs a tender ID and --decision")
            entry = record(
                args.run_dir, args.tender, args.by, args.decision, args.note, args.report
            )
            print(f"Recorded: {entry['decision']} {entry['tender_id']} by {entry['by']}")
            print("Nothing was sent to the buyer. Contact them yourself if appropriate.")
            return 0
        for row in status(args.run_dir, args.report):
            changed = " (report changed since)" if row["report_changed_since"] else ""
            print(
                f"{row['decision']:8} {row['agent_result']:6} {row['id']:20} "
                f"{row['title'][:60]}{changed}"
            )
        return 0
    except ApprovalError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
