"""Who may bid: fixed rules checked by code on a notice's own text, with no model.

A match adds a REVIEW reason that quotes the words found. It never excludes a tender: the
notice may state an exception, and the supplier may bid through a partner.
"""

import re
import tomllib
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from tender_radar.core.errors import ProfileError
from tender_radar.core.notice import Notice


@dataclass(frozen=True)
class SourceNote:
    source: str
    text: str


@dataclass(frozen=True)
class BuyerNote:
    buyer: str
    text: str


@dataclass(frozen=True)
class BidderRules:
    """Rules on who may bid, from config/bidder_rules.toml."""

    language: str
    markers: tuple[re.Pattern[str], ...]
    designated: tuple[str, ...]
    designated_until: str
    notes: tuple[SourceNote, ...]
    buyer_notes: tuple[BuyerNote, ...] = ()

    def eligibility(self, notice: Notice) -> tuple[str, ...]:
        """Notes for this notice's buyer, matched on the buyer's exact name."""
        buyers = {b.value.strip() for b in notice.buyer}
        return tuple(n.text for n in self.buyer_notes if n.buyer in buyers)

    def reasons(self, notice: Notice) -> tuple[str, ...]:
        """REVIEW reasons for a notice: an SME marker, or an SME-only product."""
        texts = [
            unicodedata.normalize("NFC", t.value)
            for t in (*notice.title, *notice.description)
            if t.language == self.language
        ]
        for text in texts:
            for marker in self.markers:
                found = marker.search(text)
                if found:
                    return (f"restricted to small and medium companies (`{found.group(0)}`)",)
        for text in texts:
            for item in self.designated:
                if item in text:
                    return (
                        f"Korea designates this product as SME-only until "
                        f"{self.designated_until} unless the notice states an exception; "
                        f"check the notice (`{item}`)",
                    )
        return ()


def load_bidder_rules(path: Path) -> BidderRules:
    """Read config/bidder_rules.toml; a broken rule stops the run."""
    try:
        document = tomllib.loads(path.read_text(encoding="utf-8"))
        table = document["korea_sme"]
        markers = tuple(re.compile(str(p)) for p in table["markers"])
        designated = tuple(str(item) for item in table["designated"])
        notes = tuple(
            SourceNote(str(n["source"]), str(n["text"])) for n in document.get("source_notes", [])
        )
        buyer_notes = tuple(
            BuyerNote(str(n["buyer"]), str(n["text"])) for n in document.get("buyer_notes", [])
        )
        rules = BidderRules(
            str(table["language"]),
            markers,
            designated,
            str(table["designated_until"]),
            notes,
            buyer_notes,
        )
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise ProfileError(f"{path}: cannot read the bidder rules ({error})") from error
    except (KeyError, TypeError, re.error) as error:
        raise ProfileError(f"{path}: missing or invalid bidder rule ({error!r})") from error
    if not markers or not designated or any(not item.strip() for item in designated):
        raise ProfileError(f"{path}: markers and designated must not be empty")
    return rules
