"""Claude screening: read open notices that no search term matched and flag possible fits.

Screening can only add notices for assessment, never remove one. Every notice ends with
exactly one verdict. An answer that is missing, unusable or unchecked is never read as "no":
a missing answer is retried once and then reported as not screened, and an answer whose
quote is not in the notice's text becomes "unsure".
"""

import hashlib
import json
import random
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from tender_radar.assess.llm import Claude, ModelSettings, Status
from tender_radar.core.errors import ProfileError
from tender_radar.core.notice import Notice
from tender_radar.core.quotes import source_quote

BATCH_SIZE = 50
# Fixed, so the same notices always make the same batches.
SHUFFLE_SEED = 20261130
ANSWERS = ("yes", "unsure", "no")
SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "results": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "number": {"type": "integer"},
                    "answer": {"type": "string", "enum": list(ANSWERS)},
                    "quote": {"type": "string"},
                },
                "required": ["number", "answer", "quote"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["results"],
    "additionalProperties": False,
}


class Verdict(StrEnum):
    YES = "yes"
    UNSURE = "unsure"
    NO = "no"
    NOT_SCREENED = "not screened"


@dataclass(frozen=True)
class Instructions:
    text: str
    version: str
    """The first 12 characters of the text's SHA-256, recorded with every run."""


def load_instructions(path: Path) -> Instructions:
    """Read an instruction file; its version is a hash of the text."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise ProfileError(f"{path}: cannot read the screening instructions ({error})") from error
    if not text.strip():
        raise ProfileError(f"{path}: the screening instructions are empty")
    return Instructions(text, hashlib.sha256(text.encode()).hexdigest()[:12])


@dataclass(frozen=True)
class Screened:
    """Haiku's verdict on one title."""

    notice: Notice
    verdict: Verdict
    quote: str
    """Claude's quote, checked against `text`. Empty for no and not screened."""
    note: str
    """Why the verdict is not Claude's plain answer, if it is not."""


@dataclass(frozen=True)
class ScreeningRun:
    """The screening of one run: a verdict per title, and any problems."""

    results: tuple[Screened, ...]
    """In the order the notices were given."""
    requests: int
    problems: tuple[str, ...]
    """Every answer that was missing, repeated, out of range or unchecked."""


def notice_text(notice: Notice) -> str:
    """What Claude reads, and what its quote is checked against: titles, then descriptions."""
    return " | ".join(text.value for text in (*notice.title, *notice.description))


def _message(texts: Sequence[str]) -> str:
    # Each text is JSON-encoded, so a line break inside a title cannot start a new number.
    """The numbered list of titles sent to Haiku in one batch."""
    listed = "\n".join(
        f"{number}. {json.dumps(text, ensure_ascii=False)}"
        for number, text in enumerate(texts, start=1)
    )
    count = len(texts)
    return (
        f"Notices:\n{listed}\n\nYour results must contain exactly {count} entries, one for "
        f"each number from 1 to {count}, including every 'no'."
    )


def _read_batch(
    answer: Any, texts: Sequence[str], label: str, problems: list[str]
) -> dict[int, tuple[Verdict, str, str]]:
    """Answers by position in the batch. Positions missing from the result were not answered."""
    found: dict[int, tuple[Verdict, str, str]] = {}
    rows = answer.get("results") if isinstance(answer, dict) else None
    if not isinstance(rows, list):
        problems.append(f"{label}: no results list")
        return found
    for row in rows:
        try:
            number, given, quote = int(row["number"]), str(row["answer"]), str(row["quote"])
        except (KeyError, TypeError, ValueError):
            problems.append(f"{label}: unreadable entry {row!r}"[:300])
            continue
        if not 1 <= number <= len(texts) or given not in ANSWERS:
            problems.append(f"{label}: entry out of range: number {number}, answer {given!r}")
            continue
        if number in found:
            problems.append(f"{label}: number {number} answered more than once; first kept")
            continue
        verdict, note = Verdict(given), ""
        shown = source_quote(quote, texts[number - 1])
        if verdict is Verdict.NO:
            quote = ""
        elif shown is None:
            problems.append(f"{label}: number {number}: quote not in the notice: {quote!r}")
            verdict, note = Verdict.UNSURE, "Claude's quote is not in the notice; kept as unsure"
            quote = ""
        else:
            quote = shown
        found[number] = (verdict, quote, note)
    return found


def screen(
    notices: Sequence[Notice],
    claude: Claude | None,
    instructions: Instructions,
    batch_size: int = BATCH_SIZE,
    use: ModelSettings | None = None,
) -> ScreeningRun:
    """`use` is the model for screening; None means the run's main model."""
    texts = [notice_text(notice) for notice in notices]
    if claude is None:
        why = "not screened: no API key was set"
        return ScreeningRun(
            tuple(Screened(n, Verdict.NOT_SCREENED, "", why) for n in notices),
            0,
            (),
        )
    order = list(range(len(notices)))
    random.Random(SHUFFLE_SEED).shuffle(order)  # noqa: S311 - batching, not security
    answers: dict[int, tuple[Verdict, str, str]] = {}
    failures: dict[int, str] = {}
    problems: list[str] = []
    requests_before = claude.requests

    for attempt in ("first pass", "retry"):
        waiting = [index for index in order if index not in answers]
        for start in range(0, len(waiting), batch_size):
            batch = waiting[start : start + batch_size]
            label = f"screening {attempt} batch {start // batch_size + 1}"
            batch_texts = [texts[index] for index in batch]
            reply = claude.ask(label, instructions.text, _message(batch_texts), SCHEMA, use)
            if reply.status is not Status.OK:
                problems.append(f"{label}: {reply.status}: {reply.detail}")
                for index in batch:
                    failures[index] = f"{reply.status}: {reply.detail}"
                continue
            found = _read_batch(reply.answer, batch_texts, label, problems)
            missing = len(batch) - len(found)
            if missing:
                problems.append(f"{label}: {missing} of {len(batch)} notices not answered")
            for position, index in enumerate(batch, start=1):
                if position in found:
                    answers[index] = found[position]
                else:
                    failures[index] = "Claude gave no answer for this notice"

    results = []
    for index, notice in enumerate(notices):
        if index in answers:
            verdict, quote, note = answers[index]
            results.append(Screened(notice, verdict, quote, note))
        else:
            why = failures.get(index, "not screened")
            results.append(Screened(notice, Verdict.NOT_SCREENED, "", f"not screened: {why}"))
    return ScreeningRun(tuple(results), claude.requests - requests_before, tuple(problems))
