"""Who may bid: Korean law that a model cannot know, checked by code on the notice text.

A product on Korea's SME-only list adds a REVIEW reason that quotes the words found. Limits a
tender states itself are read by the assessment's "who may bid?" question instead. It never
excludes a tender: the notice may state an exception, and the supplier may bid through a
partner.
"""

import tomllib
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from tender_radar.core.errors import ProfileError
from tender_radar.core.notice import Notice


@dataclass(frozen=True)
class BuyerNote:
    buyer: str
    text: str


@dataclass(frozen=True)
class BidderRules:
    """Rules on who may bid, from config/bidder_rules.toml."""

    language: str
    designated: tuple[str, ...]
    designated_until: str
    buyer_notes: tuple[BuyerNote, ...]

    def eligibility(self, notice: Notice) -> tuple[str, ...]:
        """Notes for this notice's buyer, matched on the buyer's exact name."""
        buyers = {b.value.strip() for b in notice.buyer}
        return tuple(n.text for n in self.buyer_notes if n.buyer in buyers)

    def reasons(self, notice: Notice) -> tuple[str, ...]:
        """A REVIEW reason if the notice names a product Korea designates as SME-only."""
        texts = [
            unicodedata.normalize("NFC", t.value)
            for t in (*notice.title, *notice.description)
            if t.language == self.language
        ]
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
        designated = tuple(str(item) for item in table["designated"])
        buyer_notes = tuple(
            BuyerNote(str(n["buyer"]), str(n["text"])) for n in document.get("buyer_notes", [])
        )
        rules = BidderRules(
            str(table["language"]),
            designated,
            str(table["designated_until"]),
            buyer_notes,
        )
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise ProfileError(f"{path}: cannot read the bidder rules ({error})") from error
    except (KeyError, TypeError) as error:
        raise ProfileError(f"{path}: missing or invalid bidder rule ({error!r})") from error
    if not designated or any(not item.strip() for item in designated):
        raise ProfileError(f"{path}: designated must not be empty")
    return rules
