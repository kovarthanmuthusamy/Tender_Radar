"""A test dataset in a local JSON file, read through the same steps as a live source.

For testing the agent's steps other than downloading. No request is sent. Every report
from a dataset says it is a test dataset, not a live source.

Format:
{
  "dataset": {"id": "...", "country": "...", "language": "en", "utc_offset_hours": 0,
              "as_of": "2026-11-30T12:00:00+00:00", "attribution": "...", "evidence": "..."},
  "tenders": [{"title": "...", "buyer": "...", "closes": "YYYY-MM-DD", "closes_time": "HH:MM",
               "posted": "YYYY-MM-DD", "description": "...", "link": "https://...",
               "reference": "...", "labels": {...}}]
}
"as_of" is the moment the run is judged at, so closing dates work as they did then.
"closes_time", "posted", "description", "reference" and "labels" may be left out. Labels are
for scoring a test afterwards and are never shown to Claude.
"""

import datetime as dt
import hashlib
import json
from pathlib import Path
from typing import Any

from tender_radar.collect.fetch import Snapshot
from tender_radar.collect.sources.base import SourceInfo
from tender_radar.collect.transport import Transport
from tender_radar.core.errors import FeedError, SourceError
from tender_radar.core.notice import (
    Link,
    LinkKind,
    Notice,
    Parsed,
    RecordError,
    SourceDate,
    SourceText,
)

TEST_NOTE = "TEST DATASET, not a live source"


def _date(value: Any, time: Any, field: str) -> SourceDate | None:
    """A date (and time, if given) from a test dataset record."""
    if value in (None, ""):
        return None
    day = dt.date.fromisoformat(str(value))
    moment = dt.time.fromisoformat(str(time)) if time else None
    return SourceDate(field, str(value) + (f" {time}" if time else ""), day, moment)


class DatasetSource:
    """A local test dataset read in place of the live sources; reports say so."""

    def __init__(self, path: Path) -> None:
        self.path = path
        try:
            self.document = json.loads(path.read_text(encoding="utf-8"))
            meta = self.document["dataset"]
            zone = dt.timezone(dt.timedelta(hours=float(meta["utc_offset_hours"])))
            self.as_of = dt.datetime.fromisoformat(meta["as_of"])
            if self.as_of.tzinfo is None:
                raise ValueError("as_of needs a time zone")
            self.language = str(meta["language"])
            self.info = SourceInfo(
                id=str(meta["id"]),
                country=f"{meta['country']} ({TEST_NOTE})",
                zone=zone,
                languages=(self.language,),
                data_url=path.resolve().as_uri(),
                listing_url=str(meta.get("listing_url", "")),
                terms_url=str(meta.get("terms_url", "")),
                attribution=f"{TEST_NOTE}. {meta['attribution']}",
                evidence=str(meta["evidence"]),
                snapshot_name="dataset.json",
            )
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise SourceError(f"{path}: not a usable test dataset ({error!r})") from error

    def download(self, transport: Transport) -> Snapshot:
        """Read the dataset file. Nothing is downloaded."""
        body = self.path.read_bytes()
        return Snapshot(
            url=self.info.data_url,
            fetched_at=self.as_of,
            body=body,
            sha256=hashlib.sha256(body).hexdigest(),
            access_checks=("test dataset: local file, no request sent",),
        )

    def read(self, snapshot: Snapshot) -> Parsed:
        """Turn the dataset's records into notices, reporting every record that fails."""
        try:
            rows = json.loads(snapshot.body.decode("utf-8"))["tenders"]
        except (ValueError, KeyError, TypeError) as error:
            raise FeedError(f"dataset has no tenders list: {error!r}") from error
        notices: list[Notice] = []
        errors: list[RecordError] = []
        lang = self.language
        for position, row in enumerate(rows, start=1):
            try:
                description = str(row.get("description") or "").strip()
                reference = str(row.get("reference") or "").strip()
                notices.append(
                    Notice(
                        source_id=self.info.id,
                        positions=(position,),
                        title=(SourceText("title", lang, str(row["title"]).strip()),),
                        buyer=(SourceText("buyer", lang, str(row["buyer"]).strip()),),
                        link=Link(str(row["link"]), LinkKind.NOTICE),
                        description=(SourceText("description", lang, description),)
                        if description
                        else (),
                        reference=SourceText("reference", None, reference) if reference else None,
                        posted=_date(row.get("posted"), None, "posted"),
                        closes=_date(row.get("closes"), row.get("closes_time"), "closes"),
                    )
                )
            except (KeyError, TypeError, ValueError) as error:
                errors.append(RecordError(position, "", repr(error)))
        if not notices:
            raise FeedError("dataset has no usable tenders")
        return Parsed(tuple(notices), tuple(errors), None)
