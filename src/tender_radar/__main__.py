"""The command line. `python -m tender_radar` runs one day's radar; `approve` and `status`
record and show a person's decisions (see output/approvals.py).

A run, in order:
1. Check the settings, before any request, so a broken file costs nothing.
2. Read every source (collect/runs.py) and save what was downloaded.
3. Shortlist the open tenders (selection/shortlist.py) and write selection.json.
4. Unless --selection none: screen, assess, decide and write the report (pipeline.py).

Exit codes: 0 means every source was read and every step worked. 2 means the result is
incomplete: a source was not read, or Claude could not screen or assess everything (for
example, no API key). The report says what is missing. 1 means no source was read or the
run could not start, so no result is saved.
"""

import argparse
import sys
import time
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import replace
from pathlib import Path
from typing import NoReturn

from tender_radar import pipeline
from tender_radar.assess import llm
from tender_radar.collect.runs import SourceRead, read_sources, write_json
from tender_radar.collect.sources.base import Source
from tender_radar.collect.sources.dataset import DatasetSource
from tender_radar.collect.sources.registry import SOURCES
from tender_radar.collect.transport import Transport, retrying, send
from tender_radar.core.errors import ProfileError, SourceError
from tender_radar.output import approvals
from tender_radar.selection.record import build_result, last_screened
from tender_radar.selection.search_terms import load_search_terms
from tender_radar.selection.shortlist import Shortlist, shortlist

DEFAULT_PROFILE = Path("config/product_profile.toml")
EXIT_ALL_READ = 0
EXIT_NONE_READ = 1
EXIT_SOME_NOT_READ = 2


class _Parser(argparse.ArgumentParser):
    """argparse, but a bad option exits with 1 (could not start), not argparse's 2."""

    def error(self, message: str) -> NoReturn:
        # argparse would exit with 2, which here means that some sources were not read.
        self.print_usage(sys.stderr)
        self.exit(EXIT_NONE_READ, f"{self.prog}: error: {message}\n")


def _print_counts(
    result: dict[str, object], reads: Sequence[SourceRead], chosen: Shortlist
) -> None:
    """Print rejected records to stderr and the counts per source to stdout."""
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


def _parser() -> argparse.ArgumentParser:
    """The options of a run. Each one is explained in the README."""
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
    return parser


def _answered_from_files(settings: pipeline.Settings) -> pipeline.Settings:
    """Test mode: every report and log must show the answers did not come from Claude."""
    model, screening = settings.model, settings.model.screening
    if screening is not None:
        screening = replace(screening, model=llm.FILE_MODEL, fallback=False)
    file_model = replace(model, model=llm.FILE_MODEL, fallback=False, screening=screening)
    return replace(settings, model=file_model)


def main(
    argv: Sequence[str] | None = None,
    transport: Transport = send,
    sources: Sequence[Source] = SOURCES,
    claude_factory: Callable[[llm.ModelSettings, Path], llm.Claude | None] = (llm.from_environment),
    sleep: Callable[[float], None] | None = None,
) -> int:
    """Run the radar once and return the exit code. Tests pass fakes for the network,
    the sources, Claude and waiting."""
    sleep = sleep or time.sleep
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments[:1] in (["approve"], ["status"]):
        return approvals.main(arguments)
    argv = arguments
    parser = _parser()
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
            settings = _answered_from_files(settings)
    except ProfileError as error:
        print(f"RUN FAILED: {error}", file=sys.stderr)
        print("This does not mean there are no tenders.", file=sys.stderr)
        return EXIT_NONE_READ

    reads, failures, run_dir = read_sources(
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
    _print_counts(result, reads, chosen)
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
            last_screened=last_screened(args.out, run_dir),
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
