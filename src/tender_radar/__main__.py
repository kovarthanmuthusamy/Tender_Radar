"""Command line entry point: read every source, shortlist, then run the agent's steps.

Exit codes: 0 means every source was read and every step worked. 2 means the result is
incomplete: a source was not read, or Claude could not screen or assess everything (for
example, no API key). The report says what is missing. 1 means no source was read or the
run could not start, so no result is saved.
"""

import argparse
import datetime as dt
import hashlib
import json
import sys
import time
import traceback
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import NoReturn

from tender_radar import approvals, llm, pipeline
from tender_radar.errors import ProfileError, SourceError
from tender_radar.fetch import Snapshot
from tender_radar.notice import Notice, Parsed
from tender_radar.search_terms import load_search_terms
from tender_radar.shortlist import (
    Candidate,
    Label,
    Shortlist,
    Unmatched,
    shortlist,
)
from tender_radar.sources.base import Source, SourceInfo
from tender_radar.sources.dataset import DatasetSource
from tender_radar.sources.registry import SOURCES
from tender_radar.transport import Post, Transport, retrying, send

DEFAULT_PROFILE = Path("config/product_profile.toml")
EXIT_ALL_READ = 0
EXIT_NONE_READ = 1
EXIT_SOME_NOT_READ = 2


@dataclass(frozen=True)
class SourceRead:
    info: SourceInfo
    snapshot: Snapshot
    parsed: Parsed


@dataclass(frozen=True)
class SourceFailure:
    info: SourceInfo
    reason: str
    snapshot: Snapshot | None = None
    """None means nothing usable was downloaded."""


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        # argparse would exit with 2, which here means that some sources were not read.
        self.print_usage(sys.stderr)
        self.exit(EXIT_NONE_READ, f"{self.prog}: error: {message}\n")


def write_json(path: Path, content: object) -> None:
    def encode(value: object) -> str:
        if isinstance(value, (dt.date, dt.time)):
            return value.isoformat()
        raise TypeError(f"cannot write {type(value).__name__} as JSON")

    text = json.dumps(content, ensure_ascii=False, indent=2, default=encode)
    path.write_text(text + "\n", encoding="utf-8")


def _saved_file(info: SourceInfo) -> str:
    """Where a source's data is saved, relative to the run folder."""
    return f"{info.id}/{info.snapshot_name}"


def _save_snapshot(
    run_dir: Path, info: SourceInfo, snapshot: Snapshot, reused_from: Path | None = None
) -> None:
    """Saved before parsing, so data that fails to parse can still be examined."""
    saved = run_dir / _saved_file(info)
    saved.parent.mkdir()
    saved.write_bytes(snapshot.body)
    sent = snapshot.sent
    write_json(
        saved.parent / "fetch.json",
        {
            "url": snapshot.url,
            "method": "GET" if sent is None else "POST",
            "sent": None
            if sent is None
            else {"content_type": sent.content_type, "body": sent.body.decode("utf-8")},
            "fetched_at": snapshot.fetched_at,
            "sha256": snapshot.sha256,
            "bytes": len(snapshot.body),
            "access_checks": snapshot.access_checks,
            "reused_from": None if reused_from is None else str(reused_from),
        },
    )


def load_saved(folder: Path, info: SourceInfo) -> Snapshot:
    """A source's data as saved by an earlier run, instead of downloading it again."""
    saved = folder / _saved_file(info)
    meta_path = saved.parent / "fetch.json"
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        body = saved.read_bytes()
    except (OSError, ValueError) as error:
        raise SourceError(f"no saved copy in {folder}: {error}") from error
    sent = meta.get("sent")
    snapshot = Snapshot(
        url=meta["url"],
        fetched_at=dt.datetime.fromisoformat(meta["fetched_at"]),
        body=body,
        sha256=meta["sha256"],
        access_checks=tuple(meta["access_checks"]),
        sent=None if sent is None else Post(sent["content_type"], sent["body"].encode("utf-8")),
    )
    if hashlib.sha256(body).hexdigest() != snapshot.sha256:
        raise SourceError(f"{saved}: the saved file does not match its recorded SHA-256")
    return snapshot


