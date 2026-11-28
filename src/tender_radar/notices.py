"""A tender notice from a source that publishes a title, a buyer and two dates.

Kept apart from `records.py`, which is shaped around the Hong Kong feed.
Text is copied from the source as written.
"""

from dataclasses import dataclass
from datetime import date, timedelta, timezone

# Korea has no daylight saving time, so a fixed offset avoids a timezone database.
KST = timezone(timedelta(hours=9), "KST")


@dataclass(frozen=True)
class Notice:
    source_id: str
    rows: tuple[int, ...]
    """1-based data row numbers in the saved source file. Several if rows were merged."""
    title: str
    """Exactly as the source file has it, which can differ from the source's web page."""
    buyer: str
    registered_on: date
    ends_on: date | None
    """None means the source gave no end date. It does not mean open or closed."""
    end_date_text: str
    """The end date exactly as written in the source."""
