"""Key requirements from a tender's full text: its description and, when reachable, documents.

Claude lists requirements; code keeps one only if its quote is in the text and every number
in its English value is also in the quote. Anything else is listed as not verified. A field
the text does not state is shown as "not in source" by the report.
"""

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from tender_radar.assess.llm import Claude, Status
from tender_radar.core.notice import Notice
from tender_radar.core.quotes import quoted_in
from tender_radar.selection.screening import Instructions

FIELDS = (
    "rated_voltage",
    "rated_current",
    "breaking_capacity",
    "enclosure",
    "standard",
    "certification",
    "quantity",
    "delivery_place",
    "delivery_date",
    "contract_period",
    "contract_value",
    "bid_deadline",
    "bid_security",
    "bidder_qualification",
    "other_technical",
)
SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "requirements": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "field": {"type": "string", "enum": list(FIELDS)},
                    "value": {"type": "string"},
                    "quote": {"type": "string"},
                },
                "required": ["field", "value", "quote"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["requirements"],
    "additionalProperties": False,
}
NUMBER = re.compile(r"\d+(?:\.\d+)?")
# Longer texts are cut: the cut is recorded, never hidden.
MAX_CHARACTERS = 60_000


@dataclass(frozen=True)
class Item:
    field: str
    value: str
    """Claude's English, checked: every number in it appears in the quote."""
    quote: str


@dataclass(frozen=True)
class Extracted:
    """The requirements found in one tender's full text, and what was rejected."""

    notice: Notice
    status: str
    """"extracted", "no text beyond the title", or why it failed."""
    items: tuple[Item, ...] = ()
    not_verified: tuple[str, ...] = ()
    truncated: bool = False


def full_text(notice: Notice) -> str:
    """The text Claude reads and quotes are checked against: descriptions, then details."""
    return "\n".join(t.value for t in (*notice.description, *notice.details) if t.language)


def _numbers(text: str) -> set[str]:
    return set(NUMBER.findall(unicodedata.normalize("NFKC", text).replace(",", "")))


def check(notice: Notice, text: str, answer: Any) -> Extracted:
    """Keep an item only if its quote is in the text and its numbers are in the quote."""
    rows = answer.get("requirements") if isinstance(answer, dict) else None
    if not isinstance(rows, list):
        return Extracted(notice, "reply has no requirements list")
    kept: list[Item] = []
    problems: list[str] = []
    seen: set[tuple[str, str]] = set()
    for row in rows:
        try:
            field, value, quote = str(row["field"]), str(row["value"]).strip(), str(row["quote"])
        except (KeyError, TypeError):
            problems.append(f"unreadable entry: {row!r}"[:300])
            continue
        if field not in FIELDS or not value:
            problems.append(f"unknown field or empty value: {field!r} {value!r}")
        elif not quoted_in(quote, text):
            problems.append(f"{field} {value!r}: quote not in the text: {quote!r}")
        elif not _numbers(value) <= _numbers(quote):
            problems.append(f"{field} {value!r}: has numbers that are not in {quote!r}")
        elif (field, quote) not in seen:
            seen.add((field, quote))
            kept.append(Item(field, value, quote))
    return Extracted(notice, "extracted", tuple(kept), tuple(problems))


def extract(
    notices: Sequence[Notice], claude: Claude | None, instructions: Instructions
) -> tuple[Extracted, ...]:
    """One request per notice that has text beyond its title."""
    results = []
    for number, notice in enumerate(notices, start=1):
        text = full_text(notice)
        if not text.strip():
            results.append(Extracted(notice, "no text beyond the title"))
            continue
        if claude is None:
            results.append(Extracted(notice, "not extracted: no API key was set"))
            continue
        cut = text[:MAX_CHARACTERS]
        message = "Tender text:\n" + cut
        reply = claude.ask(f"requirements {number}", instructions.text, message, SCHEMA)
        if reply.status is not Status.OK:
            results.append(Extracted(notice, f"not extracted: {reply.status}: {reply.detail}"))
            continue
        result = check(notice, cut, reply.answer)
        results.append(
            Extracted(
                notice, result.status, result.items, result.not_verified, len(text) > len(cut)
            )
        )
    return tuple(results)
