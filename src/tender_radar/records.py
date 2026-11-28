"""The tender record shared by all later steps.

Text is copied from the source as written, apart from leading and trailing whitespace.
Contact details are deliberately not part of the record.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import StrEnum

# Hong Kong has no daylight saving time, so a fixed offset avoids a timezone database.
HKT = timezone(timedelta(hours=8), "HKT")


class Status(StrEnum):
    ISSUED = "issued"
    CANCELLED = "cancelled"
    SUSPENDED = "suspended"


@dataclass(frozen=True)
class Tender:
    source_id: str
    position: int
    """1-based position of the record in the fetched feed, counting rejected records too.
    Not a permanent ID: it can change in a later feed."""
    tender_no: str
    buyer_en: str
    """The requisitioning department."""
    buyer_zh: str
    issuer_en: str
    """The issuing department, which can differ from the buyer."""
    issuer_zh: str
    subject_en: str
    subject_zh: str
    quantity_en: str
    quantity_zh: str
    application_en: str
    application_zh: str
    delivery_en: str
    delivery_zh: str
    issued_at: datetime
    closes_at: datetime
    status: Status
    closing_date_revised: bool | None
    """None means the source did not say, which is not the same as no."""
    new_addendum: bool | None
    """Publisher's definition: "Addendum is issued within one week".
    The date the week is counted from is not stated.
    False does not rule out an earlier addendum."""
    feed_link: str
    """The feed address followed by "#record-" and this record's position.
    The "#record-N" part is our own label, not a publisher's address."""
    publisher_link: str
    """The tender's own link, as given in the feed."""


@dataclass(frozen=True)
class RecordError:
    """A source record that could not be turned into a tender. It is always reported."""

    position: int
    """1-based position of the record in the source."""
    tender_no: str
    reason: str


@dataclass(frozen=True)
class ParsedFeed:
    tenders: tuple[Tender, ...]
    errors: tuple[RecordError, ...]
    generated_at: datetime | None