def _failure(info: SourceInfo, error: Exception, snapshot: Snapshot | None = None) -> SourceFailure:
    if isinstance(error, SourceError):
        reason = str(error)
    else:
        # Probably a bug in this project. Show it in full; the other sources still run.
        traceback.print_exception(error)
        reason = f"unexpected error: {type(error).__name__}: {error}"
    print(f"SOURCE FAILED: {info.country} ({info.id}): {reason}", file=sys.stderr)
    return SourceFailure(info, reason, snapshot)


def _read_sources(
    sources: Sequence[Source], transport: Transport, out: Path, from_run: Path | None = None
) -> tuple[list[SourceRead], list[SourceFailure], Path | None]:
    """Read each source on its own. The run folder is made on the first download.

    A failure to save is not the source's fault, so it is left to stop the run.
    """
    reads: list[SourceRead] = []
    failures: list[SourceFailure] = []
    run_dir: Path | None = None
    for source in sources:
        info = source.info
        try:
            if from_run is None:
                snapshot = source.download(transport)
            else:
                snapshot = load_saved(from_run, info)
        except Exception as error:
            failures.append(_failure(info, error))
            continue
        if run_dir is None:
            # Named by the time it ran: saved data and test datasets carry an older time.
            moment = dt.datetime.now(dt.UTC)
            run_dir = out / moment.strftime("%Y%m%dT%H%M%S%fZ")
            run_dir.mkdir(parents=True)
        _save_snapshot(run_dir, info, snapshot, from_run)
        try:
            parsed = source.read(snapshot)
        except Exception as error:
            failures.append(_failure(info, error, snapshot))
            continue
        reads.append(SourceRead(info, snapshot, parsed))
    return reads, failures, run_dir


def _last_screened(out: Path, this_run: Path) -> dt.date | None:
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
        "saved_file": _saved_file(info),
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
    downloaded = failure.snapshot is not None
    return {
        "id": failure.info.id,
        "country": failure.info.country,
        "reason": failure.reason,
        "saved_file": _saved_file(failure.info) if downloaded else None,
    }


def build_result(
    reads: Sequence[SourceRead],
    failures: Sequence[SourceFailure],
    chosen: Shortlist,
) -> dict[str, object]:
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


def _report(result: dict[str, object], reads: Sequence[SourceRead], chosen: Shortlist) -> None:
    for read in reads:
        for invalid in read.parsed.errors:
            number = invalid.reference or "no number"
            print(
                f"INVALID RECORD {read.info.id} {invalid.position} ({number}): {invalid.reason}",
                file=sys.stderr,
            )
    selected = Counter(item.notice.source_id for item in chosen.selected)
    for read in reads:
        records = len(read.parsed.notices) + len(read.parsed.errors)
        print(
            f"{read.info.country} ({read.info.id}): records={records}, "
            f"invalid={len(read.parsed.errors)}, selected={selected[read.info.id]}"
        )
    counts = result["counts"]
    assert isinstance(counts, dict)  # noqa: S101
    print("All read sources: " + ", ".join(f"{name}={value}" for name, value in counts.items()))


