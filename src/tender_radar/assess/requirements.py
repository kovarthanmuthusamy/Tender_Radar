"""Key requirements from a tender's full text: its description and, when reachable, documents.

Claude lists requirements; code keeps one only if its quote is in the text. Claude's English is
shown only if every number in it is also in the quote; otherwise the item keeps only its quote,
so a true fact is not lost and no number that is not in the text is shown. Anything else is
listed as not verified. A field the text does not state is shown as "not in source" by the
report.

A long text is sent in parts (decision 53): on long framework notices Claude dropped items from
lists when it read the whole text at once. Each part is checked on its own, and the items of all
parts are merged so a fact repeated lot by lot is shown once.
"""

import dataclasses
import re
import tomllib
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tender_radar.assess.llm import Claude, Status
from tender_radar.core.errors import ProfileError
from tender_radar.core.notice import Notice
from tender_radar.core.quotes import plain, source_quote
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
# Anything else a bidder should know. Checked like every field, and shown only when found.
EXTRA = "other_information"
SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "requirements": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "field": {"type": "string", "enum": [*FIELDS, EXTRA]},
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
# A long line is cut after the end of a sentence, or failing that after a space. The escapes
# are the ideographic full stop and the full-width ; : ! ?
SENTENCE_END = re.compile(r"[.;:!?\u3002\uff1b\uff1a\uff01\uff1f]\s*")


# The effort levels the API accepts for Claude Sonnet 5.5.
EFFORTS = ("low", "medium", "high", "xhigh", "max")


@dataclass(frozen=True)
class Split:
    """Texts longer than `above` characters are sent in parts of at most `size` characters.

    `effort` is Claude's effort for extraction, if it differs from the run's main effort
    (decision 63)."""

    above: int
    size: int
    effort: str | None = None


def load_split(path: Path) -> Split:
    """Read [requirements] in config/model.toml; a missing or wrong value stops the run."""
    try:
        table = tomllib.loads(path.read_text(encoding="utf-8"))["requirements"]
        effort = table.get("effort")
        split = Split(
            int(table["split_above"]),
            int(table["part_size"]),
            None if effort is None else str(effort),
        )
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise ProfileError(f"{path}: cannot read the requirement settings ({error})") from error
    except (KeyError, TypeError, ValueError) as error:
        raise ProfileError(f"{path}: missing or invalid requirement setting ({error!r})") from error
    if not 0 < split.size <= split.above:
        raise ProfileError(f"{path}: part_size must be above 0 and not above split_above")
    if split.effort is not None and split.effort not in EFFORTS:
        raise ProfileError(f"{path}: requirement effort must be one of {', '.join(EFFORTS)}")
    return split


def parts(text: str, size: int) -> list[str]:
    """Cut `text` into pieces of at most `size` characters that join back to exactly `text`.

    A cut falls after the last line break in reach; in a longer line, after the last sentence
    end; failing both, after the last space; only a text with none of these is cut mid-word.
    """
    pieces = []
    start = 0
    while len(text) - start > size:
        window = text[start : start + size]
        cut = window.rfind("\n") + 1
        if cut == 0:
            ends = [m.end() for m in SENTENCE_END.finditer(window) if m.end() < len(window)]
            cut = ends[-1] if ends else window.rfind(" ") + 1
        if cut == 0:
            cut = size
        pieces.append(text[start : start + cut])
        start += cut
    pieces.append(text[start:])
    return [piece for piece in pieces if piece.strip()]


