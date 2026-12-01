"""The selection record, selection.json: every open notice and why it was or was not selected.

Nothing is dropped silently: a notice that is not assessed is still listed here with its
reason. The file also says which sources were read, their saved files and their hashes.
"""

import datetime as dt
import json
from collections import Counter
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from tender_radar.collect.fetch import Snapshot
from tender_radar.collect.runs import SourceFailure, SourceRead, saved_file
from tender_radar.core.notice import Notice
from tender_radar.selection.shortlist import Candidate, Label, Shortlist, Unmatched


def last_screened(out: Path, this_run: Path) -> dt.date | None:
    """The run day of the latest earlier run in this output folder that completed with
    screening, or None. A run's day is the earliest of its sources' run days."""
    days: list[dt.date] = []
    for summary in out.glob("*/agent.json"):
        if summary.parent == this_run:
            continue
        try:
            data = json.loads(summary.read_text(encoding="utf-8"))
            if data.get("selection") not in ("screened", "compare") or data.get("incomplete"):
                continue
            chosen = json.loads((summary.parent / "selection.json").read_text(encoding="utf-8"))
            days.append(min(dt.date.fromisoformat(s["run_day"]) for s in chosen["sources"]))
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return max(days, default=None)


def _feed_link(snapshot: Snapshot, notice: Notice) -> str:
    """Our own label for a record in the saved file, not a publisher's address."""
    return f"{snapshot.url}#record-{notice.positions[0]}"


def _source_block(
    read: SourceRead, chosen: Shortlist, open_count: int, selected: int
) -> dict[str, object]:
    """One source's entry in selection.json: where its data came from, and counts."""
    info, snapshot, parsed = read.info, read.snapshot, read.parsed
    window = chosen.windows[info.id]
    offset = dt.datetime.combine(window.run_day, dt.time.min, tzinfo=info.zone).isoformat()[-6:]
    return {
        "id": info.id,
        "country": info.country,
        "utc_offset": offset,
        "run_day": window.run_day,
        "new_since": window.new_since,
        "data_url": snapshot.url,
        "listing_url": info.listing_url,
        "terms_url": info.terms_url,
        "attribution": info.attribution,
        "access_evidence": info.evidence,
        "saved_file": saved_file(info),
        "fetched_at": snapshot.fetched_at,
        "sha256": snapshot.sha256,
        "file_generated_at": parsed.generated_at,
        "counts": {
            "records": len(parsed.notices) + len(parsed.errors),
            "invalid": len(parsed.errors),
            "open": open_count,
            "selected": selected,
        },
        "record_errors": [asdict(error) for error in parsed.errors],
    }


def _failure_block(failure: SourceFailure) -> dict[str, object]:
    """A source that could not be read, for selection.json."""
    downloaded = failure.snapshot is not None
    return {
        "id": failure.info.id,
        "country": failure.info.country,
        "reason": failure.reason,
        "saved_file": saved_file(failure.info) if downloaded else None,
    }


def build_result(
    reads: Sequence[SourceRead],
    failures: Sequence[SourceFailure],
    chosen: Shortlist,
) -> dict[str, object]:
    """The content of selection.json."""
    snapshots = {read.info.id: read.snapshot for read in reads}

    def entry(notice: Notice, **first: object) -> dict[str, object]:
        link = _feed_link(snapshots[notice.source_id], notice)
        return {**first, "feed_link": link, **asdict(notice)}

    opened: tuple[Candidate | Unmatched, ...] = (*chosen.selected, *chosen.unmatched_open)
    open_by_source = Counter(item.notice.source_id for item in opened)
    selected_by_source = Counter(item.notice.source_id for item in chosen.selected)
    new = sum(item.label is Label.NEW for item in chosen.selected)
    return {
        # False means at least one source is missing from everything below.
        "complete": not failures,
        "failed_sources": [_failure_block(failure) for failure in failures],
        "sources": [
            _source_block(
                read, chosen, open_by_source[read.info.id], selected_by_source[read.info.id]
            )
            for read in reads
        ],
        "rule": {"run_at": chosen.run_at},
        "counts": {
            "records": sum(len(r.parsed.notices) + len(r.parsed.errors) for r in reads),
            "invalid": sum(len(r.parsed.errors) for r in reads),
            "merged": chosen.merged,
            "cancelled": chosen.cancelled,
            "suspended": chosen.suspended,
            "closed": chosen.closed,
            "open": len(opened),
            "selected": len(chosen.selected),
            "selected_new": new,
            "selected_carried_over": len(chosen.selected) - new,
            "open_without_match": len(chosen.unmatched_open),
            "manual_check": len(chosen.manual_check),
            "unmatched_ends_today": chosen.unmatched_ends_today,
            "unmatched_no_closing_date": chosen.unmatched_no_closing_date,
        },
        "tenders": [
            entry(item.notice, label=item.label, match=asdict(item.match))
            for item in chosen.selected
        ],
        "manual_check": [
            entry(item.notice, reason=item.reason, match=asdict(item.match))
            for item in chosen.manual_check
        ],
        "open_without_match": [
            entry(item.notice, label=item.label, ignored=list(item.ignored))
            for item in chosen.unmatched_open
        ],
    }
