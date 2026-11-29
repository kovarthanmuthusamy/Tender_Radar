"""What every source must provide."""

import datetime as dt
from dataclasses import dataclass
from typing import Protocol

from tender_radar.fetch import Snapshot
from tender_radar.notice import Parsed
from tender_radar.transport import Transport


@dataclass(frozen=True)
class SourceInfo:
    id: str
    country: str
    zone: dt.timezone
    """Dates and times from this source are in this time zone."""
    languages: tuple[str, ...]
    """Each one needs search terms in the product profile."""
    data_url: str
    listing_url: str
    terms_url: str
    attribution: str
    evidence: str
    """Where the access check is recorded. No source is added without one."""
    snapshot_name: str
    """File name for the saved copy of the downloaded data."""


class Source(Protocol):
    @property
    def info(self) -> SourceInfo: ...

    def download(self, transport: Transport) -> Snapshot:
        """Run the access checks, then return the exact bytes received.

        Raise SourceError if they cannot be fetched.
        """
        ...

    def read(self, snapshot: Snapshot) -> Parsed:
        """Turn the bytes into notices, reporting every record that fails.

        Raise SourceError if the data as a whole cannot be trusted.
        """
        ...
