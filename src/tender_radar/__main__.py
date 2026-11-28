"""Command line entry point: fetch, record and select."""

import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from tender_radar import hk_gld
from tender_radar.errors import SourceError
from tender_radar.fetch import Snapshot, fetch_feed
from tender_radar.records import ParsedFeed
from tender_radar.selection import DEFAULT_LIMIT, Label, Selected, Selection, select
from tender_radar.transport import Transport, send


def _positive(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return number


def _json(path: Path, content: object) -> None:
    def encode(value: object) -> str:
        if isinstance(value, datetime):
            return value.isoformat()
        raise TypeError(f"cannot write {type(value).__name__} as JSON")

    text = json.dumps(content, ensure_ascii=False, indent=2, default=encode)
    path.write_text(text + "\n", encoding="utf-8")


def _save_snapshot(run_dir: Path, snapshot: Snapshot) -> None:
    """Saved before parsing, so a feed that fails to parse can still be examined."""
    (run_dir / "feed.xml").write_bytes(snapshot.body)
    _json(
        run_dir / "fetch.json",
        {
            "url": snapshot.url,
            "fetched_at": snapshot.fetched_at,
            "sha256": snapshot.sha256,
            "bytes": len(snapshot.body),
            "access_checks": snapshot.access_checks,
        },
    )


def _entry(item: Selected) -> dict[str, object]:
    return {"label": item.label, **asdict(item.tender)}


def _result(
    snapshot: Snapshot, feed: ParsedFeed, selection: Selection, limit: int
) -> dict[str, object]:
    new = sum(item.label is Label.NEW for item in selection.selected)
    return {
        "source": {
            "id": hk_gld.SOURCE_ID,
            "feed_url": snapshot.url,
            "listing_url": hk_gld.LISTING_URL,
            "terms_url": hk_gld.TERMS_URL,
            "attribution": hk_gld.ATTRIBUTION,
            "fetched_at": snapshot.fetched_at,
            "sha256": snapshot.sha256,
            "feed_generated_at": feed.generated_at,
        },
        "rule": {"run_at": selection.run_at, "new_since": selection.new_since, "limit": limit},
        "counts": {
            "records": len(feed.tenders) + len(feed.errors),
            "invalid": len(feed.errors),
            "cancelled": selection.cancelled,
            "suspended": selection.suspended,
            "closed": selection.closed,
            "open": len(selection.selected) + len(selection.not_screened),
            "selected": len(selection.selected),
            "selected_new": new,
            "selected_carried_over": len(selection.selected) - new,
            "open_not_screened": len(selection.not_screened),
        },
        "record_errors": [asdict(error) for error in feed.errors],
        "open_not_screened": [
            {
                "label": item.label,
                "position": item.tender.position,
                "tender_no": item.tender.tender_no,
                "subject_en": item.tender.subject_en,
                "subject_zh": item.tender.subject_zh,
                "feed_link": item.tender.feed_link,
                "publisher_link": item.tender.publisher_link,
            }
            for item in selection.not_screened
        ],
        "tenders": [_entry(item) for item in selection.selected],
    }


def main(argv: Sequence[str] | None = None, transport: Transport = send) -> int:
    parser = argparse.ArgumentParser(prog="tender_radar", description=__doc__)
    parser.add_argument("--limit", type=_positive, default=DEFAULT_LIMIT, help="tenders to screen")
    parser.add_argument("--out", type=Path, default=Path("runs"), help="folder for run output")
    args = parser.parse_args(argv)

    try:
        snapshot = fetch_feed(hk_gld.FEED_URL, transport)
        run_dir = args.out / snapshot.fetched_at.strftime("%Y%m%dT%H%M%S%fZ")
        run_dir.mkdir(parents=True)
        _save_snapshot(run_dir, snapshot)
        feed = hk_gld.parse(snapshot.body)
    except SourceError as error:
        print(f"RUN FAILED: {error}", file=sys.stderr)
        print("This does not mean there are no tenders.", file=sys.stderr)
        return 1

    selection = select(feed.tenders, snapshot.fetched_at, args.limit)
    result = _result(snapshot, feed, selection, args.limit)
    _json(run_dir / "selection.json", result)

    for invalid in feed.errors:
        number = invalid.tender_no or "no number"
        print(f"INVALID RECORD {invalid.position} ({number}): {invalid.reason}", file=sys.stderr)
    counts = result["counts"]
    assert isinstance(counts, dict)  # noqa: S101
    print(", ".join(f"{name}={value}" for name, value in counts.items()))
    print(f"Output: {run_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
