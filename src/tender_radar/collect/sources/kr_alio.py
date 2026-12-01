"""South Korea: the CSV download of bid notices that ALIO lists for public institutions.

Access decision and evidence: docs/sources.md, source KR-5. Only the CSV download is
requested.

The file has four columns: title, institution, bid end date and registration date. It has
no link to a notice, no description, no reference number, no closing time and no status,
so the record leaves those empty.
"""

import csv
import datetime as dt
import io
import json
import re

from tender_radar.collect.fetch import Snapshot, fetch_feed
from tender_radar.collect.sources.base import SourceInfo
from tender_radar.collect.transport import Post, Transport
from tender_radar.core.errors import FeedError
from tender_radar.core.notice import (
    Link,
    LinkKind,
    Notice,
    Parsed,
    RecordError,
    SourceDate,
    SourceText,
)

# South Korea has no daylight saving time, so a fixed offset avoids a timezone database.
KST = dt.timezone(dt.timedelta(hours=9), "KST")
CSV_URL = "https://www.alio.go.kr/occasional/downExcelBidList.json"
# ALIO's list of notices. The file gives no address for a single notice.
LIST_URL = "https://www.alio.go.kr/occasional/bidList.do"
# What the list page's CSV button sends when no search is filled in.
CSV_REQUEST = Post(
    "application/json;charset=utf-8",
    json.dumps({"type": "title", "word": "", "pageNo": 1, "area": ""}).encode(),
)

INFO = SourceInfo(
    id="kr-alio",
    country="South Korea",
    zone=KST,
    languages=("ko",),
    data_url=CSV_URL,
    listing_url="https://www.data.go.kr/data/3034231/fileData.do",
    terms_url="https://www.alio.go.kr/notice/copyright.do",
    attribution="Source: ALIO (공공기관 경영정보 공개시스템), bid notice list from alio.go.kr.",
    evidence="docs/sources.md, KR-5",
    snapshot_name="bid-list.csv",
)

ENCODING = "cp949"  # The server calls it MS949.
TITLE, BUYER, CLOSES, POSTED = "제목", "기관명", "입찰종료일", "등록일"
COLUMNS = (TITLE, BUYER, CLOSES, POSTED)
# The file writes dates as 2026.12.15, 20261215 or 2026-12-15. Both separators must match.
DATE_FORMAT = re.compile(r"(\d{4})([.-]?)(\d{2})\2(\d{2})", re.ASCII)


def _date(value: str, column: str) -> SourceDate | None:
    """A date from the ALIO list, as written, or None if the cell is empty."""
    if not value:
        return None
    found = DATE_FORMAT.fullmatch(value)
    if not found:
        raise ValueError(f"{column} is not a recognised date: {value!r}")
    try:
        day = dt.date(int(found[1]), int(found[3]), int(found[4]))
    except ValueError as error:
        raise ValueError(f"{column} is not a real date: {value!r}") from error
    return SourceDate(column, value, day, None)


def _notice(row: list[str], position: int) -> Notice:
    """One ALIO list row as a notice."""
    if len(row) != len(COLUMNS):
        raise ValueError(f"expected {len(COLUMNS)} columns, found {len(row)}")
    # A blank end date arrives as a single space.
    title, buyer, closes, posted = (value.strip() for value in row)
    if not title:
        raise ValueError(f"{TITLE} is empty")
    if not buyer:
        raise ValueError(f"{BUYER} is empty")
    return Notice(
        source_id=INFO.id,
        positions=(position,),
        title=(SourceText(TITLE, "ko", title),),
        buyer=(SourceText(BUYER, "ko", buyer),),
        link=Link(LIST_URL, LinkKind.LIST),
        posted=_date(posted, POSTED),
        closes=_date(closes, CLOSES),
    )


def parse(body: bytes) -> Parsed:
    """Turn the file into notices, reporting every row that fails.

    A notice's position is its row number below the header, so its line is one more.
    """
    try:
        text = body.decode(ENCODING)
    except UnicodeDecodeError as error:
        raise FeedError(f"file is not valid {ENCODING} text: {error}") from error
    # The publisher does not quote values, so a quote mark is copied like any character.
    # This keeps one line to one row.
    try:
        rows = list(csv.reader(io.StringIO(text, newline=""), quoting=csv.QUOTE_NONE))
    except csv.Error as error:
        raise FeedError(f"file cannot be read as CSV: {error}") from error
    if not rows or tuple(name.strip() for name in rows[0]) != COLUMNS:
        raise FeedError(
            "file does not start with the expected columns; "
            "it may be an error page or a changed format"
        )
    if len(rows) == 1:
        raise FeedError("file has no tender rows; check the source before trusting this")

    notices: list[Notice] = []
    errors: list[RecordError] = []
    for position, row in enumerate(rows[1:], start=1):
        try:
            notices.append(_notice(row, position))
        except ValueError as error:
            # The file has no reference number to name the row by.
            errors.append(RecordError(position, "", str(error)))
    if not notices:
        raise FeedError(f"all {len(errors)} rows are invalid; first: {errors[0].reason}")
    # The file does not say when it was made.
    return Parsed(tuple(notices), tuple(errors), None)


class KrAlio:
    """Korea's ALIO bid list."""

    info = INFO

    def download(self, transport: Transport) -> Snapshot:
        return fetch_feed(CSV_URL, transport, post=CSV_REQUEST)

    def read(self, snapshot: Snapshot) -> Parsed:
        return parse(snapshot.body)