@dataclass(frozen=True)
class Item:
    field: str
    value: str | None
    """Claude's English, checked: every number in it appears in the quote. None if it had a
    number that is not in the quote (a lot number, a converted unit): only the quote is shown."""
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
    kept: dict[tuple[str, str], Item] = {}
    problems: list[str] = []
    for row in rows:
        try:
            field, value, quote = str(row["field"]), str(row["value"]).strip(), str(row["quote"])
        except (KeyError, TypeError):
            problems.append(f"unreadable entry: {row!r}"[:300])
            continue
        if field not in (*FIELDS, EXTRA) or not value:
            problems.append(f"unknown field or empty value: {field!r} {value!r}")
        elif (shown := source_quote(quote, text)) is None:
            problems.append(f"{field} {value!r}: quote not in the text: {quote!r}")
        else:
            quote = shown
            # The quote is checked source text. English with a number that is not in the quote
            # is dropped; the quote alone still shows the fact.
            english = value if _numbers(value) <= _numbers(quote) else None
            earlier = kept.get((field, quote))
            # One item per field and quote; checked English wins over none.
            if earlier is None or (earlier.value is None and english is not None):
                kept[(field, quote)] = Item(field, english, quote)
    return Extracted(notice, "extracted", tuple(kept.values()), tuple(problems))


def _same(a: Item, b: Item) -> bool:
    """One fact twice: one quote inside the other, or the same checked English."""
    one, two = plain(a.quote).casefold(), plain(b.quote).casefold()
    if one in two or two in one:
        return True
    return a.value is not None and b.value is not None and plain(a.value) == plain(b.value)


def merge(items: Sequence[Item]) -> tuple[Item, ...]:
    """One item per fact and field, keeping the longer quote; checked English wins over none.

    English taken from the shorter quote stays checked: that quote lies inside the longer one,
    so the longer quote holds every number the English has.
    """
    kept: list[Item] = []
    for item in items:
        for n, other in enumerate(kept):
            if other.field == item.field and _same(other, item):
                longer, shorter = (
                    (item, other) if len(item.quote) > len(other.quote) else (other, item)
                )
                english = longer.value if longer.value is not None else shorter.value
                kept[n] = Item(item.field, english, longer.quote)
                break
        else:
            kept.append(item)
    return tuple(kept)


def extract(
    notices: Sequence[Notice],
    claude: Claude | None,
    instructions: Instructions,
    split: Split | None = None,
) -> tuple[Extracted, ...]:
    """One request per notice that has text beyond its title, or one per part of a long text.

    A part comes with the tender's title and its place ("part 2 of 5"); its quotes are checked
    against that part. If any part fails, the notice is not extracted: a partial list would
    look complete. Requests use `split.effort` if it is set, else the run's main effort.
    """
    use = None
    if claude is not None and split is not None and split.effort is not None:
        use = dataclasses.replace(claude.settings, effort=split.effort)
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
        pieces = parts(cut, split.size) if split and len(cut) > split.above else [cut]
        items: list[Item] = []
        problems: list[str] = []
        failed = ""
        for k, piece in enumerate(pieces, start=1):
            if len(pieces) == 1:
                purpose, message = f"requirements {number}", "Tender text:\n" + piece
            else:
                purpose = f"requirements {number} part {k} of {len(pieces)}"
                title = notice.title[0].value if notice.title else ""
                message = (
                    f"Tender title: {title}\nThis is part {k} of {len(pieces)} of the tender "
                    f"text.\nTender text:\n{piece}"
                )
            reply = claude.ask(purpose, instructions.text, message, SCHEMA, use)
            if reply.status is not Status.OK:
                where = f" (part {k} of {len(pieces)})" if len(pieces) > 1 else ""
                failed = f"not extracted: {reply.status}: {reply.detail}{where}"
                break
            result = check(notice, piece, reply.answer)
            if result.status != "extracted":
                failed = f"not extracted: {result.status}"
                break
            items += result.items
            prefix = f"part {k}: " if len(pieces) > 1 else ""
            problems += [prefix + problem for problem in result.not_verified]
        if failed:
            results.append(Extracted(notice, failed))
            continue
        results.append(
            Extracted(notice, "extracted", merge(items), tuple(problems), len(text) > len(cut))
        )
    return tuple(results)