def main(
    argv: Sequence[str] | None = None,
    transport: Transport = send,
    sources: Sequence[Source] = SOURCES,
    claude_factory: Callable[[llm.ModelSettings, Path], llm.Claude | None] = (llm.from_environment),
    sleep: Callable[[float], None] | None = None,
) -> int:
    sleep = sleep or time.sleep
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments[:1] in (["approve"], ["status"]):
        return approvals.main(arguments)
    argv = arguments
    parser = _Parser(prog="tender_radar", description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("runs"), help="folder for run output")
    parser.add_argument(
        "--profile",
        type=Path,
        default=DEFAULT_PROFILE,
        help="file with the search terms; the other settings are read from its folder",
    )
    parser.add_argument(
        "--selection",
        choices=pipeline.SELECTIONS,
        # Default chosen by the project lead on 2026-11-30 after the live compare run
        # runs/20261130T190823406455Z: screening cost $0.01 and found a tender keywords missed.
        default="screened",
        help="none: shortlist only; keywords; screened (default): keywords plus Claude screening; "
        "compare: both reports from one run",
    )
    parser.add_argument(
        "--dataset",
        type=Path,
        action="append",
        default=None,
        help="read a local test dataset instead of the live sources (no download); repeatable",
    )
    parser.add_argument(
        "--from-run",
        type=Path,
        default=None,
        help="reuse the source files saved in this earlier run folder instead of downloading",
    )
    parser.add_argument(
        "--claude-files",
        type=Path,
        default=None,
        help="test mode without an API key: save each Claude request in this folder and read "
        "its answer from a file there; reports name the model as answered from files",
    )
    args = parser.parse_args(argv)
    if args.claude_files is not None:
        folder = args.claude_files

        def claude_factory(settings: llm.ModelSettings, log: Path) -> llm.Claude | None:
            return llm.Claude(settings, llm.file_sender(folder), log)

    if args.dataset:
        if args.from_run is not None:
            parser.error("--dataset and --from-run cannot be used together")
        try:
            sources = tuple(DatasetSource(path) for path in args.dataset)
        except SourceError as error:
            print(f"RUN FAILED: {error}", file=sys.stderr)
            return EXIT_NONE_READ

    try:
        # Checked before any request, so a faulty profile costs the sources nothing.
        terms = load_search_terms(args.profile)
        terms.require([language for source in sources for language in source.info.languages])
        settings = None if args.selection == "none" else pipeline.load_settings(args.profile.parent)
        if settings is not None and args.claude_files is not None:
            # Every report and log must show the answers did not come from Claude.
            model = settings.model
            screening = model.screening
            settings = replace(
                settings,
                model=replace(
                    model,
                    model=llm.FILE_MODEL,
                    fallback=False,
                    screening=replace(screening, model=llm.FILE_MODEL, fallback=False)
                    if screening
                    else None,
                ),
            )
    except ProfileError as error:
        print(f"RUN FAILED: {error}", file=sys.stderr)
        print("This does not mean there are no tenders.", file=sys.stderr)
        return EXIT_NONE_READ

    reads, failures, run_dir = _read_sources(
        sources, retrying(transport, sleep), args.out, args.from_run
    )
    if not reads or run_dir is None:
        print("RUN FAILED: no source could be read.", file=sys.stderr)
        print("This does not mean there are no tenders.", file=sys.stderr)
        if run_dir is not None:
            print(f"Downloaded data kept in: {run_dir}", file=sys.stderr)
        return EXIT_NONE_READ

    chosen = shortlist(
        [notice for read in reads for notice in read.parsed.notices],
        terms,
        {read.info.id: read.info.zone for read in reads},
        # One moment for all sources: when the last of them was downloaded.
        max(read.snapshot.fetched_at for read in reads),
    )
    result = build_result(reads, failures, chosen)
    write_json(run_dir / "selection.json", result)
    _report(result, reads, chosen)
    if args.from_run is not None:
        print(f"Reused saved source files from {args.from_run}; nothing was downloaded.")

    incomplete: list[str] = []
    if settings is not None:
        claude = claude_factory(settings.model, run_dir / "claude.jsonl")
        agent = pipeline.run_agent(
            args.selection,
            chosen,
            result,
            run_dir,
            settings,
            claude,
            transport,
            sleep,
            last_screened=_last_screened(args.out, run_dir),
        )
        for path in agent.reports:
            print(f"Report: {path}")
        incomplete = agent.incomplete
        for reason in incomplete:
            print(f"INCOMPLETE: {reason}", file=sys.stderr)
    print(f"Output: {run_dir}")

    if failures:
        missing = ", ".join(f"{f.info.country} ({f.info.id})" for f in failures)
        print(f"INCOMPLETE RUN: not read: {missing}.", file=sys.stderr)
        print(
            "The result leaves these sources out. This does not mean they have no tenders.",
            file=sys.stderr,
        )
        return EXIT_SOME_NOT_READ
    return EXIT_SOME_NOT_READ if incomplete else EXIT_ALL_READ


if __name__ == "__main__":
    sys.exit(main())
