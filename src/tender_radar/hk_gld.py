"""Adapter for the Hong Kong Government Logistics Department open tender feed.

Access decision and evidence: docs/sources.md, source HK-1.
"""

import re
import xml.etree.ElementTree as ET
from datetime import datetime
from urllib.parse import urlsplit

from tender_radar.errors import FeedError
from tender_radar.records import HKT, ParsedFeed, RecordError, Status, Tender

SOURCE_ID = "hk-gld"
FEED_URL = "https://pcms2.gld.gov.hk/iportal/TenderNotice.xml"
LISTING_URL = "https://data.gov.hk/en-data/dataset/hk-gld-gldetb-gldetb-tendernotice"
TERMS_URL = "https://data.gov.hk/en/terms-and-conditions"
# The terms require the source, ownership and attribution to be shown with the data.
ATTRIBUTION = (
    "Source: Government Logistics Department, obtained through DATA.GOV.HK. "
    "The Government of the Hong Kong Special Administrative Region and the relevant "
    "organisations own the intellectual property rights in the data."
)

STATUS_CODES = {"I": Status.ISSUED, "L": Status.CANCELLED, "S": Status.SUSPENDED}
FLAGS = {"Y": True, "N": False}
DATE_FORMAT = re.compile(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}")


def _text(element: ET.Element, tag: str) -> str:
    return (element.findtext(tag) or "").strip()


def _time(value: str, tag: str) -> datetime:
    if not DATE_FORMAT.fullmatch(value):
        raise ValueError(f"{tag} is not 'YYYY-MM-DD HH:MM:SS': {value!r}")
    try:
        return datetime.fromisoformat(value).replace(tzinfo=HKT)
    except ValueError as error:
        raise ValueError(f"{tag} is not a real date: {value!r}") from error


def _either(element: ET.Element, name: str) -> tuple[str, str]:
    english, chinese = _text(element, f"{name}English"), _text(element, f"{name}Chinese")
    if not english and not chinese:
        raise ValueError(f"{name} is empty in both languages")
    return english, chinese


def _required(element: ET.Element, tag: str) -> str:
    value = _text(element, tag)
    if not value:
        raise ValueError(f"{tag} is missing")
    return value


def _tender(element: ET.Element, position: int) -> Tender:
    buyer_en, buyer_zh = _either(element, "ReqDepartmentName")
    subject_en, subject_zh = _either(element, "Subject")
    status_code = _required(element, "Status")
    if status_code not in STATUS_CODES:
        raise ValueError(f"unknown Status: {status_code!r}")
    link = _required(element, "Link")
    if urlsplit(link).scheme != "https":
        raise ValueError(f"Link is not an https URL: {link!r}")
    return Tender(
        source_id=SOURCE_ID,
        position=position,
        tender_no=_required(element, "TenderNo"),
        buyer_en=buyer_en,
        buyer_zh=buyer_zh,
        issuer_en=_text(element, "IssuingDepartmentNameEnglish"),
        issuer_zh=_text(element, "IssuingDepartmentNameChinese"),
        subject_en=subject_en,
        subject_zh=subject_zh,
        quantity_en=_text(element, "ETQtyDescriptionEnglish"),
        quantity_zh=_text(element, "ETQtyDescriptionChinese"),
        application_en=_text(element, "ETApplicationEnglish"),
        application_zh=_text(element, "ETApplicationChinese"),
        delivery_en=_text(element, "DeliveryScheduleEnglish"),
        delivery_zh=_text(element, "DeliveryScheduleChinese"),
        issued_at=_time(_required(element, "IssueDateTime"), "IssueDateTime"),
        closes_at=_time(_required(element, "ClosingDateTime"), "ClosingDateTime"),
        status=STATUS_CODES[status_code],
        closing_date_revised=FLAGS.get(_text(element, "RevClosingDateIndicator")),
        new_addendum=FLAGS.get(_text(element, "NewAddendumIndicator")),
        feed_link=f"{FEED_URL}#record-{position}",
        publisher_link=link,
    )


def parse(body: bytes) -> ParsedFeed:
    """Turn the feed into tender records, reporting every record that fails."""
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

    tenders: list[Tender] = []
    errors: list[RecordError] = []
    for position, element in enumerate(elements, start=1):
        try:
            tenders.append(_tender(element, position))
        except ValueError as error:
            errors.append(RecordError(position, _text(element, "TenderNo"), str(error)))
    if not tenders:
        raise FeedError(f"all {len(errors)} records are invalid; first: {errors[0].reason}")

    try:
        generated_at = _time(_text(root, "GenerationDate"), "GenerationDate")
    except ValueError:
        generated_at = None
    return ParsedFeed(tuple(tenders), tuple(errors), generated_at)
