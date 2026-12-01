"""The one record every source produces.

Text and dates are copied from the source as written, apart from leading and trailing
whitespace. Contact details are deliberately not part of the record. A value the source
did not give is None or empty, never guessed.
"""

import datetime as dt
from dataclasses import dataclass
from enum import StrEnum


class Status(StrEnum):
    """What the source says about the notice."""

    ISSUED = "issued"
    CANCELLED = "cancelled"
    SUSPENDED = "suspended"


class LinkKind(StrEnum):
    """What a link points to, so the report never calls a list page a notice page."""

    NOTICE = "notice"
    """The source's own link for this notice."""
    LIST = "list"
    """The source's list of notices, not a page for this one."""


@dataclass(frozen=True)
class Link:
    """A link and what it points to."""

    url: str
    kind: LinkKind


@dataclass(frozen=True)
class SourceText:
    """One text value exactly as the source wrote it, with where it came from."""

    field: str
    """The source's own name for the field, so the value can be traced."""
    language: str | None
    """None for codes and numbers."""
    value: str


@dataclass(frozen=True)
class SourceDate:
    """Day and time are in the source's time zone."""

    field: str
    value: str
    """As written in the source."""
    day: dt.date
    time: dt.time | None
    """None means the source gave no time."""


@dataclass(frozen=True)
class Notice:
    """One tender notice, as every source reader produces it."""

    source_id: str
    positions: tuple[int, ...]
    """1-based places in the saved source file, counting rejected records too.
    Several if identical records were merged. These are not permanent IDs."""
    title: tuple[SourceText, ...]
    """One for each language the source gives."""
    buyer: tuple[SourceText, ...]
    link: Link
    description: tuple[SourceText, ...] = ()
    """Text about what is bought. Search terms are checked against it and the title."""
    details: tuple[SourceText, ...] = ()
    """Other facts. Search terms are not checked against them."""
    reference: SourceText | None = None
    posted: SourceDate | None = None
    closes: SourceDate | None = None
    status: Status | None = None
    """None means the source does not say, which is not the same as issued."""

    def __post_init__(self) -> None:
        if not self.positions or not self.title or not self.buyer:
            raise ValueError("a notice needs a position, a title and a buyer")


@dataclass(frozen=True)
class RecordError:
    """A source record that could not be turned into a notice. It is always reported."""

    position: int
    reference: str
    reason: str


@dataclass(frozen=True)
class Parsed:
    """What a source reader returns: the notices, the records it rejected, and the file date."""

    notices: tuple[Notice, ...]
    errors: tuple[RecordError, ...]
    generated_at: dt.datetime | None
    """When the source says it made the file. None if it does not say."""
