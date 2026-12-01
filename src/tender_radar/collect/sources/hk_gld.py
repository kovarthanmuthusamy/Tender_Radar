"""Hong Kong Government Logistics Department open tender feed.

Access decision and evidence: docs/sources.md, source HK-1.
"""

import datetime as dt
import re
import xml.etree.ElementTree as ET
from urllib.parse import urlsplit

from tender_radar.collect.fetch import Snapshot, fetch_feed
from tender_radar.collect.sources.base import SourceInfo
from tender_radar.collect.transport import Transport
from tender_radar.core.errors import FeedError
from tender_radar.core.notice import (
    Link,
    LinkKind,
    Notice,
    Parsed,
    RecordError,
    SourceDate,
    SourceText,
    Status,
)

# Hong Kong has no daylight saving time, so a fixed offset avoids a timezone database.
HKT = dt.timezone(dt.timedelta(hours=8), "HKT")
FEED_URL = "https://pcms2.gld.gov.hk/iportal/TenderNotice.xml"

INFO = SourceInfo(
    id="hk-gld",
    country="Hong Kong",
    zone=HKT,
    languages=("en", "zh-Hant"),
    data_url=FEED_URL,
    listing_url="https://data.gov.hk/en-data/dataset/hk-gld-gldetb-gldetb-tendernotice",
    terms_url="https://data.gov.hk/en/terms-and-conditions",
    # The terms require the source, ownership and attribution to be shown with the data.
    attribution=(
        "Source: Government Logistics Department, obtained through DATA.GOV.HK. "
        "The Government of the Hong Kong Special Administrative Region and the relevant "
        "organisations own the intellectual property rights in the data."
    ),
    evidence="docs/sources.md, HK-1",
    snapshot_name="feed.xml",
)

# Most text comes twice, in fields ending in these words.
LANGUAGES = (("English", "en"), ("Chinese", "zh-Hant"))
STATUS_CODES = {"I": Status.ISSUED, "L": Status.CANCELLED, "S": Status.SUSPENDED}
DATE_FORMAT = re.compile(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}")
# Publisher's definition of NewAddendumIndicator: "Addendum is issued within one week".
# The date the week is counted from is not stated, and "N" does not rule out an earlier one.
FLAG_FIELDS = ("RevClosingDateIndicator", "NewAddendumIndicator")


def _text(element: ET.Element, tag: str) -> str:
    return (element.findtext(tag) or "").strip()


def _texts(element: ET.Element, *names: str) -> tuple[SourceText, ...]:
    """The non-empty texts for these names, in both languages."""
    return tuple(
        SourceText(f"{name}{suffix}", language, value)
        for name in names
        for suffix, language in LANGUAGES
        if (value := _text(element, f"{name}{suffix}"))
    )


def _either(element: ET.Element, name: str) -> tuple[SourceText, ...]:
    texts = _texts(element, name)
    if not texts:
        raise ValueError(f"{name} is empty in both languages")
    return texts


def _required(element: ET.Element, tag: str) -> str:
    value = _text(element, tag)
    if not value:
        raise ValueError(f"{tag} is missing")
    return value


def _time(value: str, tag: str) -> dt.datetime:
    """A Hong Kong time in the feed's fixed format, or ValueError."""
    if not DATE_FORMAT.fullmatch(value):
        raise ValueError(f"{tag} is not 'YYYY-MM-DD HH:MM:SS': {value!r}")
    try:
        return dt.datetime.fromisoformat(value).replace(tzinfo=HKT)
    except ValueError as error:
        raise ValueError(f"{tag} is not a real date: {value!r}") from error


def _date(element: ET.Element, tag: str) -> SourceDate:
    value = _required(element, tag)
    moment = _time(value, tag)
    return SourceDate(tag, value, moment.date(), moment.time())


def _notice(element: ET.Element, position: int) -> Notice:
    """One feed record as a notice."""
    buyer = _either(element, "ReqDepartmentName")  # the requisitioning department
    title = _either(element, "Subject")
    status_code = _required(element, "Status")
    if status_code not in STATUS_CODES:
        raise ValueError(f"unknown Status: {status_code!r}")
    link = _required(element, "Link")
    if urlsplit(link).scheme != "https":
        raise ValueError(f"Link is not an https URL: {link!r}")
    flags = tuple(
        SourceText(tag, None, value) for tag in FLAG_FIELDS if (value := _text(element, tag))
    )
    return Notice(
        source_id=INFO.id,
        positions=(position,),
        title=title,
        buyer=buyer,
        link=Link(link, LinkKind.NOTICE),
        description=_texts(element, "ETQtyDescription", "ETApplication"),
        # The issuing department can differ from the buyer.
        details=_texts(element, "DeliverySchedule", "IssuingDepartmentName") + flags,
        reference=SourceText("TenderNo", None, _required(element, "TenderNo")),
        posted=_date(element, "IssueDateTime"),
        closes=_date(element, "ClosingDateTime"),
        status=STATUS_CODES[status_code],
    )


def parse(body: bytes) -> Parsed:
    """Turn the feed into notices, reporting every record that fails."""
    # The feed needs no DTD. Refusing one rules out entity expansion tricks.
    if b"<!doctype" in body.lower():
        raise FeedError("feed contains a DOCTYPE declaration")
    try:
        root = ET.fromstring(body)  # noqa: S314
    except ET.ParseError as error:
        raise FeedError(f"feed is not well-formed XML: {error}") from error
    if root.tag != "TenderNoticeList":
        raise FeedError(f"unexpected root element: {root.tag!r}")
    elements = root.findall("TenderNoticeRecord")
    if not elements:
        raise FeedError("feed has no tender records; check the source before trusting this")

    notices: list[Notice] = []
    errors: list[RecordError] = []
    for position, element in enumerate(elements, start=1):
        try:
            notices.append(_notice(element, position))
        except ValueError as error:
            errors.append(RecordError(position, _text(element, "TenderNo"), str(error)))
    if not notices:
        raise FeedError(f"all {len(errors)} records are invalid; first: {errors[0].reason}")

    try:
        generated_at = _time(_text(root, "GenerationDate"), "GenerationDate")
    except ValueError:
        generated_at = None
    return Parsed(tuple(notices), tuple(errors), generated_at)


class HkGld:
    """Hong Kong's GLD tender feed."""

    info = INFO

    def download(self, transport: Transport) -> Snapshot:
        return fetch_feed(FEED_URL, transport)

    def read(self, snapshot: Snapshot) -> Parsed:
        return parse(snapshot.body)
