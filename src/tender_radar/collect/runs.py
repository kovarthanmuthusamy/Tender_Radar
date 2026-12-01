"""Read every source for one run and save exactly what was downloaded.

Each source is read on its own, so one failing source does not stop the others. The run
folder is made on the first successful download and named by the time the run started.
Every downloaded file is saved before it is parsed, with its SHA-256, so data that fails to
parse can still be examined and every later fact can be traced to the bytes received.
"""

import datetime as dt
import hashlib
import json
import sys
import traceback
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from tender_radar.collect.fetch import Snapshot
from tender_radar.collect.sources.base import Source, SourceInfo
from tender_radar.collect.transport import Post, Transport
from tender_radar.core.errors import SourceError
from tender_radar.core.notice import Parsed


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


def write_json(path: Path, content: object) -> None:
    """Write JSON as UTF-8, with dates and times as ISO text."""

    def encode(value: object) -> str:
        if isinstance(value, (dt.date, dt.time)):
            return value.isoformat()
        raise TypeError(f"cannot write {type(value).__name__} as JSON")

    text = json.dumps(content, ensure_ascii=False, indent=2, default=encode)
    path.write_text(text + "\n", encoding="utf-8")


def saved_file(info: SourceInfo) -> str:
    """Where a source's data is saved, relative to the run folder."""
    return f"{info.id}/{info.snapshot_name}"


def _save_snapshot(
    run_dir: Path, info: SourceInfo, snapshot: Snapshot, reused_from: Path | None = None
) -> None:
    """Saved before parsing, so data that fails to parse can still be examined."""
    saved = run_dir / saved_file(info)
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
    saved = folder / saved_file(info)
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
    """Record why a source failed, and print it."""
    if isinstance(error, SourceError):
        reason = str(error)
    else:
        # Probably a bug in this project. Show it in full; the other sources still run.
        traceback.print_exception(error)
        reason = f"unexpected error: {type(error).__name__}: {error}"
    print(f"SOURCE FAILED: {info.country} ({info.id}): {reason}", file=sys.stderr)
    return SourceFailure(info, reason, snapshot)


def read_sources(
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
